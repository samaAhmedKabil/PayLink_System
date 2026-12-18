from app.infrastructure.billers.factory import BillerAdapterFactory
from app.domain.state_machine import (
    InitiatedState, FundsHeldState, SentToBillerState, CompletedState,
    FailedState, UnknownState, RejectedState, RefundedState,
)


def test_biller_factory_builds_all_required_http_adapters():
    adapters = BillerAdapterFactory.create("http")
    assert set(adapters) == {"ELECTROCO", "AQUACO", "TOPUPNET"}


def test_payment_state_registry_has_one_class_per_lifecycle_state():
    states = [
        InitiatedState, FundsHeldState, SentToBillerState, CompletedState,
        FailedState, UnknownState, RejectedState, RefundedState,
    ]
    assert len(states) == 8
    assert len({state.status for state in states}) == 8
