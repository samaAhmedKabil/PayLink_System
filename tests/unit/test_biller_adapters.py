from decimal import Decimal
from app.infrastructure.billers.adapters import (
    AquaCoAdapter, ElectroCoAdapter, TopUpNetAdapter,
)


def test_electroco_inquiry_returns_mock_bill_amount():
    result = ElectroCoAdapter().inquire("METER-100")
    assert result.amount_due == Decimal("350.00")


def test_aquaco_refuses_payment_above_bill_amount():
    result = AquaCoAdapter().pay("WATER-100", Decimal("150.00"), "PAY-1")
    assert result.outcome == "refused"


def test_topupnet_returns_accepted_for_callback_flow():
    result = TopUpNetAdapter().pay("01012345678", Decimal("100.00"), "PAY-2")
    assert result.outcome == "accepted"
