from datetime import timezone
from sqlalchemy import select
from app.domain.entities import PaymentEvent
from app.infrastructure.database.models import OutboxEvent


def enqueue_payment_event(db, event: PaymentEvent) -> OutboxEvent:
    row = OutboxEvent(
        event_type="payment.status_changed",
        aggregate_id=str(event.payment_id),
        payload={
            "payment_id": event.payment_id,
            "customer_id": event.customer_id,
            "biller_code": event.biller_code,
            "status": event.status,
            "total_amount": str(event.total_amount),
            "occurred_at": event.occurred_at.isoformat(),
            "reason": event.reason,
        },
        status="pending",
        attempts=0,
    )
    db.add(row)
    db.flush()
    return row


def dispatch_outbox_once(session_factory, event_bus, batch_size: int = 100) -> int:
    """Dispatch pending events. Failed events remain pending for the next poll."""
    from datetime import datetime

    db = session_factory()
    dispatched = 0
    try:
        rows = list(db.scalars(
            select(OutboxEvent).where(OutboxEvent.status == "pending")
            .order_by(OutboxEvent.id).limit(batch_size)
            .with_for_update(skip_locked=True)
        ).all())
        for row in rows:
            payload = row.payload
            event = PaymentEvent(
                payment_id=int(payload["payment_id"]),
                customer_id=int(payload["customer_id"]),
                biller_code=str(payload["biller_code"]),
                status=str(payload["status"]),
                total_amount=__import__("decimal").Decimal(payload["total_amount"]),
                occurred_at=datetime.fromisoformat(payload["occurred_at"]),
                reason=payload.get("reason"),
            )
            row.attempts += 1
            if event_bus.publish(event):
                row.status = "dispatched"
                row.dispatched_at = datetime.now(timezone.utc)
                row.last_error = None
                dispatched += 1
            else:
                row.last_error = "One or more event handlers failed"
        db.commit()
        return dispatched
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
