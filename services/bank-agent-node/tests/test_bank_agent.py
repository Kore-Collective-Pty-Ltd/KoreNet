"""Contract tests for bank-agent-node — a money-path observation conduit.

The node's doctrine is "a conduit, never a simulator": bank-observed events
are canonicalised and forwarded to the inward-confirmation-ingestor under an
HMAC-signed BANK_API statement. These tests pin that contract:

* forwarding fails closed when ICI_WEBHOOK_SECRET is absent
* the signature is a sha256 HMAC over the exact serialized body
* an ingestor rejection is surfaced (502 + rejection counter), never swallowed
* a ledger event addressed to a different bank slug is refused (409)
* statement documents keep the bank's literal amount/reference
"""

import asyncio
import hmac as _hmac
import hashlib
import json
import os
import sys
import types
from pathlib import Path

import pytest

# Stub heavy runtime deps so the module logic is exercised in isolation.
_httpx = types.ModuleType("httpx")


def _unpatched_post(*a, **k):  # pragma: no cover - guard rail
    raise AssertionError("httpx.post must be monkeypatched in tests")


_httpx.post = _unpatched_post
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


def _Header(default=None, **_k):
    return default


class _Request:
    def __init__(self, body: bytes, headers=None):
        self._body = body
        self.headers = headers or {}

    async def body(self):
        return self._body


_fastapi.FastAPI = _FastAPI
_fastapi.Header = _Header
_fastapi.Request = _Request
sys.modules.setdefault("fastapi", _fastapi)

_responses = types.ModuleType("fastapi.responses")


class _JSONResponse:
    def __init__(self, status_code=200, content=None):
        self.status_code = status_code
        self.content = content if content is not None else {}


_responses.JSONResponse = _JSONResponse
sys.modules.setdefault("fastapi.responses", _responses)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bank_agent import app as app_module  # noqa: E402
from bank_agent import config, forward  # noqa: E402

SECRET = "test-hmac-secret"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in (
        "ICI_WEBHOOK_SECRET",
        "KORENET_BANK_KEY",
        "KORENET_BANK_SLUG",
        "EDGE_INSTRUCTION_BUS_URL",
        "ICI_WEBHOOK_URL",
    ):
        monkeypatch.delenv(key, raising=False)
    app_module._config = None
    app_module._state.events_received = 0
    app_module._state.events_forwarded = 0
    app_module._state.events_rejected = 0
    app_module._state.events_skipped = 0
    app_module._state.last_skip_reason = None
    app_module._state.last_error = None
    yield


def test_post_statement_fails_closed_without_secret(monkeypatch):
    with pytest.raises(RuntimeError, match="ICI_WEBHOOK_SECRET"):
        forward.post_statement("http://ici", {}, "FNB", "agent-fnb")


def test_sign_is_sha256_hmac():
    body = b'{"a":1}'
    expected = "sha256=" + _hmac.new(
        SECRET.encode(), body, hashlib.sha256
    ).hexdigest()
    assert forward.sign(SECRET, body) == expected


def test_post_statement_signs_exact_body(monkeypatch):
    monkeypatch.setenv("ICI_WEBHOOK_SECRET", SECRET)
    captured = {}

    def fake_post(url, content=None, headers=None, timeout=None):
        captured["url"] = url
        captured["content"] = content
        captured["headers"] = headers
        return types.SimpleNamespace(status_code=200, text="{}")

    monkeypatch.setattr(forward.httpx, "post", fake_post)
    event = {"canonical": {"amount": "10.00", "currency": "ZAR",
                           "account": "62XXXX", "reference": "UETR-1"}}
    result = forward.post_statement("http://ici", event, "FNB", "agent-fnb")

    assert result["httpStatus"] == 200
    assert captured["url"] == "http://ici" + forward.STATEMENT_ROUTE
    assert captured["headers"]["X-Kore-Signature"] == forward.sign(
        SECRET, captured["content"]
    )
    doc = json.loads(captured["content"])
    assert doc["bankName"] == "FNB"
    assert doc["entries"][0]["amount"] == "10.00"
    assert doc["entries"][0]["creditDebit"] == "CRDT"


