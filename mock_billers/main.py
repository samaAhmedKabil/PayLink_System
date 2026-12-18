import asyncio
import hashlib
import hmac
import os
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

BILLER_CODE = os.getenv("BILLER_CODE", "ELECTROCO").upper()
ELECTROCO_SECRET = os.getenv("ELECTROCO_SIGNING_SECRET", "dev-electroco-secret-change-me")
CALLBACK_URL = os.getenv("PAYLINK_CALLBACK_URL", "http://api:8000/api/v1/callbacks/topupnet")
CALLBACK_SECRET = os.getenv("CALLBACK_SHARED_SECRET", "dev-callback-secret-change-me")
CALLBACK_DELAY = float(os.getenv("TOPUPNET_CALLBACK_DELAY_SECONDS", "120"))
CALLBACK_TWICE = os.getenv("TOPUPNET_CALLBACK_TWICE", "false").lower() == "true"

app = FastAPI(title=f"{BILLER_CODE} Mock Biller", version="2.0.0")
transactions: dict[str, dict[str, Any]] = {}


class ElectroInquiry(BaseModel):
    meter_ref: str = Field(min_length=1)


class ElectroPayment(BaseModel):
    meter_ref: str = Field(min_length=1)
    amount_piasters: int = Field(gt=0)
    request_id: str = Field(min_length=4)
    signature: str


class TopUpRequest(BaseModel):
    phone_number: str = Field(min_length=6)
    amount: Decimal = Field(gt=0)
    request_id: str = Field(min_length=4)


def _signature(request_id: str, meter_ref: str, amount_piasters: int) -> str:
    canonical = f"{request_id}:{meter_ref}:{amount_piasters}".encode()
    return hmac.new(ELECTROCO_SECRET.encode(), canonical, hashlib.sha256).hexdigest()


async def _send_topup_callback(reference: str, result: str, external_reference: str) -> None:
    await asyncio.sleep(CALLBACK_DELAY)
    transactions[reference] = {"status": "paid" if result == "success" else "refused", "transaction_ref": external_reference}
    payload = {
        "payment_reference": reference,
        "result": result,
        "external_reference": external_reference,
        "callback_id": f"{reference}-{result}-1",
    }
    async with httpx.AsyncClient(timeout=5.0) as client:
        await client.post(CALLBACK_URL, json=payload, headers={"X-Callback-Secret": CALLBACK_SECRET})
        if CALLBACK_TWICE:
            await client.post(CALLBACK_URL, json={**payload, "callback_id": f"{reference}-{result}-2"},
                              headers={"X-Callback-Secret": CALLBACK_SECRET})


@app.get("/health")
async def health():
    return {"status": "ok", "biller": BILLER_CODE}


if BILLER_CODE == "ELECTROCO":
    @app.post("/v2/inquiries")
    async def electroco_inquiry(payload: ElectroInquiry):
        if "FAIL" in payload.meter_ref.upper():
            raise HTTPException(404, "Meter not found")
        return {"due_piasters": 35000, "invoice_ref": f"ECO-{payload.meter_ref}", "description": "Electricity bill"}

    @app.post("/v2/payments")
    async def electroco_payment(payload: ElectroPayment):
        expected = _signature(payload.request_id, payload.meter_ref, payload.amount_piasters)
        if not hmac.compare_digest(payload.signature, expected):
            raise HTTPException(401, "Invalid request signature")
        if "FAIL" in payload.meter_ref.upper():
            transactions[payload.request_id] = {"status": "refused", "reason": "ElectroCo refused payment"}
            return {"status": "refused", "reason": "ElectroCo refused payment"}
        transactions[payload.request_id] = {"status": "paid", "transaction_ref": f"ECO-{payload.request_id}"}
        if "TIMEOUT" in payload.meter_ref.upper() and "UNKNOWN" not in payload.meter_ref.upper():
            await asyncio.sleep(12)
        if "TIMEOUT_UNKNOWN" in payload.meter_ref.upper():
            transactions[payload.request_id] = {"status": "unknown"}
        return transactions[payload.request_id]

    @app.get("/v2/status/{request_id}")
    async def electroco_status(request_id: str):
        return transactions.get(request_id, {"status": "unknown"})

elif BILLER_CODE == "AQUACO":
    @app.post("/soap", response_class=Response)
    async def aquaco_soap(request: Request):
        raw = await request.body()
        try:
            root = ET.fromstring(raw)
        except ET.ParseError:
            raise HTTPException(400, "Malformed SOAP-style XML")
        action = root.findtext("Action", default="").lower()
        account = root.findtext("AccountNumber", default="")
        request_id = root.findtext("RequestId", default="")
        amount_text = root.findtext("Amount", default="0")
        if not account:
            raise HTTPException(400, "AccountNumber is required")
        if "TIMEOUT" in account.upper():
            await asyncio.sleep(12)
        else:
            await asyncio.sleep(float(os.getenv("AQUACO_RESPONSE_DELAY_SECONDS", "3")))
        if action == "inquiry":
            response = ET.Element("InquiryResponse")
            ET.SubElement(response, "Status").text = "OK"
            ET.SubElement(response, "AmountDue").text = "120.00"
            ET.SubElement(response, "BillerReference").text = f"AQUA-{account}"
        elif action == "payment":
            try:
                amount = Decimal(amount_text)
            except InvalidOperation:
                raise HTTPException(400, "Invalid Amount")
            response = ET.Element("PaymentResponse")
            if "FAIL" in account.upper() or amount > Decimal("120.00"):
                ET.SubElement(response, "Status").text = "REFUSED"
                ET.SubElement(response, "ErrorCode").text = "AMOUNT_OR_ACCOUNT_REJECTED"
                ET.SubElement(response, "Message").text = "AquaCo refused payment"
                transactions[request_id] = {"status": "refused", "reason": "AquaCo refused payment"}
            else:
                ET.SubElement(response, "Status").text = "PAID"
                ET.SubElement(response, "TransactionReference").text = f"AQUA-{request_id}"
                transactions[request_id] = {"status": "paid", "transaction_ref": f"AQUA-{request_id}"}
        else:
            raise HTTPException(400, "Unsupported SOAP action")
        return Response(ET.tostring(response, encoding="unicode"), media_type="application/xml")

    @app.get("/status/{request_id}")
    async def aquaco_status(request_id: str):
        return transactions.get(request_id, {"status": "unknown"})

elif BILLER_CODE == "TOPUPNET":
    @app.post("/v1/topups", status_code=202)
    async def topupnet_payment(payload: TopUpRequest, background: BackgroundTasks):
        if "FAIL" in payload.phone_number.upper():
            result = "failed"
        else:
            result = "success"
        external = f"TOPUP-{payload.request_id}"
        transactions[payload.request_id] = {"status": "accepted", "transaction_ref": external}
        background.add_task(_send_topup_callback, payload.request_id, result, external)
        return {"status": "accepted", "transaction_ref": external}

    @app.get("/v1/status/{request_id}")
    async def topupnet_status(request_id: str):
        return transactions.get(request_id, {"status": "unknown"})

else:
    @app.post("/batch")
    async def netco_batch(request: Request):
        content = (await request.body()).decode("utf-8")
        return {"status": "received", "rows": max(0, len(content.splitlines()) - 1)}
