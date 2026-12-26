import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.admin import schemas, service
from app.core.deps import Db, require_admin
from app.db.enums import Category, ItemStatus, Language
from app.models import User

# The role check sits on the router, so a new route cannot be added without it.
router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])
Admin = Annotated[User, Depends(require_admin)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
Search = Annotated[str, Query(max_length=100)]


@router.get("/users")
def users(db: Db, search: Search = "", limit: Limit = 25, offset: Offset = 0) -> list[schemas.UserRow]:
    return service.list_users(db, search, limit, offset)


@router.patch("/users/{user_id}")
def update_user(user_id: uuid.UUID, body: schemas.UserPatch, admin: Admin, db: Db) -> schemas.UserRow:
    return service.update_user(db, admin, user_id, body)


@router.get("/questions")
def questions(db: Db, search: Search = "", category: Category | None = None, language: Language | None = None,
              limit: Limit = 25, offset: Offset = 0) -> list[schemas.QuestionRow]:
    return service.list_questions(db, search, category, language, limit, offset)


@router.post("/questions", status_code=201)
def create_question(body: schemas.QuestionIn, admin: Admin, db: Db) -> schemas.QuestionRow:
    return service.create_question(db, admin, body)


@router.patch("/questions/{question_id}")
def update_question(question_id: uuid.UUID, body: schemas.QuestionPatch, admin: Admin,
                    db: Db) -> schemas.QuestionRow:
    return service.update_question(db, admin, question_id, body)


@router.get("/usage")
def usage(db: Db) -> schemas.Usage:
    return service.usage(db)


@router.get("/ai-requests")
def ai_requests(db: Db, failed_only: bool = False, limit: Limit = 25, offset: Offset = 0) -> list[schemas.AIRow]:
    return service.ai_requests(db, failed_only, limit, offset)


@router.get("/feedback")
def feedback(db: Db, status: ItemStatus | None = None, limit: Limit = 25,
             offset: Offset = 0) -> list[schemas.FeedbackRow]:
    return service.list_feedback(db, status, limit, offset)


@router.patch("/feedback/{item_id}")
def update_feedback(item_id: uuid.UUID, body: schemas.FeedbackPatch, admin: Admin, db: Db) -> schemas.FeedbackRow:
    return service.update_feedback(db, admin, item_id, body)
