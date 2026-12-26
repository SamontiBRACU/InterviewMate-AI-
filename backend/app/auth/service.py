import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.enums import TokenType
from app.models import AuthToken, User, UserProfile
from app.notifications.email import queue_email

VERIFY_HOURS = 24
RESET_MINUTES = 30


def find_user(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == email.lower()))


def _issue(db: Session, user: User, kind: TokenType, lifetime: timedelta, family: uuid.UUID | None = None) -> str:
    token, digest = security.new_opaque_token()
    db.add(AuthToken(user_id=user.id, token_type=kind, token_hash=digest, family_id=family,
                     expires_at=datetime.now(UTC) + lifetime))
    return token


def _revoke(db: Session, *conditions) -> None:
    db.execute(update(AuthToken).where(AuthToken.revoked_at.is_(None), *conditions).values(revoked_at=func.now()))


def _consume(db: Session, token: str, kind: TokenType) -> User:
    """Mark a one-time link used in a single statement, so it cannot be used twice."""
    user_id = db.scalar(
        update(AuthToken)
        .where(AuthToken.token_hash == security.hash_token(token), AuthToken.token_type == kind,
               AuthToken.used_at.is_(None), AuthToken.revoked_at.is_(None), AuthToken.expires_at > func.now())
        .values(used_at=func.now())
        .returning(AuthToken.user_id)
    )
    if user_id is None:
        raise AppError(400, "invalid_token", "This link is invalid or has expired.")
    return db.get_one(User, user_id)


def _link(path: str, token: str) -> str:
    # The token goes after "#", which browsers never send to a server, so it stays out of access logs.
    return f"{get_settings().app_url}/{path}#token={token}"


def _send_verification(db: Session, user: User) -> None:
    _revoke(db, AuthToken.user_id == user.id, AuthToken.token_type == TokenType.VERIFY_EMAIL)
    token = _issue(db, user, TokenType.VERIFY_EMAIL, timedelta(hours=VERIFY_HOURS))
    db.commit()
    queue_email(user.email, "Verify your email",
                f"Confirm your InterviewMate AI account within {VERIFY_HOURS} hours:\n\n"
                f"{_link('verify-email', token)}\n\nIf you did not sign up, ignore this message and do not click.")


def register(db: Session, email: str, password: str, full_name: str) -> None:
    """Behaves the same for new and existing addresses, so accounts cannot be listed."""
    password_hash = security.hash_password(password)
    user = find_user(db, email)
    if user and user.email_verified_at:
        queue_email(user.email, "You already have an account",
                    f"Log in, or reset your password:\n\n{get_settings().app_url}/forgot-password")
        return
    if user is None:
        user = User(email=email.lower(), password_hash=password_hash, full_name=full_name)
        db.add(user)
        try:
            db.flush()
        except IntegrityError:  # two sign-ups at once; the other one sends the email
            db.rollback()
            return
        db.add(UserProfile(user_id=user.id))
    else:  # never verified: the latest sign-up wins
        user.password_hash, user.full_name = password_hash, full_name
    _send_verification(db, user)


def resend_verification(db: Session, email: str) -> None:
    user = find_user(db, email)
    if user and not user.email_verified_at:
        _send_verification(db, user)


def verify_email(db: Session, token: str) -> None:
    user = _consume(db, token, TokenType.VERIFY_EMAIL)
    user.email_verified_at = datetime.now(UTC)
    db.commit()


def _start_session(db: Session, user: User, family: uuid.UUID) -> tuple[str, str]:
    refresh = _issue(db, user, TokenType.REFRESH, timedelta(days=get_settings().refresh_token_days), family)
    db.commit()
    return security.create_access_token(user.id), refresh


def login(db: Session, email: str, password: str) -> tuple[str, str]:
    user = find_user(db, email)
    if not security.verify_password(password, user.password_hash if user else None) or not user.is_active:
        raise AppError(401, "invalid_credentials", "Wrong email or password.")
    if not user.email_verified_at:
        raise AppError(403, "email_not_verified", "Verify your email before logging in.")
    if security.hasher.check_needs_rehash(user.password_hash):
        user.password_hash = security.hash_password(password)
    return _start_session(db, user, uuid.uuid4())


def refresh(db: Session, token: str | None) -> tuple[str, str]:
    """Rotate the refresh token. Reusing an old one ends every token from that login."""
    row = None
    if token:
        row = db.scalar(select(AuthToken).where(
            AuthToken.token_hash == security.hash_token(token), AuthToken.token_type == TokenType.REFRESH
        ).with_for_update())
    expired = AppError(401, "session_expired", "Please log in again.")
    if row is None:
        raise expired
    if row.used_at or row.revoked_at:
        _revoke(db, AuthToken.family_id == row.family_id)
        db.commit()
        raise expired
    user = db.get(User, row.user_id)
    if row.expires_at <= datetime.now(UTC) or user is None or not user.is_active:
        raise expired
    row.used_at = datetime.now(UTC)
    return _start_session(db, user, row.family_id)


def logout(db: Session, token: str | None) -> None:
    if token:
        family = db.scalar(select(AuthToken.family_id).where(AuthToken.token_hash == security.hash_token(token)))
        if family:
            _revoke(db, AuthToken.family_id == family)
            db.commit()


def forgot_password(db: Session, email: str) -> None:
    user = find_user(db, email)
    if user and user.is_active:
        _revoke(db, AuthToken.user_id == user.id, AuthToken.token_type == TokenType.RESET_PASSWORD)
        token = _issue(db, user, TokenType.RESET_PASSWORD, timedelta(minutes=RESET_MINUTES))
        db.commit()
        queue_email(user.email, "Reset your password",
                    f"This link works once, for {RESET_MINUTES} minutes:\n\n{_link('reset-password', token)}")


def set_password(db: Session, user: User, password: str) -> None:
    """Change the password and end all sessions and outstanding links."""
    user.password_hash = security.hash_password(password)
    _revoke(db, AuthToken.user_id == user.id)
    db.commit()


def reset_password(db: Session, token: str, password: str) -> None:
    user = _consume(db, token, TokenType.RESET_PASSWORD)
    user.email_verified_at = user.email_verified_at or datetime.now(UTC)  # the link proves the address
    set_password(db, user, password)
