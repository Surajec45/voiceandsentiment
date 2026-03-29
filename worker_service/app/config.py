"""Worker Service Configuration"""
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """Worker service settings loaded from environment variables"""
    
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)
    
    # API Service Configuration
    api_webhook_url: str = "http://api:8000/api/v1/jobs"

    # Celery / Redis
    celery_broker_url: str = "redis://redis:6379/0"
    celery_result_backend: str = "redis://redis:6379/0"
    
    # Job Configuration
    result_ttl: int = 86400  # 24 hours
    
    # Whisper Configuration
    whisper_model_size: str = "medium"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "float32"
    whisper_beam_size: int = 1
    whisper_language: str = ""  # Empty means auto-detect
    whisper_task: str = "translate"  # "transcribe" or "translate"
    
    # Encoder Quantization
    encoder_quantization: str = "int8"
    
    # VAD Configuration
    vad_threshold: float = 0.5
    vad_min_speech_duration_ms: int = 250
    vad_min_silence_duration_ms: int = 100
    
    # Audio Processing
    chunk_length_seconds: int = 30
    chunk_overlap_seconds: int = 2
    target_sample_rate: int = 16000
    
    # Batching Configuration
    max_batch_duration_seconds: int = 120
    max_batch_size: int = 16
    max_wait_time_seconds: float = 0.2
    
    # Hallucination Filtering
    no_speech_threshold: float = 0.6
    min_logprob: float = -1.0
    max_compression_ratio: float = 2.4
    
    # Sentiment Analysis
    sentiment_model: str = "cardiffnlp/twitter-roberta-base-sentiment"
    sentiment_batch_size: int = 16
    sentiment_max_wait_seconds: float = 0.1
    
    # GPU Configuration
    cuda_visible_devices: str = "0"
    
    # Monitoring
    prometheus_port: int = 9090


# Global settings instance
settings = Settings()
