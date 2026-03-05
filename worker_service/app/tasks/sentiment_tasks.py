"""Celery task for sentiment analysis"""
import redis
import json
from datetime import datetime

from app.config import settings
from app.celery_app import celery_app
from app.services.sentiment_service import get_sentiment_service
from app.notifications import publish_job_completion


def _get_redis():
    return redis.Redis(
        host=settings.redis_host,
        port=settings.redis_port,
        db=settings.redis_db,
        password=settings.redis_password or None,
        decode_responses=True,
    )


@celery_app.task(
    bind=True,
    name="sentiment.analyze_sentiment",
    queue="sentiment",
    max_retries=2,
    default_retry_delay=5,
)
def analyze_sentiment(self, job_id: str, text: str):
    """
    Celery task for sentiment analysis.
    """
    redis_client = _get_redis()

    try:
        _update_job_status(redis_client, job_id, "processing")

        sentiment = get_sentiment_service()
        result = sentiment.analyze(text)

        result_data = {
            "status": "completed",
            "result": result,
            "completed_at": datetime.utcnow().isoformat(),
        }
        _store_result(redis_client, job_id, result_data)
        publish_job_completion(job_id, "completed", result_data=result)

    except Exception as exc:
        error_msg = str(exc)
        _store_result(redis_client, job_id, {
            "status": "failed",
            "error": error_msg,
            "completed_at": datetime.utcnow().isoformat(),
        })
        publish_job_completion(job_id, "failed", error=error_msg)
        raise self.retry(exc=exc) if self.request.retries < self.max_retries else exc


def _update_job_status(redis_client: redis.Redis, job_id: str, status: str):
    """Update job status in Redis"""
    metadata_key = f"job:{job_id}:metadata"
    metadata_str = redis_client.get(metadata_key)
    if metadata_str:
        metadata = json.loads(metadata_str)
        metadata["status"] = status
        redis_client.setex(metadata_key, settings.result_ttl, json.dumps(metadata))


def _store_result(redis_client: redis.Redis, job_id: str, result_data: dict):
    """Store result in Redis"""
    result_key = f"job:{job_id}:result"
    metadata_key = f"job:{job_id}:metadata"

    redis_client.setex(result_key, settings.result_ttl, json.dumps(result_data))

    metadata_str = redis_client.get(metadata_key)
    if metadata_str:
        metadata = json.loads(metadata_str)
        metadata.update(result_data)
        redis_client.setex(metadata_key, settings.result_ttl, json.dumps(metadata))
