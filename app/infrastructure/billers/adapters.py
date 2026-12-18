from dataclasses import dataclass
from decimal import Decimal
from app.core.exceptions import ValidationError


@dataclass(frozen=True)
class InquiryResult:
    amount_due: Decimal
    biller_reference: str
    description: str


@dataclass(frozen=True)
class BillerResult:
    outcome: str  # confirmed, refused, accepted, unknown
    external_reference: str | None = None
    reason: str | None = None


class BaseMockBillerAdapter:
    code = "BASE"

    def __init__(self):
        self.transactions: dict[str, BillerResult] = {}

    def inquire(self, customer_identifier: str) -> InquiryResult:
        if not customer_identifier.strip():
            raise ValidationError("A biller-specific customer identifier is required")
        return InquiryResult(Decimal("100.00"), f"{self.code}-INQ-{customer_identifier}", "Mock bill inquiry")

    def pay(self, customer_identifier: str, amount: Decimal, reference: str) -> BillerResult:
        if "TIMEOUT_UNKNOWN" in customer_identifier.upper() or "TIMEOUT" in customer_identifier.upper():
            result = BillerResult("unknown", None, "Mock biller timeout")
        elif "FAIL" in customer_identifier.upper():
            result = BillerResult("refused", None, "Mock biller refused the payment")
        else:
            result = BillerResult("confirmed", f"{self.code}-{reference}", None)
        self.transactions[reference] = result
        return result

    def query_status(self, reference: str) -> BillerResult:
        return self.transactions.get(reference, BillerResult("unknown", reason="No biller status available"))


class ElectroCoAdapter(BaseMockBillerAdapter):
    """In-process ElectroCo v2 mock; HTTP deployment uses signed v2 adapter."""
    code = "ELECTROCO"

    def inquire(self, customer_identifier: str) -> InquiryResult:
        if not customer_identifier.strip():
            raise ValidationError("Meter number is required")
        return InquiryResult(Decimal("350.00"), f"ECO-{customer_identifier}", "Electricity bill")


class AquaCoAdapter(BaseMockBillerAdapter):
    code = "AQUACO"

    def inquire(self, customer_identifier: str) -> InquiryResult:
        if not customer_identifier.strip():
            raise ValidationError("Water account number is required")
        return InquiryResult(Decimal("120.00"), f"AQUA-{customer_identifier}", "Water bill")

    def pay(self, customer_identifier: str, amount: Decimal, reference: str) -> BillerResult:
        if amount > Decimal("120.00"):
            result = BillerResult("refused", None, "AquaCo rejects payments above the bill amount")
            self.transactions[reference] = result
            return result
        return super().pay(customer_identifier, amount, reference)


class TopUpNetAdapter(BaseMockBillerAdapter):
    code = "TOPUPNET"

    def inquire(self, customer_identifier: str) -> InquiryResult:
        raise ValidationError("TopUpNet is a top-up service and does not provide live inquiry")

    def pay(self, customer_identifier: str, amount: Decimal, reference: str) -> BillerResult:
        if not customer_identifier.strip():
            raise ValidationError("Mobile phone number is required")
        result = BillerResult("accepted", f"TOPUP-{reference}", "Awaiting asynchronous TopUpNet callback")
        self.transactions[reference] = result
        return result


class InternetBatchAdapter(BaseMockBillerAdapter):
    code = "NETCO"

    def inquire(self, customer_identifier: str) -> InquiryResult:
        raise ValidationError("NetCo does not support live inquiry; use daily batch processing")

    def pay(self, customer_identifier: str, amount: Decimal, reference: str) -> BillerResult:
        raise ValidationError("NetCo accepts daily payment batches, not live payment requests")


def build_default_adapters() -> dict[str, BaseMockBillerAdapter]:
    return {
        "ELECTROCO": ElectroCoAdapter(),
        "AQUACO": AquaCoAdapter(),
        "TOPUPNET": TopUpNetAdapter(),
        "NETCO": InternetBatchAdapter(),
    }
