from __future__ import annotations

from Scripts.validate_control_plane_contract import validate


def test_control_plane_contract_is_consistent() -> None:
    """The shipped control-plane contract must pass every consistency check."""
    results = validate()
    failures = [msg for ok, msg in results if not ok]
    assert not failures, f"control-plane contract inconsistencies: {failures}"


def test_control_plane_contract_covers_expected_checks() -> None:
    """Guard the key cross-source invariants are actually asserted."""
    checks = [msg for _ok, msg in validate()]
    joined = "\n".join(checks)
    assert "commander named" in joined
    assert "treasurer named" in joined
    assert "fleet.expectedAgents" in joined
    assert "postgres-mcp read-only" in joined
    assert "fabric-proxy-mcp controlled gateway" in joined
    assert "unified memory provider is VectorMesh" in joined
    assert "github-hosted-default" in joined
