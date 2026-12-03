from app.ai.base import DraftContent, DraftWriter, RawItem, Summarizer, SummaryResult
from app.config import get_settings


def get_ai() -> tuple[Summarizer, DraftWriter]:
    """Seleciona o provedor por AI_PROVIDER.

    TODO: adicionar provedor "llm" (ex.: Anthropic) em app/ai/llm.py implementando
    Summarizer e DraftWriter; a decisão de qual IA usar ainda está pendente.
    """
    provider = get_settings().ai_provider.lower()
    if provider == "heuristico":
        from app.ai.heuristic import HeuristicDraftWriter, HeuristicSummarizer

        return HeuristicSummarizer(), HeuristicDraftWriter()
    raise ValueError(f"Provedor de IA desconhecido: {provider!r}. Use 'heuristico'.")


__all__ = ["DraftContent", "DraftWriter", "RawItem", "Summarizer", "SummaryResult", "get_ai"]
