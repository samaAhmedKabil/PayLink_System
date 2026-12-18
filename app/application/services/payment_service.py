from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError, PayLinkError, ValidationError
from app.domain.entities import PaymentEvent, PaymentStatus
from app.domain.state_machine import PaymentStateMachine
from app.infrastructure.database.models import (
    AuditLog, Biller, BillerService, CallbackReceipt, Commission,
    Customer, FeeConfiguration, Payment, PaymentAttempt, PaymentRetry,
)
from app.infrastructure.event_bus.outbox import enqueue_payment_event, dispatch_outbox_once
from app.infrastructure.repositories.sqlalchemy_repositories import AccountRepository, PaymentRepository
from app.application.services.wallet_service import WalletService
from app.application.services.fee_service import FeeService, money
from app.application.services.fraud_service import FraudService
from app.application.services.configuration_service import config_value


class PaymentService:
    def __init__(self, db: Session, adapters: dict, event_bus):
        self.db = db
        self.adapters = adapters
        self.event_bus = event_bus
        self.accounts = AccountRepository(db)
        self.payments = PaymentRepository(db)
        self.wallets = WalletService(db)
        self.fees = FeeService(db)
        self.fraud = FraudService(db)

    def _set_status(self, payment: Payment, target: PaymentStatus) -> None:
        payment.status = PaymentStateMachine.transition(payment.status, target).value
        self.db.flush()

    def _audit(self, payment: Payment, action: str, reason: str) -> None:
        self.db.add(AuditLog(
            actor_type="system", actor_id=None, action=action,
            entity_type="payment", entity_id=str(payment.id), reason=reason,
        ))

    def _queue_event(self, payment: Payment, biller_code: str, reason: str | None = None) -> None:
        event = PaymentEvent(
            payment_id=payment.id, customer_id=payment.customer_id,
            biller_code=biller_code, status=payment.status,
            total_amount=Decimal(payment.total_amount), reason=reason,
        )
        enqueue_payment_event(self.db, event)

    def _dispatch_events(self) -> None:
        # Outbox row is committed with the state change before handlers are called.
        factory = sessionmaker(bind=self.db.get_bind(), expire_on_commit=False)
        dispatch_outbox_once(factory, self.event_bus, settings.outbox_batch_size)

    def _credit_agent_commission(self, payment: Payment) -> None:
        if not payment.agent_id:
            return
        rule = self.db.scalar(select(FeeConfiguration).where(
            FeeConfiguration.service_type == payment.service_type
        ))
        rate = Decimal(rule.commission_rate) if rule else Decimal("0.40")
        commission_amount = money(Decimal(payment.fee) * rate)
        agent_wallet = self.accounts.wallet("agent", payment.agent_id, lock=True)
        if not agent_wallet:
            raise NotFoundError("Agent wallet not found")
        # Commission reference is unique per payment in normal processing; the DB unique
        # constraint on Commission.payment_id provides a second idempotency boundary.
        if not self.db.scalar(select(Commission).where(Commission.payment_id == payment.id)):
            self.accounts.append_ledger(
                agent_wallet.id, "commission", commission_amount, Decimal("0.00"),
                payment.reference, "Agent commission credited",
            )
            self.db.add(Commission(
                payment_id=payment.id, agent_id=payment.agent_id,
                amount=commission_amount, status="credited",
            ))
            self._audit(
                payment, "agent.commission_credited",
                f"Credited {commission_amount} EGP to agent {payment.agent_id}",
            )

    def create_payment(
        self, customer_id: int, biller_code: str, customer_identifier: str,
        amount: Decimal, idempotency_key: str, agent_id: int | None = None,
    ) -> Payment:
        existing = self.payments.by_idempotency(customer_id, idempotency_key)
        if existing:
            return existing

        customer = self.accounts.customer(customer_id)
        if not customer:
            raise NotFoundError("Customer not found")
        if agent_id is not None:
            agent = self.accounts.agent(agent_id)
            if not agent or not agent.is_active:
                raise NotFoundError("Active agent not found")

        biller = self.db.scalar(select(Biller).where(
            Biller.code == biller_code.upper(), Biller.active.is_(True)
        ))
        if not biller:
            raise NotFoundError("Active biller not found")

        minimum = Decimal(config_value(self.db, "min_payment_amount", settings.min_payment_amount))
        maximum = Decimal(config_value(self.db, "max_payment_amount", settings.max_payment_amount))
        if amount < minimum or amount > maximum:
            raise ValidationError(f"Payment amount must be between {minimum} and {maximum} EGP")
        service = self.db.scalar(select(BillerService).where(
            BillerService.biller_id == biller.id, BillerService.active.is_(True)
        ))
        if service and (amount < Decimal(service.min_amount) or amount > Decimal(service.max_amount)):
            raise ValidationError(
                f"Amount is outside this biller service range ({service.min_amount}–{service.max_amount} EGP)"
            )

        fee = self.fees.calculate(biller.service_type, amount, biller.code)
        total = money(amount + fee)
        reference = f"PL-{uuid4().hex[:20].upper()}"
        payment = Payment(
            reference=reference, customer_id=customer_id, agent_id=agent_id,
            biller_id=biller.id, service_type=biller.service_type,
            customer_identifier=customer_identifier, amount=amount, fee=fee,
            total_amount=total, status=PaymentStatus.INITIATED.value,
            idempotency_key=idempotency_key,
        )
        self.db.add(payment)
        try:
            self.db.flush()
        except IntegrityError:
            self.db.rollback()
            duplicate = self.payments.by_idempotency(customer_id, idempotency_key)
            if duplicate:
                return duplicate
            raise ConflictError("Could not create payment; retry with the same idempotency key")

        try:
            # Lock the customer row so daily-limit/velocity checks serialize with concurrent requests.
            customer = self.db.scalar(select(Customer).where(Customer.id == customer_id).with_for_update())
            self.fraud.validate(customer, total)
            wallet_id = self.wallets.hold("customer", customer_id, total, reference)
        except PayLinkError as exc:
            self._set_status(payment, PaymentStatus.REJECTED)
            payment.failure_reason = str(exc)
            self._audit(payment, "payment.rejected", str(exc))
            self._queue_event(payment, biller.code, str(exc))
            self.db.commit()
            self.db.refresh(payment)
            self._dispatch_events()
            return payment

        self._set_status(payment, PaymentStatus.FUNDS_HELD)
        self._set_status(payment, PaymentStatus.SENT_TO_BILLER)
        self.db.add(PaymentAttempt(
            payment_id=payment.id, attempt_number=1,
            request_summary=f"{biller.code} payment request for {amount} EGP",
            response_summary=None, outcome="sent",
        ))
        self._audit(payment, "payment.sent_to_biller", "Funds held before contacting biller")
        # Commit the hold before making a network request to the external biller.
        self.db.commit()
        self.db.refresh(payment)

        adapter = self.adapters.get(biller.code)
        if not adapter:
            return self._mark_unknown(payment, wallet_id, "No adapter registered for biller")
        try:
            result = adapter.pay(customer_identifier, amount, reference)
        except Exception as exc:
            return self._mark_unknown(payment, wallet_id, f"Biller integration error: {exc}")

        self.db.add(PaymentAttempt(
            payment_id=payment.id, attempt_number=1,
            request_summary=f"{biller.code} payment request for {amount} EGP",
            response_summary=result.reason or result.outcome, outcome=result.outcome,
        ))
        payment.external_reference = result.external_reference
        if result.outcome == "confirmed":
            self._complete(payment)
            self._audit(payment, "payment.completed", "Biller confirmed payment")
        elif result.outcome == "refused":
            self._fail_and_release(payment, result.reason or "Biller refused payment")
        elif result.outcome == "unknown":
            return self._mark_unknown(payment, wallet_id, result.reason or "Biller response timed out")
        else:
            # TopUpNet accepted an asynchronous request; funds remain held pending callback.
            self._audit(payment, "payment.accepted_pending_callback", "Awaiting asynchronous biller callback")
        self._queue_event(payment, biller.code, payment.failure_reason)
        self.db.commit()
        self.db.refresh(payment)
        self._dispatch_events()
        return payment

    def _complete(self, payment: Payment) -> None:
        wallet = self.accounts.wallet("customer", payment.customer_id, lock=True)
        if not wallet:
            raise NotFoundError("Customer wallet not found")
        self.wallets.capture(wallet.id, Decimal(payment.total_amount), payment.reference)
        self._set_status(payment, PaymentStatus.COMPLETED)
        self._credit_agent_commission(payment)
        payment.failure_reason = None

    def _fail_and_release(self, payment: Payment, reason: str) -> None:
        wallet = self.accounts.wallet("customer", payment.customer_id, lock=True)
        if not wallet:
            raise NotFoundError("Customer wallet not found")
        if payment.status in {PaymentStatus.SENT_TO_BILLER.value, PaymentStatus.UNKNOWN.value}:
            self._set_status(payment, PaymentStatus.FAILED)
        payment.failure_reason = reason
        self.wallets.release(wallet.id, Decimal(payment.total_amount), payment.reference)
        self._set_status(payment, PaymentStatus.REFUNDED)
        self._audit(payment, "payment.refunded", reason)
        retry = self.db.scalar(select(PaymentRetry).where(PaymentRetry.payment_id == payment.id))
        if retry:
            retry.status = "resolved_failed"
            retry.next_attempt_at = None

    def _mark_unknown(self, payment: Payment, wallet_id: int, reason: str) -> Payment:
        if payment.status == PaymentStatus.SENT_TO_BILLER.value:
            self._set_status(payment, PaymentStatus.UNKNOWN)
        payment.failure_reason = reason
        self._audit(payment, "payment.unknown", "Funds remain held pending biller confirmation: " + reason)
        retry = self.db.scalar(select(PaymentRetry).where(PaymentRetry.payment_id == payment.id))
        if not retry:
            self.db.add(PaymentRetry(
                payment_id=payment.id, attempt_count=0,
                next_attempt_at=datetime.now(timezone.utc) + timedelta(minutes=1),
                status="pending",
            ))
        self._queue_event(payment, self.db.get(Biller, payment.biller_id).code, reason)
        self.db.commit()
        self.db.refresh(payment)
        self._dispatch_events()
        return payment

    def process_topupnet_callback(
        self, payment_reference: str, result: str,
        external_reference: str | None = None, callback_id: str | None = None,
    ) -> Payment:
        payment_id = self.db.scalar(select(Payment.id).where(Payment.reference == payment_reference))
        if payment_id is None:
            raise NotFoundError("Payment reference not found")
        # Use the same lock order as the retry worker: retry row, then payment row.
        # This avoids a lock-order inversion if a delayed biller callback races a retry.
        self.db.scalar(select(PaymentRetry).where(
            PaymentRetry.payment_id == payment_id
        ).with_for_update())
        payment = self.db.scalar(select(Payment).where(
            Payment.id == payment_id
        ).with_for_update())
        if not payment:
            raise NotFoundError("Payment reference not found")
        normalized = result.lower()
        if normalized not in {"success", "failed"}:
            raise ValidationError("Callback result must be 'success' or 'failed'")
        callback_id = callback_id or f"{payment_reference}:{normalized}"
        receipt = self.db.scalar(select(CallbackReceipt).where(
            CallbackReceipt.biller_code == "TOPUPNET", CallbackReceipt.callback_id == callback_id
        ))
        if receipt:
            self._audit(payment, "callback.duplicate_ignored", f"Repeated callback ID ignored: {callback_id}")
            self.db.commit()
            self.db.refresh(payment)
            return payment
        self.db.add(CallbackReceipt(
            biller_code="TOPUPNET", callback_id=callback_id,
            payment_reference=payment_reference, result=normalized,
        ))
        try:
            self.db.flush()
        except IntegrityError:
            self.db.rollback()
            duplicate = self.payments.by_reference(payment_reference)
            if duplicate:
                self._audit(duplicate, "callback.duplicate_ignored", f"Concurrent duplicate callback ID ignored: {callback_id}")
                self.db.commit()
                self.db.refresh(duplicate)
                return duplicate
            raise ConflictError("Duplicate callback receipt")
        if payment.status in {PaymentStatus.COMPLETED.value, PaymentStatus.REFUNDED.value, PaymentStatus.REJECTED.value}:
            self._audit(payment, "callback.duplicate_ignored", f"Duplicate callback result: {normalized}")
            self.db.commit()
            return payment
        if payment.status not in {PaymentStatus.SENT_TO_BILLER.value, PaymentStatus.UNKNOWN.value}:
            raise ValidationError(f"Callback is not valid for payment status {payment.status}")

        if external_reference:
            payment.external_reference = external_reference
        if normalized == "success":
            self._complete(payment)
            self._audit(payment, "payment.completed", "TopUpNet callback confirmed success")
            retry = self.db.scalar(select(PaymentRetry).where(PaymentRetry.payment_id == payment.id))
            if retry:
                retry.status = "resolved_success"
                retry.next_attempt_at = None
        else:
            self._fail_and_release(payment, "TopUpNet callback reported failure")
        biller = self.db.get(Biller, payment.biller_id)
        self._queue_event(payment, biller.code if biller else "TOPUPNET", payment.failure_reason)
        self.db.commit()
        self.db.refresh(payment)
        self._dispatch_events()
        return payment

    def resolve_unknown_payment(self, payment_id: int, outcome: str, reason: str | None = None,
                                external_reference: str | None = None) -> Payment:
        payment = self.db.scalar(select(Payment).where(
            Payment.id == payment_id
        ).with_for_update())
        if not payment:
            raise NotFoundError("Payment not found")
        if payment.status != PaymentStatus.UNKNOWN.value:
            return payment
        if external_reference:
            payment.external_reference = external_reference
        if outcome == "confirmed":
            self._complete(payment)
            self._audit(payment, "payment.completed", "Biller status inquiry or settlement confirmed payment")
        elif outcome == "refused":
            self._fail_and_release(payment, reason or "Biller status inquiry or settlement confirmed refusal")
        else:
            raise ValidationError("Unknown payment can only be resolved as confirmed or refused")
        retry = self.db.scalar(select(PaymentRetry).where(PaymentRetry.payment_id == payment.id))
        if retry:
            retry.status = "resolved_success" if outcome == "confirmed" else "resolved_failed"
            retry.next_attempt_at = None
        biller = self.db.get(Biller, payment.biller_id)
        self._queue_event(payment, biller.code if biller else "UNKNOWN", payment.failure_reason)
        self.db.commit()
        self.db.refresh(payment)
        self._dispatch_events()
        return payment

    def list_customer_payments(self, customer_id: int, limit: int = 50) -> list[Payment]:
        if not self.accounts.customer(customer_id):
            raise NotFoundError("Customer not found")
        return list(self.db.scalars(
            select(Payment).where(Payment.customer_id == customer_id)
            .order_by(Payment.created_at.desc()).limit(min(max(limit, 1), 200))
        ).all())

    def get_payment(self, payment_id: int) -> Payment:
        payment = self.payments.by_id(payment_id)
        if not payment:
            raise NotFoundError("Payment not found")
        return payment

    def search_by_reference(self, reference: str) -> Payment:
        payment = self.payments.by_reference(reference)
        if not payment:
            raise NotFoundError("Payment reference not found")
        return payment
