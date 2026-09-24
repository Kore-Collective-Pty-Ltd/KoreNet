from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "UniversalSettlementController.cs"


def test_universal_settlement_requires_auth_and_rejects_forced_operations() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    assert "[Authorize]" in source[: source.index("class UniversalSettlementController")]
    assert '[HttpPost("settlement")]\n        [AllowAnonymous]' not in source
    assert "forced_operations_not_supported" in source
    assert "forcedOpsResults" not in source


def test_universal_settlement_returns_only_acknowledged_results() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    assert "await _escrowService.InitiateEscrowSettlementAsync" in source
    assert "await _settlementOrchestrator.ExecuteAsync" in source
    assert "Status502BadGateway" in source
    assert "KycCleared = true" not in source
    assert "AmlCleared = true" not in source
    assert "SanctionsCleared = true" not in source
    assert "ContractHash = escrowResult.EscrowContractHash ??" not in source
    assert 'SettlementTxId = $"STX-' not in source