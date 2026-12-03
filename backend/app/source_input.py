"""Transforma o que a pessoa cola na tela (URL de feed, link de canal, termos de busca) em uma fonte,
e testa a fonte antes de salvar.

Segurança: o servidor vai buscar URLs informadas por alguém. Só aceitamos http(s) para hosts públicos
(nada de localhost, rede interna ou metadados de nuvem), checando também cada redirecionamento.
"""
import ipaddress
import re
import socket
from datetime import date, timedelta
from urllib.parse import quote_plus, urlparse

import feedparser
import httpx

from app.collectors.base import CollectorError
from app.collectors.feeds import USER_AGENT, fetch, parse_feed
from app.sources import SourceConfig
from app.topics import is_relevant_topic, lead

YT_ID = re.compile(r"^UC[\w-]{22}$")
YT_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}
GN_LOCALE = {"pt": "hl=pt-BR&gl=BR&ceid=BR:pt-419", "en": "hl=en-US&gl=US&ceid=US:en"}


class SourceInputError(ValueError):
    """Mensagem já em português, para mostrar na tela."""


def check_public_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise SourceInputError("Use um endereço que comece com http:// ou https://.")
    try:
        infos = socket.getaddrinfo(parsed.hostname, parsed.port or 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror as e:
        raise SourceInputError(f"Não encontrei o site {parsed.hostname}.") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if not ip.is_global:
            raise SourceInputError("Esse endereço aponta para uma rede interna e não é permitido.")


def safe_client() -> httpx.Client:
    """Cliente que confere cada requisição (inclusive redirecionamentos) contra endereços internos."""

    def guard(request: httpx.Request) -> None:
        try:
            check_public_url(str(request.url))
        except SourceInputError as e:
            raise httpx.RequestError(str(e), request=request) from e

    return httpx.Client(timeout=20.0, follow_redirects=True, headers={"User-Agent": USER_AGENT},
                        event_hooks={"request": [guard]})


def google_news_url(terms: str, lang: str) -> str:
    terms = terms.strip()
    if not terms:
        raise SourceInputError("Escreva os termos da busca.")
    return f"https://news.google.com/rss/search?q={quote_plus(terms)}&{GN_LOCALE.get(lang, GN_LOCALE['pt'])}"


def youtube_channel_id(address: str, client: httpx.Client) -> str:
    """Aceita o ID (UC...), o link /channel/UC..., um @handle ou o link do canal."""
    address = address.strip()
    if YT_ID.match(address):
        return address
    m = re.search(r"/channel/(UC[\w-]{22})", address)
    if m:
        return m.group(1)
    if address.startswith("@"):
        address = f"https://www.youtube.com/{address}"
    elif not address.startswith("http"):
        address = f"https://{address}"
    if (urlparse(address).hostname or "").lower() not in YT_HOSTS:
        raise SourceInputError("Cole o link do canal no YouTube (ex.: https://www.youtube.com/@canal).")
    try:
        client.cookies.set("CONSENT", "YES+", domain=".youtube.com")  # pula a tela de consentimento
        r = fetch(client, address, "YouTube")
    except CollectorError as e:
        raise SourceInputError("Não consegui abrir a página do canal.") from e
    m = re.search(r"channel_id=(UC[\w-]{22})", r.text) or re.search(r'"(?:channelId|externalId)":"(UC[\w-]{22})"', r.text)
    if not m:
        raise SourceInputError("Não achei o canal nessa página. Tente o link que termina em /channel/UC....")
    return m.group(1)


def resolve(type_: str, address: str, lang: str, client: httpx.Client) -> tuple[str, str]:
    """(url, channel_id) para o tipo escolhido."""
    if type_ == "google_news":
        return google_news_url(address, lang), ""
    if type_ == "youtube":
        return "", youtube_channel_id(address, client)
    if type_ == "rss":
        url = address.strip()
        check_public_url(url)
        return url, ""
    raise SourceInputError("Pela tela dá para adicionar site/RSS, canal do YouTube ou busca no Google Notícias.")


def probe(cfg: SourceConfig, client: httpx.Client, days: int = 30) -> dict:
    """Baixa a fonte e mostra o que viria dela, sem salvar nada."""
    url = cfg.url or f"https://www.youtube.com/feeds/videos.xml?channel_id={cfg.channel_id}"
    try:
        r = fetch(client, url, cfg.name or "Fonte", retries=1)
        items = parse_feed(r.content, cfg)
    except CollectorError as e:
        raise SourceInputError(str(e)) from e
    if not items:
        raise SourceInputError("A fonte respondeu, mas não tem itens que eu consiga ler (não parece um feed).")
    title = (feedparser.parse(r.content).feed.get("title") or "").strip()
    if cfg.type == "google_news":
        title = ""
    oldest = date.today() - timedelta(days=days)
    samples = []
    on_topic = recent = 0
    for it in items:
        ok = is_relevant_topic(lead(it.title, it.abstract), cfg.ai_health)
        fresh = it.published_at is None or it.published_at >= oldest
        on_topic += ok
        recent += fresh
        if len(samples) < 6:
            samples.append({"title": it.title, "published_at": it.published_at, "on_topic": ok})
    newest = max((i.published_at for i in items if i.published_at), default=None)
    return {"title": title, "url": cfg.url, "channel_id": cfg.channel_id, "total": len(items),
            "on_topic": on_topic, "recent": recent, "newest": newest, "samples": samples}
