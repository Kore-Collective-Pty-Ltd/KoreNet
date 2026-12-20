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

from bank_agent import app as app_module  # noqa: E402
from bank_agent import config  # noqa: E402
from bank_agent import pairing  # noqa: E402
from bank_agent import rtn  # noqa: E402

# The temporary FastAPI stubs above are only needed while importing the
# service modules. Remove them from sys.modules immediately afterwards so
# other tests in a combined pytest process resolve the real fastapi package.
sys.modules.pop("fastapi", None)
sys.modules.pop("fastapi.responses", None)


def _trusted_guard():
    """A PairingGuard holding an active manifest — provenance trusted."""
    manifest = pairing.PairingManifest(
        pairing_id="P-FNB-1",
        bank_node_id="agent-fnb",
        edge_node_id="edge-fnb",
        bank_tenant_id="t",
        kore_tenant_id="k",
        trust_anchor_id="ta",
        mandate_id="m",
        delegation_id="d",
        pairing_certificate="c",
        allowed_operations={"PAYMENT_INSTRUCTION", "LEDGER_SYNC"},
        allowed_message_types=set(),
        allowed_ledger_scopes=set(),
        allowed_settlement_scopes=set(),
        allowed_communication_scopes=set(),
        jurisdiction="ZA",
        issued_at="2025-01-01T00:00:00+00:00",
        expires_at="2999-01-01T00:00:00+00:00",
    )
    return pairing.PairingGuard(manifest)


def _cfg(**over):
    base = dict(
        bank_key="FNB",
        bank_slug="fnb",
        bank_bic="FIRNZAJJ",
        bank_name="FNB",
        node_id="agent-fnb",
        ingestor_url="http://ici",
        webhook_secret_present=True,
        sb_connection_present=False,
        sb_topic="t",
        sb_subscription="s",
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
    app_module._pairing_guard = None
    app_module._state.rtn_by_class.clear()
    app_module._state.instructions.clear()
    app_module._state.rtn_callbacks_ok = 0
    app_module._state.rtn_callbacks_failed = 0
    app_module._state.rtn_early_acks_emitted = 0
    app_module._state.rtn_early_acks_failed = 0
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
    assert (
        rtn.classify_event({"entry": {"direction": "CREDIT", "amount": "1"}})[0]
        == rtn.CLASS_CREDIT_EVIDENCE
    )
    assert (
        rtn.classify_event({"entry": {"direction": "DEBIT", "amount": "1"}})[0]
        == rtn.CLASS_DEBIT_ADVICE
    )


def test_unclassifiable_is_unknown():
    cls, basis = rtn.classify_event({"foo": "bar"})
    assert cls == rtn.CLASS_UNKNOWN
    assert "no classification" in basis


# ---- envelope -----------------------------------------------------------------


def test_envelope_carries_correlation_and_digest_not_raw():
    env = rtn.build_evidence_envelope(
        {
            "uetr": "UETR-9",
            "amount": "100.00",
            "currency": "ZAR",
            "instructionId": "INS-1",
        },
        rtn.CLASS_CREDIT_EVIDENCE,
        "status=ACCC",
        "FNB",
        "fnb",
        "FIRNZAJJ",
        "agent-fnb",
        "cid-1",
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
        {"instructionId": "INS-1"},
        rtn.CLASS_CREDIT_EVIDENCE,
        "x",
        "FNB",
        "fnb",
        "",
        "agent-fnb",
        "cid-9",
    )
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
        app_module,
        "post_statement",
        lambda *a, **k: {
            "httpStatus": 200,
            "correlationId": "c",
            "ingestorResponse": "{}",
        },
    )
    called = []
    monkeypatch.setattr(
        rtn,
        "post_rtn_evidence",
        lambda *a, **k: called.append(1) or {"httpStatus": 200},
    )
    resp = _run(app_module.receive_event(_Request(b'{"unclassifiable": true}'), None))
    assert resp.status_code == 200
    assert resp.content["rtn"]["rtnClass"] == "UNKNOWN"
    assert resp.content["rtn"]["callback"] == "SKIPPED_NOT_EVIDENCE"
    assert called == []


