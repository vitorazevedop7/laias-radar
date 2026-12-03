from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DraftKind = Literal["blog", "legenda", "carrossel"]
DraftStatus = Literal["rascunho", "revisado", "aprovado"]


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source: Literal["pubmed"]
    source_id: str
    url: str
    title: str
    summary_pt: str
    key_points: list[str]
    theme: str
    relevance: int
    relevance_reason: str
    authors: list[str]
    journal: str | None
    published_at: date | None
    collected_at: datetime
    week: str
    summary_method: Literal["heuristico", "llm"]


class ItemsResponse(BaseModel):
    week: str
    weeks: list[str]
    items: list[ItemOut]


class ThemeCount(BaseModel):
    theme: str
    count: int


class HealthOut(BaseModel):
    status: str
    db: Literal["ok", "erro"]
    ai_provider: str
    items: int


class CollectIn(BaseModel):
    source: Literal["pubmed"] = "pubmed"
    days: int = Field(7, ge=1, le=365)
    max_results: int = Field(40, ge=1, le=200)


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source: str
    started_at: datetime
    finished_at: datetime | None
    found: int
    new: int
    status: Literal["ok", "erro"]
    error: str | None


class DraftCreate(BaseModel):
    kind: DraftKind


class DraftPatch(BaseModel):
    content: str | None = None
    title: str | None = None
    slides: list[str] | None = None
    status: DraftStatus | None = None


class DraftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    item_id: int
    kind: DraftKind
    title: str
    content: str
    slides: list[str] | None
    hashtags: list[str]
    status: DraftStatus
    created_at: datetime
    updated_at: datetime
