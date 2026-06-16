import json
from datetime import datetime
from decimal import Decimal
from typing import Any

from confluent_kafka import Producer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.trading import EventOutbox, EventStatus


settings = get_settings()
_producer: Producer | None = None


def _json_default(value: Any) -> str:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


def get_producer() -> Producer | None:
    global _producer
    if not settings.kafka_enabled:
        return None
    if _producer is None:
        _producer = Producer({"bootstrap.servers": settings.kafka_bootstrap_servers})
    return _producer


def enqueue_event(
    db: Session,
    *,
    topic: str,
    event_type: str,
    aggregate_type: str,
    aggregate_id: str,
    payload: dict[str, Any],
) -> EventOutbox:
    event = EventOutbox(
        topic=topic,
        event_type=event_type,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        payload=json.dumps(payload, default=_json_default),
        status=EventStatus.PENDING,
    )
    db.add(event)
    return event


def publish_outbox_event(db: Session, event: EventOutbox) -> None:
    producer = get_producer()
    event.attempts += 1
    if producer is None:
        event.status = EventStatus.PUBLISHED
        event.published_at = datetime.utcnow()
        return

    try:
        producer.produce(
            event.topic,
            key=event.aggregate_id.encode("utf-8"),
            value=event.payload.encode("utf-8"),
        )
        producer.flush(3)
        event.status = EventStatus.PUBLISHED
        event.published_at = datetime.utcnow()
        event.last_error = None
    except Exception as exc:  # Kafka can be intentionally unavailable in local tests.
        event.status = EventStatus.FAILED
        event.last_error = str(exc)
    finally:
        db.add(event)


def publish_pending_events(db: Session, limit: int = 100) -> int:
    events = (
        db.query(EventOutbox)
        .filter(EventOutbox.status.in_([EventStatus.PENDING, EventStatus.FAILED]))
        .order_by(EventOutbox.created_at.asc())
        .limit(limit)
        .all()
    )
    for event in events:
        publish_outbox_event(db, event)
    db.commit()
    return len(events)

