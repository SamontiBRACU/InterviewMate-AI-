from fastapi.testclient import TestClient

from app.api import health
from app.main import app

client = TestClient(app)


def test_live():
    assert client.get("/api/v1/health/live").json() == {"status": "ok"}


def test_ready_when_dependencies_answer(monkeypatch):
    monkeypatch.setattr(health, "check_database", lambda: None)
    monkeypatch.setattr(health, "check_redis", lambda: None)
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json()["checks"] == {"database": "ok", "redis": "ok"}


def test_ready_reports_a_failed_dependency(monkeypatch):
    def down():
        raise ConnectionError("down")

    monkeypatch.setattr(health, "check_database", down)
    monkeypatch.setattr(health, "check_redis", lambda: None)
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["checks"]["database"] == "error"


def test_unknown_route_uses_error_shape():
    body = client.get("/api/v1/nothing").json()
    assert body["error"]["code"] == "http_404"
