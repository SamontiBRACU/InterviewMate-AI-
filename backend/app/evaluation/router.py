import uuid

from fastapi import APIRouter

from app.core.deps import CurrentUser, Db
from app.evaluation import service
from app.evaluation.schemas import Report

router = APIRouter(tags=["reports"])


@router.get("/sessions/{session_id}/report")
def report(session_id: uuid.UUID, user: CurrentUser, db: Db) -> Report:
    return service.report_for(db, user.id, session_id)
