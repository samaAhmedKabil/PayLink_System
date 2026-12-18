import hashlib
import hmac
import xml.etree.ElementTree as ET
from decimal import Decimal

import httpx

from app.core.config import settings
from app.core.exceptions import ValidationError
from app.infrastructure.billers.adapters import InquiryResult, BillerResult


class HttpElectroCoAdapter:
    code = "ELECTROCO"

    def __init__(self, base_url: str | None = None, client_factory=httpx.Client):
        self.base_url = (base_url or settings.electroco_url).rstrip("/")
        self.client_factory = client_factory

    def _sign(self, request_id: str, meter_ref: str, amount_piasters: int) -> str:
        raw = f"{request_id}:{meter_ref}:{amount_piasters}".encode()
        return hmac.new(settings.electroco_signing_secret.encode(), raw, hashlib.sha256).hexdigest()

    def inquire(self, customer_identifier: str) -> InquiryResult:
        if not customer_identifier.strip():
            raise ValidationError("Meter number is required")
        with self.client_factory(timeout=settings.biller_timeout_seconds) as client:
            response = client.post(f"{self.base_url}/v2/inquiries", json={"meter_ref": customer_identifier})
            response.raise_for_status()
            data = response.json()
        amount = Decimal(int(data["due_piasters"])) / Decimal("100")
        return InquiryResult(amount, str(data["invoice_ref"]), str(data.get("description", "Electricity bill")))

    def pay(self, customer_identifier: str, amount: Decimal, reference: str) -> BillerResult:
        amount_piasters = int((amount * 100).to_integral_exact())
        payload = {
            "meter_ref": customer_identifier,
            "amount_piasters": amount_piasters,
            "request_id": reference,
            "signature": self._sign(reference, customer_identifier, amount_piasters),
        }
        with self.client_factory(timeout=settings.biller_timeout_seconds) as client:
            response = client.post(f"{self.base_url}/v2/payments", json=payload)
            response.raise_for_status()
            data = response.json()
        status = data.get("status")
        return BillerResult(
            "confirmed" if status == "paid" else "refused" if status == "refused" else "unknown",
            data.get("transaction_ref"), data.get("reason"),
        )

    def query_status(self, reference: str) -> BillerResult:
        with self.client_factory(timeout=settings.biller_timeout_seconds) as client:
            response = client.get(f"{self.base_url}/v2/status/{reference}")
            response.raise_for_status()
            data = response.json()
        status = data.get("status")
        return BillerResult(
            "confirmed" if status == "paid" else "refused" if status == "refused" else "unknown",
            data.get("transaction_ref"), data.get("reason"),
        )


class HttpAquaCoAdapter:
    code = "AQUACO"

    def __init__(self, base_url: str | None = None, client_factory=httpx.Client):
        self.base_url = (base_url or settings.aquaco_url).rstrip("/")
        self.client_factory = client_factory

    def _request(self, action: str, account: str, amount: Decimal = Decimal("0"), request_id: str = "inquiry") -> ET.Element:
        root = ET.Element("AquaCoRequest")
        for key, value in (("Action", action), ("AccountNumber", account), ("Amount", str(amount)), ("RequestId", request_id)):
            ET.SubElement(root, key).text = value
        xml = ET.tostring(root, encoding="unicode")
        with self.client_factory(timeout=settings.biller_timeout_seconds) as client:
            response = client.post(f"{self.base_url}/soap", content=xml, headers={"Content-Type": "application/xml"})
            response.raise_for_status()
        try:
            return ET.fromstring(response.text)
        except ET.ParseError as exc:
            raise ValidationError("AquaCo returned malformed XML") from exc

    def inquire(self, customer_identifier: str) -> InquiryResult:
        if not customer_identifier.strip():
            raise ValidationError("Water account number is required")
        root = self._request("inquiry", customer_identifier)
        if root.findtext("Status") != "OK":
            raise ValidationError(root.findtext("Message", "AquaCo inquiry failed"))
        return InquiryResult(Decimal(root.findtext("AmountDue", "0")), root.findtext("BillerReference", ""), "Water bill")

    def pay(self, customer_identifier: str, amount: Decimal, reference: str) -> BillerResult:
        root = self._request("payment", customer_identifier, amount, reference)
        if root.findtext("Status") == "PAID":
            return BillerResult("confirmed", root.findtext("TransactionReference"))
        return BillerResult("refused", reason=root.findtext("Message", "AquaCo refused payment"))

    def query_status(self, reference: str) -> BillerResult:
        with self.client_factory(timeout=settings.biller_timeout_seconds) as client:
            response = client.get(f"{self.base_url}/status/{reference}")
            response.raise_for_status()
            data = response.json()
        status = data.get("status")
        return BillerResult("confirmed" if status == "paid" else "refused" if status == "refused" else "unknown", data.get("transaction_ref"), data.get("reason"))


class HttpTopUpNetAdapter:
    code = "TOPUPNET"

    def __init__(self, base_url: str | None = None, client_factory=httpx.Client):
        self.base_url = (base_url or settings.topupnet_url).rstrip("/")
        self.client_factory = client_factory

    def inquire(self, customer_identifier: str):
        raise ValidationError("TopUpNet does not provide live bill inquiry")

    def pay(self, customer_identifier: str, amount: Decimal, reference: str) -> BillerResult:
        payload = {"phone_number": customer_identifier, "amount": str(amount), "request_id": reference}
        with self.client_factory(timeout=settings.biller_timeout_seconds) as client:
            response = client.post(f"{self.base_url}/v1/topups", json=payload)
            response.raise_for_status()
            data = response.json()
        return BillerResult("accepted" if data.get("status") == "accepted" else "unknown", data.get("transaction_ref"), "Awaiting asynchronous callback")

    def query_status(self, reference: str) -> BillerResult:
        with self.client_factory(timeout=settings.biller_timeout_seconds) as client:
            response = client.get(f"{self.base_url}/v1/status/{reference}")
            response.raise_for_status()
            data = response.json()
        status = data.get("status")
        return BillerResult("confirmed" if status == "paid" else "refused" if status == "refused" else "unknown", data.get("transaction_ref"), data.get("reason"))


def build_http_adapters():
    from app.infrastructure.billers.factory import BillerAdapterFactory
    return BillerAdapterFactory.create("http")
