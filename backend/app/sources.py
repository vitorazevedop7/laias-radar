"""Lista de fontes da varredura, lida de app/sources.yaml (editável sem mexer no código)."""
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


def enabled_sources() -> list[SourceConfig]:
    return [s for s in load_sources() if s.enabled]
