from typing import Protocol

from app.ai.base import RawItem


class CollectorError(Exception):
    """Erro de coleta com mensagem já em português (gravada na CollectionRun)."""


class Collector(Protocol):
    source: str

    def collect(self, days: int, max_results: int) -> list[RawItem]: ...
