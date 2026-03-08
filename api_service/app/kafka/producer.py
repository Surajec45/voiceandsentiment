"""Async Kafka producer for publishing job requests"""
import json
import asyncio
from typing import Optional
from aiokafka import AIOKafkaProducer
from app.config import settings

JOBS_TOPIC = "voice.jobs"

_producer: Optional[AIOKafkaProducer] = None


async def start_producer() -> None:
    global _producer
    _producer = AIOKafkaProducer(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        key_serializer=lambda k: k.encode("utf-8") if k else None,
        acks="all",
        request_timeout_ms=5000,
    )
    await _producer.start()


async def stop_producer() -> None:
    if _producer:
        await _producer.stop()


async def publish_job(job_id: str, job_type: str, payload: dict) -> None:
    """Publish a job request to the voice.jobs Kafka topic."""
    if not _producer:
        raise RuntimeError("Kafka producer not started")
    message = {"job_id": job_id, "job_type": job_type, **payload}
    await _producer.send_and_wait(JOBS_TOPIC, value=message, key=job_id)
