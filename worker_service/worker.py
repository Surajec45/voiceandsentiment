"""Worker service — Kafka consumer replacing Celery"""
import os
import sys
import json
import signal
import logging

from kafka import KafkaConsumer
from app.config import settings
from app.services.whisper_service import get_whisper_service
from app.services.sentiment_service import get_sentiment_service
from app.tasks.transcription_tasks import transcribe_audio
from app.tasks.sentiment_tasks import analyze_sentiment
from app.tasks.audio_processing_tasks import process_audio

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

# Suppress verbose INFO logs from kafka-python library
logging.getLogger("kafka").setLevel(logging.WARNING)
logging.getLogger("kafka.conn").setLevel(logging.WARNING)
logging.getLogger("kafka.client").setLevel(logging.WARNING)
logging.getLogger("kafka.consumer").setLevel(logging.WARNING)

JOBS_TOPIC = "voice.jobs"
CONSUMER_GROUP = "voice-workers"

running = True


def handle_signal(sig, frame):
    global running
    log.info("Shutdown signal received, stopping consumer...")
    running = False


signal.signal(signal.SIGTERM, handle_signal)
signal.signal(signal.SIGINT, handle_signal)


def main():
    print("=" * 60)
    print("Voice-to-Text Worker Service (Kafka Consumer)")
    print("=" * 60)

    # Set GPU device
    if settings.cuda_visible_devices:
        os.environ["CUDA_VISIBLE_DEVICES"] = settings.cuda_visible_devices

    # Pre-load models at startup (warm cache)
    log.info("Loading models...")
    try:
        get_whisper_service()
        get_sentiment_service()
    except Exception as e:
        log.error(f"Failed to load models: {e}")
        sys.exit(1)

    # Start Kafka consumer
    log.info(f"Connecting to Kafka at {settings.kafka_bootstrap_servers}...")
    consumer = KafkaConsumer(
        JOBS_TOPIC,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=CONSUMER_GROUP,
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        auto_offset_reset="earliest",
        enable_auto_commit=True,
        max_poll_records=1,           # Process one job at a time (ML is CPU/GPU bound)
        session_timeout_ms=60000,
        heartbeat_interval_ms=10000,
    )

    print("\n" + "=" * 60)
    print(f"Worker ready. Consuming from '{JOBS_TOPIC}'...")
    print("=" * 60 + "\n")

    while running:
        records = consumer.poll(timeout_ms=1000)
        for _, messages in records.items():
            for msg in messages:
                job = msg.value
                job_id = job.get("job_id")
                job_type = job.get("job_type")
                log.info(f"Received job {job_id} (type={job_type})")

                try:
                    if job_type == "audio_processing":
                        process_audio(
                            job_id=job_id,
                            file_path=job.get("file_path"),
                            language=job.get("language"),
                            tasks=job.get("tasks", ["transcribe"])
                        )
                    elif job_type == "transcription":
                        transcribe_audio(
                            job_id=job_id,
                            file_path=job.get("file_path"),
                            language=job.get("language"),
                        )
                    elif job_type == "sentiment":
                        analyze_sentiment(
                            job_id=job_id,
                            text=job.get("text"),
                        )
                    else:
                        log.warning(f"Unknown job type: {job_type}")
                except Exception as e:
                    log.error(f"Job {job_id} failed: {e}")

    consumer.close()
    log.info("Consumer stopped cleanly.")


if __name__ == "__main__":
    main()
