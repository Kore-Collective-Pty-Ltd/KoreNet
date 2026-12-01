"""Tests for Q.U.E.S.T. Diagnostic System — Part 3."""

from __future__ import annotations

import os
import socket
import sys
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import Mock

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid
from quest_diagnostics import (
    LayerResult,
    QuestDiagnosticResult,
    QuestDiagnostics,
    run_diagnostics,
)

FIXED = datetime(2026, 7, 5, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def _forbid_network(monkeypatch):
    monkeypatch.setattr(
        socket.socket,
        "connect",
        Mock(
            side_effect=AssertionError(
                "Network access is forbidden in diagnostic unit tests"
            )
        ),
    )


def test_runner_failure_keeps_causation_and_alerts_when_bus_is_down():
    sink = Mock(side_effect=RuntimeError("bus unavailable"))
    notify = Mock()
    diag = QuestDiagnostics(emit_event=sink, notify_failure=notify)
    result = diag.report_failure(
        error_type="ValueError",
        trigger="event:agent.heartbeat",
        elapsed_ms=12,
        causation_id="heartbeat-7",
    )
    assert result.passed is False
    assert result.total_latency_ms == 12
    assert result.summary["deliveryFailures"] == ["diagnostic.failure"]
    notify.assert_called_once()
    assert notify.call_args.args[0]["causationId"] == "heartbeat-7"
    assert sink.call_args.args[1]["causationId"] == "heartbeat-7"
    assert notify.call_args.args[0]["correlationId"] == result.run_id
    assert result.to_dict()["correlationId"] == result.run_id
    assert result.to_dict()["causationId"] == "heartbeat-7"
    assert result.to_dict()["trigger"] == "event:agent.heartbeat"


# ── helpers ───────────────────────────────────────────────────────────────────


def _collect_events():
    events = []

    def emit(event_type, payload=None):
        events.append({"eventType": event_type, **(payload or {})})

    return events, emit


# ── LayerResult ───────────────────────────────────────────────────────────────


def test_layer_result_to_dict():
    lr = LayerResult(
        layer="Liquidity",
        passed=True,
        message="ok",
        latency_ms=1.5,
        detail={"balance": "100"},
    )
    d = lr.to_dict()
    assert d["layer"] == "Liquidity"
    assert d["passed"] is True
    assert d["latency_ms"] == 1.5


# ── 1. Liquidity ──────────────────────────────────────────────────────────────


def test_liquidity_balanced():
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_chain_balance=lambda _: Decimal("1000.00"),
        get_bank_balance=lambda _: Decimal("1000.00"),
        emit_event=emit,
    )
    r = diag.validate_liquidity()
    assert r.passed
    assert "1000" in r.message
    assert any(e["eventType"] == "liquidity.validated" for e in events)


def test_liquidity_mismatch():
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_chain_balance=lambda _: Decimal("1000.00"),
        get_bank_balance=lambda _: Decimal("999.00"),
        emit_event=emit,
    )
    r = diag.validate_liquidity()
    assert not r.passed
    assert "mismatch" in r.message.lower()
    assert any(e["eventType"] == "liquidity.mismatch" for e in events)
    assert r.detail["delta"] == "1.00"


def test_liquidity_provider_raises():
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_chain_balance=lambda _: (_ for _ in ()).throw(RuntimeError("chain down")),
        emit_event=emit,
    )
    r = diag.validate_liquidity()
    assert not r.passed
    assert "chain down" in r.message


# ── 2. Routing ────────────────────────────────────────────────────────────────


def test_routing_all_corridors_active():
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_active_routes=lambda _: ["route-a", "route-b"],
        corridors=["ZA-ZA", "ZA-US"],
        emit_event=emit,
    )
    r = diag.validate_routing()
    assert r.passed
    assert any(e["eventType"] == "routing.validated" for e in events)


def test_routing_dead_corridor():
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_active_routes=lambda corridor: [] if corridor == "ZA-KP" else ["route-ok"],
        corridors=["ZA-ZA", "ZA-KP"],
        emit_event=emit,
    )
    r = diag.validate_routing()
    assert not r.passed
    assert "ZA-KP" in r.message
    assert any(e["eventType"] == "routing.corridors_dead" for e in events)


# ── 3. Banking Visibility ─────────────────────────────────────────────────────


def test_banking_visibility_all_layers():
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_bank_layers=lambda _: {
            "l1_core": True,
            "l2_gl": True,
            "l3_nostro": True,
            "l4_swift": True,
            "l5_portal": True,
        },
        emit_event=emit,
    )
    r = diag.validate_banking_visibility()
    assert r.passed
    assert any(e["eventType"] == "banking.visibility_confirmed" for e in events)


def test_banking_visibility_missing_layer():
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_bank_layers=lambda _: {
            "l1_core": True,
            "l2_gl": False,
            "l3_nostro": True,
            "l4_swift": True,
            "l5_portal": True,
        },
        emit_event=emit,
    )
    r = diag.validate_banking_visibility()
    assert not r.passed
    assert "l2_gl" in r.message
    assert any(e["eventType"] == "banking.visibility_gap" for e in events)


