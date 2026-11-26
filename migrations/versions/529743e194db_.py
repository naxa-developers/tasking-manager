"""add feedback to rag chat turns

Revision ID: 529743e194db
Revises: 9e7c1a4b2d6f
Create Date: 2026-11-26 00:00:00.000000

"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "529743e194db"
down_revision = "9e7c1a4b2d6f"
branch_labels = None
depends_on = None


def upgrade():
    # Thumbs up (1) / down (-1) and an optional note on one chat answer, set
    # by the turn's owner. Feeds the evaluation set; chat's own table only.
    op.add_column("rag_turns", sa.Column("feedback", sa.SmallInteger(), nullable=True))
    op.add_column(
        "rag_turns",
        sa.Column("feedback_comment", sa.String(length=500), nullable=True),
    )
    op.add_column("rag_turns", sa.Column("feedback_at", sa.DateTime(), nullable=True))
    op.create_check_constraint(
        "ck_rag_turns_feedback", "rag_turns", "feedback IS NULL OR feedback IN (-1, 1)"
    )
    op.create_index(
        "ix_rag_turns_feedback",
        "rag_turns",
        ["feedback"],
        unique=False,
        postgresql_where=sa.text("feedback IS NOT NULL"),
    )


def downgrade():
    op.drop_index("ix_rag_turns_feedback", table_name="rag_turns")
    op.drop_constraint("ck_rag_turns_feedback", "rag_turns", type_="check")
    op.drop_column("rag_turns", "feedback_at")
    op.drop_column("rag_turns", "feedback_comment")
    op.drop_column("rag_turns", "feedback")
