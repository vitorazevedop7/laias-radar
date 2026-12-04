"""Varredura multifonte: busca, filtra, junta duplicatas, dá nota e grava."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import get_ai
from app.ai.base import RawItem
from app.collectors import CollectorError, build_collector
from app.collectors.base import Collector
from app.models import CollectionRun, Item, iso_week, utcnow
from app.sources import SourceConfig, db_sources
from app.topics import dedupe_key, is_relevant_topic, lead

DEDUPE_WINDOW = timedelta(days=21)
NEWSY = ("noticia", "video")


def build_item(raw: RawItem, collected_at: datetime | None = None) -> Item:
    summarizer, _ = get_ai()
    s = summarizer.summarize(raw)
    when = collected_at or utcnow()
    return Item(
        source=raw.source, source_id=raw.source_id, source_name=raw.source_name or raw.source, kind=raw.kind,
        lang=raw.lang, url=raw.url, image_url=raw.image_url, title=raw.title, abstract=raw.abstract,
        dedupe_key=_key(raw.title), mentions=raw.mentions, seen_in=[raw.source_name or raw.source],
        summary_pt=s.summary_pt, key_points=s.key_points, theme=s.theme, relevance=s.relevance,
        relevance_reason=s.relevance_reason, authors=raw.authors[:6], journal=raw.journal,
        published_at=raw.published_at, collected_at=when, week=iso_week(when), summary_method=s.method,
    )


def _key(title: str) -> str:
    key = dedupe_key(title)
    return key if len(key.split()) >= 4 else ""  # títulos curtos ("Episódio 5") não servem de chave


def source_index(db: Session) -> dict[str, SourceConfig]:
    return {s.id: s for s in db_sources(db)}


def item_to_raw(it: Item, cfg: SourceConfig | None = None) -> RawItem:
    """Reconstrói o item bruto a partir do que está salvo (para recalcular a nota)."""
    return RawItem(
        source=it.source, source_id=it.source_id, url=it.url, title=it.title, abstract=it.abstract or "",
        authors=list(it.authors or []), journal=it.journal, published_at=it.published_at,
        source_name=it.source_name, kind=it.kind, lang=it.lang, image_url=it.image_url,
        source_weight=cfg.weight if cfg else 10, on_topic=cfg.ai_health if cfg else False,
        mentions=it.mentions or 1,
    )


def apply_summary(it: Item, raw: RawItem) -> None:
    summarizer, _ = get_ai()
    r = summarizer.summarize(raw)
    it.theme, it.relevance, it.relevance_reason = r.theme, r.relevance, r.relevance_reason
    if it.summary_method != "llm":  # resumo escrito pela IA não é trocado pelo heurístico ao recalcular a nota
        it.summary_pt, it.key_points, it.summary_method = r.summary_pt, r.key_points, r.method


def stamp(raw: RawItem, cfg: SourceConfig) -> RawItem:
    """Garante os metadados da fonte em cada item (coletores podem trazer só parte)."""
    return replace(
        raw, source=cfg.id, source_name=raw.source_name or cfg.name, kind=raw.kind if raw.kind == "preprint" else cfg.kind, source_weight=cfg.weight, on_topic=cfg.ai_health,
    )


@dataclass
class Fetched:
    cfg: SourceConfig
    started_at: datetime
    finished_at: datetime
    raws: list[RawItem] = field(default_factory=list)
    error: str | None = None


def _fetch(cfg: SourceConfig, collector: Collector, days: int, max_results: int) -> Fetched:
    started = datetime.now(UTC)
    try:
        raws = collector.collect(days, max_results)
        return Fetched(cfg, started, datetime.now(UTC), raws)
    except CollectorError as e:
        return Fetched(cfg, started, datetime.now(UTC), error=str(e))
    except Exception:  # noqa: BLE001 - uma fonte quebrada não derruba a varredura
        return Fetched(cfg, started, datetime.now(UTC), error=f"{cfg.name}: erro inesperado ao ler a fonte.")


def run_scan(
    db: Session,
    sources: list[SourceConfig],
    days: int = 7,
    max_per_source: int = 60,
    collectors: dict[str, Collector] | None = None,
    workers: int = 8,
    today: date | None = None,
) -> dict:
    """Varre as fontes em paralelo e grava só o que é sobre IA/tecnologia em saúde, sem duplicatas."""
    collectors = collectors or {}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_fetch, c, collectors.get(c.id) or build_collector(c), days, max_per_source)
                   for c in sources]
        fetched = [f.result() for f in futures]

    now = utcnow()
    oldest = (today or date.today()) - timedelta(days=days)
    recent = db.scalars(select(Item).where(Item.collected_at >= now - DEDUPE_WINDOW, Item.dedupe_key != "")).all()
    by_key: dict[str, Item] = {it.dedupe_key: it for it in recent}
    cfg_by_id = {c.id: c for c in sources}

    runs: list[CollectionRun] = []
    total_found = total_new = 0
    # Fontes de maior peso primeiro: quando há duplicata, o item "principal" é o da fonte mais confiável.
    for f in sorted(fetched, key=lambda x: -x.cfg.weight):
        run = CollectionRun(source=f.cfg.id, started_at=f.started_at, finished_at=f.finished_at)
        if f.error:
            run.status, run.error = "erro", f.error
            runs.append(run)
            continue
        existing = set(db.scalars(select(Item.source_id).where(Item.source == f.cfg.id)))
        new = 0
        for raw in f.raws:
            raw = stamp(raw, f.cfg)
            if raw.source_id in existing:
                continue
            if raw.published_at and raw.published_at < oldest:
                continue
            if not is_relevant_topic(lead(raw.title, raw.abstract), f.cfg.ai_health):
                continue
            existing.add(raw.source_id)
            key = _key(raw.title)
            dup = by_key.get(key) if key else None
            if dup is not None:
                _merge_mention(dup, raw, cfg_by_id.get(dup.source))
                continue
            item = build_item(raw, now)
            db.add(item)
            if key:
                by_key[key] = item
            new += 1
        run.found, run.new, run.status = len(f.raws), new, "ok"
        total_found += len(f.raws)
        total_new += new
        runs.append(run)

    db.add_all(runs)
    db.commit()
    return {
        "found": total_found,
        "new": total_new,
        "sources_ok": sum(r.status == "ok" for r in runs),
        "sources_error": sum(r.status == "erro" for r in runs),
        "runs": sorted(runs, key=lambda r: (r.status != "erro", r.source)),
    }


def _merge_mention(dup: Item, raw: RawItem, dup_cfg: SourceConfig | None) -> None:
    """Mesma história em outro veículo: conta a menção (só notícias/vídeos) e recalcula a nota.

    O mesmo artigo indexado no PubMed e na Europe PMC não é "repercussão", então só junta.
    """
    if raw.kind not in NEWSY or dup.kind not in NEWSY:
        return
    seen = list(dup.seen_in or [dup.source_name])
    if raw.source_name in seen:
        return
    dup.seen_in = [*seen, raw.source_name]
    dup.mentions = len(dup.seen_in)
    if not dup.image_url and raw.image_url:
        dup.image_url = raw.image_url
    apply_summary(dup, item_to_raw(dup, dup_cfg))


def default_sources(db: Session, source: str) -> list[SourceConfig]:
    srcs = db_sources(db, enabled_only=True)
    if source == "all":
        return srcs
    chosen = [s for s in srcs if s.id == source]
    if not chosen:
        raise CollectorError(f"Fonte desconhecida ou desativada: {source}")
    return chosen
