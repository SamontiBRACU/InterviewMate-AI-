import json
import uuid

import httpx
import pytest
from conftest import make_user
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.interviews.router import question_llm
from app.llm.provider import GeminiProvider, LLMError, LLMResult
from app.models import AIRequestLog, Question, User
from app.questions.bank_v1 import rows

SETUP = {"job_position": "Backend Developer", "industry": "Software", "experience_level": "entry",
         "difficulty": "beginner", "duration_minutes": 9, "language": "en", "category": "technical"}


@pytest.fixture(autouse=True)
def bank(engine):
    with Session(engine) as db:
        db.execute(delete(Question))
        db.execute(insert(Question), rows())
        db.commit()


class FakeLLM:
    name, model = "fake", "fake-1"

    def __init__(self, data=None, error=None):
        self.data, self.error, self.calls = data, error, 0

    def generate_json(self, system, prompt, schema):
        self.calls += 1
        if self.error:
            raise LLMError(self.error)
        return LLMResult(self.data, 10, 20)


GOOD = {"questions": [{"text": f"Generated question number {i}?", "expected_points": ["secret point"]}
                      for i in range(3)]}


def start(client, auth, llm=None, **changes):
    client.app.dependency_overrides[question_llm] = lambda: llm
    interview = client.post("/api/v1/interviews", headers=auth, json=SETUP | changes)
    assert interview.status_code == 201
    response = client.post(f"/api/v1/interviews/{interview.json()['id']}/sessions", headers=auth)
    assert response.status_code == 201
    return interview.json()["id"], response.json()


def submit(client, auth, question, text="My answer"):
    return client.post(f"/api/v1/questions/{question['id']}/submit", headers=auth, json={"text": text})


def test_bank_interview_runs_end_to_end(client, outbox):
    _, auth = make_user(client, outbox)
    _, state = start(client, auth)
    assert state["total"] == 3 and state["current"]["source"] == "bank"
    while state["current"]:
        state = submit(client, auth, state["current"]).json()
    assert state["status"] == "completed" and len(state["answered"]) == 3


def test_every_category_and_language_has_questions(client, outbox):
    _, auth = make_user(client, outbox)
    for language in ("en", "bn"):
        for category in ("hr", "technical", "behavioral", "communication", "academic", "admission"):
            _, state = start(client, auth, language=language, category=category, duration_minutes=15)
            assert state["total"] == 5, (language, category)


def test_llm_questions_are_used_and_expected_points_hidden(client, outbox, engine):
    email, auth = make_user(client, outbox)
    interview_id, state = start(client, auth, FakeLLM(GOOD))
    assert state["current"]["source"] == "ai" and "secret point" not in json.dumps(state)
    again = client.post(f"/api/v1/interviews/{interview_id}/sessions", headers=auth).json()
    assert again["id"] == state["id"]
    with Session(engine) as db:
        log = db.scalars(select(AIRequestLog).join(User, User.id == AIRequestLog.user_id)
                         .where(User.email == email)).one()
        assert log.succeeded and log.output_units == 20


@pytest.mark.parametrize("llm", [FakeLLM(error="http_429"), FakeLLM({"nonsense": True})])
def test_falls_back_to_bank(client, outbox, llm):
    _, auth = make_user(client, outbox)
    _, state = start(client, auth, llm)
    assert state["total"] == 3 and state["current"]["source"] == "bank"


def test_daily_limit_skips_the_llm(client, outbox, engine):
    email, auth = make_user(client, outbox)
    with Session(engine) as db:
        db.scalars(select(User).where(User.email == email)).one().daily_ai_limit = 0
        db.commit()
    llm = FakeLLM(GOOD)
    _, state = start(client, auth, llm)
    assert llm.calls == 0 and state["current"]["source"] == "bank"


def test_order_repeat_pause_and_finish(client, outbox):
    _, auth = make_user(client, outbox)
    _, state = start(client, auth, FakeLLM(GOOD))
    first, url = state["current"], f"/api/v1/sessions/{state['id']}"
    client.post(f"{url}/pause", headers=auth)
    assert submit(client, auth, first).json()["error"]["code"] == "session_not_active"
    client.post(f"{url}/resume", headers=auth)
    second = submit(client, auth, first, "Original").json()["current"]
    repeat = submit(client, auth, first, "Changed").json()
    assert [q["answer"] for q in repeat["answered"]] == ["Original"] and repeat["current"]["id"] == second["id"]
    assert client.post(f"{url}/finish", headers=auth).json()["status"] == "completed"
    assert submit(client, auth, second).status_code == 409


def test_other_users_get_not_found(client, outbox):
    _, owner = make_user(client, outbox)
    interview_id, state = start(client, owner)
    _, other = make_user(client, outbox)
    assert client.get(f"/api/v1/sessions/{state['id']}", headers=other).status_code == 404
    assert client.post(f"/api/v1/interviews/{interview_id}/sessions", headers=other).status_code == 404
    assert submit(client, other, state["current"]).status_code == 404
    assert client.get(f"/api/v1/sessions/{uuid.uuid4()}", headers=owner).status_code == 404


def test_gemini_request_and_errors():
    seen = {}

    def handler(request):
        seen["key"], seen["url"] = request.headers["x-goog-api-key"], str(request.url)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": '{"a": 1}'}]}}],
                                         "usageMetadata": {"promptTokenCount": 3, "candidatesTokenCount": 4}})

    provider = GeminiProvider("k", "m", 5, httpx.MockTransport(handler))
    result = provider.generate_json("s", "p", {})
    assert (result.data, result.input_tokens, result.output_tokens) == ({"a": 1}, 3, 4)
    assert seen["key"] == "k" and "key=" not in seen["url"]
    limited = GeminiProvider("k", "m", 5, httpx.MockTransport(lambda _: httpx.Response(429)))
    with pytest.raises(LLMError, match="http_429"):
        limited.generate_json("s", "p", {})
