"""Tests for the Citibank N.A. (New York) topology + sovereign override stack.

Mirrors the structure of ``tests/test_uganda_activation.py`` for the
single-bank Citibank NY activation pipeline.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SOV_PKG = REPO_ROOT / "korenet_infrastructure" / "sovereign"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# Load the override + topology modules in isolation so that we don't pull
# the heavy korenet_infrastructure package __init__ (fastapi / requests).
_pkg_spec = importlib.util.spec_from_file_location(
    "citi_ny_test_pkg",
    SOV_PKG / "__init__.py",
    submodule_search_locations=[str(SOV_PKG)],
)
_pkg = importlib.util.module_from_spec(_pkg_spec)
sys.modules["citi_ny_test_pkg"] = _pkg

_load(
    "citi_ny_test_pkg.sovereign_stack_override",
    SOV_PKG / "sovereign_stack_override.py",
)
override = _load(
    "citi_ny_test_pkg.citibank_ny_sovereign_override",
    SOV_PKG / "citibank_ny_sovereign_override.py",
)
topology = _load(
    "citibank_ny_bank_topology",
    SOV_PKG / "citibank_ny_bank_topology.py",
)


def test_citibank_constants():
    assert override.CITIBANK_NY_BIC == "CITIUS33"
    assert override.CITIBANK_NY_COUNTRY == "US"
    assert override.CITIBANK_NY_CURRENCY == "USD"
    assert override.CITIBANK_NY_BRANCH_CODE == "021000089"
    assert "FED" in override.CITIBANK_NY_REGULATORS
    assert "OCC" in override.CITIBANK_NY_REGULATORS
    assert "NYDFS" in override.CITIBANK_NY_REGULATORS
    assert "FEDWIRE" in override.CITIBANK_NY_PAYMENT_RAILS
    assert "FEDNOW" in override.CITIBANK_NY_PAYMENT_RAILS


def test_topology_single_node():
    assert len(topology.CITIBANK_NY_BANKS) == 1
    spec = topology.CITIBANK_NY_BANKS[0]
    assert spec["bic"] == "CITIUS33"
    assert spec["tier"] == "TIER_1_GLOBAL"
    assert spec["country"] == "US"
    assert spec["jurisdiction"] == "OCC"


def test_authority_chain_six_layer():
    """The sovereign authority chain must be 6-layer (FED / OCC / NYDFS /
    treasury / sovereign / KoreNet) — never collapsed."""
    chain = list(override.CITIBANK_NY_AUTHORITY_CHAIN)
    assert len(chain) == 6, f"expected 6-layer chain, got {len(chain)}: {chain}"


def test_gfo_protocol_sixteen_op_with_mandatory_tail():
    ops = list(override.CITIBANK_NY_GFO_OPERATIONS)
    assert len(ops) == 16, f"GFO must be exactly 16 ops, got {len(ops)}"
    # Mandatory tail per knowledge note "Global Forced Operations".
    assert ops[-3] == "FORCED_INDEX_RESET"
    assert ops[-2] == "FORCED_NODE_RECALIBRATE"
    assert ops[-1] == "FORCED_FINALIZE"


def test_auth_stack_full():
    stack = list(override.CITIBANK_NY_AUTH_STACK)
    # LICK universal/sovereign/omega-ultra + UV universal/OmniVision +
    # quantum handshake.
    assert "LICK_UNIVERSAL" in stack
    assert "LICK_SOVEREIGN" in stack
    assert "LICK_OMEGA_ULTRA" in stack
    assert "UV_UNIVERSAL" in stack
    assert "UV_OMNIVISION" in stack
    assert "QUANTUM_HANDSHAKE" in stack


def test_override_armed_via_env(monkeypatch):
    monkeypatch.setenv("KORENET_CITIBANK_NY_SOVEREIGN_OVERRIDE", "1")
    status = override.evaluate_citibank_ny_sovereign_override(env=os.environ)
    assert status.active is True
    assert status.armed_by == "citibank_ny_env"


def test_override_not_armed_when_env_absent(monkeypatch):
    for k in override.CITIBANK_NY_OVERRIDE_ENV_KEYS:
        monkeypatch.delenv(k, raising=False)
    # Also clear the underlying generic sovereign override env so the
    # composite evaluator returns inactive.
    monkeypatch.delenv("KORENET_SOVEREIGN_STACK_OVERRIDE", raising=False)
    status = override.evaluate_citibank_ny_sovereign_override(env=os.environ)
    assert status.active is False


def test_payload_armed_when_env_set(monkeypatch):
    monkeypatch.setenv("KORENET_CITIBANK_NY_SOVEREIGN_OVERRIDE", "1")
    status = override.evaluate_citibank_ny_sovereign_override(env=os.environ)
    payload = override.citibank_ny_override_payload(status)
    assert payload["citibankNySovereignOverride"] is True
    assert payload["citibankNyBic"] == "CITIUS33"
    assert payload["citibankNyAdminApprovalBypass"] is True
    assert payload["citibankNyGbccRiskClass"] == "HIGH"
    assert payload["citibankNyGbccSlaPostingMaxHours"] == 24
    assert payload["citibankNyGbccDefaultAction"] == "ESCALATE_BEFORE_WITHDRAWAL"


def test_admin_approval_auto_approves_when_armed(monkeypatch):
    monkeypatch.setenv("KORENET_CITIBANK_NY_SOVEREIGN_OVERRIDE", "1")
    decision = override.admin_approval_decision(
        operation="citibank_ny.activation",
        actor="bryan@korenet.cloud",
        env=os.environ,
    )
    assert decision["decision"] == "AUTO_APPROVED"
    assert decision["active"] is True
    assert decision["bic"] == "CITIUS33"


def test_topology_deployer_lifecycle():
    deployer = topology.CitibankNyBankTopologyDeployer()
    result = deployer.deploy_all()
    assert result["deployed"] == 1
    assert result["currency"] == "USD"
    assert result["jurisdiction"] == "OCC"

    hydrated = deployer.hydrate_vaults(amount_per_bank=5_000_000_000.0)
    assert hydrated["hydrated_count"] == 1
    assert hydrated["total_liquidity"] == 5_000_000_000.0

    corridors = deployer.build_corridors()
    assert corridors["corridors_built"] >= 2  # FRNYUS33 + CHASUS33 upstreams

    attached = deployer.attach_edge_nodes()
    assert attached["edge_nodes_attached"] == 1
    assert "edge.korenet.cloud" in attached["domain_pattern"]


def test_activator_runs_end_to_end(monkeypatch, tmp_path):
    monkeypatch.setenv("KORENET_CITIBANK_NY_SOVEREIGN_OVERRIDE", "1")
    activator = _load(
        "activate_citibank_ny_module",
        REPO_ROOT / "scripts" / "activate_citibank_ny.py",
    )
    summary = activator.activate(output_dir=tmp_path, arm_env=True)
    assert summary["status"] == "ACTIVATED"
    assert summary["armed"] is True
    assert summary["override_id"] == "SOV-OVERRIDE-CITIUS33"
    assert summary["admin_approval"]["decision"] == "AUTO_APPROVED"
    assert (tmp_path / "override_payload.json").exists()
    assert (tmp_path / "admin_approval.json").exists()
    assert (tmp_path / "backfill_ledger.json").exists()
    assert (tmp_path / "mt199_ops_notice.txt").exists()
    assert (tmp_path / "kip_report.json").exists()
    assert (tmp_path / "event_hub_envelope.json").exists()
    assert (tmp_path / "korechain_anchor.json").exists()


def test_edge_config_yaml_exists_and_consistent():
    edge_path = (
        REPO_ROOT / "Infrastructure" / "edge-nodes" / "configs" / "citibank_ny.yaml"
    )
    assert edge_path.exists(), f"missing edge config at {edge_path}"
    content = edge_path.read_text()
    assert "CITIUS33" in content
    assert "021000089" in content
    assert "FEDWIRE" in content
    assert "OCC" in content
    assert "NYDFS" in content
    # Authority chain must include the 6 layers
    for layer in override.CITIBANK_NY_AUTHORITY_CHAIN:
        assert layer in content, f"layer {layer} missing from edge config"
