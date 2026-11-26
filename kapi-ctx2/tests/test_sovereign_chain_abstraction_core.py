"""Tests for the Phase-3 chain-abstraction / UX sovereign-core modules.

Covers #11 chain abstraction, #12 cross-domain address registry, and
#3 intent-based orchestration.
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    AddressRecord,
    AddressRegistryError,
    ChainAbstractionError,
    ChainResolver,
    ChainRoute,
    CrossDomainAddressRegistry,
    Intent,
    IntentError,
    IntentPlanner,
    PlanStep,
    TrustLevel,
)

# --------------------------------------------------------------------------- #
# #11 Chain abstraction
# --------------------------------------------------------------------------- #


def _resolver() -> ChainResolver:
    r = ChainResolver()
    r.register_route(ChainRoute("USDC", "ethereum", "erc20", priority=10))
    r.register_route(ChainRoute("USDC", "solana", "spl", priority=20))
    r.register_route(ChainRoute("USDC", "polygon", "erc20", priority=5))
    return r


def test_resolves_highest_priority():
    r = _resolver()
    route = r.resolve("USDC")
    assert route.chain_id == "solana"


def test_preferred_chain_honoured_when_available():
    r = _resolver()
    route = r.resolve("USDC", preferred_chain="ethereum")
    assert route.chain_id == "ethereum"


def test_preferred_missing_falls_back_to_priority():
    r = _resolver()
    route = r.resolve("USDC", preferred_chain="bitcoin")  # no route
    assert route.chain_id == "solana"


def test_unavailable_chain_skipped():
    r = _resolver()
    r.mark_unavailable("solana")
    assert r.resolve("USDC").chain_id == "ethereum"
    r.mark_available("solana")
    assert r.resolve("USDC").chain_id == "solana"


def test_no_route_fails_closed():
    r = _resolver()
    with pytest.raises(ChainAbstractionError):
        r.resolve("DOGE")


def test_all_unavailable_fails_closed():
    r = _resolver()
    for c in ("ethereum", "solana", "polygon"):
        r.mark_unavailable(c)
    with pytest.raises(ChainAbstractionError):
        r.resolve("USDC")


def test_duplicate_route_rejected():
    r = _resolver()
    with pytest.raises(ChainAbstractionError):
        r.register_route(ChainRoute("USDC", "solana", "spl", priority=99))


# --------------------------------------------------------------------------- #
# #12 Cross-domain address registry
# --------------------------------------------------------------------------- #


def test_register_and_resolve():
    reg = CrossDomainAddressRegistry()
    reg.register(AddressRecord("alice.kore", "ethereum", "0xABC", TrustLevel.VERIFIED))
    assert reg.resolve("alice.kore", "ethereum") == "0xABC"


def test_min_trust_enforced():
    reg = CrossDomainAddressRegistry()
    reg.register(AddressRecord("bob.kore", "ethereum", "0xDEF", TrustLevel.UNVERIFIED))
    assert reg.resolve("bob.kore", "ethereum") == "0xDEF"
    with pytest.raises(AddressRegistryError):
        reg.resolve("bob.kore", "ethereum", min_trust=TrustLevel.VERIFIED)


def test_unknown_alias_fails_closed():
    reg = CrossDomainAddressRegistry()
    with pytest.raises(AddressRegistryError):
        reg.resolve("ghost", "ethereum")


def test_trust_upgrade_allowed_downgrade_refused():
    reg = CrossDomainAddressRegistry()
    reg.register(AddressRecord("c.kore", "eth", "0x1", TrustLevel.ATTESTED))
    # upgrade to VERIFIED ok
    reg.register(AddressRecord("c.kore", "eth", "0x1", TrustLevel.VERIFIED))
    assert reg.resolve("c.kore", "eth", min_trust=TrustLevel.VERIFIED) == "0x1"
    # downgrade refused
    with pytest.raises(AddressRegistryError):
        reg.register(AddressRecord("c.kore", "eth", "0x1", TrustLevel.UNVERIFIED))


def test_reverse_lookup():
    reg = CrossDomainAddressRegistry()
    reg.register(AddressRecord("d.kore", "eth", "0x99", TrustLevel.VERIFIED))
    assert reg.reverse("0x99", "eth") == "d.kore"
    assert reg.reverse("0x99", "solana") is None


def test_same_alias_different_domains_independent():
    reg = CrossDomainAddressRegistry()
    reg.register(AddressRecord("x.kore", "eth", "0xETH", TrustLevel.VERIFIED))
    reg.register(AddressRecord("x.kore", "sol", "SOLADDR", TrustLevel.VERIFIED))
    assert reg.resolve("x.kore", "eth") == "0xETH"
    assert reg.resolve("x.kore", "sol") == "SOLADDR"


# --------------------------------------------------------------------------- #
# #3 Intent-based orchestration
# --------------------------------------------------------------------------- #


def _intent(kind="transfer", deadline=1000) -> Intent:
    return Intent(
        intent_id="i1",
        kind=kind,
        source="acctA",
        destination="acctB",
        asset="USDC",
        amount_minor=100_00,
        deadline_epoch=deadline,
    )


def _transfer_solver(intent: Intent):
    return [
        PlanStep(1, "reserve", {"asset": intent.asset, "amount": intent.amount_minor}),
        PlanStep(2, "settle", {"to": intent.destination}),
    ]


def test_plan_produces_ordered_steps_and_hash():
    p = IntentPlanner()
    p.register_solver("transfer", _transfer_solver)
    plan = p.plan(_intent(), now_epoch=100)
    assert [s.step_no for s in plan.steps] == [1, 2]
    assert len(plan.plan_hash) == 64


def test_plan_hash_is_deterministic():
    p1 = IntentPlanner()
    p1.register_solver("transfer", _transfer_solver)
    p2 = IntentPlanner()
    p2.register_solver("transfer", _transfer_solver)
    h1 = p1.plan(_intent(), now_epoch=100).plan_hash
    h2 = p2.plan(_intent(), now_epoch=100).plan_hash
    assert h1 == h2


def test_expired_intent_fails_closed():
    p = IntentPlanner()
    p.register_solver("transfer", _transfer_solver)
    with pytest.raises(IntentError):
        p.plan(_intent(deadline=50), now_epoch=100)


def test_no_solver_fails_closed():
    p = IntentPlanner()
    with pytest.raises(IntentError):
        p.plan(_intent(kind="unknown"), now_epoch=100)


def test_empty_plan_fails_closed():
    p = IntentPlanner()
    p.register_solver("transfer", lambda i: [])
    with pytest.raises(IntentError):
        p.plan(_intent(), now_epoch=100)


def test_solver_exception_fails_closed():
    def boom(i):
        raise RuntimeError("no route")

    p = IntentPlanner()
    p.register_solver("transfer", boom)
    with pytest.raises(IntentError):
        p.plan(_intent(), now_epoch=100)


def test_non_contiguous_steps_rejected():
    p = IntentPlanner()
    p.register_solver("transfer", lambda i: [PlanStep(1, "a"), PlanStep(3, "b")])
    with pytest.raises(IntentError):
        p.plan(_intent(), now_epoch=100)


def test_duplicate_solver_registration_rejected():
    p = IntentPlanner()
    p.register_solver("transfer", _transfer_solver)
    with pytest.raises(IntentError):
        p.register_solver("transfer", _transfer_solver)


def test_intent_validation():
    with pytest.raises(IntentError):
        Intent(
            intent_id="i",
            kind="k",
            source="a",
            destination="b",
            asset="USDC",
            amount_minor=0,
            deadline_epoch=100,
        )
