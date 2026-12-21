from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
STATE_MACHINE = (
    ROOT / "Common.Fabric" / "SettlementTruth" / "OmegaMasterStateMachine.cs"
)


def test_redis_evidence_append_awaits_both_transaction_writes() -> None:
    source = STATE_MACHINE.read_text(encoding="utf-8")

    assert "_ = transaction.HashSetAsync" not in source
    assert "_ = transaction.ListRightPushAsync" not in source
    assert "var indexWrite = transaction.HashSetAsync" in source
    assert "var chainAppend = transaction.ListRightPushAsync" in source
    assert "var indexWritten = await indexWrite" in source
    assert "var chainLength = await chainAppend" in source
    assert "if (!indexWritten || chainLength <= 0)" in source
    assert "was not durably acknowledged" in source