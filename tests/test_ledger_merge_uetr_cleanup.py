"""ledger_merge cycle UETR cleanup.

The global-sync tracked set is filtered through ``canonical_uetr`` so
seeded / legacy non-UUID-v4 values cannot pin the cycle at WARN forever,
and last-seen state entries for UETRs no longer tracked are pruned.
"""

from __future__ import annotations

import asyncio
import json

import pytest

from korenet_infrastructure.orchestration.sovereign_stack_unified_orchestrator import (
    SovereignStackUnifiedOrchestrator,
)

VALID_V4_A = "3f4a5b6c-7d8e-4a9b-8c1d-2e3f4a5b6c7d"
VALID_V4_B_URN = "urn:uuid:11111111-2222-4333-8444-555555555555"
VALID_V4_B_CANON = "11111111-2222-4333-8444-555555555555"
INVALID_V3 = "11111111-2222-3333-4444-555555555555"
INVALID_V1 = "12345678-1234-1234-1234-123456789012"
HEX32_V4 = "152be9dfdec34bfbb36f2b0e0509e913"
HEX32_V4_CANON = "152be9df-dec3-4bfb-b36f-2b0e0509e913"


def _run(tmp_path, monkeypatch, uetr_lines, seed_state):
    uetr_file = tmp_path / "uetrs.txt"
    state_file = tmp_path / "state.json"
    uetr_file.write_text("\n".join(uetr_lines))
    state_file.write_text(json.dumps(seed_state))

    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "postgres://fake/db")
    monkeypatch.setenv("SOVEREIGN_ORCHESTRATOR_LIVE_EFFECT", "true")
    monkeypatch.setenv("GLOBAL_SYNC_UETR_FILE", str(uetr_file))
    monkeypatch.setenv("GLOBAL_SYNC_STATE_FILE", str(state_file))
    monkeypatch.setenv("LICK_HMAC_KEY", "testkey")
    # Unreachable endpoints — per-UETR reconcile records ERROR drift, which is
    # fine: the assertions cover the provider filter and prune, not transport.
    for name in ("RAILS", "UV", "LEDGER"):
        monkeypatch.setenv(
            f"GLOBAL_SYNC_{name}_ENDPOINT",
            f"http://127.0.0.1:1/{name.lower()}/{{uetr}}",
        )

    orchestrator = SovereignStackUnifiedOrchestrator()
    result = asyncio.run(orchestrator._cycle_ledger_merge())
    return result, json.loads(state_file.read_text())


def test_invalid_uetrs_excluded_and_reported(tmp_path, monkeypatch) -> None:
    result, state = _run(
        tmp_path,
        monkeypatch,
        [VALID_V4_A, INVALID_V3, INVALID_V1],
        {},
    )
    # Only the valid v4 is tracked; the two seeded values are excluded.
    assert result.items_processed == 1
    assert any(
        "not valid UUID v4" in e and "excluded" in e for e in result.errors
    )
    assert INVALID_V3 not in state and INVALID_V1 not in state


def test_urn_and_hex32_values_normalised_to_canonical(
    tmp_path, monkeypatch
) -> None:
    result, state = _run(
        tmp_path,
        monkeypatch,
        [VALID_V4_A, VALID_V4_B_URN, HEX32_V4],
        {},
    )
    assert result.items_processed == 3
    # State is keyed by canonical form, not the raw stored value.
    assert VALID_V4_B_CANON in state
    assert HEX32_V4_CANON in state
    assert HEX32_V4 not in state


def test_stale_state_entries_pruned(tmp_path, monkeypatch) -> None:
    result, state = _run(
        tmp_path,
        monkeypatch,
        [VALID_V4_A],
        {
            "deadbeef-dead-4ead-8ead-deadbeefdead": {"drift": "DIVERGED"},
            HEX32_V4: {"drift": "DIVERGED"},  # raw key of a still-tracked UETR
            VALID_V4_A: {"drift": "AGREED"},
        },
    )
    assert any("pruned 2 stale" in e for e in result.errors)
    assert "deadbeef-dead-4ead-8ead-deadbeefdead" not in state
    assert HEX32_V4 not in state
    assert VALID_V4_A in state


def test_all_invalid_still_skips_cleanly(tmp_path, monkeypatch) -> None:
    result, _state = _run(tmp_path, monkeypatch, [INVALID_V3], {})
    # Provider yields nothing — the cycle reports SKIPPED, not OK-with-zero.
    assert result.status == "SKIPPED"
    assert any("not valid UUID v4" in e for e in result.errors)
