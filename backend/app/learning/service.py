"""A weekly plan chosen by fixed rules from recent results."""
import hashlib
import uuid
from datetime import UTC, datetime, timedelta

from pydantic import BaseModel
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.analytics.service import recurring_mistakes, week_of
from app.db.enums import Dimension, ExerciseType, ItemStatus, ProcessingStatus
from app.models import ExerciseAttempt, LearningProgress, PracticeExercise, User, UserProfile, UserRecommendation
from app.practice.schemas import ExerciseOut
from app.practice.service import to_out

PLAN_SIZE = 5
WEAK = 70
# Exercise types that practise each weak area.
HELPS = {
    Dimension.GRAMMAR: (ExerciseType.GRAMMAR,),
    Dimension.FLUENCY: (ExerciseType.READ_ALOUD, ExerciseType.REPETITION),
    Dimension.VOCABULARY: (ExerciseType.VOCABULARY,),
    Dimension.RELEVANCE: (ExerciseType.LISTEN_SPEAK,),
    Dimension.COMPLETENESS: (ExerciseType.LISTEN_SPEAK,),
}
GENERAL = (ExerciseType.READ_ALOUD, ExerciseType.GRAMMAR, ExerciseType.VOCABULARY,
           ExerciseType.LISTEN_SPEAK, ExerciseType.WORD_STRESS)


class PlanItem(BaseModel):
    reason: str
    exercise: ExerciseOut
    done: bool


class Plan(BaseModel):
    week_start: str
    items: list[PlanItem]


def _focus(db: Session, user_id: uuid.UUID) -> list[tuple[ExerciseType, str]]:
    """(exercise type, reason), weakest area first."""
    rows = db.scalars(select(LearningProgress).where(
        LearningProgress.user_id == user_id,
        LearningProgress.measured_on >= datetime.now(UTC).date() - timedelta(days=30))).all()
    averages = {}
    for dimension in HELPS:
        values = [float(r.value) for r in rows if r.metric == dimension]
        if values:
            averages[dimension] = sum(values) / len(values)
    focus = []
    if mistakes := recurring_mistakes(db, user_id):
        focus.append((ExerciseType.GRAMMAR, f"You repeated a '{mistakes[0].error_type}' mistake."))
    for dimension, value in sorted(averages.items(), key=lambda item: item[1]):
        if value < WEAK:
            focus += [(kind, f"Your recent {dimension} average is {value:.0f}/100.") for kind in HELPS[dimension]]
    return focus


def _generate(db: Session, user_id: uuid.UUID, week) -> None:
    level = db.scalar(select(UserProfile.level).where(UserProfile.user_id == user_id))
    pool = list(db.scalars(select(PracticeExercise).where(
        PracticeExercise.is_active, PracticeExercise.level == level)))
    done = set(db.scalars(select(ExerciseAttempt.exercise_id).where(
        ExerciseAttempt.user_id == user_id, ExerciseAttempt.status == ProcessingStatus.DONE)))
    # New exercises first, in an order that differs from week to week.
    pool.sort(key=lambda e: (e.id in done, hashlib.sha256(f"{user_id}:{week}:{e.id}".encode()).digest()))
    wanted = _focus(db, user_id)
    wanted = (wanted * 2)[:PLAN_SIZE - 1] if wanted else []  # always leave room for something general
    wanted += [(kind, "Keeps your practice varied.") for kind in GENERAL * 2]
    chosen: list = []
    for kind, reason in wanted:
        match = next((e for e in pool if e.exercise_type == kind and e not in [c for c, _ in chosen]), None)
        if match:
            chosen.append((match, reason))
        if len(chosen) == PLAN_SIZE:
            break
    db.add_all(UserRecommendation(user_id=user_id, exercise_id=e.id, week_start=week, reason=reason)
               for e, reason in chosen)


def plan(db: Session, user_id: uuid.UUID, *, refresh: bool = False) -> Plan:
    week = week_of(datetime.now(UTC).date())
    db.get_one(User, user_id, with_for_update=True)  # so two requests cannot both create a plan
    mine = (UserRecommendation.user_id == user_id, UserRecommendation.week_start == week)
    if refresh:
        db.execute(delete(UserRecommendation).where(*mine))
    if not db.scalars(select(UserRecommendation.id).where(*mine).limit(1)).first():
        _generate(db, user_id, week)
        db.flush()
    since = datetime(week.year, week.month, week.day, tzinfo=UTC)
    done = set(db.scalars(select(ExerciseAttempt.exercise_id).where(
        ExerciseAttempt.user_id == user_id, ExerciseAttempt.status == ProcessingStatus.DONE,
        ExerciseAttempt.created_at >= since)))
    rows = db.execute(select(UserRecommendation, PracticeExercise).join(PracticeExercise)
                      .where(*mine).order_by(UserRecommendation.reason, PracticeExercise.title)).all()
    items = []
    for item, exercise in rows:
        item.status = ItemStatus.DONE if exercise.id in done else ItemStatus.OPEN
        items.append(PlanItem(reason=item.reason, exercise=to_out(exercise, done), done=exercise.id in done))
    db.commit()
    return Plan(week_start=week.isoformat(), items=items)
