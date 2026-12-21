"""Tests for the read-only assurance desk console."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sys
import urllib.parse

import requests

sys.path.insert(0, os.path.dirname(__file__))

from consoles import assurance_desk as ad  # noqa: E402
from flask import Flask  # noqa: E402

CONN = (
    "Endpoint=sb://kore-ns.servicebus.windows.net/;"
    "SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=c2VjcmV0"
)

FEED = b"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <title type="text">teams-dispatcher</title>
    <content type="application/xml">
      <SubscriptionDescription xmlns="http://schemas.microsoft.com/netservices/2010/10/servicebus/connect">
        <AccessedAt>2026-10-31T10:00:00Z</AccessedAt>
        <MessageCount>7</MessageCount>
        <CountDetails xmlns:d2p1="http://schemas.microsoft.com/netservices/2011/06/servicebus">
          <d2p1:ActiveMessageCount>4</d2p1:ActiveMessageCount>
          <d2p1:DeadLetterMessageCount>3</d2p1:DeadLetterMessageCount>
          <d2p1:TransferDeadLetterMessageCount>0</d2p1:TransferDeadLetterMessageCount>
        </CountDetails>
        <Status>Active</Status>
      </SubscriptionDescription>
    </content>
  </entry>
</feed>"""


class _Resp:
    def __init__(self, status=200, content=b"", payload=None):
        self.status_code = status
        self.content = content
        self._payload = payload

    def json(self):
        return self._payload


class _Http:
    def __init__(self, handler=None, exc=None):
        self.calls = []
        self.handler = handler or (lambda url, params: _Resp())
        self.exc = exc

    def request(self, method, url, params=None, headers=None, timeout=None):
        self.calls.append(
            {"method": method, "url": url, "params": params, "headers": headers}
        )
        if self.exc:
            raise self.exc
        return self.handler(url, params)


def _client(http, env):
    app = Flask(__name__)
    app.secret_key = "test"
    app.config["TESTING"] = True
    ad.register(app, lambda t, a, b: f"<h1>{t}</h1>{b}", http=http, env=env)
    return app.test_client()


def _login(client):
    with client.session_transaction() as s:
        s["user"] = {"email": "auditor@kore", "roles": ["auditor"]}


def test_nav_and_page_render():
    assert ad.NAV == [("Monitoring", "Assurance Desk", "/assurance-desk")]
    html = _client(_Http(), {}).get("/assurance-desk").get_data(as_text=True)
    assert "Assurance Desk" in html
    assert "/api/workflow-fabric/audit" in html
    assert "/api/workflow-fabric/audit/verify" in html


def test_page_has_no_state_changing_calls():
    assert "method:'POST'" not in ad._BODY
    assert "body:" not in ad._BODY


def test_apis_require_session():
    http = _Http()
    client = _client(
        http, {"SERVICE_BUS_CONNECTION_STRING": CONN, "JAEGER_QUERY_URL": "http://j"}
    )
    for path in (
        "/api/assurance-desk/error-bus",
        "/api/assurance-desk/evidence",
        "/api/assurance-desk/traces?correlationId=corr-12345678",
    ):
        r = client.get(path)
        assert r.status_code == 401
        assert r.headers["X-Correlation-Id"]
    assert http.calls == []


def test_error_bus_activation_required_names_env_var():
    client = _client(_Http(), {})
    _login(client)
    r = client.get("/api/assurance-desk/error-bus")
    assert r.status_code == 503
    body = r.get_json()
    assert body["error"] == "activation_required"
    assert body["missing"] == ["SERVICE_BUS_CONNECTION_STRING"]
    assert "SERVICEBUS-CONNECTION-STRING" in body["detail"]


def test_error_bus_rejects_unresolved_placeholder_and_keyless_strings():
    for raw in (
        "${SERVICEBUS_CONNECTION_STRING}",
        "Endpoint=sb://x.servicebus.windows.net/",
    ):
        client = _client(_Http(), {"SERVICE_BUS_CONNECTION_STRING": raw})
        _login(client)
        assert client.get("/api/assurance-desk/error-bus").status_code == 503


