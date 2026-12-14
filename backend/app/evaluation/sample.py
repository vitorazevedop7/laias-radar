"""Sorteia a amostra para rotular: itens que a IA já reavaliou, estratificados pelo veredito dela.

    uv run python -m app.evaluation.sample [--vetados 30] [--mantidos 50] [--semente 7]

Grava `eval/amostra.json` na raiz do repositório. A tela de rotular (eval/rotular.html) não mostra
a nota das regras nem a da IA: quem rotula julga às cegas.

Estratos: os itens que a IA vetou (fora do tema) são poucos, então entram em proporção maior; os
mantidos são sorteados por faixa de nota da IA, para cobrir do topo ao fim. O tamanho de cada estrato
na população vai junto, para as métricas reponderarem (ver metrics.py).
"""
import argparse
import json
import random
from pathlib import Path

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Item

OUT = Path(__file__).resolve().parents[3] / "eval" / "amostra.json"
TEXT_LIMIT = 1200  # o mesmo trecho que a IA recebe (app/ai/llm.py)


def stratum(it: Item) -> str:
    if not it.ai_relevant:
        return "vetado"
    score = it.ai_score or 0
    return "mantido-alto" if score >= 80 else "mantido-medio" if score >= 60 else "mantido-baixo"


def draw(items: list[Item], n_vetoed: int, n_kept: int, seed: int) -> tuple[list[Item], dict[str, int]]:
    rng = random.Random(seed)
    groups: dict[str, list[Item]] = {}
    for it in sorted(items, key=lambda i: i.id):
        groups.setdefault(stratum(it), []).append(it)
    sizes = {k: len(v) for k, v in groups.items()}
    kept_total = sum(v for k, v in sizes.items() if k != "vetado")
    picked: list[Item] = rng.sample(groups.get("vetado", []), min(n_vetoed, sizes.get("vetado", 0)))
    for k in ("mantido-alto", "mantido-medio", "mantido-baixo"):
        share = round(n_kept * sizes.get(k, 0) / kept_total) if kept_total else 0
        picked += rng.sample(groups.get(k, []), min(share, sizes.get(k, 0)))
    rng.shuffle(picked)
    return picked, sizes


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vetados", type=int, default=30)
    ap.add_argument("--mantidos", type=int, default=50)
    ap.add_argument("--semente", type=int, default=7)
    args = ap.parse_args()
    with SessionLocal() as db:
        items = db.scalars(select(Item).where(Item.ai_relevant.is_not(None))).all()
        picked, sizes = draw(items, args.vetados, args.mantidos, args.semente)
        rows = [{
            "id": it.id, "semana": it.week, "tipo": it.kind, "fonte": it.source_name, "idioma": it.lang,
            "titulo": it.title, "texto": (it.abstract or "")[:TEXT_LIMIT], "url": it.url,
            "estrato": stratum(it), "nota_regras": it.relevance,
            "ia_relevante": it.ai_relevant, "nota_ia": it.ai_score, "motivo_ia": it.ai_reason,
        } for it in picked]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"semente": args.semente, "populacao": sizes, "itens": rows},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(rows)} itens em {OUT} (população: {sizes})")


if __name__ == "__main__":
    main()
