from decimal import Decimal
import os

# Unit/integration tests default to an isolated SQLite database when no database URL is set.
# CI explicitly provides TEST_DATABASE_URL for PostgreSQL concurrency coverage.
os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/paylink-test-runtime.db")
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.database.models import Base
from app.application.services.seed_service import seed_defaults
from app.application.services.account_service import AccountService
from app.application.services.wallet_service import WalletService
from app.infrastructure.billers.adapters import build_default_adapters
from app.infrastructure.event_bus.in_memory import InMemoryEventBus


@pytest.fixture()
def db_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    db = factory()
    seed_defaults(db)
    yield factory
    db.close()
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture()
def customer_and_wallet(db_factory):
    db = db_factory()
    customer = AccountService(db).register_customer(
        "Sara Hassan", "sara@example.test", "01012345678"
    )
    WalletService(db).top_up("customer", customer.id, Decimal("1000.00"))
    result = (customer.id, db_factory)
    db.close()
    return result


@pytest.fixture()
def adapters():
    return build_default_adapters()


@pytest.fixture()
def event_bus():
    return InMemoryEventBus()
