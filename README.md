# Voice-to-Text and Sentiment Analysis API

Production ML platform for audio transcription and sentiment analysis, built with queue-based architecture and GPU-optimized inference.

## Features

- **Voice-to-Text Transcription** using Faster-Whisper (CTranslate2)
  - Voice Activity Detection (VAD) to filter silence
  - FP16 + INT8 encoder quantization
  - Hallucination filtering
  - Multi-language support

- **Sentiment Analysis** using Hugging Face Transformers
  - Batch inference
  - Pre-trained RoBERTa model

- **Production Architecture**
  - Async job queue with Redis + RQ
  - Separate API and worker services
  - One model instance per GPU
  - Prometheus metrics and monitoring
  - Graceful degradation under load

## Architecture

```
Client → API Service → Redis Queue → RQ Workers → ML Inference
                         ↓
                   Job Status/Results
```

**Services:**
- **API Service**: FastAPI with Gunicorn workers (HTTP endpoints)
- **Worker Service**: RQ workers with GPU inference (transcription + sentiment)
- **Redis**: Message queue and result storage

## Quick Start

### Prerequisites

- Python 3.10+
- Redis server
- CUDA GPU (recommended for production)

### 1. Install Redis

**Windows (WSL recommended):**
```bash
curl -fsSL https://packages.redis.io/gpg | sudo gpg --dearmor -o /usr/share/keyrings/redis-archive-keyring.gpg
sudo apt-get install redis
redis-server
```

### 2. Setup API Service

```bash
cd api_service
cp .env.example .env
pip install -r requirements.txt
```

### 3. Setup Worker Service

```bash
cd worker_service
cp .env.example .env
pip install -r requirements.txt
```

### 4. Run Services

**Terminal 1 - Redis:**
```bash
redis-server
```

**Terminal 2 - Worker:**
```bash
cd worker_service
python worker.py
```

**Terminal 3 - API:**
```bash
cd api_service
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Usage

### API Documentation

Visit `http://localhost:8000/docs` for interactive API documentation.

### Transcribe Audio

```bash
curl -X POST "http://localhost:8000/api/v1/transcribe" \
  -F "audio_file=@audio.mp3" \
  -F "language=en"
```

Response:
```json
{
  "job_id": "123e4567-e89b-12d3-a456-426614174000",
  "status": "queued",
  "message": "Transcription job queued successfully"
}
```

### Get Job Status

```bash
curl "http://localhost:8000/api/v1/jobs/123e4567-e89b-12d3-a456-426614174000"
```

Response:
```json
{
  "job_id": "123e4567-e89b-12d3-a456-426614174000",
  "status": "completed",
  "result": {
    "text": "Hello world, this is a test transcription.",
    "language": "en",
    "duration": 5.2,
    "confidence": 0.95,
    "chunks": 1
  },
  "processing_time_ms": 1250.5
}
```

### Sentiment Analysis

```bash
curl -X POST "http://localhost:8000/api/v1/analyze-sentiment" \
  -H "Content-Type: application/json" \
  -d '{"text": "I love this product!"}'
```

## Production Deployment

### Using Gunicorn (API Service)

```bash
cd api_service
gunicorn app.main:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000
```

### Multiple RQ Workers

```bash
# Terminal 1 - Transcription worker
cd worker_service
python worker.py

# Terminal 2 - Another worker
cd worker_service
python worker.py
```

## Configuration

### API Service (.env)

```env
REDIS_HOST=localhost
REDIS_PORT=6379
MAX_QUEUE_SIZE=1000
MAX_FILE_SIZE_MB=100
ALLOWED_AUDIO_FORMATS=wav,mp3,flac,m4a,ogg
```

### Worker Service (.env)

```env
# Whisper
WHISPER_MODEL_SIZE=base
WHISPER_DEVICE=cuda
WHISPER_COMPUTE_TYPE=float16
WHISPER_BEAM_SIZE=1

# VAD
VAD_THRESHOLD=0.5

# Hallucination Filtering
NO_SPEECH_THRESHOLD=0.6
MIN_LOGPROB=-1.0
```

## Monitoring

**Prometheus Metrics:** `http://localhost:9090/metrics`

Key metrics:
- `transcription_requests_total` - Total transcription requests
- `transcription_duration_seconds` - Processing time
- `hallucination_segments_total` - Filtered segments
- `queue_depth` - Current queue depth

## Model Selection

| Model | GPU Memory | Latency | Use Case |
|-------|------------|---------|----------|
| tiny  | ~1GB       | Fast    | High throughput, short clips |
| **base** | ~1.5GB | **Medium** | **Production default** |
| small | ~2.5GB     | Slow    | Multi-accent, noisy audio |
| medium | ~5GB      | Slower  | High accuracy required |

## Supported Audio Formats

- WAV
- MP3
- FLAC
- M4A
- OGG

## License

MIT
