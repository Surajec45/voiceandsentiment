"""Server-Sent Events (SSE) notifications for job completions"""
import json
import asyncio
from typing import Set, AsyncGenerator
from app.config import settings


class SSENotificationManager:
    """Manages Server-Sent Events for job completion notifications"""
    
    def __init__(self):
        """Initialize SSE notification manager"""
        # Store notification queues per job
        # job_id -> set of asyncio queues for each connected client
        self.job_listeners: dict[str, Set[asyncio.Queue]] = {}
    
    async def subscribe(self, job_id: str) -> AsyncGenerator[str, None]:
        """
        Subscribe to job completion notifications via Server-Sent Events.
        
        Args:
            job_id: Job ID to listen for
            
        Yields:
            SSE formatted notification messages
        """
        # Create a queue for this client
        queue: asyncio.Queue = asyncio.Queue()
        
        # Register this client
        if job_id not in self.job_listeners:
            self.job_listeners[job_id] = set()
        
        self.job_listeners[job_id].add(queue)
        
        try:
            # Send initial connection message
            yield f"data: {json.dumps({'status': 'connected', 'job_id': job_id})}\n\n"
            
            # Wait for notifications
            while True:
                try:
                    # Get notification from queue (with timeout)
                    notification = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield f"data: {json.dumps(notification)}\n\n"
                    
                    # If job is completed or failed, close connection
                    if notification.get("status") in ["completed", "failed"]:
                        break
                
                except asyncio.TimeoutError:
                    # Send keepalive comment every 30 seconds
                    yield ": keepalive\n\n"
                except asyncio.CancelledError:
                    break
        
        finally:
            # Remove this client from listeners
            if job_id in self.job_listeners:
                self.job_listeners[job_id].discard(queue)
                if not self.job_listeners[job_id]:
                    del self.job_listeners[job_id]
    
    async def notify(self, job_id: str, notification: dict):
        """
        Notify all clients listening to a job about completion.
        
        This is called by the webhook endpoint when worker sends result.
        
        Args:
            job_id: Job ID that completed
            notification: Notification data with status, result, etc.
        """
        if job_id in self.job_listeners:
            # Send to all clients listening to this job
            for queue in list(self.job_listeners[job_id]):
                try:
                    # Don't block if queue is full
                    queue.put_nowait(notification)
                except asyncio.QueueFull:
                    print(f"Queue full for job {job_id}, dropping notification")


# Global notification manager for single jobs
notification_manager = SSENotificationManager()


class BatchingSSEManager:
    """Manages batching SSE notifications for a specific user"""
    
    def __init__(self, window_ms: int = 300):
        self.window = window_ms / 1000.0
        # user_id -> list of pending events
        self.buffers: dict[str, list[dict]] = {}
        # user_id -> asyncio.TimerHandle
        self.timers: dict[str, asyncio.TimerHandle] = {}
        # user_id -> set of connected client queues
        self.user_queues: dict[str, Set[asyncio.Queue]] = {}
        
    async def subscribe(self, user_id: str) -> AsyncGenerator[str, None]:
        """Subscribe to a user's batched event stream."""
        queue: asyncio.Queue = asyncio.Queue()
        
        if user_id not in self.user_queues:
            self.user_queues[user_id] = set()
            self.buffers[user_id] = []
            
        self.user_queues[user_id].add(queue)
        
        try:
            yield f"data: {json.dumps({'status': 'connected'})}\n\n"
            
            while True:
                try:
                    notification = await asyncio.wait_for(queue.get(), timeout=30.0)
                    yield f"data: {json.dumps(notification)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                except asyncio.CancelledError:
                    break
                    
        finally:
            if user_id in self.user_queues:
                self.user_queues[user_id].discard(queue)
                if not self.user_queues[user_id]:
                    del self.user_queues[user_id]
                    # Clean up timer/buffer if no clients are connected
                    if user_id in self.timers:
                        self.timers[user_id].cancel()
                        del self.timers[user_id]
                    self.buffers.pop(user_id, None)
                    
    def notify(self, user_id: str, event: dict):
        """Queue an event for a user. Flushes automatically after the batch window."""
        if user_id not in self.user_queues or not self.user_queues[user_id]:
            return # Nobody listening
            
        if user_id not in self.buffers:
            self.buffers[user_id] = []
            
        self.buffers[user_id].append(event)
        
        if user_id not in self.timers:
            loop = asyncio.get_running_loop()
            self.timers[user_id] = loop.call_later(
                self.window, self._flush, user_id
            )
            
    def _flush(self, user_id: str):
        """Internal method called by the timer to send the batch."""
        if user_id not in self.timers:
            return
            
        del self.timers[user_id]
        batch = self.buffers.pop(user_id, [])
        
        if not batch or user_id not in self.user_queues:
            return
            
        message = {"events": batch}
        
        for queue in list(self.user_queues[user_id]):
            try:
                queue.put_nowait(message)
            except asyncio.QueueFull:
                print(f"Queue full for user {user_id}, dropping {len(batch)} events")


user_notification_manager = BatchingSSEManager(window_ms=300)
