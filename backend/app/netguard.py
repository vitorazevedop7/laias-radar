"""Proteção contra SSRF: o servidor só busca URLs de hosts públicos.

O Radar baixa endereços que vêm de fora (feeds cadastrados e os redirecionamentos que eles devolvem).
Toda busca desses endereços passa por `guarded_client`, que confere cada requisição, inclusive cada
redirecionamento, antes de conectar: nada de localhost, rede interna ou metadados de nuvem.
Vale no cadastro da fonte (app/source_input.py) e também na varredura (app/collectors/feeds.py),
porque o dono de um site já cadastrado pode passar a redirecionar ou trocar o DNS depois.
"""
import ipaddress
import socket
from urllib.parse import urlparse

import httpx


class UnsafeURLError(ValueError):
    """URL que o servidor não deve buscar. Mensagem já em português, para mostrar na tela."""


def check_public_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise UnsafeURLError("Use um endereço que comece com http:// ou https://.")
    try:
        infos = socket.getaddrinfo(parsed.hostname, parsed.port or 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror as e:
        raise UnsafeURLError(f"Não encontrei o site {parsed.hostname}.") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if not ip.is_global:
            raise UnsafeURLError("Esse endereço aponta para uma rede interna e não é permitido.")


def _guard(request: httpx.Request) -> None:
    try:
        check_public_url(str(request.url))
    except UnsafeURLError as e:
        raise httpx.RequestError(str(e), request=request) from e


def guarded_client(user_agent: str, timeout: float = 20.0,
                   transport: httpx.BaseTransport | None = None) -> httpx.Client:
    """Cliente que confere cada requisição (inclusive redirecionamentos) contra endereços internos.

    `transport` existe só para os testes simularem a rede.
    """
    return httpx.Client(timeout=timeout, follow_redirects=True, headers={"User-Agent": user_agent},
                        event_hooks={"request": [_guard]}, transport=transport)


def blocked(error: BaseException) -> bool:
    """A falha de rede foi a proteção barrando um endereço interno?"""
    return isinstance(error.__cause__, UnsafeURLError)
