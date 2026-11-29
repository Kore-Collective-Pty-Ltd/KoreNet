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


def test_poll_gl_posted_uses_lick_signed_post(monkeypatch):
    calls: list[bool] = []

    def fake_req(*_args, **_kwargs):
        calls.append(bool(_kwargs.get("use_lick")))
        return {
            "ok": True,
            "status_code": 200,
            "body": {"found": True, "glPosted": True},
        }

    monkeypatch.setattr(runbook, "_req", fake_req)
    monkeypatch.setattr(runbook.time, "sleep", lambda *_a, **_k: None)
    result = runbook.poll_gl_posted(
        "https://api.korenet.cloud", {}, uetr="test-uetr", attempts=1
    )
    assert result["verified"] is True
    assert calls == [True]


def test_jwt_token_prefers_korenet_prod_token(monkeypatch):
    monkeypatch.setenv("KORENET_PROD_TOKEN", "prod-token-abc")
    monkeypatch.delenv("KORENET_JWT_TOKEN", raising=False)
    assert runbook._jwt_token() == "prod-token-abc"


def test_fnb_iso20022_uses_lick_and_jwt_headers(monkeypatch):
    calls: list[tuple[bool, str]] = []

    def fake_headers(correlation_id, token, *, allow_override=False):
        assert token == "jwt-for-iso"
        return {
            "Authorization": "Bearer jwt-for-iso",
            "X-Correlation-Id": correlation_id,
        }

    def fake_req(
        api_base,
        method,
        path,
        headers,
        body,
        use_lick=False,
        payment_id=None,
        instruction=None,
    ):
        calls.append((use_lick, path))
        if path.endswith("/pacs008/generate"):
            return {
                "ok": True,
                "status_code": 200,
                "body": {"data": {"messageId": "m1", "xmlContent": "<pacs008/>"}},
            }
        if path.endswith("/rtc/submit"):
            return {"ok": True, "status_code": 200, "body": {"success": True}}
        if path.endswith("/iso20022/initiate"):
            assert headers.get("Authorization") == "Bearer jwt-for-iso"
            assert "pain001Xml" not in (body or {})
            assert body.get("pacs008MessageId") == "m1"
            return {"ok": True, "status_code": 200, "body": {"success": True}}
        return {"ok": False, "status_code": 404, "body": {}}

    monkeypatch.setattr(runbook, "_headers", fake_headers)
    monkeypatch.setattr(runbook, "_jwt_token", lambda: "jwt-for-iso")
    monkeypatch.setattr(runbook, "_req", fake_req)
    runbook.process_pasa_rtc_bank_rail(
        "https://api.korenet.cloud",
        {},
        kore_id="KORE-FNB-10K-TEST",
        uetr="test-uetr",
        correlation_id="cid-iso",
    )
    iso_calls = [c for c in calls if c[1].endswith("/iso20022/initiate")]
    assert iso_calls == [(True, "/api/v1/fnb/iso20022/initiate")]


def test_record_settlement_and_post_gl_calls_execute_then_post(monkeypatch):
    paths: list[str] = []

    def fake_req(
        api_base,
        method,
        path,
        headers,
        body,
        use_lick=False,
        payment_id=None,
        instruction=None,
    ):
        paths.append(path)
        if path.endswith("/settlement/execute"):
            return {
                "ok": True,
                "status_code": 200,
                "body": {
                    "success": True,
                    "data": {"settlementId": "019e6409-f0dc-7f1e-9f1f-0dda36f15c7f"},
                },
            }
        if path.endswith("/transfers/post"):
            return {"ok": True, "status_code": 200, "body": {"glPosted": True}}
        return {"ok": False, "status_code": 404, "body": {}}

    monkeypatch.setattr(runbook, "_req", fake_req)
    result = runbook.record_settlement_and_post_gl(
        "https://api.korenet.cloud",
        {},
        kore_id="KORE-FNB-10K-TEST",
        uetr="test-uetr",
    )
    assert "/api/v1/settlement/execute" in paths
    assert "/api/v1/transfers/post" in paths
    assert result["glPost"]["httpStatus"] == 200


def test_production_auth_env_status_without_secrets(monkeypatch):
    monkeypatch.delenv("KORENET_PROD_TOKEN", raising=False)
    monkeypatch.delenv("KORENET_JWT_TOKEN", raising=False)
    monkeypatch.delenv("JWT_BEARER", raising=False)
    monkeypatch.delenv("KORENET_JWT_SECRET", raising=False)
    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.delenv("KORE_LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("UNIVERSAL_LICK_HMAC_KEY", raising=False)
    status = runbook.production_auth_env_status()
    assert status["lickKeyConfigured"] is False
    assert status["jwtAvailable"] is False
