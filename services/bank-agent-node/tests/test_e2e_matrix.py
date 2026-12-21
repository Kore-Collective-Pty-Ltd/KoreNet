"""Contract tests for the matrix edge-to-edge transport.

The global bank handover matrix (korenet.bank-handover-matrix.v1) declares,
per member bank, the ordered transports a node may use to hand an envelope
to that bank's edge. These tests pin the contract:

* a target absent from the matrix fails closed — no guessing, no fallback
* transports are tried in the declared order; an unacknowledged hop moves
  to the next declared transport (direct ingress down -> qsm relay)
* a member with an empty transports list is handover-disabled
* an unconfigured/malformed matrix fails closed
"""

import json
import sys
import types
from pathlib import Path

import pytest

# Stub httpx so the module imports and posts can be intercepted per test.
_httpx = types.ModuleType("httpx")


def _unpatched_post(*a, **k):  # pragma: no cover - guard rail
    raise AssertionError("httpx.post must be monkeypatched in tests")


_httpx.post = _unpatched_post
sys.modules.setdefault("httpx", _httpx)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bank_agent import e2e  # noqa: E402

SECRET = "test-hmac-secret"


def _matrix(rows):
    return {
        "schema": "korenet.bank-handover-matrix.v1",
        "members": rows,
    }


def _row(node="capitec", bic="CABLZAJJ", transports=None):
    return {
        "bankNodeId": node,
        "bic": bic,
        "edgeSlug": node,
        "handover": {
            "transports": ["direct", "qsm"] if transports is None else transports
        },
    }


