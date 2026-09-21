from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API" / "Controllers" / "EscrowController.cs"


def test_escrow_lifecycle_delegates_to_cluster_service() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    for operation in (
        "create",
        "fund",
        "release",
        "conclude",
        "verify-condition",
        "dispute",
        "rollback",
        "stats",
        "multisig-approve",
    ):
        assert f'ExecuteEscrowOperationAsync("{operation}"' in source

    assert "await _escrowService.GetStatusAsync" in source
    assert "Status502BadGateway" in source


def test_escrow_controller_has_no_synthetic_business_proofs() -> None:
    source = CONTROLLER.read_text(encoding="utf-8")

    for marker in (
        'contractHash = $"0x{Guid.NewGuid()',
        'escrowAddress = $"KESC-',
        'treasuryHoldId = $"THD-',
        'settlementId = $"STL-',
        'disputeId = $"DSP-',
        'incidentId = $"INC-',
        "fundsUnreserved = true",
        "smartContractFinalized = true",
        "verified = true",
    ):
        assert marker not in source

    assert not "[HttpPost(\"conclude\")]\n\n        [AllowAnonymous]" in source