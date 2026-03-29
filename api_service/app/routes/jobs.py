"""Job submission and status endpoints — Celery+Redis for dispatch, PostgreSQL for storage"""
from fastapi import APIRouter, UploadFile, File, HTTPException, Form, Depends
from typing import Optional
import uuid
import os
from pathlib import Path
from datetime import datetime, timezone
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from celery import Celery, signature, chain
from app.db.models import Job, JobType, JobStatus, User
from app.db.session import get_db
from app.config import Settings
from app.auth.dependencies import get_current_user
from app.dependencies import get_settings, get_celery_app

router = APIRouter(prefix="/api/v1", tags=["jobs"])

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(exist_ok=True)


async def _get_user(username: str, db: AsyncSession) -> User:
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user


@router.post("/transcribe", status_code=202)
async def submit_transcription_job(
    audio_file: UploadFile = File(...),
    language: Optional[str] = Form(None),
    current_user: str = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    celery: Celery = Depends(get_celery_app),
):
    """Submit an audio file for transcription."""
    file_ext = audio_file.filename.split(".")[-1].lower()
    if file_ext not in settings.allowed_extensions:
        raise HTTPException(status_code=400, detail=f"Invalid file type. Allowed: {', '.join(settings.allowed_extensions)}")

    job_id = str(uuid.uuid4())
    file_path = UPLOAD_DIR / f"{job_id}.{file_ext}"

    try:
        contents = await audio_file.read()
        if len(contents) > settings.max_file_size_bytes:
            raise HTTPException(status_code=413, detail=f"File too large. Max: {settings.max_file_size_mb}MB")
        with open(file_path, "wb") as f:
            f.write(contents)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {e}")

    user = await _get_user(current_user, db)

    # Create Job row in PostgreSQL
    job = Job(
        id=uuid.UUID(job_id),
        user_id=user.id,
        job_type=JobType.transcription,
        status=JobStatus.queued,
        language=language,
        file_path=str(file_path),
        created_at=datetime.now(timezone.utc),
    )
    db.add(job)
    await db.commit()  # Ensure row exists before worker starts status updates

    # Enqueue Celery task chain
    try:
        preprocess_sig = signature(
            "app.tasks.preprocessing_tasks.preprocess_audio",
            args=[job_id, str(file_path)],
            kwargs={"language": language},
        )
        transcribe_sig = signature(
            "app.tasks.transcription_tasks.transcribe_audio"
        )
        
        workflow = chain(preprocess_sig, transcribe_sig)
        workflow.apply_async()
    except Exception as e:
        if file_path.exists():
            os.remove(file_path)
        raise HTTPException(status_code=500, detail=f"Failed to queue job: {e}")

    return {"job_id": job_id, "status": "queued", "message": "Transcription job queued successfully"}


@router.post("/process-audio", status_code=202)
async def submit_audio_processing_job(
    audio_file: UploadFile = File(...),
    language: Optional[str] = Form(None),
    tasks: str = Form("transcribe"),
    current_user: str = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
    celery: Celery = Depends(get_celery_app),
):
    """Submit an audio file for processing (transcription and/or sentiment)."""
    file_ext = audio_file.filename.split(".")[-1].lower()
    if file_ext not in settings.allowed_extensions:
        raise HTTPException(status_code=400, detail=f"Invalid file type. Allowed: {', '.join(settings.allowed_extensions)}")

    job_id = str(uuid.uuid4())
    file_path = UPLOAD_DIR / f"{job_id}.{file_ext}"

    try:
        contents = await audio_file.read()
        if len(contents) > settings.max_file_size_bytes:
            raise HTTPException(status_code=413, detail=f"File too large. Max: {settings.max_file_size_mb}MB")
        with open(file_path, "wb") as f:
            f.write(contents)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {e}")

    user = await _get_user(current_user, db)

    job = Job(
        id=uuid.UUID(job_id),
        user_id=user.id,
        job_type=JobType.audio_processing,
        status=JobStatus.queued,
        language=language,
        file_path=str(file_path),
        created_at=datetime.now(timezone.utc),
    )
    db.add(job)
    await db.commit()

    # Enqueue Celery task chain
    try:
        # 1. Preprocessing (VAD, normalization)
        preprocess_sig = signature(
            "app.tasks.preprocessing_tasks.preprocess_audio",
            args=[job_id, str(file_path)],
            kwargs={"language": language}
        )
        
        # 2. Transcription
        transcribe_sig = signature(
            "app.tasks.transcription_tasks.transcribe_audio",
            # args will be appended from preprocess_audio result
        )
        
        task_list = [t.strip().lower() for t in tasks.split(",")]
        
        if "sentiment" in task_list:
            # 3. Sentiment Analysis
            sentiment_sig = signature(
                "app.tasks.sentiment_tasks.analyze_sentiment",
                # args will be appended from transcribe_audio result
                kwargs={"job_id": job_id}
            )
            workflow = chain(preprocess_sig, transcribe_sig, sentiment_sig)
            workflow.apply_async()
        else:
            # Chain: Preprocess -> Transcribe
            workflow = chain(preprocess_sig, transcribe_sig)
            # We need to pass job_id to transcribe_sig if not using sentiment_sig
            # so it can publish completion. Let's fix transcribed_sig to handle it.
            # Actually, transcribe_sig in chain will receive result from preprocess_sig.
            workflow.apply_async()
            
    except Exception as e:
        if file_path.exists():
            os.remove(file_path)
        raise HTTPException(status_code=500, detail=f"Failed to queue job: {e}")

    return {"job_id": job_id, "status": "queued", "message": "Audio processing job queued successfully"}


@router.post("/analyze-sentiment", status_code=202)
async def submit_sentiment_job(
    request: dict,
    current_user: str = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    celery: Celery = Depends(get_celery_app),
):
    """Submit text for sentiment analysis."""
    text = request.get("text", "")
    if not text:
        raise HTTPException(status_code=400, detail="'text' field is required")

    job_id = str(uuid.uuid4())
    user = await _get_user(current_user, db)

    job = Job(
        id=uuid.UUID(job_id),
        user_id=user.id,
        job_type=JobType.sentiment,
        status=JobStatus.queued,
        created_at=datetime.now(timezone.utc),
    )
    db.add(job)
    await db.commit()

    # Enqueue Celery task
    try:
        sentiment_sig = signature(
            "app.tasks.sentiment_tasks.analyze_sentiment",
            args=[text],
            kwargs={"job_id": job_id},
        )
        sentiment_sig.apply_async()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to queue job: {e}")

    return {"job_id": job_id, "status": "queued", "message": "Sentiment analysis job queued successfully"}


@router.get("/jobs/{job_id}")
async def get_job_result(
    job_id: str,
    current_user: str = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get job status and result from PostgreSQL."""
    result = await db.execute(select(Job).where(Job.id == uuid.UUID(job_id)))
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job_id": str(job.id),
        "job_type": job.job_type,
        "status": job.status,
        "result": job.result,
        "error": job.error,
        "language": job.language,
        "processing_time_ms": job.processing_time_ms,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


@router.get("/jobs")
async def list_my_jobs(
    current_user: str = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all jobs for the current user."""
    user = await _get_user(current_user, db)
    result = await db.execute(
        select(Job).where(Job.user_id == user.id).order_by(Job.created_at.desc()).limit(50)
    )
    jobs = result.scalars().all()
    return [
        {
            "job_id": str(j.id),
            "job_type": j.job_type,
            "status": j.status,
            "created_at": j.created_at.isoformat() if j.created_at else None,
            "completed_at": j.completed_at.isoformat() if j.completed_at else None,
        }
        for j in jobs
    ]
