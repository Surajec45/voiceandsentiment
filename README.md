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
  - Async job queue with Celery + Redis
  - PostgreSQL for persistent job/user storage
  - Server-Sent Events (SSE) for real-time batched client updates
  - Separate API and Worker services
  - One model instance per GPU
  - Graceful degradation under load

## Architecture

```
Client (React/Vite) → API Service (FastAPI) → Celery Queue (Redis) → ML Worker
           ↑                                                               ↓
           └────────────── SSE Stream (Batched Updates) ──────── Webhook Callback
```

**Services:**
- **API Service**: FastAPI with user authentication and event streaming
- **Worker Service**: Celery workers with GPU inference (transcription + sentiment)
- **Redis**: Message broker and Celery result backend
- **PostgreSQL**: Relational database for user accounts and historical job data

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

### 2. Setup Services using Docker (Recommended)

The easiest way to run the entire stack (API, UI, Celery Workers, Postgres, Redis) is using Docker Compose:

```bash
docker-compose up --build
```
This will start:
- **Frontend UI**: `http://localhost:5173`
- **FastAPI Backend**: `http://localhost:8000`
- **Postgres/Redis/Workers** in the background.

### 3. Manual Setup (Local Development)

**Terminal 1 - Redis & Postgres:**
(Ensure generic instances are running locally or use docker subset)

**Terminal 2 - Celery Worker:**
```bash
cd worker_service
celery -A app.celery_app worker --loglevel=info -P solo
```

**Terminal 3 - FastAPI:**
```bash
cd api_service
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 4 - Frontend Development:**
```bash
cd frontend
npm install
npm run dev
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

### Multiple Celery Workers

```bash
cd worker_service
# Start a worker with 4 concurrent processes
celery -A app.celery_app worker --concurrency=4 --loglevel=info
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
