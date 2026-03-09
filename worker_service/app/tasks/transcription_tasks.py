"""Transcription Celery task"""
import os
from app.celery_app import celery_app
from app.services.whisper_service import get_whisper_service
from app.notifications import publish_job_completion, publish_job_update


@celery_app.task(
    bind=True,
    name="app.tasks.transcription_tasks.transcribe_audio",
    max_retries=2,
    default_retry_delay=10,
)
def transcribe_audio(self, job_id: str, file_path: str, language: str = None):
    """Process audio transcription and report result via webhook."""
    try:
        publish_job_update(job_id, "processing")

        whisper = get_whisper_service()
        result = whisper.transcribe_file(file_path, language=language)

        publish_job_completion(job_id, "completed", result_data={
            "text": result.get("text", ""),
            "language": result.get("language", language or "unknown"),
            "duration": result.get("duration", 0.0),
            "confidence": result.get("confidence"),
            "chunks": result.get("chunk_count", 1),
        }, processing_time_ms=result.get("processing_time_ms", 0.0))

    except Exception as exc:
        publish_job_completion(job_id, "failed", error=str(exc))
        raise

    finally:
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            print(f"Failed to cleanup {file_path}: {e}")
