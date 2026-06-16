"""Shared pytest fixtures for the trading engine test suite.

Uses an in-memory SQLite database so tests have zero external dependencies.
"""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.database import Base, get_db
from app.main import app
from app.models.trading import Instrument, TradingAccount

# ── In-memory SQLite engine ──────────────────────────────────────────────────
SQLITE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLITE_URL,
    connect_args={"check_same_thread": False},
)
TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db():
    """Create all tables, yield a clean session, drop tables after each test."""
    Base.metadata.create_all(bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def seeded_db(db):
    """Session with two accounts and two instruments pre-loaded."""
    account_a = TradingAccount(name="Alpha Fund", cash_balance=Decimal("500000"))
    account_b = TradingAccount(name="Beta Fund", cash_balance=Decimal("500000"))
    db.add_all([account_a, account_b])
    db.flush()

    instr = Instrument(symbol="ASTR", name="Astra Robotics", last_price=Decimal("100.00"), sector="AI")
    db.add(instr)
    db.commit()
    db.refresh(account_a)
    db.refresh(account_b)
    db.refresh(instr)
    return db, account_a, account_b, instr


@pytest.fixture(scope="function")
def client(seeded_db):
    """FastAPI test client wired to the in-memory DB."""
    db_session, *_ = seeded_db

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c, seeded_db
    app.dependency_overrides.clear()
