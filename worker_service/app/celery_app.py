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
        "app.tasks.audio_processing_tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_ignore_result=True,
    # One job at a time per worker process (ML is CPU/GPU bound)
    worker_prefetch_multiplier=1,
    task_acks_late=True,
)
