from decimal import Decimal
import xml.etree.ElementTree as ET

import httpx

from app.infrastructure.billers.http_adapters import HttpAquaCoAdapter, HttpTopUpNetAdapter


def _factory(handler):
    def factory(**kwargs):
        return httpx.Client(transport=httpx.MockTransport(handler), **kwargs)
    return factory


def test_aquaco_adapter_sends_xml_and_parses_soap_style_response():
    captured = {}

    def handler(request: httpx.Request):
        captured["content_type"] = request.headers["content-type"]
        captured["xml"] = ET.fromstring(request.content)
        return httpx.Response(200, text="""<InquiryResponse><Status>OK</Status><AmountDue>120.00</AmountDue><BillerReference>AQ-1</BillerReference></InquiryResponse>""")

    adapter = HttpAquaCoAdapter("http://aquaco.test", client_factory=_factory(handler))
    result = adapter.inquire("ACCOUNT-1")
    assert "application/xml" in captured["content_type"]
    assert captured["xml"].findtext("Action") == "inquiry"
    assert captured["xml"].findtext("AccountNumber") == "ACCOUNT-1"
    assert result.amount_due == Decimal("120.00")
    assert result.biller_reference == "AQ-1"


def test_topupnet_adapter_accepts_async_response():
    captured = {}

    def handler(request: httpx.Request):
        import json
        captured.update(json.loads(request.content))
        return httpx.Response(202, json={"status": "accepted", "transaction_ref": "TN-REF"})

    adapter = HttpTopUpNetAdapter("http://topupnet.test", client_factory=_factory(handler))
    result = adapter.pay("01012345678", Decimal("100.00"), "PL-TOPUP-001")
    assert captured == {
        "phone_number": "01012345678",
        "amount": "100.00",
        "request_id": "PL-TOPUP-001",
    }
    assert result.outcome == "accepted"
    assert result.external_reference == "TN-REF"
