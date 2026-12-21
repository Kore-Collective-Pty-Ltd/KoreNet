from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "GodmodeOrchestratorController.cs"


def test_godmode_uses_measured_governance_and_fails_closed() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    assert "IGovernanceStatusProvider _governanceStatus" in source
    assert "GetGlobalAutonomyStateAsync" in source
    assert "Status423Locked" in source
    assert "Status503ServiceUnavailable" in source
    assert "GodmodeReadinessVerified" in source

    for marker in (
        'sentinel = "ARMED"',
        'gbcc = "ARMED"',
        'kors = "ARMED"',
        'globalAutonomy = "ACTIVE"',
        "autoApproval = true",
        "humanGateBypass = true",
        'status = "GODMODE_ACTIVE"',
    ):
        assert marker not in source


def test_governance_seal_verifies_existing_genesis_proof() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    assert "GetGenesisSealedStateAsync" in source
    assert "string.IsNullOrWhiteSpace(genesis.SealHash)" in source
    assert 'status = "GENESIS_SEAL_VERIFIED"' in source
    assert "sealHash = genesis.SealHash" in source
    assert 'status = "SEALED"' not in source
    assert "ComputeSHA256Hash(sealData)" not in source


def test_global_auth_route_verifies_governance_without_overrides() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    assert 'status = "GOVERNANCE_VERIFIED"' in source
    assert "GlobalAuthVerified" in source
    assert "superadminOverride = false" in source
    assert "sovereignOverride = false" in source
    assert "globalAuthAck = false" in source
    assert "authTiersOverridden" not in source
    assert 'status = "OVERRIDE_CONFIRMED"' not in source