"""Async processing for non-blocking job queue management"""
import asyncio
from typing import Callable, List, Dict, Any, Coroutine
from concurrent.futures import ThreadPoolExecutor
import time

from app.config import settings


class AsyncJobProcessor:
    """
    Non-blocking job processor using asyncio.
    
    Enables processing multiple jobs concurrently without blocking,
    useful for I/O-bound operations like file I/O, network requests.
    """
    
    def __init__(self, max_workers: int = 4):
        """
        Initialize async processor.
        
        Args:
            max_workers: Max concurrent background tasks
        """
        self.max_workers = max_workers
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        self.pending_jobs: Dict[str, asyncio.Task] = {}
    
    async def process_async(
        self,
        job_id: str,
        task_fn: Callable,
        *args,
        **kwargs
    ) -> Any:
        """
        Process job asynchronously without blocking.
        
        Example:
        --------
        async def transcribe_task(file_path):
            # CPU-intensive task in thread pool
            return whisper_service.transcribe_file(file_path)
        
        processor = AsyncJobProcessor(max_workers=4)
        
        # Start job without waiting
        task = await processor.process_async("job1", transcribe_task, "/path/to/audio.mp3")
        
        # Or fire-and-forget:
        asyncio.create_task(processor.process_async("job1", transcribe_task, "/path/to/audio.mp3"))
        
        Args:
            job_id: Unique job identifier
            task_fn: Function to execute
            *args: Positional arguments to task_fn
            **kwargs: Keyword arguments to task_fn
        
        Returns:
            Task result
        """
        def run_task():
            """Run task in thread pool"""
            return task_fn(*args, **kwargs)
        
        # Submit to thread pool for non-blocking execution
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(self.executor, run_task)
        
        return result
    
    async def process_batch_async(
        self,
        jobs: List[tuple]
    ) -> List[Dict[str, Any]]:
        """
        Process multiple jobs concurrently.
        
        Each job is a tuple of (job_id, task_fn, args, kwargs)
        
        Example:
        --------
        jobs = [
            ("job1", transcribe_task, ("/path/audio1.mp3",), {}),
            ("job2", transcribe_task, ("/path/audio2.mp3",), {}),
            ("job3", transcribe_task, ("/path/audio3.mp3",), {}),
        ]
        
        processor = AsyncJobProcessor(max_workers=4)
        results = await processor.process_batch_async(jobs)
        
        Args:
            jobs: List of (job_id, task_fn, args, kwargs) tuples
        
        Returns:
            List of results with job_ids
        """
        tasks = []
        job_ids = []
        
        for job_id, task_fn, args, kwargs in jobs:
            job_ids.append(job_id)
            task = asyncio.create_task(
                self.process_async(job_id, task_fn, *args, **kwargs)
            )
            tasks.append(task)
        
        # Wait for all tasks
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Convert to results with job_ids
        output = []
        for job_id, result in zip(job_ids, results):
            if isinstance(result, Exception):
                output.append({"job_id": job_id, "error": str(result)})
            else:
                output.append({"job_id": job_id, "result": result})
        
        return output
    
    def cancel_job(self, job_id: str) -> bool:
        """
        Cancel a pending job.
        
        Args:
            job_id: Job to cancel
        
        Returns:
            True if cancelled, False if not found
        """
        if job_id in self.pending_jobs:
            self.pending_jobs[job_id].cancel()
            del self.pending_jobs[job_id]
            return True
        return False
    
    def shutdown(self):
        """Shutdown the executor"""
        self.executor.shutdown(wait=True)


class AsyncQueueProcessor:
    """
    Process Redis RQ jobs asynchronously without blocking.
    
    Enables checking job status and results asynchronously.
    """
    
    def __init__(self):
        """Initialize async queue processor"""
        pass
    
    async def wait_for_job_completion(
        self,
        job_id: str,
        redis_conn,
        timeout_seconds: int = 300,
        poll_interval: float = 1.0
    ) -> Dict[str, Any]:
        """
        Asynchronously wait for job completion without blocking.
        
        Example:
        --------
        async def wait_transcription():
            result = await processor.wait_for_job_completion(
                job_id="abc-123",
                redis_conn=redis_client,
                timeout_seconds=300,
                poll_interval=0.5
            )
            return result
        
        Args:
            job_id: Job to wait for
            redis_conn: Redis connection
            timeout_seconds: Max time to wait
            poll_interval: How often to check (seconds)
        
        Returns:
            Job result when complete
        
        Raises:
            TimeoutError: If job doesn't complete in time
        """
        import json
        
        start_time = time.time()
        
        while True:
            # Check if job is complete
            result_key = f"job:{job_id}:result"
            result_json = redis_conn.get(result_key)
            
            if result_json:
                print(f"[ASYNC] Job {job_id} completed")
                return json.loads(result_json)
            
            # Check timeout
            elapsed = time.time() - start_time
            if elapsed > timeout_seconds:
                raise TimeoutError(f"Job {job_id} did not complete within {timeout_seconds}s")
            
            # Sleep before next poll
            await asyncio.sleep(poll_interval)


# Global async processor
_async_processor = None


def get_async_processor(max_workers: int = 4) -> AsyncJobProcessor:
    """Get global async processor instance"""
    global _async_processor
    if _async_processor is None:
        _async_processor = AsyncJobProcessor(max_workers=max_workers)
    return _async_processor
