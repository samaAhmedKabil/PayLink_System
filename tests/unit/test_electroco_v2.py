import hashlib
import hmac
from decimal import Decimal

import httpx

from app.infrastructure.billers.http_adapters import HttpElectroCoAdapter


def test_electroco_v2_converts_egp_to_piasters_and_signs_request(monkeypatch):
    monkeypatch.setattr("app.infrastructure.billers.http_adapters.settings.electroco_signing_secret", "test-secret")
    captured = {}

    def handler(request: httpx.Request):
        captured.update(__import__("json").loads(request.content))
        return httpx.Response(200, json={"status": "paid", "transaction_ref": "ECO-REF"})

    def factory(**kwargs):
        return httpx.Client(transport=httpx.MockTransport(handler), **kwargs)

    adapter = HttpElectroCoAdapter("http://electroco.test", client_factory=factory)
    result = adapter.pay("METER-9", Decimal("350.00"), "PL-REFERENCE-123")

    expected = hmac.new(b"test-secret", b"PL-REFERENCE-123:METER-9:35000", hashlib.sha256).hexdigest()
    assert captured["amount_piasters"] == 35000
    assert captured["meter_ref"] == "METER-9"
    assert captured["signature"] == expected
    assert result.outcome == "confirmed"
