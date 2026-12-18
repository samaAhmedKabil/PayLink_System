from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
import httpx
from sqlalchemy import select, func

from app.application.services.payment_service import PaymentService
from app.application.services.wallet_service import WalletService
from app.application.services.notification_service import NotificationService
from app.application.services.reconciliation_service import ReconciliationService
from app.application.services.biller_catalog_service import BillerCatalogService
from app.application.services.refund_service import RefundService
from app.application.services.configuration_service import ConfigurationService
from app.application.services.retry_worker import process_due_payment_retries
from app.core.exceptions import ConflictError
from app.domain.entities import PaymentEvent
from app.infrastructure.database.models import (
    AuditLog, CallbackReceipt, LedgerEntry, Notification, OutboxEvent, Payment, PaymentRetry,
)
from app.infrastructure.billers.adapters import BaseMockBillerAdapter, BillerResult


class AlwaysFailProvider:
    def __init__(self):
        self.calls = 0

    def send(self, channel, recipient, message):
        self.calls += 1
        raise RuntimeError("provider unavailable")


class AlwaysUnknownAdapter(BaseMockBillerAdapter):
    code = "ELECTROCO"

    def pay(self, customer_identifier, amount, reference):
        result = BillerResult("unknown", None, "Timeout in mock biller")
        self.transactions[reference] = result
        return result

    def query_status(self, reference):
        return BillerResult("unknown", reason="Still unknown")


class RaisingTimeoutAdapter(AlwaysUnknownAdapter):
    def pay(self, customer_identifier, amount, reference):
        raise httpx.ReadTimeout("Mock ElectroCo response exceeded 10-second timeout")


class ResolveOnQueryAdapter(AlwaysUnknownAdapter):
    def query_status(self, reference):
        return BillerResult("confirmed", f"ECO-{reference}")


def create_payment(factory, adapters, bus, customer_id, key="payment-key-001", biller="ELECTROCO", identifier="METER-100", amount="350.00"):
    db = factory()
    try:
        return PaymentService(db, adapters, bus).create_payment(
            customer_id=customer_id,
            biller_code=biller,
            customer_identifier=identifier,
            amount=Decimal(amount),
            idempotency_key=key,
        )
    finally:
        db.close()


