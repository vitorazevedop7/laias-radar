"""Detecção de assunto (IA, saúde, tecnologia) e normalização de texto, em inglês e português.

Usado em dois lugares:
- no filtro da varredura (o que entra no banco), e
- na nota de relevância do provedor heurístico.
"""
import html
import re
import unicodedata

# "AI"/"IA" só em maiúsculas no texto original: "ia" minúsculo é verbo em português.
AI_UPPER = re.compile(r"\b(AI|IA|A\.I\.|I\.A\.|GenAI|LLMs?)\b")
AI_TERMS = re.compile(
    r"artificial intelligence|inteligencia artificial|machine learning|aprendizado de maquina"
    r"|deep learning|aprendizado profundo|neural net|redes? neura|large language model|\bllms?\b"
    r"|chatgpt|\bgpt-?\d|openai|anthropic|deepmind|\bgemini\b|\bclaude\b|copilot|generative|generativa"
    r"|chatbot|computer vision|visao computacional|foundation model|modelo de linguagem|language model"
    r"|ai agent|agentes? de ia|agentic|transformer model|diffusion model|multimodal model"
)
HEALTH_TERMS = re.compile(
    r"health|saude|medic|clinic|hospital|patient|paciente|disease|doenca|diagnos|cancer|tumor|oncolog"
    r"|radiolog|cardio|surg|cirurg|nurs|enferm|pharma|farmac|\bdrugs?\b|medicament|genom|protein|proteina"
    r"|mental|psychiatr|psiquiatr|therap|terap|treatment|tratamento|\bsus\b|anvisa|\bfda\b|\behr\b"
    r"|prontuario|telemedic|telessaude|epidemi|vaccin|vacin|patholog|patolog|imaging|exame|neuro"
    r"|alzheimer|diabet|pediatr|dermat|ophthalm|oftalm|biomed|physician|doctor|sepsis|stroke|\bavc\b"
)
TECH_TERMS = re.compile(
    r"digital health|saude digital|telemedic|telessaude|wearable|vestive|smartwatch|robot|robo"
    r"|\bapps?\b|aplicativo|software|startup|healthtech|interoperab|electronic health record"
    r"|prontuario eletronico|\bdevices?\b|dispositivo|sensor|virtual reality|realidade virtual"
    r"|3d print|impressao 3d|cybersec|ciberseguranca|\bdigital\b|tecnolog"
)

TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"\s+")


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def fold(text: str) -> str:
    """Minúsculas e sem acento, para casar padrões em inglês e português de uma vez."""
    return strip_accents(text).lower()


def clean_html(text: str) -> str:
    """Tira tags e entidades HTML de descrições de feed."""
    return SPACE_RE.sub(" ", html.unescape(TAG_RE.sub(" ", text or ""))).strip()


def lead(title: str, body: str, limit: int = 300) -> str:
    """Título + começo da descrição. Descrições longas (YouTube, notícias) sempre esbarram em alguma
    palavra-chave lá no fim; o assunto de verdade está no título e na abertura."""
    return f"{title} {SPACE_RE.sub(' ', body or '')[:limit]}"


def topics(text: str) -> tuple[bool, bool, bool]:
    """(fala de IA, fala de saúde, fala de tecnologia)."""
    f = fold(text)
    ai = bool(AI_UPPER.search(text) or AI_TERMS.search(f))
    return ai, bool(HEALTH_TERMS.search(f)), bool(TECH_TERMS.search(f))


def is_relevant_topic(text: str, source_on_topic: bool) -> bool:
    """O que entra no radar.

    Fontes só de IA em saúde entram inteiras. Das outras, fica o que fala de IA (a nota depois
    favorece IA + saúde) ou de tecnologia em saúde; saúde sem tecnologia e tecnologia sem saúde saem.
    """
    if source_on_topic:
        return True
    ai, health, tech = topics(text)
    return ai or (health and tech)


def dedupe_key(title: str) -> str:
    """Chave para achar a mesma história em fontes diferentes.

    Tira o " - Veículo" que o Google Notícias põe no fim, acentos e pontuação, e fica com as
    12 primeiras palavras.
    """
    t = re.sub(r"\s+[-|–—]\s+[^-|–—]{2,60}$", "", title.strip())
    words = re.sub(r"[^a-z0-9 ]", " ", fold(t)).split()
    return " ".join(words[:12])[:200]
