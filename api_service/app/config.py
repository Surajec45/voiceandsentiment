"""API Service Configuration"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """API service settings loaded from environment variables"""
    
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)
    
    # JWT Authentication
    jwt_secret_key: str = "change-this-secret-key-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # Database
    database_url: str = "postgresql://voiceuser:voicepass@localhost:5432/voicesentiment"

    # Celery / Redis
    celery_broker_url: str = "redis://redis:6379/0"
    celery_result_backend: str = "redis://redis:6379/0"
    
    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    workers: int = 4
    
    # Job Configuration
    max_queue_size: int = 1000
    result_ttl: int = 86400  # 24 hours
    
    # File Upload
    max_file_size_mb: int = 100
    allowed_audio_formats: str = "wav,mp3,flac,m4a,ogg"
    
    # CORS
    cors_origins: str = "*"
    
    @property
    def allowed_extensions(self) -> list[str]:
        """Get list of allowed audio file extensions"""
        return self.allowed_audio_formats.split(",")
    
    @property
    def max_file_size_bytes(self) -> int:
        """Convert max file size to bytes"""
        return self.max_file_size_mb * 1024 * 1024


# Global settings instance
settings = Settings()
