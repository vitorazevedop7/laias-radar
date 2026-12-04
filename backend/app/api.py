from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from app import schemas
from app.ai import get_ai
from app.ai.enrich import enrich_in_background
from app.collectors.base import CollectorError
from app.config import get_settings
from app.db import get_db
from app.models import CollectionRun, Draft, Item, iso_week, utcnow
from app.auth import User, require_admin, require_user
from app.models import Source
from app.services import default_sources, run_scan
from app.source_input import SourceInputError, probe, resolve, safe_client
from app.sources import SourceConfig, unique_source_id

router = APIRouter(prefix="/api", dependencies=[Depends(require_user)])  # tudo aqui exige login
public = APIRouter(prefix="/api")


def _item_or_404(db: Session, item_id: int) -> Item:
    item = db.get(Item, item_id)
    if not item:
        raise HTTPException(404, "Item não encontrado.")
    return item


def _draft_or_404(db: Session, draft_id: int) -> Draft:
    draft = db.get(Draft, draft_id)
    if not draft:
        raise HTTPException(404, "Rascunho não encontrado.")
    return draft


@public.get("/health", response_model=schemas.HealthOut)
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        count, db_status = db.scalar(select(func.count(Item.id))) or 0, "ok"
    except Exception:  # noqa: BLE001
        count, db_status = 0, "erro"
    return {"status": "ok", "db": db_status, "ai_provider": get_settings().ai_provider, "items": count}


def _weeks(db: Session) -> list[str]:
    return list(db.scalars(select(Item.week).distinct().order_by(Item.week.desc())))


# Fração máxima de cada tipo na lista "Todos": artigos não engolem notícias e vídeos.
KIND_SHARE = {"artigo": 0.3, "preprint": 0.1, "noticia": 0.4, "video": 0.2}


def _pick_highlights(rows: list[Item], limit: int, per_source: int | None,
                     kind_share: dict[str, float] | None) -> list[Item]:
    """Os mais relevantes, com limite por veículo e cotas por tipo; vaga que sobra vai para a maior nota."""
    picked: list[Item] = []
    skipped: list[Item] = []
    per: dict[str, int] = {}
    per_kind: dict[str, int] = {}
    for it in rows:
        outlet = it.source_name or it.source
        if per_source is not None and per.get(outlet, 0) >= per_source:
            continue  # diversidade: nenhum veículo domina a lista
        if kind_share is not None and per_kind.get(it.kind, 0) >= round(limit * kind_share.get(it.kind, 1)):
            skipped.append(it)
            continue
        per[outlet] = per.get(outlet, 0) + 1
        per_kind[it.kind] = per_kind.get(it.kind, 0) + 1
        picked.append(it)
        if len(picked) >= limit:
            return picked
    for it in skipped:  # cotas não preenchidas: completa com o que ficou de fora
        outlet = it.source_name or it.source
        if per_source is not None and per.get(outlet, 0) >= per_source:
            continue
        per[outlet] = per.get(outlet, 0) + 1
        picked.append(it)
        if len(picked) >= limit:
            break
    return sorted(picked, key=lambda i: (-i.relevance, i.id))


