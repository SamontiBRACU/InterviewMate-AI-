from celery import Celery

from app.core.config import get_settings

url = get_settings().redis_url
TASKS = ["app.notifications.email", "app.speech.tasks", "app.analysis.tasks"]
celery = Celery("interviewmate", broker=url, backend=url, include=TASKS)
celery.conf.update(task_acks_late=True, task_time_limit=300, result_expires=3600)
celery.conf.beat_schedule = {"purge-expired-audio": {"task": "audio.purge_expired", "schedule": 3600.0}}


@celery.task(name="system.ping")
def ping() -> str:
    return "pong"
