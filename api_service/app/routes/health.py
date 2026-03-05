"""Health check endpoint"""
from fastapi import APIRouter

from app.models.schemas import HealthResponse
from app.queue.redis_client import redis_client

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """
    Health check endpoint.
    
    Returns service health status and queue depth.
    """
    redis_connected = redis_client.check_connection()
    queue_depth = redis_client.get_queue_depth("transcription") if redis_connected else 0
    
    return HealthResponse(
        status="healthy" if redis_connected else "unhealthy",
        queue_depth=queue_depth,
        redis_connected=redis_connected
    )