@router.get("/items", response_model=schemas.ItemsResponse)
def list_items(
    week: str | None = None,
    theme: str | None = None,
    q: str | None = None,
    kind: schemas.ItemKind | None = None,
    limit: int = Query(30, ge=1, le=200),
    per_source: int = Query(4, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Destaques da semana: os mais relevantes, no máximo `per_source` por veículo (sem busca)."""
    weeks = _weeks(db)
    week = week or (weeks[0] if weeks else iso_week(utcnow()))
    in_week = Item.week == week
    total = db.scalar(select(func.count(Item.id)).where(in_week)) or 0
    sources_count = db.scalar(select(func.count(func.distinct(Item.source))).where(in_week)) or 0
    stmt = select(Item).where(in_week)
    if theme:
        stmt = stmt.where(Item.theme == theme)
    if kind:
        stmt = stmt.where(Item.kind == kind)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Item.title.ilike(like), Item.summary_pt.ilike(like), Item.abstract.ilike(like),
                              Item.source_name.ilike(like)))
    rows = db.scalars(stmt.order_by(Item.relevance.desc(), Item.id)).all()
    picked = _pick_highlights(rows, limit, None if q else per_source, None if (q or kind) else KIND_SHARE)
    return {"week": week, "weeks": weeks, "items": picked, "total_collected": total,
            "sources_count": sources_count}


@router.get("/items/{item_id}", response_model=schemas.ItemOut)
def get_item(item_id: int, db: Session = Depends(get_db)):
    return _item_or_404(db, item_id)


@router.get("/themes", response_model=list[schemas.ThemeCount])
def themes(week: str | None = None, db: Session = Depends(get_db)):
    week = week or next(iter(_weeks(db)), None)
    rows = db.execute(
        select(Item.theme, func.count(Item.id)).where(Item.week == week).group_by(Item.theme)
        .order_by(func.count(Item.id).desc(), Item.theme)
    ).all()
    return [{"theme": t, "count": c} for t, c in rows]


# "/scan" é a rota usada pela tela: bloqueadores de anúncio barram URLs terminadas em "/collect"
# (padrão de rastreadores como o Google Analytics). "/collect" fica como apelido para scripts e cron.
@router.post("/scan", response_model=schemas.CollectSummary)
@router.post("/collect", response_model=schemas.CollectSummary, include_in_schema=False)
def collect(body: schemas.CollectIn, background: BackgroundTasks, db: Session = Depends(get_db)):
    """Varre todas as fontes ativas (ou uma só) e grava o que for sobre IA/tecnologia em saúde.

    Com a IA ligada, os resumos dos itens do topo são escritos depois, em segundo plano.
    """
    try:
        sources = default_sources(db, body.source)
    except CollectorError as e:
        raise HTTPException(400, str(e)) from e
    except (OSError, ValueError) as e:
        raise HTTPException(500, f"Não foi possível ler a lista de fontes: {e}") from e
    result = run_scan(db, sources, body.days, body.max_results)
    if get_settings().ai_provider.lower() != "heuristico":
        background.add_task(enrich_in_background)
    return result


def _source_out(src: Source, run: CollectionRun | None) -> dict:
    return {
        "id": src.id, "name": src.name, "type": src.type, "kind": src.kind, "lang": src.lang,
        "weight": src.weight, "ai_health": src.ai_health, "enabled": src.enabled, "url": src.url,
        "channel_id": src.channel_id, "last_count": run.found if run else None,
        "last_status": run.status if run else None, "last_error": run.error if run else None,
    }


def _last_run(db: Session, source_id: str) -> CollectionRun | None:
    return db.scalars(select(CollectionRun).where(CollectionRun.source == source_id)
                      .order_by(CollectionRun.id.desc()).limit(1)).first()


def _source_or_404(db: Session, source_id: str) -> Source:
    src = db.get(Source, source_id)
    if not src:
        raise HTTPException(404, "Fonte não encontrada.")
    return src


@router.get("/sources", response_model=list[schemas.SourceOut])
def sources(db: Session = Depends(get_db)):
    """Fontes da varredura com o resultado da última varredura de cada uma."""
    last: dict[str, CollectionRun] = {}
    for run in db.scalars(select(CollectionRun).order_by(CollectionRun.id.desc()).limit(3000)):
        last.setdefault(run.source, run)
    rows = db.scalars(select(Source).order_by(Source.weight.desc(), Source.name)).all()
    return [_source_out(s, last.get(s.id)) for s in rows]


def _probe(body: schemas.SourceProbeIn, name: str = "") -> tuple[SourceConfig, dict]:
    with safe_client() as client:
        try:
            url, channel_id = resolve(body.type, body.address, body.lang, client)
            kind = "video" if body.type == "youtube" else "noticia"
            cfg = SourceConfig(id="teste", name=name or "Nova fonte", type=body.type, kind=kind, lang=body.lang,
                               ai_health=body.ai_health, url=url, channel_id=channel_id)
            return cfg, probe(cfg, client)
        except SourceInputError as e:
            raise HTTPException(422, str(e)) from e


@router.post("/sources/test", response_model=schemas.SourceProbeOut)
def test_source(body: schemas.SourceProbeIn, _: User = Depends(require_admin)):
    """Mostra o que a fonte traria (sem salvar): quantos itens, quantos sobre o assunto, exemplos."""
    return _probe(body)[1]


@router.post("/sources", response_model=schemas.SourceOut, status_code=201)
def create_source(body: schemas.SourceCreate, user: User = Depends(require_admin), db: Session = Depends(get_db)):
    cfg, _ = _probe(body, body.name)  # só salva fonte que funciona
    dup = db.scalars(select(Source).where(Source.type == cfg.type, Source.url == cfg.url,
                                          Source.channel_id == cfg.channel_id)).first()
    if dup:
        raise HTTPException(409, f"Essa fonte já existe: {dup.name}.")
    prefix = {"youtube": "yt-", "google_news": "gn-"}.get(cfg.type, "")
    src = Source(id=unique_source_id(db, body.name, prefix), name=body.name.strip(), type=cfg.type,
                 kind="video" if cfg.type == "youtube" else body.kind, lang=body.lang, weight=body.weight,
                 ai_health=body.ai_health, enabled=True, url=cfg.url, channel_id=cfg.channel_id,
                 created_by=user.email)
    db.add(src)
    db.commit()
    return _source_out(src, None)


@router.patch("/sources/{source_id}", response_model=schemas.SourceOut)
def patch_source(source_id: str, body: schemas.SourcePatch, _: User = Depends(require_admin),
                 db: Session = Depends(get_db)):
    src = _source_or_404(db, source_id)
    for field, value in body.model_dump(exclude_none=True).items():
        setattr(src, field, value.strip() if isinstance(value, str) and field == "name" else value)
    src.updated_at = utcnow()
    db.commit()
    return _source_out(src, _last_run(db, src.id))


@router.delete("/sources/{source_id}", status_code=204)
def delete_source(source_id: str, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Remove a fonte da varredura. Itens já coletados dela continuam no radar."""
    db.delete(_source_or_404(db, source_id))
    db.commit()
    return Response(status_code=204)


@router.get("/runs", response_model=list[schemas.RunOut])
def runs(limit: int = Query(10, ge=1, le=100), db: Session = Depends(get_db)):
    return db.scalars(select(CollectionRun).order_by(CollectionRun.id.desc()).limit(limit)).all()


@router.post("/items/{item_id}/drafts", response_model=schemas.DraftOut, status_code=201)
def create_draft(item_id: int, body: schemas.DraftCreate, db: Session = Depends(get_db)):
    item = _item_or_404(db, item_id)
    _, writer = get_ai()
    c = writer.write(item, body.kind)
    draft = Draft(item_id=item.id, kind=body.kind, title=c.title, content=c.content,
                  slides=c.slides, hashtags=c.hashtags)
    db.add(draft)
    db.commit()
    return draft


@router.get("/drafts", response_model=list[schemas.DraftOut])
def list_drafts(item_id: int | None = None, status: schemas.DraftStatus | None = None,
                db: Session = Depends(get_db)):
    stmt = select(Draft)
    if item_id is not None:
        stmt = stmt.where(Draft.item_id == item_id)
    if status:
        stmt = stmt.where(Draft.status == status)
    return db.scalars(stmt.order_by(Draft.created_at.desc(), Draft.id.desc())).all()


@router.patch("/drafts/{draft_id}", response_model=schemas.DraftOut)
def patch_draft(draft_id: int, body: schemas.DraftPatch, db: Session = Depends(get_db)):
    draft = _draft_or_404(db, draft_id)
    data = body.model_dump(exclude_none=True)
    if "slides" in data and draft.kind != "carrossel":
        raise HTTPException(422, "Somente rascunhos do tipo carrossel têm slides.")
    for field, value in data.items():
        setattr(draft, field, value)
    draft.updated_at = utcnow()
    db.commit()
    return draft


@router.delete("/drafts/{draft_id}", status_code=204)
def delete_draft(draft_id: int, db: Session = Depends(get_db)):
    db.delete(_draft_or_404(db, draft_id))
    db.commit()
    return Response(status_code=204)
