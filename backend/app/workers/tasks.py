from datetime import datetime

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.database import SessionLocal
from app.models.trading import Trade
from app.services.events import enqueue_event, publish_pending_events
from app.workers.celery_app import celery_app


settings = get_settings()


@celery_app.task(name="app.workers.tasks.publish_outbox", autoretry_for=(Exception,), retry_backoff=True)
def publish_outbox(limit: int = 100) -> int:
    db: Session = SessionLocal()
    try:
        return publish_pending_events(db, limit=limit)
    finally:
        db.close()


@celery_app.task(
    name="app.workers.tasks.settle_pending_trades",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=5,
)
def settle_pending_trades(limit: int = 100) -> int:
    db: Session = SessionLocal()
    settled = 0
    try:
        trades = (
            db.query(Trade)
            .filter(Trade.settlement_status == "PENDING")
            .order_by(Trade.created_at.asc())
            .limit(limit)
            .all()
        )
        for trade in trades:
            trade.settlement_status = "SETTLED"
            settled += 1
            enqueue_event(
                db,
                topic=settings.kafka_topic_portfolios,
                event_type="TradeSettled",
                aggregate_type="Trade",
                aggregate_id=str(trade.id),
                payload={
                    "trade_id": trade.id,
                    "symbol": trade.instrument.symbol,
                    "settlement_status": trade.settlement_status,
                    "settled_at": datetime.utcnow().isoformat(),
                },
            )
        db.commit()
        publish_pending_events(db, limit=limit)
        return settled
    finally:
        db.close()