def test_hard_case_1_duplicate_request_returns_original_without_second_charge(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    first = create_payment(db_factory, adapters, event_bus, customer_id)
    second = create_payment(db_factory, adapters, event_bus, customer_id)
    db = db_factory()
    try:
        assert second.id == first.id
        assert db.scalar(select(func.count(LedgerEntry.id)).where(
            LedgerEntry.reference == first.reference, LedgerEntry.transaction_type == "capture"
        )) == 1
        balances = WalletService(db).get_balances("customer", customer_id)
        assert balances.available == Decimal("647.50")
        assert balances.held == Decimal("0.00")
    finally:
        db.close()


def test_hard_case_2_twelve_second_timeout_becomes_unknown_and_keeps_hold(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    adapters["ELECTROCO"] = RaisingTimeoutAdapter()
    payment = create_payment(db_factory, adapters, event_bus, customer_id, identifier="METER-TIMEOUT")
    db = db_factory()
    try:
        assert payment.status == "Unknown"
        balances = WalletService(db).get_balances("customer", customer_id)
        assert balances.available == Decimal("647.50")
        assert balances.held == Decimal("352.50")
        retry = db.scalar(select(PaymentRetry).where(PaymentRetry.payment_id == payment.id))
        assert retry.status == "pending"
        assert retry.next_attempt_at is not None
    finally:
        db.close()


def test_hard_case_3_aquaco_refusal_releases_hold_and_refunds(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    payment = create_payment(db_factory, adapters, event_bus, customer_id,
                             key="aquaco-fail-001", biller="AQUACO", identifier="ACCOUNT-1", amount="121.00")
    db = db_factory()
    try:
        assert payment.status == "Refunded"
        balances = WalletService(db).get_balances("customer", customer_id)
        assert balances.available == Decimal("1000.00")
        assert balances.held == Decimal("0.00")
        assert payment.failure_reason
    finally:
        db.close()


def test_hard_case_4_second_simultaneous_style_payment_is_rejected_without_negative_balance(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    db = db_factory()
    try:
        WalletService(db).top_up("customer", customer_id, Decimal("-395.00"))
    except Exception:
        # top-up intentionally rejects negative values; instead add a ledger correction
        from app.infrastructure.repositories.sqlalchemy_repositories import AccountRepository
        repo = AccountRepository(db)
        wallet = repo.wallet("customer", customer_id, lock=True)
        repo.append_ledger(wallet.id, "test_adjustment", Decimal("-395.00"), Decimal("0.00"), "TEST-ADJ", "Set test balance to one payment total")
        db.commit()
    finally:
        db.close()
    first = create_payment(db_factory, adapters, event_bus, customer_id, key="concurrent-001", amount="600.00")
    second = create_payment(db_factory, adapters, event_bus, customer_id, key="concurrent-002", amount="600.00")
    db = db_factory()
    try:
        statuses = {first.status, second.status}
        assert "Completed" in statuses
        assert "Rejected" in statuses
        balances = WalletService(db).get_balances("customer", customer_id)
        assert balances.available >= Decimal("0.00")
        assert balances.held >= Decimal("0.00")
    finally:
        db.close()


def test_hard_case_5_notification_outage_retries_three_times_then_marks_undelivered(db_factory, customer_and_wallet):
    customer_id, _ = customer_and_wallet
    provider = AlwaysFailProvider()
    service = NotificationService(db_factory, provider)
    event = PaymentEvent(1, customer_id, "ELECTROCO", "Completed", Decimal("352.50"))
    service.handle_payment_event(event)
    db = db_factory()
    try:
        records = list(db.scalars(select(Notification).where(Notification.payment_id == 1)).all())
        assert len(records) == 3
        assert {item.channel for item in records} == {"sms", "email", "push"}
        assert all(item.status == "undelivered" for item in records)
        assert all(item.retry_count == 3 for item in records)
        assert provider.calls == 12  # four attempts per channel: initial + three retries
    finally:
        db.close()


def test_hard_case_6_duplicate_topupnet_callback_is_ignored(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    payment = create_payment(db_factory, adapters, event_bus, customer_id,
                             key="topup-duplicate-001", biller="TOPUPNET", identifier="01012345678", amount="100.00")
    db = db_factory()
    try:
        service = PaymentService(db, adapters, event_bus)
        first = service.process_topupnet_callback(payment.reference, "success", "TOPUP-REF-1", "callback-unique-1")
        after_first = WalletService(db).get_balances("customer", customer_id)
        second = service.process_topupnet_callback(payment.reference, "success", "TOPUP-REF-1", "callback-unique-1")
        after_second = WalletService(db).get_balances("customer", customer_id)
        assert first.status == second.status == "Completed"
        assert after_first == after_second
        assert db.scalar(select(func.count(CallbackReceipt.id)).where(CallbackReceipt.callback_id == "callback-unique-1")) == 1
        assert db.scalar(select(func.count(AuditLog.id)).where(
            AuditLog.action == "callback.duplicate_ignored"
        )) >= 1
    finally:
        db.close()


def test_hard_case_7_settlement_mismatch_is_flagged(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    payment = create_payment(db_factory, adapters, event_bus, customer_id, key="settlement-001")
    db = db_factory()
    try:
        result = ReconciliationService(db).reconcile("ELECTROCO", [{
            "external_reference": payment.external_reference,
            "amount": "999.00",
            "status": "paid",
        }])
        assert result["matched"] == 0
        assert result["discrepancies"]
        assert "Amount mismatch" in result["discrepancies"][0]["reason"]
    finally:
        db.close()


def test_hard_case_8_new_biller_is_added_through_catalog_and_adapter_only(db_factory, customer_and_wallet, adapters, event_bus):
    db = db_factory()
    try:
        adapters["NEWPOWER"] = BaseMockBillerAdapter()
        adapters["NEWPOWER"].code = "NEWPOWER"
        biller = BillerCatalogService(db, adapters).create_biller(
            "NEWPOWER", "New Power", "electricity", "REST/JSON", "meter_number"
        )
        assert biller.code == "NEWPOWER"
        assert "NEWPOWER" in adapters
    finally:
        db.close()


def test_unknown_retry_schedule_uses_one_five_and_fifteen_minute_windows(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    adapters["ELECTROCO"] = AlwaysUnknownAdapter()
    payment = create_payment(db_factory, adapters, event_bus, customer_id, key="retry-schedule-001", identifier="METER-TIMEOUT")
    db = db_factory()
    try:
        job = db.scalar(select(PaymentRetry).where(PaymentRetry.payment_id == payment.id))
        now = datetime.now(timezone.utc) + timedelta(minutes=2)
        result = process_due_payment_retries(db_factory, adapters, event_bus, now=now)
        assert result["rescheduled"] == 1
        db.refresh(job)
        assert job.attempt_count == 1
        assert job.status == "pending"
        next_at = job.next_attempt_at
        if next_at.tzinfo is None:
            next_at = next_at.replace(tzinfo=timezone.utc)
        assert next_at >= now + timedelta(minutes=4)
        later = now + timedelta(minutes=6)
        process_due_payment_retries(db_factory, adapters, event_bus, now=later)
        db.refresh(job)
        assert job.attempt_count == 2
        final_check = later + timedelta(minutes=16)
        result = process_due_payment_retries(db_factory, adapters, event_bus, now=final_check)
        db.refresh(job)
        assert job.status == "waiting_reconciliation"
    finally:
        db.close()


def test_unknown_retry_can_resolve_payment_after_biller_requery(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    adapters["ELECTROCO"] = AlwaysUnknownAdapter()
    payment = create_payment(db_factory, adapters, event_bus, customer_id, key="retry-resolution-001", identifier="METER-TIMEOUT")
    adapters["ELECTROCO"] = ResolveOnQueryAdapter()
    db = db_factory()
    try:
        job = db.scalar(select(PaymentRetry).where(PaymentRetry.payment_id == payment.id))
        result = process_due_payment_retries(db_factory, adapters, event_bus,
            now=datetime.now(timezone.utc) + timedelta(minutes=2))
        refreshed = db.get(Payment, payment.id)
        assert result["resolved"] == 1
        assert refreshed.status == "Completed"
        balances = WalletService(db).get_balances("customer", customer_id)
        assert balances.held == Decimal("0.00")
        db.refresh(job)
        assert job.status == "resolved_success"
    finally:
        db.close()


def test_fr27_completed_payment_refund_requires_support_approval(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    payment = create_payment(db_factory, adapters, event_bus, customer_id, key="refund-feature-001")
    db = db_factory()
    try:
        service = RefundService(db)
        request = service.request(customer_id, payment.reference, "The bill was paid but service was not restored")
        assert request.status == "pending"
        approved = service.approve(request.id, "support-operator", "Verified biller-side issue")
        assert approved.status == "approved"
        balances = WalletService(db).get_balances("customer", customer_id)
        assert balances.available == Decimal("1000.00")
        assert balances.held == Decimal("0.00")
        with pytest.raises(ConflictError):
            service.approve(request.id, "support-operator", "Duplicate approval")
    finally:
        db.close()


def test_fr24_admin_can_change_payment_limit_without_redeployment(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    db = db_factory()
    try:
        ConfigurationService(db).update("basic_daily_limit", "100.00")
    finally:
        db.close()
    payment = create_payment(db_factory, adapters, event_bus, customer_id,
                             key="dynamic-limit-001", amount="350.00")
    assert payment.status == "Rejected"
    assert "Daily payment limit" in payment.failure_reason


def test_outbox_event_is_persisted_and_dispatched(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    payment = create_payment(db_factory, adapters, event_bus, customer_id, key="outbox-001")
    db = db_factory()
    try:
        row = db.scalar(select(OutboxEvent).where(OutboxEvent.aggregate_id == str(payment.id)))
        assert row is not None
        assert row.status == "dispatched"
        assert row.attempts >= 1
    finally:
        db.close()


def test_settlement_paid_row_resolves_unknown_payment_and_captures_hold(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    adapters["ELECTROCO"] = AlwaysUnknownAdapter()
    payment = create_payment(
        db_factory, adapters, event_bus, customer_id,
        key="settlement-resolve-paid-001", identifier="METER-UNKNOWN-SETTLEMENT",
    )
    assert payment.status == "Unknown"

    db = db_factory()
    try:
        result = ReconciliationService(db, adapters, event_bus).reconcile("ELECTROCO", [{
            "payment_reference": payment.reference,
            "amount": "350.00",
            "status": "paid",
        }])
        refreshed = db.get(Payment, payment.id)
        balances = WalletService(db).get_balances("customer", customer_id)
        retry = db.scalar(select(PaymentRetry).where(PaymentRetry.payment_id == payment.id))
        assert result["unknown_resolved_completed"] == 1
        assert refreshed.status == "Completed"
        assert balances.available == Decimal("647.50")
        assert balances.held == Decimal("0.00")
        assert retry.status == "resolved_success"
    finally:
        db.close()


def test_unknown_payment_absent_from_authoritative_settlement_is_failed_and_refunded(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    adapters["ELECTROCO"] = AlwaysUnknownAdapter()
    payment = create_payment(
        db_factory, adapters, event_bus, customer_id,
        key="settlement-resolve-missing-001", identifier="METER-MISSING-SETTLEMENT",
    )
    assert payment.status == "Unknown"

    db = db_factory()
    try:
        result = ReconciliationService(db, adapters, event_bus).reconcile("ELECTROCO", [])
        refreshed = db.get(Payment, payment.id)
        balances = WalletService(db).get_balances("customer", customer_id)
        retry = db.scalar(select(PaymentRetry).where(PaymentRetry.payment_id == payment.id))
        assert result["unknown_resolved_failed"] == 1
        assert any("absent from the settlement file" in row["reason"] for row in result["discrepancies"])
        assert refreshed.status == "Refunded"
        assert balances.available == Decimal("1000.00")
        assert balances.held == Decimal("0.00")
        assert retry.status == "resolved_failed"
    finally:
        db.close()


def test_reconciliation_csv_accepts_payment_reference_for_unknown_payment(db_factory, customer_and_wallet, adapters, event_bus):
    customer_id, _ = customer_and_wallet
    adapters["ELECTROCO"] = AlwaysUnknownAdapter()
    payment = create_payment(
        db_factory, adapters, event_bus, customer_id,
        key="settlement-csv-reference-001", identifier="METER-CSV-SETTLEMENT",
    )
    db = db_factory()
    try:
        result = ReconciliationService(db, adapters, event_bus).reconcile_csv(
            "ELECTROCO", f"payment_reference,amount,status\n{payment.reference},350.00,paid\n"
        )
        assert result["unknown_resolved_completed"] == 1
        assert db.get(Payment, payment.id).status == "Completed"
    finally:
        db.close()
