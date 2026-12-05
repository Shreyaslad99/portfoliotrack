# PortfolioTrack

[![PortfolioTrack CI](https://github.com/Shreyaslad99/folio/actions/workflows/ci.yml/badge.svg)](https://github.com/Shreyaslad99/folio/actions/workflows/ci.yml)
![Coverage](https://img.shields.io/badge/coverage-95%25%2B-brightgreen)
![Python](https://img.shields.io/badge/python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688)
![React](https://img.shields.io/badge/React-18%20%2B%20Vite-61dafb)

A full-stack, microservices-based **Wealth & Portfolio Management** web application. Clients can register and sign in with JWT authentication, create investment portfolios, record buy/sell transactions with domain validation, and monitor live valuation, average cost-basis P&L, asset allocation, and performance charts.

- **Live Frontend (Vercel)**: https://frontend-swart-theta-15.vercel.app

![PortfolioTrack Dashboard](docs/dashboard-screenshot.png)

---

## Architecture

```mermaid
flowchart LR
    UI["React + Vite Dashboard<br/>(:5173)"] -->|HTTP / JSON + Bearer JWT| GW["API Gateway<br/>(:8000)"]
    GW -->|/api/auth/*| AUTH["auth_service<br/>(:8001)"]
    GW -->|/api/portfolios/* + X-User-Id| PORT["portfolio_service<br/>(:8002)"]
    GW -->|/api/market/*| MKT["market_service<br/>(:8003)"]
    PORT -->|Batch & Symbol Quotes| MKT
    AUTH --> PG1[("PostgreSQL<br/>auth_db (:5432)")]
    PORT --> PG2[("PostgreSQL<br/>portfolio_db (:5432)")]
    MKT -->|Live Quotes + TTL Cache| YF["yfinance / Mock Fallback"]
```

### Services

| Service | Responsibility | Port | Database / Storage |
|---|---|---|---|
| `gateway` | Single entry point, CORS, JWT validation, `X-User-Id` propagation, routing | `8000` | Stateless |
| `auth_service` | Registration, login, bcrypt password hashing, JWT issuance, `/auth/me` | `8001` | PostgreSQL (`auth_db`) |
| `portfolio_service` | Portfolios, buy/sell ledger, oversell validation, average cost-basis P&L | `8002` | PostgreSQL (`portfolio_db`) |
| `market_service` | Equity quotes via `yfinance`, in-memory TTL cache, deterministic mock fallback | `8003` | In-memory TTL cache |
| `frontend` | React (Vite) + Recharts wealth dashboard, allocation & performance charts | `5173` | Browser `localStorage` |

---

## Tech Stack

- **Backend**: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic
- **Security**: PyJWT (`HS256`), `bcrypt` password hashing, gateway-enforced JWT validation
- **Frontend**: React 18, Vite, Recharts
- **Database**: PostgreSQL 16 (isolated databases per service)
- **Testing & CI**: `pytest`, `pytest-cov`, `unittest.mock`, `httpx` / FastAPI `TestClient`, GitHub Actions

---

## Running the Application

### Option 1: Docker Compose (Recommended)

1. Copy the environment template:
   ```bash
   cp .env.example .env
   ```
2. Start all services:
   ```bash
   docker compose up --build
   ```
3. Open the app:
   - **Frontend Dashboard**: `http://localhost:5173`
   - **API Gateway Swagger Docs**: `http://localhost:8000/docs`
   - **Service OpenAPI Docs**: ports `8001/docs`, `8002/docs`, `8003/docs`

### Option 2: Local Development & Testing

Create a virtual environment and run any service's test suite (all external network calls and DBs are isolated/mocked in tests):

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

pip install -r services/auth_service/requirements.txt
pip install -r services/market_service/requirements.txt

cd services/auth_service && pytest -v --cov=app --cov-report=term-missing
cd ../market_service && pytest -v --cov=app --cov-report=term-missing
cd ../portfolio_service && pytest -v --cov=app --cov-report=term-missing
cd ../gateway && pytest -v --cov=app --cov-report=term-missing
```

Frontend build:

```bash
cd frontend
npm install
npm run build
```

---

## Design Decisions & Tradeoffs

1. **Database-per-Service Isolation (`auth_db`, `portfolio_db`)**
   - `portfolio_service` stores `user_id` as an indexed integer without a cross-database foreign key. This keeps services independently deployable and avoids tight schema coupling, at the cost of handling user-existence checks via JWT claims rather than SQL joins.
2. **Gateway JWT Validation + `X-User-Id` Propagation**
   - `gateway` validates the Bearer JWT once at the edge and forwards `X-User-Id` to `portfolio_service`, eliminating redundant auth round-trips on every portfolio request. In production, this would be paired with mTLS or an internal service mesh so downstream services only trust `X-User-Id` from the gateway.
3. **Average Cost Basis Accounting**
   - `portfolio_service` replays the transaction ledger chronologically (`executed_at`, `id`) to compute weighted-average cost basis, realized P&L on sells, and unrealized P&L on open positions. Average cost is clean, deterministic, and standard for many wealth reporting views; tax-lot accounting (FIFO/LIFO/SpecID) can be added on top of the same immutable `transactions` table.
4. **Market Data Caching & Mock Fallback**
   - `market_service` caches quotes in memory for `MARKET_CACHE_TTL_SECONDS` (default 60s) and falls back to a deterministic reference price table if `yfinance` is rate-limited or offline, while still returning `404` for unknown ticker symbols.

---

## What I Would Improve Next

- **Tax-Lot Accounting (FIFO / Specific ID)**: Extend `portfolio_service` to track individual purchase lots for realized capital gains reporting (short-term vs. long-term).
- **Distributed Cache & Event-Driven Updates**: Replace the in-memory quote cache with Redis so multiple `market_service` replicas share cached quotes, and publish trade events via Kafka/RabbitMQ for asynchronous audit logging.
- **End-to-End & Contract Tests**: Add Playwright E2E tests against the Docker Compose stack and Pact/schema contract tests between `gateway`, `portfolio_service`, and `market_service`.
- **Observability**: Add structured JSON logging, correlation IDs (`X-Request-Id`) propagated through `gateway`, and Prometheus/OpenTelemetry metrics.
