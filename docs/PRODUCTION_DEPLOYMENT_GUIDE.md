# Production Deployment Guide
## Restaurant & Hotel Management System

---

## 1. Architecture Overview

```
                         ┌─────────────────────┐
                         │   Load Balancer /    │
                         │   Reverse Proxy       │
                         │   (Nginx / Traefik)   │
                         └──────────┬───────────┘
                                    │
              ┌─────────────────────┼─────────────────────┐
              │                     │                     │
      ┌───────▼───────┐    ┌────────▼────────┐   ┌────────▼────────┐
      │ FastAPI App   │    │ FastAPI App      │   │ FastAPI App      │
      │ (Gunicorn +   │    │ (Gunicorn +      │   │ (Gunicorn +      │
      │ Uvicorn x4)   │    │ Uvicorn x4)      │   │ Uvicorn x4)      │
      └───────┬───────┘    └────────┬────────┘   └────────┬────────┘
              │                     │                     │
              └─────────────────────┼─────────────────────┘
                                    │
                  ┌─────────────────┼─────────────────┐
                  │                 │                 │
          ┌───────▼──────┐  ┌───────▼──────┐  ┌───────▼──────┐
          │  PostgreSQL  │  │    Redis      │  │  Object       │
          │  (Primary +  │  │ (WS pub/sub  │  │  Storage       │
          │   Replica)   │  │  + sessions) │  │  (S3/MinIO)    │
          └──────────────┘  └──────────────┘  └────────────────┘
```

WebSocket connections require **sticky sessions** or a shared pub/sub backend (Redis) so events broadcast from one app instance reach clients connected to another instance.

---

## 2. Pre-Deployment Checklist

- [ ] `SECRET_KEY` set to a cryptographically random 64+ character string (never reuse the dev value)
- [ ] `DEBUG=False` — disables `/api/docs`, `/api/redoc`, verbose error bodies
- [ ] `DATABASE_URL` points to managed/production Postgres with SSL (`sslmode=require`)
- [ ] CORS `CORS_ORIGINS` restricted to your actual app domains (not `*`)
- [ ] HTTPS enforced everywhere (`HTTPSRedirectMiddleware` active)
- [ ] Rate limiting enabled (`RATE_LIMIT_ENABLED=True`)
- [ ] Database backups scheduled (see §6)
- [ ] Structured logging shipped to a log aggregator (e.g. Loki, CloudWatch)
- [ ] Health check endpoint (`/api/health`) wired into your orchestrator's liveness probe
- [ ] Audit log retention policy configured (`AUDIT_LOG_RETENTION_DAYS`)
- [ ] Flutter app builds point to the production `baseUrl` / `wsUrl`, not `localhost`

---

## 3. Backend Deployment (Docker + Gunicorn)

### 3.1 Production Dockerfile additions

Replace the dev `CMD` with a Gunicorn + Uvicorn worker setup:

```dockerfile
CMD ["gunicorn", "main:app", \
     "--workers", "4", \
     "--worker-class", "uvicorn.workers.UvicornWorker", \
     "--bind", "0.0.0.0:8000", \
     "--timeout", "60", \
     "--access-logfile", "-", \
     "--error-logfile", "-"]
```

Worker count rule of thumb: `(2 x CPU_CORES) + 1`.

### 3.2 Environment variables (production `.env`)

```env
DEBUG=False
SECRET_KEY=<64-char-random-string>
DATABASE_URL=postgresql://user:pass@prod-db-host:5432/restaurant_management?sslmode=require
REDIS_URL=redis://prod-redis-host:6379/0
CORS_ORIGINS=["https://app.yourrestaurant.com"]
RATE_LIMIT_ENABLED=True
LOG_LEVEL=WARNING
```

### 3.3 Running behind Nginx (TLS termination)

```nginx
server {
    listen 443 ssl http2;
    server_name api.yourrestaurant.com;

    ssl_certificate     /etc/letsencrypt/live/api.yourrestaurant.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/api.yourrestaurant.com/privkey.pem;

    location / {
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
        proxy_read_timeout 86400s;   # keep long-lived WS connections alive
    }
}
```