def test_credit_event_emits_callback_and_tracks_instruction(monkeypatch):
    cfg = _cfg()
    app_module._config = cfg
    monkeypatch.setattr(
        app_module,
        "post_statement",
        lambda *a, **k: {
            "httpStatus": 200,
            "correlationId": "c",
            "ingestorResponse": "{}",
        },
    )
    seen = {}

    def fake_cb(url, path, envelope, timeout=30.0):
        seen.update(url=url, path=path, env=envelope)
        return {
            "httpStatus": 200,
            "correlationId": envelope["correlationId"],
            "callbackResponse": "{}",
            "callbackUrl": url + path,
        }

    monkeypatch.setattr(rtn, "post_rtn_evidence", fake_cb)
    resp = _run(
        app_module.receive_event(
            _Request(
                b'{"messageType":"PACS002","status":"ACCC","instructionId":"INS-7","uetr":"U1","amount":"5.00"}'
            ),
            None,
        )
    )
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
        app_module,
        "post_statement",
        lambda *a, **k: {
            "httpStatus": 200,
            "correlationId": "c",
            "ingestorResponse": "{}",
        },
    )

    def boom(*a, **k):
        raise RuntimeError("universal-settlement unreachable")

    monkeypatch.setattr(rtn, "post_rtn_evidence", boom)
    resp = _run(
        app_module.receive_event(
            _Request(b'{"status":"ACCC","instructionId":"INS-8"}'), None
        )
    )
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
        app_module,
        "post_statement",
        lambda *a, **k: {
            "httpStatus": 200,
            "correlationId": "c",
            "ingestorResponse": "{}",
        },
    )
    monkeypatch.setattr(
        rtn,
        "post_rtn_evidence",
        lambda *a, **k: {
            "httpStatus": 404,
            "correlationId": "c",
            "callbackResponse": "not found",
            "callbackUrl": "http://us/api/settlement/callback/rtn",
        },
    )
    resp = _run(
        app_module.receive_event(
            _Request(b'{"status":"ACCC","instructionId":"INS-9"}'), None
        )
    )
    assert resp.content["rtn"]["callback"] == "REJECTED"
    assert resp.content["rtn"]["callbackHttpStatus"] == 404
    assert app_module._state.rtn_callbacks_failed == 1


def test_callback_disabled_still_classifies(monkeypatch):
    cfg = _cfg(rtn_callback_enabled=False)
    app_module._config = cfg
    monkeypatch.setattr(
        app_module,
        "post_statement",
        lambda *a, **k: {
            "httpStatus": 200,
            "correlationId": "c",
            "ingestorResponse": "{}",
        },
    )
    resp = _run(
        app_module.receive_event(
            _Request(b'{"status":"ACCC","instructionId":"INS-10"}'), None
        )
    )
    assert resp.content["rtn"]["rtnClass"] == "CREDIT_EVIDENCE"
    assert resp.content["rtn"]["callback"] == "DISABLED"


def test_ingestor_failure_skips_callback(monkeypatch):
    cfg = _cfg()
    app_module._config = cfg
    monkeypatch.setattr(
        app_module,
        "post_statement",
        lambda *a, **k: {
            "httpStatus": 502,
            "correlationId": "c",
            "ingestorResponse": "down",
        },
    )
    called = []
    monkeypatch.setattr(
        rtn,
        "post_rtn_evidence",
        lambda *a, **k: called.append(1) or {"httpStatus": 200},
    )
    resp = _run(app_module.receive_event(_Request(b'{"status":"ACCC"}'), None))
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


# ---- early ACK (escrow-release acceptance evidence) ----------------------------


def test_early_ack_tokens_detect_acceptance():
    for status in ("ACCP", "ACSC", "ACSP", "ACWC", "ACWP"):
        acked, basis = rtn.detect_early_ack({"status": status})
        assert acked, status
        assert status in basis


