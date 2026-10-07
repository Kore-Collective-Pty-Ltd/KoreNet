"""RTN (rail-termination-node) evidence contract tests.

The RTN terminates the rail leg and emits classified beneficiary-bank
evidence to universal-settlement in addition to the canonical ingestor
statement. These tests pin:

* classification names real message semantics (pacs.002 ACCC -> credit,
  RJCT -> rejection, MT910 -> credit, ledger-entry direction -> class)
* UNKNOWN events produce no universal-settlement callback
* the envelope carries instruction correlation + upstream digest, never
  the raw payload
* callback failure is surfaced, never faked as delivered
* the ingestor forward result is independent of callback success
"""

import asyncio
import json
import sys
import types
from pathlib import Path

import pytest

_httpx = types.ModuleType("httpx")
_httpx.post = lambda *a, **k: (_ for _ in ()).throw(
    AssertionError("httpx.post must be monkeypatched")
)
sys.modules.setdefault("httpx", _httpx)

_uvicorn = types.ModuleType("uvicorn")
_uvicorn.run = lambda *a, **k: None
sys.modules.setdefault("uvicorn", _uvicorn)

_fastapi = types.ModuleType("fastapi")


class _FastAPI:
    def __init__(self, *a, **k):
        pass

    def get(self, *a, **k):
        return lambda fn: fn

    def post(self, *a, **k):
        return lambda fn: fn

    def on_event(self, *a, **k):
        return lambda fn: fn


_fastapi.FastAPI = _FastAPI
_fastapi.Header = lambda default=None, **k: default


class _Request:
    def __init__(self, body: bytes, headers=None):
        self._body = body
        self.headers = headers or {}

    async def body(self):
        return self._body


_fastapi.Request = _Request
sys.modules.setdefault("fastapi", _fastapi)

_responses = types.ModuleType("fastapi.responses")


class _JSONResponse:
    def __init__(self, status_code=200, content=None):
        self.status_code = status_code
        self.content = content or {}


_responses.JSONResponse = _JSONResponse
sys.modules.setdefault("fastapi.responses", _responses)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bank_agent import rtn  # noqa: E402
from bank_agent import app as app_module  # noqa: E402
from bank_agent import config  # noqa: E402


