"""Administration. Nothing here reads learners' answers, transcripts or recordings."""
import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import Date, Integer, cast, func, or_, select, union, update
from sqlalchemy.orm import Session

from app.admin import schemas
from app.core.errors import AppError
from app.db.enums import ItemStatus, SessionStatus, TokenType
from app.models import (
    AIRequestLog,
    AuthToken,
    ExerciseAttempt,
    FeedbackItem,
    InterviewSession,
    Question,
    User,
)

log = logging.getLogger("app.audit")
NOT_FOUND = AppError(404, "not_found", "Not found.")


def _like(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _user_rows(db: Session, users: list[User]) -> list[schemas.UserRow]:
    used = dict(db.execute(select(AIRequestLog.user_id, func.count()).where(
        AIRequestLog.user_id.in_([u.id for u in users]),
        AIRequestLog.created_at >= datetime.now(UTC) - timedelta(days=1)).group_by(AIRequestLog.user_id)).all())
    return [schemas.UserRow(
        id=u.id, email=u.email, full_name=u.full_name, role=u.role, is_active=u.is_active,
        verified=u.email_verified_at is not None, daily_ai_limit=u.daily_ai_limit,
        ai_requests_24h=used.get(u.id, 0), created_at=u.created_at) for u in users]


def list_users(db: Session, search: str, limit: int, offset: int) -> list[schemas.UserRow]:
    query = select(User).order_by(User.created_at.desc(), User.id).limit(limit).offset(offset)
    if search:
        query = query.where(or_(User.email.ilike(_like(search), escape="\\"),
                                User.full_name.ilike(_like(search), escape="\\")))
    return _user_rows(db, list(db.scalars(query)))


def update_user(db: Session, admin: User, user_id: uuid.UUID, changes: schemas.UserPatch) -> schemas.UserRow:
    user = db.get(User, user_id, with_for_update=True)
    if user is None:
        raise NOT_FOUND
    values = changes.model_dump(exclude_unset=True, exclude={"nullable"})
    # Stops the last administrator from locking everyone out.
    if user.id == admin.id and (values.get("is_active") is False or values.get("role", user.role) != user.role):
        raise AppError(409, "own_account", "You cannot deactivate yourself or change your own role.")
    for name, value in values.items():
        setattr(user, name, value)
    if values.get("is_active") is False:
        db.execute(update(AuthToken).where(
            AuthToken.user_id == user.id, AuthToken.token_type == TokenType.REFRESH,
            AuthToken.revoked_at.is_(None)).values(revoked_at=func.now()))
    db.commit()
    log.info("admin=%s changed user=%s fields=%s", admin.id, user.id, sorted(values))
    return _user_rows(db, [user])[0]


def list_questions(db: Session, search: str, category, language, limit: int, offset: int):
    query = select(Question).order_by(Question.category, Question.language, Question.text, Question.id)
    if search:
        query = query.where(Question.text.ilike(_like(search), escape="\\"))
    if category:
        query = query.where(Question.category == category)
    if language:
        query = query.where(Question.language == language)
    return [schemas.QuestionRow.model_validate(q) for q in db.scalars(query.limit(limit).offset(offset))]


def create_question(db: Session, admin: User, data: schemas.QuestionIn) -> schemas.QuestionRow:
    question = Question(**data.model_dump(), created_by=admin.id)
    question.job_role = question.job_role or None
    db.add(question)
    db.commit()
    log.info("admin=%s created question=%s", admin.id, question.id)
    return schemas.QuestionRow.model_validate(question)


def update_question(db: Session, admin: User, question_id: uuid.UUID, changes: schemas.QuestionPatch):
    question = db.get(Question, question_id)
    if question is None:
        raise NOT_FOUND
    values = changes.model_dump(exclude_unset=True, exclude={"nullable"})
    for name, value in values.items():
        setattr(question, name, (value or None) if name == "job_role" else value)
    db.commit()
    log.info("admin=%s changed question=%s fields=%s", admin.id, question.id, sorted(values))
    return schemas.QuestionRow.model_validate(question)


def usage(db: Session) -> schemas.Usage:
    now = datetime.now(UTC)
    week_ago, today = now - timedelta(days=7), now.date()

    def count(model, *where) -> int:
        return db.scalar(select(func.count()).select_from(model).where(*where))

    active = union(
        select(InterviewSession.user_id).where(InterviewSession.started_at >= week_ago),
        select(ExerciseAttempt.user_id).where(ExerciseAttempt.created_at >= week_ago)).subquery()
    first = today - timedelta(days=13)
    day = cast(func.timezone("UTC", AIRequestLog.created_at), Date)
    succeeded = func.sum(cast(AIRequestLog.succeeded, Integer))
    per_day = {d: (ok, total) for d, ok, total in db.execute(
        select(day, succeeded, func.count())
        .where(AIRequestLog.created_at >= datetime(first.year, first.month, first.day, tzinfo=UTC))
        .group_by(day))}
    operations = db.execute(select(
        AIRequestLog.operation, AIRequestLog.provider, func.count(), succeeded,
        func.avg(AIRequestLog.latency_ms), func.sum(AIRequestLog.input_units), func.sum(AIRequestLog.output_units))
        .where(AIRequestLog.created_at >= now - timedelta(days=30))
        .group_by(AIRequestLog.operation, AIRequestLog.provider)
        .order_by(AIRequestLog.operation, AIRequestLog.provider)).all()
    days = []
    for n in range(14):
        current = first + timedelta(days=n)
        ok, total = per_day.get(current, (0, 0))
        days.append(schemas.Day(date=current, succeeded=ok, failed=total - ok))
    return schemas.Usage(
        users=count(User), verified_users=count(User, User.email_verified_at.is_not(None)),
        active_users_7d=db.scalar(select(func.count()).select_from(active)),
        interviews_completed=count(InterviewSession, InterviewSession.status == SessionStatus.COMPLETED),
        exercise_attempts=count(ExerciseAttempt),
        open_feedback=count(FeedbackItem, FeedbackItem.status != ItemStatus.DONE),
        days=days,
        operations=[schemas.Operation(
            operation=o, provider=p, requests=n, failures=n - ok, average_latency_ms=int(latency),
            input_units=i, output_units=out) for o, p, n, ok, latency, i, out in operations])


def ai_requests(db: Session, failed_only: bool, limit: int, offset: int) -> list[schemas.AIRow]:
    query = (select(AIRequestLog, User.email).outerjoin(User, User.id == AIRequestLog.user_id)
             .order_by(AIRequestLog.created_at.desc(), AIRequestLog.id).limit(limit).offset(offset))
    if failed_only:
        query = query.where(AIRequestLog.succeeded.is_(False))
    return [schemas.AIRow(
        created_at=r.created_at, email=email, operation=r.operation, provider=r.provider, model=r.model,
        latency_ms=r.latency_ms, succeeded=r.succeeded, error_code=r.error_code)
        for r, email in db.execute(query)]


def _feedback_row(item: FeedbackItem, email: str) -> schemas.FeedbackRow:
    return schemas.FeedbackRow(id=item.id, email=email, subject=item.subject, message=item.message,
                               status=item.status, admin_note=item.admin_note, created_at=item.created_at)


def list_feedback(db: Session, status, limit: int, offset: int) -> list[schemas.FeedbackRow]:
    query = (select(FeedbackItem, User.email).join(User, User.id == FeedbackItem.user_id)
             .order_by(FeedbackItem.created_at.desc(), FeedbackItem.id).limit(limit).offset(offset))
    if status:
        query = query.where(FeedbackItem.status == status)
    return [_feedback_row(item, email) for item, email in db.execute(query)]


def update_feedback(db: Session, admin: User, item_id: uuid.UUID, changes: schemas.FeedbackPatch):
    item = db.get(FeedbackItem, item_id)
    if item is None:
        raise NOT_FOUND
    for name, value in changes.model_dump(exclude_unset=True, exclude={"nullable"}).items():
        setattr(item, name, value)
    db.commit()
    log.info("admin=%s changed feedback=%s", admin.id, item.id)
    return _feedback_row(item, db.get_one(User, item.user_id).email)
