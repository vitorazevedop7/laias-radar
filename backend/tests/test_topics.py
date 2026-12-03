from app.topics import clean_html, dedupe_key, is_relevant_topic, topics


def test_topics_en_pt_and_lowercase_ia_verb():
    assert topics("Inteligência artificial no diagnóstico de câncer")[:2] == (True, True)
    assert topics("IA ajuda médicos no SUS")[:2] == (True, True)
    assert topics("Ele ia ao mercado comprar pão")[0] is False  # "ia" verbo não é IA
    assert topics("ChatGPT passes medical exam")[:2] == (True, True)


def test_relevance_filter():
    assert is_relevant_topic("New smartphone camera review", False) is False
    assert is_relevant_topic("New drug lowers blood pressure in trial", False) is False  # saúde sem tecnologia
    assert is_relevant_topic("Telemedicine app expands care in rural hospitals", False) is True
    assert is_relevant_topic("OpenAI releases new model", False) is True  # IA geral entra, nota decide
    assert is_relevant_topic("Qualquer coisa", True) is True  # fonte já é de IA em saúde


def test_dedupe_key_ignores_outlet_suffix_and_accents():
    a = dedupe_key("IA da Google detecta câncer de mama mais cedo - Folha de S.Paulo")
    b = dedupe_key("IA da Google detecta cancer de mama mais cedo - G1")
    assert a == b == "ia da google detecta cancer de mama mais cedo"


def test_clean_html():
    assert clean_html("<p>Olá &amp; <b>mundo</b></p>") == "Olá & mundo"
