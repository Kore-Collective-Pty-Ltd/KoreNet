"""Contract tests for QSM relay handover-matrix target resolution.

When QSM_HANDOFF_MATRIX_PATH is configured the global bank handover matrix is
the relay's authoritative target directory:

* a target absent from the matrix is refused (422), never relayed on a guess
* the matrix's edgeSlug fills a missing targetSlug
* a member whose handoffState is not active is refused — the mesh must
  not carry traffic the owner pinned away from it
* a configured-but-unreadable matrix reports not ready (503), never a
  silent fallback to guessing peers
* without a matrix the relay behaves exactly as before
"""

import asyncio
import hashlib
import hmac
import json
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

    def middleware(self, *a, **k):
        return lambda fn: fn


class _Request:
    def __init__(self, body: bytes, headers=None):
        self._body = body
        self.headers = headers or {}

    async def body(self):
        return self._body


_fastapi.FastAPI = _FastAPI
_fastapi.Request = _Request
sys.modules.setdefault("fastapi", _fastapi)

_responses = types.ModuleType("fastapi.responses")


class _JSONResponse:
    def __init__(self, content=None, status_code=200):
        self.status_code = status_code
        self.content = content if content is not None else {}


_responses.JSONResponse = _JSONResponse
sys.modules.setdefault("fastapi.responses", _responses)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from qsm_relay import app as relay_app  # noqa: E402
from qsm_relay.handoff_matrix import clear_matrix_cache  # noqa: E402

SECRET = "test-hmac-secret"


def _matrix(rows):
    return {
        "schema": "korenet.qsm-handoff-matrix.v1",
        "version": "test",
        "defaults": {"unknownBankPolicy": "deny"},
        "banks": rows,
    }


def _row(node="capitec", bic="CABLZAJJ", handoff_state="active"):
    return {
        "bankKey": node.upper(),
        "bankName": node,
        "bic": bic,
        "slug": node,
        "region": "AFRICA_SOUTH",
        "handoffState": handoff_state,
        "ingressEnabled": True,
    }


def _envelope(bic="CABLZAJJ", slug=""):
    return {
        "schema": "korenet.edge-to-edge.v1",
        "sourceNode": "agent-kore",
        "sourceBic": "KOREZAJJ",
        "targetBic": bic,
        "targetSlug": slug,
        "correlationId": "cid-1",
        "envelope": {"kind": "instruction"},
    }


def _signed_request(doc):
    raw = json.dumps(doc, separators=(",", ":")).encode()
    sig = hmac.new(SECRET.encode(), raw, hashlib.sha256).hexdigest()
    return _Request(raw, {"X-KoreNet-E2E-Signature": sig})


@pytest.fixture(autouse=True)
def matrix_path(monkeypatch, tmp_path):
    for key in (
        "ICI_WEBHOOK_SECRET",
        "EDGE_PEER_PATTERNS",
        "EDGE_PEER_PATTERN",
        "QSM_HANDOFF_MATRIX_PATH",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("ICI_WEBHOOK_SECRET", SECRET)
    monkeypatch.setenv(
        "EDGE_PEER_PATTERNS",
        "http://{slug}-agent-node.korenet.svc:8080;"
        "https://{slug}.edge.korenet.cloud",
    )
    matrix_path = tmp_path / "matrix.json"
    monkeypatch.setenv("QSM_HANDOFF_MATRIX_PATH", str(matrix_path))
    clear_matrix_cache()
    relay_app._state.relays_ok = 0
    relay_app._state.relays_failed = 0
    relay_app._state.rejected = 0
    relay_app._state.last_error = None
    yield matrix_path
    clear_matrix_cache()


def _write_matrix(path, doc):
    path.write_text(json.dumps(doc), encoding="utf-8")


class _Resp:
    def __init__(self, status=200, text="ok"):
        self.status_code = status
        self.text = text


def test_matrix_slug_resolution_and_relay(matrix_path, monkeypatch):
    _write_matrix(matrix_path, _matrix([_row()]))
    seen = {}

    def fake_post(url, content=None, headers=None, timeout=None):
        seen.setdefault("url", url)
        return _Resp(200)

    monkeypatch.setattr(relay_app.httpx, "post", fake_post)
    resp = asyncio.run(relay_app.relay(_signed_request(_envelope())))
    assert resp.status_code == 200
    assert resp.content["relayed"] is True
    # targetSlug was empty — the matrix supplied edgeSlug 'capitec'
    assert "capitec-agent-node" in seen["url"]


def test_unknown_target_refused(matrix_path, monkeypatch):
    _write_matrix(matrix_path, _matrix([_row(node="absa", bic="ABSAZAJJ")]))
    monkeypatch.setattr(relay_app.httpx, "post", _unpatched_post)
    resp = asyncio.run(relay_app.relay(_signed_request(_envelope())))
    assert resp.status_code == 409
    assert "BANK_NOT_IN_HANDOFF_MATRIX" in resp.content["error"]


def test_disabled_member_refused(matrix_path, monkeypatch):
    _write_matrix(matrix_path, _matrix([_row(handoff_state="terrestrial-only")]))
    monkeypatch.setattr(relay_app.httpx, "post", _unpatched_post)
    resp = asyncio.run(relay_app.relay(_signed_request(_envelope())))
    assert resp.status_code == 409
    assert "HANDOFF_DISABLED" in resp.content["error"]


def test_unreadable_matrix_not_ready(matrix_path):
    # Path configured, file absent — a declared authority that cannot be
    # read is a fault, not a fallback.
    resp = relay_app.health()
    assert resp.status_code == 503
    assert resp.content["matrixConfigured"] is True
    assert resp.content["matrixError"]


def test_status_reports_matrix(matrix_path):
    _write_matrix(matrix_path, _matrix([_row(), _row(node="absa", bic="ABSAZAJJ")]))
    body = relay_app.status()
    assert body["handoffMatrix"]["banks"] == 2
    assert body["handoffMatrix"]["unknownBankPolicy"] == "deny"


def test_without_matrix_env_patterns_still_work(matrix_path, monkeypatch):
    monkeypatch.delenv("QSM_HANDOFF_MATRIX_PATH")
    seen = {}

    def fake_post(url, content=None, headers=None, timeout=None):
        seen.setdefault("url", url)
        return _Resp(200)

    monkeypatch.setattr(relay_app.httpx, "post", fake_post)
    resp = asyncio.run(
        relay_app.relay(_signed_request(_envelope(slug="capitec")))
    )
    assert resp.status_code == 200
    assert "capitec-agent-node" in seen["url"]


def test_matrix_unreadable_relay_fails_closed(matrix_path, monkeypatch):
    # Configured path, no file — relay refuses rather than guessing.
    monkeypatch.setattr(relay_app.httpx, "post", _unpatched_post)
    resp = asyncio.run(relay_app.relay(_signed_request(_envelope())))
    assert resp.status_code == 502
    assert "not found" in resp.content["error"]
