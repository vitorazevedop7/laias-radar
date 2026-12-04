"""Como o Radar escolhe os destaques da semana (a lista que aparece na tela).

A ordem vem da nota das regras (app/ai/heuristic.py). Daqui sai a mesma lista usada pela tela
(rota /api/items) e pela IA, que escreve o resumo exatamente desses itens (app/ai/enrich.py).
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Item

HIGHLIGHTS_LIMIT = 30  # destaques por semana
PER_SOURCE = 4  # no máximo 4 itens do mesmo veículo

# Fração máxima de cada tipo na lista "Todos": artigos não engolem notícias e vídeos.
KIND_SHARE = {"artigo": 0.3, "preprint": 0.1, "noticia": 0.4, "video": 0.2}


def pick_highlights(rows: list[Item], limit: int, per_source: int | None,
                    kind_share: dict[str, float] | None) -> list[Item]:
    """Os mais relevantes, com limite por veículo e cotas por tipo; vaga que sobra vai para a maior nota."""
    picked: list[Item] = []
    skipped: list[Item] = []
    per: dict[str, int] = {}
    per_kind: dict[str, int] = {}
    for it in rows:
        outlet = it.source_name or it.source
        if per_source is not None and per.get(outlet, 0) >= per_source:
            continue  # diversidade: nenhum veículo domina a lista
        if kind_share is not None and per_kind.get(it.kind, 0) >= round(limit * kind_share.get(it.kind, 1)):
            skipped.append(it)
            continue
        per[outlet] = per.get(outlet, 0) + 1
        per_kind[it.kind] = per_kind.get(it.kind, 0) + 1
        picked.append(it)
        if len(picked) >= limit:
            return picked
    for it in skipped:  # cotas não preenchidas: completa com o que ficou de fora
        outlet = it.source_name or it.source
        if per_source is not None and per.get(outlet, 0) >= per_source:
            continue
        per[outlet] = per.get(outlet, 0) + 1
        picked.append(it)
        if len(picked) >= limit:
            break
    return sorted(picked, key=lambda i: (-i.relevance, i.id))


def week_highlights(db: Session, week: str) -> list[Item]:
    """Os destaques da semana, como a tela mostra na aba "Tudo", sem filtro nem busca."""
    rows = db.scalars(select(Item).where(Item.week == week).order_by(Item.relevance.desc(), Item.id)).all()
    return pick_highlights(rows, HIGHLIGHTS_LIMIT, PER_SOURCE, KIND_SHARE)
