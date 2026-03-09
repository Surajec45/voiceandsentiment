"""Sentiment analysis Celery task"""
from app.celery_app import celery_app
from app.services.sentiment_service import get_sentiment_service
from app.notifications import publish_job_completion, publish_job_update


@celery_app.task(
    bind=True,
    name="app.tasks.sentiment_tasks.analyze_sentiment",
    max_retries=2,
    default_retry_delay=10,
)
def analyze_sentiment(self, job_id: str, text: str):
    """Process sentiment analysis and report result via webhook."""
    try:
        publish_job_update(job_id, "processing")

        sentiment = get_sentiment_service()
        result = sentiment.analyze(text)

        publish_job_completion(job_id, "completed", result_data=result)

    except Exception as exc:
        publish_job_completion(job_id, "failed", error=str(exc))
        raise
