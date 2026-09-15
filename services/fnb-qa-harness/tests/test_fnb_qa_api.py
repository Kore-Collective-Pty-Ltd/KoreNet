"""HTTP-surface guarantees for the FNB QA harness.

The properties that matter are negative: without credentials the service must
REFUSE, a refusal must never be mistakable for a bank response, a lapsed QA plan
must refuse only the routes that default a date, and a payment must never be
submitted on a single switch.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import date, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

HERE = os.path.dirname(__file__)
SERVICE_DIR = os.path.abspath(os.path.join(HERE, ".."))

# services/ siblings each own a top-level config.py / app.py / eventbus.py. In a
# combined pytest session the first suite to import wins, so purge and re-prepend
# immediately before importing ours.
for _name in ("app", "config", "eventbus", "fnb_client", "fnb_qa_client", "fnb_transport", "qa_calendar"):
    sys.modules.pop(_name, None)
while SERVICE_DIR in sys.path:
    sys.path.remove(SERVICE_DIR)
sys.path.insert(0, SERVICE_DIR)

import app as harness_app  # noqa: E402
import eventbus  # noqa: E402
import qa_calendar  # noqa: E402
from fnb_qa_client import FnbQaClient  # noqa: E402

CREDENTIALS = {
    "FNB_QA_CLIENT_ID": "test-id",
    "FNB_QA_CLIENT_SECRET": "test-secret",
    "FNB_QA_ACCOUNT_ID": "63002389385",
}


@pytest.fixture
def env(monkeypatch):
    for name in (
        "FNB_QA_CLIENT_ID",
        "FNB_QA_CLIENT_SECRET",
        "FNB_QA_ACCOUNT_ID",
        "FNB_QA_BASE_URL",
        "FNB_QA_SCOPE",
        "FNB_QA_AUTH_CODE",
        "FNB_QA_ALLOW_SEND",
        "FNB_QA_CALENDAR_PATH",
        "SERVICE_BUS_NAMESPACE_FQDN",
    ):
        monkeypatch.delenv(name, raising=False)

    def configure(**values):
        for key, value in values.items():
            monkeypatch.setenv(key, value)
        harness_app._startup()
        harness_app._client = None
        harness_app._counters.clear()
        return TestClient(harness_app.app, raise_server_exceptions=False)

    yield configure
    harness_app._startup()
    harness_app._client = None


@pytest.fixture
def covering_calendar(tmp_path):
    """A plan that always covers today, so these tests do not lapse with the shipped workbook."""
    path = tmp_path / "covering.json"
    path.write_text(
        json.dumps(
            {
                "map": [
                    {
                        "actualDate": date.today().isoformat(),
                        "qaDate": (date.today() + timedelta(days=17)).isoformat(),
                    }
                ],
                "holidays": [],
            }
        ),
        encoding="utf-8",
    )
    return str(path)


def _stub_transport(handler):
    """Install a stub FNB so tests never touch the real bank."""
    return httpx.Client(transport=httpx.MockTransport(handler), base_url="https://api.p.fnb.co.za")


def _with_stub(config, handler):
    harness_app._client = FnbQaClient(config, client=_stub_transport(handler))


# -- liveness / readiness --------------------------------------------------
def test_health_is_up_even_without_credentials(env):
    client = env()
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["service"] == "fnb-qa-harness"


def test_readyz_fails_closed_without_credentials(env):
    client = env()
    resp = client.get("/readyz")
    assert resp.status_code == 503
    body = resp.json()
    assert body["status"] == "not-ready"
    assert any("FNB_QA_CLIENT_SECRET" in gap for gap in body["unmetRequirements"])
    assert body["plan"]["mappedDays"] > 0


def test_readyz_is_ready_with_credentials_and_a_covering_plan(env):
    client = env(**CREDENTIALS)
    resp = client.get("/readyz")
    assert resp.status_code == 200
    assert resp.json()["unmetRequirements"] == []


def test_readyz_stays_ready_when_the_plan_has_expired(env, tmp_path):
    stale = tmp_path / "stale.json"
    stale.write_text(
        json.dumps({"map": [{"actualDate": "2020-01-01", "qaDate": "2020-01-20"}]}),
        encoding="utf-8",
    )
    client = env(**CREDENTIALS, FNB_QA_CALENDAR_PATH=str(stale))
    resp = client.get("/readyz")
    # An expired plan must not pull a reachable harness out of the Service endpoints.
    assert resp.status_code == 200
    body = resp.json()
    assert body["unmetRequirements"] == []
    assert body["plan"]["expired"] is True
    assert any("expired" in note for note in body["advisories"])


def test_readyz_stays_ready_when_the_plan_is_absent(env, tmp_path):
    client = env(**CREDENTIALS, FNB_QA_CALENDAR_PATH=str(tmp_path / "nope.json"))
    resp = client.get("/readyz")
    assert resp.status_code == 200
    assert resp.json()["unmetRequirements"] == []
    assert any("not readable" in note for note in resp.json()["advisories"])


def test_metrics_expose_plan_expiry(env):
    body = env().get("/metrics").text
    assert "fnb_qa_harness_up 1" in body
    assert "fnb_qa_plan_days_remaining" in body
    assert "fnb_qa_plan_expired" in body


# -- calendar surface ------------------------------------------------------
def test_dates_endpoint_matches_what_fnb_confirmed(env):
    resp = env().get("/api/v1/qa/dates", params={"actual_date": "2026-09-07"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["qaDate"] == "2026-09-29"
    assert body["offsetDays"] == 22


def test_dates_endpoint_refuses_an_unmapped_day(env):
    resp = env().get("/api/v1/qa/dates", params={"actual_date": "2027-01-01"})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "FNB_QA_DATE_UNMAPPED"


def test_dates_endpoint_rejects_a_malformed_date(env):
    resp = env().get("/api/v1/qa/dates", params={"actual_date": "07/09/2026"})
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "FNB_QA_BAD_DATE"


def test_calendar_endpoint_reports_the_plan(env):
    plan = env().get("/api/v1/qa/calendar").json()["plan"]
    assert plan["coverageFrom"] == "2026-08-17"
    assert len(plan["distinctOffsets"]) > 1


# -- credential gate -------------------------------------------------------
@pytest.mark.parametrize(
    "method,path,payload",
    [
        ("post", "/api/v1/qa/token", None),
        ("post", "/api/v1/qa/statement", {}),
        ("get", "/api/v1/qa/report/ABC123", None),
        ("post", "/api/v1/qa/unpaids", {"filters": {}}),
        (
            "post",
            "/api/v1/qa/payment",
            {
                "amount": 1.0,
                "creditorName": "x",
                "creditorAccount": "1",
                "creditorBranchId": "2",
            },
        ),
    ],
)
def test_every_bank_call_is_refused_without_credentials(env, method, path, payload):
    client = env()
    resp = client.request(method.upper(), path, json=payload)
    assert resp.status_code == 503
    body = resp.json()
    assert body["status"] == "refused"
    assert body["error"]["code"] == "FNB_QA_CREDENTIALS_ABSENT"
    assert "correlationId" in body


def test_refusal_carries_the_caller_correlation_id(env):
    client = env()
    resp = client.post("/api/v1/qa/token", headers={"X-Correlation-Id": "corr-abc"})
    assert resp.json()["correlationId"] == "corr-abc"


# -- upstream behaviour ----------------------------------------------------
def test_token_success_never_returns_the_access_token(env):
    client = env(**CREDENTIALS)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/apigateway/oauth2/token/v2"
        return httpx.Response(200, json={"access_token": "SECRET", "expires_in": 1800, "token_type": "Bearer"})

    _with_stub(harness_app._config, handler)
    body = client.post("/api/v1/qa/token").json()
    assert body["status"] == "authenticated"
    assert "SECRET" not in json.dumps(body)
    assert body["tokenResponse"]["token_type"] == "Bearer"


def test_upstream_failure_is_surfaced_not_simulated(env):
    client = env(**CREDENTIALS)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text="invalid_client")

    _with_stub(harness_app._config, handler)
    resp = client.post("/api/v1/qa/token")
    assert resp.status_code == 502
    body = resp.json()
    assert body["status"] == "refused"
    assert body["error"]["code"] == "FNB_QA_AUTH_FAILED"


def test_statement_defaults_to_the_qa_date_window(env, covering_calendar):
    client = env(**CREDENTIALS, FNB_QA_CALENDAR_PATH=covering_calendar)
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth2/token/v2"):
            return httpx.Response(200, json={"access_token": "t", "expires_in": 1800})
        seen["body"] = json.loads(request.content)
        seen["headers"] = dict(request.headers)
        return httpx.Response(200, json={"transactions": []})

    _with_stub(harness_app._config, handler)
    resp = client.post("/api/v1/qa/statement", json={"days": 3}, headers={"X-Correlation-Id": "c-1"})
    assert resp.status_code == 200
    expected = qa_calendar.qa_date_for(date.today())
    assert seen["body"]["toDate"] == expected
    assert seen["body"]["accountId"] == CREDENTIALS["FNB_QA_ACCOUNT_ID"]
    assert seen["headers"]["x-request-id"]
    assert seen["headers"]["x-correlation-id"] == "c-1"


# -- payment gating --------------------------------------------------------
def test_payment_builds_without_sending_by_default(env, covering_calendar):
    client = env(**CREDENTIALS, FNB_QA_CALENDAR_PATH=covering_calendar)
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return httpx.Response(200, json={"access_token": "t", "expires_in": 1800})

    _with_stub(harness_app._config, handler)
    body = client.post(
        "/api/v1/qa/payment",
        json={
            "amount": 12.34,
            "creditorName": "Beneficiary",
            "creditorAccount": "63028735596",
            "creditorBranchId": "250655",
        },
    ).json()
    assert body["status"] == "built-not-sent"
    assert body["request"]["paymentInformation"][0]["controlSum"] == 12.34
    assert calls == [], "building a payment must not touch the bank"


def test_payment_send_is_refused_when_the_deployment_switch_is_off(env, covering_calendar):
    client = env(**CREDENTIALS, FNB_QA_CALENDAR_PATH=covering_calendar)
    resp = client.post(
        "/api/v1/qa/payment",
        json={
            "amount": 1.0,
            "creditorName": "Beneficiary",
            "creditorAccount": "63028735596",
            "creditorBranchId": "250655",
            "send": True,
        },
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "FNB_QA_SEND_DISABLED"


def test_payment_submits_only_when_both_switches_are_on(env, covering_calendar):
    client = env(**CREDENTIALS, FNB_QA_ALLOW_SEND="true", FNB_QA_CALENDAR_PATH=covering_calendar)
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth2/token/v2"):
            return httpx.Response(200, json={"access_token": "t", "expires_in": 1800})
        seen["path"] = request.url.path
        seen["headers"] = dict(request.headers)
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"instructionId": "GWX99L-1"})

    _with_stub(harness_app._config, handler)
    body = client.post(
        "/api/v1/qa/payment",
        json={
            "amount": 1.0,
            "creditorName": "Beneficiary",
            "creditorAccount": "63028735596",
            "creditorBranchId": "250655",
            "send": True,
        },
    ).json()
    assert body["status"] == "submitted"
    assert body["response"]["instructionId"] == "GWX99L-1"
    assert seen["path"] == "/apigateway/paymentExecution/initiate/v1"
    assert seen["headers"]["x-idempotency-id"]
    assert seen["body"]["paymentInformation"][0]["requestedExecutionDate"] == body["requestedExecutionDate"]


def test_payment_on_a_qa_holiday_is_flagged(env):
    client = env(**CREDENTIALS)
    body = client.post(
        "/api/v1/qa/payment",
        json={
            "amount": 1.0,
            "creditorName": "Beneficiary",
            "creditorAccount": "63028735596",
            "creditorBranchId": "250655",
            "executionDate": "2026-09-24",
        },
    ).json()
    assert "RSA public holiday" in body["warning"]


def test_negative_amount_is_rejected_by_the_schema(env):
    resp = env(**CREDENTIALS).post(
        "/api/v1/qa/payment",
        json={
            "amount": -1.0,
            "creditorName": "x",
            "creditorAccount": "1",
            "creditorBranchId": "2",
        },
    )
    assert resp.status_code == 422


# -- error routing ---------------------------------------------------------
def test_payment_errors_route_to_the_payment_topic():
    assert eventbus.topic_for("payment") == "korenet-payment-errors"
    assert eventbus.topic_for("infrastructure") == "korenet-infrastructure-errors"
    assert eventbus.topic_for("anything-else") == "korenet-infrastructure-errors"


def test_error_envelope_matches_doctrine_and_names_this_service():
    event = eventbus.build_event("corr-1", "CODE", "message", category="payment", severity="CRITICAL")
    assert event["source"] == "fnb-qa-harness"
    assert event["topic"] == "korenet-payment-errors"
    assert event["error"]["category"] == "payment"
    assert event["correlationId"] == "corr-1"
    assert event["severity"] == "CRITICAL"


def test_publishing_is_log_only_without_a_namespace(monkeypatch):
    monkeypatch.delenv("SERVICE_BUS_NAMESPACE_FQDN", raising=False)
    assert eventbus.enabled() is False
    assert eventbus.publish_error("corr", "CODE", "msg") is False
