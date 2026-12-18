from decimal import Decimal
from pydantic import BaseModel, Field


class TopUpRequest(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)


class WalletResponse(BaseModel):
    owner_type: str
    owner_id: int
    available_balance: Decimal
    held_balance: Decimal
    total_balance: Decimal
