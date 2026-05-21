from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "analytics",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_default_retry_delay=60,
    task_max_retries=3,
    beat_schedule={
        "evaluate-alerts": {
            "task": "app.workers.tasks.evaluate_all_alerts",
            "schedule": crontab(minute="*/5"),
        },
        "run-scheduled-reports": {
            "task": "app.workers.tasks.run_scheduled_reports",
            "schedule": crontab(minute="0", hour="*/1"),
        },
        "expire-invites": {
            "task": "app.workers.tasks.expire_invites",
            "schedule": crontab(minute="0", hour="0"),
        },
    },
)
