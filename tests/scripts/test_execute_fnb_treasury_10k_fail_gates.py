from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "Scripts"))

import execute_fnb_treasury_10k_zar_bw_maiden_pasa_gfo36_t0 as runbook  # noqa: E402


def test_fail_gate_raises_structured_error():
    with pytest.raises(runbook.FailGateError) as exc:
        runbook.fail_gate("UNIT_TEST_GATE", {"k": "v"})
    payload = json.loads(str(exc.value))
    assert payload["failGate"] == "UNIT_TEST_GATE"
    assert payload["details"]["k"] == "v"


def test_localhost_api_base_is_detected():
    assert runbook._is_local_api_base("http://127.0.0.1:8080")
    assert runbook._is_local_api_base("https://localhost")
    assert not runbook._is_local_api_base("https://api.korenet.cloud")


def test_sovereign_override_headers_blocked_by_default():
    headers = runbook._headers("cid-test", None, allow_override=False)
    assert "X-KoreNet-Sovereign-Override" not in headers
    assert headers["X-Runbook-Id"] == runbook.RUNBOOK_ID
