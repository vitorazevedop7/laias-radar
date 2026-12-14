from types import SimpleNamespace

import pytest

from app.evaluation.metrics import join, ranks, report, spearman, top_hits, veto
from app.evaluation.sample import draw, stratum


def row(i, estrato, ia_relevante, tema, interesse=2, nota_regras=50, nota_ia=70, peso=1.0):
    return {"id": i, "estrato": estrato, "ia_relevante": ia_relevante, "tema": tema, "interesse": interesse,
            "nota_regras": nota_regras, "nota_ia": nota_ia, "peso": peso}


def test_ranks_average_ties():
    assert ranks([10, 20, 20, 30]) == [1, 2.5, 2.5, 4]


def test_spearman_perfect_and_inverse():
    assert spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1)
    assert spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1)
    assert spearman([1, 2], [1, 2]) is None


def test_veto_confusion_is_reweighted_by_stratum():
    # 2 vetados na amostra representam 2 da população; 2 mantidos representam 20.
    rows = [row(1, "vetado", False, False), row(2, "vetado", False, True),
            row(3, "mantido", True, True, peso=10), row(4, "mantido", True, False, peso=10)]
    v = veto(rows)
    assert v["precisao"] == pytest.approx(0.5)         # 1 dos 2 vetos estava certo
    assert v["revocacao"] == pytest.approx(1 / 11)     # 1 fora do tema vetado, 10 (reponderados) passaram
    assert v["matriz"] == {"vp": 1, "fp": 1, "fn": 10, "vn": 10}
    assert v["fora_do_tema"] == pytest.approx(11 / 22)


def test_join_keeps_only_labeled_and_sets_weights():
    sample = {"populacao": {"vetado": 10, "mantido": 90},
              "itens": [{"id": 1, "estrato": "vetado"}, {"id": 2, "estrato": "mantido"},
                        {"id": 3, "estrato": "mantido"}]}
    labels = {"1": {"tema": False, "interesse": 0}, "3": {"tema": True, "interesse": 3}}
    rows = join(sample, labels)
    assert [r["id"] for r in rows] == [1, 3]
    assert [r["peso"] for r in rows] == [10, 90]


def test_top_hits_and_report_shape():
    rows = [row(i, "mantido", True, True, interesse=3 if i < 5 else 0, nota_regras=i, nota_ia=100 - i)
            for i in range(20)]
    assert top_hits(rows, lambda r: r["nota_ia"], 5) == 1.0   # a IA põe no topo os de interesse alto
    assert top_hits(rows, lambda r: r["nota_regras"], 5) == 0.0
    out = report(rows)
    assert out["n"] == 20
    assert out["ordem"]["ia"] > out["ordem"]["regras"]


def test_draw_is_reproducible_and_oversamples_vetoed():
    items = [SimpleNamespace(id=i, ai_relevant=i % 5 != 0, ai_score=(i * 7) % 100) for i in range(200)]
    a, sizes = draw(items, n_vetoed=10, n_kept=30, seed=1)
    b, _ = draw(items, n_vetoed=10, n_kept=30, seed=1)
    assert [i.id for i in a] == [i.id for i in b]
    assert sizes["vetado"] == 40
    assert sum(stratum(i) == "vetado" for i in a) == 10
    assert 28 <= sum(stratum(i) != "vetado" for i in a) <= 32
