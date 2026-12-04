"""Etapa de IA da semana: reavaliar o topo (app/ai/review.py) e resumir os destaques que saírem.

Roda depois da varredura (em segundo plano) ou à mão:
    uv run python -m app.ai.enrich            # semana atual
    uv run python -m app.ai.enrich 2026-W49   # outra semana
"""
import logging
import sys
import time
from collections.abc import Callable

from sqlalchemy.orm import Session

from app.ai.llm import LLMError
from app.highlights import week_highlights
from app.models import iso_week, utcnow

log = logging.getLogger(__name__)

MIN_TEXT = 80  # itens sem texto (só título) ficam com o resumo heurístico: a IA inventaria o resto
PAUSE = 4.5  # segundos entre pedidos, para ficar abaixo de ~15 pedidos/minuto do plano grátis


def enrich_week(db: Session, summarizer, week: str, sleep: Callable[[float], None] = time.sleep) -> dict:
    """Garante que os destaques da semana — a mesma lista da tela — tenham resumo da IA.

    Uma varredura nova pode mudar os destaques: os que entram ganham resumo, os que já tinham
    ficam como estão. Itens sem texto ficam com o resumo automático. No máximo 30 pedidos por rodada.
    """
    top = [it for it in week_highlights(db, week) if len(it.abstract or "") >= MIN_TEXT]
    candidates = [it for it in top if it.summary_method != "llm"]
    done = len(top) - len(candidates)
    ok = failed = 0
    for n, it in enumerate(candidates):
        if n:
            sleep(PAUSE)
        try:
            it.summary_pt, it.key_points = summarizer.summarize_item(it)
        except LLMError as e:
            failed += 1
            log.warning("IA não resumiu o item %s: %s", it.id, e)
            if failed >= 3:  # cota esgotada ou serviço fora: tenta de novo na próxima varredura
                break
            continue
        it.summary_method = "llm"
        db.commit()
        ok += 1
    return {"week": week, "summarized": ok, "failed": failed, "already": done}


def run_ai_week(db: Session, week: str) -> dict | None:
    """As duas etapas da IA, em ordem: reavaliar o topo (veto + nota) e resumir os destaques que saírem."""
    from app.ai import get_llm_reviewer, get_llm_summarizer
    from app.ai.review import review_week

    reviewer = get_llm_reviewer()
    if reviewer is None:
        return None
    review = review_week(db, reviewer, week)
    summaries = enrich_week(db, get_llm_summarizer(), week)
    return {"review": review, "summaries": summaries}


def enrich_in_background(week: str | None = None) -> None:
    """Tarefa de segundo plano da rota /scan: abre a própria sessão e nunca derruba nada."""
    from app.db import SessionLocal

    try:
        with SessionLocal() as db:
            result = run_ai_week(db, week or iso_week(utcnow()))
        log.info("IA da semana: %s", result)
    except Exception:  # noqa: BLE001 - falha da IA não pode afetar o Radar
        log.exception("Falha na etapa de IA da semana.")


if __name__ == "__main__":
    from app.db import SessionLocal

    with SessionLocal() as db:
        result = run_ai_week(db, sys.argv[1] if len(sys.argv) > 1 else iso_week(utcnow()))
    if result is None:
        sys.exit("AI_PROVIDER=heuristico: não há IA configurada (veja docs/ia.md).")
    print(result)
