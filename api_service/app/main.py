"""FastAPI application entry point"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.config import settings
from app.routes import jobs, health, notifications
from app.queue.redis_client import redis_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager"""
    # Startup
    print("Starting API service...")
    print(f"Redis URL: {settings.redis_url}")
    
    # Check Redis connection
    if redis_client.check_connection():
        print("✓ Redis connected")
    else:
        print("✗ Redis connection failed")
    
    yield
    
    # Shutdown
    print("Shutting down API service...")
    redis_client.redis_conn.close()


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
