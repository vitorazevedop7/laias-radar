"""Provedor heurístico: determinístico, sem rede. Serve de base até a IA ser decidida.

A nota (0-100) responde a uma pergunta: "isto interessa a quem está na LAIAS?" — estudantes de
medicina, residentes, professores e pesquisadores de ciências médicas. Pesa a fonte, se o item une
IA e saúde, sinais que esse público valoriza (Brasil/SUS, formação médica, impacto clínico, IA
generativa, evidência forte), o tipo (vídeo, notícia, artigo, preprint), a data e quantas fontes
trouxeram a mesma história.
"""
import math
import re
from datetime import date

from app.ai.base import DraftContent, RawItem, SummaryResult
from app.topics import fold, lead, topics

# Palavras-chave em texto sem acento (fold), em inglês e português.
THEME_RULES: list[tuple[str, list[str]]] = [
    ("LLMs e assistentes clínicos", [
        "large language model", "llm", "chatgpt", "gpt-", "generative ai", "generative artificial",
        "ia generativa", "chatbot", "foundation model", "language model", "modelo de linguagem", "copilot",
        "gemini", "claude", "ai agent", "agente"]),
    ("Diagnóstico por imagem", [
        "radiolog", "imaging", "mri", "magnetic resonance", "ressonancia", "ct scan", "computed tomography",
        "tomografia", "x-ray", "raio-x", "radiograph", "mammograph", "mamografia", "ultrasound",
        "ultrassom", "histopatholog", "retinal", "retina", "fundus", "dermoscop", "segmentation",
        "exame de imagem"]),
    ("Oncologia", [
        "cancer", "tumor", "tumour", "oncolog", "carcinoma", "melanoma", "lymphoma", "linfoma",
        "leukemia", "leucemia", "metasta", "chemotherapy", "quimioterapia", "radiotherapy"]),
    ("Cardiologia", [
        "cardi", "heart", "coracao", "ecg", "electrocardiogram", "eletrocardiograma", "arrhythmia",
        "arritmia", "atrial fibrillation", "hypertension", "hipertensao", "myocardial", "infarto",
        "coronary", "heart failure", "insuficiencia cardiaca"]),
    ("Saúde mental", [
        "mental health", "saude mental", "depress", "anxiety", "ansiedade", "psychiatr", "psiquiatr",
        "suicid", "schizophreni", "esquizofreni", "bipolar", "psycholog", "psicolog", "dementia",
        "demencia", "autism", "autismo"]),
    ("Ética, viés e regulação", [
        "ethic", "etica", "bias", "vies", "fairness", "regulat", "regulac", "regulament", "privacy",
        "privacidade", "lgpd", "governance", "governanca", "accountab", "transparen", "equity",
        "liability", "fda", "anvisa", "cfm", "policy", "explainab"]),
    ("Educação médica", [
        "medical education", "educacao medica", "medical student", "estudante", "curriculum",
        "curriculo", "residency", "residencia", "teaching", "ensino", "exam", "usmle", "revalida",
        "learners", "trainee", "faculdade", "universidade", "aula"]),
    ("Gestão e operações em saúde", [
        "hospital operations", "workflow", "triage", "triagem", "scheduling", "resource allocation",
        "administrative", "electronic health record", "prontuario", "ehr", "documentation",
        "documentacao", "readmission", "cost", "custo", "health system", "sistema de saude",
        "emergency department", "pronto-socorro", "gestao"]),
    ("Genômica e medicina de precisão", [
        "genom", "genetic", "genetica", "precision medicine", "medicina de precisao", "sequencing",
        "sequenciamento", "proteom", "protein", "proteina", "variant", "biomarker", "biomarcador",
        "multi-omics", "pharmacogen", "drug discovery", "descoberta de medicamentos"]),
    ("Saúde digital e telemedicina", [
        "telemedic", "telessaude", "digital health", "saude digital", "wearable", "smartwatch", "app",
        "aplicativo", "remote monitoring", "monitoramento remoto", "robot", "robo", "healthtech"]),
]
OTHER_THEME = "Outros"
AI_GENERAL_THEME = "IA em geral"