@pytest.fixture(autouse=True)
def matrix_path(monkeypatch, tmp_path):
    for key in (
        "ICI_WEBHOOK_SECRET",
        "EDGE_TO_EDGE_TRANSPORT",
        "EDGE_PEER_PATTERN",
        "QSM_MESH_ENDPOINT",
        "EDGE_HANDOVER_MATRIX_PATH",
        "HANDOVER_MATRIX_PATH",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("ICI_WEBHOOK_SECRET", SECRET)
    monkeypatch.setenv("EDGE_TO_EDGE_TRANSPORT", "matrix")
    monkeypatch.setenv("EDGE_PEER_PATTERN", "https://{slug}.edge.korenet.cloud")
    monkeypatch.setenv("QSM_MESH_ENDPOINT", "http://qsm-relay.korenet:8080")
    matrix_path = tmp_path / "matrix.json"
    monkeypatch.setenv("EDGE_HANDOVER_MATRIX_PATH", str(matrix_path))
    return matrix_path


def _write_matrix(path, doc):
    path.write_text(json.dumps(doc), encoding="utf-8")


class _Resp:
    def __init__(self, status=200, text="ok"):
        self.status_code = status
        self.text = text


def _deliver(matrix_rows=None):
    return e2e.deliver(
        {"correlationId": "cid-1", "kind": "instruction"},
        target_bic="CABLZAJJ",
        source_node="agent-kore",
        source_bic="KOREZAJJ",
    )


def test_unknown_target_fails_closed(matrix_path, monkeypatch):
    _write_matrix(matrix_path, _matrix([_row(node="absa", bic="ABSAZAJJ")]))
    monkeypatch.setattr(e2e.httpx, "post", _unpatched_post)
    with pytest.raises(e2e.EdgeToEdgeUnavailable, match="not in the handover matrix"):
        _deliver()


def test_missing_matrix_path_fails_closed(monkeypatch):
    monkeypatch.delenv("EDGE_HANDOVER_MATRIX_PATH")
    with pytest.raises(e2e.EdgeToEdgeUnavailable, match="MATRIX_PATH"):
        _deliver()


def test_malformed_matrix_fails_closed(matrix_path, monkeypatch):
    matrix_path.write_text('{"schema": "other"}', encoding="utf-8")
    monkeypatch.setattr(e2e.httpx, "post", _unpatched_post)
    with pytest.raises(e2e.EdgeToEdgeUnavailable, match="bank-handover-matrix"):
        _deliver()


def test_direct_transport_delivers(matrix_path, monkeypatch):
    _write_matrix(matrix_path, _matrix([_row()]))
    seen = {}
    monkeypatch.setattr(
        e2e.httpx, "post",
        lambda url, content=None, headers=None, timeout=None: (
            seen.setdefault("url", url), _Resp(200)
        )[1],
    )
    result = _deliver()
    assert result["delivered"] is True
    assert result["transport"] == "direct"
    assert result["matrixRow"] == "capitec"
    assert seen["url"] == "https://capitec.edge.korenet.cloud/api/v1/e2e/envelope"


def test_direct_failure_falls_through_to_qsm(matrix_path, monkeypatch):
    _write_matrix(matrix_path, _matrix([_row()]))
    calls = []

    def fake_post(url, content=None, headers=None, timeout=None):
        calls.append(url)
        if "qsm-relay" in url:
            return _Resp(200)
        raise ConnectionError("ingress down")

    monkeypatch.setattr(e2e.httpx, "post", fake_post)
    result = _deliver()
    assert result["delivered"] is True
    assert result["transport"] == "qsm"
    assert calls == [
        "https://capitec.edge.korenet.cloud/api/v1/e2e/envelope",
        "http://qsm-relay.korenet:8080/api/v1/mesh/relay",
    ]
    assert result["attempts"][0]["transport"] == "direct"


def test_non_2xx_direct_also_falls_through(matrix_path, monkeypatch):
    _write_matrix(matrix_path, _matrix([_row()]))
    calls = []

    def fake_post(url, content=None, headers=None, timeout=None):
        calls.append(url)
        return _Resp(502, "bad gateway") if "edge.korenet" in url else _Resp(200)

    monkeypatch.setattr(e2e.httpx, "post", fake_post)
    result = _deliver()
    assert result["transport"] == "qsm"
    assert len(calls) == 2


def test_all_transports_failed_raises_with_attempts(matrix_path, monkeypatch):
    _write_matrix(matrix_path, _matrix([_row()]))
    monkeypatch.setattr(
        e2e.httpx, "post",
        lambda *a, **k: (_ for _ in ()).throw(ConnectionError("down")),
    )
    with pytest.raises(e2e.EdgeToEdgeUnavailable) as exc:
        _deliver()
    assert "direct" in str(exc.value) and "qsm" in str(exc.value)


def test_disabled_member_fails_closed(matrix_path, monkeypatch):
    _write_matrix(matrix_path, _matrix([_row(transports=[])]))
    monkeypatch.setattr(e2e.httpx, "post", _unpatched_post)
    with pytest.raises(e2e.EdgeToEdgeUnavailable, match="disabled"):
        _deliver()


def test_owner_pinned_qsm_only(matrix_path, monkeypatch):
    _write_matrix(matrix_path, _matrix([_row(transports=["qsm"])]))
    calls = []
    monkeypatch.setattr(
        e2e.httpx, "post",
        lambda url, **k: calls.append(url) or _Resp(200),
    )
    result = _deliver()
    assert result["transport"] == "qsm"
    assert calls == ["http://qsm-relay.korenet:8080/api/v1/mesh/relay"]


def test_slug_fallback_lookup(matrix_path, monkeypatch):
    """A target resolvable only by bankNodeId/edgeSlug still routes."""
    _write_matrix(matrix_path, _matrix([_row(node="mercantile", bic="")]))
    seen = {}

    def fake_post(url, **k):
        seen.setdefault("url", url)
        return _Resp(200)

    monkeypatch.setattr(e2e.httpx, "post", fake_post)
    result = e2e.deliver(
        {"correlationId": "cid-2"},
        target_bic="",
        target_slug="mercantile",
        source_node="agent-kore",
        source_bic="KOREZAJJ",
    )
    assert result["delivered"] is True
    assert "mercantile.edge.korenet.cloud" in seen["url"]
