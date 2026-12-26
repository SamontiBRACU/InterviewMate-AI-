"""seed question bank

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.questions.bank_v1 import rows

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

questions = sa.table(
    "questions",
    sa.column("id", sa.Uuid), sa.column("text", sa.Text), sa.column("category", sa.String),
    sa.column("difficulty", sa.String), sa.column("language", sa.String), sa.column("job_role", sa.String),
    sa.column("expected_points", postgresql.JSONB), sa.column("is_active", sa.Boolean),
)


def upgrade() -> None:
    op.bulk_insert(questions, rows())


def downgrade() -> None:
    op.execute(questions.delete().where(questions.c.id.in_([row["id"] for row in rows()])))