def _cfg(**over):
    base = dict(
        bank_key="FNB", bank_slug="fnb", bank_bic="FIRNZAJJ",
        bank_name="FNB", node_id="agent-fnb",
        ingestor_url="http://ici", webhook_secret_present=True,
        sb_connection_present=False, sb_topic="t", sb_subscription="s",
        universal_settlement_url="http://us",
        rtn_evidence_path="/api/settlement/callback/rtn",
        rtn_callback_enabled=True,
    )
    base.update(over)
    return config.NodeConfig(**base)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in ("ICI_WEBHOOK_SECRET", "KORENET_BANK_KEY", "RTN_CALLBACK_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    app_module._config = None
    app_module._state.rtn_by_class.clear()
    app_module._state.instructions.clear()
    app_module._state.rtn_callbacks_ok = 0
    app_module._state.rtn_callbacks_failed = 0
    app_module._state.rtn_last_callback_error = None
    app_module._state.events_received = 0
    app_module._state.events_forwarded = 0
    app_module._state.events_rejected = 0
    yield


# ---- classifier ---------------------------------------------------------------

def test_pacs002_accc_is_credit_evidence():
    cls, basis = rtn.classify_event({"messageType": "PACS002", "status": "ACCC"})
    assert cls == rtn.CLASS_CREDIT_EVIDENCE
    assert "ACCC" in basis


def test_mt910_is_credit_evidence():
    cls, _ = rtn.classify_event({"messageType": "MT910"})
    assert cls == rtn.CLASS_CREDIT_EVIDENCE


def test_rjct_is_rejection_not_credit():
    cls, _ = rtn.classify_event({"messageType": "PACS002", "status": "RJCT"})
    assert cls == rtn.CLASS_REJECTION


def test_pdng_is_status_update():
    cls, _ = rtn.classify_event({"status": "PDNG"})
    assert cls == rtn.CLASS_STATUS_UPDATE


def test_ledger_entry_direction_maps():
    assert rtn.classify_event(
        {"entry": {"direction": "CREDIT", "amount": "1"}}
    )[0] == rtn.CLASS_CREDIT_EVIDENCE
    assert rtn.classify_event(
        {"entry": {"direction": "DEBIT", "amount": "1"}}
    )[0] == rtn.CLASS_DEBIT_ADVICE


def test_unclassifiable_is_unknown():
    cls, basis = rtn.classify_event({"foo": "bar"})
    assert cls == rtn.CLASS_UNKNOWN
    assert "no classification" in basis


# ---- envelope -----------------------------------------------------------------

def test_envelope_carries_correlation_and_digest_not_raw():
    env = rtn.build_evidence_envelope(
        {"uetr": "UETR-9", "amount": "100.00", "currency": "ZAR",
         "instructionId": "INS-1"},
        rtn.CLASS_CREDIT_EVIDENCE, "status=ACCC",
        "FNB", "fnb", "FIRNZAJJ", "agent-fnb", "cid-1",
    )
    assert env["messageType"] == "RTN_CREDIT_EVIDENCE"
    assert env["instructionId"] == "INS-1"
    assert env["uetr"] == "UETR-9"
    assert env["bankCode"] == "FNB"
    assert env["upstreamDigest"].startswith("sha256:")
    assert "upstreamPayload" not in env
    assert env["correlationId"] == "cid-1"


# ---- callback -----------------------------------------------------------------

def test_post_rtn_evidence_signs_and_posts(monkeypatch):
    monkeypatch.setenv("ICI_WEBHOOK_SECRET", "s3")
    captured = {}

    def fake_post(url, content=None, headers=None, timeout=None):
        captured.update(url=url, headers=headers)
        return types.SimpleNamespace(status_code=200, text="{}")

    monkeypatch.setattr(rtn.httpx, "post", fake_post)
    env = rtn.build_evidence_envelope(
        {"instructionId": "INS-1"}, rtn.CLASS_CREDIT_EVIDENCE, "x",
        "FNB", "fnb", "", "agent-fnb", "cid-9")
    out = rtn.post_rtn_evidence("http://us", "/api/settlement/callback/rtn", env)
    assert out["httpStatus"] == 200
    assert captured["url"] == "http://us/api/settlement/callback/rtn"
    assert captured["headers"]["X-Kore-Signature"].startswith("sha256=")
    assert captured["headers"]["X-Correlation-Id"] == "cid-9"


def _run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def test_unknown_event_skips_callback(monkeypatch):
    cfg = _cfg()
    app_module._config = cfg
    monkeypatch.setattr(
        app_module, "post_statement",
        lambda *a, **k: {"httpStatus": 200, "correlationId": "c",
                         "ingestorResponse": "{}"},
    )
    called = []
    monkeypatch.setattr(
        rtn, "post_rtn_evidence", lambda *a, **k: called.append(1) or {"httpStatus": 200}
    )
    resp = _run(app_module.receive_event(
        _Request(b'{"unclassifiable": true}'), None))
    assert resp.status_code == 200
    assert resp.content["rtn"]["rtnClass"] == "UNKNOWN"
    assert resp.content["rtn"]["callback"] == "SKIPPED_NOT_EVIDENCE"
    assert called == []


def test_credit_event_emits_callback_and_tracks_instruction(monkeypatch):
    cfg = _cfg()
    app_module._config = cfg
    monkeypatch.setattr(
        app_module, "post_statement",
        lambda *a, **k: {"httpStatus": 200, "correlationId": "c",
                         "ingestorResponse": "{}"},
    )
    seen = {}

    def fake_cb(url, path, envelope, timeout=30.0):
        seen.update(url=url, path=path, env=envelope)
        return {"httpStatus": 200, "correlationId": envelope["correlationId"],
                "callbackResponse": "{}", "callbackUrl": url + path}

    monkeypatch.setattr(rtn, "post_rtn_evidence", fake_cb)
    resp = _run(app_module.receive_event(
        _Request(b'{"messageType":"PACS002","status":"ACCC","instructionId":"INS-7","uetr":"U1","amount":"5.00"}'),
        None))
    assert resp.status_code == 200
    assert resp.content["rtn"]["rtnClass"] == "CREDIT_EVIDENCE"
    assert resp.content["rtn"]["callback"] == "DELIVERED"
    assert seen["url"] == "http://us"
    assert seen["env"]["messageType"] == "RTN_CREDIT_EVIDENCE"
    assert app_module._state.instructions["INS-7"]["class"] == "CREDIT_EVIDENCE"
    assert app_module._state.rtn_callbacks_ok == 1


def test_callback_failure_surfaced_not_faked(monkeypatch):
    cfg = _cfg()
    app_module._config = cfg
    monkeypatch.setattr(
        app_module, "post_statement",
        lambda *a, **k: {"httpStatus": 200, "correlationId": "c",
                         "ingestorResponse": "{}"},
    )

    def boom(*a, **k):
        raise RuntimeError("universal-settlement unreachable")

    monkeypatch.setattr(rtn, "post_rtn_evidence", boom)
    resp = _run(app_module.receive_event(
        _Request(b'{"status":"ACCC","instructionId":"INS-8"}'), None))
    # ingestor forward still succeeds — the callback failure is reported,
    # never translated into a fake delivery or a swallowed error.
    assert resp.status_code == 200
    assert resp.content["forwarded"] is True
    assert resp.content["rtn"]["callback"] == "FAILED"
    assert app_module._state.rtn_callbacks_failed == 1
    assert "unreachable" in app_module._state.rtn_last_callback_error


def test_callback_rejection_records_http_status(monkeypatch):
    cfg = _cfg()
    app_module._config = cfg
    monkeypatch.setattr(
        app_module, "post_statement",
        lambda *a, **k: {"httpStatus": 200, "correlationId": "c",
                         "ingestorResponse": "{}"},
    )
    monkeypatch.setattr(rtn, "post_rtn_evidence", lambda *a, **k: {
        "httpStatus": 404, "correlationId": "c", "callbackResponse": "not found",
        "callbackUrl": "http://us/api/settlement/callback/rtn"})
    resp = _run(app_module.receive_event(
        _Request(b'{"status":"ACCC","instructionId":"INS-9"}'), None))
    assert resp.content["rtn"]["callback"] == "REJECTED"
    assert resp.content["rtn"]["callbackHttpStatus"] == 404
    assert app_module._state.rtn_callbacks_failed == 1


def test_callback_disabled_still_classifies(monkeypatch):
    cfg = _cfg(rtn_callback_enabled=False)
    app_module._config = cfg
    monkeypatch.setattr(
        app_module, "post_statement",
        lambda *a, **k: {"httpStatus": 200, "correlationId": "c",
                         "ingestorResponse": "{}"},
    )
    resp = _run(app_module.receive_event(
        _Request(b'{"status":"ACCC","instructionId":"INS-10"}'), None))
    assert resp.content["rtn"]["rtnClass"] == "CREDIT_EVIDENCE"
    assert resp.content["rtn"]["callback"] == "DISABLED"


def test_ingestor_failure_skips_callback(monkeypatch):
    cfg = _cfg()
    app_module._config = cfg
    monkeypatch.setattr(
        app_module, "post_statement",
        lambda *a, **k: {"httpStatus": 502, "correlationId": "c",
                         "ingestorResponse": "down"},
    )
    called = []
    monkeypatch.setattr(
        rtn, "post_rtn_evidence", lambda *a, **k: called.append(1) or {"httpStatus": 200}
    )
    resp = _run(app_module.receive_event(
        _Request(b'{"status":"ACCC"}'), None))
    assert resp.status_code == 502
    assert resp.content["rtn"] is None
    assert called == []


def test_status_reports_rtn_block():
    cfg = _cfg()
    app_module._config = cfg
    out = app_module.status()
    assert out["rtn"]["evidencePath"] == "/api/settlement/callback/rtn"
    assert out["rtn"]["callbackEnabled"] is True
    assert "byClass" in out["rtn"]
