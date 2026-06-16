from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import asc, desc, func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.trading import (
    EventOutbox,
    EventStatus,
    Instrument,
    Order,
    OrderSide,
    OrderStatus,
    OrderType,
    Position,
    TimeInForce,
    Trade,
    TradingAccount,
)
from app.schemas.trading import (
    DepthLevel,
    EventRead,
    MarketDepthRead,
    OrderCreate,
    OrderRead,
    PortfolioRead,
    PositionRead,
    TradeRead,
)
from app.services.events import enqueue_event, publish_outbox_event


settings = get_settings()
OPEN_STATUSES = [OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED]


def serialize_order(order: Order) -> OrderRead:
    return OrderRead(
        id=order.id,
        client_order_id=order.client_order_id,
        account_id=order.account_id,
        symbol=order.instrument.symbol,
        side=order.side,
        order_type=order.order_type,
        time_in_force=order.time_in_force,
        quantity=order.quantity,
        filled_quantity=order.filled_quantity,
        remaining_quantity=order.remaining_quantity,
        price=order.price,
        status=order.status,
        rejection_reason=order.rejection_reason,
        created_at=order.created_at,
    )


def serialize_trade(trade: Trade) -> TradeRead:
    return TradeRead(
        id=trade.id,
        symbol=trade.instrument.symbol,
        buy_order_id=trade.buy_order_id,
        sell_order_id=trade.sell_order_id,
        quantity=trade.quantity,
        price=trade.price,
        settlement_status=trade.settlement_status,
        created_at=trade.created_at,
    )


def create_order(db: Session, order_in: OrderCreate) -> OrderRead:
    account = db.get(TradingAccount, order_in.account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")

    instrument = (
        db.query(Instrument)
        .filter(func.upper(Instrument.symbol) == order_in.symbol.upper())
        .one_or_none()
    )
    if instrument is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instrument not found")

    client_order_id = order_in.client_order_id or f"web-{uuid4().hex[:18]}"
    existing = db.query(Order).filter(Order.client_order_id == client_order_id).one_or_none()
    if existing is not None:
        return serialize_order(existing)

    order = Order(
        client_order_id=client_order_id,
        account_id=account.id,
        instrument_id=instrument.id,
        side=order_in.side,
        order_type=order_in.order_type,
        time_in_force=order_in.time_in_force,
        quantity=order_in.quantity,
        filled_quantity=0,
        price=order_in.price,
        status=OrderStatus.PENDING,
    )
    db.add(order)
    db.flush()

    rejection_reason = _pre_trade_risk_check(db, account, instrument, order)
    if rejection_reason:
        order.status = OrderStatus.REJECTED
        order.rejection_reason = rejection_reason
        _emit_order_event(db, order, "OrderRejected")
        db.commit()
        _publish_recent_events(db)
        return serialize_order(order)

    order.status = OrderStatus.OPEN
    _emit_order_event(db, order, "OrderAccepted")
    _match_order(db, order)

    if order.remaining_quantity > 0 and (
        order.time_in_force == TimeInForce.IOC or order.order_type == OrderType.MARKET
    ):
        order.status = OrderStatus.CANCELLED if order.filled_quantity == 0 else OrderStatus.FILLED
        order.rejection_reason = "Unfilled IOC or MARKET quantity expired"
        _emit_order_event(db, order, "OrderExpired")

    db.commit()
    db.refresh(order)
    _publish_recent_events(db)
    return serialize_order(order)


def cancel_order(db: Session, order_id: int) -> OrderRead:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    if order.status not in OPEN_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel order in {order.status.value} status",
        )
    order.status = OrderStatus.CANCELLED
    _emit_order_event(db, order, "OrderCancelled")
    db.commit()
    db.refresh(order)
    _publish_recent_events(db)
    return serialize_order(order)


def list_orders(db: Session, symbol: str | None = None, limit: int = 100) -> list[OrderRead]:
    query = db.query(Order).join(Instrument).order_by(Order.created_at.desc())
    if symbol:
        query = query.filter(func.upper(Instrument.symbol) == symbol.upper())
    return [serialize_order(order) for order in query.limit(limit).all()]


def list_trades(db: Session, symbol: str | None = None, limit: int = 100) -> list[TradeRead]:
    query = db.query(Trade).join(Instrument).order_by(Trade.created_at.desc())
    if symbol:
        query = query.filter(func.upper(Instrument.symbol) == symbol.upper())
    return [serialize_trade(trade) for trade in query.limit(limit).all()]


