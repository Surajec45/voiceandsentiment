"""Celery Worker entry point"""
import os
import sys

# Add app to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.config import settings
from app.celery_app import celery_app
from app.services.whisper_service import get_whisper_service
from app.services.sentiment_service import get_sentiment_service
from app.monitoring.metrics import start_metrics_server


def main():
    """
    Worker entry point.
    - Loads ML models once at startup (warm cache)
    - Starts Prometheus metrics server
    - Hands control to Celery worker
    """
    print("=" * 60)
    print("Voice-to-Text Worker Service (Celery)")
    print("=" * 60)

    # Set GPU device
    if settings.cuda_visible_devices:
        os.environ["CUDA_VISIBLE_DEVICES"] = settings.cuda_visible_devices
        print(f"GPU devices: {settings.cuda_visible_devices}")

    # Start Prometheus metrics server
    try:
        start_metrics_server(settings.prometheus_port)
    except Exception as e:
        print(f"Warning: Failed to start metrics server: {e}")

    # Pre-load models so first job doesn't pay the cold-start cost
    print("\nLoading models...")
    try:
        get_whisper_service()
        get_sentiment_service()
    except Exception as e:
        print(f"Failed to load models: {e}")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("Worker ready. Waiting for jobs...")
    print("=" * 60 + "\n")

    # Start Celery worker (blocking)
    celery_app.worker_main(
        argv=[
            "worker",
            "--loglevel=info",
            "-Q", "transcription,sentiment",
            "--concurrency=1",        # 1 task at a time (GPU/CPU bound ML tasks)
            "--without-gossip",
            "--without-mingle",
            "--without-heartbeat",    # Reduce overhead for simple setups
        ]
    )


if __name__ == "__main__":
    main()
