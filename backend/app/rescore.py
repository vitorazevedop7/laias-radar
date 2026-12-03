"""Reprocessa resumo, tema e relevância dos itens salvos com o provedor de IA atual.

Útil quando a heurística muda ou quando um provedor de IA for escolhido:
    uv run python -m app.rescore
"""

from sqlalchemy import select

from app.ai import get_ai
from app.ai.base import RawItem
from app.db import SessionLocal, init_db
from app.models import Item


def rescore() -> int:
    init_db()
    summarizer, _ = get_ai()
    with SessionLocal() as db:
        items = db.scalars(select(Item)).all()
        for it in items:
            r = summarizer.summarize(
                RawItem(
                    source=it.source,
                    source_id=it.source_id,
                    url=it.url,
                    title=it.title,
                    abstract=it.abstract or "",
                    authors=list(it.authors or []),
                    journal=it.journal,
                    published_at=it.published_at,
                )
            )
            it.summary_pt, it.key_points, it.theme = r.summary_pt, r.key_points, r.theme
            it.relevance, it.relevance_reason, it.summary_method = r.relevance, r.relevance_reason, r.method
        db.commit()
        return len(items)


if __name__ == "__main__":
    print(f"{rescore()} itens reprocessados.")
