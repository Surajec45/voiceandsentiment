"""Server-Sent Events (SSE) notifications using Redis Pub/Sub for cross-container scalability"""
import json
import asyncio
import logging
import redis.asyncio as redis
from typing import AsyncGenerator
from app.config import settings

log = logging.getLogger(__name__)

class SSENotificationManager:
    """Manages Server-Sent Events using Redis Pub/Sub"""
    
    def __init__(self, redis_url: str):
        self.redis_url = redis_url
        self._redis: redis.Redis = None

    async def _get_redis(self):
        if self._redis is None:
            self._redis = redis.from_url(self.redis_url, decode_responses=True)
        return self._redis

    async def subscribe(self, job_id: str) -> AsyncGenerator[str, None]:
        """Subscribe to job notifications via Redis Pub/Sub"""
        r = await self._get_redis()
        pubsub = r.pubsub()
        channel = f"job:{job_id}"
        await pubsub.subscribe(channel)
        
        try:
            yield f"data: {json.dumps({'status': 'connected', 'job_id': job_id})}\n\n"
            
            while True:
                try:
                    # Non-blocking check for messages with a timeout
                    message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=30.0)
                    if message:
                        notification = json.loads(message['data'])
                        yield f"data: {json.dumps(notification)}\n\n"
                        
                        if notification.get("status") in ["completed", "failed"]:
                            break
                    else:
                        # Keepalive
                        yield ": keepalive\n\n"
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    log.error(f"SSE Subscribe error: {e}")
                    break
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.close()

    async def notify(self, job_id: str, notification: dict):
        """Publish notification to Redis channel"""
        r = await self._get_redis()
        channel = f"job:{job_id}"
        await r.publish(channel, json.dumps(notification))


class BatchingSSEManager:
    """Manages user-scoped batching SSE using Redis Pub/Sub"""
    
    def __init__(self, redis_url: str, window_ms: int = 300):
        self.redis_url = redis_url
        self.window = window_ms / 1000.0
        self._redis: redis.Redis = None
        # User buffers are still local to the instance but triggered by global notifies
        # In a real high-scale system, buffering might be handled differently
        self.buffers: dict[str, list[dict]] = {}
        self.timers: dict[str, asyncio.TimerHandle] = {}

    async def _get_redis(self):
        if self._redis is None:
            self._redis = redis.from_url(self.redis_url, decode_responses=True)
        return self._redis

    async def subscribe(self, user_id: str) -> AsyncGenerator[str, None]:
        """Subscribe to a user's batched stream via Redis Pub/Sub"""
        r = await self._get_redis()
        pubsub = r.pubsub()
        channel = f"user:{user_id}"
        await pubsub.subscribe(channel)
        
        try:
            yield f"data: {json.dumps({'status': 'connected'})}\n\n"
            
            while True:
                try:
                    message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=30.0)
                    if message:
                        notification = json.loads(message['data'])
                        yield f"data: {json.dumps(notification)}\n\n"
                    else:
                        yield ": keepalive\n\n"
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    log.error(f"Batch SSE Subscribe error: {e}")
                    break
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.close()

    async def notify(self, user_id: str, event: dict):
        """Immediately notify via Redis (batching can be added here or at the emitter)"""
        # For simplicity in this refactor, we broadcast immediately via Redis
        # The 'Batching' part now just means it follows the user-stream pattern
        r = await self._get_redis()
        channel = f"user:{user_id}"
        # Wrap in 'events' to match frontend expected batch format
        payload = {"events": [event]}
        await r.publish(channel, json.dumps(payload))

# Global managers initialized with Redis URL from settings
notification_manager = SSENotificationManager(settings.celery_broker_url)
user_notification_manager = BatchingSSEManager(settings.celery_broker_url)
