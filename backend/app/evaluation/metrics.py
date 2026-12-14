"""Compara a IA e as regras com os rótulos de uma pessoa.

    uv run python -m app.evaluation.metrics            # lê eval/amostra.json e eval/rotulos.json

Rótulos (eval/rotulos.json, gerado por eval/rotular.html): {"<id>": {"tema": bool, "interesse": 0-3}}
- tema: o item é IA (ou dados/algoritmos) aplicada à saúde ou à formação médica?
- interesse: 0 nenhum, 1 baixo, 2 médio, 3 alto — para estudantes, residentes e professores de medicina.

Duas perguntas:
1. Veto: quando a IA tira um item do topo por "fora do tema", acerta? (classe positiva = fora do tema)
   A amostra tem mais vetados que a população; contagens são reponderadas pelo tamanho de cada estrato.
2. Ordem: a nota da IA acompanha o interesse da pessoa melhor que a nota das regras? (Spearman)
Intervalos de 95% por bootstrap estratificado (reamostra dentro de cada estrato).
"""
import json
import random
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "eval"
Row = dict


def join(sample: dict, labels: dict) -> list[Row]:
    """Itens da amostra que já têm rótulo, com o peso do estrato (população / amostra)."""
    rows = [dict(r, **labels[str(r["id"])]) for r in sample["itens"] if str(r["id"]) in labels]
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["estrato"]] = counts.get(r["estrato"], 0) + 1
    for r in rows:
        r["peso"] = sample["populacao"][r["estrato"]] / counts[r["estrato"]]
    return rows


def veto(rows: list[Row]) -> dict:
    """Matriz de confusão reponderada do veto da IA; positivo = fora do tema."""
    tp = fp = fn = tn = 0.0
    for r in rows:
        off_ai, off_human = not r["ia_relevante"], not r["tema"]
        w = r["peso"]
        if off_ai and off_human:
            tp += w
        elif off_ai:
            fp += w
        elif off_human:
            fn += w
        else:
            tn += w
    n = tp + fp + fn + tn
    po = (tp + tn) / n if n else 0.0
    pe = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / (n * n) if n else 0.0
    return {
        "precisao": tp / (tp + fp) if tp + fp else None,
        "revocacao": tp / (tp + fn) if tp + fn else None,
        "acuracia": po,
        "kappa": (po - pe) / (1 - pe) if pe < 1 else None,
        "fora_do_tema": (tp + fn) / n if n else 0.0,  # sem a IA, esta fração do topo estaria fora do tema
        "matriz": {"vp": tp, "fp": fp, "fn": fn, "vn": tn},
    }


def ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2 + 1  # empates ganham a posição média
        i = j + 1
    return out


def spearman(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) < 3:
        return None
    rx, ry = ranks(xs), ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    vx = sum((a - mx) ** 2 for a in rx)
    vy = sum((b - my) ** 2 for b in ry)
    return cov / (vx * vy) ** 0.5 if vx and vy else None


def final_ai(r: Row) -> float:
    """Nota que a IA dá na prática: vetado sai do topo (conta como 0)."""
    return 0 if not r["ia_relevante"] else (r["nota_ia"] or 0)


def order(rows: list[Row]) -> dict:
    human = [r["interesse"] for r in rows]
    kept = [r for r in rows if r["ia_relevante"]]
    return {
        "regras": spearman([r["nota_regras"] for r in rows], human),
        "ia": spearman([final_ai(r) for r in rows], human),
        "regras_mantidos": spearman([r["nota_regras"] for r in kept], [r["interesse"] for r in kept]),
        "ia_mantidos": spearman([r["nota_ia"] or 0 for r in kept], [r["interesse"] for r in kept]),
    }


def top_hits(rows: list[Row], key: Callable[[Row], float], k: int) -> float | None:
    """Dos k itens que o método põe no topo da amostra, fração que a pessoa achou de interesse médio ou alto."""
    top = sorted(rows, key=lambda r: (-key(r), r["id"]))[:k]
    return sum(r["interesse"] >= 2 for r in top) / len(top) if top else None


def bootstrap(rows: list[Row], stat: Callable[[list[Row]], float | None], n: int = 2000,
              seed: int = 7) -> tuple[float, float] | None:
    rng = random.Random(seed)
    groups: dict[str, list[Row]] = {}
    for r in rows:
        groups.setdefault(r["estrato"], []).append(r)
    values = []
    for _ in range(n):
        res = [rng.choice(g) for g in groups.values() for _ in g]
        v = stat(res)
        if v is not None:
            values.append(v)
    if len(values) < n * 0.9:
        return None
    values.sort()
    return values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]


def report(rows: list[Row]) -> dict:
    k = max(5, round(len(rows) * 0.25))
    return {
        "n": len(rows),
        "estratos": {s: sum(r["estrato"] == s for r in rows) for s in sorted({r["estrato"] for r in rows})},
        "veto": veto(rows),
        "veto_ic": {m: bootstrap(rows, lambda rs, m=m: veto(rs)[m]) for m in ("precisao", "revocacao", "kappa")},
        "ordem": order(rows),
        "ordem_ic": {m: bootstrap(rows, lambda rs, m=m: order(rs)[m]) for m in ("regras", "ia")},
        "diferenca_ic": bootstrap(rows, lambda rs: (lambda o: None if None in (o["ia"], o["regras"])
                                                     else o["ia"] - o["regras"])(order(rs))),
        "topo_k": k,
        "topo_regras": top_hits(rows, lambda r: r["nota_regras"], k),
        "topo_ia": top_hits(rows, final_ai, k),
    }


def main() -> None:
    sample = json.loads((ROOT / "amostra.json").read_text(encoding="utf-8"))
    labels = json.loads((ROOT / "rotulos.json").read_text(encoding="utf-8"))
    out = report(join(sample, labels))
    (ROOT / "resultado.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