def test_error_bus_reads_subscription_counts_with_sas():
    def handler(url, params):
        if "/korenet-errors/" in url:
            return _Resp(200, FEED)
        return _Resp(404)

    http = _Http(handler)
    client = _client(
        http,
        {
            "SERVICE_BUS_CONNECTION_STRING": CONN,
            "ASSURANCE_ERROR_TOPICS": "korenet-errors,korenet-vault-errors,bad topic!",
        },
    )
    _login(client)
    r = client.get(
        "/api/assurance-desk/error-bus", headers={"X-Correlation-Id": "corr-12345678"}
    )
    assert r.status_code == 200
    assert r.headers["X-Correlation-Id"] == "corr-12345678"
    body = r.get_json()
    assert body["namespace"] == "kore-ns.servicebus.windows.net"
    errors, vault = body["topics"]
    assert errors["state"] == "readable"
    assert errors["deadLetterTotal"] == 3 and errors["activeTotal"] == 4
    assert errors["subscriptions"][0]["subscription"] == "teams-dispatcher"
    assert vault == {"topic": "korenet-vault-errors", "state": "not_found"}
    assert len(http.calls) == 2
    call = http.calls[0]
    assert call["method"] == "GET"
    assert call["url"] == (
        "https://kore-ns.servicebus.windows.net/korenet-errors/subscriptions"
        "?api-version=2021-05"
    )
    assert call["headers"]["X-Correlation-Id"] == "corr-12345678"
    token = call["headers"]["Authorization"]
    fields = dict(
        kv.split("=", 1) for kv in token[len("SharedAccessSignature ") :].split("&")
    )
    assert fields["skn"] == "RootManageSharedAccessKey"
    expected = base64.b64encode(
        hmac.new(
            b"c2VjcmV0",
            f"{fields['sr']}\n{fields['se']}".encode(),
            hashlib.sha256,
        ).digest()
    ).decode()
    assert urllib.parse.unquote_plus(fields["sig"]) == expected


def test_error_bus_unreachable_is_502():
    client = _client(
        _Http(exc=requests.ConnectionError("down")),
        {"SERVICE_BUS_CONNECTION_STRING": CONN},
    )
    _login(client)
    r = client.get("/api/assurance-desk/error-bus")
    assert r.status_code == 502
    assert r.get_json()["error"] == "servicebus_unreachable"


def test_evidence_lists_repo_files_with_digest(tmp_path):
    (tmp_path / "docs" / "compliance").mkdir(parents=True)
    pack = tmp_path / "docs" / "compliance" / "PACK.md"
    pack.write_bytes(b"pack")
    (tmp_path / "docs" / "compliance" / "binary.exe").write_bytes(b"x")
    (tmp_path / "config" / "payroll").mkdir(parents=True)
    (tmp_path / "config" / "payroll" / "audit-pack.yaml").write_text("a: 1\n")
    outside = tmp_path.parent / "outside.md"
    outside.write_text("no")
    (tmp_path / "docs" / "compliance" / "link.md").symlink_to(outside)
    client = _client(_Http(), {"ASSURANCE_EVIDENCE_ROOT": str(tmp_path)})
    _login(client)
    r = client.get("/api/assurance-desk/evidence")
    assert r.status_code == 200
    body = r.get_json()
    assert "not an attestation" in body["note"]
    assert body["packs"] == [
        {
            "path": "config/payroll/audit-pack.yaml",
            "category": "Audit pack definition",
            "bytes": 5,
            "sha256": hashlib.sha256(b"a: 1\n").hexdigest(),
        },
        {
            "path": "docs/compliance/PACK.md",
            "category": "Compliance",
            "bytes": 4,
            "sha256": hashlib.sha256(b"pack").hexdigest(),
        },
    ]


def test_evidence_activation_required_without_checkout(tmp_path):
    client = _client(_Http(), {"ASSURANCE_EVIDENCE_ROOT": str(tmp_path)})
    _login(client)
    r = client.get("/api/assurance-desk/evidence")
    assert r.status_code == 503
    assert r.get_json()["missing"] == ["ASSURANCE_EVIDENCE_ROOT"]


def test_evidence_default_root_is_this_repository():
    client = _client(_Http(), {})
    _login(client)
    r = client.get("/api/assurance-desk/evidence")
    assert r.status_code == 200
    paths = {p["path"] for p in r.get_json()["packs"]}
    assert "docs/compliance/GLOBAL_REGULATOR_TOTALITY_ALIGNMENT_PACK.md" in paths


def test_traces_activation_required_names_env_var():
    client = _client(_Http(), {})
    _login(client)
    r = client.get("/api/assurance-desk/traces?correlationId=corr-12345678")
    assert r.status_code == 503
    assert r.get_json()["missing"] == ["JAEGER_QUERY_URL"]


