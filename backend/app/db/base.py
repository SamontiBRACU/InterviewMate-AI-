import uuid
from datetime import datetime
from enum import Enum

from sqlalchemy import DateTime, ForeignKey, MetaData, Uuid, func
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Every table gets a UUID key and timestamps."""

    metadata = MetaData(naming_convention=NAMING)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


def fk(target: str, *, ondelete: str = "CASCADE", nullable: bool = False, **kw):
    return mapped_column(ForeignKey(target, ondelete=ondelete), nullable=nullable, **kw)


def enum_type(enum_cls: type[Enum]):
    """VARCHAR plus CHECK constraint: easier to migrate than a native PostgreSQL enum."""
    return SAEnum(
        enum_cls,
        native_enum=False,
        create_constraint=True,
        length=30,
        name=enum_cls.__name__.lower(),
        values_callable=lambda e: [m.value for m in e],
    )
