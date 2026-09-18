"""Regression tests for the settlement replay + idempotency harness (G-P1-015).

Proves, with evidence rather than assertion:
  * replay of a captured event window reproduces an IDENTICAL terminal state;
  * duplicate delivery produces NO second effect;
  * a consumer that neither completes, abandons nor dead-letters is detected
    as a defect (AGENTS.md peek-lock discipline);
  * the idempotency contract matches the reference implementation in
    KoreNet.API/Services/TreasuryReservationService.cs.

Run:
    C:/Python313/python.exe -m pytest tests/test_settlement_replay_harness.py \
        --noconftest -o addopts='' -q
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import List

import pytest

REPO = Path(__file__).resolve().parents[1]
HARNESS_PATH = REPO / "Scripts" / "settlement_replay_harness.py"
_SPEC = importlib.util.spec_from_file_location("settlement_replay_harness", HARNESS_PATH)
assert _SPEC and _SPEC.loader
H = importlib.util.module_from_spec(_SPEC)
# dataclasses resolves string annotations through sys.modules; register first.
sys.modules[_SPEC.name] = H
_SPEC.loader.exec_module(H)

# Ratchet. A peek-lock discipline defect is never acceptable; this constant may
# only ever decrease, and it is already at the floor.
MAX_PEEKLOCK_DISCIPLINE_DEFECTS = 0


def _event(
    settlement: str,
    event_type: str,
    *,
    amount: float = 100.0,
    key: str | None = None,
    event_id: str | None = None,
    currency: str = "ZAR",
) -> "H.CapturedEvent":
    status = H.EVENT_TO_STATUS.get(event_type, event_type)
    return H.CapturedEvent(
        event_id=event_id or f"evt-{settlement}-{status}",
        event_type=event_type,
        correlation_id="corr-test",
        causation_id="GENESIS",
        timestamp_utc="2026-01-01T00:00:00+00:00",
        idempotency_key=key or f"idem-{settlement}-{status}",
        settlement_id=settlement,
        currency=currency,
        amount=amount,
        topic="korenet-settlement-errors",
    )


# ── acceptance criterion 1: replay reproduces identical terminal state ───────


def test_replay_of_captured_window_reproduces_identical_terminal_state() -> None:
    result = H.replay_window(H.synthetic_window())
    assert result.deterministic, result.findings
    assert result.fresh_replay_fingerprint == result.baseline_fingerprint
    # The fingerprint is a real digest, not a placeholder.
    assert len(result.baseline_fingerprint) == 64
    assert int(result.baseline_fingerprint, 16) >= 0


def test_replay_converges_under_at_least_once_duplication() -> None:
    result = H.replay_window(H.synthetic_window())
    assert result.converges_under_duplication, result.findings
    assert result.duplicated_effect_count == result.baseline_effect_count


def test_synthetic_window_replay_is_green_end_to_end() -> None:
    result = H.replay_window(H.synthetic_window())
    assert result.ok, result.findings
    assert result.findings == []


def test_terminal_state_is_order_independent_for_disjoint_settlements() -> None:
    forward = [
        _event("S1", H.EVENT_SETTLEMENT_DISPATCHED),
        _event("S2", H.EVENT_SETTLEMENT_DISPATCHED),
    ]
    reordered = list(reversed(forward))
    a, b = H.SettlementProjection(), H.SettlementProjection()
    for e in forward:
        a.apply(e)
    for e in reordered:
        b.apply(e)
    assert a.terminal_state()["settlements"] == b.terminal_state()["settlements"]


# ── acceptance criterion 2: duplicate delivery -> no second effect ───────────


def test_duplicate_delivery_produces_no_second_effect() -> None:
    projection = H.SettlementProjection()
    event = _event("S1", H.EVENT_SETTLEMENT_DISPATCHED, amount=42.0)

    first = projection.apply(event)
    assert first.outcome is H.ApplyOutcome.APPLIED
    effects_after_first = projection.effects
    fingerprint_after_first = projection.fingerprint()

    second = projection.apply(event)
    assert second.outcome is H.ApplyOutcome.IDEMPOTENT_SUPPRESSED
    assert second.reason_code == "ALREADY_APPLIED"
    assert not second.mutated
    assert not second.dead_letter, "a duplicate is a normal completed outcome"

    assert projection.effects == effects_after_first, "duplicate produced a 2nd effect"
    assert projection.fingerprint() == fingerprint_after_first


def test_redelivery_of_whole_window_leaves_terminal_state_untouched() -> None:
    result = H.replay_window(H.synthetic_window())
    assert result.idempotent, result.findings
    assert result.redelivery_fingerprint == result.baseline_fingerprint
    assert result.redelivery_effect_count == result.baseline_effect_count


def test_same_key_different_payload_is_failclosed_conflict_not_overwrite() -> None:
    projection = H.SettlementProjection()
    projection.apply(_event("S1", H.EVENT_SETTLEMENT_DISPATCHED, amount=100.0, key="k1"))
    before = projection.terminal_state()

    clash = projection.apply(
        _event("S1", H.EVENT_SETTLEMENT_DISPATCHED, amount=999.0, key="k1")
    )
    assert clash.outcome is H.ApplyOutcome.CONFLICT_HASH_MISMATCH
    assert clash.reason_code == "IDEMPOTENCY_HASH_MISMATCH"
    assert clash.dead_letter, "an unprocessable conflict must dead-letter, not complete"
    assert projection.terminal_state() == before, "conflict silently overwrote state"


@pytest.mark.parametrize(
    ("first_type", "conflicting_type"),
    [
        (first_type, conflicting_type)
        for first_type in H.EVENT_TO_STATUS
        for conflicting_type in H.EVENT_TO_STATUS
        if first_type != conflicting_type
    ],
)
def test_same_key_different_event_type_is_failclosed_conflict(
    first_type: str, conflicting_type: str
) -> None:
    projection = H.SettlementProjection()
    original = _event("S1", first_type, key="shared-key")
    conflicting = _event("S1", conflicting_type, key="shared-key")
    assert original.request_hash() == conflicting.request_hash()
    assert projection.apply(original).outcome is H.ApplyOutcome.APPLIED
    before = projection.fingerprint()

    result = projection.apply(conflicting)

    assert result.outcome is H.ApplyOutcome.CONFLICT_HASH_MISMATCH
    assert result.reason_code == "IDEMPOTENCY_HASH_MISMATCH"
    assert result.dead_letter
    assert not result.mutated
    assert projection.fingerprint() == before
    assert projection.apply(original).outcome is H.ApplyOutcome.IDEMPOTENT_SUPPRESSED
    assert projection.fingerprint() == before
    assert len(projection.effects) == 1


def test_event_type_conflict_deadletters_without_poisoning_valid_progression() -> None:
    original = _event("S1", H.EVENT_SETTLEMENT_DISPATCHED, key="shared-key")
    conflicting = _event("S1", H.EVENT_SETTLEMENT_ACKNOWLEDGED, key="shared-key")
    valid_next = _event("S1", H.EVENT_SETTLEMENT_ACKNOWLEDGED, key="ack-key")
    bus = H.PeekLockBus([original, conflicting, original, valid_next, valid_next])
    projection = H.SettlementProjection()

    report = H.drive(bus, projection)

    assert report.applied == 2
    assert report.suppressed == 2
    assert report.dead_lettered == 1
    assert report.dispositions["completed"] == 4
    assert report.dispositions["deadlettered"] == 1
    assert report.discipline_ok
    assert bus.depth == 0
    assert bus.dead_letters[0]["eventType"] == H.EVENT_SETTLEMENT_ACKNOWLEDGED
    assert bus.dead_letters[0]["deadletterReason"].startswith(
        "IDEMPOTENCY_HASH_MISMATCH:"
    )
    assert projection.terminal_state()["settlements"]["S1"]["status"] == "ACKNOWLEDGED"
    assert len(projection.effects) == 2


def test_request_hash_matches_treasury_reservation_service_shape() -> None:
    # Independent recomputation of the canonical string used by
    # TreasuryReservationService.ComputeRequestHash:
    #   $"{vaultId}|{currency.ToUpperInvariant()}|{amount:F2}|{idempotencyKey}"
    expected = hashlib.sha256(b"SETL-A|ZAR|1500.00|idem-1").hexdigest()
    assert H.compute_request_hash("SETL-A", "zar", 1500.0, "idem-1") == expected
    assert H.compute_request_hash("SETL-A", "ZAR", 1500.0, "idem-1") == expected
    assert H.compute_request_hash("SETL-A", "ZAR", 1500.004, "idem-1") == expected
    assert H.compute_request_hash("SETL-A", "ZAR", 1500.01, "idem-1") != expected


def test_backwards_transition_is_rejected_without_mutation() -> None:
    projection = H.SettlementProjection()
    projection.apply(_event("S1", H.EVENT_SETTLEMENT_DISPATCHED))
    projection.apply(_event("S1", H.EVENT_SETTLEMENT_ACKNOWLEDGED))
    before = projection.terminal_state()

    regression = projection.apply(
        _event("S1", H.EVENT_SETTLEMENT_DISPATCHED, key="k-late")
    )
    assert regression.outcome is H.ApplyOutcome.CONFLICT_ILLEGAL_TRANSITION
    assert regression.dead_letter
    assert projection.terminal_state() == before


def test_unknown_event_type_and_missing_key_are_invalid() -> None:
    projection = H.SettlementProjection()
    unknown = projection.apply(_event("S1", "SETTLEMENT_TELEPORTED"))
    assert unknown.outcome is H.ApplyOutcome.INVALID
    assert unknown.reason_code == "UNKNOWN_EVENT_TYPE"
    assert unknown.dead_letter

    keyless = projection.apply(
        H.CapturedEvent(
            event_id="e",
            event_type=H.EVENT_SETTLEMENT_DISPATCHED,
            correlation_id="c",
            causation_id="GENESIS",
            timestamp_utc="2026-01-01T00:00:00+00:00",
            idempotency_key="",
            settlement_id="S1",
            currency="ZAR",
            amount=1.0,
            topic="korenet-settlement-errors",
        )
    )
    assert keyless.outcome is H.ApplyOutcome.INVALID
    assert keyless.reason_code == "MISSING_IDEMPOTENCY_KEY"
    assert projection.terminal_state()["effectCount"] == 0


# ── acceptance criterion 3: peek-lock discipline ─────────────────────────────


def test_consumer_that_never_disposes_is_detected_as_a_defect() -> None:
    """A consumer that neither completes, abandons nor dead-letters."""
    bus = H.PeekLockBus([_event("S1", H.EVENT_SETTLEMENT_DISPATCHED)])
    projection = H.SettlementProjection()

    def silently_suppress(lease, proj) -> None:  # noqa: ANN001 - test double
        proj.apply(lease.event)  # processed... and then the lock is just dropped

    report = H.drive(bus, projection, handler=silently_suppress)

    assert report.dispositions["unresolved"] == 1
    assert not report.discipline_ok, "a leaked lock must be reported as a defect"
    assert bus.unresolved_leases()

    # The lock lapses; that is silent error suppression, and it is detectable.
    assert bus.leaked_locks() == []
    bus.advance(H.DEFAULT_LOCK_DURATION_SECONDS + 1)
    leaked = bus.leaked_locks()
    assert len(leaked) == 1
    assert leaked[0]["correlationId"] == "corr-test"
    assert leaked[0]["heldSeconds"] >= H.DEFAULT_LOCK_DURATION_SECONDS


def test_compliant_consumer_leaves_no_leaked_locks() -> None:
    result = H.replay_window(H.synthetic_window())
    defects: List[dict] = (
        result.baseline.leaked_locks
        + result.redelivery.leaked_locks
        + result.duplicated.leaked_locks
    )
    assert len(defects) <= MAX_PEEKLOCK_DISCIPLINE_DEFECTS
    assert result.discipline_ok
    for report in (result.baseline, result.redelivery, result.duplicated):
        assert report.dispositions["unresolved"] == 0


def test_exactly_one_disposition_per_lock_token() -> None:
    bus = H.PeekLockBus([_event("S1", H.EVENT_SETTLEMENT_DISPATCHED)])
    lease = bus.receive()
    assert lease is not None
    lease.complete()
    assert lease.resolved
    with pytest.raises(H.HarnessError, match="already completed"):
        lease.complete()
    with pytest.raises(H.HarnessError, match="already completed"):
        lease.abandon()
    with pytest.raises(H.HarnessError, match="already completed"):
        lease.deadletter("late")


def test_deadletter_requires_a_reason_and_records_it() -> None:
    bus = H.PeekLockBus([_event("S1", H.EVENT_SETTLEMENT_DISPATCHED)])
    lease = bus.receive()
    assert lease is not None
    with pytest.raises(H.HarnessError, match="requires a reason"):
        lease.deadletter("")
    lease.deadletter("schema-violation")
    assert bus.dead_letters[0]["deadletterReason"] == "schema-violation"
    assert bus.disposition_counts()["deadlettered"] == 1


def test_abandon_redelivers_the_message() -> None:
    event = _event("S1", H.EVENT_SETTLEMENT_DISPATCHED)
    bus = H.PeekLockBus([event])
    first = bus.receive()
    assert first is not None
    first.abandon()
    assert bus.depth == 1, "an abandoned message must return to the queue"
    second = bus.receive()
    assert second is not None
    assert second.event.event_id == event.event_id
    assert bus.delivery_count(event.event_id) == 2
    second.complete()
    assert bus.depth == 0


def test_unprocessable_event_is_deadlettered_never_completed() -> None:
    bus = H.PeekLockBus([_event("S1", "SETTLEMENT_TELEPORTED")])
    report = H.drive(bus, H.SettlementProjection())
    assert report.dead_lettered == 1
    assert report.dispositions["completed"] == 0
    assert report.discipline_ok
    assert bus.dead_letters[0]["deadletterReason"].startswith("UNKNOWN_EVENT_TYPE")


def test_unknown_lock_token_is_rejected() -> None:
    bus = H.PeekLockBus([])
    with pytest.raises(H.HarnessError, match="unknown lock token"):
        bus.complete("lock-000999")


# ── capture window loading: fail-closed ──────────────────────────────────────


@pytest.mark.parametrize("missing", list(H.REQUIRED_ENVELOPE_FIELDS))
def test_window_rejects_event_missing_a_required_envelope_field(missing: str) -> None:
    doc = json.loads(json.dumps(_window_doc()))
    doc["events"][0].pop(missing)
    with pytest.raises(H.HarnessError, match=missing):
        H.parse_window(doc)


@pytest.mark.parametrize("missing", ["captureId", "correlationId", "capturedAt", "topic", "events"])
def test_window_rejects_missing_top_level_field(missing: str) -> None:
    doc = _window_doc()
    doc.pop(missing)
    with pytest.raises(H.HarnessError, match=missing):
        H.parse_window(doc)


def test_window_rejects_empty_event_list_rather_than_passing_vacuously() -> None:
    doc = _window_doc()
    doc["events"] = []
    with pytest.raises(H.HarnessError):
        H.parse_window(doc)


def test_window_round_trips_through_disk(tmp_path: Path) -> None:
    window = H.synthetic_window()
    path = tmp_path / "window.json"
    path.write_text(
        json.dumps(
            {
                "captureId": window.capture_id,
                "correlationId": window.correlation_id,
                "capturedAt": window.captured_at,
                "topic": window.topic,
                "events": [e.as_dict() for e in window.events],
            }
        ),
        encoding="utf-8",
    )
    reloaded = H.load_window(str(path))
    assert reloaded.fingerprint() == window.fingerprint()
    assert H.replay_window(reloaded).ok


def _window_doc() -> dict:
    window = H.synthetic_window()
    return {
        "captureId": window.capture_id,
        "correlationId": window.correlation_id,
        "capturedAt": window.captured_at,
        "topic": window.topic,
        "events": [e.as_dict() for e in window.events],
    }


# ── evidence + CLI ───────────────────────────────────────────────────────────


def test_evidence_is_machine_readable_and_carries_correlation_id() -> None:
    results = [H.replay_window(H.synthetic_window())]
    evidence = H.build_evidence(results, correlation_id="corr-abc", source="pytest")
    assert evidence["correlationId"] == "corr-abc"
    assert evidence["gapId"] == "G-P1-015"
    assert evidence["mode"] == "READ_ONLY"
    assert evidence["mutates"] is False
    assert evidence["touchesLiveBus"] is False
    assert evidence["movesMoney"] is False
    assert evidence["checks"] == {
        "replayReproducesIdenticalTerminalState": "GREEN",
        "duplicateDeliveryProducesNoSecondEffect": "GREEN",
        "convergesUnderAtLeastOnceDelivery": "GREEN",
        "peekLockDisciplineHeld": "GREEN",
    }
    assert H.evidence_exit_code(evidence) == 0
    json.dumps(evidence)  # must be serialisable


def test_evidence_with_no_windows_fails_closed() -> None:
    evidence = H.build_evidence([], correlation_id="c", source="pytest")
    assert all(v == "RED" for v in evidence["checks"].values())
    assert H.evidence_exit_code(evidence) == 2
    assert H.evidence_exit_code({"checks": {}}) == 2


def test_cli_self_test_exits_zero_and_writes_evidence(tmp_path: Path, capsys) -> None:
    out = tmp_path / "evidence.json"
    assert H.run(["--self-test", "--json", str(out), "--correlation-id", "corr-cli"]) == 0
    evidence = json.loads(out.read_text(encoding="utf-8"))
    assert evidence["correlationId"] == "corr-cli"
    assert evidence["summary"]["red"] == 0
    assert evidence["summary"]["findings"] == []
    assert evidence["severity"] == "INFO"
    printed = capsys.readouterr().out
    assert "corr-cli" in printed
    assert "exit=0" in printed


def test_cli_exits_two_when_no_window_supplied(capsys) -> None:
    assert H.run([]) == 2
    assert "fail-closed" in capsys.readouterr().out


def test_cli_exits_two_on_a_malformed_window(tmp_path: Path, capsys) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text('{"captureId": "x"}', encoding="utf-8")
    assert H.run(["--window", str(bad)]) == 2
    assert "ERROR" in capsys.readouterr().out


# ── the harness must never touch anything live ───────────────────────────────


# You cannot reach a live broker, database or cluster without importing
# something that can. Allowlisting the imports is a stronger guarantee than
# grepping for call sites, and it is not confused by prose in a docstring.
ALLOWED_TOP_LEVEL_IMPORTS = {
    "__future__",
    "argparse",
    "dataclasses",
    "datetime",
    "enum",
    "hashlib",
    "json",
    "os",
    "sys",
    "typing",
    "uuid",
}


def test_harness_performs_no_live_bus_database_or_cluster_io() -> None:
    tree = ast.parse(HARNESS_PATH.read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:  # relative import — cannot reach the network
                continue
            imported.add((node.module or "").split(".")[0])
    forbidden = imported - ALLOWED_TOP_LEVEL_IMPORTS
    assert not forbidden, (
        f"harness imports {sorted(forbidden)}; it must not be able to reach a "
        "live bus, database or cluster"
    )
    assert H.MODE == "READ_ONLY"
    assert H.MUTATES is False
    assert H.TOUCHES_LIVE_BUS is False


def test_harness_uses_only_the_declared_module_level_io_surface() -> None:
    """`open` is the sole I/O primitive, and only for reading capture files."""
    tree = ast.parse(HARNESS_PATH.read_text(encoding="utf-8"))
    opens = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "open"
    ]
    modes = []
    for call in opens:
        mode = next(
            (kw.value.value for kw in call.keywords if kw.arg == "mode"),
            call.args[1].value if len(call.args) > 1 else "r",
        )
        modes.append(mode)
    # One read (capture window) and one write (evidence JSON) — nothing else.
    assert sorted(modes) == ["r", "w"], modes


def test_harness_event_types_match_control_plane_contract() -> None:
    contract = (
        REPO / "ControlPlaneEvents" / "Models" / "ControlPlaneEvent.cs"
    ).read_text(encoding="utf-8", errors="replace")
    for event_type in H.EVENT_TO_STATUS:
        assert f'"{event_type}"' in contract, (
            f"{event_type} is not a canonical ControlPlaneEventTypes value"
        )
