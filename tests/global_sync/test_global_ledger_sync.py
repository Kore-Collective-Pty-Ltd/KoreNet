"""Unit tests for :mod:`korenet_infrastructure.global_sync.global_ledger_sync_orchestrator`.

These exercise:

    * fail-closed config (missing env vars raise at construction),
    * canonical drift classification across all six axes,
    * status alias normalisation from rails / UV / ledger vocabularies,
    * per-UETR transport-error isolation (a bad UETR does not crash tick),
    * canonical evidence pack integrity (deterministic JSON + stable SHA-256 +
      verifiable HMAC),
    * persistent cursor state across ticks,
    * LICK HMAC key resolution parity with ``master_genesis_orchestrator``.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import pytest

from korenet_infrastructure.global_sync.global_ledger_sync_orchestrator import (
    DRIFT_AGREED,
    DRIFT_DIVERGED,
    DRIFT_ERROR,
    DRIFT_LEDGER_AHEAD,
    DRIFT_RAILS_AHEAD,
    DRIFT_UV_AHEAD,
    STATUS_PENDING,
    STATUS_POSTED,
    STATUS_SETTLED,
    GlobalLedgerSyncError,
    GlobalLedgerSyncOrchestrator,
    UetrStateStore,
    _classify_drift,
    _normalise_status,
    resolve_lick_hmac_key,
)

# ──────────────────────────────────────────────────────────────────────
# Fake HTTP caller
# ──────────────────────────────────────────────────────────────────────


class FakeHttp:
    """Endpoint URL -> body-or-exception.  Records call log."""

    def __init__(self, responses: Dict[str, Any]):
        self._responses = dict(responses)
        self.calls: List[Dict[str, Any]] = []

    def __call__(self, url: str, headers: Dict[str, str], timeout: float) -> Any:
        self.calls.append({"url": url, "headers": dict(headers), "timeout": timeout})
        if url not in self._responses:
            raise ValueError(f"no fake response registered for {url}")
        body = self._responses[url]
        if isinstance(body, Exception):
            raise body
        return body


def _fixed_clock():
    t = datetime(2027, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
    return lambda: t


def _env(**overrides: str) -> Dict[str, str]:
    base = {
        "GLOBAL_SYNC_RAILS_ENDPOINT": "https://rails.example/{uetr}",
        "GLOBAL_SYNC_UV_ENDPOINT": "https://uv.example/{uetr}",
        "GLOBAL_SYNC_LEDGER_ENDPOINT": "https://ledger.example/{uetr}",
        "LICK_HMAC_KEY": "0x" + "aa" * 16,
        "GLOBAL_SYNC_UETR_FILE": "",  # overridden via provider in tests
    }
    base.update(overrides)
    return base


def _make_orch(
    tmp_path: Path,
    http: FakeHttp,
    uetrs: List[str],
    *,
    env: Dict[str, str] = None,
) -> GlobalLedgerSyncOrchestrator:
    store = UetrStateStore(tmp_path / "state.json")
    return GlobalLedgerSyncOrchestrator(
        state_store=store,
        http_caller=http,
        env=env or _env(),
        uetr_provider=lambda: list(uetrs),
        clock=_fixed_clock(),
        evidence_dir=tmp_path / "evidence",
    )


# ──────────────────────────────────────────────────────────────────────
# Config fail-closed
# ──────────────────────────────────────────────────────────────────────


def test_missing_rails_endpoint_raises(tmp_path: Path):
    env = _env()
    del env["GLOBAL_SYNC_RAILS_ENDPOINT"]
    with pytest.raises(GlobalLedgerSyncError, match="GLOBAL_SYNC_RAILS_ENDPOINT"):
        GlobalLedgerSyncOrchestrator(
            state_store=UetrStateStore(tmp_path / "s.json"),
            http_caller=FakeHttp({}),
            env=env,
            uetr_provider=lambda: [],
        )


def test_missing_uv_endpoint_raises(tmp_path: Path):
    env = _env()
    env["GLOBAL_SYNC_UV_ENDPOINT"] = ""
    with pytest.raises(GlobalLedgerSyncError, match="GLOBAL_SYNC_UV_ENDPOINT"):
        GlobalLedgerSyncOrchestrator(
            state_store=UetrStateStore(tmp_path / "s.json"),
            http_caller=FakeHttp({}),
            env=env,
            uetr_provider=lambda: [],
        )


def test_missing_ledger_endpoint_raises(tmp_path: Path):
    env = _env()
    del env["GLOBAL_SYNC_LEDGER_ENDPOINT"]
    with pytest.raises(GlobalLedgerSyncError, match="GLOBAL_SYNC_LEDGER_ENDPOINT"):
        GlobalLedgerSyncOrchestrator(
            state_store=UetrStateStore(tmp_path / "s.json"),
            http_caller=FakeHttp({}),
            env=env,
            uetr_provider=lambda: [],
        )


def test_missing_hmac_key_raises(tmp_path: Path):
    env = _env()
    env["LICK_HMAC_KEY"] = ""
    with pytest.raises(GlobalLedgerSyncError, match="LICK_HMAC_KEY"):
        GlobalLedgerSyncOrchestrator(
            state_store=UetrStateStore(tmp_path / "s.json"),
            http_caller=FakeHttp({}),
            env=env,
            uetr_provider=lambda: [],
        )


def test_no_uetr_source_raises(tmp_path: Path):
    env = _env()
    # no provider AND no file env var → fail-closed
    with pytest.raises(GlobalLedgerSyncError, match="GLOBAL_SYNC_UETR_FILE"):
        GlobalLedgerSyncOrchestrator(
            state_store=UetrStateStore(tmp_path / "s.json"),
            http_caller=FakeHttp({}),
            env=env,
        )


def test_uetr_file_missing_raises(tmp_path: Path):
    env = _env(GLOBAL_SYNC_UETR_FILE=str(tmp_path / "does-not-exist.txt"))
    orch = GlobalLedgerSyncOrchestrator(
        state_store=UetrStateStore(tmp_path / "s.json"),
        http_caller=FakeHttp({}),
        env=env,
        clock=_fixed_clock(),
    )
    with pytest.raises(GlobalLedgerSyncError, match="does not exist"):
        orch.run_tick()


# ──────────────────────────────────────────────────────────────────────
# LICK HMAC key resolution parity
# ──────────────────────────────────────────────────────────────────────


def test_resolve_lick_hmac_key_0x_hex():
    assert resolve_lick_hmac_key("0xdeadbeef") == b"\xde\xad\xbe\xef"


def test_resolve_lick_hmac_key_raw_hex():
    assert resolve_lick_hmac_key("deadbeef") == b"\xde\xad\xbe\xef"


def test_resolve_lick_hmac_key_utf8_fallback():
    assert resolve_lick_hmac_key("hello world") == b"hello world"


def test_resolve_lick_hmac_key_blank_raises():
    with pytest.raises(GlobalLedgerSyncError):
        resolve_lick_hmac_key("")
    with pytest.raises(GlobalLedgerSyncError):
        resolve_lick_hmac_key("   ")


def test_resolve_lick_hmac_key_bad_0x_hex_raises():
    with pytest.raises(GlobalLedgerSyncError, match="not valid hex"):
        resolve_lick_hmac_key("0xzz")


# ──────────────────────────────────────────────────────────────────────
# Status normalisation
# ──────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("PENDING", STATUS_PENDING),
        ("POSTED", STATUS_POSTED),
        ("SETTLED", STATUS_SETTLED),
        ("ACSC", STATUS_SETTLED),
        ("ACSP", STATUS_POSTED),
        ("RCVD", STATUS_PENDING),
        ("SYNCED", STATUS_POSTED),
        ("SYNCED_POSTED", STATUS_POSTED),
        ("SYNCED_SETTLED", STATUS_SETTLED),
        ("SYNCED_PENDING", STATUS_PENDING),
        ("VERIFIED", STATUS_SETTLED),
        ("VISIBLE", STATUS_PENDING),
        ("SPENDABLE", STATUS_SETTLED),
        ("settled", STATUS_SETTLED),  # case-insensitive
        ("FINAL", STATUS_SETTLED),  # koreStatus terminal state
        ("  posted  ", STATUS_POSTED),  # trims whitespace
    ],
)
def test_normalise_status_canonical(raw: str, expected: str):
    assert _normalise_status(raw) == expected


def test_normalise_status_unknown_returns_none():
    assert _normalise_status("REJECTED") is None
    assert _normalise_status("CANCELLED") is None
    assert _normalise_status(None) is None
    assert _normalise_status(42) is None


# ──────────────────────────────────────────────────────────────────────
# Drift classification
# ──────────────────────────────────────────────────────────────────────


def test_classify_agreed():
    assert (
        _classify_drift(STATUS_SETTLED, STATUS_SETTLED, STATUS_SETTLED) == DRIFT_AGREED
    )
    assert (
        _classify_drift(STATUS_PENDING, STATUS_PENDING, STATUS_PENDING) == DRIFT_AGREED
    )


def test_classify_rails_ahead():
    assert (
        _classify_drift(STATUS_SETTLED, STATUS_POSTED, STATUS_POSTED)
        == DRIFT_RAILS_AHEAD
    )
    assert (
        _classify_drift(STATUS_POSTED, STATUS_PENDING, STATUS_PENDING)
        == DRIFT_RAILS_AHEAD
    )


def test_classify_uv_ahead():
    assert (
        _classify_drift(STATUS_POSTED, STATUS_SETTLED, STATUS_POSTED) == DRIFT_UV_AHEAD
    )


def test_classify_ledger_ahead():
    assert (
        _classify_drift(STATUS_POSTED, STATUS_POSTED, STATUS_SETTLED)
        == DRIFT_LEDGER_AHEAD
    )


def test_classify_diverged_three_way():
    # Three distinct states → DIVERGED
    assert (
        _classify_drift(STATUS_SETTLED, STATUS_POSTED, STATUS_PENDING) == DRIFT_DIVERGED
    )


def test_classify_diverged_two_top_one_bottom():
    # Rails + UV settled, ledger pending → two ahead, one behind
    # Not a single-source lead, so DIVERGED.
    assert (
        _classify_drift(STATUS_SETTLED, STATUS_SETTLED, STATUS_PENDING)
        == DRIFT_DIVERGED
    )


def test_classify_error_on_missing():
    assert _classify_drift(None, STATUS_SETTLED, STATUS_SETTLED) == DRIFT_ERROR
    assert _classify_drift(STATUS_POSTED, None, STATUS_POSTED) == DRIFT_ERROR
    assert _classify_drift(STATUS_POSTED, STATUS_POSTED, None) == DRIFT_ERROR


# ──────────────────────────────────────────────────────────────────────
# tick() happy path
# ──────────────────────────────────────────────────────────────────────


def test_tick_agreed_all_three_sources(tmp_path: Path):
    uetr = "550e8400-e29b-41d4-a716-446655440000"
    http = FakeHttp(
        {
            f"https://rails.example/{uetr}": {"status": "ACSC"},
            f"https://uv.example/{uetr}": {"status": "VERIFIED"},
            f"https://ledger.example/{uetr}": {"status": "SETTLED"},
        }
    )
    orch = _make_orch(tmp_path, http, [uetr])
    result = orch.run_tick()
    assert len(result.reconciliations) == 1
    rec = result.reconciliations[0]
    assert rec.drift == DRIFT_AGREED
    assert rec.rails.status == STATUS_SETTLED
    assert rec.uv.status == STATUS_SETTLED
    assert rec.ledger.status == STATUS_SETTLED
    assert result.summary[DRIFT_AGREED] == 1


def test_tick_rails_ahead_classified_correctly(tmp_path: Path):
    uetr = "550e8400-e29b-41d4-a716-446655440001"
    http = FakeHttp(
        {
            f"https://rails.example/{uetr}": {"status": "ACSC"},
            f"https://uv.example/{uetr}": {"status": "ANCHORED"},
            f"https://ledger.example/{uetr}": {"status": "POST"},
        }
    )
    orch = _make_orch(tmp_path, http, [uetr])
    result = orch.run_tick()
    assert result.reconciliations[0].drift == DRIFT_RAILS_AHEAD
    assert result.summary[DRIFT_RAILS_AHEAD] == 1


def test_tick_per_uetr_transport_error_does_not_halt(tmp_path: Path):
    uetr_good = "550e8400-e29b-41d4-a716-446655440002"
    uetr_bad = "550e8400-e29b-41d4-a716-446655440003"
    http = FakeHttp(
        {
            f"https://rails.example/{uetr_good}": {"status": "POSTED"},
            f"https://uv.example/{uetr_good}": {"status": "POSTED"},
            f"https://ledger.example/{uetr_good}": {"status": "POSTED"},
            # bad UETR blows up on rails
            f"https://rails.example/{uetr_bad}": ConnectionError("boom"),
            f"https://uv.example/{uetr_bad}": {"status": "POSTED"},
            f"https://ledger.example/{uetr_bad}": {"status": "POSTED"},
        }
    )
    orch = _make_orch(tmp_path, http, [uetr_good, uetr_bad])
    result = orch.run_tick()
    assert len(result.reconciliations) == 2
    recs = {r.uetr: r for r in result.reconciliations}
    assert recs[uetr_good].drift == DRIFT_AGREED
    assert recs[uetr_bad].drift == DRIFT_ERROR
    assert recs[uetr_bad].rails.error is not None
    assert "boom" in recs[uetr_bad].rails.error
    # And both other sources returned cleanly for the bad UETR.
    assert recs[uetr_bad].uv.status == STATUS_POSTED
    assert recs[uetr_bad].ledger.status == STATUS_POSTED


def test_tick_unknown_status_sets_per_source_error(tmp_path: Path):
    uetr = "550e8400-e29b-41d4-a716-446655440004"
    http = FakeHttp(
        {
            f"https://rails.example/{uetr}": {"status": "REJECTED"},  # unknown
            f"https://uv.example/{uetr}": {"status": "POSTED"},
            f"https://ledger.example/{uetr}": {"status": "POSTED"},
        }
    )
    orch = _make_orch(tmp_path, http, [uetr])
    result = orch.run_tick()
    rec = result.reconciliations[0]
    assert rec.rails.status is None
    assert rec.rails.error is not None
    assert "REJECTED" in rec.rails.error
    assert rec.drift == DRIFT_ERROR


# ──────────────────────────────────────────────────────────────────────
# Evidence pack integrity
# ──────────────────────────────────────────────────────────────────────


def test_evidence_is_deterministic_across_two_ticks(tmp_path: Path):
    uetr = "550e8400-e29b-41d4-a716-446655440005"
    responses = {
        f"https://rails.example/{uetr}": {"status": "SETTLED"},
        f"https://uv.example/{uetr}": {"status": "SETTLED"},
        f"https://ledger.example/{uetr}": {"status": "SETTLED"},
    }
    # Same inputs + same clock → byte-identical evidence payload, sha and sig.
    o1 = _make_orch(tmp_path / "a", FakeHttp(dict(responses)), [uetr])
    o2 = _make_orch(tmp_path / "b", FakeHttp(dict(responses)), [uetr])
    r1 = o1.run_tick()
    r2 = o2.run_tick()
    assert r1.canonical_payload() == r2.canonical_payload()
    assert r1.evidence_sha256 == r2.evidence_sha256
    assert r1.evidence_signature == r2.evidence_signature


def test_signature_verifies_against_hmac_key(tmp_path: Path):
    uetr = "550e8400-e29b-41d4-a716-446655440006"
    http = FakeHttp(
        {
            f"https://rails.example/{uetr}": {"status": "POSTED"},
            f"https://uv.example/{uetr}": {"status": "POSTED"},
            f"https://ledger.example/{uetr}": {"status": "POSTED"},
        }
    )
    orch = _make_orch(tmp_path, http, [uetr])
    result = orch.run_tick()

    canonical_bytes = json.dumps(
        result.canonical_payload(), sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    assert hashlib.sha256(canonical_bytes).hexdigest() == result.evidence_sha256
    # Use the same key resolution as the orchestrator — raw hex → bytes.
    key = resolve_lick_hmac_key("0x" + "aa" * 16)
    expected_sig = hmac.new(key, canonical_bytes, hashlib.sha256).hexdigest()
    assert expected_sig == result.evidence_signature


def test_evidence_file_written_with_payload_sha_sig(tmp_path: Path):
    uetr = "550e8400-e29b-41d4-a716-446655440007"
    http = FakeHttp(
        {
            f"https://rails.example/{uetr}": {"status": "POSTED"},
            f"https://uv.example/{uetr}": {"status": "POSTED"},
            f"https://ledger.example/{uetr}": {"status": "POSTED"},
        }
    )
    orch = _make_orch(tmp_path, http, [uetr])
    result = orch.run_tick()
    assert result.evidence_path is not None
    envelope = json.loads(Path(result.evidence_path).read_text())
    assert envelope["signature_algo"] == "HMAC-SHA256"
    assert envelope["sha256"] == result.evidence_sha256
    assert envelope["signature"] == result.evidence_signature
    assert envelope["payload"] == result.canonical_payload()


# ──────────────────────────────────────────────────────────────────────
# Cursor / state persistence
# ──────────────────────────────────────────────────────────────────────


def test_state_store_round_trip(tmp_path: Path):
    store = UetrStateStore(tmp_path / "state.json")
    assert store.load() == {}
    store.save(
        {"u1": {"drift": DRIFT_AGREED, "observed_at": "2027-01-01T00:00:00+00:00"}}
    )
    reloaded = store.load()
    assert reloaded == {
        "u1": {"drift": DRIFT_AGREED, "observed_at": "2027-01-01T00:00:00+00:00"}
    }


def test_state_store_rejects_malformed(tmp_path: Path):
    path = tmp_path / "bad.json"
    path.write_text("not json")
    store = UetrStateStore(path)
    with pytest.raises(GlobalLedgerSyncError, match="not valid JSON"):
        store.load()


def test_state_store_rejects_non_object(tmp_path: Path):
    path = tmp_path / "arr.json"
    path.write_text("[1,2,3]")
    store = UetrStateStore(path)
    with pytest.raises(GlobalLedgerSyncError, match="must be a JSON object"):
        store.load()


def test_tick_persists_state_across_ticks(tmp_path: Path):
    uetr = "550e8400-e29b-41d4-a716-446655440008"
    http = FakeHttp(
        {
            f"https://rails.example/{uetr}": {"status": "SETTLED"},
            f"https://uv.example/{uetr}": {"status": "SETTLED"},
            f"https://ledger.example/{uetr}": {"status": "SETTLED"},
        }
    )
    orch = _make_orch(tmp_path, http, [uetr])
    orch.run_tick()
    persisted = json.loads((tmp_path / "state.json").read_text())
    assert uetr in persisted
    entry = persisted[uetr]
    assert entry["drift"] == DRIFT_AGREED
    assert entry["rails_status"] == STATUS_SETTLED
    assert entry["uv_status"] == STATUS_SETTLED
    assert entry["ledger_status"] == STATUS_SETTLED


# ──────────────────────────────────────────────────────────────────────
# run_forever
# ──────────────────────────────────────────────────────────────────────


def test_run_forever_respects_max_ticks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    uetr = "550e8400-e29b-41d4-a716-446655440009"
    http = FakeHttp(
        {
            f"https://rails.example/{uetr}": {"status": "POSTED"},
            f"https://uv.example/{uetr}": {"status": "POSTED"},
            f"https://ledger.example/{uetr}": {"status": "POSTED"},
        }
    )
    orch = _make_orch(tmp_path, http, [uetr])
    # Avoid real sleeps in the test.
    import korenet_infrastructure.global_sync.global_ledger_sync_orchestrator as mod

    sleeps: List[float] = []
    monkeypatch.setattr(mod.time, "sleep", lambda s: sleeps.append(s))
    orch.run_forever(max_ticks=3)
    # 3 ticks → 2 sleeps between them (no trailing sleep).
    assert len(sleeps) == 2


# ──────────────────────────────────────────────────────────────────────
# Endpoint template expansion
# ──────────────────────────────────────────────────────────────────────


def test_endpoint_template_with_placeholder(tmp_path: Path):
    uetr = "550e8400-e29b-41d4-a716-44665544000a"
    http = FakeHttp(
        {
            f"https://rails.example/{uetr}": {"status": "POSTED"},
            f"https://uv.example/{uetr}": {"status": "POSTED"},
            f"https://ledger.example/{uetr}": {"status": "POSTED"},
        }
    )
    orch = _make_orch(tmp_path, http, [uetr])
    orch.run_tick()
    urls = {c["url"] for c in http.calls}
    assert f"https://rails.example/{uetr}" in urls


def test_endpoint_prefix_without_placeholder(tmp_path: Path):
    uetr = "550e8400-e29b-41d4-a716-44665544000b"
    env = _env(
        GLOBAL_SYNC_RAILS_ENDPOINT="https://rails.example/gpi",
        GLOBAL_SYNC_UV_ENDPOINT="https://uv.example/omni/",
        GLOBAL_SYNC_LEDGER_ENDPOINT="https://ledger.example/fabric",
    )
    http = FakeHttp(
        {
            f"https://rails.example/gpi/{uetr}": {"status": "POSTED"},
            f"https://uv.example/omni/{uetr}": {"status": "POSTED"},
            f"https://ledger.example/fabric/{uetr}": {"status": "POSTED"},
        }
    )
    store = UetrStateStore(tmp_path / "state.json")
    orch = GlobalLedgerSyncOrchestrator(
        state_store=store,
        http_caller=http,
        env=env,
        uetr_provider=lambda: [uetr],
        clock=_fixed_clock(),
        evidence_dir=tmp_path / "evidence",
    )
    result = orch.run_tick()
    assert result.reconciliations[0].drift == DRIFT_AGREED
