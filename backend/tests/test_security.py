import os
import subprocess
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI, UploadFile
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.core.config import Settings, get_settings
from app.core.middleware import HardeningMiddleware
from app.core.rate_limit import client_ip
from app.main import app
from app.notifications.email import send_with_brevo


def test_security_headers():
    headers = TestClient(app).get("/api/v1/health/live").headers
    assert headers["x-content-type-options"] == "nosniff" and headers["x-frame-options"] == "DENY"
    assert headers["cache-control"] == "no-store" and headers["x-request-id"]


def test_large_bodies_are_refused_with_and_without_a_length():
    small = FastAPI()

    @small.post("/upload")
    def upload(file: UploadFile):
        return {"size": len(file.file.read())}

    small.add_middleware(HardeningMiddleware, max_body=1000)
    client = TestClient(small)
    assert client.post("/upload", files={"file": b"x" * 100}).json() == {"size": 100}
    assert client.post("/upload", files={"file": b"x" * 5000}).status_code == 413

    def chunks():
        yield b"--b\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a\"\r\n\r\n"
        for _ in range(10):
            yield b"x" * 500
        yield b"\r\n--b--\r\n"

    response = client.post("/upload", content=chunks(), headers={"content-type": "multipart/form-data; boundary=b"})
    assert response.status_code == 413


@pytest.mark.parametrize(("hops", "expected"), [(0, "10.0.0.1"), (1, "3.3.3.3"), (2, "2.2.2.2"), (5, "10.0.0.1")])
def test_client_ip_ignores_forged_entries(monkeypatch, hops, expected):
    monkeypatch.setattr(get_settings(), "trusted_proxy_hops", hops)
    request = Request({"type": "http", "client": ("10.0.0.1", 1),
                       "headers": [(b"x-forwarded-for", b"1.1.1.1, 2.2.2.2, 3.3.3.3")]})
    assert client_ip(request) == expected


def test_production_settings():
    base = {"database_url": "postgres://u:p@h/db?sslmode=require", "jwt_secret": "s" * 40}
    assert Settings(**base).database_url == "postgresql+psycopg://u:p@h/db?sslmode=require"
    with pytest.raises(ValueError):
        Settings(**base, app_env="production", cookie_secure=False)
    with pytest.raises(ValueError):
        Settings(**(base | {"jwt_secret": "change-me-dev-secret-at-least-32-characters"}), app_env="production")


def test_brevo_request(monkeypatch):
    seen = {}

    def handler(request):
        seen.update(url=str(request.url), key=request.headers["api-key"], body=request.read())
        return httpx.Response(201)

    monkeypatch.setattr(get_settings(), "brevo_api_key", "k")
    send_with_brevo("a@example.com", "Hi", "Text", httpx.MockTransport(handler))
    assert seen["url"] == "https://api.brevo.com/v3/smtp/email" and seen["key"] == "k"
    assert b"a@example.com" in seen["body"]
    with pytest.raises(httpx.HTTPStatusError):
        send_with_brevo("a@example.com", "Hi", "Text", httpx.MockTransport(lambda _: httpx.Response(401)))


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not set")
def test_migrations_accept_a_host_style_url():
    """Hosted databases hand out postgresql:// URLs, and Alembic reads the variable itself."""
    url = os.environ["TEST_DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://")
    done = subprocess.run(["alembic", "current"], env=os.environ | {"DATABASE_URL": url}, capture_output=True,
                          text=True, cwd=Path(__file__).parents[1])
    assert done.returncode == 0, done.stderr[-500:]
