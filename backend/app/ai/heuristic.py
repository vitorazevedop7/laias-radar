"""Provedor heurístico: determinístico, sem rede. Serve de base até a IA ser decidida."""
import math
import re
from datetime import date

from app.ai.base import DraftContent, RawItem, SummaryResult

THEME_RULES: list[tuple[str, list[str]]] = [
    ("LLMs e assistentes clínicos", [
        "large language model", "llm", "chatgpt", "gpt-4", "gpt-3", "generative ai", "generative artificial",
        "chatbot", "foundation model", "language model", "clinical copilot"]),
    ("Diagnóstico por imagem", [
        "radiolog", "imaging", "mri", "magnetic resonance", "ct scan", "computed tomography", "x-ray",
        "radiograph", "mammograph", "ultrasound", "pathology slide", "histopatholog", "retinal", "fundus",
        "dermoscop", "segmentation"]),
    ("Oncologia", [
        "cancer", "tumor", "tumour", "oncolog", "carcinoma", "melanoma", "lymphoma", "leukemia",
        "metasta", "chemotherapy", "radiotherapy"]),
    ("Cardiologia", [
        "cardi", "heart", "ecg", "electrocardiogram", "arrhythmia", "atrial fibrillation", "hypertension",
        "myocardial", "coronary", "heart failure"]),
    ("Saúde mental", [
        "mental health", "depress", "anxiety", "psychiatr", "suicid", "schizophreni", "bipolar",
        "psycholog", "dementia", "autism"]),
    ("Ética, viés e regulação", [
        "ethic", "bias", "fairness", "regulat", "privacy", "governance", "accountab", "transparen",
        "equity", "liability", "fda", "policy", "explainab"]),
    ("Educação médica", [
        "medical education", "medical student", "curriculum", "residency", "teaching", "exam",
        "usmle", "learners", "trainee"]),
    ("Gestão e operações em saúde", [
        "hospital operations", "workflow", "triage", "scheduling", "resource allocation", "administrative",
        "electronic health record", "ehr", "documentation burden", "readmission", "cost", "health system",
        "emergency department"]),
    ("Genômica e medicina de precisão", [
        "genom", "genetic", "precision medicine", "sequencing", "proteom", "variant", "biomarker",
        "multi-omics", "pharmacogen"]),
]
OTHER_THEME = "Outros"

# (chave, peso, rótulo PT, regex)
SIGNALS: list[tuple[str, int, str, str]] = [
    ("external", 20, "validação externa", r"external(ly)? validat|independent (cohort|dataset)|multi-?cent"),
    ("clinical", 20, "validação clínica / estudo prospectivo",
     r"randomi[sz]ed|\brct\b|prospective|clinical trial|clinical validation"),
    ("llm", 15, "uso de LLMs / IA generativa",
     r"large language model|\bllms?\b|generative ai|generative artificial|chatgpt|gpt-4"),
    ("brazil", 20, "menção ao Brasil / América Latina / SUS",
     r"brazil|brasil|latin america|\bsus\b|unified health system"),
    ("review", 15, "revisão sistemática / meta-análise", r"systematic review|meta-analys|scoping review"),
    ("sample", 8, "amostra descrita",
     r"\b\d{3,}[\d,]*\s+(patients|participants|cases|images|subjects|individuals|records)|sample size"),
]
KEY_POINT_TEXT = {
    "external": "Validação externa reportada",
    "clinical": "Ensaio clínico ou estudo prospectivo",
    "llm": "Envolve modelo de linguagem (LLM)",
    "brazil": "Menciona Brasil, América Latina ou SUS",
    "review": "Revisão sistemática / meta-análise",
    "sample": "Descreve tamanho de amostra",
}

THEME_HASHTAGS = {
    "Diagnóstico por imagem": ["#Radiologia", "#IAemImagem"],
    "Oncologia": ["#Oncologia", "#IAnaOncologia"],
    "Cardiologia": ["#Cardiologia", "#IAnaCardiologia"],
    "Saúde mental": ["#SaudeMental", "#IAeSaudeMental"],
    "LLMs e assistentes clínicos": ["#LLM", "#IAGenerativa"],
    "Ética, viés e regulação": ["#EticaemIA", "#RegulacaoDeIA"],
    "Educação médica": ["#EducacaoMedica", "#IAnaEducacao"],
    "Gestão e operações em saúde": ["#GestaoEmSaude", "#SaudeDigital"],
    "Genômica e medicina de precisão": ["#Genomica", "#MedicinaDePrecisao"],
    "Outros": ["#SaudeDigital", "#InovacaoEmSaude"],
}
BASE_HASHTAGS = ["#LAIAS", "#IAnaSaude", "#MedicinaFCMMG"]
DRAFT_FOOTER = "> Rascunho gerado automaticamente — revisar antes de publicar."


def _detect_theme(text: str) -> str:
    best, best_score = OTHER_THEME, 0
    for theme, kws in THEME_RULES:
        score = sum(text.count(k) for k in kws)
        if score > best_score:
            best, best_score = theme, score
    return best


