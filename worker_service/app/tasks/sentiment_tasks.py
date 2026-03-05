"""RQ task for sentiment analysis"""
import redis
import json
from datetime import datetime

from app.config import settings
from app.services.sentiment_service import get_sentiment_service
from app.notifications import publish_job_completion


def analyze_sentiment(job_id: str, text: str):
    """
    RQ task handler for sentiment analysis.
    
    Args:
        job_id: Unique job identifier
        text: Text to analyze
    """
    # Connect to Redis
    redis_client = redis.from_url(settings.redis_url, decode_responses=True)
    
    try:
        # Update status to processing
        _update_job_status(redis_client, job_id, "processing")
        
        # Get sentiment service
        sentiment = get_sentiment_service()
        
        # Analyze
        result = sentiment.analyze(text)
        
        # Store result
        result_data = {
            "status": "completed",
            "result": result,
            "completed_at": datetime.utcnow().isoformat()
        }
        _store_result(redis_client, job_id, result_data)
        
        # Publish completion notification
        publish_job_completion(job_id, "completed", result_data=result)
        
    except Exception as e:
        # Store error
        error_msg = str(e)
        result_data = {
            "status": "failed",
            "error": error_msg,
            "completed_at": datetime.utcnow().isoformat()
        }
        _store_result(redis_client, job_id, result_data)
        
        # Publish failure notification
        publish_job_completion(job_id, "failed", error=error_msg)
        raise


def _update_job_status(redis_client: redis.Redis, job_id: str, status: str):
    """Update job status"""
    metadata_key = f"job:{job_id}:metadata"
    metadata_str = redis_client.get(metadata_key)
    
    if metadata_str:
        metadata = json.loads(metadata_str)
        metadata["status"] = status
        redis_client.setex(
            metadata_key,
            settings.result_ttl,
            json.dumps(metadata)
        )


def _store_result(redis_client: redis.Redis, job_id: str, result_data: dict):
    """Store result in Redis"""
    result_key = f"job:{job_id}:result"
    metadata_key = f"job:{job_id}:metadata"
    
    redis_client.setex(
        result_key,
        settings.result_ttl,
        json.dumps(result_data)
    )
    
    metadata_str = redis_client.get(metadata_key)
    if metadata_str:
        metadata = json.loads(metadata_str)
        metadata.update(result_data)
        redis_client.setex(
            metadata_key,
            settings.result_ttl,
            json.dumps(metadata)
        )