def test_early_ack_rejects_terminal_and_receipt_statuses():
    # ACCC/MT910 are posted credit; PDNG/RCVD are mere receipt — none of them
    # are acceptance-for-settlement, so none may issue an early ACK.
    for event in (
        {"status": "ACCC"},
        {"messageType": "MT910"},
        {"status": "PDNG"},
        {"status": "RCVD"},
        {"status": "RJCT"},
        {"foo": "bar"},
    ):
        acked, _ = rtn.detect_early_ack(event)
        assert not acked, event


def test_terminal_token_supersedes_acceptance_token():
    # A mixed event carrying both an acceptance status and terminal credit/
    # rejection must never emit an early ACK — finality wins.
    for event in (
        {"status": "ACCC", "txStatus": "ACSC"},
        {"status": "RJCT", "txStatus": "ACCP"},
    ):
        acked, basis = rtn.detect_early_ack(event)
        assert not acked, event
        assert "terminal" in basis


def test_early_ack_is_not_a_finality_class():
    assert rtn.CLASS_EARLY_ACK not in rtn.EVIDENCE_CLASSES


def test_early_ack_envelope_is_distinct_and_correlated():
    env = rtn.build_early_ack_envelope(
        {
            "status": "ACSC",
            "instructionId": "INS-1",
            "uetr": "UETR-9",
            "amount": "100.00",
            "currency": "ZAR",
        },
        "status=ACSC",
        "FNB",
        "fnb",
        "FIRNZAJJ",
        "agent-fnb",
        "cid-1",
    )
    assert env["messageType"] == "RTN_EARLY_ACK"
    assert env["rtnClass"] == rtn.CLASS_EARLY_ACK
    assert env["earlyAck"] is True
    assert env["instructionId"] == "INS-1"
    assert env["uetr"] == "UETR-9"
    assert env["correlationId"] == "cid-1"
    # upstreamDigest is the instructionHash the escrow oracle verifies against
    assert env["upstreamDigest"].startswith("sha256:")
    assert "upstreamPayload" not in env


def test_acceptance_event_emits_status_evidence_and_early_ack(monkeypatch):
    cfg = _cfg()
    app_module._config = cfg
    app_module._pairing_guard = _trusted_guard()
    monkeypatch.setattr(
        app_module,
        "post_statement",
        lambda *a, **k: {
            "httpStatus": 200,
            "correlationId": "c",
            "ingestorResponse": "{}",
        },
    )
    posted = []

    def fake_cb(url, path, envelope, timeout=30.0):
        posted.append(envelope["messageType"])
        return {
            "httpStatus": 200,
            "correlationId": envelope["correlationId"],
            "callbackResponse": "{}",
            "callbackUrl": url + path,
        }

    monkeypatch.setattr(rtn, "post_rtn_evidence", fake_cb)
    resp = _run(
        app_module.receive_event(
            _Request(
                b'{"messageType":"PACS002","status":"ACSC","instructionId":"INS-20","uetr":"U9"}'
            ),
            None,
        )
    )
    assert resp.status_code == 200
    assert resp.content["rtn"]["rtnClass"] == "STATUS_UPDATE"
    assert resp.content["rtn"]["callback"] == "DELIVERED"
    assert resp.content["rtn"]["earlyAck"] == "DELIVERED"
    # evidence envelope first, early-ACK envelope second — both typed
    assert posted == ["RTN_STATUS_UPDATE", "RTN_EARLY_ACK"]
    assert app_module._state.rtn_early_acks_emitted == 1