def test_statement_doc_uses_ledger_entry_fallbacks():
    event = {
        "entry": {
            "accountId": "ACC-9",
            "endToEndId": "E2E-77",
            "amount": "5.50",
            "currency": "USD",
            "direction": "DEBIT",
        }
    }
    doc = forward.build_statement_doc("ABSA", "agent-absa", event)
    entry = doc["entries"][0]
    assert doc["account"] == "ACC-9"
    assert entry["accountServicerReference"] == "E2E-77"
    assert entry["creditDebit"] == "DBIT"
    assert entry["amount"] == "5.50"


def test_statement_doc_serializes_numeric_amount_as_exact_decimal_string():
    event = {
        "amount": 3364560.64,
        "currency": "EUR",
        "account": "SOV-DEUTDEFF-1002050012345678",
        "direction": "DEBIT",
    }
    doc = forward.build_statement_doc("DEUTSCHE_BANK", "agent-deutsche-bank", event)
    assert doc["entries"][0]["amount"] == "3364560.64"
    assert isinstance(doc["entries"][0]["amount"], str)


def _instruction(uetr: str, **overrides):
    event = {
        "eventType": "PAYMENT_INSTRUCTION",
        "instructionId": f"INSTR-{uetr[:4]}",
        "uetr": uetr,
        "amount": "50000.00",
        "currency": "ZAR",
        "account": "10277185279",
        "direction": "CREDIT",
        "valueDate": "2026-11-26",
    }
    event.update(overrides)
    return event


def test_same_day_instruction_references_are_unique_and_replay_stable():
    first = _instruction("11111111-1111-1111-1111-111111111111")
    second = _instruction("22222222-2222-2222-2222-222222222222")

    first_doc = forward.build_statement_doc("STANDARD_BANK", "agent-sb", first)
    replay_doc = forward.build_statement_doc("STANDARD_BANK", "agent-sb", first)
    second_doc = forward.build_statement_doc("STANDARD_BANK", "agent-sb", second)

    assert first_doc["statementReference"] == replay_doc["statementReference"]
    assert first_doc["statementReference"] != second_doc["statementReference"]
    assert "11111111-1111-1111-1111-111111111111" in first_doc["statementReference"]
    assert len(first_doc["statementReference"]) <= 128


def test_instruction_reference_does_not_use_wall_clock_day_only():
    event = _instruction("33333333-3333-3333-3333-333333333333")
    doc = forward.build_statement_doc("STANDARD_BANK", "agent-sb", event)
    assert doc["statementReference"] != "STANDARD_BANK-20261126"


def test_instruction_echo_is_not_a_credit_direction_entry():
    doc = forward.build_statement_doc(
        "CAPITEC_BUSINESS", "agent-capitec",
        _instruction("44444444-4444-4444-4444-444444444444"),
    )
    entry = doc["entries"][0]
    assert entry["transactionType"] == forward.INSTRUCTION_ECHO_TRANSACTION_TYPE
    assert "creditDebit" not in entry


def test_credit_observation_keeps_credit_direction():
    event = _instruction(
        "55555555-5555-5555-5555-555555555555",
        eventType="CAMT054_CRDT",
    )
    entry = forward.build_statement_doc(
        "CAPITEC_BUSINESS", "agent-capitec", event
    )["entries"][0]
    assert entry["creditDebit"] == "CRDT"
    assert "transactionType" not in entry


def _run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def test_receive_event_rejects_non_json():
    cfg = config.NodeConfig(
        bank_key="FNB", bank_slug="fnb", bank_bic="", bank_name="",
        node_id="agent-fnb", ingestor_url="http://ici",
        webhook_secret_present=True, sb_connection_present=False,
        sb_topic="t", sb_subscription="s", universal_settlement_url="",
    )
    app_module._config = cfg
    resp = _run(app_module.receive_event(_Request(b"not-json"), None))
    assert resp.status_code == 422


