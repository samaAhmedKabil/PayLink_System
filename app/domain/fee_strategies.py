from decimal import Decimal, ROUND_HALF_UP
from typing import Protocol



CENT = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


class FeeStrategy(Protocol):
    """Strategy interface for a biller's fee calculation algorithm."""

    def calculate(self, rule, amount: Decimal) -> Decimal: ...


class FixedFeeStrategy:
    def calculate(self, rule, amount: Decimal) -> Decimal:
        return money(Decimal(rule.fixed_amount))


class PercentageFeeStrategy:
    def calculate(self, rule, amount: Decimal) -> Decimal:
        percentage_fee = money(amount * Decimal(rule.percentage_rate))
        minimum_fee = money(Decimal(rule.minimum_fee))
        return max(percentage_fee, minimum_fee)


class TieredFeeStrategy:
    def calculate(self, rule, amount: Decimal) -> Decimal:
        selected_fee = rule.low_tier_fee if amount <= Decimal(rule.tier_threshold) else rule.high_tier_fee
        return money(Decimal(selected_fee))
