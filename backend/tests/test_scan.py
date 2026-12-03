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
