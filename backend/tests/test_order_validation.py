"""Unit tests for order schema validation (Pydantic layer)."""

from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.models.trading import OrderType
from app.schemas.trading import OrderCreate


def test_limit_order_requires_price() -> None:
    with pytest.raises(ValidationError):
        OrderCreate(account_id=1, symbol="ASTR", side="BUY", order_type=OrderType.LIMIT, quantity=10)


def test_market_order_rejects_price() -> None:
    with pytest.raises(ValidationError):
        OrderCreate(
            account_id=1,
            symbol="ASTR",
            side="BUY",
            order_type=OrderType.MARKET,
            quantity=10,
            price=Decimal("101.25"),
        )


def test_quantity_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        OrderCreate(
            account_id=1,
            symbol="ASTR",
            side="BUY",
            order_type=OrderType.MARKET,
            quantity=0,
        )


def test_quantity_exceeds_max() -> None:
    with pytest.raises(ValidationError):
        OrderCreate(
            account_id=1,
            symbol="ASTR",
            side="SELL",
            order_type=OrderType.LIMIT,
            quantity=2_000_000,
            price=Decimal("50.00"),
        )


def test_price_must_be_positive_for_limit() -> None:
    with pytest.raises(ValidationError):
        OrderCreate(
            account_id=1,
            symbol="ASTR",
            side="BUY",
            order_type=OrderType.LIMIT,
            quantity=10,
            price=Decimal("-5.00"),
        )


def test_symbol_max_length() -> None:
    with pytest.raises(ValidationError):
        OrderCreate(
            account_id=1,
            symbol="A" * 17,  # exceeds max_length=16
            side="BUY",
            order_type=OrderType.MARKET,
            quantity=10,
        )


def test_valid_limit_order_passes() -> None:
    order = OrderCreate(
        account_id=1,
        symbol="ASTR",
        side="BUY",
        order_type=OrderType.LIMIT,
        quantity=100,
        price=Decimal("142.50"),
    )
    assert order.price == Decimal("142.50")
    assert order.quantity == 100


def test_valid_market_order_passes() -> None:
    order = OrderCreate(
        account_id=1,
        symbol="NOVA",
        side="SELL",
        order_type=OrderType.MARKET,
        quantity=50,
    )
    assert order.price is None
    assert order.side.value == "SELL"
