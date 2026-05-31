"""Tests for the Uganda bank topology + sovereign override stack."""

from korenet_infrastructure.sovereign.uganda_bank_topology import (
    UG_BANKS_28,
    UG_CURRENCY,
    UG_JURISDICTION,
    UG_PAYMENT_RAILS,
    UG_REGULATORS,
    UgandaBankTopologyDeployer,
    activate_uganda,
)
from korenet_infrastructure.sovereign.uganda_sovereign_override import (
    UG_AUTH_STACK,
    UG_AUTHORITY_CHAIN,
    UG_GFO_OPERATIONS,
    admin_approval_decision,
    evaluate_uganda_sovereign_override,
    is_uganda_override_armed,
    list_auth_stack,
    list_gfo_operations,
)


def test_ug_constants():
    assert UG_CURRENCY == "UGX"
    assert UG_JURISDICTION == "BOU"
    assert "BOU" in UG_REGULATORS
    assert "FIA" in UG_REGULATORS
    assert "UNISS" in UG_PAYMENT_RAILS
    assert "SWIFT" in UG_PAYMENT_RAILS


def test_ug_banks_count_and_no_abor():
    assert len(UG_BANKS_28) == 28
    bics = {b["bic"] for b in UG_BANKS_28}
    assert len(bics) == 28
    for b in UG_BANKS_28:
        assert "ABOR" not in b["bic"], f"ABOR placeholder in BIC for {b['key']}"
        assert (
            b["bic"][4:6] == "UG"
        ), f"BIC {b['bic']} for {b['key']} is not UG country code"


def test_central_bank_present():
    central = [b for b in UG_BANKS_28 if b["tier"] == "CENTRAL_BANK"]
    assert len(central) == 1
    assert central[0]["bic"] == "UGBAUGKA"
    assert central[0]["key"] == "BANK_OF_UGANDA"


def test_topology_deploy_hydrate_corridors():
    deployer = UgandaBankTopologyDeployer()
    deploy = deployer.deploy_all()
    assert deploy["deployed"] == 28
    assert deploy["country"] == "UG"

    hydrate = deployer.hydrate_vaults(amount_per_bank=1_000_000_000_000.0)
    assert hydrate["hydrated_count"] == 28
    assert hydrate["total_liquidity"] == 28_000_000_000_000.0
    assert hydrate["currency"] == "UGX"

    corridors = deployer.build_corridors()
    assert corridors["corridors_built"] == 27
    assert corridors["central_hub"] == "UGBAUGKA"


def test_topology_edge_nodes_and_sovereign_override():
    deployer = UgandaBankTopologyDeployer()
    deployer.deploy_all()
    edge = deployer.attach_edge_nodes()
    assert edge["edge_nodes_attached"] == 28
    assert all(
        n.edge_node_endpoint.endswith(".edge.korenet.cloud") for n in deployer.nodes
    )

    override = deployer.arm_sovereign_override(reason="unit-test")
    assert override["sovereign_armed"] == 28
    assert all(n.sovereign_override_armed for n in deployer.nodes)


def test_activate_uganda_end_to_end():
    result = activate_uganda(hydrate_per_bank=500_000_000_000.0, arm_override=True)
    assert result["deploy"]["deployed"] == 28
    assert result["hydrate"]["total_liquidity"] == 28 * 500_000_000_000.0
    assert result["corridors"]["corridors_built"] == 27
    assert result["edge_nodes"]["edge_nodes_attached"] == 28
    assert result["sovereign_override"]["sovereign_armed"] == 28
    snapshot = result["snapshot"]
    assert snapshot["country"] == "UG"
    assert len(snapshot["nodes"]) == 28
    assert len(snapshot["corridors"]) == 27


def test_override_inactive_by_default():
    env = {
        "KORENET_UG_SOVEREIGN_OVERRIDE": "",
        "KORENET_SOVEREIGN_STACK_OVERRIDE": "",
    }
    assert is_uganda_override_armed(env) is False
    status = evaluate_uganda_sovereign_override(env=env)
    assert status.active is False


