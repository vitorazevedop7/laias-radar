from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from app import schemas
from app.ai import get_ai
from app.collectors.base import CollectorError
from app.collectors.pubmed import get_collector
from app.config import get_settings
from app.db import get_db
from app.models import CollectionRun, Draft, Item, iso_week, utcnow
from app.services import run_collection

router = APIRouter(prefix="/api")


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


@router.get("/health", response_model=schemas.HealthOut)
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        count, db_status = db.scalar(select(func.count(Item.id))) or 0, "ok"
    except Exception:  # noqa: BLE001
        count, db_status = 0, "erro"
    return {"status": "ok", "db": db_status, "ai_provider": get_settings().ai_provider, "items": count}


def _weeks(db: Session) -> list[str]:
    return list(db.scalars(select(Item.week).distinct().order_by(Item.week.desc())))


@router.get("/items", response_model=schemas.ItemsResponse)
def list_items(
    week: str | None = None,
    theme: str | None = None,
    q: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    weeks = _weeks(db)
    week = week or (weeks[0] if weeks else iso_week(utcnow()))
    stmt = select(Item).where(Item.week == week)
    if theme:
        stmt = stmt.where(Item.theme == theme)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Item.title.ilike(like), Item.summary_pt.ilike(like), Item.abstract.ilike(like)))
    items = db.scalars(stmt.order_by(Item.relevance.desc(), Item.id).limit(limit)).all()
    return {"week": week, "weeks": weeks, "items": items}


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


@router.post("/collect", response_model=schemas.RunOut)
def collect(body: schemas.CollectIn, db: Session = Depends(get_db)):
    try:
        collector = get_collector(body.source)
    except CollectorError as e:
        raise HTTPException(400, str(e)) from e
    return run_collection(db, collector, body.days, body.max_results)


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
