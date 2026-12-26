import uuid

import pytest
from conftest import PASSWORD, make_user
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session
from test_voice import FakeSTT, make_audio

from app.audio import service as audio
from app.audio import storage
from app.models import AIRequestLog, AudioRecording, ExerciseAttempt, PracticeExercise
from app.practice import router as practice_router
from app.practice.bank_v1 import BANK, LEVELS, rows
from app.practice.matching import keyword_match, read_match
from app.speech.stt import STTError
from app.speech.tasks import process_attempt


@pytest.fixture(autouse=True)
def setup(engine, tmp_path, monkeypatch):
    with Session(engine) as db:
        db.execute(delete(ExerciseAttempt))
        db.execute(delete(PracticeExercise))
        db.execute(insert(PracticeExercise), rows())
        db.commit()
    local = storage.LocalStorage(str(tmp_path / "store"))
    monkeypatch.setattr(audio, "get_storage", lambda: local)
    monkeypatch.setattr("app.speech.tasks.get_storage", lambda: local)
    monkeypatch.setattr(practice_router, "hit", lambda *a: None)
    queued = []
    monkeypatch.setattr(practice_router, "queue_attempt", lambda db, attempt_id: queued.append(attempt_id))
    return local, queued


def exercises(client, auth, kind, level="beginner"):
    return client.get(f"/api/v1/exercises?type={kind}&level={level}", headers=auth).json()


def test_bank_is_complete_and_valid():
    for kind, items in BANK.items():
        levels = [r["level"] for r in rows() if r["exercise_type"] == kind]
        assert all(levels.count(level) >= 2 for level in LEVELS), kind
        for title, content, bn in items:
            assert title and bn
            if "options" in content:
                assert 0 <= content["answer"] < len(content["options"])
                if "say" in content and kind == "minimal_pair":
                    assert content["options"][content["answer"]] == content["say"]
            for keyword in content.get("keywords", []):
                assert keyword in content["passage"].lower(), (title, keyword)


def test_matching():
    assert read_match("I think three things.", "i think 3 things") == {"matched": 4, "total": 4, "missed": []}
    assert read_match("We saw the ship", "we saw sheep")["missed"] == ["the", "ship"]
    assert keyword_match(["ten", "monday"], "At 10 o'clock.") == {"matched": 1, "total": 2, "missed": ["monday"]}


def test_choice_exercise_hides_the_answer(client, outbox):
    _, auth = make_user(client, outbox)
    item = exercises(client, auth, "grammar")[0]
    assert item["kind"] == "choice" and not {"answer", "why"} & set(item["content"])
    url = f"/api/v1/exercises/{item['id']}/attempts"
    assert client.post(url, headers=auth, json={"choice": 9}).status_code == 422
    result = client.post(url, headers=auth, json={"choice": 0}).json()
    assert result["score"] in (0, 100) and result["result"]["why"]
    assert any(e["done_today"] for e in exercises(client, auth, "grammar"))


def test_daily_set_is_stable_and_varied(client, outbox):
    _, auth = make_user(client, outbox)
    first = client.get("/api/v1/exercises/daily", headers=auth).json()
    assert first == client.get("/api/v1/exercises/daily", headers=auth).json()
    assert len({e["type"] for e in first}) == 5 and {e["level"] for e in first} == {"beginner"}


def speak(client, auth, item, tmp_path):
    return client.post(f"/api/v1/exercises/{item['id']}/recordings", headers=auth,
                       files={"file": ("a", make_audio(tmp_path), "audio/webm")})


def test_spoken_exercise(client, outbox, engine, setup, tmp_path):
    local, queued = setup
    _, auth = make_user(client, outbox)
    item = exercises(client, auth, "read_aloud")[0]
    assert speak(client, auth, item, tmp_path).json()["error"]["code"] == "consent_required"
    client.post("/api/v1/me/recording-consent", headers=auth)
    attempt = speak(client, auth, item, tmp_path).json()
    with Session(engine) as db:
        process_attempt(db, queued[-1], FakeSTT(item["content"]["text"]))
    done = client.get(f"/api/v1/attempts/{attempt['id']}", headers=auth).json()
    assert (done["status"], done["score"], done["result"]["missed"]) == ("done", 100, [])
    with Session(engine) as db:
        recording = db.scalars(select(AudioRecording).where(
            AudioRecording.attempt_id == uuid.UUID(attempt["id"]))).one()
        assert recording.duration_ms and db.scalars(select(AIRequestLog).where(
            AIRequestLog.operation == "transcribe_practice")).first()
    _, other = make_user(client, outbox)
    assert client.get(f"/api/v1/attempts/{attempt['id']}", headers=other).status_code == 404
    assert client.get(f"/api/v1/recordings/{recording.id}/audio", headers=other).status_code == 404
    client.request("DELETE", "/api/v1/me", headers=auth, json={"password": PASSWORD})
    assert not [p for p in local.root.rglob("*") if p.is_file()]


@pytest.mark.parametrize("stt", [None, FakeSTT(error=STTError("http_429", True))])
def test_spoken_failures_are_reported(client, outbox, engine, setup, tmp_path, stt):
    _, queued = setup
    _, auth = make_user(client, outbox)
    client.post("/api/v1/me/recording-consent", headers=auth)
    attempt = speak(client, auth, exercises(client, auth, "repetition")[0], tmp_path).json()
    with Session(engine) as db:
        process_attempt(db, queued[-1], stt)
    failed = client.get(f"/api/v1/attempts/{attempt['id']}", headers=auth).json()
    assert failed["status"] == "failed" and failed["score"] is None and failed["result"]["error"]
