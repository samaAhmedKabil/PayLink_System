from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ValidationError
from app.application.services.configuration_service import config_value
from app.infrastructure.database.models import Customer, Payment


@dataclass
class FraudCheckContext:
    db: Session
    customer: Customer
    amount: Decimal
    now: datetime


class FraudRule:
    """Chain of Responsibility base class for one fraud rule."""

    def __init__(self, next_rule: "FraudRule | None" = None):
        self.next_rule = next_rule

    def check(self, context: FraudCheckContext) -> None:
        raise NotImplementedError

    def handle(self, context: FraudCheckContext) -> None:
        self.check(context)
        if self.next_rule:
            self.next_rule.handle(context)


class BlockedAccountRule(FraudRule):
    def check(self, context: FraudCheckContext) -> None:
        blocked_until = context.customer.blocked_until
        if blocked_until and blocked_until.tzinfo is None:
            blocked_until = blocked_until.replace(tzinfo=timezone.utc)
        if context.customer.is_blocked or (blocked_until and blocked_until > context.now):
            raise ValidationError("Customer account is blocked")


class DailyLimitRule(FraudRule):
    def check(self, context: FraudCheckContext) -> None:
        verification_key = "verified_daily_limit" if context.customer.verification_level == "verified" else "basic_daily_limit"
        fallback = settings.verified_daily_limit if context.customer.verification_level == "verified" else settings.basic_daily_limit
        daily_limit = Decimal(config_value(context.db, verification_key, fallback))
        start_of_day = context.now.replace(hour=0, minute=0, second=0, microsecond=0)
        daily_total = context.db.scalar(
            select(func.coalesce(func.sum(Payment.total_amount), 0)).where(
                Payment.customer_id == context.customer.id,
                Payment.created_at >= start_of_day,
                Payment.status.in_(["FundsHeld", "SentToBiller", "Completed", "Unknown"]),
            )
        ) or Decimal("0.00")
        if Decimal(daily_total) + context.amount > daily_limit:
            raise ValidationError(f"Daily payment limit of {daily_limit} EGP exceeded")


class VelocityRule(FraudRule):
    def check(self, context: FraudCheckContext) -> None:
        db = context.db
        window_seconds = int(config_value(db, "velocity_window_seconds", str(settings.velocity_window_seconds)))
        allowed_count = int(config_value(db, "velocity_payment_count", str(settings.velocity_payment_count)))
        block_minutes = int(config_value(db, "velocity_block_minutes", str(settings.velocity_block_minutes)))
        window_start = context.now - timedelta(seconds=window_seconds)
        recent_count = db.scalar(
            select(func.count(Payment.id)).where(
                Payment.customer_id == context.customer.id,
                Payment.created_at >= window_start,
            )
        ) or 0
        if recent_count > allowed_count:
            context.customer.blocked_until = context.now + timedelta(minutes=block_minutes)
            db.flush()
            raise ValidationError(f"Velocity rule triggered: account blocked for {block_minutes} minutes")


class FraudService:
    """Builds and executes Blocked Account -> Daily Limit -> Velocity checks."""

    def __init__(self, db: Session, chain: FraudRule | None = None):
        self.db = db
        self.chain = chain or BlockedAccountRule(DailyLimitRule(VelocityRule()))

    def validate(self, customer: Customer, amount: Decimal) -> None:
        context = FraudCheckContext(
            db=self.db,
            customer=customer,
            amount=amount,
            now=datetime.now(timezone.utc),
        )
        self.chain.handle(context)
