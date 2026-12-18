from decimal import Decimal
from typing import Protocol, runtime_checkable


class InquiryResultProtocol(Protocol):
    amount_due: Decimal
    biller_reference: str
    description: str


class BillerResultProtocol(Protocol):
    outcome: str
    external_reference: str | None
    reason: str | None


@runtime_checkable
class BillerAdapter(Protocol):
    """Port implemented by each biller-specific Adapter."""

    code: str

    def inquire(self, customer_identifier: str) -> InquiryResultProtocol: ...

    def pay(self, customer_identifier: str, amount: Decimal, reference: str) -> BillerResultProtocol: ...

    def query_status(self, reference: str) -> BillerResultProtocol: ...
