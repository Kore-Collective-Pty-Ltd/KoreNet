from __future__ import annotations

import hashlib
import hmac
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

SERVICE_ROOT = Path(__file__).resolve().parents[1] / "services" / "qsm-relay"
sys.path.insert(0, str(SERVICE_ROOT))

from qsm_relay import app as qsm_app  # noqa: E402
from qsm_relay.handoff_matrix import (  # noqa: E402
    SCHEMA,
    HandoffMatrix,
    HandoffMatrixError,
    HandoffRejected,
    clear_matrix_cache,
    get_matrix,
)

SECRET = "test-only-ici-secret"


def _matrix_doc() -> dict:
    return {
        "schema": SCHEMA,
        "version": "test",
        "defaults": {"unknownBankPolicy": "deny"},
        "regions": [
            {"region": "AFRICA_SOUTH", "handoffHub": "qsm-test"},
            {"region": "ASIA_SOUTHEAST", "handoffHub": "qsm-test"},
        ],
        "banks": [
            {
                "bankKey": "fnb",
                "bic": "FIRNZAJJ",
                "slug": "fnb",
                "region": "AFRICA_SOUTH",
                "handoffState": "active",
                "peerPatterns": ["https://matrix.example/{slug}"],
                "corridors": [
                    {"currency": "ZAR", "rails": ["RTGS"], "handoffMode": "edge-envelope"}
                ],
            },
            {
                "bankKey": "disabled-bank",
                "bic": "DISABLED",
                "slug": "disabled-bank",
                "region": "ASIA_SOUTHEAST",
                "handoffState": "disabled",
            },
        ],
    }


@pytest.fixture()
def qsm_client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    matrix = tmp_path / "matrix.json"
    matrix.write_text(json.dumps(_matrix_doc()), encoding="utf-8")
    monkeypatch.setenv("ICI_WEBHOOK_SECRET", SECRET)
    monkeypatch.setenv("QSM_HANDOFF_MATRIX_PATH", str(matrix))
    monkeypatch.setenv("EDGE_PEER_PATTERNS", "https://legacy.example/{slug}")
    clear_matrix_cache()
    with TestClient(qsm_app.app) as client:
        yield client
    clear_matrix_cache()


def _signed_envelope(target_bic: str = "FIRNZAJJ", target_slug: str = "fnb"):
    doc = {
        "schema": "korenet.edge-to-edge.v1",
        "sentAt": "2026-12-11T00:00:00Z",
        "sourceNode": "source-test",
        "sourceBic": "KOREZAJJ",
        "targetBic": target_bic,
        "targetSlug": target_slug,
        "correlationId": "corr-qsm-test",
        "envelope": {"eventType": "statement.instruction", "amount": "0"},
    }
    body = json.dumps(doc, separators=(",", ":")).encode()
    sig = hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    return body, sig


def test_default_handoff_matrix_is_globally_scoped_and_valid():
    clear_matrix_cache()
    matrix = get_matrix()
    summary = matrix.summary()
    assert summary["banks"] >= 100
    assert summary["regions"] == 20
    assert summary["unknownBankPolicy"] == "deny"
    assert set(matrix.regions) == {
        "AFRICA_EAST", "AFRICA_NORTH", "AFRICA_OTHER", "AFRICA_SOUTH",
        "AFRICA_WEST", "AMERICAS_CENTRAL", "AMERICAS_NORTH", "AMERICAS_SOUTH",
        "ASIA_CENTRAL", "ASIA_EAST", "ASIA_SOUTH", "ASIA_SOUTHEAST",
        "EUROPE_EAST", "EUROPE_NORTH", "EUROPE_SOUTH", "EUROPE_WEST",
        "MIDDLE_EAST", "OCEANIA", "OTHER", "RUSSIA_CIS",
    }
    assert matrix.lookup("FIRNZAJJ")["slug"] == "fnb"
    assert matrix.lookup("", "metrobank")["bic"] == "MBTCPHMM"
    assert matrix.lookup("UGBAUGKA")["slug"] == "bank-of-uganda"
    assert matrix.lookup("CEKOSKBX")["slug"] == "csob-sk"
    assert matrix.lookup("CEKOSKBX")["peerPatterns"] == [
        "http://csob-sk-agent-node.korenet.svc.cluster.local"
    ]
    assert matrix.lookup("SGBDBHB2")["region"] == "MIDDLE_EAST"
    assert matrix.lookup("SGBDBHB2")["peerPatterns"] == [
        "http://sgbd-agent-node.korenet.svc.cluster.local:8080"
    ]
    assert matrix.lookup("SBZAZAJJ")["handoffState"] == "active"
    assert "http://standardbank-agent-node.korenet.svc.cluster.local:8080" in matrix.lookup(
        "SBZAZAJJ"
    )["peerPatterns"]
    assert {bank["bic"][4:6] for bank in matrix.banks.values()} >= {
        "ZA", "UG", "JP", "US", "SZ"
    }


def test_default_handoff_matrix_has_evidence_and_no_secret_material():
    clear_matrix_cache()
    matrix = get_matrix()
    assert all(bank.get("sourceEvidence") for bank in matrix.banks.values())
    serialized_banks = json.dumps(matrix.banks, sort_keys=True).lower()
    for forbidden in ("secret", "password", "token", "clientid", "client-id"):
        assert forbidden not in serialized_banks