def test_traces_validates_input():
    http = _Http()
    client = _client(http, {"JAEGER_QUERY_URL": "http://jaeger:16686"})
    _login(client)
    assert client.get("/api/assurance-desk/traces?correlationId=x").status_code == 400
    assert (
        client.get(
            "/api/assurance-desk/traces?correlationId=corr-12345678&service=a%20b"
        ).status_code
        == 400
    )
    assert http.calls == []


TRACE = {
    "traceID": "abc123abc123abc1",
    "spans": [
        {
            "spanID": "1",
            "operationName": "POST /api/v1/workflow/runs",
            "references": [],
            "startTime": 1_000_000,
            "duration": 5_000,
            "processID": "p1",
            "tags": [{"key": "correlation.id", "value": "corr-12345678"}],
        },
        {
            "spanID": "2",
            "operationName": "SQL",
            "references": [{"refType": "CHILD_OF", "spanID": "1"}],
            "startTime": 1_001_000,
            "duration": 6_000,
            "processID": "p2",
            "tags": [{"key": "error", "value": True}],
        },
    ],
    "processes": {
        "p1": {"serviceName": "workflow-fabric"},
        "p2": {"serviceName": "mssql"},
    },
}


def test_traces_search_by_correlation_tag_across_services():
    def handler(url, params):
        if url.endswith("/api/services"):
            return _Resp(payload={"data": ["workflow-fabric", "korenet-api"]})
        if (
            params
            and params["service"] == "workflow-fabric"
            and json.loads(params["tags"]) == {"correlation.id": "corr-12345678"}
        ):
            return _Resp(payload={"data": [TRACE]})
        return _Resp(payload={"data": []})

    http = _Http(handler)
    client = _client(
        http,
        {
            "JAEGER_QUERY_URL": "http://jaeger:16686/",
            "JAEGER_UI_URL": "https://jaeger.korenet.cloud",
        },
    )
    _login(client)
    r = client.get(
        "/api/assurance-desk/traces?correlationId=corr-12345678&lookback=999x",
        headers={"X-Correlation-Id": "desk-12345678"},
    )
    assert r.status_code == 200
    body = r.get_json()
    assert body["servicesSearched"] == ["korenet-api", "workflow-fabric"]
    assert body["traces"] == [
        {
            "traceId": "abc123abc123abc1",
            "spans": 2,
            "services": ["mssql", "workflow-fabric"],
            "rootOperation": "POST /api/v1/workflow/runs",
            "startTimeMicros": 1_000_000,
            "durationMicros": 7_000,
            "errorSpans": 1,
            "url": "https://jaeger.korenet.cloud/trace/abc123abc123abc1",
        }
    ]
    searches = [c for c in http.calls if c["params"]]
    assert len(searches) == 4
    assert all(c["params"]["lookback"] == "7d" for c in searches)
    assert all(c["method"] == "GET" for c in http.calls)
    assert all(c["headers"]["X-Correlation-Id"] == "desk-12345678" for c in http.calls)


def test_traces_direct_trace_id_and_named_service():
    def handler(url, params):
        if url.endswith("/api/traces/abc123abc123abc1"):
            return _Resp(payload={"data": [TRACE]})
        return _Resp(payload={"data": []})

    http = _Http(handler)
    client = _client(http, {"JAEGER_QUERY_URL": "http://jaeger:16686"})
    _login(client)
    r = client.get(
        "/api/assurance-desk/traces?correlationId=abc123abc123abc1&service=mssql"
    )
    assert r.status_code == 200
    assert [t["traceId"] for t in r.get_json()["traces"]] == ["abc123abc123abc1"]
    assert not any(c["url"].endswith("/api/services") for c in http.calls)


def test_traces_unreachable_is_502():
    client = _client(
        _Http(exc=requests.ConnectionError("down")),
        {"JAEGER_QUERY_URL": "http://jaeger:16686"},
    )
    _login(client)
    r = client.get("/api/assurance-desk/traces?correlationId=corr-12345678")
    assert r.status_code == 502
    assert r.get_json()["error"] == "jaeger_unreachable"


def test_console_registers_through_package(monkeypatch):
    import consoles

    monkeypatch.setattr(consoles, "_nav", [])
    app = Flask(__name__)
    loaded = consoles.register_all(app, lambda t, a, b: t)
    assert "assurance_desk" in loaded
    assert ("Monitoring", "Assurance Desk", "/assurance-desk") in consoles.nav_entries()
