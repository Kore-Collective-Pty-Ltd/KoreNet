from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

SERVICE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

from qsm_relay import app as qsm_app  # noqa: E402
from qsm_relay.handoff_matrix import (  # noqa: E402
    SCHEMA,
    HandoffMatrix,
    clear_matrix_cache,
)


def test_shipped_global_handoff_matrix_is_valid_and_complete():
    matrix = HandoffMatrix.load(
        SERVICE_ROOT / "qsm_relay" / "global_bank_handoff_matrix.json"
    )
    summary = matrix.summary()
    assert summary["banks"] >= 100
    assert summary["regions"] == 20
    assert summary["unknownBankPolicy"] == "deny"
    assert matrix.lookup("UGBAUGKA")["slug"] == "bank-of-uganda"


def test_shipped_matrix_resolves_unique_edge_envelope_urls():
    matrix = HandoffMatrix.load(
        SERVICE_ROOT / "qsm_relay" / "global_bank_handoff_matrix.json"
    )
    resolution = matrix.resolve(
        "UGBAUGKA", "bank-of-uganda", "/api/v1/e2e/envelope", []
    )
    assert resolution.urls
    assert len(resolution.urls) == len(set(resolution.urls))
    assert all(url.endswith("/api/v1/e2e/envelope") for url in resolution.urls)


def test_matrix_entries_response_is_read_only_and_redacts_peer_templates(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
):
    document = {
        "schema": SCHEMA,
        "version": "smoke",
        "defaults": {"unknownBankPolicy": "deny"},
        "regions": [{"region": "AFRICA_SOUTH", "handoffHub": "qsm-test"}],
        "banks": [
            {
                "bankKey": "fnb",
                "bic": "FIRNZAJJ",
                "slug": "fnb",
                "region": "AFRICA_SOUTH",
                "handoffState": "active",
                "peerPatterns": ["https://matrix.example/{slug}"],
            }
        ],
    }
    matrix_path = tmp_path / "matrix.json"
    matrix_path.write_text(json.dumps(document), encoding="utf-8")
    monkeypatch.setenv("QSM_HANDOFF_MATRIX_PATH", str(matrix_path))
    clear_matrix_cache()
    with TestClient(qsm_app.app) as client:
        response = client.get("/api/v1/mesh/handoff-matrix/entries")
    clear_matrix_cache()
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 1
    assert body["banks"][0]["bic"] == "FIRNZAJJ"
    assert "peerPatterns" not in body["banks"][0]
    assert body["eventType"] == "qsm.relay.response"
    assert body["correlationId"]
    assert body["causationId"]
    assert body["timestampUtc"]


def test_discovery_scopes_qsm_relay_to_post_quantum_security():
    import importlib.util

    repo_root = SERVICE_ROOT.parents[1]
    discover_path = repo_root / "Scripts" / "omega_gap_matrix" / "discover.py"
    spec = importlib.util.spec_from_file_location("omega_discover", discover_path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert "F74" in module.classify_families("services/qsm-relay")
