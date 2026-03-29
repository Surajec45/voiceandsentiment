"""FastAPI application entry point"""
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.config import settings
from app.routes import jobs, health, notifications, auth
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
resource = Resource(attributes={"service.name": "your-service-name"})
provider = TracerProvider(resource=resource)
processor = BatchSpanProcessor(OTLPSpanExporter(endpoint="http://localhost:4317", insecure=True))
provider.add_span_processor(processor)
trace.set_tracer_provider(provider)

log = logging.getLogger(__name__)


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

    # Verify Redis / Celery broker is reachable
    try:
        import redis as redis_lib
        r = redis_lib.from_url(settings.celery_broker_url, socket_timeout=3)
        r.ping()
        print("✓ Redis broker reachable")
    except Exception as e:
        print(f"✗ Redis broker unreachable: {e}")

    yield

    print("Shutting down API service...")


# Create FastAPI app
app = FastAPI(
    title="Voice-to-Text and Sentiment Analysis API",
    description="Production ML platform with queue-based processing",
    version="1.0.0",
    lifespan=lifespan
)

# In your FastAPI app
FastAPIInstrumentor.instrument_app(app)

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
