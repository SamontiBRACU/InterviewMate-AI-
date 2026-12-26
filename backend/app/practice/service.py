import hashlib
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audio import service as audio
from app.core.errors import AppError
from app.db.enums import ExerciseType, Level, ProcessingStatus
from app.models import ExerciseAttempt, PracticeExercise, User, UserProfile
from app.practice.schemas import AttemptOut, ExerciseOut

CHOICE = {ExerciseType.MINIMAL_PAIR, ExerciseType.WORD_STRESS, ExerciseType.VOCABULARY, ExerciseType.GRAMMAR}
HIDDEN = {"answer", "why", "keywords"}
NOT_FOUND = AppError(404, "not_found", "Not found.")


def to_out(exercise: PracticeExercise, done: set) -> ExerciseOut:
    return ExerciseOut(
        id=exercise.id, type=exercise.exercise_type, level=exercise.level, title=exercise.title,
        kind="choice" if exercise.exercise_type in CHOICE else "speak",
        content={k: v for k, v in exercise.content.items() if k not in HIDDEN},
        explanation_bn=exercise.explanation_bn, done_today=exercise.id in done)


def _done_today(db: Session, user_id: uuid.UUID) -> set:
    start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    return set(db.scalars(select(ExerciseAttempt.exercise_id).where(
        ExerciseAttempt.user_id == user_id, ExerciseAttempt.status == ProcessingStatus.DONE,
        ExerciseAttempt.created_at >= start)))


def _active(db: Session, level: Level | None, kind: ExerciseType | None) -> list[PracticeExercise]:
    query = select(PracticeExercise).where(PracticeExercise.is_active)
    if level:
        query = query.where(PracticeExercise.level == level)
    if kind:
        query = query.where(PracticeExercise.exercise_type == kind)
    return list(db.scalars(query.order_by(PracticeExercise.exercise_type, PracticeExercise.title)))


def list_exercises(db: Session, user: User, level, kind) -> list[ExerciseOut]:
    done = _done_today(db, user.id)
    return [to_out(e, done) for e in _active(db, level, kind)]


def daily(db: Session, user: User, size: int = 5) -> list[ExerciseOut]:
    """Five exercises of different types at the learner's level; the same all day (UTC)."""
    level = db.scalar(select(UserProfile.level).where(UserProfile.user_id == user.id))
    seed = f"{user.id}:{datetime.now(UTC).date()}"
    ordered = sorted(_active(db, level, None), key=lambda e: hashlib.sha256(f"{seed}:{e.id}".encode()).digest())
    picked: dict = {}
    for exercise in ordered:
        picked.setdefault(exercise.exercise_type, exercise)
    done = _done_today(db, user.id)
    return [to_out(e, done) for e in list(picked.values())[:size]]


def _exercise(db: Session, exercise_id: uuid.UUID) -> PracticeExercise:
    exercise = db.get(PracticeExercise, exercise_id)
    if exercise is None or not exercise.is_active:
        raise NOT_FOUND
    return exercise


def attempt_out(attempt: ExerciseAttempt) -> AttemptOut:
    return AttemptOut(id=attempt.id, status=attempt.status, heard=attempt.response_text,
                      score=None if attempt.score is None else float(attempt.score), result=attempt.result)


def choose(db: Session, user: User, exercise_id: uuid.UUID, choice: int) -> AttemptOut:
    exercise = _exercise(db, exercise_id)
    if exercise.exercise_type not in CHOICE or not 0 <= choice < len(exercise.content["options"]):
        raise AppError(422, "invalid_choice", "That is not a choice for this exercise.")
    correct = choice == exercise.content["answer"]
    attempt = ExerciseAttempt(
        user_id=user.id, exercise_id=exercise.id, status=ProcessingStatus.DONE, score=100 if correct else 0,
        result={"correct": correct, "answer": exercise.content["answer"], "why": exercise.content["why"]})
    db.add(attempt)
    db.commit()
    return attempt_out(attempt)


def record(db: Session, user: User, exercise_id: uuid.UUID, data: bytes) -> ExerciseAttempt:
    exercise = _exercise(db, exercise_id)
    if exercise.exercise_type in CHOICE:
        raise AppError(422, "not_spoken", "This exercise is answered by choosing.")
    attempt = ExerciseAttempt(user_id=user.id, exercise_id=exercise.id, status=ProcessingStatus.QUEUED)
    db.add(attempt)
    db.flush()
    audio.save_take(db, user, data, attempt_id=attempt.id)  # commits, or raises and nothing is kept
    return attempt


def get_attempt(db: Session, user_id: uuid.UUID, attempt_id: uuid.UUID) -> ExerciseAttempt:
    attempt = db.get(ExerciseAttempt, attempt_id)
    if attempt is None or attempt.user_id != user_id:
        raise NOT_FOUND
    return attempt
