from datetime import datetime
from pydantic import BaseModel, Field


class RefundRequestCreate(BaseModel):
    customer_id: int = Field(gt=0)
    payment_reference: str = Field(min_length=4, max_length=64)
    reason: str = Field(min_length=5, max_length=1000)


class RefundReview(BaseModel):
    reviewer: str = Field(min_length=2, max_length=100)
    reason: str = Field(min_length=3, max_length=1000)


class RefundRequestResponse(BaseModel):
    id: int
    payment_id: int
    customer_id: int
    reason: str
    status: str
    reviewed_by: str | None
    review_reason: str | None
    requested_at: datetime
    reviewed_at: datetime | None

    model_config = {"from_attributes": True}
