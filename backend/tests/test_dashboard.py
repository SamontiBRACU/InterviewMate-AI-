import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, insert, select, update
from sqlalchemy.orm import Session
from test_analysis import ANSWER
from test_report import run_interview

from app.analytics import router as dashboard_router
from app.models import (
    AudioRecording,
    ExerciseAttempt,
    LearningProgress,
    PracticeExercise,
    Question,
    User,
)
from app.practice import router as practice_router
from app.practice.bank_v1 import rows as exercise_rows
from app.questions.bank_v1 import rows


@pytest.fixture(autouse=True)
def bank(engine, monkeypatch):
    for module in (dashboard_router, practice_router):
        monkeypatch.setattr(module, "hit", lambda *a: None)
    with Session(engine) as db:
        db.execute(delete(Question))
        db.execute(delete(ExerciseAttempt))
        db.execute(delete(PracticeExercise))
        db.execute(insert(Question), rows())
        db.execute(insert(PracticeExercise), exercise_rows())
        db.commit()


def get(client, auth, path):
    response = client.get(f"/api/v1{path}", headers=auth)
    assert response.status_code == 200, response.text
    return response.json()


def test_empty_dashboard(client, outbox):
    from conftest import make_user

    _, auth = make_user(client, outbox)
    summary = get(client, auth, "/dashboard/summary")
    assert summary["interviews_completed"] == 0 and summary["average_score"] is None and len(summary["weeks"]) == 8
    assert get(client, auth, "/dashboard/trends") == {"series": [], "recurring_mistakes": [], "words": []}
    assert len(get(client, auth, "/learning/plan")["items"]) == 5


def test_numbers_match_the_database_without_opening_reports(client, outbox, engine):
    auth, first, _ = run_interview(client, outbox, engine, [ANSWER] * 3)
    email = client.get("/api/v1/me", headers=auth).json()["email"]
    summary = get(client, auth, "/dashboard/summary")
    trends = get(client, auth, "/dashboard/trends")
    with Session(engine) as db:
        user_id = db.scalar(select(User.id).where(User.email == email))
        stored = {p.metric: float(p.value) for p in
                  db.scalars(select(LearningProgress).where(LearningProgress.user_id == user_id))}
    assert summary["average_score"] == round(stored["overall"], 1) == summary["recent"][0]["score"]
    point = trends["series"][0]["points"][0]
    assert (point["overall"], point["grammar"]) == (stored["overall"], stored["grammar"])
    assert summary["weeks"][-1]["interviews"] == 1
    assert trends["recurring_mistakes"][0] == {
        "error_type": "agreement", "count": 3, "original": "I has worked", "correction": "I have worked"}
    assert trends["words"][0]["times_seen"] == 3
    assert get(client, auth, "/dashboard/summary") == summary  # reading twice changes nothing


def test_unscored_interviews_are_counted_but_not_averaged(client, outbox, engine):
    auth, _, _ = run_interview(client, outbox, engine, [ANSWER] * 3, consent=False)
    summary = get(client, auth, "/dashboard/summary")
    assert (summary["interviews_completed"], summary["scored_interviews"], summary["average_score"]) == (1, 0, None)
    assert get(client, auth, "/dashboard/trends")["series"] == []


def test_speaking_time_and_practice(client, outbox, engine):
    from conftest import make_user

    email, auth = make_user(client, outbox)
    with Session(engine) as db:
        user_id = db.scalar(select(User.id).where(User.email == email))
        exercise = db.scalars(select(PracticeExercise).where(PracticeExercise.exercise_type == "read_aloud")).first()
        attempt = ExerciseAttempt(user_id=user_id, exercise_id=exercise.id, status="done", score=80)
        db.add(attempt)
        db.flush()
        db.add(AudioRecording(attempt_id=attempt.id, storage_key=str(uuid.uuid4()), mime_type="audio/webm",
                              size_bytes=10, duration_ms=90000, is_final=True,
                              delete_after=datetime.now(UTC) + timedelta(days=1)))
        db.commit()
    summary = get(client, auth, "/dashboard/summary")
    assert summary["speaking_minutes"] == 1.5 and summary["weeks"][-1]["exercises"] == 1
    assert summary["practice"] == [{"type": "read_aloud", "attempts": 1, "average": 80.0}]


def test_plan_targets_weak_areas_and_tracks_completion(client, outbox, engine):
    auth, _, _ = run_interview(client, outbox, engine, [ANSWER] * 3)
    get(client, auth, "/dashboard/summary")
    plan = get(client, auth, "/learning/plan")
    assert plan == get(client, auth, "/learning/plan")
    assert len(plan["items"]) == 5 and len({i["exercise"]["id"] for i in plan["items"]}) == 5
    assert any("repeated a 'agreement'" in i["reason"] for i in plan["items"])
    grammar = next(i for i in plan["items"] if i["exercise"]["type"] == "grammar")
    client.post(f"/api/v1/exercises/{grammar['exercise']['id']}/attempts", headers=auth, json={"choice": 0})
    after = get(client, auth, "/learning/plan")
    assert [i["done"] for i in after["items"] if i["exercise"]["id"] == grammar["exercise"]["id"]] == [True]
    refreshed = client.post("/api/v1/learning/plan/refresh", headers=auth).json()
    assert len(refreshed["items"]) == 5


def test_only_comparable_interviews_share_a_series(client, outbox, engine):
    auth, _, _ = run_interview(client, outbox, engine, [ANSWER] * 3)
    get(client, auth, "/dashboard/summary")
    with Session(engine) as db:
        from app.models import InterviewSession

        session = db.scalars(select(InterviewSession).order_by(InterviewSession.started_at.desc())).first()
        db.execute(update(LearningProgress).where(LearningProgress.session_id == session.id)
                   .values(difficulty="advanced"))
        db.commit()
    series = get(client, auth, "/dashboard/trends")["series"]
    assert len(series) == 1 and series[0]["difficulty"] == "advanced"
