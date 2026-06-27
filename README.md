# PesaFlow 💳

A production-grade mobile money wallet API for the Kenyan market. Users can hold a digital balance, deposit via M-Pesa STK Push, withdraw to M-Pesa, and transfer funds to other PesaFlow users — all through a secure, auditable REST API.

## Architecture Overview

```
                    ┌─────────────┐
                    │   Frontend   │
                    │  React + Vite│
                    │  Antd + TW   │
                    └──────┬──────┘
                           │ HTTP/JSON
                    ┌──────▼──────┐
                    │  Backend    │
                    │  Django 5   │
                    │  DRF + JWT  │
                    └──┬───┬───┬──┘
                       │   │   │
              ┌────────┘   │   └────────┐
              ▼            ▼            ▼
        ┌──────────┐ ┌──────────┐ ┌──────────┐
        │PostgreSQL│ │  Redis   │ │  Celery  │
        │   16     │ │   7      │ │ Worker   │
        └──────────┘ └──────────┘ └──────────┘
                                         │
                                   ┌─────▼─────┐
                                   │ Celery    │
                                   │ Beat      │
                                   └───────────┘
```

## System Actors

| Actor | Role |
|---|---|
| **End User** | Registers, deposits via M-Pesa, transfers, withdraws, views history |
| **M-Pesa / Daraja** | STK Push prompts, B2C payouts, async callbacks, daily statements |
| **PesaFlow Backend** | Auth, ledger, Celery jobs, reconciliation, logging |
| **pgAdmin** | PostgreSQL admin UI at `localhost:5050` |

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, Django 5.2, Django REST Framework 3.15 |
| Database | PostgreSQL 16 (via Docker) / SQLite (local dev) |
| Auth | JWT (SimpleJWT) with refresh rotation + Redis token blacklist |
| Queue | Celery 5.4 + Redis 7 |
| Frontend | React 19, Vite 8, Ant Design 6, TailwindCSS 4 |
| Mobile Money | Safaricom Daraja v2 API (STK Push / B2C) |
| Observability | Sentry, structured JSON logging, AuditLog |
| Deployment | Docker, Docker Compose, DigitalOcean-ready |

## Project Structure