def get_portfolio(db: Session, account_id: int) -> PortfolioRead:
    account = db.get(TradingAccount, account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")

    positions = []
    for position in account.positions:
        market_value = Decimal(position.quantity) * position.instrument.last_price
        cost_basis = Decimal(position.quantity) * position.average_price
        positions.append(
            PositionRead(
                symbol=position.instrument.symbol,
                name=position.instrument.name,
                quantity=position.quantity,
                average_price=position.average_price,
                last_price=position.instrument.last_price,
                market_value=market_value,
                unrealized_pnl=market_value - cost_basis,
            )
        )
    return PortfolioRead(account=account, positions=positions)


def get_market_depth(db: Session, symbol: str) -> MarketDepthRead:
    instrument = (
        db.query(Instrument).filter(func.upper(Instrument.symbol) == symbol.upper()).one_or_none()
    )
    if instrument is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instrument not found")

    return MarketDepthRead(
        symbol=instrument.symbol,
        bids=_depth_for_side(db, instrument.id, OrderSide.BUY),
        asks=_depth_for_side(db, instrument.id, OrderSide.SELL),
    )


def list_events(db: Session, limit: int = 100) -> list[EventRead]:
    events = db.query(EventOutbox).order_by(EventOutbox.created_at.desc()).limit(limit).all()
    return [
        EventRead(
            id=event.id,
            topic=event.topic,
            event_type=event.event_type,
            status=event.status.value,
            attempts=event.attempts,
            created_at=event.created_at,
        )
        for event in events
    ]


def seed_reference_data(db: Session) -> None:
    if db.query(TradingAccount).count() == 0:
        db.add_all(
            [
                TradingAccount(name="Northstar Capital", cash_balance=Decimal("1000000")),
                TradingAccount(name="Bluewave Securities", cash_balance=Decimal("750000")),
            ]
        )

    if db.query(Instrument).count() == 0:
        db.add_all(
            [
                Instrument(symbol="ASTR", name="Astra Robotics", last_price=Decimal("142.25"), sector="AI"),
                Instrument(symbol="NOVA", name="NovaGrid Energy", last_price=Decimal("88.40"), sector="Energy"),
                Instrument(symbol="QNTM", name="QuantumForge Labs", last_price=Decimal("214.10"), sector="Compute"),
                Instrument(symbol="HELI", name="HelioBank Group", last_price=Decimal("51.75"), sector="Finance"),
            ]
        )
    db.commit()

    account_two = db.query(TradingAccount).filter(TradingAccount.name == "Bluewave Securities").one()
    for instrument in db.query(Instrument).all():
        position = _get_position(db, account_two.id, instrument.id)
        if position.quantity == 0:
            position.quantity = 5_000
            position.average_price = instrument.last_price * Decimal("0.93")
    db.commit()


def _depth_for_side(db: Session, instrument_id: int, side: OrderSide) -> list[DepthLevel]:
    rows = (
        db.query(Order.price, func.sum(Order.quantity - Order.filled_quantity), func.count(Order.id))
        .filter(
            Order.instrument_id == instrument_id,
            Order.side == side,
            Order.status.in_(OPEN_STATUSES),
        )
        .group_by(Order.price)
        .order_by(desc(Order.price) if side == OrderSide.BUY else asc(Order.price))
        .limit(10)
        .all()
    )
    return [DepthLevel(price=row[0], quantity=int(row[1] or 0), orders=int(row[2])) for row in rows]


def _pre_trade_risk_check(
    db: Session, account: TradingAccount, instrument: Instrument, order: Order
) -> str | None:
    if order.side == OrderSide.BUY:
        estimated_price = order.price or instrument.last_price
        required_cash = Decimal(order.quantity) * estimated_price
        if account.cash_balance - _open_buy_commitment(db, account.id, order.id) < required_cash:
            return "Insufficient available cash for buy order"

    if order.side == OrderSide.SELL:
        position = _get_position(db, account.id, instrument.id)
        reserved_quantity = _open_sell_quantity(db, account.id, instrument.id, order.id)
        if position.quantity - reserved_quantity < order.quantity:
            return "Insufficient available position quantity for sell order"
    return None


def _open_buy_commitment(db: Session, account_id: int, current_order_id: int) -> Decimal:
    open_buys = (
        db.query(Order)
        .filter(
            Order.account_id == account_id,
            Order.side == OrderSide.BUY,
            Order.status.in_(OPEN_STATUSES),
            Order.id != current_order_id,
        )
        .all()
    )
    return sum(
        Decimal(order.remaining_quantity) * (order.price or order.instrument.last_price)
        for order in open_buys
    )


def _open_sell_quantity(
    db: Session, account_id: int, instrument_id: int, current_order_id: int
) -> int:
    open_sells = (
        db.query(Order)
        .filter(
            Order.account_id == account_id,
            Order.instrument_id == instrument_id,
            Order.side == OrderSide.SELL,
            Order.status.in_(OPEN_STATUSES),
            Order.id != current_order_id,
        )
        .all()
    )
    return sum(order.remaining_quantity for order in open_sells)


def _match_order(db: Session, taker: Order) -> None:
    opposite_side = OrderSide.SELL if taker.side == OrderSide.BUY else OrderSide.BUY
    book = db.query(Order).filter(
        Order.instrument_id == taker.instrument_id,
        Order.side == opposite_side,
        Order.status.in_(OPEN_STATUSES),
        Order.id != taker.id,
    )

    if taker.order_type == OrderType.LIMIT:
        if taker.side == OrderSide.BUY:
            book = book.filter(Order.price <= taker.price).order_by(asc(Order.price), asc(Order.created_at))
        else:
            book = book.filter(Order.price >= taker.price).order_by(desc(Order.price), asc(Order.created_at))
    else:
        book = book.order_by(asc(Order.created_at))

    for maker in book.all():
        if taker.remaining_quantity <= 0:
            break

        fill_qty = min(taker.remaining_quantity, maker.remaining_quantity)
        execution_price = maker.price or taker.price or maker.instrument.last_price
        trade = Trade(
            instrument_id=taker.instrument_id,
            buy_order_id=taker.id if taker.side == OrderSide.BUY else maker.id,
            sell_order_id=taker.id if taker.side == OrderSide.SELL else maker.id,
            quantity=fill_qty,
            price=execution_price,
            settlement_status="PENDING",
        )
        db.add(trade)
        taker.filled_quantity += fill_qty
        maker.filled_quantity += fill_qty
        taker.status = _derive_order_status(taker)
        maker.status = _derive_order_status(maker)
        taker.instrument.last_price = execution_price
        db.flush()
        _apply_trade_to_accounts(db, trade)
        _emit_trade_event(db, trade)
        _emit_order_event(db, taker, "OrderFilled" if taker.status == OrderStatus.FILLED else "OrderPartiallyFilled")
        _emit_order_event(db, maker, "OrderFilled" if maker.status == OrderStatus.FILLED else "OrderPartiallyFilled")


def _derive_order_status(order: Order) -> OrderStatus:
    if order.filled_quantity >= order.quantity:
        return OrderStatus.FILLED
    if order.filled_quantity > 0:
        return OrderStatus.PARTIALLY_FILLED
    return OrderStatus.OPEN


def _apply_trade_to_accounts(db: Session, trade: Trade) -> None:
    buy_order = db.get(Order, trade.buy_order_id)
    sell_order = db.get(Order, trade.sell_order_id)
    if buy_order is None or sell_order is None:
        return

    notional = Decimal(trade.quantity) * trade.price
    buyer = db.get(TradingAccount, buy_order.account_id)
    seller = db.get(TradingAccount, sell_order.account_id)
    if buyer is None or seller is None:
        return

    buyer.cash_balance -= notional
    seller.cash_balance += notional
    _increase_position(db, buyer.id, trade.instrument_id, trade.quantity, trade.price)
    _decrease_position(db, seller.id, trade.instrument_id, trade.quantity)


def _get_position(db: Session, account_id: int, instrument_id: int) -> Position:
    position = (
        db.query(Position)
        .filter(Position.account_id == account_id, Position.instrument_id == instrument_id)
        .one_or_none()
    )
    if position is None:
        position = Position(account_id=account_id, instrument_id=instrument_id, quantity=0, average_price=0)
        db.add(position)
        db.flush()
    return position


def _increase_position(
    db: Session, account_id: int, instrument_id: int, quantity: int, price: Decimal
) -> None:
    position = _get_position(db, account_id, instrument_id)
    previous_cost = Decimal(position.quantity) * position.average_price
    new_cost = Decimal(quantity) * price
    position.quantity += quantity
    position.average_price = (previous_cost + new_cost) / Decimal(position.quantity)


def _decrease_position(db: Session, account_id: int, instrument_id: int, quantity: int) -> None:
    position = _get_position(db, account_id, instrument_id)
    position.quantity -= quantity
    if position.quantity <= 0:
        position.quantity = 0
        position.average_price = Decimal("0")


def _emit_order_event(db: Session, order: Order, event_type: str) -> None:
    enqueue_event(
        db,
        topic=settings.kafka_topic_orders,
        event_type=event_type,
        aggregate_type="Order",
        aggregate_id=str(order.id),
        payload={
            "order_id": order.id,
            "client_order_id": order.client_order_id,
            "account_id": order.account_id,
            "symbol": order.instrument.symbol,
            "side": order.side.value,
            "quantity": order.quantity,
            "filled_quantity": order.filled_quantity,
            "price": order.price,
            "status": order.status.value,
        },
    )


def _emit_trade_event(db: Session, trade: Trade) -> None:
    enqueue_event(
        db,
        topic=settings.kafka_topic_trades,
        event_type="TradeExecuted",
        aggregate_type="Trade",
        aggregate_id=str(trade.id),
        payload={
            "trade_id": trade.id,
            "symbol": trade.instrument.symbol,
            "buy_order_id": trade.buy_order_id,
            "sell_order_id": trade.sell_order_id,
            "quantity": trade.quantity,
            "price": trade.price,
            "settlement_status": trade.settlement_status,
        },
    )


def _publish_recent_events(db: Session) -> None:
    events = (
        db.query(EventOutbox)
        .filter(EventOutbox.status == EventStatus.PENDING)
        .order_by(EventOutbox.created_at.desc())
        .limit(25)
        .all()
    )
    for event in reversed(events):
        publish_outbox_event(db, event)
    db.commit()
