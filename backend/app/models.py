from datetime import UTC, date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def iso_week(dt: datetime) -> str:
    y, w, _ = dt.isocalendar()
    return f"{y}-W{w:02d}"


class Item(Base):
    __tablename__ = "items"
    __table_args__ = (UniqueConstraint("source", "source_id", name="uq_item_source"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(64), default="pubmed")  # id em sources.yaml
    source_id: Mapped[str] = mapped_column(String(64))
    source_name: Mapped[str] = mapped_column(String(128), default="")  # veículo/canal/revista
    kind: Mapped[str] = mapped_column(String(16), default="artigo", index=True)  # artigo|preprint|noticia|video
    lang: Mapped[str] = mapped_column(String(8), default="en")
    url: Mapped[str] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    dedupe_key: Mapped[str] = mapped_column(String(200), default="", index=True)
    mentions: Mapped[int] = mapped_column(Integer, default=1)  # veículos distintos com a mesma história
    seen_in: Mapped[list] = mapped_column(JSON, default=list)
    title: Mapped[str] = mapped_column(Text)
    abstract: Mapped[str] = mapped_column(Text, default="")
    summary_pt: Mapped[str] = mapped_column(Text, default="")
    key_points: Mapped[list] = mapped_column(JSON, default=list)
    theme: Mapped[str] = mapped_column(String(64), index=True)
    relevance: Mapped[int] = mapped_column(Integer, default=0)
    relevance_reason: Mapped[str] = mapped_column(String(255), default="")
    authors: Mapped[list] = mapped_column(JSON, default=list)
    journal: Mapped[str | None] = mapped_column(String(255), nullable=True)
    published_at: Mapped[date | None] = mapped_column(Date, nullable=True)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    week: Mapped[str] = mapped_column(String(10), index=True)
    summary_method: Mapped[str] = mapped_column(String(16), default="heuristico")
    # Avaliação da IA (só nos itens do topo da semana; vazia = ainda não avaliado). Veja app/ai/review.py.
    ai_relevant: Mapped[bool | None] = mapped_column(Boolean, nullable=True)  # False = fora do tema
    ai_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ai_reason: Mapped[str] = mapped_column(String(255), default="")

    @property
    def score(self) -> int:
        """Nota final: a da IA quando ela avaliou o item; senão, a das regras."""
        return self.ai_score if self.ai_score is not None else self.relevance

    drafts: Mapped[list["Draft"]] = relationship(back_populates="item", cascade="all, delete-orphan")


class Draft(Base):
    __tablename__ = "drafts"

    id: Mapped[int] = mapped_column(primary_key=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("items.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    slides: Mapped[list | None] = mapped_column(JSON, nullable=True)
    hashtags: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(16), default="rascunho")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    item: Mapped[Item] = relationship(back_populates="drafts")


class CollectionRun(Base):
    __tablename__ = "collection_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(64))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    found: Mapped[int] = mapped_column(Integer, default=0)
    new: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(8), default="ok")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class Source(Base):
    """Fonte da varredura. Carregada do sources.yaml na primeira vez; depois editada pela tela."""

    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # slug, também gravado em Item.source
    name: Mapped[str] = mapped_column(String(128))
    type: Mapped[str] = mapped_column(String(16))  # rss|youtube|google_news|arxiv|medrxiv|europepmc|pubmed
    kind: Mapped[str] = mapped_column(String(16))  # artigo|preprint|noticia|video
    lang: Mapped[str] = mapped_column(String(8), default="en")
    weight: Mapped[int] = mapped_column(Integer, default=10)
    ai_health: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    url: Mapped[str] = mapped_column(Text, default="")
    channel_id: Mapped[str] = mapped_column(String(64), default="")
    created_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
