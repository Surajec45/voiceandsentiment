"""RQ task for transcription"""
import redis
import json
from datetime import datetime
import os
from pathlib import Path

from app.config import settings
from app.services.whisper_service import get_whisper_service
from app.notifications import publish_job_completion


def transcribe_audio(job_id: str, file_path: str, language: str = None):
    """
    RQ task handler for audio transcription.
    
    Production pipeline:
    1. Load audio with preprocessing
    2. Apply VAD to filter silence
    3. Chunk audio
    4. Transcribe with Faster-Whisper
    5. Filter hallucinations
    6. Store result in Redis
    7. Cleanup uploaded file
    
    Args:
        job_id: Unique job identifier
        file_path: Path to uploaded audio file
        language: Optional language hint
    """
    # Connect to Redis for result storage
    redis_client = redis.from_url(settings.redis_url, decode_responses=True)
    
    try:
        # Update status to processing
        _update_job_status(redis_client, job_id, "processing")
        
        # Get Whisper service
        whisper = get_whisper_service()
        
        # Transcribe with complete pipeline
        result = whisper.transcribe_file(file_path, language=language)
        
        # Check if no speech was detected
        if result.get("no_speech_detected", False):
            result_data = {
                "status": "completed",
                "result": {
                    "text": "",
                    "language": language or "unknown",
                    "duration": result.get("duration", 0.0),
                    "confidence": 0.0,
                    "chunks": 0
                },
                "completed_at": datetime.utcnow().isoformat(),
                "processing_time_ms": result.get("processing_time_ms", 0.0)
            }
            _store_result(redis_client, job_id, result_data)
            publish_job_completion(job_id, "completed", result_data=result_data.get("result"))
        else:
            # Store successful result
            result_data = {
                "status": "completed",
                "result": {
                    "text": result["text"],
                    "language": result["language"],
                    "duration": result.get("duration", 0.0),
                    "confidence": result.get("confidence"),
                    "chunks": result.get("chunk_count", 1)
                },
                "completed_at": datetime.utcnow().isoformat(),
                "processing_time_ms": result.get("processing_time_ms", 0.0)
            }
            _store_result(redis_client, job_id, result_data)
        error_msg = str(e)
        result_data = {
            "status": "failed",
            "error": error_msg,
            "completed_at": datetime.utcnow().isoformat()
        }
        _store_result(redis_client, job_id, result_data)
        publish_job_completion(job_id, "failed", error=error_msgstore_result(redis_client, job_id, {
            "status": "failed",
            "error": str(e),
            "completed_at": datetime.utcnow().isoformat()
        })
        raise
    
    finally:
        # Cleanup uploaded file
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            print(f"Failed to cleanup file {file_path}: {e}")


def _update_job_status(redis_client: redis.Redis, job_id: str, status: str):
    """Update job status in Redis"""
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
    """Store job result in Redis"""
    result_key = f"job:{job_id}:result"
    metadata_key = f"job:{job_id}:metadata"
    
    # Store result
    redis_client.setex(
        result_key,
        settings.result_ttl,
        json.dumps(result_data)
    )
    
    # Update metadata with result
    metadata_str = redis_client.get(metadata_key)
    if metadata_str:
        metadata = json.loads(metadata_str)
        metadata.update(result_data)
        redis_client.setex(
            metadata_key,
            settings.result_ttl,
            json.dumps(metadata)
        )
