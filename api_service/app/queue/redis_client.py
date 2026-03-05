"""Redis client and RQ queue management"""
import redis
from rq import Queue
from typing import Optional
import json
from datetime import datetime

from app.config import settings


class RedisClient:
    """Redis connection and RQ queue manager"""
    
    def __init__(self):
        """Initialize Redis connection and queues"""
        self.redis_conn = redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_keepalive=True
        )
        
        # Create RQ queues
        self.transcription_queue = Queue("transcription", connection=self.redis_conn)
        self.sentiment_queue = Queue("sentiment", connection=self.redis_conn)
    
    def check_connection(self) -> bool:
        """Check if Redis is connected"""
        try:
            self.redis_conn.ping()
            return True
        except (redis.ConnectionError, redis.TimeoutError):
            return False
    
    def get_queue_depth(self, queue_name: str) -> int:
        """Get number of jobs in queue"""
        queue = self.transcription_queue if queue_name == "transcription" else self.sentiment_queue
        return len(queue)
    
    def enqueue_transcription(self, job_id: str, file_path: str, language: Optional[str] = None) -> None:
        """Enqueue transcription job"""
        job = self.transcription_queue.enqueue(
            "app.tasks.transcription_tasks.transcribe_audio",
            job_id=job_id,
            file_path=file_path,
            language=language,
            job_timeout="10m"
        )
        
        # Store job metadata
        self._store_job_metadata(job_id, "transcription", {
            "created_at": datetime.utcnow().isoformat(),
            "status": "queued",
            "file_path": file_path,
            "language": language
        })
    
    def enqueue_sentiment(self, job_id: str, text: str) -> None:
        """Enqueue sentiment analysis job"""
        job = self.sentiment_queue.enqueue(
            "app.tasks.sentiment_tasks.analyze_sentiment",
            job_id=job_id,
            text=text,
            job_timeout="1m"
        )
        
        # Store job metadata
        self._store_job_metadata(job_id, "sentiment", {
            "created_at": datetime.utcnow().isoformat(),
            "status": "queued",
            "text_length": len(text)
        })
    
    def _store_job_metadata(self, job_id: str, job_type: str, metadata: dict) -> None:
        """Store job metadata in Redis"""
        key = f"job:{job_id}:metadata"
        metadata["job_type"] = job_type
        self.redis_conn.setex(
            key,
            settings.result_ttl,
            json.dumps(metadata)
        )
    
    def get_job_status(self, job_id: str) -> Optional[dict]:
        """Get job status and metadata"""
        metadata_key = f"job:{job_id}:metadata"
        result_key = f"job:{job_id}:result"
        
        # Get metadata
        metadata_str = self.redis_conn.get(metadata_key)
        if not metadata_str:
            return None
        
        metadata = json.loads(metadata_str)
        
        # Check for result
        result_str = self.redis_conn.get(result_key)
        if result_str:
            result = json.loads(result_str)
            metadata.update(result)
        
        return metadata
    
    def check_admission_control(self, queue_name: str) -> bool:
        """Check if we should accept new jobs (admission control)"""
        queue_depth = self.get_queue_depth(queue_name)
        return queue_depth < settings.max_queue_size


# Global Redis client instance
redis_client = RedisClient()