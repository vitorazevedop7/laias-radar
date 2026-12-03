"""Coletor do PubMed via NCBI E-utilities (esearch + efetch)."""
import time
import xml.etree.ElementTree as ET
from datetime import date

import httpx

from app.ai.base import RawItem
from app.collectors.base import CollectorError
from app.config import get_settings

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
TERM = (
    '("artificial intelligence"[MeSH Terms] OR "machine learning"[MeSH Terms] OR "deep learning"[tiab] '
    'OR "large language model*"[tiab] OR "generative AI"[tiab]) '
    "AND (medicine OR health OR clinical OR patient*)"
)
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def _text(el: ET.Element | None) -> str:
    return "".join(el.itertext()).strip() if el is not None else ""


def _parse_date(el: ET.Element | None) -> date | None:
    """Tolera datas parciais (só ano, ano+mês, mês por extenso, MedlineDate)."""
    if el is None:
        return None
    year_txt = _text(el.find("Year"))
    if not year_txt.isdigit():
        medline = _text(el.find("MedlineDate"))
        year_txt = medline[:4] if medline[:4].isdigit() else ""
        if not year_txt:
            return None
    month_txt = _text(el.find("Month")).lower()[:3]
    month = int(month_txt) if month_txt.isdigit() else MONTHS.get(month_txt, 1)
    day_txt = _text(el.find("Day"))
    day = int(day_txt) if day_txt.isdigit() else 1
    try:
        return date(int(year_txt), month, day)
    except ValueError:
        return date(int(year_txt), 1, 1)


def parse_efetch_xml(xml_text: str) -> list[RawItem]:
    root = ET.fromstring(xml_text)
    items: list[RawItem] = []
    for art in root.iter("PubmedArticle"):
        pmid = _text(art.find("./MedlineCitation/PMID"))
        article = art.find("./MedlineCitation/Article")
        if not pmid or article is None:
            continue
        parts = []
        for ab in article.findall("./Abstract/AbstractText"):
            label = ab.get("Label")
            body = _text(ab)
            if body:
                parts.append(f"{label}: {body}" if label else body)
        authors = []
        for au in article.findall("./AuthorList/Author"):
            last, ini = _text(au.find("LastName")), _text(au.find("Initials"))
            name = f"{last} {ini}".strip() or _text(au.find("CollectiveName"))
            if name:
                authors.append(name)
        pub = _parse_date(article.find("./ArticleDate")) or _parse_date(
            article.find("./Journal/JournalIssue/PubDate"))
        items.append(RawItem(
            source="pubmed",
            source_id=pmid,
            url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            title=_text(article.find("ArticleTitle")),
            abstract=" ".join(parts),
            authors=authors[:6],
            journal=_text(article.find("./Journal/Title")) or None,
            published_at=pub,
        ))
    return items


class PubMedCollector:
    source = "pubmed"

    def __init__(self, client: httpx.Client | None = None, pause: float = 0.4, source: str = "pubmed") -> None:
        self.source = source
        self._client = client
        self._pause = pause

    def _params(self, extra: dict) -> dict:
        params = {"tool": "laias-radar", **extra}
        key = get_settings().ncbi_api_key
        if key:
            params["api_key"] = key
        return params

    def collect(self, days: int, max_results: int) -> list[RawItem]:
        client = self._client or httpx.Client(timeout=30.0)
        try:
            r = client.get(f"{BASE}/esearch.fcgi", params=self._params({
                "db": "pubmed", "term": TERM, "datetype": "edat", "reldate": days,
                "retmax": max_results, "sort": "relevance", "retmode": "json"}))
            r.raise_for_status()
            ids = r.json()["esearchresult"].get("idlist", [])
            if not ids:
                return []
            time.sleep(self._pause)  # respeita ~3 req/s
            r = client.post(f"{BASE}/efetch.fcgi", data=self._params({
                "db": "pubmed", "id": ",".join(ids), "retmode": "xml"}))
            r.raise_for_status()
            items = parse_efetch_xml(r.text)
            for it in items:
                it.source = self.source
            return items
        except httpx.TimeoutException as e:
            raise CollectorError("Tempo esgotado ao consultar o PubMed. Tente novamente em instantes.") from e
        except httpx.HTTPStatusError as e:
            raise CollectorError(f"O PubMed respondeu com erro HTTP {e.response.status_code}.") from e
        except httpx.HTTPError as e:
            raise CollectorError("Não foi possível conectar ao PubMed. Verifique a conexão com a internet.") from e
        except (ET.ParseError, KeyError, ValueError) as e:
            raise CollectorError("Resposta inesperada do PubMed ao ler os resultados.") from e
        finally:
            if self._client is None:
                client.close()



def get_collector(source: str) -> PubMedCollector:
    if source == "pubmed":
        return PubMedCollector()
    raise CollectorError(f"Fonte desconhecida: {source}")