def test_credit_evidence_emits_no_early_ack(monkeypatch):
    cfg = _cfg()
    app_module._config = cfg
    monkeypatch.setattr(
        app_module,
        "post_statement",
        lambda *a, **k: {
            "httpStatus": 200,
            "correlationId": "c",
            "ingestorResponse": "{}",
        },
    )
    posted = []
    monkeypatch.setattr(
        rtn,
        "post_rtn_evidence",
        lambda url, path, env, **k: posted.append(env["messageType"])
        or {
            "httpStatus": 200,
            "correlationId": env["correlationId"],
            "callbackResponse": "{}",
            "callbackUrl": url + path,
        },
    )
    resp = _run(
        app_module.receive_event(
            _Request(b'{"status":"ACCC","instructionId":"INS-21"}'), None
        )
    )
    assert resp.content["rtn"]["rtnClass"] == "CREDIT_EVIDENCE"
    assert "earlyAck" not in resp.content["rtn"]
    assert posted == ["RTN_CREDIT_EVIDENCE"]
    assert app_module._state.rtn_early_acks_emitted == 0


def test_early_ack_disabled_reports_disabled(monkeypatch):
    cfg = _cfg(rtn_early_ack_enabled=False)
    app_module._config = cfg
    app_module._pairing_guard = _trusted_guard()
    monkeypatch.setattr(
        app_module,
        "post_statement",
        lambda *a, **k: {
            "httpStatus": 200,
            "correlationId": "c",
            "ingestorResponse": "{}",
        },
    )
    posted = []
    monkeypatch.setattr(
        rtn,
        "post_rtn_evidence",
        lambda url, path, env, **k: posted.append(env["messageType"])
        or {
            "httpStatus": 200,
            "correlationId": env["correlationId"],
            "callbackResponse": "{}",
            "callbackUrl": url + path,
        },
    )
    resp = _run(
        app_module.receive_event(
            _Request(b'{"status":"ACSP","instructionId":"INS-22"}'), None
        )
    )
    assert resp.content["rtn"]["earlyAck"] == "DISABLED"
    # only the status-evidence envelope went out
    assert posted == ["RTN_STATUS_UPDATE"]


def test_early_ack_callback_failure_surfaced(monkeypatch):
    cfg = _cfg()
    app_module._config = cfg
    app_module._pairing_guard = _trusted_guard()
    monkeypatch.setattr(
        app_module,
        "post_statement",
        lambda *a, **k: {
            "httpStatus": 200,
            "correlationId": "c",
            "ingestorResponse": "{}",
        },
    )
    calls = []

    def selective_fail(url, path, env, **k):
        calls.append(env["messageType"])
        if env["messageType"] == "RTN_EARLY_ACK":
            raise RuntimeError("universal-settlement unreachable")
        return {
            "httpStatus": 200,
            "correlationId": env["correlationId"],
            "callbackResponse": "{}",
            "callbackUrl": url + path,
        }

    monkeypatch.setattr(rtn, "post_rtn_evidence", selective_fail)
    resp = _run(
        app_module.receive_event(
            _Request(b'{"status":"ACSC","instructionId":"INS-23"}'), None
        )
    )
    # evidence leg delivered; early-ACK leg failed and is reported — never faked
    assert resp.content["rtn"]["callback"] == "DELIVERED"
    assert resp.content["rtn"]["earlyAck"] == "FAILED"
    assert "unreachable" in resp.content["rtn"]["earlyAckError"]
    assert app_module._state.rtn_early_acks_failed == 1


# ---- provenance gate ----------------------------------------------------------
# Envelopes carry bankId/bankBic as *routing* identity. Only an active pairing
# may mark issuance BANK_DELEGATED; anything else is INTERNAL_OBSERVATION.
# An unauthenticated acceptance must never reach the escrow-release path.


def test_envelope_defaults_to_internal_observation():
    env = rtn.build_evidence_envelope(
        {"instructionId": "INS-1"},
        rtn.CLASS_CREDIT_EVIDENCE,
        "status=ACCC",
        "FNB",
        "fnb",
        "FIRNZAJJ",
        "agent-fnb",
        "cid-1",
    )
    assert env["provenance"]["trusted"] is False
    assert env["provenance"]["issuance"] == "INTERNAL_OBSERVATION"
    # routing identity is still present — provenance is what changes
    assert env["bankBic"] == "FIRNZAJJ"


