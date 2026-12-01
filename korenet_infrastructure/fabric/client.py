"""Client for the Fabric data access layer.

Everything reaches the database through Fabric. This wraps the gRPC
``DatabaseService`` so callers do not open their own database connections, and
so a single place owns authentication, correlation and timeouts.

Fails closed: if the endpoint or credentials are absent the call raises rather
than falling back to a direct connection. A silent fallback would defeat the
purpose of having one access layer.

Settlement-mutating calls (``create_settlement``,
``update_settlement_status``) additionally run under the durable payment
idempotency guard promoted to ``services/shared/payment_idempotency.py``
(W16-FABRIC-SHARED): claim -> dispatch -> finish, with duplicate and
indeterminate outcomes refused before any bytes hit the wire. Guard
unavailability refuses the mutation — an unguarded settlement write is never
sent.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Iterator, Mapping

__all__ = ["FabricClientError", "FabricUnavailable", "FabricDataClient", "fabric_client"]

_log = logging.getLogger("korenet.fabric.client")

DEFAULT_ENDPOINT = "fabric.korenet.cloud:443"
DEFAULT_TIMEOUT_S = 30.0

# gRPC status-code names that are DEFINITIVE refusals — the settlement write
# was never applied, so a later identical retry is safe (STATUS_REJECTED).
# Everything else non-OK (UNAVAILABLE, DEADLINE_EXCEEDED, INTERNAL, UNKNOWN,
# ABORTED, CANCELLED, RESOURCE_EXHAUSTED, DATA_LOSS) is ambiguous: the write
# may have landed — STATUS_INDETERMINATE, never auto-resubmit.
_REJECTED_GRPC_CODES = frozenset({
    "INVALID_ARGUMENT",
    "NOT_FOUND",
    "ALREADY_EXISTS",
    "FAILED_PRECONDITION",
    "PERMISSION_DENIED",
    "UNAUTHENTICATED",
    "UNIMPLEMENTED",
    "OUT_OF_RANGE",
})


class FabricClientError(RuntimeError):
    """The Fabric layer rejected the call."""


class FabricUnavailable(FabricClientError):
    """Fabric could not be reached, or the client is not configured to reach it."""


def _require_grpc():
    try:
        import grpc  # noqa: PLC0415

        import database_service_pb2 as pb  # noqa: PLC0415
        import database_service_pb2_grpc as pb_grpc  # noqa: PLC0415
    except ImportError as exc:  # pragma: no cover - environment dependent
        raise FabricUnavailable(
            "grpcio and the generated database_service stubs are required to reach "
            f"Fabric; direct database access is not an alternative ({exc})"
        ) from exc
    return grpc, pb, pb_grpc


# --------------------------------------------------------------------------- #
# Durable idempotency guard (services/shared/payment_idempotency.py)
# --------------------------------------------------------------------------- #

_IDEM_GUARD: Any = None
_IDEM_GUARD_FAILED = False


def _default_payment_guard() -> Any:
    """Lazily resolve the shared PaymentGuard; None when unavailable.

    Resolution goes through ``korenet_infrastructure.payment.idempotency``,
    which loads the canonical ``services/shared/payment_idempotency.py`` —
    this client never touches the gitignored ``Scripts/`` tree.
    """
    global _IDEM_GUARD, _IDEM_GUARD_FAILED
    if _IDEM_GUARD is not None or _IDEM_GUARD_FAILED:
        return _IDEM_GUARD
    try:
        from korenet_infrastructure.payment import idempotency as _idem  # noqa: PLC0415

        _IDEM_GUARD = _idem.new_payment_guard()
    except Exception as exc:  # noqa: BLE001 - fail closed at dispatch time
        _log.warning("payment idempotency guard unavailable: %s", exc)
        _IDEM_GUARD = None
    _IDEM_GUARD_FAILED = _IDEM_GUARD is None
    return _IDEM_GUARD


def _grpc_code_name(code: Any) -> str:
    name = getattr(code, "name", None)
    if name:
        return str(name)
    return str(code or "").rsplit(".", 1)[-1].upper()


def _grpc_outcome(code: Any) -> str:
    """Map a gRPC status to an idempotency finish outcome."""
    name = _grpc_code_name(code)
    if name == "OK":
        return "acknowledged"
    if name in _REJECTED_GRPC_CODES:
        return "rejected"
    return "indeterminate"


def _finish_guard(guard: Any, payment_id: str, instruction: Mapping[str, Any],
                  outcome: str, detail: str = "") -> None:
    """Record the dispatch outcome; a finish failure never breaks the call."""
    try:
        guard.finish(payment_id, instruction, outcome, detail=detail[:500])
    except Exception as exc:  # noqa: BLE001 - audit must not break dispatch
        _log.warning("idempotency finish failed for %s: %s", payment_id, exc)


@dataclass(frozen=True)
class FabricDataClient:
    """Thin, fail-closed wrapper over the Fabric ``DatabaseService``."""

    endpoint: str = field(default_factory=lambda: os.getenv("FABRIC_GRPC_URL", DEFAULT_ENDPOINT))
    token: str | None = field(default_factory=lambda: os.getenv("FABRIC_GRPC_TOKEN"))
    timeout_s: float = DEFAULT_TIMEOUT_S
    correlation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    # Optional injected guard (tests / alternate stores). None => resolve the
    # shared durable PaymentGuard lazily; if that cannot load, settlement
    # mutations fail closed.
    idempotency_guard: Any = None

    def _metadata(self) -> list[tuple[str, str]]:
        if not self.token:
            raise FabricUnavailable(
                "FABRIC_GRPC_TOKEN is not set; refusing to call Fabric unauthenticated"
            )
        return [
            ("authorization", f"Bearer {self.token}"),
            ("x-correlation-id", self.correlation_id),
            ("x-sentinel-trace", str(uuid.uuid4())),
        ]

    @contextmanager
    def _stub(self) -> Iterator[tuple[object, object]]:
        grpc, pb, pb_grpc = _require_grpc()
        if not self.endpoint:
            raise FabricUnavailable("FABRIC_GRPC_URL is not set")
        # plaintext only where explicitly pointed at a local Fabric
        local = self.endpoint.startswith(("localhost:", "127.0.0.1:"))
        channel = (
            grpc.insecure_channel(self.endpoint)
            if local
            else grpc.secure_channel(self.endpoint, grpc.ssl_channel_credentials())
        )
        try:
            yield pb_grpc.DatabaseServiceStub(channel), pb
        finally:
            channel.close()

    # -- idempotent settlement mutations -----------------------------------

    def _guard(self) -> Any:
        if self.idempotency_guard is not None:
            return self.idempotency_guard
        return _default_payment_guard()

    @staticmethod
    def _create_payment_id(parameters: Mapping[str, str] | None,
                           instruction: Mapping[str, Any]) -> str:
        """Stable payment_id for a create_settlement leg.

        A caller-supplied settlement/idempotency id wins (enables mutation
        detection across retries); otherwise the id derives from the
        canonical instruction digest so an identical retry dedupes while a
        genuinely different settlement gets its own identity.
        """
        params = parameters or {}
        for k in ("settlement_id", "idempotency_key", "payment_id", "instruction_id"):
            v = params.get(k)
            if v:
                return f"fabric:create-settlement:{v}"
        canon = json.dumps(dict(instruction), sort_keys=True, default=str)
        return "fabric:create-settlement:" + hashlib.sha256(
            canon.encode("utf-8")
        ).hexdigest()[:24]

    def _mutating_call(self, method, request, *, payment_id: str,
                       instruction: Mapping[str, Any], channel: str,
                       success_required: bool = False):
        """claim -> dispatch -> finish for a settlement-mutating RPC.

        Fails closed: guard unavailable, duplicate, indeterminate or conflict
        all raise before dispatch. Transport/ambiguous outcomes are recorded
        ``indeterminate``; definitive refusals ``rejected``.
        """
        guard = self._guard()
        if guard is None:
            raise FabricUnavailable(
                f"{payment_id}: payment idempotency guard unavailable — "
                "refusing unguarded settlement mutation"
            )
        try:
            claim = guard.claim(payment_id, instruction, channel=channel)
        except Exception as exc:  # noqa: BLE001 - PaymentConflict etc: fail closed
            raise FabricClientError(
                f"{payment_id}: idempotency claim refused the dispatch: {exc}"
            ) from exc
        cstatus = getattr(claim, "status", None)
        if cstatus == "duplicate":
            raise FabricClientError(
                f"{payment_id}: {getattr(claim, 'detail', '') or 'already dispatched — refusing duplicate'}"
            )
        if cstatus == "indeterminate":
            raise FabricClientError(
                f"{payment_id}: {getattr(claim, 'detail', '') or 'prior outcome unknown — reconcile, never auto-resubmit'}"
            )

        grpc, _, _ = _require_grpc()
        try:
            response = method(request, metadata=self._metadata(), timeout=self.timeout_s)
        except grpc.RpcError as exc:  # pragma: no cover - network dependent
            outcome = _grpc_outcome(getattr(exc, "code", lambda: None)())
            _finish_guard(guard, payment_id, instruction, outcome,
                          detail=f"grpc {getattr(exc, 'code', lambda: '?')()}: {exc.details()}")
            raise FabricUnavailable(
                f"Fabric call failed [{getattr(exc, 'code', lambda: '?')()}]: {exc.details()}"
            ) from exc

        if success_required and not getattr(response, "success", False):
            # Fabric definitively refused the mutation — safe to retry later.
            _finish_guard(
                guard, payment_id, instruction, "rejected",
                detail=f"fabric refused: {getattr(response, 'message', '')} "
                       f"({getattr(response, 'error_code', '')})",
            )
            raise FabricClientError(
                f"Fabric refused the status update: {getattr(response, 'message', '')} "
                f"({getattr(response, 'error_code', '')})"
            )
        _finish_guard(guard, payment_id, instruction, "acknowledged",
                      detail="grpc OK")
        return response

    def create_settlement(
        self,
        *,
        transaction_ids: list[str],
        settlement_type: str,
        currency: str,
        total_amount: str,
        parameters: Mapping[str, str] | None = None,
    ):
        """Record a settlement. Fabric owns the upsert and posting semantics.

        Idempotent on (payment_id, instruction): an identical retry after an
        acknowledged dispatch is refused as a duplicate; an ambiguous prior
        outcome blocks until reconciled.
        """
        params = {k: str(v) for k, v in (parameters or {}).items()}
        instruction: dict[str, Any] = {
            "op": "create_settlement",
            "transaction_ids": [str(t) for t in transaction_ids],
            "settlement_type": settlement_type,
            "currency": currency,
            "total_amount": str(total_amount),
            "parameters": params,
        }
        payment_id = self._create_payment_id(parameters, instruction)
        with self._stub() as (stub, pb):
            request = pb.SettlementRequest(
                transaction_ids=list(transaction_ids),
                settlement_type=settlement_type,
                currency=currency,
                total_amount=str(total_amount),
                parameters=params,
            )
            return self._mutating_call(
                stub.CreateSettlement, request,
                payment_id=payment_id, instruction=instruction,
                channel="fabric-grpc-create-settlement",
            )

    def update_settlement_status(self, *, settlement_id: str, status: str, reason: str = ""):
        """Update settlement status — idempotent per (settlement, status, reason).

        ``payment_id`` embeds the target status so the legitimate lifecycle
        pending -> settled -> ... sequence is NOT a mutation conflict, while
        an identical retry of the same status update dedupes.
        """
        instruction: dict[str, Any] = {
            "op": "update_settlement_status",
            "settlement_id": settlement_id,
            "status": status,
            "reason": reason,
        }
        payment_id = f"fabric:settlement-status:{settlement_id}:{status}"
        with self._stub() as (stub, pb):
            request = pb.UpdateSettlementStatusRequest(
                settlement_id=settlement_id, status=status, reason=reason
            )
            return self._mutating_call(
                stub.UpdateSettlementStatus, request,
                payment_id=payment_id, instruction=instruction,
                channel="fabric-grpc-update-settlement-status",
                success_required=True,
            )

    def get_settlement(self, settlement_id: str):
        with self._stub() as (stub, pb):
            return self._call(stub.GetSettlement,
                              pb.GetSettlementRequest(settlement_id=settlement_id))

    def health(self):
        with self._stub() as (stub, pb):
            return self._call(stub.HealthCheck, pb.HealthCheckRequest())

    def _call(self, method, request):
        grpc, _, _ = _require_grpc()
        try:
            return method(request, metadata=self._metadata(), timeout=self.timeout_s)
        except grpc.RpcError as exc:  # pragma: no cover - network dependent
            raise FabricUnavailable(
                f"Fabric call failed [{exc.code()}]: {exc.details()}"
            ) from exc


def fabric_client(**overrides) -> FabricDataClient:
    return FabricDataClient(**overrides)
