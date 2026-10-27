"""Client for the Fabric data access layer.

Everything reaches the database through Fabric. This wraps the gRPC
``DatabaseService`` so callers do not open their own database connections, and
so a single place owns authentication, correlation and timeouts.

Fails closed: if the endpoint or credentials are absent the call raises rather
than falling back to a direct connection. A silent fallback would defeat the
purpose of having one access layer.
"""

from __future__ import annotations

import os
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Iterator, Mapping

__all__ = ["FabricClientError", "FabricUnavailable", "FabricDataClient", "fabric_client"]

DEFAULT_ENDPOINT = "fabric.korenet.cloud:443"
DEFAULT_TIMEOUT_S = 30.0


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


@dataclass(frozen=True)
class FabricDataClient:
    """Thin, fail-closed wrapper over the Fabric ``DatabaseService``."""

    endpoint: str = field(default_factory=lambda: os.getenv("FABRIC_GRPC_URL", DEFAULT_ENDPOINT))
    token: str | None = field(default_factory=lambda: os.getenv("FABRIC_GRPC_TOKEN"))
    timeout_s: float = DEFAULT_TIMEOUT_S
    correlation_id: str = field(default_factory=lambda: str(uuid.uuid4()))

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

    def create_settlement(
        self,
        *,
        transaction_ids: list[str],
        settlement_type: str,
        currency: str,
        total_amount: str,
        parameters: Mapping[str, str] | None = None,
    ):
        """Record a settlement. Fabric owns the upsert and posting semantics."""
        with self._stub() as (stub, pb):
            request = pb.SettlementRequest(
                transaction_ids=list(transaction_ids),
                settlement_type=settlement_type,
                currency=currency,
                total_amount=str(total_amount),
                parameters={k: str(v) for k, v in (parameters or {}).items()},
            )
            return self._call(stub.CreateSettlement, request)

    def update_settlement_status(self, *, settlement_id: str, status: str, reason: str = ""):
        with self._stub() as (stub, pb):
            request = pb.UpdateSettlementStatusRequest(
                settlement_id=settlement_id, status=status, reason=reason
            )
            response = self._call(stub.UpdateSettlementStatus, request)
            if not getattr(response, "success", False):
                raise FabricClientError(
                    f"Fabric refused the status update: {getattr(response, 'message', '')} "
                    f"({getattr(response, 'error_code', '')})"
                )
            return response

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
