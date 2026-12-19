"""Behavioural tests for POST /api/v1/treasury/payroll/validate-funding-path.

Covers PASS / FAIL / BLOCKED aggregation, the internal-ledger-never-proof-of-
cash rule, blocked-stub runbook posture, and LICK-signed outcome emission.
The endpoint is read-only: these tests assert no ledger posting occurs.
"""
import json
import os
import sys

import pytest

SERVICE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, SERVICE_DIR)

from fastapi.testclient import TestClient  # noqa: E402


RUNBOOK_OK = """
runbookId: RB-PAYROLL-TEST-OK
version: "1.0.0"
status: ACTIVE
contract:
  movesMoney: true
  pnrPreflightRequired: true
  approvalEnvelopeRequired: true
  executablePosture: live
intent:
  declaredLegs:
    - { currency: ZAR, amount: "100", toVaultId: FNB_ZAR_NOMFC_PRIMARY }
"""

RUNBOOK_BLOCKED = """
runbookId: RB-PAYROLL-TEST-BLOCKED
version: "1.0.0"
status: BLOCKED
contract:
  movesMoney: true
  executablePosture: blocked-stub-no-execute-path
intent:
  declaredLegs:
    - { currency: ZAR, amount: "100", toVaultId: FNB_ZAR_NOMFC_PRIMARY }
blockers:
  - id: NO_EXECUTE_PATH
    detail: stub only
  - id: NO_VAULT_TRANSFER_ADAPTER
    detail: no adapter bound
"""


def _write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


@pytest.fixture()
def env(tmp_path, monkeypatch):
    rb_dir = tmp_path / "runbooks"
    rb_dir.mkdir()
    (rb_dir / "rb-ok.yaml").write_text(RUNBOOK_OK, encoding="utf-8")
    (rb_dir / "rb-blocked.yaml").write_text(RUNBOOK_BLOCKED, encoding="utf-8")
    ev_dir = tmp_path / "evidence"
    ev_dir.mkdir()
    audit = tmp_path / "audit.jsonl"
    monkeypatch.setenv("TREASURY_ASSERT_RUNBOOK_DIR", str(rb_dir))
    monkeypatch.setenv("TREASURY_ASSERT_FUNDING_EVIDENCE_DIR", str(ev_dir))
    monkeypatch.setenv("TREASURY_ASSERT_VALIDATION_AUDIT_LOG_PATH", str(audit))
    monkeypatch.setenv("TREASURY_ASSERT_LICK_KEY", "test-lick-key")
    monkeypatch.setenv("TREASURY_ASSERT_AUTH_ENFORCE", "false")
    return {"rb_dir": rb_dir, "ev_dir": ev_dir, "audit": audit}


@pytest.fixture()
def client(env):
    import importlib
    import main
    importlib.reload(main)
    return TestClient(main.app)


def _payload(**over):
    body = {
        "payrollRunbookId": "RB-PAYROLL-TEST-OK",
        "payrollPeriod": "2026-01",
        "expectedFundingSource": "FNB-ZAR-NOSTRO-001",
        "expectedRoute": "VAULT->FNB_ZAR_NOMFC_PRIMARY",
        "expectedSettlementBehavior": "moves-money pnr-preflight-required approval-envelope-required",
        "correlationId": "corr-test-1",
        "causationId": "cause-test-1",
        "evidenceMode": "audit",
    }
    body.update(over)
    return body


def _evidence(env, rec, name="ev1.json"):
    p = env["ev_dir"] / name
    p.write_text(json.dumps(rec), encoding="utf-8")


def test_pass_with_bank_confirmed_evidence(client, env):
    _evidence(env, {
        "evidenceId": "EV-BANK-1",
        "fundingSource": "FNB-ZAR-NOSTRO-001",
        "evidenceClass": "BANK_CONFIRMED",
        "reference": "MT940-2026-01",
        "settlementReference": "SETL-1",
    })
    r = client.post("/api/v1/treasury/payroll/validate-funding-path", json=_payload())
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "PASS", body
    assert "EV-BANK-1" in body["evidenceIds"]
    assert "SETL-1" in body["settlementReferences"]
    assert body["auditIds"]
    assert body["auditPersisted"] is True
    assert body["movesMoney"] is False
    assert body["fabricated"] is False
    assert body["signedOutcome"]["status"] == "SIGNED"
    assert "X-Kore-LICK-Signature" in body["signedOutcome"]["headers"]
    # audit log actually written
    lines = env["audit"].read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["outcomeStatus"] == "PASS"


def test_internal_ledger_only_never_counts_as_cash(client, env):
    _evidence(env, {
        "evidenceId": "EV-LEDGER-1",
        "fundingSource": "FNB-ZAR-NOSTRO-001",
        "evidenceClass": "INTERNAL_LEDGER",
    })
    r = client.post("/api/v1/treasury/payroll/validate-funding-path", json=_payload())
    body = r.json()
    assert body["status"] == "BLOCKED"
    funding = next(c for c in body["checks"] if c["check"] == "funding-source")
    assert funding["status"] == "BLOCKED"
    assert "NOT proof of cash" in funding["detail"]
    assert any(e["exception"] == "BANK_EVIDENCE_MISSING" for e in body["exceptions"])


