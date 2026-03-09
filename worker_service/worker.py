"""Worker service entry point — preloads ML models then starts Celery worker."""
import os
import sys
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)


def main():
    print("=" * 60)
    print("Voice-to-Text Worker Service (Celery + Redis)")
    print("=" * 60)

    from app.config import settings

    # Set GPU device
    if settings.cuda_visible_devices:
        os.environ["CUDA_VISIBLE_DEVICES"] = settings.cuda_visible_devices

    # Pre-load models at startup so the first task doesn't pay cold-start cost
    log.info("Loading models...")
    try:
        from app.services.whisper_service import get_whisper_service
        from app.services.sentiment_service import get_sentiment_service
        get_whisper_service()
        get_sentiment_service()
        log.info("Models loaded successfully.")
    except Exception as e:
        log.error(f"Failed to load models: {e}")
        sys.exit(1)

    # Hand off to the Celery worker (equivalent to running celery worker via CLI)
    from app.celery_app import celery_app
    celery_app.worker_main(
        argv=[
            "worker",
            "--loglevel=info",
            "--concurrency=1",   # ML tasks are CPU/GPU bound — one at a time
            "-P", "solo",        # Use 'solo' pool for simplicity on single workers
        ]
    )


if __name__ == "__main__":
    main()
