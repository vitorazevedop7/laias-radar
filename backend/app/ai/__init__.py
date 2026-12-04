from app.ai.base import DraftContent, DraftWriter, RawItem, Summarizer, SummaryResult
from app.config import get_settings

PROVIDERS = ("heuristico", "gemini")


def _provider() -> str:
    provider = get_settings().ai_provider.lower()
    if provider not in PROVIDERS:
        raise ValueError(f"Provedor de IA desconhecido: {provider!r}. Use um de: {', '.join(PROVIDERS)}.")
    return provider


def get_ai() -> tuple[Summarizer, DraftWriter]:
    """Seleciona o provedor por AI_PROVIDER (veja docs/ia.md).

    Tema, nota e o resumo inicial de todo item vêm sempre das regras (heurístico). Com "gemini", os
    rascunhos de post são escritos pela IA, e o resumo dos itens do topo é reescrito depois por
    `app.ai.enrich` (ver `get_llm_summarizer`).
    """
    from app.ai.heuristic import HeuristicDraftWriter, HeuristicSummarizer

    if _provider() == "heuristico":
        return HeuristicSummarizer(), HeuristicDraftWriter()
    from app.ai.llm import LLMDraftWriter

    return HeuristicSummarizer(), LLMDraftWriter(_client(interactive=True), HeuristicDraftWriter())


def get_llm_summarizer():
    """Resumidor da IA para os itens do topo, ou None quando o provedor é o heurístico."""
    if _provider() == "heuristico":
        return None
    from app.ai.llm import LLMSummarizer

    return LLMSummarizer(_client())


def get_llm_reviewer():
    """Revisor da IA para os itens do topo (veto + nota), ou None quando o provedor é o heurístico."""
    if _provider() == "heuristico":
        return None
    from app.ai.llm import LLMReviewer

    return LLMReviewer(_client())


def _client(interactive: bool = False):
    """interactive=True: alguém está esperando na tela, então tenta menos e desiste antes (~1 min)."""
    from app.ai.llm import GEMINI_BASE_URL, LLMClient

    s = get_settings()
    if not s.gemini_api_key:
        raise ValueError("AI_PROVIDER=gemini, mas GEMINI_API_KEY está vazia no .env.")
    if interactive:
        return LLMClient(GEMINI_BASE_URL, s.gemini_api_key, s.gemini_model, timeout=25, retries=1, backoff=4)
    return LLMClient(GEMINI_BASE_URL, s.gemini_api_key, s.gemini_model)


__all__ = ["DraftContent", "DraftWriter", "RawItem", "Summarizer", "SummaryResult", "get_ai",
           "get_llm_reviewer", "get_llm_summarizer"]
