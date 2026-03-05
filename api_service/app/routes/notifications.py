"""Notification routes for webhooks and Server-Sent Events"""
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
import json
from typing import Optional

from app.notifications import notification_manager
from app.queue.redis_client import redis_client
from app.config import settings

router = APIRouter(prefix="/api/v1", tags=["notifications"])


@router.get("/jobs/{job_id}/stream")
async def stream_job_notifications(job_id: str):
    """
    Server-Sent Events endpoint for real-time job completion notifications.
    
    The client can establish a persistent connection to receive instant
    notifications when the job completes.
    
    Example JavaScript:
    ```javascript
    const eventSource = new EventSource(`/api/v1/jobs/${jobId}/stream`);
    
    eventSource.onmessage = (event) => {
        const data = JSON.parse(event.data);
        console.log(`Job status: ${data.status}`);
        
        if (data.status === "completed" || data.status === "failed") {
            eventSource.close();
        }
    };
    ```
    """
    # Check if job exists
    job_data = redis_client.get_job_status(job_id)
    if not job_data:
        raise HTTPException(status_code=404, detail="Job not found")
    
    # If job is already completed, return the result immediately
    if job_data.get("status") in ["completed", "failed"]:
        async def already_done():
            yield f"data: {json.dumps(job_data)}\n\n"
        
        return StreamingResponse(
            already_done(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"
            }
        )
    
    # Stream notifications
    return StreamingResponse(
        notification_manager.subscribe(job_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@router.post("/jobs/{job_id}/callback")
async def job_completion_webhook(job_id: str, notification: dict):
    """
    Webhook endpoint for worker service to report job completion.
    
    The worker calls this endpoint when a job finishes to:
    1. Store the result in Redis
    2. Notify any connected SSE clients
    
    Expected notification format:
    {
        "status": "completed" | "failed",
        "result": { ... },  # optional, if completed
        "error": "...",     # optional, if failed
        "completed_at": "2026-02-24T...",
        "processing_time_ms": 1234.5
    }
    """
    try:
        # Validate notification has required fields
        if "status" not in notification:
            raise HTTPException(status_code=400, detail="'status' field required")
        
        if notification["status"] not in ["completed", "failed"]:
            raise HTTPException(
                status_code=400,
                detail="status must be 'completed' or 'failed'"
            )
        
        # Store notification in Redis
        result_key = f"job:{job_id}:result"
        metadata_key = f"job:{job_id}:metadata"
        
        # Update metadata with final status and timing
        metadata = redis_client.get_job_status(job_id)
        if metadata:
            metadata.update(notification)
            redis_client.redis_conn.setex(
                metadata_key,
                settings.result_ttl,
                json.dumps(metadata)
            )
        
        # Store detailed result
        redis_client.redis_conn.setex(
            result_key,
            settings.result_ttl,
            json.dumps(notification)
        )
        
        # Notify all connected SSE clients
        await notification_manager.notify(job_id, notification)
        
        return {
            "status": "acknowledged",
            "job_id": job_id,
            "message": "Webhook received and clients notified"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Webhook processing failed: {str(e)}")
