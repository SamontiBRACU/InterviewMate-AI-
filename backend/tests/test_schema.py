"""Schema tests against a real PostgreSQL database (TEST_DATABASE_URL)."""
import os
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    AIRequestLog,
    AudioRecording,
    Base,
    Interview,
    InterviewQuestion,
    InterviewSession,
    User,
    UserAnswer,
)

URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="TEST_DATABASE_URL not set")


@pytest.fixture(scope="module")
def engine():
    # The fixture drops every table, so refuse anything that is not a test database.
    assert URL.rsplit("/", 1)[-1].endswith("_test"), "database name must end in _test"
    engine = create_engine(URL)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)


@pytest.fixture
def db(engine):
    with engine.connect() as conn:
        outer = conn.begin()
        with Session(bind=conn, join_transaction_mode="create_savepoint") as session:
            yield session
        outer.rollback()


def add(db, obj):
    db.add(obj)
    db.flush()
    return obj


def make_answer(db):
    user = add(db, User(email=f"{uuid.uuid4()}@example.com", password_hash="x", full_name="Test"))
    interview = add(db, Interview(
        user_id=user.id, job_position="Developer", industry="Software", experience_level="entry",
        difficulty="beginner", duration_minutes=15, language="en", category="hr"))
    session = add(db, InterviewSession(interview_id=interview.id, user_id=user.id, rubric_version="v1"))
    question = add(db, InterviewQuestion(session_id=session.id, position=1, text="Tell me about yourself."))
    return user, add(db, UserAnswer(interview_question_id=question.id, mode="voice"))


def recording(**kw):
    values = dict(storage_key=str(uuid.uuid4()), mime_type="audio/webm", size_bytes=1000,
                  delete_after=datetime.now(UTC) + timedelta(days=30))
    return AudioRecording(**(values | kw))


def test_email_is_unique_ignoring_case(db):
    add(db, User(email="a@example.com", password_hash="x", full_name="A"))
    with pytest.raises(IntegrityError):
        add(db, User(email="A@Example.com", password_hash="x", full_name="B"))


def test_recording_needs_an_owner(db):
    with pytest.raises(IntegrityError):
        add(db, recording())


def test_recording_size_limit(db):
    _, answer = make_answer(db)
    with pytest.raises(IntegrityError):
        add(db, recording(answer_id=answer.id, size_bytes=10_485_761))


def test_only_one_final_recording_per_answer(db):
    _, answer = make_answer(db)
    add(db, recording(answer_id=answer.id, is_final=True))
    with pytest.raises(IntegrityError):
        add(db, recording(answer_id=answer.id, is_final=True))


def test_deleting_user_removes_data_and_anonymises_logs(db):
    user, answer = make_answer(db)
    add(db, recording(answer_id=answer.id))
    log = add(db, AIRequestLog(user_id=user.id, operation="transcribe", provider="fake",
                               model="fake", latency_ms=1, succeeded=True))
    db.delete(user)
    db.flush()
    for model in (Interview, InterviewSession, InterviewQuestion, UserAnswer, AudioRecording):
        assert db.scalar(select(func.count()).select_from(model)) == 0, model.__name__
    db.refresh(log)
    assert log.user_id is None
