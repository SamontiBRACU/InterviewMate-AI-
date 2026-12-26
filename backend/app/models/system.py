import uuid

from sqlalchemy import Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, enum_type, fk
from app.db.enums import ItemStatus


class AIRequestLog(Base):
    """No prompts or transcripts here. Rows are anonymised when a user is deleted."""

    __tablename__ = "ai_request_logs"

    user_id: Mapped[uuid.UUID | None] = fk("users.id", ondelete="SET NULL", nullable=True)
    operation: Mapped[str] = mapped_column(String(40))
    provider: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(80))
    latency_ms: Mapped[int]
    input_units: Mapped[int] = mapped_column(default=0)
    output_units: Mapped[int] = mapped_column(default=0)
    succeeded: Mapped[bool]
    error_code: Mapped[str | None] = mapped_column(String(60))


Index("ix_ai_request_logs_user_id_created_at", AIRequestLog.user_id, AIRequestLog.created_at)


class FeedbackItem(Base):
    __tablename__ = "feedback_items"

    user_id: Mapped[uuid.UUID] = fk("users.id", index=True)
    subject: Mapped[str] = mapped_column(String(150))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[ItemStatus] = mapped_column(enum_type(ItemStatus), default=ItemStatus.OPEN, index=True)
    admin_note: Mapped[str | None] = mapped_column(Text)