def test_receive_event_surfaces_ingestor_rejection(monkeypatch):
    cfg = config.NodeConfig(
        bank_key="FNB", bank_slug="fnb", bank_bic="", bank_name="",
        node_id="agent-fnb", ingestor_url="http://ici",
        webhook_secret_present=True, sb_connection_present=False,
        sb_topic="t", sb_subscription="s", universal_settlement_url="",
    )
    app_module._config = cfg

    def fake_post_statement(*a, **k):
        return {"httpStatus": 409, "correlationId": "c",
                "ingestorResponse": "duplicate"}

    monkeypatch.setattr(app_module, "post_statement", fake_post_statement)
    resp = _run(app_module.receive_event(_Request(b'{"x":1}'), None))
    assert resp.status_code == 502
    assert resp.content["forwarded"] is False
    assert app_module._state.events_rejected == 1
    assert "409" in app_module._state.last_error


def test_ledger_event_refuses_foreign_bank_slug():
    cfg = config.NodeConfig(
        bank_key="FNB", bank_slug="fnb", bank_bic="", bank_name="",
        node_id="agent-fnb", ingestor_url="http://ici",
        webhook_secret_present=True, sb_connection_present=False,
        sb_topic="t", sb_subscription="s", universal_settlement_url="",
    )
    app_module._config = cfg
    resp = _run(
        app_module.ingest_ledger_event(
            _Request(b'{"amount":"1"}'), bank_slug="absa", x_correlation_id=None
        )
    )
    assert resp.status_code == 409
    assert resp.content["accepted"] is False
    assert app_module._state.events_rejected == 1


def test_readyz_degraded_lists_unmet_requirements(monkeypatch):
    monkeypatch.delenv("KORENET_BANK_KEY", raising=False)
    app_module._config = None
    resp = _run(app_module.readyz())
    assert resp.status_code == 200
    assert resp.content["degraded"] is True
    assert "KORENET_BANK_KEY" in resp.content["unmetRequirements"]
    assert "ICI_WEBHOOK_SECRET" in resp.content["unmetRequirements"]


<<<<<<< origin/main
def test_statement_doc_error_accepts_valid_statement():
    doc = forward.build_statement_doc(
        "STANDARD_BANK", "agent-sb",
        _instruction("66666666-6666-6666-6666-666666666666"),
    )
    assert forward.statement_doc_error(doc) is None


def test_statement_doc_error_flags_missing_account():
    # CoreLedgerOracleConsumer PAYMENT_INSTRUCTION shape: bankId + amount +
    # currency but no account anywhere — the ingestor 422s these today.
    event = {
        "eventType": "PAYMENT_INSTRUCTION",
        "bankId": "STANDARD_BANK",
        "trn": "TRN-1",
        "instructionId": "TX-1",
        "amount": "100.00",
        "currency": "ZAR",
        "debtorBank": "STANDARD_BANK",
        "creditorBank": "FNB",
    }
    doc = forward.build_statement_doc("STANDARD_BANK", "agent-sb", event)
    assert doc["account"] == ""
    assert forward.statement_doc_error(doc) == (
        "bank-api statement has no account"
    )


def test_statement_doc_error_flags_missing_amount():
    # Statement-summary shape: account present, no movement amount.
    event = {
        "eventType": "StatementIngested",
        "bankId": "STANDARD_BANK",
        "account": "ACC-1",
        "statementId": "ST-1",
        "openingBalance": "10.00",
        "closingBalance": "20.00",
    }
    doc = forward.build_statement_doc("STANDARD_BANK", "agent-sb", event)
    assert forward.statement_doc_error(doc) == (
        "bank-api entry 1 has no usable amount"
    )


def test_statement_doc_error_flags_float_amount():
    doc = {
        "account": "ACC-1",
        "statementReference": "REF-1",
        "bankName": "BANK",
        "entries": [{"amount": 1.5, "creditDebit": "CRDT"}],
    }
    assert "float" in forward.statement_doc_error(doc)


def test_statement_doc_error_flags_bad_credit_debit():
    doc = {
        "account": "ACC-1",
        "statementReference": "REF-1",
        "bankName": "BANK",
        "entries": [{"amount": "1.00", "creditDebit": "XXX"}],
    }
    assert "creditDebit" in forward.statement_doc_error(doc)