def test_missing_evidence_is_blocked(client, env):
    r = client.post("/api/v1/treasury/payroll/validate-funding-path", json=_payload())
    body = r.json()
    assert body["status"] == "BLOCKED"
    assert any(e["exception"] == "FUNDING_EVIDENCE_MISSING" for e in body["exceptions"])


def test_blocked_runbook_yields_blocked(client, env):
    _evidence(env, {
        "evidenceId": "EV-BANK-1",
        "fundingSource": "FNB-ZAR-NOSTRO-001",
        "evidenceClass": "BANK_CONFIRMED",
    })
    r = client.post(
        "/api/v1/treasury/payroll/validate-funding-path",
        json=_payload(payrollRunbookId="RB-PAYROLL-TEST-BLOCKED"),
    )
    body = r.json()
    assert body["status"] in {"BLOCKED", "FAIL"}  # blocked posture; adapter absence may FAIL the route leg
    rb = next(c for c in body["checks"] if c["check"] == "runbook-resolution")
    assert rb["status"] == "BLOCKED"
    assert body.get("runbookBlockers")


def test_absent_route_adapter_is_fail(client, env):
    _evidence(env, {
        "evidenceId": "EV-BANK-1",
        "fundingSource": "FNB-ZAR-NOSTRO-001",
        "evidenceClass": "BANK_CONFIRMED",
    })
    r = client.post(
        "/api/v1/treasury/payroll/validate-funding-path",
        json=_payload(payrollRunbookId="RB-PAYROLL-TEST-BLOCKED"),
    )
    body = r.json()
    route = next(c for c in body["checks"] if c["check"] == "route-binding")
    assert route["status"] == "FAIL"
    assert any(e["exception"] == "ROUTE_ADAPTER_ABSENT" for e in body["exceptions"])


def test_unknown_runbook_is_fail(client, env):
    r = client.post(
        "/api/v1/treasury/payroll/validate-funding-path",
        json=_payload(payrollRunbookId="RB-DOES-NOT-EXIST"),
    )
    body = r.json()
    assert body["status"] == "FAIL"
    assert any(e["exception"] == "RUNBOOK_NOT_FOUND" for e in body["exceptions"])


def test_behavior_mismatch_is_fail(client, env):
    _evidence(env, {
        "evidenceId": "EV-BANK-1",
        "fundingSource": "FNB-ZAR-NOSTRO-001",
        "evidenceClass": "BANK_CONFIRMED",
    })
    r = client.post(
        "/api/v1/treasury/payroll/validate-funding-path",
        json=_payload(expectedSettlementBehavior="observe-only no-approval-needed"),
    )
    body = r.json()
    assert body["status"] == "FAIL"
    assert any(
        e["exception"] == "SETTLEMENT_BEHAVIOR_MISMATCH" for e in body["exceptions"]
    )


def test_route_mismatch_is_fail(client, env):
    _evidence(env, {
        "evidenceId": "EV-BANK-1",
        "fundingSource": "FNB-ZAR-NOSTRO-001",
        "evidenceClass": "BANK_CONFIRMED",
    })
    r = client.post(
        "/api/v1/treasury/payroll/validate-funding-path",
        json=_payload(expectedRoute="VAULT->SOMEWHERE_ELSE_ENTIRELY"),
    )
    body = r.json()
    assert body["status"] == "FAIL"
    assert any(e["exception"] == "ROUTE_MISMATCH" for e in body["exceptions"])


def test_no_ledger_posting_occurs(client, env, monkeypatch):
    """Read-only doctrine: the validation path must never touch the ledger."""
    import main
    calls = []
    monkeypatch.setattr(main, "_post_to_ledger",
                        lambda payload: calls.append(payload) or {})
    _evidence(env, {
        "evidenceId": "EV-BANK-1",
        "fundingSource": "FNB-ZAR-NOSTRO-001",
        "evidenceClass": "BANK_CONFIRMED",
    })
    client.post("/api/v1/treasury/payroll/validate-funding-path", json=_payload())
    assert calls == []


def test_unsigned_when_no_lick_key(env, monkeypatch):
    monkeypatch.delenv("TREASURY_ASSERT_LICK_KEY", raising=False)
    monkeypatch.delenv("KORE_LICK_HMAC_KEY", raising=False)
    import importlib
    import main
    importlib.reload(main)
    client = TestClient(main.app)
    r = client.post("/api/v1/treasury/payroll/validate-funding-path", json=_payload())
    body = r.json()
    assert body["signedOutcome"]["status"] == "UNSIGNED_KEY_NOT_PROVISIONED"


def test_real_blocked_runbook_from_repo(client):
    """The canonical blocked-stub runbook resolves and yields BLOCKED."""
    import payroll_funding_validation as pv
    repo_rb = os.path.abspath(
        os.path.join(SERVICE_DIR, "..", "..", "config", "runbooks")
    )
    if not os.path.isdir(repo_rb):
        pytest.skip("repo runbook dir unavailable")
    # point at the real repo runbooks
    os.environ["TREASURY_ASSERT_RUNBOOK_DIR"] = repo_rb
    try:
        rb, err = pv.load_runbook("RB-PAYROLL-VAULT-PREFUND-MULTI-001")
        assert err is None and rb is not None
        blockers = pv.runbook_blocked_reasons(rb)
        assert blockers
        assert any(b["id"] == "NO_VAULT_TRANSFER_ADAPTER" for b in blockers)
    finally:
        os.environ.pop("TREASURY_ASSERT_RUNBOOK_DIR", None)
