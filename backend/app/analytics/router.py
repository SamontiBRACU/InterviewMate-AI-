from fastapi import APIRouter

from app.analytics import schemas, service
from app.core.deps import CurrentUser, Db
from app.core.rate_limit import hit
from app.learning import service as learning

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard/summary")
def summary(user: CurrentUser, db: Db) -> schemas.Summary:
    return service.summary(db, user.id)


@router.get("/dashboard/trends")
def trends(user: CurrentUser, db: Db) -> schemas.Trends:
    return service.trends(db, user.id)


@router.get("/learning/plan")
def plan(user: CurrentUser, db: Db) -> learning.Plan:
    return learning.plan(db, user.id)


@router.post("/learning/plan/refresh")
def refresh_plan(user: CurrentUser, db: Db) -> learning.Plan:
    hit("plan-refresh", str(user.id), 20, 3600)
    return learning.plan(db, user.id, refresh=True)
