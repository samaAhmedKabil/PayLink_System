import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from io import StringIO

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationError
from app.infrastructure.database.models import Biller, Payment, ReconciliationEvent, SettlementRecord
from app.infrastructure.event_bus.in_memory import InMemoryEventBus


class ReconciliationService:
    """Compare an authoritative biller settlement file with PayLink payments.

    A settlement row may identify a payment by the provider's external reference or
    by the PayLink request/payment reference. The latter is important when PayLink
    timed out before it received the provider's external transaction reference.
    """

    def __init__(self, db: Session, adapters: dict | None = None, event_bus=None):
        self.db = db
        self.adapters = adapters or {}
        self.event_bus = event_bus or InMemoryEventBus()

    def _find_payment(self, biller_id: int, external_reference: str | None,
                      payment_reference: str | None) -> Payment | None:
        conditions = []
        if external_reference:
            conditions.append(Payment.external_reference == external_reference)
        if payment_reference:
            conditions.append(Payment.reference == payment_reference)
        if not conditions:
            return None
        from sqlalchemy import or_
        return self.db.scalar(select(Payment).where(
            Payment.biller_id == biller_id, or_(*conditions)
        ))

    def _upsert_settlement_record(self, biller_code: str, record_reference: str,
                                  amount: Decimal, status: str,
                                  payment_id: int | None, discrepancy: str | None) -> None:
        existing = self.db.scalar(select(SettlementRecord).where(
            SettlementRecord.biller_code == biller_code,
            SettlementRecord.external_reference == record_reference,
        ))
        if existing:
            existing.amount = amount
            existing.settlement_status = status
            existing.matched_payment_id = payment_id
            existing.discrepancy = discrepancy
        else:
            self.db.add(SettlementRecord(
                biller_code=biller_code, external_reference=record_reference,
                amount=amount, settlement_status=status,
                matched_payment_id=payment_id, discrepancy=discrepancy,
            ))

    @staticmethod
    def _as_utc(value: datetime | None) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def reconcile(
        self,
        biller_code: str,
        rows: list[dict],
        *,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
        complete: bool = False,
    ) -> dict:
        """Reconcile explicit settlement rows.

        Missing-payment conclusions are only safe when the caller identifies a
        bounded settlement period and confirms that the uploaded file is complete.
        Without that declaration, explicit rows are matched, but unlisted Unknown
        payments remain held and completed payments are not reported missing.
        ``period_end`` is exclusive.
        """
        period_start = self._as_utc(period_start)
        period_end = self._as_utc(period_end)
        if (period_start is None) != (period_end is None):
            raise ValidationError("Both period_start and period_end must be supplied together")
        if period_start is not None and period_end is not None and period_start >= period_end:
            raise ValidationError("period_end must be later than period_start")
        if complete and period_start is None:
            raise ValidationError("A complete settlement requires period_start and period_end")
        biller = self.db.scalar(select(Biller).where(Biller.code == biller_code.upper()))
        if not biller:
            raise NotFoundError("Unknown biller code")

        # Import lazily to keep the service dependency direction straightforward.
        from app.application.services.payment_service import PaymentService
        payment_service = PaymentService(self.db, self.adapters, self.event_bus)

        matched = 0
        discrepancies: list[dict] = []
        settlement_keys: set[str] = set()
        represented_payment_ids: set[int] = set()
        resolved_unknown_completed = 0
        resolved_unknown_failed = 0

        for row in rows:
            external_reference = str(row.get("external_reference") or "").strip() or None
            payment_reference = str(row.get("payment_reference") or row.get("reference") or "").strip() or None
            if not external_reference and not payment_reference:
                raise ValidationError("Each settlement row must include external_reference or payment_reference")
            record_reference = external_reference or payment_reference
            if record_reference in settlement_keys:
                discrepancies.append({
                    "external_reference": record_reference,
                    "reason": "Duplicate row in settlement file",
                })
                continue
            settlement_keys.add(record_reference)

            try:
                amount = Decimal(str(row["amount"]))
            except (InvalidOperation, KeyError, TypeError) as exc:
                raise ValidationError("Settlement amount must be a valid decimal") from exc
            if not amount.is_finite() or amount < 0:
                raise ValidationError("Settlement amount must be a finite non-negative decimal")

            status = str(row.get("status", "paid")).lower()
            if status not in {"paid", "failed", "rejected"}:
                raise ValidationError("Settlement status must be paid, failed, or rejected")

            payment = self._find_payment(biller.id, external_reference, payment_reference)
            discrepancy = None
            if not payment:
                discrepancy = "Settlement entry has no matching PayLink payment"
            else:
                payment_created_at = self._as_utc(payment.created_at)
                if period_start and period_end and not (period_start <= payment_created_at < period_end):
                    discrepancy = "Matched payment is outside the declared settlement period"
                else:
                    represented_payment_ids.add(payment.id)
                if discrepancy is None and Decimal(payment.amount) != amount:
                    discrepancy = f"Amount mismatch: PayLink={payment.amount}, settlement={amount}"
                elif status == "paid" and payment.status in {"Failed", "Refunded", "Rejected"}:
                    discrepancy = f"Settlement says paid but PayLink status is {payment.status}"
                elif status in {"failed", "rejected"} and payment.status == "Completed":
                    discrepancy = "Settlement says failed but PayLink records a completed payment"

                if discrepancy is None and payment.status == "Unknown":
                    # Unknown is resolved only by authoritative settlement evidence.
                    if status == "paid":
                        payment_service.resolve_unknown_payment(
                            payment.id, "confirmed", external_reference=external_reference
                        )
                        resolved_unknown_completed += 1
                    else:
                        payment_service.resolve_unknown_payment(
                            payment.id, "refused", "Settlement file confirms no successful payment"
                        )
                        resolved_unknown_failed += 1

            self._upsert_settlement_record(
                biller.code, record_reference, amount, status,
                payment.id if payment else None, discrepancy,
            )
            if discrepancy:
                discrepancies.append({"external_reference": record_reference, "reason": discrepancy})
            else:
                matched += 1

        missing: list[Payment] = []
        unknown_not_resolved = 0
        if complete:
            # Absence is meaningful only within the declared, complete settlement
            # period. Unknown payments outside that period are deliberately untouched.
            unknown_payments = list(self.db.scalars(select(Payment).where(
                Payment.biller_id == biller.id,
                Payment.status == "Unknown",
                Payment.created_at >= period_start,
                Payment.created_at < period_end,
            )).all())
            for payment in unknown_payments:
                if payment.id in represented_payment_ids:
                    continue
                payment_service.resolve_unknown_payment(
                    payment.id, "refused", "Payment was absent from the authoritative complete settlement file"
                )
                resolved_unknown_failed += 1
                discrepancies.append({
                    "external_reference": payment.external_reference or payment.reference,
                    "reason": "Unknown payment was absent from the complete settlement period; held funds released",
                })

            # Flag completed PayLink payments in this period that the biller omitted.
            completed = list(self.db.scalars(select(Payment).where(
                Payment.biller_id == biller.id,
                Payment.status == "Completed",
                Payment.created_at >= period_start,
                Payment.created_at < period_end,
                Payment.external_reference.is_not(None),
            )).all())
            missing = [
                payment for payment in completed
                if payment.external_reference not in settlement_keys
                and payment.reference not in settlement_keys
            ]
            for payment in missing:
                reason = "Completed PayLink payment is missing from the complete settlement file"
                discrepancies.append({"external_reference": payment.external_reference, "reason": reason})
                self._upsert_settlement_record(
                    biller.code, str(payment.external_reference), Decimal(payment.amount),
                    "missing", payment.id, reason,
                )
        else:
            unknown_not_resolved = len(self.db.scalars(select(Payment.id).where(
                Payment.biller_id == biller.id,
                Payment.status == "Unknown",
            )).all())

        self.db.commit()
        return {
            "biller_code": biller.code,
            "records_processed": len(rows),
            "matched": matched,
            "missing_from_settlement": len(missing),
            "unknown_resolved_completed": resolved_unknown_completed,
            "unknown_resolved_failed": resolved_unknown_failed,
            "unknown_left_held_pending_complete_settlement": unknown_not_resolved,
            "complete_settlement": complete,
            "period_start": period_start.isoformat() if period_start else None,
            "period_end_exclusive": period_end.isoformat() if period_end else None,
            "discrepancies": discrepancies,
        }

    def reconcile_csv(
        self, biller_code: str, content: str, *,
        period_start: datetime | None = None,
        period_end: datetime | None = None,
        complete: bool = False,
    ) -> dict:
        reader = csv.DictReader(StringIO(content))
        fields = set(reader.fieldnames or [])
        if "amount" not in fields or not ({"external_reference", "payment_reference", "reference"} & fields):
            raise ValidationError(
                "CSV must contain amount and either external_reference or payment_reference columns"
            )
        return self.reconcile(
            biller_code, list(reader), period_start=period_start,
            period_end=period_end, complete=complete,
        )


class ReconciliationEventConsumer:
    """Idempotent Observer that persists payment events for reconciliation history."""

    def __init__(self, session_factory):
        self.session_factory = session_factory

    def handle_payment_event(self, event) -> None:
        db = self.session_factory()
        try:
            existing = db.scalar(select(ReconciliationEvent).where(
                ReconciliationEvent.payment_id == event.payment_id,
                ReconciliationEvent.event_status == event.status,
            ))
            if existing:
                return
            db.add(ReconciliationEvent(
                payment_id=event.payment_id,
                biller_code=event.biller_code,
                event_status=event.status,
                total_amount=event.total_amount,
                event_occurred_at=event.occurred_at,
            ))
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
