"""Coletores de bases acadêmicas abertas, sem chave: Europe PMC e medRxiv."""
from datetime import date, timedelta
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

from app.ai.base import RawItem
from app.collectors.base import CollectorError
from app.collectors.feeds import fetch, new_client, short_id
from app.sources import SourceConfig
from app.topics import clean_html

EUROPEPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
MEDRXIV = "https://api.biorxiv.org/details/medrxiv"


def _iso(value: str | None) -> date | None:
    try:
        return date.fromisoformat((value or "")[:10])
    except ValueError:
        return None


def parse_europepmc(data: dict, cfg: SourceConfig) -> list[RawItem]:
    items = []
    for r in (data.get("resultList") or {}).get("result") or []:
        title = clean_html(r.get("title") or "").rstrip(".")
        if not title:
            continue
        doi, pmid = r.get("doi"), r.get("pmid")
        url = (f"https://doi.org/{doi}" if doi else f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid
               else f"https://europepmc.org/article/{r.get('source')}/{r.get('id')}")
        preprint = r.get("source") == "PPR"
        journal = ((r.get("journalInfo") or {}).get("journal") or {}).get("title") \
            or (r.get("bookOrReportDetails") or {}).get("publisher")
        authors = [a.strip() for a in (r.get("authorString") or "").rstrip(".").split(",") if a.strip()]
        items.append(RawItem(
            source=cfg.id, source_id=short_id(f"{r.get('source')}:{r.get('id')}"), url=url, title=title,
            abstract=clean_html(r.get("abstractText") or "")[:4000], authors=authors[:6], journal=journal,
            published_at=_iso(r.get("firstPublicationDate")), source_name=cfg.name,
            kind="preprint" if preprint else "artigo", lang=cfg.lang, source_weight=cfg.weight,
            on_topic=cfg.ai_health,
        ))
    return items


def parse_medrxiv(data: dict, cfg: SourceConfig) -> list[RawItem]:
    items = []
    for r in data.get("collection") or []:
        doi = r.get("doi")
        if not doi or not r.get("title"):
            continue
        authors = [a.strip() for a in (r.get("authors") or "").split(";") if a.strip()]
        items.append(RawItem(
            source=cfg.id, source_id=short_id(doi), url=f"https://www.medrxiv.org/content/{doi}v{r.get('version', 1)}",
            title=clean_html(r["title"]), abstract=clean_html(r.get("abstract") or "")[:4000],
            authors=authors[:6], journal="medRxiv", published_at=_iso(r.get("date")), source_name=cfg.name,
            kind="preprint", lang="en", source_weight=cfg.weight, on_topic=cfg.ai_health,
        ))
    return items


class EuropePMCCollector:
    """Busca por palavras-chave na Europe PMC (artigos + preprints), limitada à janela de dias."""

    def __init__(self, cfg: SourceConfig, client: httpx.Client | None = None) -> None:
        self.cfg, self.source, self._client = cfg, cfg.id, client

    def params(self, days: int, max_results: int) -> dict:
        qs = parse_qs(urlparse(self.cfg.url).query) if self.cfg.url else {}
        query = (qs.get("query") or ['"artificial intelligence" AND (medicine OR clinical OR health)'])[0]
        start, end = (date.today() - timedelta(days=days)).isoformat(), date.today().isoformat()
        if "PDATE" in query:  # a URL do sources.yaml pode trazer {from}/{to}
            query = query.replace("{from}", start).replace("{to}", end)
        else:
            query = f"({query}) AND FIRST_PDATE:[{start} TO {end}]"
        return {"query": query, "format": "json", "resultType": "core",
                "pageSize": min(max_results, 100), "sort": (qs.get("sort") or ["P_PDATE_D desc"])[0]}

    def collect(self, days: int, max_results: int) -> list[RawItem]:
        client = self._client or new_client()
        try:
            r = fetch(client, EUROPEPMC, self.cfg.name, params=self.params(days, max_results))
            return parse_europepmc(r.json(), self.cfg)
        except ValueError as e:
            raise CollectorError(f"{self.cfg.name}: resposta inesperada.") from e
        finally:
            if self._client is None:
                client.close()


class MedRxivCollector:
    """medRxiv (api.biorxiv.org): sem busca por palavra; pega a janela de datas e o filtro de assunto decide."""

    MAX_PAGES = 8

    def __init__(self, cfg: SourceConfig, client: httpx.Client | None = None) -> None:
        self.cfg, self.source, self._client = cfg, cfg.id, client

    def collect(self, days: int, max_results: int) -> list[RawItem]:
        qs = parse_qs(urlparse(self.cfg.url).query) if self.cfg.url else {}
        extra = {"category": qs["category"][0]} if qs.get("category") else {}
        start = (date.today() - timedelta(days=days)).isoformat()
        end = date.today().isoformat()
        client = self._client or new_client()
        items: list[RawItem] = []
        try:
            cursor = 0
            for _ in range(self.MAX_PAGES):
                url = f"{MEDRXIV}/{start}/{end}/{cursor}" + (f"?{urlencode(extra)}" if extra else "")
                data = fetch(client, url, self.cfg.name, retries=5).json()  # api.biorxiv.org dá 503 às vezes
                page = parse_medrxiv(data, self.cfg)
                items.extend(page)
                total = int(((data.get("messages") or [{}])[0]).get("total") or 0)
                cursor += len(data.get("collection") or [])
                if not page or cursor >= total:
                    break
            return items
        except ValueError as e:
            raise CollectorError(f"{self.cfg.name}: resposta inesperada.") from e
        finally:
            if self._client is None:
                client.close()
