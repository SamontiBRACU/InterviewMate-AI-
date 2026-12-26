import logging
import uuid

from redis import RedisError
from sqlalchemy.orm import Session

from app.analysis import service
from app.core.rate_limit import get_redis
from app.db.session import get_engine
from app.llm.provider import get_llm
from app.worker.celery_app import celery

log = logging.getLogger(__name__)


def _key(answer_id) -> str:
    return f"analysis-queued:{answer_id}"


@celery.task(name="analysis.answer", ignore_result=True)
def analyze(answer_id: str) -> None:
    try:
        with Session(get_engine()) as db:
            service.analyze_answer(db, uuid.UUID(answer_id), get_llm(timeout=60))
    finally:
        get_redis().delete(_key(answer_id))


def queue_analysis(answer_id: uuid.UUID) -> None:
    """Queue once. A failure is logged only: the learner can ask for feedback again."""
    try:
        if get_redis().set(_key(answer_id), 1, nx=True, ex=120):
            analyze.apply_async(args=(str(answer_id),), retry=False)
    except RedisError:
        log.exception("Could not queue analysis")
    except Exception:
        log.exception("Could not queue analysis")
        get_redis().delete(_key(answer_id))
