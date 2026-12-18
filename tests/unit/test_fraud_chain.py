from decimal import Decimal
import pytest

from app.application.services.fraud_service import FraudService
from app.application.services.configuration_service import ConfigurationService
from app.core.exceptions import ValidationError
from app.infrastructure.database.models import Customer, Payment


def test_blocked_account_rule_stops_chain(db_factory, customer_and_wallet):
    customer_id, _ = customer_and_wallet
    db = db_factory()
    try:
        customer = db.get(Customer, customer_id)
        customer.is_blocked = True
        db.commit()
        with pytest.raises(ValidationError, match="account is blocked"):
            FraudService(db).validate(customer, Decimal("10.00"))
    finally:
        db.close()


def test_daily_limit_rule_reads_runtime_configuration(db_factory, customer_and_wallet):
    customer_id, _ = customer_and_wallet
    db = db_factory()
    try:
        ConfigurationService(db).update("basic_daily_limit", "100.00")
        customer = db.get(Customer, customer_id)
        db.add(Payment(
            reference="TEST-DAILY-1", customer_id=customer_id, agent_id=None,
            biller_id=1, service_type="electricity", customer_identifier="METER-1",
            amount=Decimal("90.00"), fee=Decimal("2.50"), total_amount=Decimal("92.50"),
            status="Completed", idempotency_key="test-daily-limit-1",
        ))
        db.commit()
        with pytest.raises(ValidationError, match="Daily payment limit"):
            FraudService(db).validate(customer, Decimal("10.00"))
    finally:
        db.close()


def test_velocity_rule_blocks_after_more_than_five_recent_attempts(db_factory, customer_and_wallet):
    customer_id, _ = customer_and_wallet
    db = db_factory()
    try:
        customer = db.get(Customer, customer_id)
        for index in range(6):
            db.add(Payment(
                reference=f"TEST-VELOCITY-{index}", customer_id=customer_id, agent_id=None,
                biller_id=1, service_type="electricity", customer_identifier="METER-1",
                amount=Decimal("5.00"), fee=Decimal("2.50"), total_amount=Decimal("7.50"),
                status="Rejected", idempotency_key=f"test-velocity-{index}",
            ))
        db.commit()
        with pytest.raises(ValidationError, match="Velocity rule triggered"):
            FraudService(db).validate(customer, Decimal("10.00"))
        db.refresh(customer)
        assert customer.blocked_until is not None
    finally:
        db.close()
