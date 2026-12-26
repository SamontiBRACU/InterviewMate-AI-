from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Response

from app.auth import schemas, service
from app.core.config import get_settings
from app.core.deps import Db, require_app_header
from app.core.rate_limit import hit, per_ip

router = APIRouter(prefix="/auth", tags=["auth"])
COOKIE, COOKIE_PATH = "refresh_token", "/api/v1/auth"
RefreshCookie = Annotated[str | None, Cookie(alias=COOKIE)]
CHECK_EMAIL = schemas.Message(message="If the address can be used, we have sent an email.")


def _signed_in(response: Response, tokens: tuple[str, str]) -> schemas.AccessToken:
    access, refresh = tokens
    settings = get_settings()
    response.set_cookie(COOKIE, refresh, max_age=settings.refresh_token_days * 86400, path=COOKIE_PATH,
                        httponly=True, secure=settings.cookie_secure, samesite="strict")
    return schemas.AccessToken(access_token=access)


@router.post("/register", status_code=202, dependencies=[Depends(per_ip("register", 20, 3600))])
def register(body: schemas.Register, db: Db) -> schemas.Message:
    hit("email", body.email.lower(), 5, 3600)
    service.register(db, body.email, body.password, body.full_name)
    return CHECK_EMAIL


@router.post("/resend-verification", status_code=202, dependencies=[Depends(per_ip("resend", 10, 3600))])
def resend(body: schemas.EmailOnly, db: Db) -> schemas.Message:
    hit("email", body.email.lower(), 5, 3600)
    service.resend_verification(db, body.email)
    return CHECK_EMAIL


@router.post("/verify-email", dependencies=[Depends(per_ip("verify", 30, 3600))])
def verify_email(body: schemas.TokenOnly, db: Db) -> schemas.Message:
    service.verify_email(db, body.token)
    return schemas.Message(message="Email verified. You can log in.")


@router.post("/login", dependencies=[Depends(per_ip("login-ip", 30, 900))])
def login(body: schemas.Login, db: Db, response: Response) -> schemas.AccessToken:
    hit("login-email", body.email.lower(), 10, 900)
    return _signed_in(response, service.login(db, body.email, body.password))


@router.post("/refresh", dependencies=[Depends(require_app_header), Depends(per_ip("refresh", 120, 900))])
def refresh(db: Db, response: Response, token: RefreshCookie = None) -> schemas.AccessToken:
    return _signed_in(response, service.refresh(db, token))


@router.post("/logout", status_code=204, dependencies=[Depends(require_app_header)])
def logout(db: Db, response: Response, token: RefreshCookie = None) -> None:
    service.logout(db, token)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.post("/forgot-password", status_code=202, dependencies=[Depends(per_ip("forgot", 10, 3600))])
def forgot_password(body: schemas.EmailOnly, db: Db) -> schemas.Message:
    hit("email", body.email.lower(), 5, 3600)
    service.forgot_password(db, body.email)
    return CHECK_EMAIL


@router.post("/reset-password", dependencies=[Depends(per_ip("reset", 20, 3600))])
def reset_password(body: schemas.ResetPassword, db: Db) -> schemas.Message:
    service.reset_password(db, body.token, body.password)
    return schemas.Message(message="Password changed. You can log in.")
