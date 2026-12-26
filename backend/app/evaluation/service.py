"""Build a session report from stored answer reports. No model calls happen here."""
import uuid
from collections import Counter
from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.enums import Dimension, ProcessingStatus, ScoreSource, SessionStatus
from app.evaluation import scoring
from app.evaluation.schemas import AnswerResult, DimensionResult, Report
from app.models import (
    EvaluationReport,
    EvaluationScore,
    GrammarError,
    Interview,
    InterviewQuestion,
    InterviewSession,
    LearningProgress,
    UserAnswer,
)

LABELS = {
    Dimension.RELEVANCE: "Answer the question that was asked, directly and early.",
    Dimension.KNOWLEDGE: "Revise the role knowledge behind these questions.",
    Dimension.COMPLETENESS: "Structure answers: situation, what you did, and the result.",
    Dimension.GRAMMAR: "Practise the grammar patterns listed below.",
    Dimension.FLUENCY: "Work on a steady pace with fewer fillers and long pauses.",
    Dimension.VOCABULARY: "Use more varied and professional wording.",
}
WEAK = 60


def _state(answer: UserAnswer, report: EvaluationReport | None, score: float | None) -> str:
    if answer.status == ProcessingStatus.FAILED:
        return "failed"
    if answer.status != ProcessingStatus.DONE or report is None:
        return "waiting"
    note = report.feedback.get("note")
    if note == "too_short":
        return "too_short"
    return "scored" if note is None and score is not None else "no_ai"


def _collect(db: Session, session: InterviewSession):
    rows = db.execute(
        select(InterviewQuestion, UserAnswer, EvaluationReport)
        .outerjoin(UserAnswer, (UserAnswer.interview_question_id == InterviewQuestion.id)
                   & UserAnswer.submitted_at.is_not(None))
        .outerjoin(EvaluationReport, EvaluationReport.answer_id == UserAnswer.id)
        .where(InterviewQuestion.session_id == session.id).order_by(InterviewQuestion.position)).all()
    scores: dict = {}
    for score in db.scalars(select(EvaluationScore).where(
            EvaluationScore.report_id.in_([r.id for _, _, r in rows if r]))):
        value = None if score.score is None else float(score.score)
        scores.setdefault(score.report_id, {})[score.dimension] = value
    return rows, scores


def build(db: Session, session: InterviewSession) -> Report:
    rows, scores = _collect(db, session)
    answers, scored_dimensions, topics = [], [], Counter()
    for question, answer, report in rows:
        if answer is None:
            continue
        values = scores.get(report.id, {}) if report else {}
        total = scoring.overall(values)
        state = _state(answer, report, total)
        feedback = report.feedback if report else {}
        if state == "scored":
            scored_dimensions.append(values)
            topics.update(t.strip() for t in feedback.get("practice_topics", []) if t.strip())
        if report:
            report.overall_score = total if state == "scored" else None
        answers.append(AnswerResult(
            position=question.position, question=question.text, answer=answer.text, answer_id=answer.id,
            overall=total if state == "scored" else None, state=state,
            improved_answer=feedback.get("improved_answer")))

    means, counts = scoring.combine(scored_dimensions)
    patterns = Counter(db.scalars(select(GrammarError.error_type).where(
        GrammarError.answer_id.in_([a.answer_id for a in answers]))))
    ranked = sorted((a for a in answers if a.overall is not None), key=lambda a: (-a.overall, a.position))
    half = min(2, len(ranked) // 2)
    states = {a.state for a in answers}
    status = "waiting" if "waiting" in states else "partial" if states & {"no_ai", "failed"} else "ready"
    weak = sorted((d for d, v in means.items() if v is not None and v < WEAK), key=lambda d: means[d])
    return Report(
        status=status, rubric_version=session.rubric_version, overall=scoring.overall(means),
        technical=means[Dimension.KNOWLEDGE], communication=scoring.weighted(means, scoring.COMMUNICATION),
        grammar=means[Dimension.GRAMMAR], fluency=means[Dimension.FLUENCY], relevance=means[Dimension.RELEVANCE],
        total_questions=len(rows), answered=len(answers), scored=len(ranked),
        dimensions=[DimensionResult(dimension=d, score=means[d], weight=w, answers=counts[d])
                    for d, w in scoring.WEIGHTS.items()],
        strongest=[a.position for a in ranked[:half]],
        weakest=[a.position for a in ranked[::-1][:half]],
        improve=[LABELS[d] for d in weak], grammar_patterns=dict(patterns.most_common(8)),
        practice_topics=[t for t, _ in topics.most_common(6)], answers=answers)


def clear(db: Session, session_id: uuid.UUID) -> None:
    """Remove a saved report, for example when a follow-up reopens the interview."""
    db.execute(delete(EvaluationReport).where(EvaluationReport.session_id == session_id))
    db.execute(delete(LearningProgress).where(LearningProgress.session_id == session_id))


def _save(db: Session, session: InterviewSession, report: Report) -> None:
    """Keep a snapshot for history and trends. Only fully scored interviews feed progress."""
    clear(db, session.id)
    if report.status == "waiting":
        return
    saved = EvaluationReport(
        session_id=session.id, rubric_version=report.rubric_version, overall_score=report.overall,
        feedback=report.model_dump(mode="json", include={"status", "answered", "scored", "total_questions"}))
    db.add(saved)
    db.flush()
    db.add_all(EvaluationScore(
        report_id=saved.id, dimension=d.dimension, score=d.score, weight=d.weight,
        source=ScoreSource.COMBINED, evidence={"answers": d.answers}) for d in report.dimensions)
    if report.status != "ready" or report.overall is None:
        return
    interview = db.get_one(Interview, session.interview_id)
    measured_on = (session.finished_at or datetime.now(UTC)).date()
    values = {"overall": report.overall} | {d.dimension: d.score for d in report.dimensions if d.score is not None}
    db.add_all(LearningProgress(
        user_id=session.user_id, session_id=session.id, metric=metric, value=value, measured_on=measured_on,
        rubric_version=session.rubric_version, category=interview.category, difficulty=interview.difficulty)
        for metric, value in values.items())


def report_for(db: Session, user_id: uuid.UUID, session_id: uuid.UUID) -> Report:
    session = db.get(InterviewSession, session_id, with_for_update=True)
    if session is None or session.user_id != user_id:
        raise AppError(404, "not_found", "Not found.")
    if session.status != SessionStatus.COMPLETED:
        raise AppError(409, "not_completed", "Finish the interview with at least one answer to get a report.")
    report = build(db, session)
    _save(db, session, report)
    db.commit()
    return report


def sync_reports(db: Session, user_id: uuid.UUID, limit: int = 100) -> None:
    """Save results for finished interviews whose report was never opened or was incomplete."""
    rows = db.execute(
        select(InterviewSession, EvaluationReport)
        .outerjoin(EvaluationReport, EvaluationReport.session_id == InterviewSession.id)
        .where(InterviewSession.user_id == user_id, InterviewSession.status == SessionStatus.COMPLETED)
        .order_by(InterviewSession.finished_at.desc()).limit(limit)).all()
    stale = [s.id for s, r in rows if r is None or r.feedback.get("status") != "ready"]
    for session_id in stale:
        report_for(db, user_id, session_id)
