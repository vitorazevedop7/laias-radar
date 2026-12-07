"""Rodada semanal completa, sem servidor ligado: varre as fontes e roda a etapa de IA da semana.

É o que o GitHub Actions executa toda segunda (.github/workflows/weekly.yml), direto no banco (Neon).
À mão: `uv run python -m app.weekly`. O botão "Varrer as fontes agora" da tela faz o mesmo pela API.
"""
import logging
import sys

from app.ai.enrich import run_ai_week
from app.db import SessionLocal, init_db
from app.models import iso_week, utcnow
from app.services import default_sources, run_scan
from app.sources import seed_sources

log = logging.getLogger("laias")


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    init_db()  # banco novo ou com migração pendente
    with SessionLocal() as db:
        seed_sources(db)
        sources = default_sources(db, "all")
        scan = run_scan(db, sources)
        print(f"Varredura: {scan}", flush=True)
        try:
            ai = run_ai_week(db, iso_week(utcnow()))
        except Exception:  # noqa: BLE001 - a varredura já foi gravada; a IA tenta de novo na próxima
            log.exception("Falha na etapa de IA da semana.")
            return 1
    print(f"IA: {ai if ai is not None else 'desligada (AI_PROVIDER=heuristico)'}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
