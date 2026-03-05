"""Prometheus metrics for monitoring"""
from prometheus_client import Counter, Histogram, Gauge, start_http_server

# Transcription metrics
transcription_requests = Counter(
    'transcription_requests_total',
    'Total transcription requests',
    ['status', 'language']
)

transcription_duration = Histogram(
    'transcription_duration_seconds',
    'Time spent transcribing audio',
    ['model_size']
)

audio_duration = Histogram(
    'audio_duration_seconds',
    'Duration of audio files processed',
    buckets=[1, 5, 10, 30, 60, 120, 300, 600]
)

hallucination_rate = Counter(
    'hallucination_segments_total',
    'Number of segments filtered due to hallucination',
    ['reason']
)

# Sentiment metrics  
sentiment_requests = Counter(
    'sentiment_requests_total',
    'Total sentiment analysis requests',
    ['status']
)

sentiment_duration = Histogram(
    'sentiment_analysis_duration_seconds',
    'Time spent analyzing sentiment'
)

# Queue metrics
queue_depth = Gauge(
    'queue_depth',
    'Current queue depth',
    ['queue_name']
)

# GPU metrics
gpu_memory_usage = Gauge(
    'gpu_memory_usage_bytes',
    'GPU memory usage in bytes'
)


def track_transcription(status: str, language: str, duration_sec: float, audio_dur: float):
    """Track transcription metrics"""
    transcription_requests.labels(status=status, language=language).inc()
    transcription_duration.labels(model_size="base").observe(duration_sec)
    audio_duration.observe(audio_dur)


def track_hallucination(reason: str):
    """Track hallucination filtering"""
    hallucination_rate.labels(reason=reason).inc()


def track_sentiment(status: str, duration_sec: float):
    """Track sentiment analysis metrics"""
    sentiment_requests.labels(status=status).inc()
    sentiment_duration.observe(duration_sec)


def start_metrics_server(port: int = 9090):
    """Start Prometheus metrics HTTP server"""
    start_http_server(port)
    print(f"✓ Prometheus metrics server started on port {port}")
