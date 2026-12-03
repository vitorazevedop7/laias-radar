from datetime import date

from app.ai.base import RawItem
from app.ai.heuristic import HeuristicSummarizer

TODAY = date(2026, 12, 3)
S = HeuristicSummarizer(today=TODAY)


def raw(title, abstract, **kw):
    return RawItem("pubmed", "1", "u", title, abstract, journal="Lancet Digit Health", **kw)


def test_imaging_with_external_validation():
    r = S.summarize(raw(
        "Deep learning for mammography screening",
        "Mammography images of 12,000 patients. External validation was performed in a prospective cohort. "
        "AUC was 0.95.", published_at=date(2026, 11, 20)))
    assert r.theme == "Diagnóstico por imagem"
    assert r.relevance >= 70  # curva de saturação: sinais fortes ficam na faixa 70-90
    assert "Validação externa reportada" in r.key_points
    assert r.summary_pt.startswith("Estudo em Lancet Digit Health sobre diagnóstico por imagem.")
    assert "Destaque do resumo original (em inglês):" in r.summary_pt
    assert r.method == "heuristico"


def test_llm_brazil():
    r = S.summarize(raw("Large language models for triage in the Brazilian SUS",
                        "We evaluated a large language model in SUS emergency units in Brazil."))
    assert r.theme == "LLMs e assistentes clínicos"
    assert "Envolve modelo de linguagem (LLM)" in r.key_points
    assert "Brasil" in r.relevance_reason


def test_no_abstract_low_relevance():
    r = S.summarize(raw("Perspectives on technology", ""))
    assert r.theme == "Outros"
    assert r.relevance <= 40
    assert r.key_points == ["Ler o resumo completo no PubMed"]
    assert 0 <= r.relevance <= 100
