from datetime import date

from app.ai.base import RawItem
from app.ai.heuristic import HeuristicSummarizer

TODAY = date(2026, 12, 3)
S = HeuristicSummarizer(today=TODAY)


def raw(title, abstract, **kw):
    kw.setdefault("journal", "Lancet Digit Health")
    return RawItem("pubmed", "1", "u", title, abstract, **kw)


def test_imaging_with_external_validation():
    r = S.summarize(raw(
        "Deep learning for mammography screening",
        "Mammography images of 12,000 patients. External validation was performed in a prospective cohort. "
        "AUC was 0.95.", published_at=date(2026, 11, 20)))
    assert r.theme == "Diagnóstico por imagem"
    assert r.relevance >= 50
    assert "Evidência forte (revisão sistemática ou validação externa)" in r.key_points
    assert r.summary_pt.startswith("Artigo em Lancet Digit Health sobre diagnóstico por imagem.")
    assert "Trecho original (em inglês):" in r.summary_pt
    assert "IA aplicada à saúde" in r.relevance_reason
    assert r.method == "heuristico"


def test_llm_brazil():
    r = S.summarize(raw("Large language models for triage in the Brazilian SUS",
                        "We evaluated a large language model in SUS emergency units in Brazil."))
    assert r.theme == "LLMs e assistentes clínicos"
    assert "Envolve IA generativa / modelo de linguagem" in r.key_points
    assert "Brasil" in r.relevance_reason


def test_no_topic_low_relevance():
    r = S.summarize(raw("Perspectives on technology", ""))
    assert r.theme == "Outros"
    assert r.relevance <= 30
    assert r.key_points == ["Ler o resumo completo na fonte"]


def test_audience_fit_ordering():
    """O que interessa à liga (IA + saúde, Brasil, português, estudantes) fica acima do resto."""
    br = S.summarize(RawItem(
        "g1", "a", "u", "Hospital do SUS em Minas usa inteligência artificial para ajudar residentes",
        "Ferramenta de IA apoia estudantes e residentes no pronto-socorro.", kind="noticia", lang="pt",
        source_name="G1", source_weight=15, published_at=TODAY))
    generic_ai = S.summarize(RawItem(
        "verge", "b", "u", "OpenAI ships a faster model for coding", "New model for developers.",
        kind="noticia", lang="en", source_name="The Verge", source_weight=15, published_at=TODAY))
    assert generic_ai.theme == "IA em geral"
    assert br.relevance > generic_ai.relevance + 20
    assert "em português" in br.relevance_reason or "Brasil" in br.relevance_reason


def test_mentions_and_preprint_effects():
    base = dict(title="AI model predicts sepsis in hospital patients", abstract="Clinical AI for sepsis.",
                source_weight=15, published_at=TODAY)
    one = S.summarize(RawItem("a", "1", "u", kind="noticia", **base))
    three = S.summarize(RawItem("a", "1", "u", kind="noticia", mentions=3, **base))
    assert three.relevance > one.relevance and "em 3 fontes" in three.relevance_reason
    art = S.summarize(RawItem("a", "1", "u", kind="artigo", **base))
    pre = S.summarize(RawItem("a", "1", "u", kind="preprint", **base))
    assert pre.relevance < art.relevance
    assert "sem revisão por pares" in pre.summary_pt


def test_video_summary_names_channel():
    r = S.summarize(RawItem("yt", "v", "u", "How AI is changing radiology", "A talk about AI in radiology.",
                            kind="video", source_name="Stanford AIMI", on_topic=True))
    assert r.summary_pt.startswith("Vídeo do canal Stanford AIMI sobre")


def test_police_story_is_penalized():
    """Pauta policial que cita IA ou medicina cai na nota, inclusive "preso" e "FBI" como palavras inteiras."""
    base = "Inteligência artificial ajuda médicos a detectar câncer"
    clean = S.summarize(raw(base, "", lang="pt"))
    for title in (f"Estudante preso: {base}", f"FBI investiga: {base}"):
        assert S.summarize(raw(title, "", lang="pt")).relevance < clean.relevance, title
    # "presos" dentro de outra palavra (ex.: "representa") não é pauta policial
    assert S.summarize(raw(f"{base} e representa avanço", "", lang="pt")).relevance >= clean.relevance - 5
