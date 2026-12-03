from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import get_ai
from app.ai.base import RawItem
from app.collectors.base import Collector, CollectorError
from app.models import CollectionRun, Item, iso_week, utcnow


def build_item(raw: RawItem, collected_at: datetime | None = None) -> Item:
    summarizer, _ = get_ai()
    s = summarizer.summarize(raw)
    when = collected_at or utcnow()
    return Item(
        source=raw.source, source_id=raw.source_id, url=raw.url, title=raw.title, abstract=raw.abstract,
        summary_pt=s.summary_pt, key_points=s.key_points, theme=s.theme, relevance=s.relevance,
        relevance_reason=s.relevance_reason, authors=raw.authors[:6], journal=raw.journal,
        published_at=raw.published_at, collected_at=when, week=iso_week(when), summary_method=s.method,
    )


def run_collection(db: Session, collector: Collector, days: int, max_results: int) -> CollectionRun:
    run = CollectionRun(source=collector.source, started_at=utcnow())
    db.add(run)
    db.commit()
    try:
        raws = collector.collect(days, max_results)
        existing = set(db.scalars(select(Item.source_id).where(Item.source == collector.source)))
        fresh = [r for r in raws if r.source_id not in existing]
        for raw in fresh:
            db.add(build_item(raw))
        run.found, run.new, run.status = len(raws), len(fresh), "ok"
    except CollectorError as e:
        db.rollback()
        run.status, run.error = "erro", str(e)
    except Exception:  # noqa: BLE001 - nunca derrubar a API por falha de coleta
        db.rollback()
        run.status, run.error = "erro", "Erro inesperado durante a coleta."
    run.finished_at = datetime.now(UTC)
    db.add(run)
    db.commit()
    return run
