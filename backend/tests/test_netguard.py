"""Proteção contra SSRF na varredura: as fontes salvas passam pela mesma guarda do cadastro.

Sem rede: o DNS é simulado (socket.getaddrinfo) e as respostas vêm de um httpx.MockTransport.
"""
import socket

import httpx
import pytest

from app import netguard
from app.collectors.base import CollectorError
from app.collectors.feeds import FeedCollector
from app.sources import SourceConfig

FEED = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>Feed</title>
<item><title>IA ajuda no diagnostico de sepse em UTI</title><link>https://feed.example/a</link></item>
</channel></rss>"""

DNS = {"feed.example": "93.184.216.34", "rebind.example": "10.0.0.5"}


@pytest.fixture
def fake_dns(monkeypatch):
    def getaddrinfo(host, port, *args, **kwargs):
        ip = DNS.get(host, host)  # IPs literais resolvem para eles mesmos
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port))]

    monkeypatch.setattr(netguard.socket, "getaddrinfo", getaddrinfo)


def scan(monkeypatch, url: str, handler) -> tuple[list, list[str]]:
    """Roda o coletor como na varredura (sem cliente injetado) e devolve itens e URLs pedidas."""
    seen: list[str] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return handler(request)

    transport = httpx.MockTransport(record)
    monkeypatch.setattr("app.collectors.feeds.guarded_client",
                        lambda ua: netguard.guarded_client(ua, transport=transport))
    cfg = SourceConfig(id="teste", name="Fonte teste", type="rss", kind="noticia", ai_health=True, url=url)
    return FeedCollector(cfg).collect(7, 10), seen


def test_scan_reads_public_feed(fake_dns, monkeypatch):
    items, seen = scan(monkeypatch, "https://feed.example/rss", lambda r: httpx.Response(200, content=FEED))
    assert [i.title for i in items] == ["IA ajuda no diagnostico de sepse em UTI"]
    assert seen == ["https://feed.example/rss"]


@pytest.mark.parametrize("target", [
    "http://127.0.0.1:8000/api/health",
    "http://169.254.169.254/opc/v1/instance/",
    "http://[::ffff:127.0.0.1]/",
    "http://10.1.2.3/admin",
])
def test_scan_blocks_redirect_to_internal_network(fake_dns, monkeypatch, target):
    def handler(request):
        if request.url.host == "feed.example":
            return httpx.Response(302, headers={"Location": target})
        return httpx.Response(200, content=FEED)

    with pytest.raises(CollectorError, match="rede interna"):
        scan(monkeypatch, "https://feed.example/rss", handler)


def test_scan_never_sends_the_internal_request(fake_dns, monkeypatch):
    seen: list[str] = []

    def handler(request):
        seen.append(str(request.url))
        return httpx.Response(302, headers={"Location": "http://127.0.0.1:9/x"})

    with pytest.raises(CollectorError):
        scan(monkeypatch, "https://feed.example/rss", handler)
    assert seen == ["https://feed.example/rss"]  # o redirecionamento foi barrado antes de sair


def test_scan_blocks_host_that_now_resolves_to_private_ip(fake_dns, monkeypatch):
    """O site cadastrado troca o DNS para um IP interno depois do cadastro."""
    with pytest.raises(CollectorError, match="rede interna"):
        scan(monkeypatch, "https://rebind.example/rss", lambda r: httpx.Response(200, content=FEED))


def test_unsafe_scheme_is_rejected():
    with pytest.raises(netguard.UnsafeURLError):
        netguard.check_public_url("file:///etc/passwd")
