"""Celery application instance for the API service."""
from celery import Celery
from app.config import settings

celery_app = Celery(
    "voicesentiment",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    # Do not store task results in Redis – we use the webhook callback instead
    task_ignore_result=True,

    # Queue configuration (Must match worker_service/app/celery_app.py)
    task_default_queue="celery",
    task_queues={
        "celery": {"exchange": "celery", "routing_key": "celery"},
        "transcription": {"exchange": "transcription", "routing_key": "transcription"},
        "preprocessing": {"exchange": "preprocessing", "routing_key": "preprocessing"},
        "db_ops": {"exchange": "db_ops", "routing_key": "db_ops"},
    },
    task_routes={
        "app.tasks.transcription_tasks.*": {"queue": "transcription"},
        "app.tasks.sentiment_tasks.*": {"queue": "celery"},
        "app.tasks.preprocessing_tasks.*": {"queue": "preprocessing"},
        "app.tasks.db_tasks.*": {"queue": "db_ops"},
    },
)