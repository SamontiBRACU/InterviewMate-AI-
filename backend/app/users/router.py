from fastapi import APIRouter, Response

from app.auth.router import COOKIE, COOKIE_PATH
from app.core.deps import CurrentUser, Db
from app.core.rate_limit import hit
from app.users import schemas, service

router = APIRouter(prefix="/me", tags=["users"])


@router.get("")
def read_me(user: CurrentUser, db: Db) -> schemas.Me:
    return service.to_me(db, user)


@router.patch("")
def update_me(body: schemas.UpdateMe, user: CurrentUser, db: Db) -> schemas.Me:
    return service.update_me(db, user, body)


@router.post("/password", status_code=204)
def change_password(body: schemas.ChangePassword, user: CurrentUser, db: Db, response: Response) -> None:
    hit("password-check", str(user.id), 10, 900)
    service.change_password(db, user, body.current_password, body.new_password)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.delete("", status_code=204)
def delete_me(body: schemas.DeleteAccount, user: CurrentUser, db: Db, response: Response) -> None:
    hit("password-check", str(user.id), 10, 900)
    service.delete_account(db, user, body.password)
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@router.post("/recording-consent")
def give_consent(user: CurrentUser, db: Db) -> schemas.Me:
    return service.set_consent(db, user, True)


@router.delete("/recording-consent")
def withdraw_consent(user: CurrentUser, db: Db) -> schemas.Me:
    return service.set_consent(db, user, False)


@router.post("/ai-consent")
def give_ai_consent(user: CurrentUser, db: Db) -> schemas.Me:
    return service.set_ai_consent(db, user, True)


@router.delete("/ai-consent")
def withdraw_ai_consent(user: CurrentUser, db: Db) -> schemas.Me:
    return service.set_ai_consent(db, user, False)
