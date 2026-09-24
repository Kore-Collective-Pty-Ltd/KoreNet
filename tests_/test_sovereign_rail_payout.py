"""Offline checks for the non-executing payout adapter boundary."""

from dataclasses import fields

import pytest

from korenet_infrastructure.banking_rails.sovereign_rail_payout import (
    BankingRailType,
    DeliveryNotAuthorized,
    GatePreconditions,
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
    gate = GatePreconditions(**{field.name: True for field in fields(GatePreconditions)})
    setattr(gate, missing, False)
    request = instruction()
    adapter = SovereignRailPayoutAdapter(request.rail_type)
    with pytest.raises(DeliveryNotAuthorized, match=missing):
        adapter.deliver(request, gate)


def test_satisfied_preconditions_still_cannot_deliver():
    gate = GatePreconditions(**{field.name: True for field in fields(GatePreconditions)})
    request = instruction()
    adapter = SovereignRailPayoutAdapter(request.rail_type)
    with pytest.raises(NotImplementedError, match="Direct delivery is disabled"):
        adapter.deliver(request, gate)


def test_default_preconditions_are_all_unsatisfied():
    assert set(GatePreconditions().unmet()) == {
        field.name for field in fields(GatePreconditions)
    }