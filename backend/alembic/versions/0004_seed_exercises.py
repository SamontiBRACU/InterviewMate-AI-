"""seed practice exercises

Revision ID: 0004
Revises: 0003
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.practice.bank_v1 import rows

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

exercises = sa.table(
    "practice_exercises",
    sa.column("id", sa.Uuid), sa.column("exercise_type", sa.String), sa.column("level", sa.String),
    sa.column("title", sa.String), sa.column("content", postgresql.JSONB), sa.column("explanation_bn", sa.Text),
    sa.column("is_active", sa.Boolean),
)


def upgrade() -> None:
    op.bulk_insert(exercises, rows())


def downgrade() -> None:
    ids = [row["id"] for row in rows()]
    attempts = sa.table("exercise_attempts", sa.column("exercise_id", sa.Uuid))
    op.execute(attempts.delete().where(attempts.c.exercise_id.in_(ids)))
    op.execute(exercises.delete().where(exercises.c.id.in_(ids)))