# ── 4. Chain Indexing ─────────────────────────────────────────────────────────


def test_chain_indexing_valid():
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_chain_head=lambda: {"index": 5, "valid": True, "block_hash": "abc123"},
        get_mesh_stats=lambda: {"verified": 3, "quarantined": 0, "total": 3},
        emit_event=emit,
    )
    r = diag.validate_chain_indexing()
    assert r.passed
    assert any(e["eventType"] == "chain.indexing_validated" for e in events)


def test_chain_indexing_empty_mesh():
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_chain_head=lambda: {"index": 1, "valid": True},
        get_mesh_stats=lambda: {"verified": 0, "total": 0},
        emit_event=emit,
    )
    r = diag.validate_chain_indexing()
    assert not r.passed
    assert "empty" in r.message.lower()
    assert any(e["eventType"] == "chain.indexing_error" for e in events)


def test_chain_indexing_invalid_head():
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_chain_head=lambda: {"index": 0, "valid": False},
        get_mesh_stats=lambda: {"verified": 1, "total": 1},
        emit_event=emit,
    )
    r = diag.validate_chain_indexing()
    assert not r.passed
    assert "chain head invalid" in r.message


@pytest.mark.parametrize("verified", [0, -1, 3, True, "1", None])
def test_chain_indexing_requires_verified_mesh_records(verified):
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_chain_head=lambda: {"index": 0, "valid": True},
        get_mesh_stats=lambda: {"verified": verified, "total": 2},
        emit_event=emit,
    )
    assert not diag.validate_chain_indexing().passed


# ── 5. Event Emission ─────────────────────────────────────────────────────────


def test_event_emission_live():
    events, emit = _collect_events()
    diag = QuestDiagnostics(emit_event=emit)
    r = diag.validate_event_emission()
    assert r.passed
    assert "probe_nonce" in r.detail
    probe = next(
        (e for e in events if e["eventType"] == "quest.diagnostic.probe"), None
    )
    assert probe is not None


def test_event_emission_sink_raises():
    def bad_emit(event_type, payload):
        raise RuntimeError("bus offline")

    diag = QuestDiagnostics(emit_event=bad_emit)
    r = diag.validate_event_emission()
    assert not r.passed
    assert "delivery failed" in r.message


# ── Full orchestration ────────────────────────────────────────────────────────


def test_run_all_pass():
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_chain_balance=lambda _: Decimal("500"),
        get_bank_balance=lambda _: Decimal("500"),
        get_active_routes=lambda _: ["r1"],
        get_bank_layers=lambda _: {
            "l1_core": True,
            "l2_gl": True,
            "l3_nostro": True,
            "l4_swift": True,
            "l5_portal": True,
        },
        get_chain_head=lambda: {"index": 1, "valid": True},
        get_mesh_stats=lambda: {"verified": 2, "total": 2},
        emit_event=emit,
        get_signal_snapshot=_valid_signals,
        now=lambda: FIXED,
    )
    result = diag.run()
    assert result.passed
    assert result.halted_at is None
    assert len(result.layers) == 6
    assert all(l.passed for l in result.layers)
    assert koreid.is_valid(result.kore_id)
    assert any(e["eventType"] == "quest.diagnostic.completed" for e in events)


def test_run_halts_on_first_failure_fail_fast():
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_chain_balance=lambda _: Decimal("1"),
        get_bank_balance=lambda _: Decimal("2"),  # mismatch → layer 1 fails
        emit_event=emit,
        fail_fast=True,
    )
    result = diag.run()
    assert not result.passed
    assert result.halted_at == "Liquidity"
    assert len(result.layers) == 1  # halted after first
    assert any(e["eventType"] == "quest.diagnostic.failed" for e in events)


def test_run_all_layers_no_fail_fast():
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_chain_balance=lambda _: Decimal("1"),
        get_bank_balance=lambda _: Decimal("2"),  # layer 1 fails
        get_active_routes=lambda _: [],  # layer 2 fails
        emit_event=emit,
        fail_fast=False,
    )
    result = diag.run()
    assert not result.passed
    assert len(result.layers) == 6
    assert result.summary["failed_layers"] >= 2


def test_run_diagnostics_convenience_function():
    """Missing providers must not imply readiness."""
    result = run_diagnostics()
    assert not result.passed
    assert result.halted_at == "Liquidity"


def test_result_to_dict_structure():
    result = run_diagnostics()
    d = result.to_dict()
    assert "run_id" in d
    assert "kore_id" in d
    assert "passed" in d
    assert "layers" in d
    assert "summary" in d
    assert isinstance(d["layers"], list)
    assert len(d["layers"]) == 1


def _valid_signals():
    fields = {
        "eventbus": "silent",
        "events": "missingCount",
        "liquidity": "stale",
        "chain": "stale",
        "banking": "unavailable",
        "reconciliation": "mismatchCount",
        "audit": "gapCount",
    }
    return {
        name: {
            "observedAt": FIXED.isoformat(),
            "evidenceRef": f"test:{name}",
            field: 0 if field.endswith("Count") else False,
        }
        for name, field in fields.items()
    }


