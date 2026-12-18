from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum


class PaymentStatus(str, Enum):
    INITIATED = "Initiated"
    FUNDS_HELD = "FundsHeld"
    SENT_TO_BILLER = "SentToBiller"
    COMPLETED = "Completed"
    FAILED = "Failed"
    UNKNOWN = "Unknown"
    REJECTED = "Rejected"
    REFUNDED = "Refunded"


class ServiceType(str, Enum):
    ELECTRICITY = "electricity"
    WATER = "water"
    MOBILE = "mobile"
    INTERNET = "internet"


class OwnerType(str, Enum):
    CUSTOMER = "customer"
    AGENT = "agent"


ALLOWED_PAYMENT_TRANSITIONS: dict[PaymentStatus, set[PaymentStatus]] = {
    PaymentStatus.INITIATED: {PaymentStatus.FUNDS_HELD, PaymentStatus.REJECTED},
    PaymentStatus.FUNDS_HELD: {PaymentStatus.SENT_TO_BILLER},
    PaymentStatus.SENT_TO_BILLER: {
        PaymentStatus.COMPLETED, PaymentStatus.FAILED, PaymentStatus.UNKNOWN
    },
    PaymentStatus.UNKNOWN: {PaymentStatus.COMPLETED, PaymentStatus.FAILED},
    PaymentStatus.FAILED: {PaymentStatus.REFUNDED},
    PaymentStatus.COMPLETED: set(),
    PaymentStatus.REJECTED: set(),
    PaymentStatus.REFUNDED: set(),
}


@dataclass(frozen=True)
class WalletBalances:
    available: Decimal
    held: Decimal

    @property
    def total(self) -> Decimal:
        return self.available + self.held


@dataclass(frozen=True)
class PaymentEvent:
    payment_id: int
    customer_id: int
    biller_code: str
    status: str
    total_amount: Decimal
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    reason: str | None = None
