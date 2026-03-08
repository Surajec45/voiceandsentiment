"""Health check endpoint"""
from fastapi import APIRouter
from app.models.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health check — verifies PostgreSQL and Kafka connectivity."""
    db_ok = False
    kafka_ok = False

    # Check PostgreSQL
    try:
        import sqlalchemy
        from app.db.session import engine
        async with engine.connect() as conn:
            await conn.execute(sqlalchemy.text("SELECT 1"))
        db_ok = True
    except Exception:
        pass

    # Check Kafka producer is alive
    try:
        from app.kafka.producer import _producer
        kafka_ok = _producer is not None and _producer._sender is not None
    except Exception:
        pass

    return HealthResponse(
        status="healthy" if (db_ok and kafka_ok) else "degraded",
        db_connected=db_ok,
        kafka_connected=kafka_ok,
    )
