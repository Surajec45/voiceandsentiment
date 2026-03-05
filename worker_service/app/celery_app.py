"""Celery application instance"""
from celery import Celery
from app.config import settings


def make_celery() -> Celery:
    """Create and configure the Celery app."""
    # Build broker URL with URL-encoded password to handle special characters
    from urllib.parse import quote
    password_part = f":{quote(settings.redis_password, safe='')}@" if settings.redis_password else ""
    broker_url = f"redis://{password_part}{settings.redis_host}:{settings.redis_port}/{settings.redis_db}"

    app = Celery(
        "voicesentiment",
        broker=broker_url,
        backend=broker_url,
        include=[
            "app.tasks.transcription_tasks",
            "app.tasks.sentiment_tasks",
        ],
    )

    app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_serializer="json",
        timezone="UTC",
        enable_utc=True,
        task_track_started=True,
        task_acks_late=True,           # Ack only after task completes (safer for ML tasks)
        worker_prefetch_multiplier=1,  # One task at a time per worker (important for GPU)
        result_expires=settings.result_ttl,
        task_routes={
            "transcription.*": {"queue": "transcription"},
            "sentiment.*": {"queue": "sentiment"},
        },
    )

    return app


celery_app = make_celery()
