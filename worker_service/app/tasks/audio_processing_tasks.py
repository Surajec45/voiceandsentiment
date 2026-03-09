"""Unified audio processing Celery task"""
import os
from app.celery_app import celery_app
from app.services.whisper_service import get_whisper_service
from app.services.sentiment_service import get_sentiment_service
from app.notifications import publish_job_completion, publish_job_update


@celery_app.task(
    bind=True,
    name="app.tasks.audio_processing_tasks.process_audio",
    max_retries=2,
    default_retry_delay=10,
)
def process_audio(self, job_id: str, file_path: str, language: str = None, tasks: list = None):
    """Process unified audio job (transcription and/or sentiment) and report result."""
    if tasks is None:
        tasks = ["transcribe"]

    try:
        publish_job_update(job_id, "processing")
        
        result_data = {}
        processing_time_ms = 0.0

        # 1. Transcribe (required if transcribe OR sentiment is requested)
        transcription_text = ""
        if "transcribe" in tasks or "sentiment" in tasks:
            whisper = get_whisper_service()
            transcription_result = whisper.transcribe_file(file_path, language=language)
            transcription_text = transcription_result.get("text", "")
            
            # Only include transcription in result_data if explicitly requested
            if "transcribe" in tasks:
                result_data["transcription"] = {
                    "text": transcription_text,
                    "language": transcription_result.get("language", language or "unknown"),
                    "duration": transcription_result.get("duration", 0.0),
                    "confidence": transcription_result.get("confidence"),
                    "chunks": transcription_result.get("chunk_count", 1)
                }
            processing_time_ms += transcription_result.get("processing_time_ms", 0.0)

        # 2. Analyze sentiment if requested AND transcription exists
        if "sentiment" in tasks and transcription_text:
            sentiment = get_sentiment_service()
            sentiment_result = sentiment.analyze(transcription_text)
            
            result_data["sentiment"] = {
                "label": sentiment_result.get("label"),
                "score": sentiment_result.get("score")
            }

        publish_job_completion(
            job_id, 
            "completed", 
            result_data=result_data,
            processing_time_ms=processing_time_ms
        )

    except Exception as exc:
        publish_job_completion(job_id, "failed", error=str(exc))
        raise

    finally:
        try:
            if file_path and os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            print(f"Failed to cleanup {file_path}: {e}")
