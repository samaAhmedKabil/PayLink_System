from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict


class LedgerEntryResponse(BaseModel):
    id: int
    transaction_type: str
    available_delta: Decimal
    held_delta: Decimal
    reference: str
    description: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
