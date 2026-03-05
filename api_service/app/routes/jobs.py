"""Job submission and status endpoints"""
from fastapi import APIRouter, UploadFile, File, HTTPException, Form
from typing import Optional
import uuid
import os
from pathlib import Path

from app.models.schemas import (
    JobResponse,
    SentimentRequest,
    TranscriptionJobResult,
    SentimentJobResult
)
from app.queue.redis_client import redis_client
from app.config import settings

router = APIRouter(prefix="/api/v1", tags=["jobs"])

# Ensure uploads directory exists
UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)


@router.post("/transcribe", response_model=JobResponse)
async def submit_transcription_job(
    audio_file: UploadFile = File(..., description="Audio file to transcribe"),
    language: Optional[str] = Form(None, description="ISO language code (e.g., 'en', 'es')")
) -> JobResponse:
    """
    Submit an audio file for transcription.
    
    Returns a job_id that can be used to poll for results.
    """
    # Validate file extension
    file_ext = audio_file.filename.split(".")[-1].lower()
    if file_ext not in settings.allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {', '.join(settings.allowed_extensions)}"
        )
    
    # Check admission control
    if not redis_client.check_admission_control("transcription"):
        raise HTTPException(
            status_code=503,
            detail="System overloaded. Please retry later.",
            headers={"Retry-After": "60"}
        )
    
    #Generate job ID
    job_id = str(uuid.uuid4())
    
    # Save uploaded file
    file_path = UPLOAD_DIR / f"{job_id}.{file_ext}"
    
    try:
        contents = await audio_file.read()
        
        # Check file size
        if len(contents) > settings.max_file_size_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File too large. Max size: {settings.max_file_size_mb}MB"
            )
        
        with open(file_path, "wb") as f:
            f.write(contents)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")
    
    # Enqueue job
    try:
        redis_client.enqueue_transcription(job_id, str(file_path), language)
    except Exception as e:
        # Cleanup file if enqueue fails
        if file_path.exists():
            os.remove(file_path)
        raise HTTPException(status_code=500, detail=f"Failed to enqueue job: {str(e)}")
    
    return JobResponse(
        job_id=job_id,
        status="queued",
        message="Transcription job queued successfully"
    )


@router.post("/analyze-sentiment", response_model=JobResponse)
async def submit_sentiment_job(request: SentimentRequest) -> JobResponse:
    """
    Submit text for sentiment analysis.
    
    Returns a job_id that can be used to poll for results.
    """
    # Check admission control
    if not redis_client.check_admission_control("sentiment"):
        raise HTTPException(
            status_code=503,
            detail="System overloaded. Please retry later.",
            headers={"Retry-After": "30"}
        )
    
    # Generate job ID
    job_id = str(uuid.uuid4())
    
    # Enqueue job
    try:
        redis_client.enqueue_sentiment(job_id, request.text)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to enqueue job: {str(e)}")
    
    return JobResponse(
        job_id=job_id,
        status="queued",
        message="Sentiment analysis job queued successfully"
    )


@router.get("/jobs/{job_id}", response_model=TranscriptionJobResult | SentimentJobResult)
async def get_job_result(job_id: str):
    """
    Get job status and result.
    
    Poll this endpoint to check job progress and retrieve results.
    """
    job_data = redis_client.get_job_status(job_id)
    
    if not job_data:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job_type = job_data.get("job_type")
    
    if job_type == "transcription":
        return TranscriptionJobResult(**job_data)
    elif job_type == "sentiment":
        return SentimentJobResult(**job_data)
    else:
        raise HTTPException(status_code=500, detail="Unknown job type")
