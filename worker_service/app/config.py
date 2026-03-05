"""Worker Service Configuration"""
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    """Worker service settings loaded from environment variables"""
    
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)
    
    # API Service Configuration
    api_webhook_url: str = "http://api_service:8000/api/v1/jobs"
    
    # Redis Configuration
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: str = ""
    
    # Job Configuration
    result_ttl: int = 86400  # 24 hours
    
    # Whisper Configuration
    whisper_model_size: str = "base"
    whisper_device: str = "cuda"
    whisper_compute_type: str = "float16"
    whisper_beam_size: int = 1
    whisper_language: str = ""  # Empty means auto-detect
    
    # Encoder Quantization
    encoder_quantization: str = "int8"
    
    # VAD Configuration
    vad_threshold: float = 0.5
    vad_min_speech_duration_ms: int = 250
    vad_min_silence_duration_ms: int = 100
    
    # Audio Processing
    chunk_length_seconds: int = 10
    chunk_overlap_seconds: int = 1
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
    
    @property
    def redis_url(self) -> str:
        """Construct Redis URL with properly encoded password"""
        from urllib.parse import quote
        if self.redis_password:
            encoded_password = quote(self.redis_password, safe='')
            return f"redis://:{encoded_password}@{self.redis_host}:{self.redis_port}/{self.redis_db}"
        return f"redis://{self.redis_host}:{self.redis_port}/{self.redis_db}"


# Global settings instance
settings = Settings()
