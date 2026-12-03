import httpx
import pytest

from app.models import Source
from app.source_input import SourceInputError, check_public_url
from tests.test_feeds import GNEWS, YT


def mock_client():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "news.google.com":
            return httpx.Response(200, content=GNEWS.encode())
        if request.url.path == "/feeds/videos.xml":
            return httpx.Response(200, content=YT.encode())
        if request.url.path == "/@canalteste":
            return httpx.Response(200, text='<link rel="alternate" href="https://www.youtube.com/feeds/videos.xml'
                                            '?channel_id=UCabcdefghijklmnopqrstuv">')
        return httpx.Response(200, text="<html>não é feed</html>")
    return httpx.Client(transport=httpx.MockTransport(handler))


@pytest.fixture(autouse=True)
def fake_network(monkeypatch):
    monkeypatch.setattr("app.api.safe_client", mock_client)
    monkeypatch.setattr("app.source_input.check_public_url", lambda url: None)


def test_probe_google_news_shows_samples(client):
    r = client.post("/api/sources/test", json={"type": "google_news", "address": "IA saúde", "lang": "pt"})
    assert r.status_code == 200
    d = r.json()
    assert d["url"].startswith("https://news.google.com/rss/search?q=IA+sa%C3%BAde&hl=pt-BR")
    assert d["total"] == 1 and d["on_topic"] == 1
    assert d["samples"][0]["title"] == "Hospital usa inteligência artificial para triagem"


def test_create_youtube_from_handle_then_edit_and_delete(client, session_factory):
    body = {"type": "youtube", "address": "@canalteste", "name": "Canal Teste", "lang": "pt", "weight": 20}
    r = client.post("/api/sources", json=body)
    assert r.status_code == 201, r.text
    src = r.json()
    assert (src["id"], src["channel_id"], src["kind"], src["enabled"]) == (
        "yt-canal-teste", "UCabcdefghijklmnopqrstuv", "video", True)
    assert client.post("/api/sources", json=body).status_code == 409  # mesma fonte de novo
    with session_factory() as db:
        assert db.get(Source, "yt-canal-teste").created_by == "diretor@liga.org"

    r = client.patch("/api/sources/yt-canal-teste", json={"enabled": False, "weight": 5})
    assert (r.json()["enabled"], r.json()["weight"]) == (False, 5)
    assert client.patch("/api/sources/yt-canal-teste", json={"weight": 99}).status_code == 422
    assert client.delete("/api/sources/yt-canal-teste").status_code == 204
    assert client.delete("/api/sources/yt-canal-teste").status_code == 404


def test_rejects_things_that_are_not_feeds(client):
    r = client.post("/api/sources/test", json={"type": "rss", "address": "https://exemplo.org/pagina"})
    assert r.status_code == 422 and "não parece um feed" in r.json()["detail"]
    r = client.post("/api/sources/test", json={"type": "youtube", "address": "https://vimeo.com/x"})
    assert r.status_code == 422 and "YouTube" in r.json()["detail"]


@pytest.mark.parametrize("url", ["http://localhost:8000/x", "http://127.0.0.1/", "http://10.0.0.5/feed",
                                 "http://169.254.169.254/latest", "ftp://exemplo.org/feed", "file:///etc/passwd"])
def test_internal_addresses_are_blocked(url):
    with pytest.raises(SourceInputError):
        check_public_url(url)


def test_seed_copies_yaml_once(session_factory):
    from app.sources import load_sources, seed_sources

    with session_factory() as db:
        assert seed_sources(db) == len(load_sources())
        assert seed_sources(db) == 0  # depois da primeira vez, o banco manda
