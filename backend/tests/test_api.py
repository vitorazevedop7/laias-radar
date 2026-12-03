import pytest

from app.ai.base import RawItem
from app.collectors.base import CollectorError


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
    source = "pubmed"

    def __init__(self, fail=False):
        self.fail = fail

    def collect(self, days, max_results):
        if self.fail:
            raise CollectorError("Tempo esgotado ao consultar o PubMed.")
        return [RawItem("pubmed", "42", "https://x/42", "AI in radiology imaging", "Imaging study.")]


def test_collect_dedupes_and_records_errors(client, monkeypatch):
    monkeypatch.setattr("app.api.get_collector", lambda s: FakeCollector())
    first = client.post("/api/collect", json={}).json()
    second = client.post("/api/collect", json={}).json()
    assert (first["found"], first["new"], first["status"]) == (1, 1, "ok")
    assert (second["found"], second["new"]) == (1, 0)

    monkeypatch.setattr("app.api.get_collector", lambda s: FakeCollector(fail=True))
    bad = client.post("/api/collect", json={}).json()
    assert bad["status"] == "erro" and "PubMed" in bad["error"]
    runs = client.get("/api/runs").json()
    assert [r["id"] for r in runs] == sorted((r["id"] for r in runs), reverse=True) and len(runs) == 3
