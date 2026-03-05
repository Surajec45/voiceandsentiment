"""Redis client and Celery task dispatcher for the API service"""
import redis
from celery import Celery
from urllib.parse import quote
from typing import Optional
import json
from datetime import datetime

from app.config import settings


def _make_celery() -> Celery:
    """Create Celery instance for dispatching tasks (broker connection only)."""
    password_part = f":{quote(settings.redis_password, safe='')}@" if settings.redis_password else ""
    broker_url = f"redis://{password_part}{settings.redis_host}:{settings.redis_port}/{settings.redis_db}"
    return Celery("voicesentiment_api", broker=broker_url, backend=broker_url)


class RedisClient:
    """Redis connection and Celery task dispatcher"""

    def __init__(self):
        # Raw Redis connection for metadata storage
        self.redis_conn = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db,
            password=settings.redis_password or None,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_keepalive=True,
        )
        # Celery app for dispatching tasks
        self.celery = _make_celery()

    def check_connection(self) -> bool:
        """Check if Redis is reachable"""
        try:
            self.redis_conn.ping()
            return True
        except (redis.ConnectionError, redis.TimeoutError):
            return False

    def get_queue_depth(self, queue_name: str) -> int:
        """Get number of pending tasks in a Celery queue"""
        return self.redis_conn.llen(queue_name)

    def enqueue_transcription(self, job_id: str, file_path: str, language: Optional[str] = None) -> None:
        """Dispatch transcription task to Celery"""
        self.celery.send_task(
            "transcription.transcribe_audio",
            kwargs={"job_id": job_id, "file_path": file_path, "language": language},
            queue="transcription",
            task_id=job_id,
        )
        self._store_job_metadata(job_id, "transcription", {
            "created_at": datetime.utcnow().isoformat(),
            "status": "queued",
            "file_path": file_path,
            "language": language,
        })

    def enqueue_sentiment(self, job_id: str, text: str) -> None:
        """Dispatch sentiment analysis task to Celery"""
        self.celery.send_task(
            "sentiment.analyze_sentiment",
            kwargs={"job_id": job_id, "text": text},
            queue="sentiment",
            task_id=job_id,
        )
        self._store_job_metadata(job_id, "sentiment", {
            "created_at": datetime.utcnow().isoformat(),
            "status": "queued",
            "text_length": len(text),
        })

    def _store_job_metadata(self, job_id: str, job_type: str, metadata: dict) -> None:
        """Store job metadata in Redis"""
        key = f"job:{job_id}:metadata"
        metadata["job_type"] = job_type
        self.redis_conn.setex(key, settings.result_ttl, json.dumps(metadata))

    def get_job_status(self, job_id: str) -> Optional[dict]:
        """Get job status and result from Redis"""
        metadata_key = f"job:{job_id}:metadata"
        result_key = f"job:{job_id}:result"

        metadata_str = self.redis_conn.get(metadata_key)
        if not metadata_str:
            return None

        metadata = json.loads(metadata_str)

        result_str = self.redis_conn.get(result_key)
        if result_str:
            metadata.update(json.loads(result_str))

        return metadata

    def check_admission_control(self, queue_name: str) -> bool:
        """Check if we should accept new jobs"""
        return self.get_queue_depth(queue_name) < settings.max_queue_size


# Global Redis client instance
redis_client = RedisClient()