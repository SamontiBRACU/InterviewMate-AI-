import uuid
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis import service
from app.analysis.tasks import queue_analysis
from app.core.deps import CurrentUser, Db
from app.core.errors import AppError
from app.core.rate_limit import hit
from app.db.enums import ProcessingStatus
from app.models import EvaluationScore, GrammarError, InterviewQuestion, InterviewSession, UserAnswer

router = APIRouter(prefix="/answers", tags=["analysis"])


class Score(BaseModel):
    dimension: str
    score: float | None
    source: str
    evidence: dict


class Analysis(BaseModel):
    status: Literal["pending", "ready"]
    feedback: dict = {}
    scores: list[Score] = []
    grammar_errors: list[dict] = []


def _answer(db: Session, user_id: uuid.UUID, answer_id: uuid.UUID) -> UserAnswer:
    answer = db.scalars(select(UserAnswer).join(InterviewQuestion).join(InterviewSession).where(
        UserAnswer.id == answer_id, InterviewSession.user_id == user_id)).first()
    if answer is None:
        raise AppError(404, "not_found", "Not found.")
    return answer


def _read(db: Session, answer_id: uuid.UUID) -> Analysis:
    report = service.find_report(db, answer_id)
    if report is None:
        return Analysis(status="pending")
    scores = db.scalars(select(EvaluationScore).where(EvaluationScore.report_id == report.id)
                        .order_by(EvaluationScore.dimension))
    errors = db.scalars(select(GrammarError).where(GrammarError.answer_id == answer_id))
    return Analysis(
        status="ready", feedback=report.feedback,
        scores=[Score(dimension=s.dimension, score=None if s.score is None else float(s.score),
                      source=s.source, evidence=s.evidence) for s in scores],
        grammar_errors=[{"original": e.original, "correction": e.correction, "error_type": e.error_type,
                         "explanation": e.explanation} for e in errors])


@router.get("/{answer_id}/analysis")
def read(answer_id: uuid.UUID, user: CurrentUser, db: Db) -> Analysis:
    _answer(db, user.id, answer_id)
    return _read(db, answer_id)


@router.post("/{answer_id}/analyze", status_code=202)
def request_analysis(answer_id: uuid.UUID, user: CurrentUser, db: Db) -> Analysis:
    """Start analysis, or run it again if the AI part is missing."""
    answer = _answer(db, user.id, answer_id)
    if answer.status != ProcessingStatus.DONE:
        raise AppError(409, "not_ready", "The answer is not ready yet.")
    if service.is_complete(service.find_report(db, answer_id)):
        return _read(db, answer_id)
    hit("analyze", str(user.id), 60, 3600)
    queue_analysis(answer_id)
    return Analysis(status="pending")
