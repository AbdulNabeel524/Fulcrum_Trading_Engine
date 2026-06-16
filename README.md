# Fulcrum — Stock Trading Order Engine

A simplified stock trading order engine built for the technical evaluation assignment.

Fulcrum covers order placement, pre-trade validation, price-time priority matching, trade execution, portfolio updates, Kafka events, Celery background processing, MySQL persistence, and a responsive React trading console.

## Stack

- Frontend: ReactJS with Vite
- Backend: Python FastAPI
- Database: MySQL with SQLAlchemy ORM
- Messaging: Kafka
- Background processing: Celery with Redis
- Documentation: Swagger/OpenAPI at `/docs`
- Optional runtime: Docker Compose

## Quick Start

```bash
docker compose up --build
```

Open:

- Frontend: http://localhost:5173
- API: http://localhost:8000
- Swagger: http://localhost:8000/docs

The backend seeds two demo accounts and four instruments on startup.

## Local Development

Backend:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Celery worker:

```bash
cd backend
celery -A app.workers.celery_app.celery_app worker --loglevel=INFO
```

Celery beat:

```bash
cd backend
celery -A app.workers.celery_app.celery_app beat --loglevel=INFO
```

## Core Features

- Submit buy/sell limit and market orders.
- Support DAY, GTC, and IOC time in force.
- Validate price rules and simple buying/selling power.
- Match orders using price-time priority.
- Create immutable trade executions.
- Update cash balances, weighted-average positions, and instrument last price.
- Cancel open or partially filled orders.
- Publish domain events through Kafka using an event outbox pattern.
- Retry event publication asynchronously with Celery.
- Settle pending trades asynchronously.
- Provide mobile-friendly trading, portfolio, order book, and event views.

## API Highlights

- `GET /api/v1/health`
- `GET /api/v1/accounts`
- `GET /api/v1/instruments`
- `POST /api/v1/orders`
- `GET /api/v1/orders`
- `POST /api/v1/orders/{order_id}/cancel`
- `GET /api/v1/trades`
- `GET /api/v1/portfolio/{account_id}`
- `GET /api/v1/market-depth/{symbol}`
- `GET /api/v1/events`

## Architecture

See [docs/architecture.md](docs/architecture.md).

## Database Design

See [docs/database-schema.md](docs/database-schema.md).

## Assumptions

- This is a single-venue simulation, not a broker-dealer grade matching engine.
- Matching is synchronous inside the API transaction for clarity, while settlement and event retries are asynchronous.
- Buy-side risk checks reserve no cash before execution; they validate the incoming limit notional against current cash.
- Sell-side checks require an existing long position. Short selling is not enabled.
- Market orders expire after immediate matching if unfilled.
- IOC orders expire any unfilled remainder after immediate matching.
- Kafka is optional for local development. Events remain visible in the outbox if Kafka is unavailable.
- Database migrations are represented by SQLAlchemy metadata creation for this evaluation. Alembic is the recommended production upgrade.

## Testing

```bash
cd backend
pytest
```

The test suite covers:

- **Schema validation** (`test_order_validation.py`): Pydantic rules for limit/market orders, quantity bounds, and price constraints.
- **Service layer** (`test_trading_service.py`): Pre-trade risk checks (cash, position), order lifecycle (open → filled → cancelled), price-time matching, partial fills, IOC expiry, portfolio cash and position updates.

All tests use an in-memory SQLite database — no MySQL, Kafka, or Redis required to run them.

## Suggested Enterprise Enhancements

- Authentication, tenant isolation, and role-based approvals.
- WebSocket streaming for order book, fills, and portfolio updates.
- Supervisor approval workflow for large or restricted orders.
- Full buying-power reservation and release.
- Separate risk, matching, portfolio, settlement, and event publisher services.
- Alembic migrations and seeded reference-data migrations.
- Audit trail, compliance exports, and observability dashboards.

