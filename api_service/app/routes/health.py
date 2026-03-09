"""Health check endpoint"""
from fastapi import APIRouter
from app.models.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health check — verifies PostgreSQL and Redis connectivity."""
    db_ok = False
    redis_ok = False

    # Check PostgreSQL
    try:
        import sqlalchemy
        from app.db.session import engine
        async with engine.connect() as conn:
            await conn.execute(sqlalchemy.text("SELECT 1"))
        db_ok = True
    except Exception:
        pass

    # Check Redis broker is reachable
    try:
        import redis as redis_lib
        from app.config import settings
        r = redis_lib.from_url(settings.celery_broker_url, socket_timeout=2)
        r.ping()
        redis_ok = True
    except Exception:
        pass

    return HealthResponse(
        status="healthy" if (db_ok and redis_ok) else "degraded",
        db_connected=db_ok,
        redis_connected=redis_ok,
    )
