"""Avaliação da IA nos itens do topo: veto (fora do tema), nota e motivo."""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("items", sa.Column("ai_relevant", sa.Boolean, nullable=True))
    op.add_column("items", sa.Column("ai_score", sa.Integer, nullable=True))
    op.add_column("items", sa.Column("ai_reason", sa.String(255), nullable=False, server_default=""))


def downgrade() -> None:
    op.drop_column("items", "ai_reason")
    op.drop_column("items", "ai_score")
    op.drop_column("items", "ai_relevant")
