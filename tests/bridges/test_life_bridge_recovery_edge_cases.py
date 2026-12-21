"""Isolated recovery rejection regressions; no real exchange or store calls."""

from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import MagicMock, sentinel

import pytest

from korenet_infrastructure.bridges.life_bridge import config, exchange, recovery
from korenet_infrastructure.bridges.life_bridge.models import (
    BridgeError,
    BridgeErrorCode,
    BridgeTransferStatus,
)
from korenet_infrastructure.bridges.life_bridge.state import BridgeStateStore


@pytest.fixture
def isolated_recovery(monkeypatch):
    snapshots = []
    loader = MagicMock(return_value=snapshots)
    config_loader = MagicMock(return_value=sentinel.config)
    store = MagicMock(spec_set=BridgeStateStore)
    store_loader = MagicMock(return_value=store)
    executor = MagicMock(spec_set=exchange.ValeExchangeExecutor)
    executor.execute.side_effect = AssertionError("Recovery must not execute transfers")
    factory = MagicMock(return_value=executor)
    database = MagicMock(side_effect=AssertionError("Persistence is forbidden"))
    monkeypatch.setattr(recovery, "load_persisted_states", loader)
    monkeypatch.setattr(recovery, "get_fabric_db", database)
    monkeypatch.setattr(recovery, "get_state_store", store_loader)
    monkeypatch.setattr(config, "load_config", config_loader)
    monkeypatch.setattr(exchange, "ValeExchangeExecutor", factory)

    def seed(fields):
        snapshot = {
            "bridgeTransferId": "RECOVERY-TEST",
            "correlationId": "RECOVERY-CORRELATION-TEST",
            "assetId": "KUSDV2",
            "amount": "1",
            "sender": "test-source",
            "recipient": "test-destination",
            **fields,
        }
        snapshots.append(snapshot)
        return deepcopy(snapshots)

    yield SimpleNamespace(
        seed=seed,
        snapshots=snapshots,
        loader=loader,
        config_loader=config_loader,
        store=store,
        store_loader=store_loader,
        executor=executor,
        factory=factory,
    )

    database.assert_not_called()
    executor.execute.assert_not_called()
    executor._wait_order_fill.assert_not_called()
    executor._wait_withdrawal_confirm.assert_not_called()
    assert executor.mock_calls == []
    assert store.mock_calls == []


@pytest.mark.parametrize(
    "fields",
    [{}, {"settlementStatus": "NOT-A-BRIDGE-STATUS"}],
    ids=["missing-status", "invalid-status"],
)
def test_discovery_excludes_unrecognized_status(isolated_recovery, fields):
    harness = isolated_recovery
    original = harness.seed(fields)

    assert recovery.find_resumable_transfers(store=harness.store) == []

    harness.loader.assert_called_once_with()
    harness.config_loader.assert_not_called()
    harness.store_loader.assert_not_called()
    harness.factory.assert_not_called()
    assert harness.snapshots == original


@pytest.mark.parametrize(
    "fields",
    [{}, {"settlementStatus": "NOT-A-BRIDGE-STATUS"}],
    ids=["missing-status", "invalid-status"],
)
def test_resume_rejects_unrecognized_status_before_dependencies(
    isolated_recovery, fields
):
    harness = isolated_recovery
    original = harness.seed(fields)

    with pytest.raises(ValueError, match="is not a valid BridgeTransferStatus"):
        recovery.resume_transfer("RECOVERY-TEST")

    harness.loader.assert_called_once_with()
    harness.config_loader.assert_not_called()
    harness.store_loader.assert_not_called()
    harness.factory.assert_not_called()
    assert harness.snapshots == original


def test_unknown_transfer_does_not_resume_another_transfer(isolated_recovery):
    harness = isolated_recovery
    original = harness.seed(
        {
            "settlementStatus": BridgeTransferStatus.EXCHANGE_ORDER_SUBMITTED.value,
            "exchangeOrderId": "EXISTING-ORDER-TEST",
        }
    )

    assert recovery.resume_transfer("UNKNOWN-TEST") == {
        "transferId": "UNKNOWN-TEST",
        "action": "NOT_FOUND",
    }

    harness.loader.assert_called_once_with()
    harness.config_loader.assert_not_called()
    harness.store_loader.assert_not_called()
    harness.factory.assert_not_called()
    assert harness.snapshots == original


@pytest.mark.parametrize(
    "status,identifier",
    [
        (BridgeTransferStatus.EXCHANGE_ORDER_SUBMITTED, "exchangeOrderId"),
        (BridgeTransferStatus.EXCHANGE_WITHDRAWAL_SUBMITTED, "exchangeWithdrawalRef"),
    ],
    ids=["missing-order-id", "missing-withdrawal-ref"],
)
def test_submitted_operation_without_identifier_rejects_before_polling(
    isolated_recovery, status, identifier
):
    harness = isolated_recovery
    original = harness.seed({"settlementStatus": status.value})
    assert identifier not in harness.snapshots[0]

    try:
        result = recovery.resume_transfer("RECOVERY-TEST")
    except BridgeError as error:
        assert error.code in {
            BridgeErrorCode.INVALID_REQUEST,
            BridgeErrorCode.ROLLBACK_AMBIGUOUS,
            BridgeErrorCode.HALTED,
        }
    else:
        assert result["transferId"] == "RECOVERY-TEST"
        assert result["action"] == "HALT", (
            f"Missing {identifier} must not be reported as a resumed operation"
        )
        assert result.get("reason")

    harness.loader.assert_called_once_with()
    assert harness.snapshots == original


def test_halted_transfer_is_excluded_and_remains_noop(isolated_recovery):
    harness = isolated_recovery
    original = harness.seed(
        {
            "settlementStatus": BridgeTransferStatus.HALTED.value,
            "exchangeOrderId": "EXISTING-ORDER-TEST",
            "exchangeWithdrawalRef": "EXISTING-WITHDRAWAL-TEST",
        }
    )

    assert recovery.find_resumable_transfers(store=harness.store) == []
    assert recovery.resume_transfer("RECOVERY-TEST") == {
        "transferId": "RECOVERY-TEST",
        "action": "NOOP",
        "reason": "Status HALTED is not resumable.",
    }

    assert harness.loader.call_count == 2
    harness.config_loader.assert_not_called()
    harness.store_loader.assert_not_called()
    harness.factory.assert_not_called()
    assert harness.snapshots == original


@pytest.mark.parametrize(
    "status",
    [
        BridgeTransferStatus.EXCHANGE_ORDER_FILLED,
        BridgeTransferStatus.EXCHANGE_WITHDRAWAL_CONFIRMED,
    ],
    ids=["filled-order-halts", "confirmed-withdrawal-halts"],
)
def test_ambiguous_exchange_state_halts_for_manual_review(isolated_recovery, status):
    harness = isolated_recovery
    original = harness.seed(
        {
            "settlementStatus": status.value,
            "exchangeOrderId": "EXISTING-ORDER-TEST",
            "exchangeWithdrawalRef": "EXISTING-WITHDRAWAL-TEST",
        }
    )

    assert recovery.resume_transfer("RECOVERY-TEST") == {
        "transferId": "RECOVERY-TEST",
        "action": "HALT",
        "reason": "Ambiguous resume point - manual operator review required.",
        "status": status.value,
    }

    harness.loader.assert_called_once_with()
    harness.config_loader.assert_called_once_with()
    harness.store_loader.assert_called_once_with()
    harness.factory.assert_called_once_with(sentinel.config, state_store=harness.store)
    assert harness.snapshots == original