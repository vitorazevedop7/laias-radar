from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DraftKind = Literal["blog", "legenda", "carrossel"]
DraftStatus = Literal["rascunho", "revisado", "aprovado"]
ItemKind = Literal["artigo", "preprint", "noticia", "video"]


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source: str
    source_name: str
    kind: ItemKind
    lang: str
    image_url: str | None
    mentions: int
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
    ai_relevant: bool | None = None
    ai_score: int | None = None
    ai_reason: str = ""
    score: int  # nota final usada nos destaques (IA quando avaliou; senão, regras)


class ItemsResponse(BaseModel):
    week: str
    weeks: list[str]
    items: list[ItemOut]  # só os destaques (top N, com limite por veículo)
    total_collected: int  # itens sobre IA/tecnologia em saúde guardados nessa semana
    sources_count: int  # fontes que trouxeram algo nessa semana


class ThemeCount(BaseModel):
    theme: str
    count: int


class HealthOut(BaseModel):
    status: str
    db: Literal["ok", "erro"]
    ai_provider: str
    items: int


class AiStatusOut(BaseModel):
    enabled: bool  # False com AI_PROVIDER=heuristico
    running: bool
    phase: str  # "na fila", "revisando", "resumindo" ou "" (parada)
    started_at: datetime | None
    finished_at: datetime | None
    last_ok: bool | None  # resultado da última etapa rodada neste servidor
    week: str
    highlights: int
    reviewed: int  # destaques com nota da IA
    eligible: int  # destaques com texto suficiente para resumo da IA
    summarized: int  # desses, quantos já têm resumo da IA


class CollectIn(BaseModel):
    source: str = "all"  # "all" ou o id de uma fonte em sources.yaml
    days: int = Field(7, ge=1, le=30)  # mínimo; cada fonte cobre desde a última leitura (até 30 dias)
    max_results: int = Field(60, ge=1, le=200)  # por fonte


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


class CollectSummary(BaseModel):
    found: int
    new: int
    sources_ok: int
    sources_error: int
    runs: list[RunOut]


class SourceOut(BaseModel):
    id: str
    name: str
    type: str
    kind: ItemKind
    lang: str
    weight: int
    ai_health: bool
    enabled: bool
    url: str
    channel_id: str
    last_count: int | None
    last_status: Literal["ok", "erro"] | None
    last_error: str | None


NewSourceType = Literal["rss", "youtube", "google_news"]


class SourceProbeIn(BaseModel):
    type: NewSourceType
    address: str = Field(min_length=1, max_length=1000)  # URL do feed, link do canal ou termos de busca
    lang: Literal["pt", "en"] = "pt"
    ai_health: bool = False


class SourceSample(BaseModel):
    title: str
    published_at: date | None
    on_topic: bool


class SourceProbeOut(BaseModel):
    title: str
    url: str
    channel_id: str
    total: int
    on_topic: int
    recent: int
    newest: date | None
    samples: list[SourceSample]


class SourceCreate(SourceProbeIn):
    name: str = Field(min_length=1, max_length=128)
    kind: ItemKind = "noticia"
    weight: int = Field(15, ge=0, le=30)


class SourcePatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=128)
    kind: ItemKind | None = None
    lang: Literal["pt", "en"] | None = None
    weight: int | None = Field(None, ge=0, le=30)
    ai_health: bool | None = None
    enabled: bool | None = None
