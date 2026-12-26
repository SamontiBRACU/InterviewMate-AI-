from typing import Annotated

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import read_access_token
from app.db.enums import Role
from app.db.session import get_db
from app.models import User

Db = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)


def get_current_user(db: Db, creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]) -> User:
    user_id = read_access_token(creds.credentials) if creds else None
    user = db.get(User, user_id) if user_id else None
    if user is None or not user.is_active:
        raise AppError(401, "not_authenticated", "Please log in.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != Role.ADMIN:
        raise AppError(403, "forbidden", "You do not have access to this.")
    return user


def require_app_header(x_requested_with: Annotated[str | None, Header()] = None) -> None:
    """Second CSRF guard for cookie endpoints: another site cannot add this header."""
    if x_requested_with != "interviewmate":
        raise AppError(403, "forbidden", "Request rejected.")
