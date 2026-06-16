from celery import Celery

from app.core.config import get_settings


settings = get_settings()

celery_app = Celery(
    "trading_engine",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_track_started=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    beat_schedule={
        "publish-outbox-every-10-seconds": {
            "task": "app.workers.tasks.publish_outbox",
            "schedule": 10.0,
        },
        "settle-trades-every-30-seconds": {
            "task": "app.workers.tasks.settle_pending_trades",
            "schedule": 30.0,
        },
    },
)

