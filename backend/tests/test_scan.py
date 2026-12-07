from datetime import date

from sqlalchemy import select

from app.ai.base import RawItem
from app.collectors.base import CollectorError
from app.models import CollectionRun, Item
from app.services import run_scan
from app.sources import SourceConfig

TODAY = date.today()


def src(id, kind="noticia", weight=10, ai_health=False, lang="pt"):
    return SourceConfig(id=id, name=id.upper(), type="rss", kind=kind, lang=lang, weight=weight,
                        ai_health=ai_health, url="https://x")


class Fake:
    def __init__(self, items=None, error=None):
        self.items, self.error = items or [], error

    def collect(self, days, max_results):
        if self.error:
            raise CollectorError(self.error)
        return self.items


def news(sid, title, outlet, **kw):
    kw.setdefault("published_at", TODAY)
    return RawItem("x", sid, f"https://n/{sid}", title, "", source_name=outlet, kind="noticia", lang="pt", **kw)


def test_scan_filters_dedupes_and_counts_mentions(session_factory):
    story = "Hospital de BH usa inteligência artificial para detectar AVC"
    sources = [src("gnews-1", weight=12), src("gnews-2", weight=12), src("blog", weight=5), src("quebrada")]
    collectors = {
        "gnews-1": Fake([news("1", f"{story} - G1", "G1"), news("2", "Novo celular é lançado", "G1"),
                         news("3", "Remédio novo para pressão alta", "G1")]),
        "gnews-2": Fake([news("4", f"{story} - O Tempo", "O Tempo"), news("5", f"{story} - G1", "G1")]),
        "blog": Fake([news("6", "IA generativa no ensino médico: guia", "Blog",
                           published_at=date(2020, 1, 1))]),  # fora da janela de dias
        "quebrada": Fake(error="QUEBRADA: tempo esgotado."),
    }
    with session_factory() as db:
        out = run_scan(db, sources, days=7, collectors=collectors, workers=2)
        items = db.scalars(select(Item)).all()
        runs = db.scalars(select(CollectionRun)).all()
    assert (out["found"], out["new"], out["sources_ok"], out["sources_error"]) == (6, 1, 3, 1)
    (it,) = items  # celular (sem saúde), remédio (sem tecnologia) e o post antigo ficaram de fora
    assert it.mentions == 2 and sorted(it.seen_in) == ["G1", "O Tempo"]
    assert "em 2 fontes" in it.relevance_reason
    assert len(runs) == 4 and out["runs"][0].status == "erro"


def test_scan_skips_known_items_and_does_not_count_index_duplicates(session_factory):
    paper = "Deep learning model predicts sepsis in intensive care patients"
    art = lambda sid, outlet: RawItem("x", sid, "u", paper, "Clinical AI.", source_name=outlet, kind="artigo",
                                      published_at=TODAY)
    sources = [src("pubmed", kind="artigo", weight=18, ai_health=True, lang="en"),
               src("epmc", kind="artigo", weight=14, ai_health=True, lang="en")]
    collectors = {"pubmed": Fake([art("p1", "PubMed")]), "epmc": Fake([art("e1", "Europe PMC")])}
    with session_factory() as db:
        first = run_scan(db, sources, collectors=collectors, workers=1)
        second = run_scan(db, sources, collectors=collectors, workers=1)
        (it,) = db.scalars(select(Item)).all()
    assert first["new"] == 1 and second["new"] == 0
    assert it.source == "pubmed" and it.mentions == 1  # mesmo artigo em dois índices não é repercussão


class Recorder(Fake):
    """Guarda quantos dias a varredura pediu à fonte."""

    def collect(self, days, max_results):
        self.days = days
        return super().collect(days, max_results)


def _past_run(db, source, days_ago, status="ok"):
    from datetime import timedelta

    from app.models import utcnow

    db.add(CollectionRun(source=source, started_at=utcnow() - timedelta(days=days_ago), status=status))
    db.commit()


def test_window_covers_since_last_successful_read(session_factory):
    from datetime import timedelta

    from app.services import MAX_WINDOW_DAYS

    ids = ["semanal", "parada", "sumida", "nova", "falhou"]
    collectors = {i: Recorder() for i in ids}
    with session_factory() as db:
        _past_run(db, "semanal", 3)  # lida há 3 dias: o mínimo (7) já cobre
        _past_run(db, "parada", 20)  # três semanas sem varredura: cobre o buraco
        _past_run(db, "sumida", 90)  # parada há meses: para no teto
        _past_run(db, "falhou", 15)
        _past_run(db, "falhou", 1, status="erro")  # leitura com erro não conta
        run_scan(db, [src(i) for i in ids], days=7, collectors=collectors, workers=1)
    got = {i: collectors[i].days for i in ids}
    assert got == {"semanal": 7, "parada": 22, "sumida": MAX_WINDOW_DAYS, "nova": 7, "falhou": 17}

    # e o filtro de data acompanha a janela da fonte: item de 15 dias entra na "parada"
    old = news("p1", "Hospital usa inteligência artificial em triagem", "Parada",
               published_at=TODAY - timedelta(days=15))
    with session_factory() as db:
        out = run_scan(db, [src("parada2")], collectors={"parada2": Fake([old])}, workers=1)
        assert out["new"] == 0  # fonte nova: janela de 7 dias, item de 15 fica de fora
        _past_run(db, "parada3", 20)
        out = run_scan(db, [src("parada3")], collectors={"parada3": Fake([old])}, workers=1)
        assert out["new"] == 1
