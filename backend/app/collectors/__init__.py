"""Registro de coletores: cada `type` do sources.yaml aponta para uma classe."""
from app.collectors.academic import EuropePMCCollector, MedRxivCollector
from app.collectors.base import Collector, CollectorError
from app.collectors.feeds import FeedCollector
from app.collectors.pubmed import PubMedCollector
from app.sources import SourceConfig


def build_collector(cfg: SourceConfig) -> Collector:
    if cfg.type in ("rss", "youtube", "google_news", "arxiv"):
        return FeedCollector(cfg)
    if cfg.type == "europepmc":
        return EuropePMCCollector(cfg)
    if cfg.type == "medrxiv":
        return MedRxivCollector(cfg)
    if cfg.type == "pubmed":
        return PubMedCollector(source=cfg.id)
    raise CollectorError(f"Tipo de fonte desconhecido: {cfg.type}")


__all__ = ["Collector", "CollectorError", "build_collector"]
