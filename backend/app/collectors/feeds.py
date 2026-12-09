"""Coletores genéricos de feed (RSS/Atom): sites e revistas, canais do YouTube, Google Notícias e arXiv.

Todos baixam o feed com httpx (tempo-limite e User-Agent próprios) e leem com feedparser.
"""
import calendar
import hashlib
import re
import time
from datetime import UTC, date, datetime

import feedparser
import httpx

from app.ai.base import RawItem
from app.collectors.base import CollectorError
from app.netguard import blocked, guarded_client
from app.sources import SourceConfig
from app.topics import clean_html

USER_AGENT = "LAIAS-Radar/0.2 (radar academico de IA em saude)"
IMG_RE = re.compile(r"<img[^>]+src=[\"']([^\"']+)[\"']", re.I)


def short_id(value: str) -> str:
    """source_id cabe em 64 caracteres; ids longos (URLs) viram hash estável."""
    value = value.strip()
    return value if len(value) <= 64 else hashlib.sha1(value.encode()).hexdigest()


def _entry_date(entry) -> date | None:
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        t = entry.get(key)
        if t:
            try:
                return datetime.fromtimestamp(calendar.timegm(t), UTC).date()
            except (OverflowError, ValueError):
                continue
    return None


def _entry_image(entry) -> str | None:
    for thumb in entry.get("media_thumbnail") or []:
        if thumb.get("url"):
            return thumb["url"]
    for media in entry.get("media_content") or []:
        if media.get("url") and (media.get("medium") == "image" or str(media.get("type", "")).startswith("image")):
            return media["url"]
    for link in entry.get("links") or []:
        if link.get("rel") == "enclosure" and str(link.get("type", "")).startswith("image") and link.get("href"):
            return link["href"]
    html_blobs = [entry.get("summary", "")] + [c.get("value", "") for c in entry.get("content") or []]
    for blob in html_blobs:
        m = IMG_RE.search(blob or "")
        if m and m.group(1).startswith("http"):
            return m.group(1)
    return None


def _entry_text(entry) -> str:
    raw = entry.get("summary") or ""
    if not raw:
        for c in entry.get("content") or []:
            raw = c.get("value") or raw
    return clean_html(raw)[:4000]


def _authors(entry) -> list[str]:
    names = [a.get("name", "").strip() for a in entry.get("authors") or [] if a.get("name")]
    if not names and entry.get("author"):
        names = [entry["author"].strip()]
    return names[:6]


def parse_feed(content: bytes | str, cfg: SourceConfig) -> list[RawItem]:
    """Converte um feed RSS/Atom em itens brutos. Função pura (testável sem rede)."""
    parsed = feedparser.parse(content)
    if parsed.bozo and not parsed.entries:
        raise CollectorError(f"{cfg.name}: o feed não pôde ser lido.")
    items: list[RawItem] = []
    for entry in parsed.entries:
        title = clean_html(entry.get("title", ""))
        link = entry.get("link") or ""
        if not title or not link:
            continue
        text = _entry_text(entry)
        source_name = cfg.name
        journal = None
        if cfg.type == "google_news":
            # Google Notícias: "Manchete - Veículo"; o veículo vem em <source>.
            publisher = (entry.get("source") or {}).get("title") or ""
            if publisher and title.endswith(f" - {publisher}"):
                title = title[: -len(publisher) - 3].strip()
            source_name = publisher or cfg.name
            if text.startswith(title[:40]):
                text = ""  # a descrição só repete a manchete
        elif cfg.kind in ("artigo", "preprint"):
            journal = cfg.name
        items.append(RawItem(
            source=cfg.id,
            source_id=short_id(entry.get("yt_videoid") or entry.get("id") or link),
            url=link,
            title=title[:1000],
            abstract=text,
            authors=_authors(entry) if cfg.kind in ("artigo", "preprint") else [],
            journal=journal,
            published_at=_entry_date(entry),
            source_name=source_name,
            kind=cfg.kind,
            lang=cfg.lang,
            image_url=_entry_image(entry),
            source_weight=cfg.weight,
            on_topic=cfg.ai_health,
        ))
    return items


def fetch(client: httpx.Client, url: str, name: str, retries: int = 2, **kw) -> httpx.Response:
    """GET com nova tentativa para falhas passageiras (tempo esgotado, 429, 5xx)."""
    for attempt in range(retries + 1):
        try:
            r = client.get(url, **kw)
            if r.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            r.raise_for_status()
            return r
        except httpx.TimeoutException as e:
            if attempt < retries:
                continue
            raise CollectorError(f"{name}: tempo esgotado.") from e
        except httpx.HTTPStatusError as e:
            raise CollectorError(f"{name}: a fonte respondeu com erro HTTP {e.response.status_code}.") from e
        except httpx.HTTPError as e:
            if blocked(e):
                raise CollectorError(f"{name}: o endereço (ou um redirecionamento dele) aponta para uma rede "
                                     "interna e foi bloqueado.") from e
            raise CollectorError(f"{name}: não foi possível conectar.") from e
    raise CollectorError(f"{name}: a fonte não respondeu.")


def new_client() -> httpx.Client:
    """Cliente da varredura: as URLs vêm de fontes cadastradas, mas o site pode redirecionar ou trocar
    o DNS depois do cadastro. Por isso cada requisição passa pela proteção contra rede interna."""
    return guarded_client(USER_AGENT)


class FeedCollector:
    """rss, youtube, google_news e arxiv: todos são feeds."""

    def __init__(self, cfg: SourceConfig, client: httpx.Client | None = None) -> None:
        self.cfg = cfg
        self.source = cfg.id
        self._client = client

    def feed_url(self) -> str:
        if self.cfg.type == "youtube" and not self.cfg.url:
            return f"https://www.youtube.com/feeds/videos.xml?channel_id={self.cfg.channel_id}"
        return self.cfg.url

    def collect(self, days: int, max_results: int) -> list[RawItem]:
        client = self._client or new_client()
        try:
            r = fetch(client, self.feed_url(), self.cfg.name)
            return parse_feed(r.content, self.cfg)[:max_results]
        finally:
            if self._client is None:
                client.close()
