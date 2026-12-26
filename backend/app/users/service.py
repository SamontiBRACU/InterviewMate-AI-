from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.audio import service as audio
from app.auth.service import set_password
from app.core.errors import AppError
from app.core.security import verify_password
from app.models import User, UserProfile
from app.users.schemas import Me, UpdateMe


def _profile(db: Session, user: User) -> UserProfile:
    return db.scalars(select(UserProfile).where(UserProfile.user_id == user.id)).one()


def to_me(db: Session, user: User) -> Me:
    profile = _profile(db, user)
    return Me(
        id=user.id, email=user.email, full_name=user.full_name, role=user.role,
        target_role=profile.target_role, level=profile.level,
        explanation_language=profile.explanation_language, audio_retention_days=profile.audio_retention_days,
        recording_consent=profile.recording_consent_at is not None,
        ai_consent=profile.ai_consent_at is not None,
    )


def update_me(db: Session, user: User, changes: UpdateMe) -> Me:
    profile = _profile(db, user)
    for name, value in changes.model_dump(exclude_unset=True).items():
        setattr(user if name == "full_name" else profile, name, value)
    db.commit()
    return to_me(db, user)


def set_consent(db: Session, user: User, given: bool) -> Me:
    profile = _profile(db, user)
    profile.recording_consent_at = (profile.recording_consent_at or datetime.now(UTC)) if given else None
    db.commit()
    return to_me(db, user)


def set_ai_consent(db: Session, user: User, given: bool) -> Me:
    profile = _profile(db, user)
    profile.ai_consent_at = (profile.ai_consent_at or datetime.now(UTC)) if given else None
    db.commit()
    return to_me(db, user)


def _check_password(user: User, password: str) -> None:
    if not verify_password(password, user.password_hash):
        raise AppError(400, "wrong_password", "The current password is wrong.")


def change_password(db: Session, user: User, current: str, new: str) -> None:
    _check_password(user, current)
    set_password(db, user, new)


def delete_account(db: Session, user: User, password: str) -> None:
    _check_password(user, password)
    audio.delete_user_files(db, user.id)  # before the rows cascade away
    db.delete(user)
    db.commit()
