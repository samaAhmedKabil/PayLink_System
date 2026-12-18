from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.exceptions import NotFoundError
from app.domain.fee_strategies import FixedFeeStrategy, PercentageFeeStrategy, TieredFeeStrategy
from app.infrastructure.database.models import FeeConfiguration

CENT = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


class FeeService:
    """Applies the configured fee strategy, with promotions taking precedence."""

    def __init__(self, db: Session, strategies=None):
        self.db = db
        self.strategies = strategies or {
            "fixed": FixedFeeStrategy(),
            "percentage": PercentageFeeStrategy(),
            "tiered": TieredFeeStrategy(),
        }

    def calculate(self, service_type: str, amount: Decimal, biller_code: str) -> Decimal:
        rule = self.db.scalar(select(FeeConfiguration).where(FeeConfiguration.service_type == service_type))
        if not rule:
            raise NotFoundError(f"Fee configuration missing for service type: {service_type}")
        now = datetime.now(timezone.utc)
        promotion_start = rule.promotion_start
        promotion_end = rule.promotion_end
        # SQLite drops timezone metadata for DateTime(timezone=True); treat its
        # stored naive values as UTC so local tests match PostgreSQL semantics.
        if promotion_start and promotion_start.tzinfo is None:
            promotion_start = promotion_start.replace(tzinfo=timezone.utc)
        if promotion_end and promotion_end.tzinfo is None:
            promotion_end = promotion_end.replace(tzinfo=timezone.utc)
        if (
            rule.promotion_biller_code == biller_code.upper()
            and promotion_start and promotion_end
            and promotion_start <= now <= promotion_end
        ):
            return Decimal("0.00")
        strategy = self.strategies.get(rule.fee_type)
        if strategy is None:
            raise NotFoundError(f"Unsupported fee rule: {rule.fee_type}")
        return strategy.calculate(rule, amount)
