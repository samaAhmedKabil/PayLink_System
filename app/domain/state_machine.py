from abc import ABC
from app.core.exceptions import InvalidTransitionError
from app.domain.entities import PaymentStatus


class PaymentState(ABC):
    """Base state in the Payment State pattern."""

    status: PaymentStatus
    allowed_next: frozenset[PaymentStatus] = frozenset()

    def transition_to(self, target: PaymentStatus) -> PaymentStatus:
        if target not in self.allowed_next:
            raise InvalidTransitionError(
                f"Illegal payment transition: {self.status.value} -> {target.value}"
            )
        return target


class InitiatedState(PaymentState):
    status = PaymentStatus.INITIATED
    allowed_next = frozenset({PaymentStatus.FUNDS_HELD, PaymentStatus.REJECTED})


class FundsHeldState(PaymentState):
    status = PaymentStatus.FUNDS_HELD
    allowed_next = frozenset({PaymentStatus.SENT_TO_BILLER})


class SentToBillerState(PaymentState):
    status = PaymentStatus.SENT_TO_BILLER
    allowed_next = frozenset({PaymentStatus.COMPLETED, PaymentStatus.FAILED, PaymentStatus.UNKNOWN})


class CompletedState(PaymentState):
    status = PaymentStatus.COMPLETED


class FailedState(PaymentState):
    status = PaymentStatus.FAILED
    allowed_next = frozenset({PaymentStatus.REFUNDED})


class UnknownState(PaymentState):
    status = PaymentStatus.UNKNOWN
    allowed_next = frozenset({PaymentStatus.COMPLETED, PaymentStatus.FAILED})


class RejectedState(PaymentState):
    status = PaymentStatus.REJECTED


class RefundedState(PaymentState):
    status = PaymentStatus.REFUNDED


_STATE_BY_STATUS: dict[PaymentStatus, PaymentState] = {
    state.status: state()
    for state in (
        InitiatedState, FundsHeldState, SentToBillerState, CompletedState,
        FailedState, UnknownState, RejectedState, RefundedState,
    )
}


class PaymentStateMachine:
    """Looks up the current state object and delegates transition validation to it."""

    @staticmethod
    def transition(current: str | PaymentStatus, target: str | PaymentStatus) -> PaymentStatus:
        current_status = PaymentStatus(current)
        target_status = PaymentStatus(target)
        state = _STATE_BY_STATUS[current_status]
        return state.transition_to(target_status)