```
pesaflow/
├── README.md
├── docker-compose.yml          # All services (6 containers)
├── ngrok.yml                   # M-Pesa callback tunneling
│
├── backend/
│   ├── Dockerfile              # Multi-stage build (dev + prod)
│   ├── entrypoint.sh           # DB wait, migrations, superuser
│   ├── requirements.txt        # Python dependencies
│   ├── manage.py               # Django manage.py (path-fixed)
│   │
│   ├── core/                   # Django project root
│   │   ├── settings.py         # All configuration
│   │   ├── urls.py             # Route wiring (api/v1/)
│   │   ├── celery.py           # Celery app
│   │   └── wsgi.py / asgi.py   # Deployment entrypoints
│   │
│   ├── common/                 # Shared utilities (no models)
│   │   ├── exceptions.py       # InsufficientBalance, DuplicateTransaction, etc.
│   │   └── drf_exception_handler.py  # Consistent JSON error shape
│   │
│   ├── authentication/         # User registration & auth
│   │   ├── models.py           # Custom User (phone_number, brute-force)
│   │   ├── services.py         # register, login with lockout, JWT
│   │   ├── views.py            # POST /auth/register, /auth/token, /auth/token/refresh
│   │   └── urls.py
│   │
│   ├── wallet/                 # Double-entry accounting
│   │   ├── models.py           # Wallet + LedgerEntry (balance = SUM credits - SUM debits)
│   │   ├── services.py         # transfer() with SELECT FOR UPDATE + deadlock prevention
│   │   ├── signals.py          # Auto-create wallet on user registration
│   │   ├── views.py            # GET /wallet/balance, POST /wallet/transfer
│   │   └── urls.py
│   │
│   ├── payments/               # M-Pesa Daraja integration
│   │   ├── models.py           # Transaction (PENDING → CONFIRMED/FAILED, HELD)
│   │   ├── services.py         # deposit, withdraw, callbacks, hold pattern
│   │   ├── tasks.py            # resolve_pending_transactions (Celery)
│   │   ├── daraja/
│   │   │   └── client.py       # Daraja v2 API wrapper (auth, STK Push, B2C, status)
│   │   ├── views.py            # 5 endpoints (deposit, withdraw, callback, result, timeout)
│   │   └── urls.py
│   │
│   ├── audit/                  # Immutable audit trail
│   │   ├── models.py           # AuditLog (GenericForeignKey, append-only)
│   │   ├── signals.py          # Auto-log every change to Wallet/LedgerEntry/Transaction
│   │   ├── middleware.py       # Structured JSON logging per request
│   │   ├── migrations/
│   │   │   └── 0002_auditlog_append_only_trigger.py  # PostgreSQL trigger
│   │   └── admin.py            # Read-only admin
│   │
│   └── reconciliation/         # Nightly ledger checks
│       ├── models.py           # ReconciliationReport
│       ├── tasks.py            # reconcile_ledger (Celery Beat)
│       └── admin.py            # Read-only admin
│
└── frontend/                   # React SPA
    ├── src/
    │   ├── services/api.js     # Axios client + JWT auto-refresh
    │   ├── context/AuthContext.jsx  # Auth state (login, register, logout)
    │   ├── pages/
    │   │   ├── Login.jsx       # Sign in with phone + password
    │   │   ├── Register.jsx    # Create account
    │   │   └── Dashboard.jsx   # Balance, deposit/withdraw/transfer
    │   └── App.jsx             # Router (protected/public routes)
    └── package.json
```

## Non-negotiable Constraints

- **Idempotency** — Every payment endpoint is safe to retry via `X-Idempotency-Key`
- **Atomicity** — No transaction partially completes. SELECT FOR UPDATE with deterministic wallet ordering
- **Balance derived from ledger** — Never stored. `SUM(credits) - SUM(debits)`. A bug can't create or destroy money
- **No negative balances** — DB-level CHECK constraint on `LedgerEntry.amount >= 0`
- **Append-only audit** — PostgreSQL trigger prevents UPDATE/DELETE on audit_log table
- **Timeout recovery** — Celery resolves PENDING transactions within 5 minutes via Daraja polling

## API Endpoints

### Authentication
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/api/v1/auth/register` | ❌ | Register with phone + password |
| POST | `/api/v1/auth/token` | ❌ | Login, get JWT pair |
| POST | `/api/v1/auth/token/refresh` | ❌ | Refresh access token |

### Wallet
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| GET | `/api/v1/wallet/balance` | ✅ | Get derived balance |
| POST | `/api/v1/wallet/transfer` | ✅ | Send to another user |

### Payments
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| POST | `/api/v1/payments/deposit` | ✅ | Initiate STK Push |
| POST | `/api/v1/payments/withdraw` | ✅ | Initiate B2C withdrawal |
| POST | `/api/v1/payments/mpesa/callback` | ❌ | M-Pesa STK callback |
| POST | `/api/v1/payments/mpesa/result` | ❌ | M-Pesa B2C result |
| POST | `/api/v1/payments/mpesa/timeout` | ❌ | M-Pesa B2C timeout |

## Getting Started

### Prerequisites
- Docker & Docker Compose
- ngrok (for M-Pesa callbacks)
- Daraja sandbox credentials from [Safaricom Developer Portal](https://developer.safaricom.co.ke/)

### 1. Clone & Configure
```bash
git clone <repo-url> pesaflow
cd pesaflow

# Copy environment config
cp backend/.env.example backend/.env

