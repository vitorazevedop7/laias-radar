"""Como o Radar escolhe os destaques da semana (a lista que aparece na tela).

A ordem vem da nota final de cada item (`Item.score`): a da IA nos itens que ela reavaliou
(app/ai/review.py) e a das regras (app/ai/heuristic.py) nos demais. O que a IA marcou como fora do
tema não entra. Daqui sai a mesma lista usada pela tela (rota /api/items) e pela IA, que escreve o
resumo exatamente desses itens (app/ai/enrich.py).
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Item

HIGHLIGHTS_LIMIT = 30  # destaques por semana
PER_SOURCE = 4  # no máximo 4 itens do mesmo veículo
MAX_TIES = 10  # empatados com o último destaque que também entram (a pessoa que revisa decide entre eles)

# Fração máxima de cada tipo na lista "Todos": artigos não engolem notícias e vídeos.
KIND_SHARE = {"artigo": 0.3, "preprint": 0.1, "noticia": 0.4, "video": 0.2}


def rank(items) -> list[Item]:
    """Ordena pela nota final; empates ficam lado a lado (ordem estável pelo id)."""
    return sorted(items, key=lambda i: (-i.score, i.id))


def pick_highlights(rows: list[Item], limit: int, per_source: int | None,
                    kind_share: dict[str, float] | None) -> list[Item]:
    """Os de maior nota, com limite por veículo e cotas por tipo; vaga que sobra vai para a maior nota.

    Se o último destaque empata com itens que ficaram de fora, eles entram também (até MAX_TIES):
    empate não é desempatado por sorteio, a pessoa que revisa escolhe.
    """
    rows = rank(it for it in rows if it.ai_relevant is not False)
    picked: list[Item] = []
    skipped: list[Item] = []
    per: dict[str, int] = {}
    per_kind: dict[str, int] = {}

    def fits_source(it: Item) -> bool:
        return per_source is None or per.get(it.source_name or it.source, 0) < per_source

    def take(it: Item) -> None:
        outlet = it.source_name or it.source
        per[outlet] = per.get(outlet, 0) + 1
        per_kind[it.kind] = per_kind.get(it.kind, 0) + 1
        picked.append(it)

    for it in rows:
        if len(picked) >= limit:
            break
        if not fits_source(it):
            continue  # diversidade: nenhum veículo domina a lista
        if kind_share is not None and per_kind.get(it.kind, 0) >= round(limit * kind_share.get(it.kind, 1)):
            skipped.append(it)
            continue
        take(it)
    for it in skipped:  # cotas não preenchidas: completa com o que ficou de fora
        if len(picked) >= limit:
            break
        if fits_source(it):
            take(it)

    if len(picked) >= limit:
        cutoff = min(i.score for i in picked)
        chosen = {i.id for i in picked}
        ties = [it for it in rows if it.score == cutoff and it.id not in chosen]
        for it in ties[:MAX_TIES]:
            if fits_source(it):
                take(it)
    return rank(picked)


def week_highlights(db: Session, week: str) -> list[Item]:
    """Os destaques da semana, como a tela mostra na aba "Tudo", sem filtro nem busca."""
    rows = db.scalars(select(Item).where(Item.week == week)).all()
    return pick_highlights(rows, HIGHLIGHTS_LIMIT, PER_SOURCE, KIND_SHARE)
