# Fulcrum — Architecture Overview

Fulcrum implements assignment 3: a simplified stock trading order engine.

## Components

- React/Vite frontend: responsive trading console for desktop, tablet, and mobile operations.
- FastAPI backend: REST API, Swagger/OpenAPI documentation, order lifecycle orchestration, matching engine.
- MySQL with SQLAlchemy ORM: accounts, instruments, orders, trades, positions, and event outbox.
- Kafka: domain events for order acceptance, rejection, fills, cancellations, trade execution, and settlement.
- Celery with Redis: scheduled outbox publishing and asynchronous trade settlement.

## Request Flow

1. A user submits a buy or sell order from the React order ticket.
2. FastAPI validates the request and applies pre-trade risk checks.
3. The matching service compares the incoming order against the opposite side of the book using price-time priority.
4. Executed trades update order statuses, instrument last price, cash balances, and positions.
5. Domain events are stored in event_outbox in the same database transaction.
6. Events are published immediately when possible and retried by Celery beat if Kafka is unavailable.
7. Celery settles pending trades and emits settlement events.

## Kafka Topics

- trading.orders: OrderAccepted, OrderRejected, OrderPartiallyFilled, OrderFilled, OrderCancelled, OrderExpired.
- trading.trades: TradeExecuted.
- trading.portfolios: TradeSettled.

## Enterprise Extension Points

- Add authentication and role-based access for trader, supervisor, compliance, and operations personas.
- Introduce real market data ingestion and WebSocket streaming.
- Add account-level buying power, margin, and restricted-list controls.
- Split matching, risk, portfolio, and notification logic into separate services.
- Replace `Base.metadata.create_all` with Alembic migrations for production release management.
- Add observability with OpenTelemetry traces, structured logs, and Kafka lag dashboards.

