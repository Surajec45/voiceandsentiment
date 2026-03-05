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


# Global notification manager
notification_manager = SSENotificationManager()
