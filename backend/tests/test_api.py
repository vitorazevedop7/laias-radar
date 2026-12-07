import pytest

from app.ai.base import RawItem
from app.collectors.base import CollectorError


def test_ping_answers_without_login_or_database(client):
    r = client.get("/api/ping")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "db": "ok", "ai_provider": "heuristico", "items": 0}


def test_items_sorted_and_default_week(client, seeded):
    data = client.get("/api/items").json()
    assert data["week"] == seeded["current"]
    assert data["weeks"] == [seeded["current"], seeded["old"]]
    rel = [i["relevance"] for i in data["items"]]
    assert len(rel) == 3 and rel == sorted(rel, reverse=True)
    assert set(data["items"][0]) >= {"summary_pt", "key_points", "relevance_reason", "summary_method", "week"}


def test_items_filters(client, seeded):
    by_theme = client.get("/api/items", params={"theme": "Cardiologia"}).json()["items"]
    assert [i["source_id"] for i in by_theme] == ["3"]
    old = client.get("/api/items", params={"week": seeded["old"]}).json()
    assert [i["source_id"] for i in old["items"]] == ["4"]
    q = client.get("/api/items", params={"q": "chatbot"}).json()["items"]
    assert [i["source_id"] for i in q] == ["2"]


def test_themes_and_404(client, seeded):
    themes = client.get("/api/themes").json()
    assert sum(t["count"] for t in themes) == 3
    r = client.get("/api/items/9999")
    assert r.status_code == 404 and "não encontrado" in r.json()["detail"]


@pytest.mark.parametrize("kind", ["blog", "legenda", "carrossel"])
def test_draft_lifecycle(client, seeded, kind):
    item_id = client.get("/api/items").json()["items"][0]["id"]
    r = client.post(f"/api/items/{item_id}/drafts", json={"kind": kind})
    assert r.status_code == 201
    d = r.json()
    assert d["kind"] == kind and d["status"] == "rascunho" and "#LAIAS" in d["hashtags"]
    if kind == "carrossel":
        assert 5 <= len(d["slides"]) <= 7
    else:
        assert d["slides"] is None
    if kind == "legenda":
        assert len(d["content"]) <= 2200 and "Link na bio" in d["content"]

    p = client.patch(f"/api/drafts/{d['id']}", json={"content": "editado", "status": "revisado"})
    assert p.status_code == 200 and p.json()["content"] == "editado" and p.json()["status"] == "revisado"
    assert len(client.get("/api/drafts", params={"item_id": item_id, "status": "revisado"}).json()) == 1

    assert client.delete(f"/api/drafts/{d['id']}").status_code == 204
    assert client.get("/api/drafts").json() == []
    assert client.delete(f"/api/drafts/{d['id']}").status_code == 404


def test_slides_patch_rejected_for_blog(client, seeded):
    item_id = client.get("/api/items").json()["items"][0]["id"]
    d = client.post(f"/api/items/{item_id}/drafts", json={"kind": "blog"}).json()
    assert client.patch(f"/api/drafts/{d['id']}", json={"slides": ["a"]}).status_code == 422


class FakeCollector:
    def __init__(self, fail=False):
        self.fail = fail

    def collect(self, days, max_results):
        if self.fail:
            raise CollectorError("PubMed: tempo esgotado.")
        return [RawItem("pubmed", "42", "https://x/42", "AI in radiology imaging", "Imaging study.")]


def _sources(monkeypatch, session_factory, fail=False):
    from app.models import Source

    with session_factory() as db:
        if not db.get(Source, "pubmed"):
            db.add(Source(id="pubmed", name="PubMed", type="pubmed", kind="artigo", lang="en", weight=18,
                          ai_health=True, enabled=True, url="", channel_id=""))
            db.commit()
    monkeypatch.setattr("app.services.build_collector", lambda c: FakeCollector(fail))


def test_collect_dedupes_and_records_errors(client, monkeypatch, session_factory):
    _sources(monkeypatch, session_factory)
    first = client.post("/api/scan", json={}).json()
    second = client.post("/api/collect", json={}).json()
    assert (first["found"], first["new"], first["sources_ok"]) == (1, 1, 1)
    assert (second["found"], second["new"]) == (1, 0)
    item = client.get("/api/items").json()["items"][0]
    assert (item["kind"], item["source_name"], item["mentions"]) == ("artigo", "PubMed", 1)

    _sources(monkeypatch, session_factory, fail=True)
    bad = client.post("/api/collect", json={}).json()
    assert bad["sources_error"] == 1 and "PubMed" in bad["runs"][0]["error"]
    runs = client.get("/api/runs").json()
    assert [r["id"] for r in runs] == sorted((r["id"] for r in runs), reverse=True) and len(runs) == 3

    src = client.get("/api/sources").json()
    assert src[0]["id"] == "pubmed" and src[0]["last_status"] == "erro"
    assert client.post("/api/collect", json={"source": "nao-existe"}).status_code == 400
    assert client.post("/api/scan", json={"source": "nao-existe"}).status_code == 400


def test_items_cap_per_outlet_and_kind_filter(client, session_factory):
    from app.services import build_item

    with session_factory() as s:
        for i in range(6):
            s.add(build_item(RawItem("g", str(i), "u", f"AI tool for hospital patients number {i}", "",
                                     source_name="G1", kind="noticia", lang="pt")))
        s.add(build_item(RawItem("yt", "v", "u", "AI in medicine explained", "", source_name="Canal",
                                 kind="video")))
        s.commit()
    data = client.get("/api/items").json()
    assert data["total_collected"] == 7 and data["sources_count"] == 2
    assert sum(i["source_name"] == "G1" for i in data["items"]) == 4  # limite por veículo
    assert len(client.get("/api/items", params={"q": "hospital"}).json()["items"]) == 6  # busca sem limite
    assert [i["kind"] for i in client.get("/api/items", params={"kind": "video"}).json()["items"]] == ["video"]


def test_kind_quotas_keep_the_mix(client, session_factory):
    from app.services import build_item

    with session_factory() as s:
        for i in range(20):  # muitos artigos fortes, de veículos diferentes
            s.add(build_item(RawItem("pm", str(i), "u", f"Large language model trial in hospital patients {i}",
                                     "Randomized clinical trial in Brazil.", source_name=f"J{i}", kind="artigo")))
        for i in range(3):
            s.add(build_item(RawItem("yt", f"v{i}", "u", f"AI in medicine explained {i}", "", source_name=f"C{i}",
                                     kind="video")))
        s.commit()
    items = client.get("/api/items", params={"limit": 10}).json()["items"]
    kinds = [i["kind"] for i in items]
    # Cota de vídeo (20%) e o resto completa com artigos; o 3º vídeo empata com o último destaque e entra junto.
    assert kinds.count("artigo") == 8 and kinds.count("video") == 3 and len(items) == 11
    rel = [i["relevance"] for i in items]
    assert rel == sorted(rel, reverse=True)
