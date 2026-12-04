"""A IA reavalia os itens de maior nota (das regras) de uma semana: veto do que está fora do tema e nota própria.

As regras continuam fazendo a triagem grossa e a nota inicial de todos os itens. Para os REVIEW_TOP de cada
semana, a nota da IA passa a valer nos destaques (`Item.score`); o que ela marcar como fora do tema sai dos
destaques. Empates são aceitos: quem decide entre itens empatados é a pessoa que revisa.
"""
import logging
import time
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.llm import LLMError
from app.models import Item

log = logging.getLogger(__name__)

REVIEW_TOP = 100  # itens do topo das regras que a IA reavalia por semana
BATCH = 10  # itens por pedido
PAUSE = 5  # segundos entre pedidos (plano grátis)


def review_week(db: Session, reviewer, week: str, sleep: Callable[[float], None] = time.sleep) -> dict:
    """Avalia os REVIEW_TOP das regras e, depois, todo destaque que ainda não tenha avaliação.

    A segunda parte cobre itens que entram nos destaques por cota de tipo (ex.: vídeos) sem estar
    entre os REVIEW_TOP. Repete até os destaques estarem todos avaliados (no máximo 3 rodadas extras).
    """
    from app.highlights import week_highlights

    top = db.scalars(select(Item).where(Item.week == week)
                     .order_by(Item.relevance.desc(), Item.id).limit(REVIEW_TOP)).all()
    stats = {"week": week, "reviewed": 0, "rejected": 0, "failed_batches": 0,
             "already": sum(it.ai_relevant is not None for it in top)}
    pending = [it for it in top if it.ai_relevant is None]
    for _ in range(4):
        if pending and not _review(db, reviewer, pending, stats, sleep):
            break
        pending = [it for it in week_highlights(db, week) if it.ai_relevant is None]
        if not pending:
            break
    return stats


def _review(db: Session, reviewer, pending: list[Item], stats: dict, sleep) -> bool:
    """Avalia em lotes; devolve False se a IA parou de responder (cota esgotada ou serviço fora)."""
    for n in range(0, len(pending), BATCH):
        sleep(PAUSE)
        group = pending[n:n + BATCH]
        try:
            verdicts = reviewer.review(group)
        except LLMError as e:
            stats["failed_batches"] += 1
            log.warning("IA não avaliou um lote: %s", e)
            if stats["failed_batches"] >= 3:  # continua na próxima varredura
                return False
            continue
        for it in group:
            if it.id in verdicts:
                it.ai_relevant, it.ai_score, it.ai_reason = verdicts[it.id]
                stats["reviewed"] += 1
                stats["rejected"] += not it.ai_relevant
        db.commit()
    return True
