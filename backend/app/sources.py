"""Lista de fontes da varredura, lida de app/sources.yaml (editável sem mexer no código)."""
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml

SOURCES_FILE = Path(__file__).with_name("sources.yaml")
SourceType = Literal["rss", "youtube", "google_news", "arxiv", "medrxiv", "europepmc", "pubmed"]
TYPES = {"rss", "youtube", "google_news", "arxiv", "medrxiv", "europepmc", "pubmed"}
KINDS = {"artigo", "preprint", "noticia", "video"}


@dataclass(frozen=True)
class SourceConfig:
    id: str
    name: str
    type: str
    kind: str
    lang: str = "en"
    weight: int = 10  # 0-30: confiança/curadoria da fonte
    ai_health: bool = False  # True = tudo da fonte é IA + saúde; False = filtra por assunto
    enabled: bool = True
    url: str = ""
    channel_id: str = ""


def parse_sources(data: dict) -> list[SourceConfig]:
    out: list[SourceConfig] = []
    seen: set[str] = set()
    for i, row in enumerate((data or {}).get("sources") or []):
        sid = str(row.get("id", "")).strip()
        where = f"fonte #{i + 1} ({sid or 'sem id'})"
        if not sid or sid in seen:
            raise ValueError(f"{where}: id ausente ou repetido.")
        if row.get("type") not in TYPES:
            raise ValueError(f"{where}: type inválido {row.get('type')!r}.")
        if row.get("kind") not in KINDS:
            raise ValueError(f"{where}: kind inválido {row.get('kind')!r}.")
        if row["type"] == "youtube" and not (row.get("channel_id") or row.get("url")):
            raise ValueError(f"{where}: canal do YouTube sem channel_id.")
        if row["type"] in ("rss", "google_news", "arxiv") and not row.get("url"):
            raise ValueError(f"{where}: falta url.")
        seen.add(sid)
        out.append(SourceConfig(
            id=sid[:64], name=str(row.get("name") or sid), type=row["type"], kind=row["kind"],
            lang=str(row.get("lang") or "en"), weight=max(0, min(30, int(row.get("weight", 10)))),
            ai_health=bool(row.get("ai_health", False)), enabled=bool(row.get("enabled", True)),
            url=str(row.get("url") or ""), channel_id=str(row.get("channel_id") or ""),
        ))
    return out


@lru_cache
def load_sources(path: Path = SOURCES_FILE) -> tuple[SourceConfig, ...]:
    with open(path, encoding="utf-8") as f:
        return tuple(parse_sources(yaml.safe_load(f)))


# ---- Fontes no banco (a partir da v0.3) ----

def to_config(row) -> SourceConfig:
    return SourceConfig(
        id=row.id, name=row.name, type=row.type, kind=row.kind, lang=row.lang, weight=row.weight,
        ai_health=row.ai_health, enabled=row.enabled, url=row.url or "", channel_id=row.channel_id or "",
    )


def db_sources(db, enabled_only: bool = False) -> list[SourceConfig]:
    from sqlalchemy import select

    from app.models import Source

    stmt = select(Source).order_by(Source.weight.desc(), Source.name)
    if enabled_only:
        stmt = stmt.where(Source.enabled.is_(True))
    return [to_config(r) for r in db.scalars(stmt)]


def seed_sources(db, path: Path = SOURCES_FILE) -> int:
    """Primeira execução: copia o sources.yaml para o banco. Depois disso, quem manda é a tela."""
    from sqlalchemy import func, select

    from app.models import Source

    if db.scalar(select(func.count(Source.id))):
        return 0
    configs = load_sources(path)
    for c in configs:
        db.add(Source(id=c.id, name=c.name, type=c.type, kind=c.kind, lang=c.lang, weight=c.weight,
                      ai_health=c.ai_health, enabled=c.enabled, url=c.url, channel_id=c.channel_id,
                      created_by="sources.yaml"))
    db.commit()
    return len(configs)


def slugify(text: str) -> str:
    from app.topics import fold

    slug = re.sub(r"[^a-z0-9]+", "-", fold(text)).strip("-")
    return slug[:56] or "fonte"


def unique_source_id(db, name: str, prefix: str = "") -> str:
    from app.models import Source

    base = slugify(f"{prefix}{name}")
    candidate, n = base, 2
    while db.get(Source, candidate) is not None:
        candidate, n = f"{base}-{n}", n + 1
    return candidate
