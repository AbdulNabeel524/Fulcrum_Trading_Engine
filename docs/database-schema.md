# Database Schema

## trading_accounts

Stores account identity and cash balance.

| Column | Type | Notes |
| --- | --- | --- |
| id | int | Primary key |
| name | varchar(120) | Account display name |
| cash_balance | numeric(18,4) | Available cash balance |
| created_at | datetime | Created timestamp |

## instruments

Tradable stock universe.

| Column | Type | Notes |
| --- | --- | --- |
| id | int | Primary key |
| symbol | varchar(16) | Unique ticker |
| name | varchar(160) | Company name |
| last_price | numeric(18,4) | Last executed price |
| sector | varchar(80) | Classification |
| created_at | datetime | Created timestamp |

## orders

Captures order lifecycle and order book state.

| Column | Type | Notes |
| --- | --- | --- |
| id | int | Primary key |
| client_order_id | varchar(64) | Unique idempotency key |
| account_id | int | FK to trading_accounts |
| instrument_id | int | FK to instruments |
| side | enum | BUY or SELL |
| order_type | enum | LIMIT or MARKET |
| time_in_force | enum | DAY, GTC, IOC |
| quantity | int | Original order quantity |
| filled_quantity | int | Executed quantity |
| price | numeric(18,4) | Limit price, null for market |
| status | enum | PENDING, OPEN, PARTIALLY_FILLED, FILLED, CANCELLED, REJECTED |
| rejection_reason | varchar(255) | Risk or lifecycle reason |
| created_at | datetime | Created timestamp |
| updated_at | datetime | Last update timestamp |

Indexes: unique client_order_id, order book index on instrument, side, status, price, created_at.

## trades

Immutable execution records produced by matching.

| Column | Type | Notes |
| --- | --- | --- |
| id | int | Primary key |
| instrument_id | int | FK to instruments |
| buy_order_id | int | FK to orders |
| sell_order_id | int | FK to orders |
| quantity | int | Executed quantity |
| price | numeric(18,4) | Execution price |
| settlement_status | varchar(32) | PENDING or SETTLED |
| created_at | datetime | Execution timestamp |

## positions

Per-account holdings with weighted average cost.

| Column | Type | Notes |
| --- | --- | --- |
| id | int | Primary key |
| account_id | int | FK to trading_accounts |
| instrument_id | int | FK to instruments |
| quantity | int | Current share quantity |
| average_price | numeric(18,4) | Weighted average acquisition price |
| updated_at | datetime | Last update timestamp |

Constraint: unique account_id and instrument_id.

## event_outbox

Reliable publication buffer for Kafka events.

| Column | Type | Notes |
| --- | --- | --- |
| id | int | Primary key |
| aggregate_type | varchar(80) | Order, Trade, Portfolio |
| aggregate_id | varchar(80) | Aggregate identifier |
| topic | varchar(120) | Kafka topic |
| event_type | varchar(120) | Domain event name |
| payload | text | JSON event payload |
| status | enum | PENDING, PUBLISHED, FAILED |
| attempts | int | Publish attempts |
| last_error | text | Last Kafka failure |
| created_at | datetime | Created timestamp |
| published_at | datetime | Successful publish timestamp |

