"""Worker notification helpers — POST webhooks to API service for job status updates"""
import requests
from app.config import settings


def _post_callback(job_id: str, payload: dict) -> None:
    """POST to API callback endpoint."""
    api_url = settings.api_webhook_url or "http://api_service:8000/api/v1/jobs"
    url = f"{api_url}/{job_id}/callback"
    try:
        r = requests.post(url, json=payload, timeout=5)
        if r.status_code != 200:
            print(f"[WEBHOOK ERROR] {job_id} → Status {r.status_code}: {r.text}")
    except requests.exceptions.Timeout:
        print(f"[WEBHOOK TIMEOUT] {job_id}")
    except requests.exceptions.ConnectionError:
        print(f"[WEBHOOK CONN ERROR] {job_id}")
    except Exception as e:
        print(f"[WEBHOOK ERROR] {job_id}: {e}")


def publish_job_update(job_id: str, status: str) -> None:
    """Notify API that a job changed status (e.g., processing started)."""
    _post_callback(job_id, {"status": status})


def publish_job_completion(
    job_id: str,
    status: str,
    result_data: dict = None,
    error: str = None,
    processing_time_ms: float = None,
) -> None:
    """Notify API that a job completed or failed with its result."""
    payload = {"status": status}
    if result_data:
        payload["result"] = result_data
    if error:
        payload["error"] = error
    if processing_time_ms is not None:
        payload["processing_time_ms"] = processing_time_ms
    _post_callback(job_id, payload)
