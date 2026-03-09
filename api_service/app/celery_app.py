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
)
