"""Contratos da camada de IA. Qualquer provedor (heurístico, LLM...) implementa estes protocolos."""
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING, Literal, Protocol

if TYPE_CHECKING:
    from app.models import Item


@dataclass
class RawItem:
    """Item bruto vindo de um coletor, ainda sem resumo/tema."""

    source: str
    source_id: str
    url: str
    title: str
    abstract: str = ""
    authors: list[str] = field(default_factory=list)
    journal: str | None = None
    published_at: date | None = None
    # Metadados da fonte (sources.yaml), usados na nota de relevância e na tela.
    source_name: str = ""
    kind: Literal["artigo", "preprint", "noticia", "video"] = "artigo"
    lang: str = "en"
    image_url: str | None = None
    source_weight: int = 10
    on_topic: bool = False  # a fonte já é toda de IA em saúde (ai_health: true)
    mentions: int = 1  # quantas fontes trouxeram a mesma história


@dataclass
class SummaryResult:
    summary_pt: str
    key_points: list[str]
    theme: str
    relevance: int
    relevance_reason: str
    method: Literal["heuristico", "llm"] = "heuristico"


@dataclass
class DraftContent:
    title: str
    content: str
    slides: list[str] | None
    hashtags: list[str]


class Summarizer(Protocol):
    def summarize(self, raw: RawItem) -> SummaryResult: ...


class DraftWriter(Protocol):
    def write(self, item: "Item", kind: str) -> DraftContent: ...