# Edit backend/.env with your Daraja sandbox credentials:
# MPESA_CONSUMER_KEY, MPESA_CONSUMER_SECRET, MPESA_PASSKEY
```

### 2. Start with Docker
```bash
docker compose up --build -d
```

This starts 7 services:
| Service | Port | Description |
|---|---|---|
| backend | 8000 | Django API server |
| frontend | 5173 | Vite React dev server |
| db | 5432 | PostgreSQL 16 |
| redis | 6379 | Celery broker + cache |
| worker | — | Celery worker |
| beat | — | Celery Beat scheduler |
| pgadmin | 5050 | PostgreSQL admin UI |

### 3. Apply Migrations
```bash
docker compose exec backend python manage.py migrate
```

### 4. M-Pesa Callback Tunneling
```bash
# Option A: Quick tunnel
ngrok http 8000

# Option B: Multi-tunnel (backend + frontend)
ngrok start --config ngrok.yml pesaflow-backend pesaflow-frontend
```

Update `MPESA_CALLBACK_BASE_URL` in `.env` to your ngrok URL, then:
```bash
docker compose restart backend
```

### 5. Access the App
| Service | URL |
|---|---|
| Frontend | http://localhost:5173 |
| API | http://localhost:8000 |
| Admin | http://localhost:8000/admin/ |
| pgAdmin | http://localhost:5050 (admin@pesaflow.io / admin123) |

### 6. Default Superuser
Created automatically on first start:
- Phone: `254700000000`
- Password: `admin123`

## Testing the M-Pesa Integration

### Deposit (STK Push)
```bash
# Get auth token
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/token \
  -H "Content-Type: application/json" \
  -d '{"phone_number": "254700000000", "password": "admin123"}' \
  | python3 -c 'import sys,json; print(json.load(sys.stdin)["access"])')

# Initiate deposit (sends STK Push to phone)
curl -X POST http://localhost:8000/api/v1/payments/deposit \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"amount": 10}'
```

### Wallet Transfer
```bash
curl -X POST http://localhost:8000/api/v1/wallet/transfer \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"recipient": "254712345678", "amount": 50}'
```

## Key Design Decisions

### Why `services.py` in every app?
Views handle HTTP in/out only. All business logic lives in services. This means `transfer()` or `initiate_deposit()` can be called from a Celery task, management command, or test without going through a view.

### Why `payments/daraja/` is a sub-package?
Clean boundary. If Safaricom changes their API, only `client.py` needs to change. Nothing else knows how Daraja works internally.

### Why `common/` is not a Django app?
No models or migrations — just shared code. Prevents circular imports and keeps apps reusable.

### Why no stored balance?
Double-entry accounting: `balance = SUM(credits) - SUM(debits)`. If a bug partially completes a transaction, the balance is still correct. Matches how real banks work.

## Observability

### Logging
Every API request emits a structured JSON log line:
```json
{
  "request_id": "a1b2c3d4",
  "method": "POST",
  "path": "/api/v1/payments/deposit",
  "status_code": 200,
  "latency_ms": 1234,
  "user_id": "user-uuid"
}
```

### Audit Trail
Every state change on Wallet, LedgerEntry, and Transaction appends to the immutable `audit_auditlog` table. A PostgreSQL trigger at the DB level prevents any UPDATE or DELETE.

### Error Tracking (Sentry)
Configure `SENTRY_DSN` in `.env` to enable Sentry integration with full request context.

## Deployment (DigitalOcean)

1. Push to GitHub
2. Set up a DigitalOcean App Platform or Droplet
3. Configure environment variables in the dashboard
4. Set `DEBUG=False` and a strong `SECRET_KEY`
5. Set up a managed PostgreSQL database
6. Configure Sentry for error tracking

```bash
# Production build
docker compose -f docker-compose.yml build backend
docker tag pesaflow-backend:latest registry.digitalocean.com/your-registry/pesaflow-backend
docker push registry.digitalocean.com/your-registry/pesaflow-backend
```

## License

MIT