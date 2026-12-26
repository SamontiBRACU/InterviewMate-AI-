import uuid

import pytest
from conftest import HEADERS, login, make_user
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.auth import service as auth_service
from app.db.enums import Role
from app.feedback import router as feedback_router
from app.main import create_app
from app.models import AIRequestLog, Question
from app.questions.bank_v1 import rows


@pytest.fixture(autouse=True)
def setup(engine, monkeypatch):
    monkeypatch.setattr(feedback_router, "hit", lambda *a: None)
    with Session(engine) as db:
        db.execute(delete(Question))
        db.execute(insert(Question), rows())
        db.commit()


def make_admin(client, outbox, engine):
    email, auth = make_user(client, outbox)
    with Session(engine) as db:
        user = auth_service.find_user(db, email)
        user.role = Role.ADMIN
        db.commit()
        return str(user.id), auth


def user_row(client, admin, email):
    return client.get("/api/v1/admin/users", headers=admin, params={"search": email}).json()[0]


def test_every_admin_route_needs_the_admin_role(client, outbox):
    _, learner = make_user(client, outbox)
    routes = [(method, path.replace("{user_id}", str(uuid.uuid4())).replace("{question_id}", str(uuid.uuid4()))
               .replace("{item_id}", str(uuid.uuid4())))
              for path, item in create_app().openapi()["paths"].items() if path.startswith("/api/v1/admin")
              for method in item]
    assert len(routes) == 9
    for method, path in routes:
        assert client.request(method, path, json={}).status_code == 401, (method, path)
        assert client.request(method, path, headers=learner, json={}).status_code in (403, 422), (method, path)
        if method == "get":
            assert client.get(path, headers=learner).status_code == 403


def test_manage_users(client, outbox, engine):
    admin_id, admin = make_admin(client, outbox, engine)
    email, learner = make_user(client, outbox)
    row = user_row(client, admin, email)
    url = f"/api/v1/admin/users/{row['id']}"
    assert client.patch(url, headers=admin, json={"daily_ai_limit": 3}).json()["daily_ai_limit"] == 3
    assert client.patch(url, headers=admin, json={"daily_ai_limit": -1}).status_code == 422
    assert client.patch(url, headers=admin, json={"email": "x@example.com"}).status_code == 422
    assert client.patch(url, headers=admin, json={"is_active": None}).status_code == 422
    assert client.patch(url, headers=admin, json={"is_active": False}).status_code == 200
    assert client.get("/api/v1/me", headers=learner).status_code == 401
    assert client.post("/api/v1/auth/refresh", headers=HEADERS).status_code == 401
    assert login(client, email).status_code == 401
    own = f"/api/v1/admin/users/{admin_id}"
    assert client.patch(own, headers=admin, json={"role": "learner"}).status_code == 409
    assert client.patch(own, headers=admin, json={"is_active": False}).status_code == 409
    assert client.get("/api/v1/admin/users", headers=admin, params={"search": "%"}).json() == []


def test_manage_question_bank(client, outbox, engine):
    _, admin = make_admin(client, outbox, engine)
    body = {"text": "How do you plan a lesson?", "category": "hr", "difficulty": "beginner", "job_role": ""}
    created = client.post("/api/v1/admin/questions", headers=admin, json=body)
    assert created.status_code == 201 and created.json()["job_role"] is None
    url = f"/api/v1/admin/questions/{created.json()['id']}"
    assert client.patch(url, headers=admin, json={"is_active": False, "job_role": None}).json()["is_active"] is False
    assert client.patch(url, headers=admin, json={"text": None}).status_code == 422
    found = client.get("/api/v1/admin/questions", headers=admin, params={"search": "plan a lesson"}).json()
    assert [q["is_active"] for q in found] == [False]


def test_usage_and_request_log(client, outbox, engine):
    _, admin = make_admin(client, outbox, engine)
    email, _ = make_user(client, outbox)
    user_id = uuid.UUID(user_row(client, admin, email)["id"])
    with Session(engine) as db:
        db.execute(delete(AIRequestLog))
        for ok in (True, True, False):
            db.add(AIRequestLog(user_id=user_id, operation="transcribe", provider="groq", model="m",
                                latency_ms=100, succeeded=ok, error_code=None if ok else "http_429",
                                input_units=5))
        db.commit()
    usage = client.get("/api/v1/admin/usage", headers=admin).json()
    assert usage["operations"] == [{"operation": "transcribe", "provider": "groq", "requests": 3, "failures": 1,
                                    "average_latency_ms": 100, "input_units": 15, "output_units": 0}]
    assert (usage["days"][-1]["succeeded"], usage["days"][-1]["failed"], len(usage["days"])) == (2, 1, 14)
    failed = client.get("/api/v1/admin/ai-requests?failed_only=true", headers=admin).json()
    assert [(r["email"], r["error_code"]) for r in failed] == [(email, "http_429")]
    assert user_row(client, admin, email)["ai_requests_24h"] == 3
    with Session(engine) as db:
        assert len(db.scalars(select(AIRequestLog)).all()) == 3


def test_feedback_flow(client, outbox, engine):
    _, admin = make_admin(client, outbox, engine)
    email, learner = make_user(client, outbox)
    body = {"subject": "Microphone", "message": "Recording stops after a few seconds."}
    item = client.post("/api/v1/feedback", headers=learner, json=body).json()
    url = f"/api/v1/admin/feedback/{item['id']}"
    updated = client.patch(url, headers=admin, json={"status": "done", "admin_note": "secret note"}).json()
    assert updated["email"] == email and updated["status"] == "done"
    mine = client.get("/api/v1/feedback", headers=learner).json()
    assert mine[0]["status"] == "done" and "admin_note" not in mine[0]
    _, other = make_user(client, outbox)
    assert client.get("/api/v1/feedback", headers=other).json() == []
