"""Auth and user tests on real PostgreSQL; Redis and email are replaced with fakes."""
import uuid

from conftest import HEADERS, PASSWORD, login, make_user, register, token_from
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import service
from app.core.config import get_settings
from app.db.enums import Role
from app.models import AuthToken, User


def test_login_needs_verification_and_links_work_once(client, outbox):
    register(client, "new@example.com")
    assert login(client, "new@example.com").json()["error"]["code"] == "email_not_verified"
    token = token_from(outbox)
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    assert client.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 400
    assert login(client, "NEW@example.com").status_code == 200


def test_register_does_not_reveal_existing_accounts(client, outbox):
    email, _ = make_user(client, outbox)
    repeat = register(client, email, "another-long-password")
    fresh = register(client, "fresh@example.com")
    assert (repeat.status_code, repeat.json()) == (fresh.status_code, fresh.json())
    assert login(client, email, "another-long-password").status_code == 401


def test_wrong_password_and_unknown_email_look_the_same(client, outbox):
    email, _ = make_user(client, outbox)
    assert login(client, email, "wrong-password").json() == login(client, "nobody@example.com").json()


def test_refresh_rotates_and_reuse_ends_the_session(client, outbox):
    make_user(client, outbox)
    old = client.cookies.get("refresh_token")
    assert client.post("/api/v1/auth/refresh", headers=HEADERS).status_code == 200
    new = client.cookies.get("refresh_token")
    assert new != old
    for token in (old, new):  # replaying the old one also kills the new one
        client.cookies.clear()
        client.cookies.set("refresh_token", token)
        assert client.post("/api/v1/auth/refresh", headers=HEADERS).status_code == 401


def test_cookie_endpoints_need_the_app_header(client, outbox):
    make_user(client, outbox)
    assert client.post("/api/v1/auth/refresh").status_code == 403


def test_logout_revokes_the_refresh_token(client, outbox):
    make_user(client, outbox)
    token = client.cookies.get("refresh_token")
    assert client.post("/api/v1/auth/logout", headers=HEADERS).status_code == 204
    client.cookies.set("refresh_token", token)
    assert client.post("/api/v1/auth/refresh", headers=HEADERS).status_code == 401


def test_password_reset_replaces_password_and_sessions(client, outbox):
    email, _ = make_user(client, outbox)
    client.post("/api/v1/auth/forgot-password", json={"email": email})
    body = {"token": token_from(outbox), "password": "a-brand-new-password"}
    assert client.post("/api/v1/auth/reset-password", json=body).status_code == 200
    assert client.post("/api/v1/auth/refresh", headers=HEADERS).status_code == 401
    assert login(client, email).status_code == 401
    assert login(client, email, "a-brand-new-password").status_code == 200


def test_profile_update_cannot_change_role(client, outbox):
    _, auth = make_user(client, outbox)
    updated = client.patch("/api/v1/me", headers=auth, json={"explanation_language": "bn", "level": "advanced"})
    assert updated.json()["explanation_language"] == "bn"
    assert client.patch("/api/v1/me", headers=auth, json={"role": "admin"}).status_code == 422
    assert client.patch("/api/v1/me", headers=auth, json={"full_name": None}).status_code == 422


def test_roles(client, outbox, engine):
    email, auth = make_user(client, outbox)
    assert client.get("/admin-only").status_code == 401
    assert client.get("/admin-only", headers=auth).status_code == 403
    with Session(engine) as db:
        service.find_user(db, email).role = Role.ADMIN
        db.commit()
    assert client.get("/admin-only", headers=auth).status_code == 200


def test_delete_account(client, outbox, engine):
    email, auth = make_user(client, outbox)
    wrong = client.request("DELETE", "/api/v1/me", headers=auth, json={"password": "nope"})
    assert wrong.status_code == 400
    assert client.request("DELETE", "/api/v1/me", headers=auth, json={"password": PASSWORD}).status_code == 204
    assert client.get("/api/v1/me", headers=auth).status_code == 401
    with Session(engine) as db:
        assert service.find_user(db, email) is None
        assert not db.scalars(select(AuthToken).join(User).where(User.email == email)).all()


def test_forged_token_is_rejected(client):
    import jwt

    forged = jwt.encode({"sub": str(uuid.uuid4()), "exp": 4102444800}, "x" * 40, algorithm="HS256")
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    assert get_settings().jwt_secret != "x" * 40
