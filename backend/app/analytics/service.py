"""Dashboard numbers, all read from stored records."""
import uuid
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.analytics.schemas import Mistake, Point, PracticeStat, Recent, Series, Summary, Trends, Week, Word
from app.db.enums import ProcessingStatus, SessionStatus
from app.evaluation.service import sync_reports
from app.models import (
    AudioRecording,
    EvaluationReport,
    ExerciseAttempt,
    GrammarError,
    Interview,
    InterviewQuestion,
    InterviewSession,
    LearningProgress,
    PracticeExercise,
    UserAnswer,
    VocabularyRecord,
)

WEEKS = 8


def week_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _recordings(db: Session, user_id: uuid.UUID):
    """(created_at, duration_ms) of submitted takes. The row remains after the audio is deleted."""
    answers = select(UserAnswer.id).join(InterviewQuestion).join(InterviewSession).where(
        InterviewSession.user_id == user_id)
    attempts = select(ExerciseAttempt.id).where(ExerciseAttempt.user_id == user_id)
    return db.execute(select(AudioRecording.created_at, AudioRecording.duration_ms).where(
        AudioRecording.is_final, AudioRecording.duration_ms.is_not(None),
        or_(AudioRecording.answer_id.in_(answers), AudioRecording.attempt_id.in_(attempts)))).all()


def summary(db: Session, user_id: uuid.UUID) -> Summary:
    sync_reports(db, user_id)
    sessions = db.execute(
        select(InterviewSession, Interview, EvaluationReport).join(Interview)
        .outerjoin(EvaluationReport, EvaluationReport.session_id == InterviewSession.id)
        .where(InterviewSession.user_id == user_id).order_by(InterviewSession.started_at.desc())).all()
    completed = [(s, r) for s, _, r in sessions if s.status == SessionStatus.COMPLETED]
    scores = [float(r.overall_score) for _, r in completed
              if r and r.overall_score is not None and r.feedback.get("status") == "ready"]
    attempts = db.execute(
        select(ExerciseAttempt.created_at, ExerciseAttempt.score, PracticeExercise.exercise_type)
        .join(PracticeExercise)
        .where(ExerciseAttempt.user_id == user_id, ExerciseAttempt.status == ProcessingStatus.DONE)).all()
    recordings = _recordings(db, user_id)

    this_week = week_of(datetime.now(UTC).date())
    starts = [this_week - timedelta(weeks=n) for n in range(WEEKS - 1, -1, -1)]
    interviews = Counter(week_of((s.finished_at or s.started_at).astimezone(UTC).date()) for s, _ in completed)
    exercises = Counter(week_of(at.astimezone(UTC).date()) for at, _, _ in attempts)
    minutes: defaultdict = defaultdict(float)
    for at, duration in recordings:
        minutes[week_of(at.astimezone(UTC).date())] += duration / 60000

    month_ago = datetime.now(UTC) - timedelta(days=30)
    by_type: defaultdict = defaultdict(list)
    for at, score, kind in attempts:
        if at >= month_ago and score is not None:
            by_type[kind].append(float(score))

    return Summary(
        interviews_completed=len(completed), scored_interviews=len(scores),
        average_score=round(sum(scores) / len(scores), 1) if scores else None,
        speaking_minutes=round(sum(d for _, d in recordings) / 60000, 1),
        recent=[Recent(session_id=s.id, job_position=i.job_position, category=i.category, status=s.status,
                       started_at=s.started_at,
                       score=round(float(r.overall_score), 1) if r and r.overall_score is not None
                       and r.feedback.get("status") == "ready" else None)
                for s, i, r in sessions[:8]],
        weeks=[Week(week_start=w, interviews=interviews[w], exercises=exercises[w],
                    speaking_minutes=round(minutes[w], 1)) for w in starts],
        practice=[PracticeStat(type=k, attempts=len(v), average=round(sum(v) / len(v), 1))
                  for k, v in sorted(by_type.items())])


def trends(db: Session, user_id: uuid.UUID) -> Trends:
    sync_reports(db, user_id)
    rows = db.execute(
        select(LearningProgress, Interview.language, InterviewSession.finished_at)
        .join(InterviewSession, InterviewSession.id == LearningProgress.session_id).join(Interview)
        .where(LearningProgress.user_id == user_id)
        .order_by(InterviewSession.finished_at, InterviewSession.id)).all()
    groups: defaultdict = defaultdict(dict)
    for progress, language, _ in rows:
        key = (progress.rubric_version, progress.category, progress.difficulty, language)
        values = groups[key].setdefault(progress.session_id, {"date": progress.measured_on})
        values[progress.metric] = float(progress.value)
    ordered = sorted(groups.items(), key=lambda g: max(v["date"] for v in g[1].values()), reverse=True)
    series = [Series(rubric_version=k[0], category=k[1], difficulty=k[2], language=k[3],
                     points=[Point(**v) for v in sessions.values() if "overall" in v])
              for k, sessions in ordered]

    words = db.scalars(select(VocabularyRecord).where(VocabularyRecord.user_id == user_id)
                       .order_by(VocabularyRecord.times_seen.desc(), VocabularyRecord.word).limit(10))
    return Trends(series=series, recurring_mistakes=recurring_mistakes(db, user_id),
                  words=[Word(word=w.word, suggestion=w.suggestion, times_seen=w.times_seen) for w in words])


def recurring_mistakes(db: Session, user_id: uuid.UUID) -> list[Mistake]:
    """Grammar error types found in at least two different answers in the last 30 days."""
    errors = db.scalars(select(GrammarError).where(
        GrammarError.user_id == user_id, GrammarError.created_at >= datetime.now(UTC) - timedelta(days=30))
        .order_by(GrammarError.created_at.desc())).all()
    grouped: defaultdict = defaultdict(list)
    for error in errors:
        grouped[error.error_type.strip().lower()].append(error)
    repeated = [(k, v) for k, v in grouped.items() if len({e.answer_id for e in v}) >= 2]
    repeated.sort(key=lambda item: (-len(item[1]), item[0]))
    return [Mistake(error_type=k, count=len(v), original=v[0].original, correction=v[0].correction)
            for k, v in repeated[:5]]
