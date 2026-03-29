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
    # Only load models needed for the assigned queues
    queues = sys.argv[sys.argv.index("-Q") + 1] if "-Q" in sys.argv else ""
    is_unified = "-Q" not in sys.argv
    
    log.info("Checking which ML models to pre-load...")
    try:
        if is_unified or "transcription" in queues:
            from app.services.whisper_service import get_whisper_service
            log.info("Pre-loading Whisper model...")
            get_whisper_service()
            log.info("✓ Whisper model initialized.")
        
        if is_unified or "celery" in queues: # Sentiment is on default queue
            from app.services.sentiment_service import get_sentiment_service
            log.info("Pre-loading Sentiment model...")
            get_sentiment_service()
            log.info("✓ Sentiment model initialized.")
            
        log.info("Ready to start Celery worker.")
    except Exception as e:
        log.error(f"CRITICAL: Failed to load models: {e}")
        log.error("Check your internet connection and disk space.")
        sys.exit(1)

    # Hand off to the Celery worker
    from app.celery_app import celery_app
    
    # Allow overriding concurrency and queues via CLI
    worker_args = ["worker", "--loglevel=info"]
    
    if len(sys.argv) > 1:
        worker_args.extend(sys.argv[1:])
    else:
        # Default for the "unified" or ML worker
        worker_args.extend(["--concurrency=1", "-P", "solo"])

    log.info(f"Starting worker with args: {worker_args}")
    celery_app.worker_main(argv=worker_args)


if __name__ == "__main__":
    main()
