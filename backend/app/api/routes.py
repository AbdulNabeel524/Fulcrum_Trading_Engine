from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.trading import Instrument, TradingAccount
from app.schemas.trading import (
    AccountRead,
    EventRead,
    InstrumentRead,
    MarketDepthRead,
    OrderCreate,
    OrderRead,
    PortfolioRead,
    TradeRead,
)
from app.services.trading import (
    cancel_order,
    create_order,
    get_market_depth,
    get_portfolio,
    list_events,
    list_orders,
    list_trades,
)


router = APIRouter(prefix="/api/v1")


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/accounts", response_model=list[AccountRead])
def accounts(db: Session = Depends(get_db)) -> list[TradingAccount]:
    return db.query(TradingAccount).order_by(TradingAccount.id.asc()).all()


@router.get("/instruments", response_model=list[InstrumentRead])
def instruments(db: Session = Depends(get_db)) -> list[Instrument]:
    return db.query(Instrument).order_by(Instrument.symbol.asc()).all()


@router.post("/orders", response_model=OrderRead, status_code=201)
def submit_order(order: OrderCreate, db: Session = Depends(get_db)) -> OrderRead:
    return create_order(db, order)


@router.get("/orders", response_model=list[OrderRead])
def orders(symbol: str | None = None, limit: int = 100, db: Session = Depends(get_db)) -> list[OrderRead]:
    return list_orders(db, symbol=symbol, limit=limit)


@router.post("/orders/{order_id}/cancel", response_model=OrderRead)
def cancel(order_id: int, db: Session = Depends(get_db)) -> OrderRead:
    return cancel_order(db, order_id)


@router.get("/trades", response_model=list[TradeRead])
def trades(symbol: str | None = None, limit: int = 100, db: Session = Depends(get_db)) -> list[TradeRead]:
    return list_trades(db, symbol=symbol, limit=limit)


@router.get("/portfolio/{account_id}", response_model=PortfolioRead)
def portfolio(account_id: int, db: Session = Depends(get_db)) -> PortfolioRead:
    return get_portfolio(db, account_id)


@router.get("/market-depth/{symbol}", response_model=MarketDepthRead)
def market_depth(symbol: str, db: Session = Depends(get_db)) -> MarketDepthRead:
    return get_market_depth(db, symbol)


@router.get("/events", response_model=list[EventRead])
def events(limit: int = 100, db: Session = Depends(get_db)) -> list[EventRead]:
    return list_events(db, limit)

