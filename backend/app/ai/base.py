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
