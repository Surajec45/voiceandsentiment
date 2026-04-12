"""Audio preprocessing Celery task (VAD, Normalization)"""
import os
from pathlib import Path
from app.celery_app import celery_app
from app.notifications import publish_job_update, publish_job_completion
import numpy as np
import soundfile as sf

@celery_app.task(
    bind=True,
    name="app.tasks.preprocessing_tasks.preprocess_audio",
    max_retries=2,
    default_retry_delay=10,
)
def preprocess_audio(self, job_id: str, file_path: str, language: str = None):
    """
    Load, Normalize, and apply VAD to audio.
    Returns the path to the processed audio file.
    """
    try:
        publish_job_update(job_id, "processing")
        
        # Load processors directly to avoid loading full Whisper model in preprocessing worker
        from app.preprocessing.audio import get_audio_preprocessor
        from app.preprocessing.vad import get_vad_processor
        
        preprocessor = get_audio_preprocessor()
        vad = get_vad_processor()
        
        # Load and normalize
        audio, sr, duration = preprocessor.preprocess_for_whisper(file_path)
        
        if len(audio) == 0:
            raise ValueError("Audio file is empty")
            
        # VAD filtering - DISABLING destructive concatenation to preserve original timeline.
        # Whisper Service now handles VAD internally with better context.
        # audio_speech, speech_segments = vad.filter_silence(audio, sr)
        
        # if len(audio_speech) == 0:
        #      return {"job_id": job_id, "file_path": file_path, "has_speech": False}

        # Save processed audio (normalized but original length)
        processed_dir = Path("uploads/processed")
        processed_dir.mkdir(exist_ok=True)
        processed_path = processed_dir / f"{job_id}_processed.wav"
        
        sf.write(str(processed_path), audio, sr)
        
        # Cleanup raw upload
        if os.path.exists(file_path):
            os.remove(file_path)
            
        return {
            "job_id": job_id, 
            "file_path": str(processed_path), 
            "has_speech": True,
            "language": language
        }

    except Exception as exc:
        publish_job_completion(job_id, "failed", error=f"Preprocessing failed: {str(exc)}")
        raise
