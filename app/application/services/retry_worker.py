from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from app.application.services.payment_service import PaymentService
from app.infrastructure.database.models import Payment, PaymentAttempt, PaymentRetry

RETRY_DELAYS_MINUTES = (5, 15)


def process_due_payment_retries(session_factory, adapters: dict, event_bus, now=None, batch_size: int = 50) -> dict:
    """Re-query Unknown payments after 1, 5 and 15 minutes, then await settlement."""
    now = now or datetime.now(timezone.utc)
    db = session_factory()
    checked = resolved = rescheduled = waiting_reconciliation = 0
    try:
        jobs = list(db.scalars(
            select(PaymentRetry).where(
                PaymentRetry.status == "pending",
                PaymentRetry.next_attempt_at <= now,
            ).order_by(PaymentRetry.next_attempt_at).limit(batch_size).with_for_update(skip_locked=True)
        ).all())
        for job in jobs:
            payment = db.get(Payment, job.payment_id)
            if not payment or payment.status != "Unknown":
                job.status = "cancelled"
                job.next_attempt_at = None
                continue
            biller = payment.biller_id
            from app.infrastructure.database.models import Biller
            biller_row = db.get(Biller, biller)
            adapter = adapters.get(biller_row.code if biller_row else "")
            checked += 1
            if not adapter or not hasattr(adapter, "query_status"):
                result = None
            else:
                try:
                    result = adapter.query_status(payment.reference)
                except Exception:
                    result = None
            db.add(PaymentAttempt(
                payment_id=payment.id, attempt_number=job.attempt_count + 2,
                request_summary=f"{biller_row.code if biller_row else 'UNKNOWN'} status re-query attempt {job.attempt_count + 1}",
                response_summary=(result.reason or result.outcome) if result else "Status query failed or unavailable",
                outcome=result.outcome if result else "query_error",
            ))
            if result and result.outcome in {"confirmed", "refused"}:
                service = PaymentService(db, adapters, event_bus)
                service.resolve_unknown_payment(payment.id, result.outcome, result.reason, result.external_reference)
                job = db.scalar(select(PaymentRetry).where(PaymentRetry.payment_id == payment.id))
                if job:
                    job.status = "resolved_success" if result.outcome == "confirmed" else "resolved_failed"
                    job.next_attempt_at = None
                db.commit()
                resolved += 1
                continue
            job.attempt_count += 1
            job.last_result = "Unknown or biller status unavailable"
            if job.attempt_count >= 3:
                job.status = "waiting_reconciliation"
                job.next_attempt_at = None
                waiting_reconciliation += 1
            else:
                delay = RETRY_DELAYS_MINUTES[job.attempt_count - 1]
                job.next_attempt_at = now + timedelta(minutes=delay)
                rescheduled += 1
        db.commit()
        return {"checked": checked, "resolved": resolved, "rescheduled": rescheduled,
                "waiting_reconciliation": waiting_reconciliation}
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