def test_replay_payload_envelope_resolves_account_and_amount():
    # fanout_rail_events.py shape: the original event sits under "payload".
    event = {
        "eventType": "BankCreditObserved",
        "bankId": "STANDARD_BANK",
        "qgmAnchorId": "anchor-1",
        "payload": {
            "account": "ACC-77",
            "amount": "42.50",
            "currency": "ZAR",
            "endToEndId": "E2E-9",
            "valueDate": "2026-12-01",
        },
    }
    doc = forward.build_statement_doc("STANDARD_BANK", "agent-sb", event)
    assert doc["account"] == "ACC-77"
    assert doc["entries"][0]["amount"] == "42.50"
    assert doc["entries"][0]["creditDebit"] == "CRDT"
    assert forward.statement_doc_error(doc) is None
=======
# --- Hold-store persistence (2026-12-11 restart-loss fix) -------------------


@pytest.fixture
def _hold_store_env(monkeypatch, tmp_path):
    path = tmp_path / "holds.json"
    monkeypatch.setenv("HOLD_STORE_PATH", str(path))
    app_module._state.reservations.clear()
    app_module._state.blocks.clear()
    app_module._state.hold_store_error = None
    yield path
    app_module._state.reservations.clear()
    app_module._state.blocks.clear()
    app_module._state.hold_store_error = None


def test_persist_then_load_roundtrip_restores_holds(_hold_store_env):
    record = {
        "holdId": "CSRB-SMBC-ESCROW-ALLOC-212", "kind": "block",
        "status": "ACTIVE", "account": "SUBLEDGER-X", "amount": "100.00",
        "currency": "USD", "inFavourOf": "Koichi Tsuda",
    }
    app_module._state.blocks[record["holdId"]] = record
    app_module._persist_holds()
    assert _hold_store_env.exists()
    assert app_module._state.hold_store_error is None

    app_module._state.blocks.clear()
    assert app_module._state.blocks == {}
    app_module._load_holds()
    assert app_module._state.blocks[record["holdId"]]["status"] == "ACTIVE"
    assert app_module._state.blocks[record["holdId"]]["amount"] == "100.00"


def test_persisted_release_state_survives_reload(_hold_store_env):
    record = {
        "holdId": "H1", "kind": "reservation", "status": "RELEASED",
        "account": "A", "amount": "1.00", "currency": "USD",
        "releasedAt": "2026-12-11T00:00:00+00:00",
    }
    app_module._state.reservations["H1"] = record
    app_module._persist_holds()
    app_module._state.reservations.clear()
    app_module._load_holds()
    assert app_module._state.reservations["H1"]["status"] == "RELEASED"


def test_corrupt_store_is_surfaced_not_masked(_hold_store_env):
    _hold_store_env.write_text("{not json")
    app_module._load_holds()
    assert app_module._state.hold_store_error is not None
    assert "load failed" in app_module._state.hold_store_error
    # the corrupt file is preserved for forensics
    assert _hold_store_env.exists()
    # and the in-memory store stays empty rather than reading as authoritative
    assert app_module._state.blocks == {}


def test_empty_path_disables_persistence(monkeypatch):
    monkeypatch.setenv("HOLD_STORE_PATH", "")
    app_module._state.blocks["X"] = {"holdId": "X", "status": "ACTIVE"}
    app_module._persist_holds()  # must be a no-op, no exception
    app_module._state.blocks.clear()


def test_readyz_degraded_on_hold_store_error(monkeypatch):
    monkeypatch.setenv("KORENET_BANK_KEY", "SMBC")
    monkeypatch.setenv("ICI_WEBHOOK_SECRET", SECRET)
    app_module._config = None
    app_module._state.hold_store_error = "load failed: boom"
    resp = _run(app_module.readyz())
    assert resp.content["degraded"] is True
    assert resp.content["holdStoreError"] == "load failed: boom"
    app_module._state.hold_store_error = None
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
