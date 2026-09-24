"""The app must authenticate over the RAW body and never claim to post."""

import hashlib
import hmac
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "vendor"))

fastapi_testclient = pytest.importorskip("fastapi.testclient")

import app as app_module  # noqa: E402

SECRET = "s3cret"
BIC = "CEKOSKBX"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv(f"BANK_NODE_CALLBACK_SECRET_{BIC}", SECRET)
    # The node reads the environment when a channel is resolved, so rebuild it.
    from bank_node import BankNode

    from korenet_infrastructure.banking_rails.bank_profiles import registered_bics

    app_module._node = BankNode(registered_bics=registered_bics())
    return fastapi_testclient.TestClient(app_module.app)


def _body():
    return json.dumps({"statementId": "ST-1", "entries": []}).encode()


def _sign(body: bytes) -> str:
    return hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()


def test_health_is_plain_ok(client):
    assert client.get("/health").status_code == 200


def test_readiness_reports_registered_banks(client):
    body = client.get("/readyz").json()
    assert body["ready"] is True
    assert body["registeredBanks"] >= 3


def test_readiness_admits_no_ledger_sink_is_configured(client):
    assert client.get("/readyz").json()["ledgerSinkConfigured"] is False


def test_signed_callback_is_accepted(client):
    body = _body()
    r = client.post(
        f"/api/v1/banks/{BIC}/callback",
        content=body,
        headers={"X-Kore-Signature": _sign(body)},
    )
    assert r.status_code == 202
    assert r.json()["accepted"] is True


def test_accepted_callback_states_plainly_that_it_did_not_post(client):
    body = _body()
    r = client.post(
        f"/api/v1/banks/{BIC}/callback",
        content=body,
        headers={"X-Kore-Signature": _sign(body)},
    )
    payload = r.json()
    assert payload["posted"] is False
    assert payload["postingDeferred"] is True


def test_wrong_signature_is_refused(client):
    r = client.post(
        f"/api/v1/banks/{BIC}/callback",
        content=_body(),
        headers={"X-Kore-Signature": "0" * 64},
    )
    assert r.status_code == 401


def test_signature_is_over_the_raw_bytes_not_a_reserialisation(client):
    """Whitespace changes the bytes, so a signature over compact JSON must fail
    against a spaced body even though both parse identically."""
    compact = json.dumps({"a": 1}, separators=(",", ":")).encode()
    spaced = json.dumps({"a": 1}, separators=(", ", ": ")).encode()
    assert json.loads(compact) == json.loads(spaced)
    r = client.post(
        f"/api/v1/banks/{BIC}/callback",
        content=spaced,
        headers={"X-Kore-Signature": _sign(compact)},
    )
    assert r.status_code == 401


def test_unregistered_bank_is_404(client):
    body = _body()
    r = client.post(
        "/api/v1/banks/NOSUCHBIC/callback",
        content=body,
        headers={"X-Kore-Signature": _sign(body)},
    )
    assert r.status_code == 404


def test_bank_without_a_secret_reports_503(client):
    r = client.get("/api/v1/banks/SBZAZAJJ/readiness")
    assert r.status_code == 503
    assert r.json()["ready"] is False


def test_metrics_counts_outcomes(client):
    body = _body()
    client.post(
        f"/api/v1/banks/{BIC}/callback",
        content=body,
        headers={"X-Kore-Signature": _sign(body)},
    )
    client.post(
        f"/api/v1/banks/{BIC}/callback",
        content=body,
        headers={"X-Kore-Signature": "bad"},
    )
    text = client.get("/metrics").text
    assert 'outcome="accepted"' in text
    assert 'outcome="refused"' in text
