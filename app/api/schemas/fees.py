from decimal import Decimal
from pydantic import BaseModel, Field


class FeeConfigurationUpdate(BaseModel):
    fixed_amount: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    percentage_rate: Decimal | None = Field(default=None, ge=0, max_digits=8, decimal_places=5)
    minimum_fee: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    tier_threshold: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    low_tier_fee: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    high_tier_fee: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    promotion_biller_code: str | None = None
    promotion_start: str | None = None
    promotion_end: str | None = None
    commission_rate: Decimal | None = Field(default=None, ge=0, le=1, max_digits=8, decimal_places=5)
