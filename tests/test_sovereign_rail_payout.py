"""Offline checks for the non-executing payout adapter boundary."""

from dataclasses import fields

import pytest

from korenet_infrastructure.banking_rails.sovereign_rail_payout import (
    BankingRailType,
    DeliveryNotAuthorized,
    GatePreconditions,
    PayoutValidationError,
    SovereignPayoutInstruction,
    SovereignRailPayoutAdapter,
)


def instruction():
    return SovereignPayoutInstruction(
        kore_id="TEST-KORE-ID",
        uetr="00000000-0000-4000-8000-000000000001",
        beneficiary_ref="TEST-BENEFICIARY",
        amount=1,
        currency="ZAR",
        rail_type=next(iter(BankingRailType)),
    )


@pytest.mark.parametrize("missing", [field.name for field in fields(GatePreconditions)])
def test_missing_precondition_refuses_delivery(missing):
    gate = GatePreconditions(
        **{field.name: True for field in fields(GatePreconditions)}
    )
    setattr(gate, missing, False)
    request = instruction()
    adapter = SovereignRailPayoutAdapter(request.rail_type)
    with pytest.raises(DeliveryNotAuthorized, match=missing):
        adapter.deliver(request, gate)


class _OnboardedResolver:
    def is_onboarded(self, beneficiary_ref):
        return True

    def resolve(self, beneficiary_ref):
        return {"beneficiary_name": "Fixture Beneficiary"}


class _RecordingExecutor:
    def __init__(self):
        self.calls = []

    def dispatch_payment(self, request, **kwargs):
        self.calls.append((request, kwargs))
        raise AssertionError("adapter must not dispatch in this scenario")


def test_satisfied_preconditions_still_cannot_deliver():
    """A satisfied gate alone never moves money: the module has no send path of
    its own (f2e60b7ab3 delegates to a wired GovernedPayoutExecutor only)."""
    gate = GatePreconditions(
        **{field.name: True for field in fields(GatePreconditions)}
    )
    request = instruction()
    adapter = SovereignRailPayoutAdapter(request.rail_type)
    with pytest.raises(PayoutValidationError, match="not onboarded"):
        adapter.deliver(request, gate)

    live = instruction()
    live.dry_run = False
    adapter = SovereignRailPayoutAdapter(live.rail_type, resolver=_OnboardedResolver())
    with pytest.raises(DeliveryNotAuthorized, match="no GovernedPayoutExecutor"):
        adapter.deliver(live, gate)


def test_satisfied_gate_dry_run_is_staged_without_dispatch():
    gate = GatePreconditions(
        **{field.name: True for field in fields(GatePreconditions)}
    )
    request = instruction()
    executor = _RecordingExecutor()
    adapter = SovereignRailPayoutAdapter(
        request.rail_type, resolver=_OnboardedResolver(), executor=executor
    )
    result = adapter.deliver(request, gate)
    assert result["status"] == "STAGED"
    assert result["delivered"] is False
    assert result["executed"] is False
    assert executor.calls == []


def test_default_preconditions_are_all_unsatisfied():
    assert set(GatePreconditions().unmet()) == {
        field.name for field in fields(GatePreconditions)
    }