def test_override_active_when_uganda_env_armed():
    env = {"KORENET_UG_SOVEREIGN_OVERRIDE": "armed"}
    status = evaluate_uganda_sovereign_override(env=env)
    assert status.active is True
    assert status.armed_by == "uganda_env"
    assert "BOU" in status.reason


def test_override_inherits_generic_sovereign_arming():
    env = {"KORENET_SOVEREIGN_STACK_OVERRIDE": "1"}
    status = evaluate_uganda_sovereign_override(env=env)
    assert status.active is True
    assert status.underlying.active is True


def test_override_disabled_flag_takes_precedence():
    env = {
        "KORENET_UG_SOVEREIGN_OVERRIDE": "armed",
        "KORENET_UG_SOVEREIGN_OVERRIDE_DISABLED": "true",
    }
    assert is_uganda_override_armed(env) is False


def test_admin_approval_auto_when_armed():
    env = {"KORENET_UG_SOVEREIGN_OVERRIDE": "armed"}
    d = admin_approval_decision(
        operation="VAULT_PAIR_STANBIC_UG",
        actor="bryan@korenet.cloud",
        env=env,
    )
    assert d["decision"] == "AUTO_APPROVED"
    assert d["active"] is True


def test_admin_approval_falls_back_when_unarmed():
    env = {
        "KORENET_UG_SOVEREIGN_OVERRIDE": "",
        "KORENET_SOVEREIGN_STACK_OVERRIDE": "",
    }
    d = admin_approval_decision(
        operation="VAULT_PAIR_STANBIC_UG",
        actor="bryan@korenet.cloud",
        env=env,
    )
    assert d["decision"] == "ADMIN_REVIEW_REQUIRED"
    assert d["active"] is False


def test_edge_config_authority_chain_matches_override_module():
    """Fixes Devin Review BUG_0003 — edge config authorityChain must include
    every entry in UG_AUTHORITY_CHAIN (including UG_FINANCE_MINISTRY)."""
    from pathlib import Path

    import yaml as _yaml

    edge_dir = (
        Path(__file__).resolve().parents[1]
        / "Infrastructure"
        / "edge-nodes"
        / "configs"
    )
    sample_files = list(edge_dir.glob("uganda_*.yaml"))
    sample_files = [
        p for p in sample_files if p.name != "uganda_compliance_routes.yaml"
    ]
    assert len(sample_files) == 28
    for path in sample_files:
        cfg = _yaml.safe_load(path.read_text())
        chain = cfg["edgeNode"]["sovereignOverride"]["authorityChain"]
        assert chain == list(UG_AUTHORITY_CHAIN), (
            f"{path.name}: authorityChain {chain!r} != UG_AUTHORITY_CHAIN "
            f"{list(UG_AUTHORITY_CHAIN)!r}"
        )


def test_compliance_routes_registry_includes_all_rails():
    """Fixes Devin Review BUG_0001 — compliance routes registry must list
    every rail in UG_PAYMENT_RAILS (RTGS was missing)."""
    from pathlib import Path

    import yaml as _yaml

    routes_path = (
        Path(__file__).resolve().parents[1]
        / "Infrastructure"
        / "edge-nodes"
        / "configs"
        / "uganda_compliance_routes.yaml"
    )
    cfg = _yaml.safe_load(routes_path.read_text())
    rails = {entry["code"] for entry in cfg["paymentRails"]}
    assert rails == set(UG_PAYMENT_RAILS), (
        f"paymentRails {sorted(rails)!r} != UG_PAYMENT_RAILS "
        f"{sorted(UG_PAYMENT_RAILS)!r}"
    )


def test_gfo_16_ops_and_auth_stack():
    ops = list_gfo_operations()
    assert len(ops) == 16
    assert ops[-3:] == [
        "FORCED_INDEX_RESET",
        "FORCED_NODE_RECALIBRATE",
        "FORCED_FINALIZE",
    ]
    assert ops == list(UG_GFO_OPERATIONS)

    stack = list_auth_stack()
    assert stack == list(UG_AUTH_STACK)
    assert "LICK_UNIVERSAL" in stack
    assert "UV_OMNIVISION" in stack
    assert "QUANTUM_HANDSHAKE" in stack