Use Certbot or your cloud provider's managed certificates for TLS.

---

## 4. Database (PostgreSQL) in Production

- Use a managed service (RDS, Cloud SQL, Azure Database for PostgreSQL) where possible.
- Enable automated daily backups with point-in-time recovery.
- Apply the schema via Alembic migrations rather than re-running `database_schema.sql` directly once live:

```bash
alembic upgrade head
```

- Set up a read replica if reporting queries (sales reports, audit log search) start impacting write latency.
- Monitor `pg_stat_activity` for long-running queries; the `daily_sales` and `most_ordered_items` views should be indexed-backed and fast, but consider materializing them for high-volume branches.

---

## 5. WebSocket Scaling

The in-memory `ConnectionManager` shown in this codebase works for a **single backend instance**. For multi-instance production deployments:

1. Replace the in-process broadcast calls with Redis Pub/Sub:
   - Each instance subscribes to a shared channel (e.g. `rms:events`).
   - `broadcast_*` methods publish to Redis instead of iterating local connections only.
   - Each instance still owns its local WebSocket connections and forwards matching messages to them.
2. Alternatively, use a managed real-time service (e.g. Ably, Pusher) as a drop-in replacement if operational simplicity matters more than self-hosting.

---

## 6. Backups & Disaster Recovery

| Asset | Backup Method | Frequency |
|---|---|---|
| PostgreSQL | `pg_dump` to object storage, or managed snapshot | Daily + before migrations |
| Uploaded images/menus | S3/MinIO versioning | Continuous |
| Audit logs | Retained in DB per `AUDIT_LOG_RETENTION_DAYS`, archived to cold storage beyond that | Monthly archive job |

Test restore procedures quarterly — an untested backup is not a backup.

---

## 7. Monitoring & Alerting

- **Health checks**: `/api/health` for liveness, a DB-touching `/api/health/ready` for readiness (add this before go-live).
- **Metrics**: expose request latency/error rate (e.g. via `prometheus-fastapi-instrumentator`).
- **Alerts to wire up**:
  - Low-stock alert volume spike (could indicate a supply chain issue, not just a UI alert)
  - WebSocket connection count dropping to zero during business hours
  - 5xx error rate above threshold
  - Database connection pool exhaustion

---

## 8. Flutter App Release

### Android
```bash
flutter build appbundle --release \
  --dart-define=API_BASE_URL=https://api.yourrestaurant.com/api/v1 \
  --dart-define=WS_URL=wss://api.yourrestaurant.com/ws/connect
```
Upload the `.aab` to Google Play Console (internal testing track first).

### iOS
```bash
flutter build ipa --release \
  --dart-define=API_BASE_URL=https://api.yourrestaurant.com/api/v1 \
  --dart-define=WS_URL=wss://api.yourrestaurant.com/ws/connect
```
Upload via Xcode/Transporter to App Store Connect (TestFlight first).

### Tablet kiosk (Web build)
```bash
flutter build web --release
docker build -t rms-tablet-app ./flutter
docker run -p 80:80 rms-tablet-app
```

---

## 9. Security Hardening Notes

- Rotate `SECRET_KEY` on a schedule; this invalidates all outstanding JWTs, so plan for a coordinated re-login window.
- Enforce password complexity and consider adding MFA for `super_admin` accounts specifically, since they bypass all permission checks.
- Audit log entries should be **append-only** at the database level (revoke `UPDATE`/`DELETE` grants on `audit_logs` for the app's DB role) to preserve forensic integrity.
- Review `CORS_ORIGINS`, `TrustedHostMiddleware` allowed hosts, and rate limits before each major release.

---

## 10. Rollback Plan

1. Keep the previous Docker image tag available (`rms-backend:vN-1`).
2. Database migrations should be written to be backward-compatible for at least one release (additive columns, not destructive renames) so a rollback to the previous app version doesn't break on the new schema.
3. If a deploy introduces a WebSocket protocol change, version the event payloads (`"v": 2`) so older connected clients degrade gracefully instead of crashing.
