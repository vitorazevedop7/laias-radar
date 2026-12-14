"""Reavaliação pela IA dos itens do topo (veto + nota) e escolha dos destaques com empates."""
import json
from types import SimpleNamespace

import httpx
from sqlalchemy import select

from app.ai.base import RawItem
from app.ai.llm import LLMClient, LLMError, LLMReviewer
from app.ai.review import review_week
from app.highlights import MAX_TIES, pick_highlights
from app.models import Item
from app.services import build_item


def no_wait(_):
    return None


def client_replying(payload: dict) -> LLMClient:
    def handler(request):
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(payload)}}]})

    return LLMClient("https://ia.test/v1", "k", "m", transport=httpx.MockTransport(handler), retries=0,
                     sleep=no_wait)


def item(id, title="Large language model study", source="J", kind="artigo", relevance=50, **kw):
    base = dict(id=id, title=title, source_name=source, source="s", kind=kind, abstract="texto",
                relevance=relevance, ai_relevant=None, ai_score=None)
    base.update(kw)
    it = SimpleNamespace(**base)
    it.score = it.ai_score if it.ai_score is not None else it.relevance
    return it


def test_reviewer_keeps_only_answers_that_match_the_batch():
    batch = [item(1, "Deep learning in radiology"), item(2, "Chatbot for medical students")]
    reply = {"itens": [
        {"id": 1, "inicio_titulo": "Deep learning in", "relevante": True, "nota": 88, "motivo": "Ótimo"},
        {"id": 2, "inicio_titulo": "Moro anuncia secretários", "relevante": False, "nota": 5, "motivo": "?"},
        # ↑ título trocado
        {"id": 99, "inicio_titulo": "Outro", "relevante": True, "nota": 70, "motivo": "?"},  # fora do lote
    ]}
    out = LLMReviewer(client_replying(reply)).review(batch)
    assert out == {1: (True, 88, "Ótimo")}


def test_rejected_items_leave_highlights_and_ai_score_rules():
    rows = [item(1, relevance=90, ai_relevant=False, ai_score=5),  # IA vetou
            item(2, relevance=60, source="A", ai_relevant=True, ai_score=95),  # IA subiu
            item(3, relevance=80, source="B")]  # não avaliado: vale a regra
    picked = pick_highlights(rows, 2, 4, None)
    assert [i.id for i in picked] == [2, 3]


def test_ties_at_the_cutoff_all_enter():
    rows = [item(1, source="A", relevance=90)] + [item(i, source=f"S{i}", relevance=70) for i in range(2, 6)]
    picked = pick_highlights(rows, 2, 4, None)
    assert [i.id for i in picked] == [1, 2, 3, 4, 5]  # os 4 empatados em 70 entram juntos
    many = [item(i, source=f"S{i}", relevance=70) for i in range(1, 40)]
    assert len(pick_highlights(many, 5, 4, None)) == 5 + MAX_TIES


class FakeReviewer:
    def __init__(self, fail=False):
        self.batches: list[list[int]] = []
        self.fail = fail

    def review(self, items):
        self.batches.append([i.id for i in items])
        if self.fail:
            raise LLMError("cota")
        return {i.id: ("Moro" not in i.title, 40 if "Moro" in i.title else 90, "motivo") for i in items}


def test_review_week_judges_top_items_once_and_applies_veto(client, session_factory, seeded):
    with session_factory() as db:
        db.add(build_item(RawItem("x", "moro", "https://x/moro", "Moro anuncia secretário de IA na saúde",
                                  "Large language model hospital Brazil SUS. " * 3, source_name="G1",
                                  kind="noticia", lang="pt")))
        db.commit()
        fake = FakeReviewer()
        result = review_week(db, fake, seeded["current"], sleep=no_wait)
        assert result["reviewed"] == 4 and result["rejected"] == 1
        again = FakeReviewer()
        assert review_week(db, again, seeded["current"], sleep=no_wait)["already"] == 4 and again.batches == []
        moro = db.scalars(select(Item).where(Item.source_id == "moro")).one()
        assert moro.ai_relevant is False
    shown = client.get("/api/items").json()["items"]
    assert "moro" not in {i["source_id"] for i in shown}
    assert all(i["score"] == 90 for i in shown)
    found = client.get("/api/items", params={"q": "Moro"}).json()["items"]  # a busca ainda acha
    assert [i["source_id"] for i in found] == ["moro"]


def test_review_week_stops_after_three_failed_batches(session_factory, seeded):
    with session_factory() as db:
        for n in range(40):
            db.add(build_item(RawItem("x", f"n{n}", f"https://x/{n}", f"LLM in clinical care {n}", "texto",
                                      source_name=f"V{n}")))
        db.commit()
        fake = FakeReviewer(fail=True)
        result = review_week(db, fake, seeded["current"], sleep=no_wait)
        assert result["failed_batches"] == 3 and len(fake.batches) == 3 and result["reviewed"] == 0


def test_review_week_also_judges_highlights_outside_the_top(session_factory, seeded, monkeypatch):
    monkeypatch.setattr("app.ai.review.REVIEW_TOP", 2)
    with session_factory() as db:
        db.add(build_item(RawItem("yt", "vid", "https://y/1", "AI in medicine explained", "",
                                  source_name="Canal", kind="video")))  # nota baixa, mas entra pela cota de vídeo
        db.commit()
        fake = FakeReviewer()
        review_week(db, fake, seeded["current"], sleep=no_wait)
        vid = db.scalars(select(Item).where(Item.source_id == "vid")).one()
        assert vid.ai_relevant is True and len(fake.batches) == 2


def test_review_week_judges_new_highlights_even_when_top_is_done(session_factory, seeded, monkeypatch):
    monkeypatch.setattr("app.ai.review.REVIEW_TOP", 2)
    with session_factory() as db:
        review_week(db, FakeReviewer(), seeded["current"], sleep=no_wait)  # topo já avaliado
        db.add(build_item(RawItem("yt", "vid2", "https://y/2", "AI in medicine explained again", "",
                                  source_name="Canal", kind="video")))
        db.commit()
        fake = FakeReviewer()
        review_week(db, fake, seeded["current"], sleep=no_wait)
        assert any(db.get(Item, i).source_id == "vid2" for b in fake.batches for i in b)
