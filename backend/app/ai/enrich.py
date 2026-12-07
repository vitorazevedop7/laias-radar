"""Etapa de IA da semana: reavaliar o topo (app/ai/review.py) e resumir os destaques que saírem.

Roda depois da varredura (em segundo plano) ou à mão:
    uv run python -m app.ai.enrich            # semana atual
    uv run python -m app.ai.enrich 2026-W49   # outra semana
"""
import logging
import sys
import threading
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


def run_ai_week(db: Session, week: str, on_phase: Callable[[str], None] = lambda _: None) -> dict | None:
    """As duas etapas da IA, em ordem: reavaliar o topo (veto + nota) e resumir os destaques que saírem."""
    from app.ai import get_llm_reviewer, get_llm_summarizer
    from app.ai.review import review_week

    reviewer = get_llm_reviewer()
    if reviewer is None:
        return None
    on_phase("revisando")
    review = review_week(db, reviewer, week)
    on_phase("resumindo")
    summaries = enrich_week(db, get_llm_summarizer(), week)
    return {"review": review, "summaries": summaries}


# Etapa de IA rodando neste servidor (depois do botão "Varrer"), para a tela mostrar o aviso (/api/ai/status).
# Fica em memória: o Render grátis roda um processo só. A rodada do GitHub Actions não aparece aqui.
_lock = threading.Lock()
_job: dict = {"running": False, "phase": "", "started_at": None, "finished_at": None, "ok": None}


def ai_job() -> dict:
    with _lock:
        return dict(_job)


def start_ai_job() -> bool:
    """Reserva a etapa de IA. False se já há uma rodando (dois cliques em "Varrer" não rodam duas)."""
    with _lock:
        if _job["running"]:
            return False
        _job.update(running=True, phase="na fila", started_at=utcnow(), finished_at=None, ok=None)
        return True


def _set_phase(phase: str) -> None:
    with _lock:
        _job["phase"] = phase


def enrich_in_background(week: str | None = None, claimed: bool = False) -> None:
    """Tarefa de segundo plano da rota /scan: abre a própria sessão e nunca derruba nada."""
    from app.db import SessionLocal

    if not claimed and not start_ai_job():
        log.info("Etapa de IA já está rodando; esta chamada foi ignorada.")
        return
    ok = False
    try:
        with SessionLocal() as db:
            result = run_ai_week(db, week or iso_week(utcnow()), on_phase=_set_phase)
        log.info("IA da semana: %s", result)
        ok = True
    except Exception:  # noqa: BLE001 - falha da IA não pode afetar o Radar
        log.exception("Falha na etapa de IA da semana.")
    finally:
        with _lock:
            _job.update(running=False, phase="", finished_at=utcnow(), ok=ok)


def week_ai_progress(db: Session, week: str) -> dict:
    """Quanto dos destaques da semana a IA já reavaliou e resumiu (lido do banco: vale também para o GitHub Actions)."""
    top = week_highlights(db, week)
    with_text = [it for it in top if len(it.abstract or "") >= MIN_TEXT]
    return {
        "week": week,
        "highlights": len(top),
        "reviewed": sum(it.ai_score is not None for it in top),
        "eligible": len(with_text),
        "summarized": sum(it.summary_method == "llm" for it in with_text),
    }


if __name__ == "__main__":
    from app.db import SessionLocal

    with SessionLocal() as db:
        result = run_ai_week(db, sys.argv[1] if len(sys.argv) > 1 else iso_week(utcnow()))
    if result is None:
        sys.exit("AI_PROVIDER=heuristico: não há IA configurada (veja docs/ia.md).")
    print(result)
