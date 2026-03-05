# 🐳 Docker Setup Guide - Voice & Sentiment Analysis Platform

Complete guide for running the ML platform using Docker.

## Prerequisites

- **Docker Desktop** (Windows/Mac) or **Docker Engine** (Linux)
- **Docker Compose** v2.0+
- At least **8GB RAM** available for Docker
- **10GB free disk space** for images and models

## Quick Start

### 1. Clone and Navigate
```bash
cd c:\Users\suraj yadav\voiceandsentiment
```

### 2. Build and Start All Services
```bash
docker-compose up --build
```

This will:
- ✅ Pull Redis image
- ✅ Build API service image
- ✅ Build Worker service image (includes PyTorch, Whisper, FFmpeg)
- ✅ Download ML models on first run
- ✅ Start all services

**First run**: ~5-10 minutes (downloading models)  
**Subsequent runs**: <30 seconds

### 3. Verify Services

Check all services are running:
```bash
docker-compose ps
```

Expected output:
```
NAME                      STATUS    PORTS
voicesentiment-api        Up        0.0.0.0:8000->8000/tcp
voicesentiment-redis      Up        0.0.0.0:6379->6379/tcp
voicesentiment-worker-1   Up
```

### 4. Test the API

```bash
# Health check
curl http://localhost:8000/health

# API documentation
# Open in browser: http://localhost:8000/docs
```

## Common Commands

### Start Services (Detached Mode)
```bash
docker-compose up -d
```

### View Logs
```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f api
docker-compose logs -f worker
docker-compose logs -f redis
```

### Stop Services
```bash
docker-compose down
```

### Stop and Remove All Data (including volumes)
```bash
docker-compose down -v
```

### Rebuild After Code Changes
```bash
docker-compose up --build
```

### Scale Workers
```bash
# Run 3 worker instances for parallel processing
docker-compose up --scale worker=3 -d
```

## Development Workflow

The docker-compose.yml is configured for **hot-reload** in development:
- Code changes in `api_service/` are immediately reflected
- Code changes in `worker_service/` are immediately reflected
- No rebuild needed for Python code changes

### Making Changes

1. Edit your code in `api_service/` or `worker_service/`
2. Save the file
3. Service automatically detects changes and reloads

### Adding New Dependencies

If you add new Python packages:

1. Update `requirements.txt`
2. Rebuild the service:
   ```bash
   docker-compose up --build api     # for API changes
   docker-compose up --build worker  # for worker changes
   ```

## Environment Variables

### For Development (Default)
Environment variables are set in `docker-compose.yml`

### For Production
Create `.env` files:

**api_service/.env**
```bash
REDIS_HOST=redis
REDIS_PORT=6379
LOG_LEVEL=WARNING
```

**worker_service/.env**
```bash
REDIS_HOST=redis
WHISPER_MODEL_SIZE=small  # or medium, large-v2
WHISPER_DEVICE=cpu        # or cuda if GPU available
```

## Troubleshooting

### Port Already in Use
If port 8000 or 6379 is already in use:

**Option 1**: Stop conflicting services
```bash
# Stop local Redis if running
# Stop other apps using port 8000
```

**Option 2**: Change ports in `docker-compose.yml`
```yaml
api:
  ports:
    - "8080:8000"  # Use 8080 externally instead
```

### Worker Not Processing Jobs

1. Check worker logs:
   ```bash
   docker-compose logs -f worker
   ```

2. Verify Redis connection:
   ```bash
   docker-compose exec api python -c "from app.queue.redis_client import get_redis; print(get_redis().ping())"
   ```

3. Check queue status:
   ```bash
   docker-compose exec redis redis-cli
   > KEYS *
   > LLEN rq:queue:default
   ```

### Model Download Failures

If models fail to download:

1. Check internet connection
2. Increase timeout in worker startup
3. Pre-download models:
   ```bash
   docker-compose run worker python -c "from faster_whisper import WhisperModel; WhisperModel('base')"
   ```

### Out of Memory

Adjust resource limits in `docker-compose.yml`:

```yaml
worker:
  deploy:
    resources:
      limits:
        memory: 6G  # Increase if needed
```

## Production Deployment

For production, create a `docker-compose.prod.yml`:

1. Remove volume mounts (no hot-reload)
2. Use environment files
3. Add restart policies
4. Configure proper logging
5. Use specific image tags

Example:
```yaml
services:
  worker:
    restart: always
    volumes:
      - upload_data:/app/uploads
      - model_cache:/app/.cache
    # Remove code volume mounts
```

## GPU Support (Optional)

To enable GPU acceleration for faster inference:

1. Install [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html)

2. Update `docker-compose.yml`:
   ```yaml
   worker:
     environment:
       - WHISPER_DEVICE=cuda
       - WHISPER_COMPUTE_TYPE=float16
     deploy:
       resources:
         reservations:
           devices:
             - driver: nvidia
               count: 1
               capabilities: [gpu]
   ```

3. Rebuild and restart:
   ```bash
   docker-compose up --build -d
   ```

## Monitoring

### Check Service Health
```bash
# API health
curl http://localhost:8000/health

# Redis ping
docker-compose exec redis redis-cli ping
```

### View Resource Usage
```bash
docker stats
```

### Access Container Shell
```bash
# API service
docker-compose exec api bash

# Worker service
docker-compose exec worker bash

# Redis CLI
docker-compose exec redis redis-cli
```

## Data Persistence

Docker volumes are used for:
- **redis_data**: Redis database persistence
- **upload_data**: Shared audio files between API and workers
- **model_cache**: Downloaded ML models (avoids re-downloading)

To backup:
```bash
docker run --rm -v voiceandsentiment_model_cache:/data -v $(pwd):/backup alpine tar czf /backup/models-backup.tar.gz /data
```

## Next Steps

1. ✅ Services running? → Upload an audio file via API
2. ✅ Need faster processing? → Scale workers or add GPU
3. ✅ Ready for production? → Create production compose file
4. ✅ Want monitoring? → Add Prometheus/Grafana containers

## Support

For issues:
1. Check logs: `docker-compose logs -f`
2. Verify all services healthy: `docker-compose ps`
3. Check resource usage: `docker stats`