# (chave, peso, rótulo PT, regex sobre texto sem acento)
SIGNALS: list[tuple[str, int, str, str]] = [
    ("brazil", 20, "Brasil / SUS / América Latina",
     r"brazil|brasil|latin america|america latina|\bsus\b|anvisa|\bcfm\b|ministerio da saude|fiocruz"
     r"|unified health system|einstein|sirio-libanes|hospital das clinicas|\busp\b|unifesp|ufmg"
     r"|minas gerais|belo horizonte"),
    ("education", 18, "formação médica e estudantes",
     r"medical education|educacao medica|medical students?|med students?|estudantes? de medicina"
     r"|residency|residencia medica|residents?\b|curricul|usmle|board exam|revalida|faculdade de medicina"
     r"|medical school|escola medica|ensino medico|students?\b|estudantes?\b"),
    ("clinical", 15, "impacto clínico (aprovação, ensaio, uso real)",
     r"fda (clear|approv|authoriz)|cleared by the fda|anvisa aprova|approved|aprovad|guideline|diretriz"
     r"|randomi[sz]ed|ensaio clinico|clinical trial|prospective|prospectivo|deployed|implementad"
     r"|real-world|mundo real|em uso no hospital|rolled out"),
    ("llm", 12, "IA generativa / LLMs",
     r"large language model|\bllms?\b|chatgpt|\bgpt-?\d|generative|generativa|chatbot|\bclaude\b"
     r"|\bgemini\b|copilot|ai agent|agentes? de ia|agentic|modelo de linguagem"),
    ("evidence", 10, "evidência forte (revisão sistemática, validação externa)",
     r"systematic review|meta-analys|revisao sistematica|meta-analise|external(ly)? validat"
     r"|validacao externa|multi-?cent|multicentr"),
    ("ethics", 8, "ética, viés e regulação",
     r"ethic|\betica\b|\bbias\b|\bvies\b|regulat|regulac|regulament|privacy|privacidade|lgpd|liability"),
    ("career", 8, "carreira e futuro da medicina",
     r"career|carreira|\bjobs?\b|replace (doctors|physicians|radiologists)|substituir (os )?medicos"
     r"|future of medicine|futuro da medicina|workforce|mercado de trabalho"),
]
KEY_POINT_TEXT = {
    "brazil": "Menciona Brasil, América Latina ou SUS",
    "education": "Toca em formação médica ou estudantes",
    "clinical": "Aprovação, ensaio clínico ou uso real",
    "llm": "Envolve IA generativa / modelo de linguagem",
    "evidence": "Evidência forte (revisão sistemática ou validação externa)",
    "ethics": "Discute ética, viés ou regulação",
    "career": "Fala de carreira e do futuro da medicina",
}
KIND_BONUS = {"video": 6, "noticia": 0, "artigo": 0, "preprint": -4}
# Pauta policial que cita IA ou medicina ("estudante de medicina preso...") não é conteúdo para a liga.
POLICE_RX = re.compile(r"\bpres[oa]s?\b|prisao|policia|crime|assassin|homicid|matar|sequestr|suspeit|\bfbi\b"
                       r"|arrested|murder|indicted")
READ_MORE = {"artigo": "Ler o resumo completo na fonte", "preprint": "Ler o preprint completo na fonte",
             "noticia": "Ler a notícia completa na fonte", "video": "Assistir ao vídeo completo"}


def _detect_theme(text: str, health: bool, ai: bool) -> str:
    if ai and not health:
        return AI_GENERAL_THEME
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


def _lower_theme(theme: str) -> str:
    """"Oncologia" -> "oncologia", mas "LLMs e ..." e "IA em geral" mantêm a sigla."""
    first = theme.split()[0]
    return theme if first.isupper() or first[1:2].isupper() else theme[0].lower() + theme[1:]


def detect_signals(text: str) -> list[tuple[str, int, str]]:
    """Sinais de interesse para o público da LAIAS. `text` já sem acento e em minúsculas."""
    return [(k, w, label) for k, w, label, rx in SIGNALS if re.search(rx, text)]


