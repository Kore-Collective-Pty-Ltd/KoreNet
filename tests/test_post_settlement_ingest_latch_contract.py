"""Structural regression coverage for the settlement ingest persistence gate."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONTROLLER = ROOT / "KoreNet.API/Controllers/PostSettlementController.cs"


def test_ingest_persistence_latch_shares_write_transaction():
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    start = source.index(
        "private async Task<(Fabric.Data.Entities.SettlementTransactionEntity?"
    )
    end = source.index("/// <summary>", start)
    method = source[start:end]
    required = [
        "BeginTransactionAsync",
        "AutonomyLatch.RequireAutonomyAsync",
        "SettlementTransactions.Add",
        "mutate(record)",
        "SaveChangesAsync",
        "transaction.CommitAsync",
    ]
    positions = [method.index(marker) for marker in required]
    assert positions == sorted(positions)


def test_ingest_persistence_failure_does_not_report_success():
    source = CONTROLLER.read_text(encoding="utf-8-sig")
    assert source.count('error = "autonomy_halted", persisted = false') == 3
    assert (
        source.count('error = "settlement_persistence_unavailable", persisted = false')
        == 3
    )
