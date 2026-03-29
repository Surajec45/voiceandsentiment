"""Notification routes: SSE stream and internal webhook callback"""
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
import json
import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.notifications.notifications import SSENotificationManager, BatchingSSEManager
from app.db.models import Job, JobStatus
from app.db.session import get_db
from app.auth.dependencies import get_current_user, get_user_from_query
from app.dependencies import get_notification_manager, get_user_notification_manager

router = APIRouter(prefix="/api/v1", tags=["notifications"])


@router.get("/notifications/user-stream")
async def stream_user_notifications(
    current_user: str = Depends(get_user_from_query),
    db: AsyncSession = Depends(get_db),
    user_notifications: BatchingSSEManager = Depends(get_user_notification_manager),
):
    """
    User-scoped SSE endpoint. Returns batched completions for the currently logged-in user.
    """
    # Look up user_id
    from app.db.models import User
    result = await db.execute(select(User).where(User.username == current_user))
    user = result.scalar_one_or_none()
    
    if not user:
        raise HTTPException(status_code=401, detail=f"User {current_user} not found")

    return StreamingResponse(
        user_notifications.subscribe(str(user.id)),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@router.get("/jobs/{job_id}/stream")
async def stream_job_notifications(
    job_id: str,
    current_user: str = Depends(get_user_from_query),
    db: AsyncSession = Depends(get_db),
    notifications: SSENotificationManager = Depends(get_notification_manager),
):
    """
    SSE endpoint — client receives real-time notification when job completes.

    JavaScript usage:
    ```javascript
    const es = new EventSource(`/api/v1/jobs/${jobId}/stream`);
    es.onmessage = (e) => {
        const data = JSON.parse(e.data);
        if (data.status === "completed" || data.status === "failed") es.close();
    };
    ```
    """
    result = await db.execute(select(Job).where(Job.id == uuid.UUID(job_id)))
    job = result.scalar_one_or_none()

    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    # If already done, return immediately
    if job.status in [JobStatus.completed, JobStatus.failed]:
        async def already_done():
            payload = {"status": job.status, "result": job.result, "error": job.error}
            yield f"data: {json.dumps(payload)}\n\n"

        return StreamingResponse(
            already_done(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
        )

    return StreamingResponse(
        notifications.subscribe(job_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@router.post("/jobs/{job_id}/callback")
async def job_completion_webhook(
    job_id: str,
    notification: dict,
    db: AsyncSession = Depends(get_db),
    notifications: SSENotificationManager = Depends(get_notification_manager),
    user_notifications: BatchingSSEManager = Depends(get_user_notification_manager),
):
    """
    Internal webhook called by worker when a job finishes.
    Updates the Job row in PostgreSQL, then notifies SSE clients.
    NOT protected by user auth — called server-to-server within Docker network.
    """
    if "status" not in notification:
        raise HTTPException(status_code=400, detail="'status' field required")

    result = await db.execute(select(Job).where(Job.id == uuid.UUID(job_id)))
    job = result.scalar_one_or_none()

    if not job:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")

    # Update job fields
    status_str = notification["status"]
    try:
        job.status = JobStatus(status_str)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid status: {status_str}")

    if status_str in ("completed", "failed"):
        job.completed_at = datetime.now(timezone.utc)

    if "result" in notification:
        job.result = notification["result"]
    if "error" in notification:
        job.error = notification["error"]
    if "processing_time_ms" in notification:
        job.processing_time_ms = notification["processing_time_ms"]

    await db.flush()

    # Notify SSE clients listening to this specific job
    await notifications.notify(job_id, {
        "status": status_str,
        "result": job.result,
        "error": job.error,
    })

    # Notify SSE clients listening to the user's batch stream
    user_notifications.notify(str(job.user_id), {
        "job_id": job_id,
        "status": status_str,
    })

    return {"status": "acknowledged", "job_id": job_id}
