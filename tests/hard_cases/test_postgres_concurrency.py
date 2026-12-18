"""True concurrent-wallet test; CI runs this against a dedicated PostgreSQL service DB."""
import os
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.application.services.account_service import AccountService
from app.application.services.payment_service import PaymentService
from app.application.services.wallet_service import WalletService
from app.application.services.seed_service import seed_defaults
from app.infrastructure.database.models import Base
from app.infrastructure.billers.adapters import build_default_adapters
from app.infrastructure.event_bus.in_memory import InMemoryEventBus

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_DATABASE_URL or not TEST_DATABASE_URL.startswith("postgresql"),
                                reason="Requires dedicated PostgreSQL TEST_DATABASE_URL")


def test_two_simultaneous_payments_cannot_overdraw_wallet():
    engine = create_engine(TEST_DATABASE_URL, pool_size=5, max_overflow=5)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    setup = factory()
    try:
        seed_defaults(setup)
        customer = AccountService(setup).register_customer("Concurrent Test", "concurrent@test.local", "01000000001")
        # 605 EGP supports exactly one 600 + 2.50 EGP electricity payment.
        WalletService(setup).top_up("customer", customer.id, Decimal("605.00"))
        customer_id = customer.id
    finally:
        setup.close()

    barrier = Barrier(2)
    adapters = build_default_adapters()

    def pay(key: str):
        db = factory()
        try:
            barrier.wait(timeout=10)
            payment = PaymentService(db, adapters, InMemoryEventBus()).create_payment(
                customer_id, "ELECTROCO", "METER-CONCURRENT", Decimal("600.00"), key
            )
            return payment.status
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(pay, ["pg-concurrent-0001", "pg-concurrent-0002"]))

    verify = factory()
    try:
        balances = WalletService(verify).get_balances("customer", customer_id)
        assert sorted(statuses) == ["Completed", "Rejected"]
        assert balances.available == Decimal("2.50")
        assert balances.held == Decimal("0.00")
        assert balances.available >= 0 and balances.held >= 0
    finally:
        verify.close()
        Base.metadata.drop_all(engine)
        engine.dispose()
