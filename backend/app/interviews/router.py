import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, UploadFile

from app.analysis.tasks import queue_analysis
from app.audio import service as audio
from app.audio.files import MAX_BYTES
from app.core.deps import CurrentUser, Db
from app.core.rate_limit import hit
from app.interviews import schemas, service
from app.llm.provider import LLMProvider, get_llm
from app.speech.tasks import queue_transcription

router = APIRouter(tags=["interviews"])


def question_llm() -> LLMProvider | None:
    return get_llm()


@router.post("/interviews", status_code=201)
def create(body: schemas.InterviewCreate, user: CurrentUser, db: Db) -> schemas.InterviewOut:
    hit("create-interview", str(user.id), 30, 3600)
    return service.create_interview(db, user, body)


@router.get("/interviews")
def index(user: CurrentUser, db: Db, limit: Annotated[int, Query(ge=1, le=100)] = 20) -> list[schemas.InterviewOut]:
    return service.list_interviews(db, user, limit)


@router.post("/interviews/{interview_id}/sessions", status_code=201)
def start(interview_id: uuid.UUID, user: CurrentUser, db: Db,
          llm: Annotated[LLMProvider | None, Depends(question_llm)]) -> schemas.SessionOut:
    hit("start-session", str(user.id), 20, 3600)
    return service.start_session(db, user, interview_id, llm)


@router.get("/sessions/{session_id}")
def read(session_id: uuid.UUID, user: CurrentUser, db: Db) -> schemas.SessionOut:
    return service.session_out(db, service.get_session(db, user, session_id))


@router.post("/sessions/{session_id}/{action}")
def act(session_id: uuid.UUID, action: Literal["pause", "resume", "finish"], user: CurrentUser,
        db: Db) -> schemas.SessionOut:
    return service.change_status(db, user, session_id, action)


@router.post("/questions/{question_id}/submit")
def submit(question_id: uuid.UUID, body: schemas.AnswerIn, user: CurrentUser, db: Db) -> schemas.SessionOut:
    state, answer_id = service.submit_answer(db, user, question_id, body.text, body.recording_id)
    if answer_id:
        queue_transcription(db, answer_id)
        state = service.session_out(db, service.get_session(db, user, state.id))
    elif body.text:
        for item in state.answered:
            if item.id == question_id and item.answer_id:
                queue_analysis(item.answer_id)
    return state


@router.post("/questions/{question_id}/retry")
def retry(question_id: uuid.UUID, user: CurrentUser, db: Db) -> schemas.SessionOut:
    hit("retry-transcription", str(user.id), 20, 3600)
    state, answer_id = service.retry_transcription(db, user, question_id)
    queue_transcription(db, answer_id)
    return service.session_out(db, service.get_session(db, user, state.id))


@router.post("/questions/{question_id}/recordings", status_code=201)
def upload(question_id: uuid.UUID, file: UploadFile, user: CurrentUser, db: Db) -> schemas.RecordingOut:
    hit("upload-audio", str(user.id), 60, 3600)
    data = file.file.read(MAX_BYTES + 1)
    return schemas.RecordingOut.model_validate(service.upload_recording(db, user, question_id, data))


@router.get("/recordings/{recording_id}/audio")
def play(recording_id: uuid.UUID, user: CurrentUser, db: Db) -> Response:
    data, mime = audio.load(db, user.id, recording_id)
    return Response(data, media_type=mime, headers={"Cache-Control": "private, no-store"})


@router.delete("/recordings/{recording_id}", status_code=204)
def remove(recording_id: uuid.UUID, user: CurrentUser, db: Db) -> None:
    audio.delete(db, user.id, recording_id)


@router.post("/questions/{question_id}/follow-up", status_code=201)
def follow_up(question_id: uuid.UUID, user: CurrentUser, db: Db) -> schemas.SessionOut:
    return service.add_follow_up(db, user, question_id)
