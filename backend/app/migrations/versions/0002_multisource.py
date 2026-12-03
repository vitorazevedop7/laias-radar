"""Varredura multifonte: tipo, veículo, idioma, imagem, deduplicação e menções.

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("items") as b:
        b.alter_column("source", type_=sa.String(64))
        b.alter_column("url", type_=sa.Text)
        b.add_column(sa.Column("source_name", sa.String(128), nullable=False, server_default="PubMed"))
        b.add_column(sa.Column("kind", sa.String(16), nullable=False, server_default="artigo"))
        b.add_column(sa.Column("lang", sa.String(8), nullable=False, server_default="en"))
        b.add_column(sa.Column("image_url", sa.Text))
        b.add_column(sa.Column("dedupe_key", sa.String(200), nullable=False, server_default=""))
        b.add_column(sa.Column("mentions", sa.Integer, nullable=False, server_default="1"))
        b.add_column(sa.Column("seen_in", sa.JSON, nullable=False, server_default="[]"))
    op.create_index("ix_items_kind", "items", ["kind"])
    op.create_index("ix_items_dedupe_key", "items", ["dedupe_key"])
    with op.batch_alter_table("collection_runs") as b:
        b.alter_column("source", type_=sa.String(64))


def downgrade() -> None:
    op.drop_index("ix_items_dedupe_key", "items")
    op.drop_index("ix_items_kind", "items")
    with op.batch_alter_table("items") as b:
        for col in ("seen_in", "mentions", "dedupe_key", "image_url", "lang", "kind", "source_name"):
            b.drop_column(col)