@pytest.mark.parametrize("signal", list(_valid_signals()))
@pytest.mark.parametrize(
    "fault", ["missing", "stale", "future", "naive", "reference", "bad-value"]
)
def test_signal_checks_fail_closed(signal, fault):
    snapshot = _valid_signals()
    if fault == "missing":
        del snapshot[signal]
    elif fault == "stale":
        snapshot[signal]["observedAt"] = "2026-07-05T11:00:00+00:00"
    elif fault == "future":
        snapshot[signal]["observedAt"] = "2026-07-05T13:00:00+00:00"
    elif fault == "naive":
        snapshot[signal]["observedAt"] = "2026-07-05T12:00:00"
    elif fault == "reference":
        snapshot[signal]["evidenceRef"] = ""
    else:
        field = next(
            key for key in snapshot[signal] if key not in {"observedAt", "evidenceRef"}
        )
        snapshot[signal][field] = "false"
    events, emit = _collect_events()
    diag = QuestDiagnostics(
        get_signal_snapshot=lambda: snapshot, now=lambda: FIXED, emit_event=emit
    )
    result = diag.validate_signals()
    assert not result.passed
    assert signal in result.message


def test_failure_fans_out_with_correlation_even_when_bus_fails():
    alerts = []

    def unavailable(event_type, payload):
        raise RuntimeError("bus offline")

    diag = QuestDiagnostics(
        emit_event=unavailable, notify_failure=alerts.append, fail_fast=False
    )
    result = diag.run()
    assert not result.passed
    assert result.summary["deliveryFailures"]
    assert len(alerts) == 1
    assert alerts[0]["correlationId"] == result.run_id
    assert alerts[0]["causationId"] == result.run_id
    assert alerts[0]["eventType"] == "diagnostic.failure"


def test_emitted_events_share_run_correlation():
    events, emit = _collect_events()
    result = QuestDiagnostics(
        emit_event=emit, notify_failure=lambda payload: None
    ).run()
    assert all(event["correlationId"] == result.run_id for event in events)
    assert all(event["causationId"] == result.run_id for event in events)
    assert all(event["messageId"] and event["timestampUtc"] for event in events)


# ── verified_balance_providers ────────────────────────────────────────────────

from quest_diagnostics import verified_balance_providers  # noqa: E402


class _FakeReader:
    def __init__(self, rows=None, configured=True, error=None):
        self.configured = configured
        self._rows = rows if rows is not None else [{"n": 2, "bal": "100.50"}]
        self._error = error
        self.queries = []

    def query(self, sql, params=None, **kwargs):
        self.queries.append(sql)
        if self._error:
            raise self._error
        return {"rows": self._rows, "rowCount": len(self._rows)}


def test_verified_balance_providers_balanced():
    reader = _FakeReader()
    chain, bank = verified_balance_providers(reader)
    assert chain("QUEST_DIAGNOSTIC") == Decimal("100.50")
    assert bank("QUEST_DIAGNOSTIC") == Decimal("100.50")
    assert "internal_ledger_balance" in reader.queries[0]
    assert "external_verified_balance" in reader.queries[1]
    assert "1 = 1" in reader.queries[0]


def test_verified_balance_providers_scoped_account():
    reader = _FakeReader()
    chain, _ = verified_balance_providers(reader)
    chain("CUST-KORECHAIN-ETHVAULT")
    assert "custody_account_id = 'CUST-KORECHAIN-ETHVAULT'" in reader.queries[0]


def test_verified_balance_providers_rejects_bad_account():
    reader = _FakeReader()
    chain, _ = verified_balance_providers(reader)
    with pytest.raises(ValueError):
        chain("x' OR '1'='1")
    assert not reader.queries


def test_verified_balance_providers_unconfigured_fails_closed():
    reader = _FakeReader(configured=False)
    chain, _ = verified_balance_providers(reader)
    with pytest.raises(RuntimeError, match="not configured"):
        chain("QUEST_DIAGNOSTIC")


def test_verified_balance_providers_empty_result_fails_closed():
    reader = _FakeReader(rows=[{"n": 0, "bal": "0"}])
    chain, _ = verified_balance_providers(reader)
    with pytest.raises(RuntimeError, match="no verified balances"):
        chain("QUEST_DIAGNOSTIC")


def test_verified_balance_providers_mismatch_visible():
    class _DriftReader(_FakeReader):
        def query(self, sql, params=None, **kwargs):
            self.queries.append(sql)
            col = "internal_ledger_balance" if "internal" in sql else "external_verified_balance"
            bal = "110000000000000" if col == "internal_ledger_balance" else "10000000000000"
            return {"rows": [{"n": 1, "bal": bal}]}

    reader = _DriftReader()
    chain, bank = verified_balance_providers(reader)
    assert chain("CUST-KORECHAIN-CBESCROW") != bank("CUST-KORECHAIN-CBESCROW")
