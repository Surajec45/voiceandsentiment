from fastapi import APIRouter, Depends
from app.models.schemas import HealthResponse
from app.config import Settings
from app.dependencies import get_settings, get_engine
from sqlalchemy.ext.asyncio import AsyncEngine
import sqlalchemy

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(
    settings: Settings = Depends(get_settings),
    engine: AsyncEngine = Depends(get_engine),
) -> HealthResponse:
    """Health check — verifies PostgreSQL and Redis connectivity."""
    db_ok = False
    redis_ok = False

    # Check PostgreSQL
    try:
        async with engine.connect() as conn:
            await conn.execute(sqlalchemy.text("SELECT 1"))
        db_ok = True
    except Exception:
        pass

    # Check Redis broker is reachable
    try:
        import redis as redis_lib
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
