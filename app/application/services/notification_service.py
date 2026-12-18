from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.config import settings
from app.domain.entities import PaymentEvent
from app.infrastructure.database.models import Customer, Notification
from app.infrastructure.notifications.providers import ConsoleNotificationProvider


class NotificationService:
    """Idempotent SMS/email/push notification consumer with initial attempt + 3 retries."""

    def __init__(self, session_factory, provider=None):
        self.session_factory = session_factory
        self.provider = provider or ConsoleNotificationProvider()

    def handle_payment_event(self, event: PaymentEvent) -> None:
        db: Session = self.session_factory()
        try:
            customer = db.get(Customer, event.customer_id)
            if not customer:
                return
            existing = set(db.scalars(select(Notification.channel).where(
                Notification.payment_id == event.payment_id,
                Notification.event_status == event.status,
            )).all())
            if event.status == "Completed":
                outcome = "completed successfully"
                money_note = ""
            elif event.status in {"Unknown", "SentToBiller"}:
                outcome = "still being processed; the funds remain reserved"
                money_note = " Please do not submit the payment again."
            elif event.status == "Rejected":
                outcome = "was rejected before submission"
                money_note = ""
            else:
                outcome = "was not completed; held funds were released after failure was confirmed"
                money_note = ""
            reason = f" Reason: {event.reason}." if event.reason else ""
            message = (f"PayLink payment {event.payment_id} {outcome}. Amount: "
                       f"{event.total_amount} EGP.{money_note}{reason}")
            recipients = [("sms", customer.phone), ("email", customer.email), ("push", str(customer.id))]
            for channel, recipient in recipients:
                if channel in existing:
                    continue
                record = Notification(
                    payment_id=event.payment_id, customer_id=customer.id,
                    event_status=event.status, channel=channel, recipient=recipient,
                    message=message, status="pending",
                )
                db.add(record)
                db.flush()
                delivered = False
                last_error = None
                # Initial attempt plus the three retries mandated by the brief.
                for attempt_index in range(settings.notification_max_retries + 1):
                    try:
                        self.provider.send(channel, recipient, message)
                        delivered = True
                        break
                    except Exception as exc:
                        last_error = str(exc)
                        if attempt_index < settings.notification_max_retries:
                            record.retry_count = attempt_index + 1
                record.status = "delivered" if delivered else "undelivered"
                record.last_error = last_error
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def retry_undelivered(self, limit: int = 100) -> dict:
        db: Session = self.session_factory()
        retried = delivered = 0
        try:
            rows = list(db.scalars(select(Notification).where(
                Notification.status == "undelivered"
            ).order_by(Notification.created_at).limit(min(max(limit, 1), 500))).all())
            for record in rows:
                retried += 1
                try:
                    self.provider.send(record.channel, record.recipient, record.message)
                    record.status = "delivered"
                    record.last_error = None
                    delivered += 1
                except Exception as exc:
                    record.last_error = str(exc)
            db.commit()
            return {"retried": retried, "delivered": delivered, "still_undelivered": retried - delivered}
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
