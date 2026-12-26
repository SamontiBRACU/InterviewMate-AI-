import uuid

from fastapi import APIRouter, UploadFile

from app.audio.files import MAX_BYTES
from app.core.deps import CurrentUser, Db
from app.core.rate_limit import hit
from app.db.enums import ExerciseType, Level
from app.practice import schemas, service
from app.speech.tasks import queue_attempt

router = APIRouter(tags=["practice"])


@router.get("/exercises")
def index(user: CurrentUser, db: Db, level: Level | None = None,
          type: ExerciseType | None = None) -> list[schemas.ExerciseOut]:
    return service.list_exercises(db, user, level, type)


@router.get("/exercises/daily")
def daily(user: CurrentUser, db: Db) -> list[schemas.ExerciseOut]:
    return service.daily(db, user)


@router.post("/exercises/{exercise_id}/attempts", status_code=201)
def answer(exercise_id: uuid.UUID, body: schemas.ChoiceIn, user: CurrentUser, db: Db) -> schemas.AttemptOut:
    hit("practice", str(user.id), 300, 3600)
    return service.choose(db, user, exercise_id, body.choice)


@router.post("/exercises/{exercise_id}/recordings", status_code=201)
def record(exercise_id: uuid.UUID, file: UploadFile, user: CurrentUser, db: Db) -> schemas.AttemptOut:
    hit("upload-audio", str(user.id), 60, 3600)
    attempt = service.record(db, user, exercise_id, file.file.read(MAX_BYTES + 1))
    queue_attempt(db, attempt.id)
    db.refresh(attempt)
    return service.attempt_out(attempt)


@router.get("/attempts/{attempt_id}")
def attempt(attempt_id: uuid.UUID, user: CurrentUser, db: Db) -> schemas.AttemptOut:
    return service.attempt_out(service.get_attempt(db, user.id, attempt_id))
