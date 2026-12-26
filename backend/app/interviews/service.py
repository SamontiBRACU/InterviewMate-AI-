import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analysis.service import find_report
from app.audio import service as audio
from app.core.errors import AppError
from app.db.enums import AnswerMode, ProcessingStatus, SessionStatus
from app.evaluation.service import clear as clear_report
from app.interviews.schemas import InterviewCreate, InterviewOut, QuestionOut, SessionOut
from app.llm.provider import LLMProvider
from app.models import AudioRecording, Interview, InterviewQuestion, InterviewSession, User, UserAnswer
from app.questions import service as questions

RUBRIC_VERSION = "v1"
OPEN = (SessionStatus.IN_PROGRESS, SessionStatus.PAUSED)
NOT_FOUND = AppError(404, "not_found", "Not found.")


def _interview_out(interview: Interview, latest: InterviewSession | None = None) -> InterviewOut:
    out = InterviewOut.model_validate(interview)
    if latest:
        out.latest_session_id, out.latest_status = latest.id, latest.status
    return out


def create_interview(db: Session, user: User, data: InterviewCreate) -> InterviewOut:
    interview = Interview(user_id=user.id, **data.model_dump())
    db.add(interview)
    db.commit()
    return _interview_out(interview)


def list_interviews(db: Session, user: User, limit: int) -> list[InterviewOut]:
    rows = list(db.scalars(select(Interview).where(Interview.user_id == user.id)
                           .order_by(Interview.created_at.desc()).limit(limit)))
    # One query for the newest session of every listed interview (PostgreSQL DISTINCT ON).
    latest = {s.interview_id: s for s in db.scalars(
        select(InterviewSession).where(InterviewSession.interview_id.in_([r.id for r in rows]))
        .distinct(InterviewSession.interview_id)
        .order_by(InterviewSession.interview_id, InterviewSession.started_at.desc()))}
    return [_interview_out(row, latest.get(row.id)) for row in rows]


def _open_session(db: Session, interview_id: uuid.UUID) -> InterviewSession | None:
    return db.scalars(select(InterviewSession).where(
        InterviewSession.interview_id == interview_id, InterviewSession.status.in_(OPEN))).first()


def start_session(db: Session, user: User, interview_id: uuid.UUID, llm: LLMProvider | None) -> SessionOut:
    """Starting twice returns the session that is already open."""
    interview = db.get(Interview, interview_id)
    if interview is None or interview.user_id != user.id:
        raise NOT_FOUND
    user_id = user.id
    if existing := _open_session(db, interview_id):
        return session_out(db, existing)
    chosen = questions.choose(db, user, interview, llm)
    if not chosen:
        raise AppError(503, "no_questions", "No questions are available for this setup yet.")
    db.refresh(interview, with_for_update=True)  # one creator at a time, then look again
    if existing := _open_session(db, interview_id):
        return session_out(db, existing)
    session = InterviewSession(interview_id=interview_id, user_id=user_id, rubric_version=RUBRIC_VERSION)
    db.add(session)
    db.flush()
    db.add_all(InterviewQuestion(session_id=session.id, position=i, text=c.text,
                                 expected_points=c.expected_points, question_id=c.question_id)
               for i, c in enumerate(chosen, start=1))
    db.commit()
    return session_out(db, session)


def session_out(db: Session, session: InterviewSession) -> SessionOut:
    rows = db.execute(
        select(InterviewQuestion, UserAnswer)
        .outerjoin(UserAnswer, UserAnswer.interview_question_id == InterviewQuestion.id)
        .where(InterviewQuestion.session_id == session.id).order_by(InterviewQuestion.position)).all()

    recordings = dict(db.execute(
        select(AudioRecording.answer_id, AudioRecording.id)
        .where(AudioRecording.answer_id.in_([a.id for _, a in rows if a]),
               AudioRecording.is_final, AudioRecording.deleted_at.is_(None))).all())

    def out(q: InterviewQuestion, a: UserAnswer | None) -> QuestionOut:
        item = QuestionOut(id=q.id, position=q.position, text=q.text,
                           source="bank" if q.question_id else "ai", answer=a.text if a else None,
                           is_follow_up=q.parent_id is not None)
        if a and a.submitted_at:
            item.answer_id, item.mode, item.processing, item.error = a.id, a.mode, a.status, a.error_message
            item.recording_id = recordings.get(a.id)
        return item

    pending = [out(q, a) for q, a in rows if a is None or a.submitted_at is None]
    return SessionOut(
        id=session.id, status=session.status, total=len(rows),
        language=db.get_one(Interview, session.interview_id).language,
        answered=[out(q, a) for q, a in rows if a and a.submitted_at],
        current=pending[0] if pending and session.status in OPEN else None)


def get_session(db: Session, user: User, session_id: uuid.UUID, lock: bool = False) -> InterviewSession:
    session = db.get(InterviewSession, session_id, with_for_update=lock)
    if session is None or session.user_id != user.id:
        raise NOT_FOUND
    return session


def change_status(db: Session, user: User, session_id: uuid.UUID, action: str) -> SessionOut:
    session = get_session(db, user, session_id, lock=True)
    if session.status not in OPEN:
        raise AppError(409, "session_closed", "This interview has already ended.")
    if action == "pause":
        session.status = SessionStatus.PAUSED
    elif action == "resume":
        session.status = SessionStatus.IN_PROGRESS
    else:
        _finish(db, session)
    db.commit()
    return session_out(db, session)


