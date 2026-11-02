from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]
CONTRACT = ROOT / "config" / "blockchain" / "supersonic-validator-fleet.v1.yaml"
# Drafted evidence never satisfies a gate; only independent attestation could.
BLOCKED_GATE_STATUSES = {"MISSING", "NOT_SATISFIED", "PARTIAL"}


def contract_spec():
    return yaml.safe_load(CONTRACT.read_text())["spec"]


def test_requested_fleet_is_blocked_non_signing_and_three_zone_balanced():
    spec = contract_spec()
    distribution = spec["requiredZones"]["distribution"]

    assert spec["requestedUniversalCount"] == 177
    assert spec["mode"] == "NON_SIGNING_VALIDATION_GATEWAY"
    assert spec["activation"] == "BLOCKED"
    assert spec["supersonic"]["enabled"] is True
    assert spec["requiredZones"]["count"] == 3
    assert len(distribution) == 3
    assert [item["replicas"] for item in distribution] == [59, 59, 59]
    assert sum(item["replicas"] for item in distribution) == 177


def test_source_audit_distribution_is_desired_adapter_state_only():
    audit = contract_spec()["sourceAuditDesiredAdapterReplicas"]
    distribution = audit["distribution"]

    assert distribution == {
        "KoreChain": 77,
        "ethereum": 12,
        "bitcoin": 12,
        "bsc": 12,
        "polygon": 12,
        "tron": 12,
        "avalanche": 12,
        "arbitrum": 12,
    }
    assert sum(distribution.values()) == audit["total"] == 161
    assert (
        audit["classification"]
        == "DESIRED_ADAPTER_REPLICAS_NOT_CHAIN_NATIVE_VALIDATOR_ADMISSION"
    )


def test_rollout_waves_and_every_mandatory_gate_are_explicitly_blocked():
    spec = contract_spec()
    assert spec["rollout"]["waves"] == [3, 9, 27, 59, 118, 177]
    assert set(spec["mandatoryGates"]) == {
        "capacity",
        "immutableImage",
        "hsmNonExportableKey",
        "antiEquivocation",
        "chainAdmission",
        "pdbAndSpread",
        "backupRestore",
        "slashingDatabase",
        "observability",
    }
    assert spec["activation"] == "BLOCKED"
    for gate in spec["mandatoryGates"].values():
        assert gate["status"] in BLOCKED_GATE_STATUSES
        if gate["status"] != "MISSING":
            evidence = gate["evidence"]
            assert evidence.startswith("Infrastructure/blockchain/tier1-gates/")
            assert (ROOT / evidence).is_file()


def test_contract_does_not_claim_adapters_are_chain_native():
    text = CONTRACT.read_text()
    prohibited = contract_spec()["prohibitedClaims"]
    assert any(
        "Adapter replica count proves chain-native validator admission" in claim
        for claim in prohibited
    )
    assert "NOT_CHAIN_NATIVE_VALIDATOR_ADMISSION" in text
    assert "activation: BLOCKED" in text
