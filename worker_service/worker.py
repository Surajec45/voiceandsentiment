"""RQ Worker entry point"""
import os
import sys
from rq import Worker, Queue, Connection
import redis

# Add app to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.config import settings
from app.services.whisper_service import get_whisper_service
from app.services.sentiment_service import get_sentiment_service
from app.monitoring.metrics import start_metrics_server


def main():
    """
    RQ Worker main entry point.
    
    Production setup:
    - Loads models once at startup
    - Connects to Redis queues
    - Starts Prometheus metrics server
    - Processes jobs from queues
    """
    print("=" * 60)
    print("Voice-to-Text Worker Service")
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
    
    # Load models once at startup
    print("\nLoading models...")
    try:
        whisper = get_whisper_service()
        sentiment = get_sentiment_service()
    except Exception as e:
        print(f"✗ Failed to load models: {e}")
        sys.exit(1)
    
    print("\n" + "=" * 60)
    print("Worker ready. Waiting for jobs...")
    print("=" * 60 + "\n")
    
    # Connect to Redis
    redis_conn = redis.from_url(settings.redis_url)
    
    # Create queues
    transcription_queue = Queue("transcription", connection=redis_conn)
    sentiment_queue = Queue("sentiment", connection=redis_conn)
    
    # Create worker
    with Connection(redis_conn):
        worker = Worker(
            [transcription_queue, sentiment_queue],
            connection=redis_conn
        )
        
        # Start worker (blocking)
        worker.work(with_scheduler=False)


if __name__ == "__main__":
    main()