def _finish(db: Session, session: InterviewSession) -> None:
    has_answer = session_out(db, session).answered
    session.status = SessionStatus.COMPLETED if has_answer else SessionStatus.ABANDONED
    session.finished_at = datetime.now(UTC)


def lock_question(db: Session, user: User, question_id: uuid.UUID) -> tuple[InterviewSession, UserAnswer | None]:
    """Lock the session so two requests cannot answer the same question at once."""
    question = db.get(InterviewQuestion, question_id)
    if question is None:
        raise NOT_FOUND
    session = get_session(db, user, question.session_id, lock=True)
    answer = db.scalars(select(UserAnswer).where(UserAnswer.interview_question_id == question_id)).first()
    return session, answer


def require_current(db: Session, session: InterviewSession, question_id: uuid.UUID) -> None:
    if session.status != SessionStatus.IN_PROGRESS:
        raise AppError(409, "session_not_active", "Resume the interview before answering.")
    current = session_out(db, session).current
    if current is None or current.id != question_id:
        raise AppError(409, "out_of_order", "Answer the current question first.")


def submit_answer(db: Session, user: User, question_id: uuid.UUID, text: str | None,
                  recording_id: uuid.UUID | None) -> tuple[SessionOut, uuid.UUID | None]:
    """Answers go in order; a repeat keeps the first. Returns the answer to transcribe, if any."""
    session, answer = lock_question(db, user, question_id)
    submitted = answer is not None and answer.submitted_at is not None
    if submitted and not (answer.status == ProcessingStatus.FAILED and text):
        return session_out(db, session), None
    if not submitted:
        require_current(db, session, question_id)
    if answer is None:
        answer = UserAnswer(interview_question_id=question_id, mode=AnswerMode.TEXT)
        db.add(answer)
        db.flush()

    if recording_id:
        recording = db.get(AudioRecording, recording_id)
        if recording is None or recording.answer_id != answer.id or recording.deleted_at:
            raise NOT_FOUND
        recording.is_final = True
        answer.mode, answer.status = AnswerMode.VOICE, ProcessingStatus.QUEUED
    else:  # typed, also used to replace a failed transcription (any recording is kept until it expires)
        answer.mode, answer.status, answer.text = AnswerMode.TEXT, ProcessingStatus.DONE, text
    answer.error_message = None
    answer.submitted_at = answer.submitted_at or datetime.now(UTC)
    db.flush()
    if session.status in OPEN and session_out(db, session).current is None:
        _finish(db, session)
    db.commit()
    return session_out(db, session), answer.id if recording_id else None


def upload_recording(db: Session, user: User, question_id: uuid.UUID, data: bytes) -> AudioRecording:
    session, answer = lock_question(db, user, question_id)
    if answer and answer.submitted_at:
        raise AppError(409, "already_answered", "This question has already been answered.")
    require_current(db, session, question_id)
    if answer is None:
        answer = UserAnswer(interview_question_id=question_id, mode=AnswerMode.VOICE)
        db.add(answer)
        db.flush()
    return audio.save_take(db, user, data, answer_id=answer.id)


def retry_transcription(db: Session, user: User, question_id: uuid.UUID) -> tuple[SessionOut, uuid.UUID]:
    session, answer = lock_question(db, user, question_id)
    stale = datetime.now(UTC) - timedelta(minutes=5)
    stuck = answer is not None and answer.status in (ProcessingStatus.QUEUED, ProcessingStatus.PROCESSING) \
        and answer.updated_at < stale
    if answer is None or answer.mode != AnswerMode.VOICE or not (answer.status == ProcessingStatus.FAILED or stuck):
        raise AppError(409, "nothing_to_retry", "There is nothing to retry.")
    answer.status, answer.error_message = ProcessingStatus.QUEUED, None
    db.commit()
    return session_out(db, session), answer.id


def add_follow_up(db: Session, user: User, question_id: uuid.UUID) -> SessionOut:
    """Put the follow-up suggested by the analysis next in line. At most two per original question."""
    session, answer = lock_question(db, user, question_id)
    report = find_report(db, answer.id) if answer else None
    text = (report.feedback.get("follow_up_question") or "").strip() if report else ""
    if not text:
        raise AppError(409, "no_follow_up", "There is no follow-up for this answer yet.")
    if session.status == SessionStatus.ABANDONED:
        raise AppError(409, "session_closed", "This interview has ended.")
    question = db.get_one(InterviewQuestion, question_id)
    root = question.parent_id or question.id
    rows = db.scalars(select(InterviewQuestion).where(InterviewQuestion.session_id == session.id)
                      .order_by(InterviewQuestion.position.desc())).all()
    children = [q for q in rows if q.parent_id == root]
    if any(q.text == text for q in children):
        return session_out(db, session)  # already added
    if len(children) >= 2:
        raise AppError(409, "follow_up_limit", "This question already has two follow-ups.")
    current = session_out(db, session).current
    position = current.position if current else rows[0].position + 1
    for row in rows:  # highest first, so positions never collide
        if row.position >= position:
            row.position += 1
            db.flush()
    db.add(InterviewQuestion(session_id=session.id, parent_id=root, position=position, text=text))
    if session.status == SessionStatus.COMPLETED:
        session.status, session.finished_at = SessionStatus.IN_PROGRESS, None
        clear_report(db, session.id)
    db.commit()
    return session_out(db, session)