def test_resolution_deduplicates_patterns_after_template_expansion():
    clear_matrix_cache()
    matrix = get_matrix()
    resolution = matrix.resolve("UGBAUGKA", "bank-of-uganda", "/api/v1/e2e/envelope", [])
    assert len(resolution.urls) == len(set(resolution.urls))
    assert all(url.endswith("/api/v1/e2e/envelope") for url in resolution.urls)


def test_degraded_matrix_bank_fails_closed(tmp_path: Path):
    doc = _matrix_doc()
    doc["banks"][0]["handoffState"] = "degraded"
    path = tmp_path / "degraded.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    matrix = HandoffMatrix.load(path)
    with pytest.raises(HandoffRejected, match="degraded"):
        matrix.resolve("FIRNZAJJ", "fnb", "/api/v1/e2e/envelope", [])


def test_handoff_matrix_rejects_invalid_bank_identity(tmp_path: Path):
    doc = _matrix_doc()
    doc["banks"][0]["bic"] = "bad"
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(HandoffMatrixError, match="invalid BIC"):
        HandoffMatrix.load(path)


def test_handoff_matrix_entries_are_read_only_and_filterable(qsm_client: TestClient):
    resp = qsm_client.get("/api/v1/mesh/handoff-matrix/entries")
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 2
    assert len(body["regionCoverage"]) == 2
    assert "peerPatterns" not in body["banks"][0]
    resp = qsm_client.get(
        "/api/v1/mesh/handoff-matrix/entries", params={"region": "AFRICA_SOUTH"}
    )
    assert resp.status_code == 200
    filtered = resp.json()
    assert filtered["count"] == 1
    assert filtered["banks"][0]["bic"] == "FIRNZAJJ"


def test_handoff_matrix_lookup_is_read_only(qsm_client: TestClient):
    resp = qsm_client.get("/api/v1/mesh/handoff-matrix/FIRNZAJJ")
    assert resp.status_code == 200
    body = resp.json()
    assert body["resolved"] is True
    assert body["matrixHit"] is True
    assert body["region"] == "AFRICA_SOUTH"
    assert body["corridors"][0]["currency"] == "ZAR"
    assert body["peerCandidates"] == 2


def test_matrix_rejects_unknown_bank_when_policy_denies(qsm_client: TestClient):
    resp = qsm_client.get("/api/v1/mesh/handoff-matrix/UNKNOWNB")
    assert resp.status_code == 409
    assert resp.json()["error"] == "BANK_NOT_IN_HANDOFF_MATRIX"


def test_relay_uses_matrix_and_preserves_exact_signed_body(
    qsm_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    calls = []

    class Response:
        status_code = 200
        text = "ok"

    def post(url, *, content, headers, timeout):
        calls.append({"url": url, "content": content, "headers": headers})
        return Response()

    monkeypatch.setattr(qsm_app.httpx, "post", post)
    body, sig = _signed_envelope()
    resp = qsm_client.post(
        "/api/v1/mesh/relay",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-KoreNet-E2E-Signature": sig,
            "X-Correlation-Id": "corr-qsm-test",
        },
    )
    assert resp.status_code == 200
    outcome = resp.json()
    assert outcome["relayed"] is True
    assert outcome["handoff"]["matrixHit"] is True
    assert outcome["handoff"]["routeSource"] == "bank"
    assert outcome["correlationId"] == "corr-qsm-test"
    assert outcome["causationId"] == "corr-qsm-test"
    assert outcome["eventType"] == "qsm.relay.response"
    assert outcome["timestampUtc"]
    assert calls[0]["url"] == "https://matrix.example/fnb/api/v1/e2e/envelope"
    assert calls[0]["content"] == body
    assert calls[0]["headers"]["X-KoreNet-E2E-Signature"] == sig


def test_disabled_matrix_bank_fails_closed_without_dispatch(
    qsm_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    calls = []
    monkeypatch.setattr(
        qsm_app.httpx,
        "post",
        lambda *args, **kwargs: calls.append((args, kwargs)),
    )
    body, sig = _signed_envelope("DISABLED", "disabled-bank")
    resp = qsm_client.post(
        "/api/v1/mesh/relay",
        content=body,
        headers={"X-KoreNet-E2E-Signature": sig},
    )
    assert resp.status_code == 409
    assert resp.json()["error"] == "HANDOFF_DISABLED"
    assert calls == []


def test_edge_chart_exposes_only_the_e2e_envelope_path_to_bank_agents():
    repo_root = Path(__file__).resolve().parents[1]
    ingress = (
        repo_root
        / "Infrastructure/edge-nodes/helm/korenet-edge/templates/ingress.yaml"
    ).read_text(encoding="utf-8")
    network_policy = (
        repo_root
        / "Infrastructure/edge-nodes/helm/korenet-edge/templates/bankagent-networkpolicy.yaml"
    ).read_text(encoding="utf-8")
    assert "path: /api/v1/e2e/envelope" in ingress
    assert "pathType: Exact" in ingress
    assert 'printf "agent-%s-southafricanorth"' in ingress
    assert "kubernetes.io/metadata.name: ingress-nginx" in network_policy


def test_invalid_signature_is_rejected_before_matrix_resolution(qsm_client: TestClient):
    body, _ = _signed_envelope()
    resp = qsm_client.post(
        "/api/v1/mesh/relay",
        content=body,
        headers={"X-KoreNet-E2E-Signature": "bad"},
    )
    assert resp.status_code == 401
