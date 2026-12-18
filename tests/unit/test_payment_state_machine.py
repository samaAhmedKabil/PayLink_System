import pytest
from app.core.exceptions import InvalidTransitionError
from app.domain.state_machine import PaymentStateMachine
from app.domain.entities import PaymentStatus


def test_payment_can_move_from_initiated_to_funds_held():
    assert PaymentStateMachine.transition(PaymentStatus.INITIATED, PaymentStatus.FUNDS_HELD) == PaymentStatus.FUNDS_HELD


def test_payment_cannot_move_from_completed_to_unknown():
    with pytest.raises(InvalidTransitionError):
        PaymentStateMachine.transition(PaymentStatus.COMPLETED, PaymentStatus.UNKNOWN)


def test_unknown_payment_can_be_completed_after_confirmation():
    assert PaymentStateMachine.transition(PaymentStatus.UNKNOWN, PaymentStatus.COMPLETED) == PaymentStatus.COMPLETED
