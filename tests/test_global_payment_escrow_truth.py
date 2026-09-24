from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "GlobalPaymentEscrowController.cs"
ORCHESTRATOR = ROOT / "Common.Fabric" / "Services" / "GlobalPaymentEscrowOrchestrator.cs"


def test_controller_requires_auth_and_does_not_create_auto_payment() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    assert '[HttpPost("broadcast-ull")]' in source
    assert "[AllowAnonymous]" not in source
    assert "auto_payment_provider_unavailable" in source
    assert "VAULT-TREASURY-001-KORE" not in source
    assert 'SourceAccount = request.SourceAccount ?? "SOURCE-001"' not in source
    assert "return result.Success ? Ok(result) : BadRequest(result);" in source


def test_orchestrator_requires_evidence_and_removes_synthetic_verification() -> None:
    source = ORCHESTRATOR.read_text(encoding="utf-8")

    assert "request.Amount <= 0" in source
    assert "request.AuthorizedSigners.Count == 0" in source
    assert "Payment-to-escrow lookup provider is unavailable." in source
    assert 'State = "FUNDED"' not in source
    assert 'ProofHash = $"ID-' not in source
    assert 'GenerateLickSignatureAsync(' in source
    assert '"compliance"' in source
    assert "proofHash = proof.Signature" in source
    assert 'new List<string> { "system-authority" }' not in source
    assert "string.IsNullOrWhiteSpace(ullBroadcastResult.BroadcastId)" in source
    assert "string.IsNullOrWhiteSpace(settlementResult.TransactionHash)" in source
    assert "result.Targets.Values.All(success => success)" in source
    assert "BroadcastToTargetAsync(" not in source