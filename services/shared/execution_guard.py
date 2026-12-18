"""SoD execution guard for KoreNet direct-execution paths.

Closes the separation-of-duties bypass identified in the Sovereign Readiness Gap
Analysis (Action #4): operator scripts and services that perform money-movement or
other gated state changes were POSTing straight to the API with a bearer token,
with NO dual approval, NO SoD, and NO single-use approval token.

Every gated operation MUST now pass through this guard first. The guard binds the
Approval Matrix (#25 — quorum + separation of duties + single-use token) to the
exact point of execution:

  * It refuses to authorize unless a VALID, APPROVED, single-use approval token for
    the EXACT action, amount, and correlation is presented.
  * It CONSUMES the token (single-use) so the same approval can never authorize a
    second execution.
  * It writes an append-only audit record and emits a causal governance event, so
    the authorization is itself provable from evidence.
  * It is FAIL-CLOSED: no token / wrong action / amount mismatch / wrong correlation
    / not-approved / expired / already-consumed => refusal, and the guarded call is
    never invoked.

Doctrine: NO_APPROVAL_NO_EXECUTION. The guard NEVER moves value itself — it only
decides whether a caller-supplied side effect is permitted to run.

Pure standard library, deterministic, offline-testable.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Optional, TypeVar

try:
    import approval_matrix  # services/shared on sys.path (tests + runtime)
except ImportError:  # pragma: no cover - package-style import fallback
    from . import approval_matrix  # type: ignore[no-redef]

__all__ = [
    "ExecutionDenied",
    "ExecutionAuthorization",
    "ExecutionGuard",
]

_GOVERNANCE_TOPIC = "korenet-governance-events"
_AUDIT_CATEGORY = "execution.authorized"

T = TypeVar("T")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ExecutionDenied(Exception):
    """Raised when an execution is not authorized. Fail-closed — the guarded call
    is never run when this is raised."""


@dataclass(frozen=True)
class ExecutionAuthorization:
    """Proof that a specific gated call is permitted to proceed exactly once."""

    action: str
    request_id: str
    correlation_id: str
    amount: Decimal
    actor: str
    at: datetime
    audit_id: Optional[str] = None
    event_id: Optional[str] = None


def _to_decimal(value: Any) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:  # pragma: no cover
        raise ExecutionDenied(f"invalid amount: {value!r}") from exc


class ExecutionGuard:
    """Binds an Approval Matrix single-use token to the point of execution."""

    def __init__(
        self,
        matrix: "approval_matrix.ApprovalMatrix",
        *,
        audit: Optional[Any] = None,
        bus: Optional[Any] = None,
        clock: Optional[Callable[[], datetime]] = None,
    ) -> None:
        if matrix is None:
            raise ExecutionDenied("an ApprovalMatrix is required (fail-closed)")
        self._matrix = matrix
        self._audit = audit
        self._bus = bus
        self._clock = clock or _utcnow

    def authorize(
        self,
        action: str,
        *,
        request_id: str,
        token: str,
        correlation_id: str,
        actor: str,
        amount: Decimal = Decimal("0"),
        when: Optional[datetime] = None,
    ) -> ExecutionAuthorization:
        """Authorize a single gated execution, or raise ``ExecutionDenied``.

        Binds the approval to the EXACT action, amount, and correlation, then
        consumes the single-use token. On any mismatch the token is NOT consumed,
        so a legitimate retry with correct parameters still works; on success the
        token is consumed and can never authorize a second execution.
        """
        if not action:
            raise ExecutionDenied("action is required")
        if not request_id:
            raise ExecutionDenied("request_id is required")
        if not token:
            raise ExecutionDenied(
                "approval token is required (NO_APPROVAL_NO_EXECUTION)"
            )
        if not correlation_id:
            raise ExecutionDenied("correlation_id is required")
        if not actor:
            raise ExecutionDenied("actor is required")

        want_amount = _to_decimal(amount)

        # Fetch the tamper-evident approval status (fail-closed on unknown request).
        try:
            status = self._matrix.status(request_id)
        except approval_matrix.ApprovalError as exc:
            raise ExecutionDenied(f"unknown approval request: {request_id!r}") from exc

        # Action-scoping: an approval for action A can never authorize action B.
        if status.get("action") != action:
            raise ExecutionDenied(
                f"approval action mismatch: token approved "
                f"{status.get('action')!r}, execution is {action!r}"
            )
        # Correlation binding.
        if status.get("correlationId") != correlation_id:
            raise ExecutionDenied("approval correlationId does not match execution")
        # Amount binding: cannot use a small-value approval to move a large value.
        if _to_decimal(status.get("amount", "0")) != want_amount:
            raise ExecutionDenied(
                f"approval amount mismatch: approved {status.get('amount')!r}, "
                f"execution {want_amount}"
            )
        # Must be fully approved (quorum + SoD satisfied when the token was minted).
        if status.get("state") != "approved":
            raise ExecutionDenied(
                f"request not approved (state={status.get('state')!r})"
            )
        if status.get("consumed"):
            raise ExecutionDenied("approval token already consumed (single-use)")

        ts = (when or self._clock()).astimezone(timezone.utc)

        # Consume the single-use token LAST — this is the point of no return.
        if not self._matrix.consume_token(request_id, token, when=ts):
            raise ExecutionDenied(
                "approval token invalid, mismatched, or already consumed"
            )

        audit_id = self._write_audit(
            action, request_id, correlation_id, actor, want_amount
        )
        event_id = self._emit_event(
            action, request_id, correlation_id, actor, want_amount, ts
        )

        return ExecutionAuthorization(
            action=action,
            request_id=request_id,
            correlation_id=correlation_id,
            amount=want_amount,
            actor=actor,
            at=ts,
            audit_id=audit_id,
            event_id=event_id,
        )

    def guard(
        self,
        action: str,
        execute: Callable[[], T],
        *,
        request_id: str,
        token: str,
        correlation_id: str,
        actor: str,
        amount: Decimal = Decimal("0"),
        when: Optional[datetime] = None,
    ) -> T:
        """Authorize then run ``execute``. The side effect runs ONLY after a
        successful authorization; if authorization is denied it never runs."""
        if not callable(execute):
            raise ExecutionDenied("execute must be callable")
        self.authorize(
            action,
            request_id=request_id,
            token=token,
            correlation_id=correlation_id,
            actor=actor,
            amount=amount,
            when=when,
        )
        return execute()

    # -- evidence hooks ----------------------------------------------------

    def _write_audit(
        self,
        action: str,
        request_id: str,
        correlation_id: str,
        actor: str,
        amount: Decimal,
    ) -> Optional[str]:
        if self._audit is None:
            return None
        rec = self._audit.record(
            _AUDIT_CATEGORY,
            correlation_id,
            {
                "action": action,
                "requestId": request_id,
                "actor": actor,
                "amount": str(amount),
                "tokenConsumed": True,
            },
        )
        return getattr(rec, "id", None)

    def _emit_event(
        self,
        action: str,
        request_id: str,
        correlation_id: str,
        actor: str,
        amount: Decimal,
        when: datetime,
    ) -> Optional[str]:
        if self._bus is None:
            return None
        ev = self._bus.publish(
            _GOVERNANCE_TOPIC,
            "execution.authorized",
            {
                "action": action,
                "requestId": request_id,
                "actor": actor,
                "amount": str(amount),
            },
            correlation_id=correlation_id,
            severity="HIGH",
            source="execution-guard",
        )
        return getattr(ev, "id", None)
