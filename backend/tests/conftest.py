import os
import re
import uuid

import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

# Settings are read at import time, so set safe test values first.
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://u:p@localhost:1/none")
os.environ.setdefault("JWT_SECRET", "test-secret-that-is-long-enough-123456")
os.environ["GEMINI_API_KEY"] = ""  # tests never call a real provider
os.environ["GROQ_API_KEY"] = ""

from app.analysis import router as analysis_router  # noqa: E402
from app.auth import router as auth_router  # noqa: E402
from app.auth import service  # noqa: E402
from app.core.deps import require_admin  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.interviews import router as interviews_router  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Base  # noqa: E402
from app.users import router as users_router  # noqa: E402

URL = os.getenv("TEST_DATABASE_URL")
PASSWORD = "a-long-test-password"
HEADERS = {"X-Requested-With": "interviewmate"}


@pytest.fixture(scope="module")
def engine():
    if not URL:
        pytest.skip("TEST_DATABASE_URL not set")
    assert URL.rsplit("/", 1)[-1].endswith("_test"), "database name must end in _test"
    engine = create_engine(URL)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)


@pytest.fixture
def outbox(monkeypatch):
    sent = []
    monkeypatch.setattr(service, "queue_email", lambda to, subject, body: sent.append((to, subject, body)))
    for module in (auth_router, users_router, interviews_router):
        monkeypatch.setattr(module, "hit", lambda *a: None)
    monkeypatch.setattr("app.core.rate_limit.hit", lambda *a: None)
    return sent


@pytest.fixture
def queued_analysis(monkeypatch):
    queued = []
    monkeypatch.setattr(interviews_router, "queue_analysis", queued.append)
    monkeypatch.setattr(analysis_router, "queue_analysis", queued.append)
    monkeypatch.setattr(analysis_router, "hit", lambda *a: None)
    return queued


@pytest.fixture
def client(engine, outbox, queued_analysis):
    app = create_app()

    def db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = db
    app.get("/admin-only", dependencies=[Depends(require_admin)])(lambda: {"ok": True})
    with TestClient(app, base_url="https://testserver") as test_client:
        yield test_client


def token_from(outbox) -> str:
    return re.search(r"#token=([\w-]+)", outbox[-1][2]).group(1)


def register(client, email, password=PASSWORD):
    return client.post("/api/v1/auth/register", json={"email": email, "password": password, "full_name": "Test"})


def login(client, email, password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def make_user(client, outbox):
    email = f"{uuid.uuid4().hex}@example.com"
    assert register(client, email).status_code == 202
    assert client.post("/api/v1/auth/verify-email", json={"token": token_from(outbox)}).status_code == 200
    response = login(client, email)
    assert response.status_code == 200
    return email, {"Authorization": f"Bearer {response.json()['access_token']}"}


