"""Reprocessa resumo, tema e relevância dos itens salvos com o provedor de IA atual.

Útil quando a heurística, os pesos das fontes (sources.yaml) ou o provedor de IA mudam:
    uv run python -m app.rescore
"""

from sqlalchemy import select

from app.db import SessionLocal, init_db
from app.models import Item
from app.services import _key, apply_summary, item_to_raw, source_index


def rescore() -> int:
    init_db()
    with SessionLocal() as db:
        sources = source_index(db)
        items = db.scalars(select(Item)).all()
        for it in items:
            if not it.dedupe_key:  # itens da v0.1, de antes da deduplicação
                it.dedupe_key = _key(it.title)
            if not it.seen_in:
                it.seen_in = [it.source_name or it.source]
            apply_summary(it, item_to_raw(it, sources.get(it.source)))
        db.commit()
        return len(items)


if __name__ == "__main__":
    print(f"{rescore()} itens reprocessados.")
