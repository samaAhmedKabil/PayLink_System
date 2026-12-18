import hashlib
import hmac
import json
import time
import uuid
import xml.etree.ElementTree as ET
from decimal import Decimal
from urllib.parse import quote

import httpx

from app.core.config import settings
from app.core.exceptions import ValidationError
from app.infrastructure.billers.adapters import InquiryResult, BillerResult


class HttpElectroCoAdapter:
    """ElectroCo API v2 adapter.

    Every request is signed using HMAC-SHA256 over:
        timestamp + newline + HTTP method + newline + request path + newline + body

    The signature is sent in X-Request-Signature together with X-Request-Timestamp.
    This is the mock API contract used by this coursework project; a real biller
    contract would take precedence if one were supplied by the provider.
    """

    code = "ELECTROCO"

    def __init__(self, base_url: str | None = None, client_factory=httpx.Client):
        self.base_url = (base_url or settings.electroco_url).rstrip("/")
        self.client_factory = client_factory

    def _signed_headers(self, method: str, path: str, body: bytes) -> dict[str, str]:
        timestamp = str(int(time.time()))
        canonical = b"\n".join((
            timestamp.encode("ascii"),
            method.upper().encode("ascii"),
            path.encode("utf-8"),
            body,
        ))
        signature = hmac.new(
            settings.electroco_signing_secret.encode("utf-8"),
            canonical,
            hashlib.sha256,
        ).hexdigest()
        return {
            "X-Request-Timestamp": timestamp,
            "X-Request-Signature": signature,
            "Content-Type": "application/json",
        }

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        body = (
            json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
            if payload is not None else b""
        )
        headers = self._signed_headers(method, path, body)
        with self.client_factory(timeout=settings.biller_timeout_seconds) as client:
            response = client.request(
                method.upper(), f"{self.base_url}{path}", content=body, headers=headers
            )
            response.raise_for_status()
            return response.json()

    def inquire(self, customer_identifier: str) -> InquiryResult:
        if not customer_identifier.strip():
            raise ValidationError("Meter number is required")
        path = "/v2/inquiries"
        data = self._request("POST", path, {
            "meter_ref": customer_identifier,
            "request_id": f"INQ-{uuid.uuid4().hex.upper()}",
        })
        amount = Decimal(int(data["due_piasters"])) / Decimal("100")
        return InquiryResult(
            amount,
            str(data["invoice_ref"]),
            str(data.get("description", "Electricity bill")),
        )

    def pay(self, customer_identifier: str, amount: Decimal, reference: str) -> BillerResult:
        amount_piasters = int((amount * 100).to_integral_exact())
        path = "/v2/payments"
        data = self._request("POST", path, {
            "meter_ref": customer_identifier,
            "amount_piasters": amount_piasters,
            "request_id": reference,
        })
        status = data.get("status")
        return BillerResult(
            "confirmed" if status == "paid" else "refused" if status == "refused" else "unknown",
            data.get("transaction_ref"), data.get("reason"),
        )

    def query_status(self, reference: str) -> BillerResult:
        path = f"/v2/status/{quote(reference, safe='')}"
        data = self._request("GET", path)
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
