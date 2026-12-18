from decimal import Decimal
from pydantic import BaseModel, Field
from app.api.schemas.common import ORMModel


class BillerResponse(ORMModel):
    id: int
    code: str
    name: str
    service_type: str
    protocol: str
    active: bool


class InquiryRequest(BaseModel):
    customer_identifier: str = Field(min_length=1, max_length=100)


class InquiryResponse(BaseModel):
    biller_code: str
    amount_due: Decimal
    service_fee: Decimal
    total_amount: Decimal
    biller_reference: str
    description: str


class BillerCreate(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    service_type: str
    protocol: str
    required_input: str


class BillerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    service_type: str | None = None
    protocol: str | None = None
    active: bool | None = None
    required_input: str | None = Field(default=None, min_length=2, max_length=80)
    min_amount: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    max_amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
