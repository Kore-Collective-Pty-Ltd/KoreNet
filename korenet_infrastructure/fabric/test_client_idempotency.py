"""Tests for the idempotency wiring in korenet_infrastructure.fabric.client.

W16-FABRIC-SHARED: ``create_settlement`` / ``update_settlement_status`` now
claim -> dispatch -> finish through the shared PaymentGuard. These tests pin:

  * guard unavailable => FabricUnavailable BEFORE any dispatch (fail closed);
  * duplicate / indeterminate claims => refused before dispatch;
  * successful dispatch => finish("acknowledged");
  * definitive RPC refusal codes => finish("rejected");
  * ambiguous codes (UNAVAILABLE/DEADLINE_EXCEEDED/etc.) =>
    finish("indeterminate");
  * claim conflicts (PaymentConflict) => FabricClientError, no dispatch.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from korenet_infrastructure.fabric import client as fc  # noqa: E402


class FakeGuard:
    """Minimal PaymentGuard stand-in recording claim/finish calls."""

    def __init__(self, claim_status="proceed", claim_exc=None):
        self.claim_status = claim_status
        self.claim_exc = claim_exc
        self.claims = []
        self.finishes = []

    def claim(self, payment_id, instruction, *, channel="execute"):
        self.claims.append((payment_id, dict(instruction), channel))
        if self.claim_exc is not None:
            raise self.claim_exc
        return SimpleNamespace(status=self.claim_status, detail="")

    def finish(self, payment_id, instruction, outcome, *, detail=""):
        self.finishes.append((payment_id, outcome, detail))


class FakeRpcError(Exception):
    def __init__(self, code):
        super().__init__(f"rpc {code}")
        self._code = code

    def code(self):
        return self._code

    def details(self):
        return "fake rpc failure"


def _grpc(code_name):
    return SimpleNamespace(
        StatusCode=SimpleNamespace(
            **{n: SimpleNamespace(name=n) for n in (
                "OK", "INVALID_ARGUMENT", "NOT_FOUND", "ALREADY_EXISTS",
                "FAILED_PRECONDITION", "PERMISSION_DENIED", "UNAUTHENTICATED",
                "UNIMPLEMENTED", "OUT_OF_RANGE", "UNAVAILABLE",
                "DEADLINE_EXCEEDED", "INTERNAL", "UNKNOWN", "ABORTED",
                "CANCELLED", "RESOURCE_EXHAUSTED", "DATA_LOSS",
            )}
        )
    )


@pytest.fixture()
def no_real_grpc(monkeypatch):
    """_mutating_call only needs grpc.RpcError for the failure path."""
    grpc = _grpc("X")

    class RpcError(Exception):
        pass

    grpc.RpcError = RpcError
    monkeypatch.setattr(fc, "_require_grpc", lambda: (grpc, None, None))
    return grpc


def _client(guard):
    return fc.FabricDataClient(
        endpoint="localhost:1", token="t", idempotency_guard=guard,
    )


def test_guard_unavailable_fails_closed(monkeypatch):
    monkeypatch.setattr(fc, "_default_payment_guard", lambda: None)
    c = fc.FabricDataClient(endpoint="localhost:1", token="t")
    with pytest.raises(fc.FabricUnavailable, match="idempotency guard unavailable"):
        c._mutating_call(lambda *a, **k: None, object(),
                         payment_id="p1", instruction={"a": 1},
                         channel="test")


def test_duplicate_claim_refused_before_dispatch(no_real_grpc):
    g = FakeGuard(claim_status="duplicate")
    dispatched = []

    def method(request, **kwargs):
        dispatched.append(request)
        return object()

    with pytest.raises(fc.FabricClientError, match="already dispatched"):
        _client(g)._mutating_call(method, "req",
                                  payment_id="p2", instruction={"a": 1},
                                  channel="test")
    assert dispatched == []
    assert g.finishes == []


def test_indeterminate_claim_refused(no_real_grpc):
    g = FakeGuard(claim_status="indeterminate")
    with pytest.raises(fc.FabricClientError, match="reconcile"):
        _client(g)._mutating_call(lambda *a, **k: None, "req",
                                  payment_id="p3", instruction={"a": 1},
                                  channel="test")


def test_claim_conflict_wrapped_fail_closed(no_real_grpc):
    g = FakeGuard(claim_exc=RuntimeError("PaymentConflict: mutated"))
    with pytest.raises(fc.FabricClientError, match="claim refused"):
        _client(g)._mutating_call(lambda *a, **k: None, "req",
                                  payment_id="p4", instruction={"a": 1},
                                  channel="test")


def test_success_finishes_acknowledged(no_real_grpc):
    g = FakeGuard()
    resp = object()

    def method(request, **kwargs):
        return resp

    out = _client(g)._mutating_call(method, "req",
                                    payment_id="p5", instruction={"a": 1},
                                    channel="test")
    assert out is resp
    assert g.finishes == [("p5", "acknowledged", "grpc OK")]


def test_definitive_refusal_records_rejected(no_real_grpc):
    g = FakeGuard()
    refused = SimpleNamespace(success=False, message="bad status",
                              error_code="FAILED_PRECONDITION")

    with pytest.raises(fc.FabricClientError, match="refused"):
        _client(g)._mutating_call(lambda *a, **k: refused, "req",
                                  payment_id="p6",
                                  instruction={"settlement_id": "s1",
                                               "status": "x"},
                                  channel="test", success_required=True)
    assert g.finishes[0][1] == "rejected"


@pytest.mark.parametrize("code_name,outcome", [
    ("INVALID_ARGUMENT", "rejected"),
    ("NOT_FOUND", "rejected"),
    ("PERMISSION_DENIED", "rejected"),
    ("UNAVAILABLE", "indeterminate"),
    ("DEADLINE_EXCEEDED", "indeterminate"),
    ("INTERNAL", "indeterminate"),
    ("UNKNOWN", "indeterminate"),
    ("ABORTED", "indeterminate"),
])
def test_rpc_error_outcome_classification(no_real_grpc, code_name, outcome):
    g = FakeGuard()
    code = getattr(no_real_grpc.StatusCode, code_name)

    def method(request, **kwargs):
        raise FakeRpcError(code)

    # FakeRpcError isn't grpc.RpcError — patch the class check by raising the
    # real grpc.RpcError type installed by the fixture instead.
    grpc = no_real_grpc

    class RealRpcError(grpc.RpcError):
        def code(self):
            return code

        def details(self):
            return "boom"

    def method2(request, **kwargs):
        raise RealRpcError("boom")

    with pytest.raises(fc.FabricUnavailable):
        _client(g)._mutating_call(method2, "req",
                                  payment_id="p7", instruction={"a": 1},
                                  channel="test")
    assert g.finishes[0][1] == outcome


def test_create_payment_id_prefers_caller_supplied():
    c = _client(FakeGuard())
    pid = c._create_payment_id({"settlement_id": "set-9"}, {"op": "x"})
    assert pid == "fabric:create-settlement:set-9"
    pid2 = c._create_payment_id(None, {"op": "create_settlement", "a": 1})
    assert pid2.startswith("fabric:create-settlement:")
    assert len(pid2) > len("fabric:create-settlement:")
