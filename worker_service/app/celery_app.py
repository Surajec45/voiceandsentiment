"""Celery application instance for the worker service."""
from celery import Celery
from app.config import settings

celery_app = Celery(
    "voicesentiment",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "app.tasks.transcription_tasks",
        "app.tasks.sentiment_tasks",
        "app.tasks.preprocessing_tasks",
        "app.tasks.db_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_ignore_result=True,
    
    # Queue configuration
    task_default_queue="celery",
    task_queues={
        "celery": {"exchange": "celery", "routing_key": "celery"},
        "transcription": {"exchange": "transcription", "routing_key": "transcription"},
        "preprocessing": {"exchange": "preprocessing", "routing_key": "preprocessing"},
        "db_ops": {"exchange": "db_ops", "routing_key": "db_ops"},
    },
    task_routes={
        "app.tasks.transcription_tasks.*": {"queue": "transcription"},
        "app.tasks.sentiment_tasks.*": {"queue": "celery"},  # Sentiment is light, keep on default
        "app.tasks.preprocessing_tasks.*": {"queue": "preprocessing"},
        "app.tasks.db_tasks.*": {"queue": "db_ops"},
    },

    worker_prefetch_multiplier=1,
    task_acks_late=True,
    worker_max_tasks_per_child=10,
)
