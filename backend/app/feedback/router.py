import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import select

from app.core.deps import CurrentUser, Db
from app.core.rate_limit import hit
from app.db.enums import ItemStatus
from app.models import FeedbackItem

router = APIRouter(prefix="/feedback", tags=["feedback"])


class FeedbackIn(BaseModel):
    subject: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=150)]
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=3000)]


class FeedbackOut(BaseModel):
    """What the sender sees: the admin's internal note is not included."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subject: str
    message: str
    status: ItemStatus
    created_at: datetime


@router.post("", status_code=201)
def send(body: FeedbackIn, user: CurrentUser, db: Db) -> FeedbackOut:
    hit("feedback", str(user.id), 10, 3600)
    item = FeedbackItem(user_id=user.id, **body.model_dump())
    db.add(item)
    db.commit()
    return FeedbackOut.model_validate(item)


@router.get("")
def mine(user: CurrentUser, db: Db) -> list[FeedbackOut]:
    rows = db.scalars(select(FeedbackItem).where(FeedbackItem.user_id == user.id)
                      .order_by(FeedbackItem.created_at.desc()).limit(50))
    return [FeedbackOut.model_validate(r) for r in rows]
