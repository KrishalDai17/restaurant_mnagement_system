# Installation & Setup Guide
## Restaurant & Hotel Management System

This guide gets the full stack — PostgreSQL, FastAPI backend, and Flutter frontend — running locally for development.

---

## 1. Prerequisites

| Tool | Minimum Version | Notes |
|---|---|---|
| Docker & Docker Compose | 24.x / v2 | Easiest path — runs Postgres, Redis, backend together |
| Python | 3.11+ | Only needed if running backend outside Docker |
| Flutter SDK | 3.16+ | For building/running the mobile & tablet app |
| PostgreSQL | 15+ | Only needed if running DB outside Docker |
| Node.js | Not required | — |

---

## 2. Quick Start (Docker — Recommended)

```bash
# 1. Clone / unzip the project
cd restaurant_management_system

# 2. Copy environment template
cp .env.example .env
# Edit .env and set SECRET_KEY to a long random string in production

# 3. Start Postgres, Redis, backend, pgAdmin, Adminer
docker compose up -d --build

# 4. Confirm backend is healthy
curl http://localhost:8000/api/health

# 5. Load seed/demo data (creates demo users, menu, tables, etc.)
docker exec -i rms_postgres psql -U rms_user -d restaurant_management < seed_data.sql
```

Services now available:
| Service | URL |
|---|---|
| FastAPI Swagger Docs | http://localhost:8000/api/docs |
| Backend API | http://localhost:8000/api/v1 |
| WebSocket endpoint | ws://localhost:8000/ws/connect |
| pgAdmin | http://localhost:5050 (admin@example.com / admin) |
| Adminer | http://localhost:8080 |

Demo login (after seeding):
| Role | Username | Password |
|---|---|---|
| Super Admin | `admin` | `Password123!` |
| Manager | `manager1` | `Password123!` |
| Waiter | `waiter1` | `Password123!` |
| Kitchen | `chef1` | `Password123!` |
| Cashier | `cashier1` | `Password123!` |

---

## 3. Manual Backend Setup (without Docker)

```bash
cd backend

python3.11 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt

# Start a local Postgres instance, then:
createdb restaurant_management
psql restaurant_management < ../database_schema.sql
psql restaurant_management < ../seed_data.sql

# Set environment variables (or use a .env file)
export DATABASE_URL="postgresql://rms_user:rms_password@localhost:5432/restaurant_management"
export SECRET_KEY="dev-secret-key-change-in-production"
export DEBUG="True"

uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

---

## 4. Flutter App Setup

```bash
cd flutter

flutter pub get

# Generate freezed/json_serializable model code
flutter pub run build_runner build --delete-conflicting-outputs

# Point the app at your backend (defaults to localhost:8000)
# Edit lib/config/constants.dart -> baseUrl / wsUrl if needed

# Run on a connected device/emulator
flutter run

# Or build for a specific target:
flutter build apk --release            # Android
flutter build ios --release            # iOS (requires macOS + Xcode)
flutter build web --release            # Web/tablet kiosk mode
```

> **Note on `localhost` from a mobile emulator:** Android emulators must use `http://10.0.2.2:8000` instead of `localhost` to reach your host machine. iOS simulators can use `localhost` directly. Physical devices need your machine's LAN IP.

---

## 5. Running Tests

```bash
cd backend
pip install -r requirements.txt   # includes pytest, pytest-asyncio, httpx

pytest -v                          # run all tests
pytest --cov=. --cov-report=html   # with coverage report
pytest tests/test_auth.py -v       # run a single file
```

---

## 6. Verifying WebSocket Connectivity

After logging in via `/api/v1/auth/login` and obtaining an `access_token`:

```bash
# Using websocat (or any WS client)
websocat "ws://localhost:8000/ws/connect?token=<ACCESS_TOKEN>"
```

You should receive a `connected` event immediately. Creating an order from another session (e.g. the waiter app) should push a `new_order` event to any connected kitchen/cashier/admin sessions in real time.

---

## 7. Common Issues

| Symptom | Fix |
|---|---|
| `password authentication failed for user "rms_user"` | Ensure `.env` `DATABASE_URL` matches `docker-compose.yml` credentials |
| Flutter app can't reach backend from emulator | Use `10.0.2.2` (Android) instead of `localhost` |
| WebSocket closes immediately with code 4001 | Access token expired or invalid — re-login to get a fresh token |
| `ModuleNotFoundError` on backend start | Activate the virtualenv and re-run `pip install -r requirements.txt` |
| Build runner fails on Flutter models | Run `flutter pub run build_runner build --delete-conflicting-outputs` again after any model field changes |

---

## 8. Next Steps

- Review `PRODUCTION_DEPLOYMENT_GUIDE.md` before going live.
- Review `database_schema.sql` for the full ER design.
- Review `API_DOCUMENTATION.md` (or `/api/docs` Swagger UI) for endpoint details.
