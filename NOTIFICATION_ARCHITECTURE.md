# Real-Time Job Notification System

## Architecture Overview

This document describes the real-time notification system that allows clients and the API to know when jobs complete.

## Flow Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                    CLIENT (Browser/App)                         │
│  POST /api/v1/transcribe → returns job_id                      │
│  GET /api/v1/jobs/{job_id}/stream (SSE connection)            │
└──────────────────────┬──────────────────────────────────────────┘
                       │
                       │ SSE stream
                       │
┌──────────────────────▼──────────────────────────────────────────┐
│                    API SERVICE                                   │
│                                                                   │
│  1. POST /transcribe:                                           │
│     - Save file                                                 │
│     - Create job_id                                             │
│     - Store metadata in Redis                                   │
│     - Enqueue job to Redis RQ                                   │
│     - Return job_id to client                                   │
│                                                                  │
│  2. GET /jobs/{job_id}/stream:                                  │
│     - Subscribe to job notifications                            │
│     - Stream SSE updates to client                              │
│                                                                  │
│  3. POST /jobs/{job_id}/callback (Webhook):                     │
│     - Receive completion from worker                            │
│     - Store result in Redis                                     │
│     - Notify all connected SSE clients                          │
└──────────────────────▲──────────────────────────────────────────┘
                       │
              Webhook (HTTP POST)
                       │
┌──────────────────────┴──────────────────────────────────────────┐
│                    WORKER SERVICE                                │
│                                                                   │
│  Process job:                                                   │
│  1. Pick job from Redis RQ queue                                │
│  2. Process (transcribe/analyze sentiment)                      │
│  3. Store result in Redis                                       │
│  4. POST to /jobs/{job_id}/callback                             │
│     - Webhook payload includes status & result                  │
│  5. API receives webhook, notifies SSE clients                  │
└──────────────────────┬──────────────────────────────────────────┘
                       │
                       │ Redis
                       │
┌──────────────────────▼──────────────────────────────────────────┐
│                    REDIS                                         │
│                                                                   │
│  Keys:                                                          │
│  - job:{job_id}:metadata   (status, timestamps, metadata)      │
│  - job:{job_id}:result     (final result/error)                │
│                                                                  │
│  All keys expire after 24 hours (configurable)                 │
└──────────────────────────────────────────────────────────────────┘
```

## Key Components

### 1. API Service

**Routes:**
- `POST /api/v1/transcribe` - Submit audio transcription job
- `POST /api/v1/analyze-sentiment` - Submit sentiment analysis job
- `GET /api/v1/jobs/{job_id}/stream` - SSE endpoint for real-time updates
- `POST /api/v1/jobs/{job_id}/callback` - Webhook receiver for worker completion

**Notification Flow:**
- Clients connect to `/jobs/{job_id}/stream`
- API creates an async queue for each client
- Worker sends webhook with completion status
- API receives webhook and publishes to all listening clients
- Clients receive SSE message and can process result

### 2. Worker Service

**Changes:**
- Imports `publish_job_completion()` function
- After job completes, calls webhook: `POST /api/v1/jobs/{job_id}/callback`
- Webhook includes:
  - `status`: "completed" or "failed"
  - `result`: Actual job result (transcription/sentiment)
  - `error`: Error message if failed
  - `completed_at`: ISO timestamp
  - `processing_time_ms`: Duration in milliseconds

**Modified Tasks:**
- `app/tasks/sentiment_tasks.py`
- `app/tasks/transcription_tasks.py`

### 3. Communication Protocol

**Server-Sent Events (SSE):**
```
GET /api/v1/jobs/{job_id}/stream

Response format:
data: {"status":"queued","job_id":"abc-123"}\n\n
data: {"status":"processing","job_id":"abc-123"}\n\n
data: {"status":"completed","job_id":"abc-123","result":{...}}\n\n
```

**Webhook (Worker → API):**
```
POST /api/v1/jobs/{job_id}/callback

{
    "status": "completed",
    "result": {
        "text": "Hello world",
        "language": "en",
        "duration": 2.5,
        "confidence": 0.95
    },
    "completed_at": "2026-02-24T12:34:56.789123",
    "processing_time_ms": 1234.5
}
```

## Advantages

1. **Real-time Updates**: Clients get instant notifications via SSE
2. **Persistent Connection**: No polling required
3. **Automatic Reconnection**: Built-in browser support
4. **Simple Protocol**: HTTP-based, works with all proxies/load balancers
5. **Stateless**: Each client maintains its own stream
6. **Resource Efficient**: One-way communication, lower overhead than WebSocket
7. **Fire-and-Forget**: Worker doesn't care who's listening, just posts webhook

## Configuration

**API Service** (`.env` or settings):
```
REDIS_HOST=localhost
REDIS_PORT=6379
RESULT_TTL=86400  # 24 hours
```

**Worker Service** (`.env` or settings):
```
REDIS_HOST=localhost
REDIS_PORT=6379
API_WEBHOOK_URL=http://api_service:8000/api/v1/jobs
RESULT_TTL=86400  # 24 hours
```

## Error Handling

**Worker Webhook Timeout**: If API is unavailable for 5 seconds, worker logs error but job is still stored in Redis. Client can still retrieve result via polling.

**Client Disconnection**: If SSE client disconnects before job completes, it can reconnect and:
- If job is done: receives result immediately
- If job is processing: waits for webhook notification

**Redis Expiration**: Results expire after `RESULT_TTL` seconds. Defaults to 24 hours.

## Usage Examples

See [NOTIFICATION_EXAMPLES.md](./NOTIFICATION_EXAMPLES.md) for JavaScript, Python, and cURL examples.

## Migration from Previous System

### Previous System (WebSocket + Redis Pub/Sub)
- Client connects WebSocket: `ws://api/jobs/{job_id}/listen`
- Worker publishes to Redis Pub/Sub: `job:{job_id}:notification`
- API reads from Pub/Sub and re-publishes to WebSocket
- Problem: Complex threading, requires persistent Redis Pub/Sub

### New System (SSE + Webhooks)
- Client connects SSE: `GET api/jobs/{job_id}/stream`
- Worker sends HTTP POST webhook to API
- API receives webhook and notifies SSE clients
- Simpler: event-driven, no Pub/Sub overhead

