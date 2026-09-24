from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "AtomicSwapController.cs"
SERVICE = ROOT / "KoreNet.API" / "Services" / "BlockchainAtomicSwapService.cs"


def test_controller_uses_production_swap_provider_without_synthetic_proofs() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    assert "IBlockchainAtomicSwapService _swapService" in source
    assert "await _swapService.ExecuteSwapAsync" in source
    assert "result.TransactionHash" in source
    assert 'hashLock = $"0x{Guid.NewGuid()' not in source
    assert 'status = "PENDING"' not in source
    assert 'status = "ACCEPTED"' not in source
    assert 'status = "CLAIMED"' not in source
    assert 'status = "REFUNDED"' not in source


def test_risk_gate_cannot_be_bypassed_by_environment_variable() -> None:
    source = SERVICE.read_text(encoding="utf-8")

    assert "KORENET_SOVEREIGN_STACK_OVERRIDE" not in source
    assert "bypassRiskGate" not in source
    assert "if (!risk.HasValue)" in source
    assert "string.IsNullOrWhiteSpace(swapResult.TransactionId)" in source