def test_envelope_stamps_bank_delegated_when_paired():
    prov = {
        "trusted": True,
        "pairingState": "active",
        "issuance": "BANK_DELEGATED",
        "pairingId": "P-FNB-1",
    }
    env = rtn.build_evidence_envelope(
        {"instructionId": "INS-1"},
        rtn.CLASS_CREDIT_EVIDENCE,
        "status=ACCC",
        "FNB",
        "fnb",
        "FIRNZAJJ",
        "agent-fnb",
        "cid-1",
        provenance=prov,
    )
    assert env["provenance"]["issuance"] == "BANK_DELEGATED"
    assert env["provenance"]["pairingId"] == "P-FNB-1"


def test_early_ack_envelope_inherits_provenance():
    env = rtn.build_early_ack_envelope(
        {"status": "ACSC", "instructionId": "INS-1"},
        "status=ACSC",
        "FNB",
        "fnb",
        "FIRNZAJJ",
        "agent-fnb",
        "cid-1",
        provenance={"trusted": False, "issuance": "INTERNAL_OBSERVATION"},
    )
    assert env["provenance"]["issuance"] == "INTERNAL_OBSERVATION"
    assert env["messageType"] == "RTN_EARLY_ACK"


def test_untrusted_acceptance_suppresses_early_ack(monkeypatch):
    """The sharp edge of the gate: an unpaired node observing ACCP-class
    status still emits STATUS_UPDATE evidence (marked INTERNAL_OBSERVATION)
    but must NOT emit RTN_EARLY_ACK — that envelope drives escrow release."""
    cfg = _cfg()
    app_module._config = cfg
    # no _pairing_guard set -> unconfigured -> untrusted
    monkeypatch.setattr(
        app_module,
        "post_statement",
        lambda *a, **k: {
            "httpStatus": 200,
            "correlationId": "c",
            "ingestorResponse": "{}",
        },
    )
    posted = []
    monkeypatch.setattr(
        rtn,
        "post_rtn_evidence",
        lambda url, path, env, **k: posted.append(env)
        or {
            "httpStatus": 200,
            "correlationId": env["correlationId"],
            "callbackResponse": "{}",
            "callbackUrl": url + path,
        },
    )
    resp = _run(
        app_module.receive_event(
            _Request(b'{"status":"ACSC","instructionId":"INS-30"}'), None
        )
    )
    assert resp.content["rtn"]["callback"] == "DELIVERED"
    assert resp.content["rtn"]["earlyAck"] == "SUPPRESSED_UNTRUSTED"
    # only the status evidence went out — and it is marked internal
    assert [e["messageType"] for e in posted] == ["RTN_STATUS_UPDATE"]
    assert posted[0]["provenance"]["issuance"] == "INTERNAL_OBSERVATION"
    assert app_module._state.rtn_early_acks_emitted == 0


def test_trusted_acceptance_stamps_early_ack_delegated(monkeypatch):
    cfg = _cfg()
    app_module._config = cfg
    app_module._pairing_guard = _trusted_guard()
    monkeypatch.setattr(
        app_module,
        "post_statement",
        lambda *a, **k: {
            "httpStatus": 200,
            "correlationId": "c",
            "ingestorResponse": "{}",
        },
    )
    posted = []
    monkeypatch.setattr(
        rtn,
        "post_rtn_evidence",
        lambda url, path, env, **k: posted.append(env)
        or {
            "httpStatus": 200,
            "correlationId": env["correlationId"],
            "callbackResponse": "{}",
            "callbackUrl": url + path,
        },
    )
    resp = _run(
        app_module.receive_event(
            _Request(b'{"status":"ACSC","instructionId":"INS-31"}'), None
        )
    )
    assert resp.content["rtn"]["earlyAck"] == "DELIVERED"
    ack = [e for e in posted if e["messageType"] == "RTN_EARLY_ACK"][0]
    assert ack["provenance"]["issuance"] == "BANK_DELEGATED"
    assert ack["provenance"]["pairingId"] == "P-FNB-1"
