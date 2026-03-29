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
def transcribe_audio(self, input_data: any, job_id: str = None):
    """
    Process audio transcription using Whisper. 
    Accepts preprocessed audio path from preprocess_audio or raw path.
    """
    # If chained from preprocess_audio
    if isinstance(input_data, dict) and "file_path" in input_data:
        file_path = input_data["file_path"]
        job_id = input_data.get("job_id", job_id)
        language = input_data.get("language")
        has_speech = input_data.get("has_speech", True)
        task = input_data.get("task")
        
        if not has_speech:
             return {"transcription": {"text": ""}, "processing_time_ms": 0.0}
    else:
        # Fallback for direct calls (standalone transcription)
        file_path = input_data
        language = None # Can be passed via args if needed
        task = None

    try:
        # Publish status
        publish_job_update(job_id, "processing")
        
        whisper = get_whisper_service()
        # Direct inference on the provided path (VAD and loading already done or handled by whisper)
        # However, our WhisperService.transcribe_file already does loading. 
        # For efficiency, we should ideally use a method that takes the already loaded audio,
        # but for simplicity we'll just let it reload the (now smaller/normalized) file.
        result = whisper.transcribe_file(file_path, language=language, task=task)
        
        result_payload = {
            "transcription": {
                "text": result.get("text", ""),
                "language": result.get("language", language or "unknown"),
                "duration": result.get("duration", 0.0),
                "confidence": result.get("confidence"),
                "chunks": result.get("segment_count", 0),
            },
            "processing_time_ms": result.get("processing_time_ms", 0.0)
        }

        # If this is the last task in the chain, notify completion.
        if not self.request.callbacks:
            publish_job_completion(
                job_id, 
                "completed", 
                result_data={"transcription": result_payload["transcription"]}, 
                processing_time_ms=result_payload["processing_time_ms"]
            )
        
        return result_payload

    except Exception as exc:
        publish_job_completion(job_id, "failed", error=str(exc))
        raise

    finally:
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            print(f"Failed to cleanup {file_path}: {e}")
