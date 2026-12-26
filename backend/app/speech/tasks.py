import logging
import time
import uuid
from datetime import UTC, datetime, timedelta

from celery.signals import worker_ready
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.analysis.tasks import queue_analysis
from app.audio import service as audio
from app.audio.files import BadAudio, to_wav
from app.audio.storage import get_storage
from app.db.enums import ProcessingStatus
from app.db.session import get_engine
from app.models import (
    AIRequestLog,
    AudioRecording,
    ExerciseAttempt,
    Interview,
    InterviewQuestion,
    InterviewSession,
    PracticeExercise,
    Transcription,
    User,
    UserAnswer,
)
from app.practice.matching import keyword_match, read_match
from app.speech.stt import STTError, get_stt
from app.worker.celery_app import celery

log = logging.getLogger(__name__)
PENDING = (ProcessingStatus.QUEUED, ProcessingStatus.PROCESSING)


def _fail(db: Session, answer: UserAnswer, message: str) -> None:
    answer.status, answer.error_message = ProcessingStatus.FAILED, message
    db.commit()


def process_answer(db: Session, answer_id: uuid.UUID, stt) -> None:
    """Transcribe one answer. Raises STTError only when trying again could help."""
    answer = db.get(UserAnswer, answer_id)
    if answer is None or answer.status not in PENDING:
        return
    user_id, language, limit = db.execute(
        select(User.id, Interview.language, User.daily_ai_limit)
        .select_from(InterviewQuestion).join(InterviewSession).join(Interview)
        .join(User, User.id == InterviewSession.user_id)
        .where(InterviewQuestion.id == answer.interview_question_id)).one()
    recording = db.scalars(select(AudioRecording).where(
        AudioRecording.answer_id == answer.id, AudioRecording.is_final,
        AudioRecording.deleted_at.is_(None))).first()
    if recording is None:
        return _fail(db, answer, "The recording was deleted. Type your answer instead.")
    if stt is None:
        return _fail(db, answer, "Speech-to-text is not set up. Type your answer instead.")
    used = db.scalar(select(func.count()).select_from(AIRequestLog).where(
        AIRequestLog.user_id == user_id, AIRequestLog.created_at >= datetime.now(UTC) - timedelta(days=1)))
    if used >= limit:
        return _fail(db, answer, "Daily AI limit reached. Type your answer or retry tomorrow.")

    answer.status = ProcessingStatus.PROCESSING
    key, recording_id = recording.storage_key, recording.id
    db.commit()  # no open transaction while converting and calling the provider
    started = time.monotonic()
    try:
        wav, duration_ms = to_wav(get_storage().read(key))
        result = stt.transcribe(wav, language)
    except BadAudio as exc:
        return _fail(db, answer, f"{exc} Type your answer instead.")
    except STTError as exc:
        db.add(AIRequestLog(user_id=user_id, operation="transcribe", provider=stt.name, model=stt.model,
                            latency_ms=int((time.monotonic() - started) * 1000), succeeded=False,
                            error_code=exc.code))
        if exc.retryable:
            answer.status = ProcessingStatus.QUEUED
            db.commit()
            raise
        return _fail(db, answer, "Transcription failed. Retry or type your answer.")

    db.refresh(answer)
    if answer.status != ProcessingStatus.PROCESSING:  # the learner typed an answer meanwhile
        return
    db.add(AIRequestLog(user_id=user_id, operation="transcribe", provider=stt.name, model=stt.model,
                        latency_ms=int((time.monotonic() - started) * 1000), succeeded=True,
                        input_units=duration_ms // 1000))
    db.get_one(AudioRecording, recording_id).duration_ms = duration_ms
    if not result.text:
        return _fail(db, answer, "No speech was heard. Type your answer instead.")
    existing = db.scalars(select(Transcription).where(Transcription.recording_id == recording_id)).first()
    if existing is None:
        db.add(Transcription(recording_id=recording_id, text=result.text, words=result.words,
                             provider=stt.name, model=stt.model))
    answer.text, answer.status, answer.error_message = result.text, ProcessingStatus.DONE, None
    db.commit()


@celery.task(name="speech.transcribe", bind=True, ignore_result=True, max_retries=3)
def transcribe_answer(self, answer_id: str) -> None:
    with Session(get_engine()) as db:
        try:
            process_answer(db, uuid.UUID(answer_id), get_stt())
            answer = db.get(UserAnswer, uuid.UUID(answer_id))
            if answer and answer.status == ProcessingStatus.DONE:
                queue_analysis(answer.id)
        except STTError as exc:
            if self.request.retries >= self.max_retries:
                _fail(db, db.get_one(UserAnswer, uuid.UUID(answer_id)),
                      "The speech service is busy. Retry later or type your answer.")
                return
            raise self.retry(exc=exc, countdown=15 * 2**self.request.retries) from exc
        except Exception:
            log.exception("Transcription crashed")
            db.rollback()
            if answer := db.get(UserAnswer, uuid.UUID(answer_id)):
                _fail(db, answer, "Transcription failed. Retry or type your answer.")


@celery.task(name="audio.purge_expired", ignore_result=True)
def purge_expired_audio() -> None:
    with Session(get_engine()) as db:
        log.info("Deleted %s expired recordings", audio.purge_expired(db))


def queue_transcription(db: Session, answer_id: uuid.UUID) -> None:
    try:
        transcribe_answer.apply_async(args=(str(answer_id),), retry=False)
    except Exception:
        log.exception("Could not queue transcription")
        _fail(db, db.get_one(UserAnswer, answer_id), "Processing is unavailable. Retry or type your answer.")


def _fail_attempt(db: Session, attempt: ExerciseAttempt, message: str) -> None:
    attempt.status, attempt.result = ProcessingStatus.FAILED, {"error": message}
    db.commit()


def process_attempt(db: Session, attempt_id: uuid.UUID, stt) -> None:
    """Transcribe a practice recording and compare words. No automatic retry: the learner records again."""
    attempt = db.get(ExerciseAttempt, attempt_id)
    if attempt is None or attempt.status != ProcessingStatus.QUEUED:
        return
    recording = db.scalars(select(AudioRecording).where(
        AudioRecording.attempt_id == attempt_id, AudioRecording.deleted_at.is_(None))).first()
    if recording is None or stt is None:
        return _fail_attempt(db, attempt, "Speech checking is not set up. Listen back and compare by ear.")
    used = db.scalar(select(func.count()).select_from(AIRequestLog).where(
        AIRequestLog.user_id == attempt.user_id, AIRequestLog.created_at >= datetime.now(UTC) - timedelta(days=1)))
    if used >= db.get_one(User, attempt.user_id).daily_ai_limit:
        return _fail_attempt(db, attempt, "Daily AI limit reached. Try again tomorrow.")
    content = db.get_one(PracticeExercise, attempt.exercise_id).content
    user_id, key, recording_id = attempt.user_id, recording.storage_key, recording.id
    attempt.status = ProcessingStatus.PROCESSING
    db.commit()

    started, result, error, duration_ms = time.monotonic(), None, None, 0
    try:
        wav, duration_ms = to_wav(get_storage().read(key))
        result = stt.transcribe(wav, "en")  # the target text is never sent, so it cannot bias the result
    except BadAudio as exc:
        return _fail_attempt(db, attempt, str(exc))
    except STTError as exc:
        error = exc.code
    db.add(AIRequestLog(user_id=user_id, operation="transcribe_practice", provider=stt.name, model=stt.model,
                        latency_ms=int((time.monotonic() - started) * 1000), succeeded=error is None,
                        error_code=error, input_units=duration_ms // 1000))
    if result is None:
        return _fail_attempt(db, attempt, "The speech service did not answer. Record again in a minute.")
    db.get_one(AudioRecording, recording_id).duration_ms = duration_ms
    match = (keyword_match(content["keywords"], result.text) if "keywords" in content
             else read_match(content["text"], result.text))
    attempt.response_text, attempt.result, attempt.status = result.text, match, ProcessingStatus.DONE
    attempt.score = round(100 * match["matched"] / match["total"], 2)
    db.commit()


@celery.task(name="speech.attempt", ignore_result=True)
def transcribe_attempt(attempt_id: str) -> None:
    with Session(get_engine()) as db:
        try:
            process_attempt(db, uuid.UUID(attempt_id), get_stt())
        except Exception:
            log.exception("Practice transcription crashed")
            db.rollback()
            if attempt := db.get(ExerciseAttempt, uuid.UUID(attempt_id)):
                _fail_attempt(db, attempt, "Checking failed. Record again.")


def queue_attempt(db: Session, attempt_id: uuid.UUID) -> None:
    try:
        transcribe_attempt.apply_async(args=(str(attempt_id),), retry=False)
    except Exception:
        log.exception("Could not queue practice check")
        _fail_attempt(db, db.get_one(ExerciseAttempt, attempt_id), "Processing is unavailable. Try again later.")


@worker_ready.connect
def purge_on_start(**_) -> None:
    """A host that sleeps may never stay up for the hourly schedule, so also purge at every start."""
    try:
        purge_expired_audio.apply_async(retry=False)
    except Exception:
        log.exception("Could not queue the start-up purge")