def _first_sentences(text: str, limit: int = 320) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    parts = re.split(r"(?<=[.!?])\s+", text)
    out = parts[0]
    if len(parts) > 1 and len(out) + len(parts[1]) < limit:
        out += " " + parts[1]
    if len(out) > limit:
        out = out[: limit - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return out


def detect_signals(text: str) -> list[tuple[str, int, str]]:
    return [(k, w, label) for k, w, label, rx in SIGNALS if re.search(rx, text)]


class HeuristicSummarizer:
    def __init__(self, today: date | None = None) -> None:
        self._today = today

    def summarize(self, raw: RawItem) -> SummaryResult:
        text = f"{raw.title} {raw.abstract}".lower()
        theme = _detect_theme(text)
        signals = detect_signals(text)

        score = 20 + sum(w for _, w, _ in signals)
        reasons = sorted(signals, key=lambda s: -s[1])
        if raw.abstract:
            score += 10
        if raw.published_at:
            age = ((self._today or date.today()) - raw.published_at).days
            if age <= 30:
                score += 10
                reasons.append(("recent", 10, "publicação recente"))
            elif age <= 90:
                score += 5
        # Curva de saturação em vez de corte: a soma bruta passa de 100 com vários sinais,
        # e o corte empatava os melhores itens em 100. Assim a ordem é preservada.
        relevance = max(0, min(99, round(100 * (1 - math.exp(-score / 60)))))
        reasons.sort(key=lambda s: -s[1])
        top = [label for _, _, label in reasons[:2]]
        reason = ("Sinais: " + "; ".join(top) + ".") if top else "Sem sinais fortes de relevância no resumo."

        where = f" em {raw.journal}" if raw.journal else ""
        summary = f"Estudo{where} sobre {theme.lower()}. "
        if raw.abstract:
            summary += "Destaque do resumo original (em inglês): " + _first_sentences(raw.abstract)
        else:
            summary += "O PubMed não traz resumo para este artigo; consulte a fonte."
        points = [KEY_POINT_TEXT[k] for k, _, _ in sorted(signals, key=lambda s: -s[1])][:3]
        if not points:
            points = ["Ler o resumo completo no PubMed"]
        return SummaryResult(summary, points, theme, relevance, reason, "heuristico")


def _hashtags(theme: str) -> list[str]:
    return BASE_HASHTAGS + THEME_HASHTAGS.get(theme, THEME_HASHTAGS[OTHER_THEME])


class HeuristicDraftWriter:
    def write(self, item, kind: str) -> DraftContent:
        points = list(item.key_points) or ["Ler o resumo completo no PubMed"]
        tags = _hashtags(item.theme)
        theme = item.theme.lower()
        if kind == "blog":
            return self._blog(item, theme, tags)
        if kind == "legenda":
            return self._caption(item, theme, points, tags)
        if kind == "carrossel":
            return self._carousel(item, theme, points, tags)
        raise ValueError(f"Tipo de rascunho inválido: {kind}")

    def _blog(self, item, theme, tags) -> DraftContent:
        content = "\n\n".join([
            f"A inteligência artificial segue ganhando espaço em {theme}, e acompanhar a literatura "
            "recente ajuda a separar avanço real de entusiasmo passageiro.",
            f"**O que o estudo fez.** {item.summary_pt}",
            "**Por que importa para estudantes de medicina.** Entender como essas ferramentas são "
            "avaliadas, e quais limites elas têm, faz parte da formação do médico que vai atuar ao lado delas.",
            f"**Fonte:** [{item.title}]({item.url})",
            DRAFT_FOOTER,
        ])
        return DraftContent(item.title, content, None, tags)

    def _caption(self, item, theme, points, tags) -> DraftContent:
        bullets = (points + ["Resultados completos disponíveis no artigo original"] * 3)[:3]
        lines = [
            f"Nova pesquisa sobre {theme}: o que estudantes de medicina precisam saber.",
            "",
            *[f"- {b}" for b in bullets],
            "",
            "Quer entender melhor? Link na bio.",
            "",
            f"Fonte: {item.title} ({item.journal or 'PubMed'}) — {item.url}",
            "",
            " ".join(tags),
            "",
            DRAFT_FOOTER,
        ]
        text = "\n".join(lines)
        if len(text) > 2200:
            text = text[:2197].rstrip() + "..."
        return DraftContent(item.title, text, None, tags)

    def _carousel(self, item, theme, points, tags) -> DraftContent:
        key = points[0]
        slides = [
            f"{item.title}",
            f"O problema: como a IA pode ajudar em {theme}, e como saber se funciona de verdade?",
            f"O que fizeram: {item.summary_pt}",
            f"Resultado-chave: {key}. (Confira os números no artigo original.)",
            "Por que importa: futuros médicos vão trabalhar com essas ferramentas e precisam avaliá-las com olhar crítico.",
            f"Quer ler o estudo? Fonte: {item.url} | Link na bio",
        ]
        content = "\n\n---\n\n".join(f"Slide {i}: {s}" for i, s in enumerate(slides, 1))
        content += "\n\n" + DRAFT_FOOTER
        return DraftContent(item.title, content, slides, tags)
