"""Transcription task — plain function called by Kafka consumer"""
import os
from app.services.whisper_service import get_whisper_service
from app.notifications import publish_job_completion, publish_job_update


def transcribe_audio(job_id: str, file_path: str, language: str = None):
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
