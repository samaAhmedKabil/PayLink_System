from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.infrastructure.database.models import AuditLog, Payment, RefundRequest
from app.infrastructure.repositories.sqlalchemy_repositories import AccountRepository
from app.infrastructure.repositories.sqlalchemy_repositories import PaymentRepository
from app.application.services.wallet_service import WalletService


class RefundService:
    """Support-approved refunds for already completed payments (FR-27)."""

    def __init__(self, db: Session):
        self.db = db
        self.accounts = AccountRepository(db)
        self.payments = PaymentRepository(db)
        self.wallets = WalletService(db)

    def request(self, customer_id: int, payment_reference: str, reason: str) -> RefundRequest:
        payment = self.payments.by_reference(payment_reference)
        if not payment:
            raise NotFoundError("Payment not found")
        if payment.customer_id != customer_id:
            raise ValidationError("Payment does not belong to this customer")
        if payment.status != "Completed":
            raise ValidationError("Only completed payments can be submitted for refund")
        existing = self.db.scalar(select(RefundRequest).where(RefundRequest.payment_id == payment.id))
        if existing:
            return existing
        record = RefundRequest(
            payment_id=payment.id, customer_id=customer_id,
            reason=reason.strip(), status="pending",
        )
        self.db.add(record)
        self.db.add(AuditLog(
            actor_type="customer", actor_id=customer_id, action="refund.requested",
            entity_type="payment", entity_id=str(payment.id), reason=reason.strip(),
        ))
        self.db.commit()
        self.db.refresh(record)
        return record

    def approve(self, request_id: int, reviewer: str, review_reason: str = "Approved by support") -> RefundRequest:
        record = self.db.scalar(select(RefundRequest).where(
            RefundRequest.id == request_id
        ).with_for_update())
        if not record:
            raise NotFoundError("Refund request not found")
        if record.status != "pending":
            raise ConflictError("Refund request has already been reviewed")
        payment = self.db.get(Payment, record.payment_id)
        if not payment or payment.status != "Completed":
            raise ValidationError("Payment is no longer eligible for this refund")
        wallet = self.accounts.wallet("customer", record.customer_id, lock=True)
        if not wallet:
            raise NotFoundError("Customer wallet not found")
        refund_reference = f"REFUND-{payment.reference}"
        self.accounts.append_ledger(
            wallet.id, "refund_completed", Decimal(payment.total_amount), Decimal("0.00"),
            refund_reference, "Support-approved refund for completed payment",
        )
        record.status = "approved"
        record.reviewed_by = reviewer
        record.review_reason = review_reason
        record.reviewed_at = datetime.now(timezone.utc)
        self.db.add(AuditLog(
            actor_type="support", actor_id=None, action="refund.approved",
            entity_type="payment", entity_id=str(payment.id),
            reason=f"Refunded {payment.total_amount} EGP: {review_reason}",
        ))
        self.db.commit()
        self.db.refresh(record)
        return record

    def reject(self, request_id: int, reviewer: str, review_reason: str) -> RefundRequest:
        record = self.db.scalar(select(RefundRequest).where(
            RefundRequest.id == request_id
        ).with_for_update())
        if not record:
            raise NotFoundError("Refund request not found")
        if record.status != "pending":
            raise ConflictError("Refund request has already been reviewed")
        record.status = "rejected"
        record.reviewed_by = reviewer
        record.review_reason = review_reason
        record.reviewed_at = datetime.now(timezone.utc)
        self.db.add(AuditLog(
            actor_type="support", actor_id=None, action="refund.rejected",
            entity_type="payment", entity_id=str(record.payment_id), reason=review_reason,
        ))
        self.db.commit()
        self.db.refresh(record)
        return record