class HeuristicSummarizer:
    def __init__(self, today: date | None = None) -> None:
        self._today = today

    def summarize(self, raw: RawItem) -> SummaryResult:
        text = fold(f"{raw.title} {raw.abstract}")
        ai, health, tech = topics(lead(raw.title, raw.abstract))
        if raw.on_topic:
            ai = health = True
        theme = _detect_theme(text, health, ai)
        signals = detect_signals(text)

        reasons: list[tuple[int, str]] = []
        score = max(0, min(30, raw.source_weight))
        # Os sinais de público valem inteiros só quando o item une IA e saúde.
        if ai and health:
            score += 30
            reasons.append((30, "IA aplicada à saúde"))
            factor = 1.0
        elif health and tech:
            score += 12
            reasons.append((12, "tecnologia em saúde"))
            factor = 0.5
        else:
            factor = 0.4
        for _, w, label in signals:
            w = round(w * factor)
            score += w
            reasons.append((w, label))
        if raw.lang == "pt":
            w = round(15 * factor)  # o público é brasileiro: conteúdo em português pesa
            score += w
            reasons.append((w, "em português"))
        if POLICE_RX.search(fold(raw.title)):
            score -= 40
        score += KIND_BONUS.get(raw.kind, 0)
        if raw.kind in ("artigo", "preprint") and not raw.abstract:
            score -= 5
        if raw.published_at:
            age = ((self._today or date.today()) - raw.published_at).days
            if age <= 2:
                score += 8
            elif age <= 7:
                score += 4
        if raw.mentions > 1:
            bonus = min(30, 10 * (raw.mentions - 1))
            score += bonus
            reasons.append((bonus, f"em {raw.mentions} fontes"))

        # Curva de saturação: a ordem se mantém mesmo com muitos sinais somados.
        relevance = max(0, min(99, round(100 * (1 - math.exp(-max(0, score) / 75)))))
        reasons.sort(key=lambda r: -r[0])
        top = [label for _, label in reasons[:3]]
        reason = ("Por quê: " + "; ".join(top) + ".") if top else "Sem sinais fortes de interesse para a liga."

        summary = self._summary(raw, theme)
        points = [KEY_POINT_TEXT[k] for k, _, _ in sorted(signals, key=lambda s: -s[1])][:3]
        if not points:
            points = [READ_MORE.get(raw.kind, READ_MORE["artigo"])]
        return SummaryResult(summary, points, theme, relevance, reason[:255], "heuristico")

    @staticmethod
    def _summary(raw: RawItem, theme: str) -> str:
        where = raw.journal or raw.source_name
        intro = {
            "artigo": f"Artigo em {where}" if where else "Artigo",
            "preprint": f"Preprint{f' em {where}' if where else ''} (ainda sem revisão por pares)",
            "noticia": f"Notícia de {raw.source_name}" if raw.source_name else "Notícia",
            "video": f"Vídeo do canal {raw.source_name}" if raw.source_name else "Vídeo",
        }.get(raw.kind, "Item")
        summary = f"{intro} sobre {_lower_theme(theme)}. "
        if raw.abstract:
            label = "Trecho original (em inglês): " if raw.lang != "pt" else "Trecho original: "
            summary += label + _first_sentences(raw.abstract)
        else:
            summary += "A fonte não traz descrição; abra o link para ver o conteúdo."
        return summary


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
    "Saúde digital e telemedicina": ["#SaudeDigital", "#Telemedicina"],
    "IA em geral": ["#InteligenciaArtificial", "#Tecnologia"],
    "Outros": ["#SaudeDigital", "#InovacaoEmSaude"],
}
BASE_HASHTAGS = ["#LAIAS", "#IAnaSaude", "#MedicinaFCMMG"]
DRAFT_FOOTER = "> Rascunho gerado automaticamente — revisar antes de publicar."
_WHAT = {"artigo": "O que o estudo fez.", "preprint": "O que o estudo fez.",
         "noticia": "O que aconteceu.", "video": "Do que o vídeo trata."}
_NEW = {"artigo": "Nova pesquisa", "preprint": "Novo preprint", "noticia": "Novidade", "video": "Vídeo recomendado"}


def _hashtags(theme: str) -> list[str]:
    return BASE_HASHTAGS + THEME_HASHTAGS.get(theme, THEME_HASHTAGS[OTHER_THEME])


class HeuristicDraftWriter:
    def write(self, item, kind: str) -> DraftContent:
        points = list(item.key_points) or ["Ver o conteúdo completo na fonte"]
        tags = _hashtags(item.theme)
        theme = _lower_theme(item.theme)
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
            f"**{_WHAT.get(item.kind, _WHAT['artigo'])}** {item.summary_pt}",
            "**Por que importa para estudantes de medicina.** Entender como essas ferramentas são "
            "avaliadas, e quais limites elas têm, faz parte da formação do médico que vai atuar ao lado delas.",
            f"**Fonte:** [{item.title}]({item.url})",
            DRAFT_FOOTER,
        ])
        return DraftContent(item.title, content, None, tags)

    def _caption(self, item, theme, points, tags) -> DraftContent:
        bullets = (points + ["Resultados completos disponíveis no artigo original"] * 3)[:3]
        lines = [
            f"{_NEW.get(item.kind, _NEW['artigo'])} sobre {theme}: o que estudantes de medicina precisam saber.",
            "",
            *[f"- {b}" for b in bullets],
            "",
            "Quer entender melhor? Link na bio.",
            "",
            f"Fonte: {item.title} ({item.journal or item.source_name or 'fonte original'}) — {item.url}",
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
            "Por que importa: futuros médicos vão trabalhar com essas ferramentas e precisam avaliá-las "
            "com olhar crítico.",
            f"Quer ver mais? Fonte: {item.url} | Link na bio",
        ]
        content = "\n\n---\n\n".join(f"Slide {i}: {s}" for i, s in enumerate(slides, 1))
        content += "\n\n" + DRAFT_FOOTER
        return DraftContent(item.title, content, slides, tags)
