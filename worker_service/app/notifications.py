"""Notification via webhook to API service"""
import requests
import json
from datetime import datetime

from app.config import settings


def publish_job_completion(job_id: str, status: str, result_data: dict = None, error: str = None):
    """
    Post job completion via webhook to API service.
    
    The API service will store the result and notify all connected SSE clients.
    
    Args:
        job_id: Unique job identifier
        status: Job status ("completed" or "failed")
        result_data: Optional result data dict
        error: Optional error message
    """
    try:
        # Build notification payload
        notification = {
            "status": status,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        if result_data:
            notification["result"] = result_data
        
        if error:
            notification["error"] = error
        
        # Construct webhook URL
        api_url = settings.api_webhook_url or "http://api_service:8000/api/v1/jobs"
        webhook_url = f"{api_url}/{job_id}/callback"
        
        # Send webhook to API
        response = requests.post(
            webhook_url,
            json=notification,
            timeout=5
        )
        
        if response.status_code == 200:
            print(f"[WEBHOOK] Successfully posted {status} for job {job_id}")
        else:
            print(f"[WEBHOOK ERROR] Failed to post {status} for job {job_id}: {response.status_code}")
    
    except requests.exceptions.Timeout:
        print(f"[WEBHOOK ERROR] Timeout posting completion for job {job_id}")
    except requests.exceptions.ConnectionError:
        print(f"[WEBHOOK ERROR] Connection error posting completion for job {job_id}")
    except Exception as e:
        print(f"[WEBHOOK ERROR] Failed to post completion for job {job_id}: {e}")
