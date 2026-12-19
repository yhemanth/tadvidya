"""Reproduce the catalog schema created by Play evolutions 1 and 2."""

from alembic import op
import sqlalchemy as sa


revision = "0001_catalog"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS tadvidya")
    op.create_table(
        "songs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("composer", sa.String(), nullable=False),
        sa.Column("language", sa.String(), nullable=False),
        sa.Column("raagam", sa.String(), nullable=True),
        sa.Column("taalam", sa.String(), nullable=True),
        sa.Column("lyrics", sa.String(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="songs_pkey"),
        sa.UniqueConstraint("title", name="songs_title_key"),
        schema="tadvidya",
    )


def downgrade() -> None:
    op.drop_table("songs", schema="tadvidya")
