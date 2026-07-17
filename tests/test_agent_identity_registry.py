"""Tests for the Agent Identity Registry (Enhancement #7, Rank 3).

Covers services/shared/agent_identity_registry.py: registration + anchoring,
fail-closed attestation, lifecycle transitions, tool grants, the OPA policy-input
bridge (#21), drift detection, and KoreID hash-chain integrity.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import agent_identity_registry as air  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _identity(
    agent_id: str = "sovereign-cloud", role: str = "commander"
) -> air.AgentIdentity:
    return air.AgentIdentity(
        agent_id=agent_id,
        display_name=agent_id.replace("-", " ").title(),
        tier="quantum-sovereign",
        role=role,
        jwt_sub=f"sub-{agent_id}",
        cert_thumbprint=f"thumb-{agent_id}",
        lick_key_ref=f"kv://keys/{agent_id}",
        authority="superadmin",
    )


def test_register_and_get():
    reg = air.AgentRegistry()
    anchor = reg.register(_identity(), when=FIXED)
    assert anchor.startswith("KID-AGT-IDENT-")
    got = reg.get("sovereign-cloud")
    assert got is not None and got.tier == "quantum-sovereign"
    assert reg.list_agents() == ["sovereign-cloud"]


def test_register_duplicate_rejected():
    reg = air.AgentRegistry()
    reg.register(_identity(), when=FIXED)
    with pytest.raises(air.IdentityError):
        reg.register(_identity(), when=FIXED)


def test_register_invalid_tier_rejected():
    reg = air.AgentRegistry()
    bad = _identity()
    bad.tier = "peasant"
    with pytest.raises(air.IdentityError):
        reg.register(bad, when=FIXED)


def test_attest_success():
    reg = air.AgentRegistry()
    reg.register(_identity(), when=FIXED)
    assert reg.attest("sovereign-cloud", "sub-sovereign-cloud", "thumb-sovereign-cloud")


def test_attest_fail_closed_unknown_agent():
    reg = air.AgentRegistry()
    assert reg.attest("ghost", "x", "y") is False


def test_attest_fail_wrong_thumbprint():
    reg = air.AgentRegistry()
    reg.register(_identity(), when=FIXED)
    assert reg.attest("sovereign-cloud", "sub-sovereign-cloud", "WRONG") is False


def test_revoke_blocks_attest_and_clears_grants():
    reg = air.AgentRegistry()
    reg.register(_identity(), when=FIXED)
    reg.grant_tool(
        "sovereign-cloud", air.ToolGrant("eventbus.receive", "READ"), when=FIXED
    )
    reg.revoke("sovereign-cloud", "operator-1", "compromise suspected", when=FIXED)
    assert (
        reg.attest("sovereign-cloud", "sub-sovereign-cloud", "thumb-sovereign-cloud")
        is False
    )
    assert reg.has_tool("sovereign-cloud", "eventbus.receive") is False


def test_suspend_then_reactivate():
    reg = air.AgentRegistry()
    reg.register(_identity(), when=FIXED)
    reg.suspend("sovereign-cloud", "op", "maintenance", when=FIXED)
    assert (
        reg.attest("sovereign-cloud", "sub-sovereign-cloud", "thumb-sovereign-cloud")
        is False
    )
    reg.reactivate("sovereign-cloud", "op", when=FIXED)
    assert reg.attest("sovereign-cloud", "sub-sovereign-cloud", "thumb-sovereign-cloud")


def test_cannot_suspend_revoked():
    reg = air.AgentRegistry()
    reg.register(_identity(), when=FIXED)
    reg.revoke("sovereign-cloud", "op", "gone", when=FIXED)
    with pytest.raises(air.IdentityError):
        reg.suspend("sovereign-cloud", "op", "x", when=FIXED)


def test_tool_grant_read_write_semantics():
    reg = air.AgentRegistry()
    reg.register(_identity(), when=FIXED)
    reg.grant_tool(
        "sovereign-cloud",
        air.ToolGrant("runbooks.execute", "WRITE", gated=True),
        when=FIXED,
    )
    # WRITE grant satisfies both READ and WRITE checks.
    assert reg.has_tool("sovereign-cloud", "runbooks.execute", "READ")
    assert reg.has_tool("sovereign-cloud", "runbooks.execute", "WRITE")
    reg.grant_tool(
        "sovereign-cloud", air.ToolGrant("settlement.getTotals", "READ"), when=FIXED
    )
    # READ grant does NOT satisfy a WRITE check (least privilege).
    assert reg.has_tool("sovereign-cloud", "settlement.getTotals", "READ")
    assert reg.has_tool("sovereign-cloud", "settlement.getTotals", "WRITE") is False


def test_has_tool_fail_closed():
    reg = air.AgentRegistry()
    reg.register(_identity(), when=FIXED)
    assert reg.has_tool("sovereign-cloud", "unknown.tool") is False
    assert reg.has_tool("ghost", "anything") is False


def test_invalid_grant_access_rejected():
    with pytest.raises(air.IdentityError):
        air.ToolGrant("x", "DELETE")


def test_tier_at_least():
    reg = air.AgentRegistry()
    std = _identity("edge-agent", "operator")
    std.tier = "sovereign"
    reg.register(std, when=FIXED)
    assert reg.tier_at_least("edge-agent", "sovereign")
    assert reg.tier_at_least("edge-agent", "quantum-sovereign") is False
    assert reg.tier_at_least("ghost", "standard") is False


def test_authz_input_shape_matches_policy():
    reg = air.AgentRegistry()
    reg.register(_identity(), when=FIXED)
    inp = reg.authz_input("sovereign-cloud", "proposeRunbook", money_movement=True)
    assert inp["actor"]["tier"] == "quantum-sovereign"
    assert inp["actor"]["role"] == "commander"
    assert inp["action"] == {"name": "proposeRunbook", "money_movement": True}


def test_authz_input_fail_closed_on_revoked():
    reg = air.AgentRegistry()
    reg.register(_identity(), when=FIXED)
    reg.revoke("sovereign-cloud", "op", "x", when=FIXED)
    with pytest.raises(air.IdentityError):
        reg.authz_input("sovereign-cloud", "getSettlementTotals")


def test_detect_drift():
    reg = air.AgentRegistry()
    reg.register(_identity("a", "operator"), when=FIXED)
    reg.register(_identity("b", "commander"), when=FIXED)
    expected = {
        "a": {"tier": "quantum-sovereign", "role": "operator"},
        "b": {"tier": "quantum-sovereign", "role": "auditor"},  # role mismatch
        "c": {"tier": "sovereign", "role": "operator"},  # missing
    }
    drift = reg.detect_drift(expected)
    kinds = {(d["agentId"], d["kind"]) for d in drift}
    assert ("b", "field_mismatch") in kinds
    assert ("c", "missing_in_registry") in kinds
    # 'a' matches exactly -> no drift entry for it
    assert not any(d["agentId"] == "a" for d in drift)


def test_detect_drift_extra_agent():
    reg = air.AgentRegistry()
    reg.register(_identity("a", "operator"), when=FIXED)
    drift = reg.detect_drift({})
    assert drift == [{"agentId": "a", "kind": "extra_in_registry"}]


def test_verify_chain_holds():
    reg = air.AgentRegistry()
    reg.register(_identity("a"), when=FIXED)
    reg.register(_identity("b"), when=FIXED)
    reg.grant_tool("a", air.ToolGrant("x", "READ"), when=FIXED)
    reg.revoke("b", "op", "x", when=FIXED)
    assert reg.verify_chain() is True


def test_verify_chain_detects_tamper():
    reg = air.AgentRegistry()
    reg.register(_identity("a"), when=FIXED)
    # Tamper with a logged record's payload after anchoring.
    reg._log[0]["payload"]["role"] = "root"  # type: ignore[index]
    assert reg.verify_chain() is False
