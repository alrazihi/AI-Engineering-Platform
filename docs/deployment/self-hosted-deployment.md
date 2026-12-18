# Self-Hosted Deployment

## Overview

Sowft Coder deploys on a single Linux server using Docker Compose. It can run alongside existing applications without interference.

## Prerequisites

- **Docker Engine** 24+ (or Podman)
- **Docker Compose** v2 (or Podman Compose)
- **PostgreSQL** 14+ (optional; can use Docker-provided)
- **Nginx** 1.18+ or Caddy (reverse proxy)
- **Python 3.11+** for backend builds
- **Node.js** 18+ for frontend builds

## Quick Start

### Using Docker Compose

```bash
git clone <repository-url> sowft-coder
cd sowft-coder
docker compose up -d
```

### Configuration

Create a `.env` file:

```bash
# Backend
SECRET_KEY=change-me-generate-32-random-characters
ENCRYPTION_KEY=change-me-generate-32-random-characters
DATABASE_URL=postgresql+asyncpg://postgres:postgres@postgres:5432/ai_platform

# Frontend
VITE_API_URL=http://localhost:8000/api/v1
VITE_WS_URL=ws://localhost:8000/api/v1
```

### Initialize Database

```bash
docker compose exec backend alembic upgrade head
```

## Production Topology

```
Internet
    │
    ▼
┌─────────────┐
│  Nginx/Caddy│  (TLS termination, reverse proxy)
│  :443       │
└──────┬──────┘
       │
       ▼
┌─────────────┐  ┌─────────────┐  ┌─────────────┐
│  Frontend   │  │   Backend   │  │  Worker(s)  │
│  (Static)   │  │   (FastAPI) │  │  (Agent/    │
│             │  │             │  │   Executor) │◄──── isolated Docker
└─────────────┘  └─────────────┘  └─────────────┘
       │             │             │
       ▼             ▼             ▼
┌─────────────┐ ┌─────────────┐ ┌─────────────┐
│ PostgreSQL  │ │   Redis    │ │  MinIO      │
└─────────────┘ └─────────────┘ └─────────────┘
```

## Services

| Service | Image | Purpose | Port |
|---------|-------|---------|------|
| frontend | node:20-alpine | React+Vite static build | 3000 |
| backend | python:3.12-slim | FastAPI API | 8000 |
| postgres | postgres:16-alpine | Primary database | 5432 (internal) |
| redis | redis:7-alpine | Queue + pub/sub | 6379 (internal) |
| minio | minio/minio | S3-compatible storage | 9000 (internal) |

## Security Configuration

### Environment

All services communicate over a private Docker network. Only the reverse proxy exposes ports.

### Secrets Management

Use environment variables or a secrets manager. Never commit secrets.

### Docker Compose Security

```yaml
# Example hardening settings
services:
  backend:
    security_opt:
      - no-new-privileges
    cap_drop:
      - ALL
    cap_add:
      - NET_BIND_SERVICE
```

### Nginx Configuration (example)

```nginx
server {
    listen 443 ssl;
    server_name sowft.example.com;

    ssl_certificate /etc/letsencrypt/live/sowft.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/sowft.example.com/privkey.pem;

    location / {
        proxy_pass http://frontend:3000;
        proxy_set_header Host $host;
    }

    location /api/ {
        proxy_pass http://backend:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /ws/ {
        proxy_pass http://backend:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
    }
}
```

## Backups and Disaster Recovery

### Automated Backups

```bash
# Daily PostgreSQL backup via docker exec
docker exec ai-platform-postgres pg_dump -U postgres -d ai_platform > /backups/ai_platform_$(date +%F).sql
```

### Recovery Procedure

1. Stop backend, frontend, workers
2. Restore database volume from backup:
   ```bash
   docker run --rm -v sowft_postgres_data:/var/lib/postgresql/data \
     -v /backups/ai_platform_backup.sql:/backup.sql \
     postgres:16-alpine \
     sh -c "rm -rf /var/lib/postgresql/data/* && \
            docker-entrypoint.sh postgres -c 'with (format(\"%s\", stdin)) as f ... "
   ```
3. Restart services

## Monitoring

- **Health Checks**: Each service has healthcheck in compose
- **Backend**: `/health` endpoint (DB check)
- **Logs**: `docker compose logs -f <service>`
- **Resource Limits**: Container resource limits configured (see execution hardening)
- **Process Management**: Restart policies (`unless-stopped`)

## Local Development

```bash
# Start only infrastructure
docker compose up -d postgres redis

# Run backend with uvicorn
cd backend
uvicorn app.main:app --reload

# Run frontend
cd frontend
npm run dev
```

## Troubleshooting

| Symptom | Solution |
|---------|----------|
| Backend can't connect to DB | Check DATABASE_URL, wait for postgres healthy |
| Frontend can't reach API | Check VITE_API_URL, CORS settings |
| Migration fails | Check alembic env, run with --sql to see SQL |
| WebSocket fails | Check nginx proxy headers (Upgrade, Connection) |