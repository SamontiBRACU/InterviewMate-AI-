import logging

from fastapi import FastAPI

from app.admin.router import router as admin_router
from app.analysis.router import router as analysis_router
from app.analytics.router import router as dashboard_router
from app.api import health
from app.auth.router import router as auth_router
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.middleware import HardeningMiddleware
from app.evaluation.router import router as reports_router
from app.feedback.router import router as feedback_router
from app.interviews.router import router as interviews_router
from app.practice.router import router as practice_router
from app.users.router import router as users_router


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    show_docs = settings.app_env != "production"
    app = FastAPI(
        title="InterviewMate AI",
        version="1.0.0",
        docs_url="/api/docs" if show_docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if show_docs else None,
    )
    register_error_handlers(app)
    app.add_middleware(HardeningMiddleware)
    routers = (
        health.router,
        auth_router,
        users_router,
        interviews_router,
        analysis_router,
        reports_router,
        practice_router,
        dashboard_router,
        feedback_router,
        admin_router,
    )
    for router in routers:
        app.include_router(router, prefix="/api/v1")
    return app


app = create_app()
