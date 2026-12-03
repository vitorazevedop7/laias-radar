from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from app import schemas
from app.ai import get_ai
from app.collectors.base import CollectorError
from app.config import get_settings
from app.db import get_db
from app.models import CollectionRun, Draft, Item, iso_week, utcnow
from app.auth import require_user
from app.services import default_sources, run_scan
from app.sources import load_sources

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


@router.post("/collect", response_model=schemas.CollectSummary)
def collect(body: schemas.CollectIn, db: Session = Depends(get_db)):
    """Varre todas as fontes ativas (ou uma só) e grava o que for sobre IA/tecnologia em saúde."""
    try:
        sources = default_sources(body.source)
    except CollectorError as e:
        raise HTTPException(400, str(e)) from e
    except (OSError, ValueError) as e:
        raise HTTPException(500, f"Não foi possível ler a lista de fontes: {e}") from e
    return run_scan(db, sources, body.days, body.max_results)


@router.get("/sources", response_model=list[schemas.SourceOut])
def sources(db: Session = Depends(get_db)):
    """Fontes do sources.yaml com o resultado da última varredura de cada uma."""
    last: dict[str, CollectionRun] = {}
    for run in db.scalars(select(CollectionRun).order_by(CollectionRun.id.desc()).limit(2000)):
        last.setdefault(run.source, run)
    out = []
    for s in load_sources():
        run = last.get(s.id)
        out.append({
            "id": s.id, "name": s.name, "type": s.type, "kind": s.kind, "lang": s.lang, "weight": s.weight,
            "enabled": s.enabled, "last_count": run.found if run else None,
            "last_status": run.status if run else None, "last_error": run.error if run else None,
        })
    return out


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
