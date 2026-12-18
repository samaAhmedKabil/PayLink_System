from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, Field
from app.api.schemas.common import ORMModel


class PaymentCreate(BaseModel):
    customer_id: int = Field(gt=0)
    biller_code: str = Field(min_length=2, max_length=40)
    customer_identifier: str = Field(min_length=1, max_length=100)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    idempotency_key: str = Field(min_length=8, max_length=100)
    agent_id: int | None = Field(default=None, gt=0)


class PaymentResponse(ORMModel):
    id: int
    reference: str
    customer_id: int
    agent_id: int | None
    biller_id: int
    service_type: str
    customer_identifier: str
    amount: Decimal
    fee: Decimal
    total_amount: Decimal
    status: str
    idempotency_key: str
    external_reference: str | None
    failure_reason: str | None


class TopUpNetCallback(BaseModel):
    payment_reference: str
    result: str = Field(pattern="^(success|failed)$")
    external_reference: str | None = None
    callback_id: str | None = Field(default=None, max_length=120)


class SettlementRow(BaseModel):
    external_reference: str | None = None
    payment_reference: str | None = None
    amount: Decimal
    status: str = "paid"


class ReconciliationRequest(BaseModel):
    biller_code: str
    rows: list[SettlementRow]
    period_start: datetime | None = None
    period_end: datetime | None = None
    complete: bool = False
