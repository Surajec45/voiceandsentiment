"""Sentiment analysis Celery task"""
from app.celery_app import celery_app
from app.services.sentiment_service import get_sentiment_service
from app.notifications import publish_job_completion, publish_job_update

@celery_app.task(
    bind=True,
    name="app.tasks.sentiment_tasks.analyze_sentiment",
    max_retries=2,
    default_retry_delay=10,
)
def analyze_sentiment(self, input_data: any, job_id: str = None):
    """
    Process sentiment analysis. 
    Can be standalone (input_data=text, job_id=id) 
    or chained (input_data=transcription_payload, job_id=id).
    """
    # Celery chaining: result of previous task is passed as the first argument.
    # If standalone: analyze_sentiment(text, job_id)
    # If chained: analyze_sentiment(transcription_payload, job_id)
    
    text = ""
    result_accumulator = {}
    processing_time_ms = 0.0

    if isinstance(input_data, dict) and "transcription" in input_data:
        # Chained from transcribe_audio
        text = input_data["transcription"].get("text", "")
        result_accumulator = input_data["transcription"]
        processing_time_ms = input_data.get("processing_time_ms", 0.0)
    else:
        # Standalone text analysis
        text = input_data
        # If job_id is None, it might be because of how it was called in a chain
        # but in our case, we always pass it.

    try:
        publish_job_update(job_id, "processing")

        sentiment = get_sentiment_service()
        sentiment_result = sentiment.analyze(text)

        # Build final result maintaining nested structure for frontend
        final_result = {}
        if result_accumulator:
            final_result["transcription"] = result_accumulator
        final_result["sentiment"] = sentiment_result
        
        publish_job_completion(
            job_id, 
            "completed", 
            result_data=final_result,
            processing_time_ms=processing_time_ms
        )
        
        return final_result

    except Exception as exc:
        publish_job_completion(job_id, "failed", error=str(exc))
        raise
