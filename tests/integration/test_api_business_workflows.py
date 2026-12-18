from decimal import Decimal

from app.api.routes.billers import inquire_bill
from app.api.schemas.billers import InquiryRequest
from app.application.services.account_service import AccountService
from app.application.services.biller_catalog_service import BillerCatalogService
from app.application.services.configuration_service import ConfigurationService
from app.application.services.payment_service import PaymentService
from app.core.exceptions import ValidationError
from app.infrastructure.database.models import AuditLog, Commission, LedgerEntry
from app.infrastructure.repositories.sqlalchemy_repositories import AccountRepository


def test_bill_inquiry_includes_fee_and_customer_total(db_factory, adapters):
    db = db_factory()
    try:
        response = inquire_bill("ELECTROCO", InquiryRequest(customer_identifier="METER-100"), db, adapters)
        assert response["amount_due"] == Decimal("350.00")
        assert response["service_fee"] == Decimal("2.50")
        assert response["total_amount"] == Decimal("352.50")
    finally:
        db.close()


def test_admin_biller_create_update_and_disable_are_audited(db_factory, adapters):
    db = db_factory()
    try:
        service = BillerCatalogService(db, adapters)
        created = service.create_biller("NEWUTIL", "New Utility", "electricity", "REST/JSON", "meter_id")
        service.update_biller("NEWUTIL", {"name": "New Utility Updated", "required_input": "meter_number"})
        service.set_active("NEWUTIL", False)
        actions = {row.action for row in db.query(AuditLog).filter(AuditLog.entity_type == "biller").all()}
        assert {"biller.created", "biller.updated", "biller.disabled"}.issubset(actions)
        assert created.code == "NEWUTIL"
    finally:
        db.close()


def test_dynamic_integer_configuration_rejects_fractional_value(db_factory):
    db = db_factory()
    try:
        try:
            ConfigurationService(db).update("velocity_payment_count", "5.5")
        except ValidationError as exc:
            assert "integer" in str(exc)
        else:
            raise AssertionError("Fractional velocity count should have been rejected")
    finally:
        db.close()


def test_agent_payment_credits_commission_and_audit(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    db = db_factory()
    try:
        agent = AccountService(db).register_agent("Ali Agent", "agent@example.com", "01222222222")
        payment = PaymentService(db, adapters, event_bus).create_payment(
            customer_id=customer_id,
            biller_code="ELECTROCO",
            customer_identifier="METER-AGENT",
            amount=Decimal("100.00"),
            idempotency_key="agent-payment-001",
            agent_id=agent.id,
        )
        assert payment.status == "Completed"
        commission = db.query(Commission).filter(Commission.payment_id == payment.id).one()
        assert commission.amount == Decimal("1.00")  # 40% of 2.50 EGP
        agent_wallet = AccountRepository(db).wallet("agent", agent.id)
        balances = AccountRepository(db).balances(agent_wallet.id)
        assert balances.available == Decimal("1.00")
        assert db.query(AuditLog).filter(
            AuditLog.action == "agent.commission_credited",
            AuditLog.entity_id == str(payment.id),
        ).count() == 1
        assert db.query(LedgerEntry).filter(
            LedgerEntry.wallet_id == agent_wallet.id,
            LedgerEntry.transaction_type == "commission",
        ).count() == 1
    finally:
        db.close()


def test_inquiry_schema_is_included_in_openapi():
    from app.main import app
    schema = app.openapi()
    inquiry_response = schema["components"]["schemas"]["InquiryResponse"]["properties"]
    assert {"amount_due", "service_fee", "total_amount"}.issubset(inquiry_response)
    operation_count = sum(
        1 for methods in schema["paths"].values()
        for method in methods if method in {"get", "post", "put", "patch", "delete"}
    )
    assert operation_count >= 20


def test_naive_promotion_dates_are_normalized_and_applied(db_factory):
    from datetime import datetime, timedelta, timezone
    from app.api.routes.fees import update_fee_configuration
    from app.api.schemas.fees import FeeConfigurationUpdate
    from app.application.services.fee_service import FeeService
    from app.infrastructure.database.models import FeeConfiguration

    db = db_factory()
    try:
        now = datetime.now(timezone.utc)
        start = (now - timedelta(minutes=1)).replace(tzinfo=None).isoformat()
        end = (now + timedelta(minutes=1)).replace(tzinfo=None).isoformat()
        update_fee_configuration("electricity", FeeConfigurationUpdate(
            promotion_biller_code="ELECTROCO", promotion_start=start, promotion_end=end,
        ), db)
        config = db.query(FeeConfiguration).filter_by(service_type="electricity").one()
        assert config.promotion_start is not None and config.promotion_end is not None
        assert FeeService(db).calculate("electricity", Decimal("350.00"), "ELECTROCO") == Decimal("0.00")
    finally:
        db.close()


def test_reversed_promotion_window_is_rejected(db_factory):
    from app.api.routes.fees import update_fee_configuration
    from app.api.schemas.fees import FeeConfigurationUpdate
    from app.core.exceptions import ValidationError
    from datetime import datetime, timedelta, timezone

    db = db_factory()
    try:
        now = datetime.now(timezone.utc)
        start = (now + timedelta(hours=1)).isoformat()
        end = (now - timedelta(hours=1)).isoformat()
        try:
            update_fee_configuration("electricity", FeeConfigurationUpdate(
                promotion_biller_code="ELECTROCO", promotion_start=start, promotion_end=end,
            ), db)
        except ValidationError:
            pass
        else:
            raise AssertionError("A reversed promotion period must be rejected")
    finally:
        db.close()
