"""FastAPI application entry point"""
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

# Suppress noisy library logs
logging.getLogger("aiokafka").setLevel(logging.WARNING)
logging.getLogger("aiokafka.consumer").setLevel(logging.WARNING)
logging.getLogger("aiokafka.producer").setLevel(logging.WARNING)
logging.getLogger("kafka").setLevel(logging.WARNING)

from app.config import settings
from app.routes import jobs, health, notifications, auth


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager"""
    print("Starting API service...")

    # Check PostgreSQL connection
    try:
        from app.db.session import engine
        import sqlalchemy
        async with engine.connect() as conn:
            await conn.execute(sqlalchemy.text("SELECT 1"))
        print("✓ PostgreSQL connected")
    except Exception as e:
        print(f"✗ PostgreSQL connection failed: {e}")

    # Start Kafka producer
    from app.kafka.producer import start_producer, stop_producer
    try:
        await start_producer()
        print("✓ Kafka producer started")
    except Exception as e:
        print(f"✗ Kafka producer failed: {e}")

    yield

    # Shutdown
    print("Shutting down API service...")
    await stop_producer()


# Create FastAPI app
app = FastAPI(
    title="Voice-to-Text and Sentiment Analysis API",
    description="Production ML platform with queue-based processing",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
origins = settings.cors_origins.split(",") if settings.cors_origins != "*" else ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(auth.router)
app.include_router(health.router)
app.include_router(jobs.router)
app.include_router(notifications.router)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "Voice-to-Text and Sentiment Analysis API",
        "version": "1.0.0",
        "docs": "/docs"
    }
