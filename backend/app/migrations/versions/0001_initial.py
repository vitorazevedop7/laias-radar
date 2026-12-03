"""Esquema da v0.1 (só PubMed).

Revision ID: 0001
Revises:
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("source_id", sa.String(64), nullable=False),
        sa.Column("url", sa.String(512), nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("abstract", sa.Text, nullable=False),
        sa.Column("summary_pt", sa.Text, nullable=False),
        sa.Column("key_points", sa.JSON, nullable=False),
        sa.Column("theme", sa.String(64), nullable=False),
        sa.Column("relevance", sa.Integer, nullable=False),
        sa.Column("relevance_reason", sa.String(255), nullable=False),
        sa.Column("authors", sa.JSON, nullable=False),
        sa.Column("journal", sa.String(255)),
        sa.Column("published_at", sa.Date),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("week", sa.String(10), nullable=False),
        sa.Column("summary_method", sa.String(16), nullable=False),
        sa.UniqueConstraint("source", "source_id", name="uq_item_source"),
    )
    op.create_index("ix_items_theme", "items", ["theme"])
    op.create_index("ix_items_week", "items", ["week"])
    op.create_table(
        "drafts",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("item_id", sa.Integer, sa.ForeignKey("items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("title", sa.Text, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("slides", sa.JSON),
        sa.Column("hashtags", sa.JSON, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_drafts_item_id", "drafts", ["item_id"])
    op.create_table(
        "collection_runs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("source", sa.String(32), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("found", sa.Integer, nullable=False),
        sa.Column("new", sa.Integer, nullable=False),
        sa.Column("status", sa.String(8), nullable=False),
        sa.Column("error", sa.Text),
    )


def downgrade() -> None:
    op.drop_table("collection_runs")
    op.drop_index("ix_drafts_item_id", "drafts")
    op.drop_table("drafts")
    op.drop_index("ix_items_week", "items")
    op.drop_index("ix_items_theme", "items")
    op.drop_table("items")
