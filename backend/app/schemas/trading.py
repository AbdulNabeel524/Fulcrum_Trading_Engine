from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from app.models.trading import OrderSide, OrderStatus, OrderType, TimeInForce


class InstrumentRead(BaseModel):
    id: int
    symbol: str
    name: str
    last_price: Decimal
    sector: str

    model_config = {"from_attributes": True}


class AccountRead(BaseModel):
    id: int
    name: str
    cash_balance: Decimal

    model_config = {"from_attributes": True}


class OrderCreate(BaseModel):
    account_id: int
    symbol: str = Field(min_length=1, max_length=16)
    side: OrderSide
    order_type: OrderType = OrderType.LIMIT
    time_in_force: TimeInForce = TimeInForce.DAY
    quantity: int = Field(gt=0, le=1_000_000)
    price: Decimal | None = Field(default=None, gt=0)
    client_order_id: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def validate_price(self) -> "OrderCreate":
        if self.order_type == OrderType.LIMIT and self.price is None:
            raise ValueError("price is required for LIMIT orders")
        if self.order_type == OrderType.MARKET and self.price is not None:
            raise ValueError("price must be omitted for MARKET orders")
        return self


class OrderRead(BaseModel):
    id: int
    client_order_id: str
    account_id: int
    symbol: str
    side: OrderSide
    order_type: OrderType
    time_in_force: TimeInForce
    quantity: int
    filled_quantity: int
    remaining_quantity: int
    price: Decimal | None
    status: OrderStatus
    rejection_reason: str | None
    created_at: datetime


class TradeRead(BaseModel):
    id: int
    symbol: str
    buy_order_id: int
    sell_order_id: int
    quantity: int
    price: Decimal
    settlement_status: str
    created_at: datetime


class PositionRead(BaseModel):
    symbol: str
    name: str
    quantity: int
    average_price: Decimal
    last_price: Decimal
    market_value: Decimal
    unrealized_pnl: Decimal


class PortfolioRead(BaseModel):
    account: AccountRead
    positions: list[PositionRead]


class DepthLevel(BaseModel):
    price: Decimal | None
    quantity: int
    orders: int


class MarketDepthRead(BaseModel):
    symbol: str
    bids: list[DepthLevel]
    asks: list[DepthLevel]


class EventRead(BaseModel):
    id: int
    topic: str
    event_type: str
    status: str
    attempts: int
    created_at: datetime

