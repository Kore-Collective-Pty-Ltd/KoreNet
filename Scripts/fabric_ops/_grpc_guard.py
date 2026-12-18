#!/usr/bin/env python3
"""W8-FABRIC-OPS: shared truth-model guard for fabric_ops grpcurl dispatches.

Wraps the canonical W6/W7 idempotency + outcome-decision helpers
(``Scripts/payment_idempotency.py`` -> ``services/shared/payment_truth.py``)
around grpcurl subprocess dispatches to fabric services.

Doctrine (identical to payment_truth.py / godmode wiring):

* ``PaymentGuard.claim(payment_id, instruction)`` runs BEFORE any
  money-moving grpcurl call. ``payment_id`` must be a STABLE identity
  derived from the payment spec — volatile uuids, timestamps, kore_ids and
  per-run UETRs are excluded from the instruction hash so a rerun of the
  same instruction dedupes instead of double-dispatching.
* ``claim.status``:
    - ``proceed``    -> dispatch allowed
    - ``duplicate``  -> already acknowledged; MUST NOT resubmit
    - ``indeterminate`` -> prior outcome unknown; reconcile, never resubmit
* Dispatch outcome -> ``finish`` status:
    - grpcurl rc == 0            -> ``acknowledged`` (transport accepted the RPC)
    - definitive gRPC error code -> ``rejected`` (safe to retry another endpoint)
    - timeout / conn error / ambiguous code / unparseable failure ->
      ``indeterminate`` (fail closed — abort, never auto-resubmit)
* ``record_script_decision`` is called only on real outcomes:
  ``accept_for_purpose`` requires a real transport-ack evidence_ref;
  ``fail_closed`` covers guard blocks, indeterminate and definitive refusals.
  Decisions are internal opinions — never settlement/beneficiary evidence.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Mapping, Optional

# Scripts/ on sys.path so payment_idempotency resolves regardless of cwd.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from payment_idempotency import (  # noqa: E402
    PaymentGuard,
    record_script_decision,
    wire_idempotency_key,
)

__all__ = [
    "get_guard",
    "classify_grpc_attempt",
    "grpc_error_code",
    "record_leg_decision",
    "deterministic_idem_key",
    "run_grpcurl_endpoint_loop",
    "STATUS_ACKNOWLEDGED",
    "STATUS_REJECTED",
    "STATUS_INDETERMINATE",
]

STATUS_ACKNOWLEDGED = "acknowledged"
STATUS_REJECTED = "rejected"
STATUS_INDETERMINATE = "indeterminate"

_PAYMENT_GUARD: Optional[PaymentGuard] = None


def get_guard() -> PaymentGuard:
    """Process-wide PaymentGuard (durable JsonlDedupeStore by default)."""
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


def deterministic_idem_key(payment_id: str, instruction: Mapping[str, Any]) -> str:
    """Stable ``idempotency-key`` header value — never a random UUID."""
    return wire_idempotency_key(payment_id, instruction)


# gRPC status names that mean the RPC definitively failed BEFORE any
# value moved (invalid request, missing method, auth refusal, ...).
_DEFINITIVE_CODES = {
    "INVALID_ARGUMENT",
    "NOT_FOUND",
    "UNIMPLEMENTED",
    "FAILED_PRECONDITION",
    "PERMISSION_DENIED",
    "UNAUTHENTICATED",
    "ALREADY_EXISTS",
    "OUT_OF_RANGE",
}

# gRPC status names where the server may have partially processed the call —
# outcome ambiguous, must reconcile rather than resubmit.
_AMBIGUOUS_CODES = {
    "UNAVAILABLE",
    "DEADLINE_EXCEEDED",
    "INTERNAL",
    "UNKNOWN",
    "CANCELLED",
    "ABORTED",
    "RESOURCE_EXHAUSTED",
    "DATA_LOSS",
}

_CODE_RES = (
    re.compile(r"\bCode\s*[:=]\s*([A-Za-z_]+)"),          # grpcurl "Code: X"
    re.compile(r"\bcode\s*=\s*([A-Za-z_]+)"),            # "code = X desc = ..."
)

# Pre-RPC transport failures (dial/TLS) happen BEFORE any request bytes reach
# the server — the payment was never dispatched, so failing over to another
# endpoint is safe. Deliberately excludes "i/o timeout"/"context deadline
# exceeded": a mid-call timeout is ambiguous (server may have processed it).
_DIAL_FAILURE_MARKERS = (
    "failed to dial",
    "connection refused",
    "no such host",
    "tls handshake",
    "certificate",
    "transport: authentication handshake",
)


def grpc_error_codes(*texts: str) -> list:
    """Extract gRPC status names from grpcurl stdout/stderr."""
    codes = []
    blob = "\n".join(t or "" for t in texts)
    for rx in _CODE_RES:
        for m in rx.finditer(blob):
            name = m.group(1).strip().upper()
            if name and name not in codes:
                codes.append(name)
    return codes


def classify_grpc_attempt(
    rc: Optional[int],
    stdout: str = "",
    stderr: str = "",
    exc: Optional[BaseException] = None,
) -> str:
    """Map one grpcurl attempt to a dedupe finish outcome.

    rc == 0                -> acknowledged (the RPC returned a response)
    definitive gRPC code   -> rejected (never accepted; safe to retry)
    dial/connect failure   -> rejected (request never reached the server)
    anything else          -> indeterminate (ambiguous — fail closed)
    """
    if rc == 0:
        return STATUS_ACKNOWLEDGED
    blob = f"{stdout or ''}\n{stderr or ''}"
    if exc is not None:
        blob += f"\n{type(exc).__name__}: {exc}"
    low = blob.lower()
    dial_failed = any(marker in low for marker in _DIAL_FAILURE_MARKERS)
    codes = grpc_error_codes(blob)
    if dial_failed and (not codes or set(codes) <= {"UNAVAILABLE"}):
        # Connection never established — the RPC was never sent.
        return STATUS_REJECTED
    if codes:
        if any(c not in _DEFINITIVE_CODES for c in codes):
            return STATUS_INDETERMINATE
        return STATUS_REJECTED
    if dial_failed:
        return STATUS_REJECTED
    # subprocess timeout / unparseable nonzero exit — outcome unknown.
    return STATUS_INDETERMINATE


def record_leg_decision(
    *,
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str = "",
    next_authorised_action: str,
    service: str,
    rule_version: str = "1",
) -> Optional[dict]:
    """Thin wrapper over ``record_script_decision`` with a fixed service tag."""
    return record_script_decision(
        scope=scope,
        decision=decision,
        rule_id=rule_id,
        rule_version=rule_version,
        evidence_ref=evidence_ref,
        next_authorised_action=next_authorised_action,
        service=service,
    )


def run_grpcurl_endpoint_loop(
    *,
    endpoints: list,
    build_cmd,
    run_one=None,
    timeout: int = 120,
    on_attempt=None,
):
    """Run a grpcurl subprocess across endpoint failover candidates.

    ``endpoints`` is a list of ``(endpoint, opts)`` tuples.
    ``build_cmd(endpoint, opts)`` returns the argv list for one attempt.
    ``run_one(cmd, timeout)`` performs the subprocess (default:
    ``subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)``);
    injectable for tests.
    ``on_attempt(record)`` is called with each attempt dict.

    Returns ``(result_dict, terminal_outcome)`` where terminal_outcome is
    ``acknowledged`` | ``rejected`` | ``indeterminate``. The loop STOPS on the
    first acknowledged attempt and on the first indeterminate attempt
    (ambiguous outcomes are never auto-resubmitted to another endpoint);
    definitive rejections continue to the next endpoint.
    """
    if run_one is None:
        def run_one(cmd, t):  # noqa: ANN001
            return subprocess.run(cmd, capture_output=True, text=True, timeout=t)

    attempts = []
    last = None
    saw_rejected = False
    for endpoint, opts in endpoints:
        cmd = build_cmd(endpoint, opts)
        rec = {
            "endpoint": endpoint,
            "opts": " ".join(opts or []),
            "cmd_tail": " ".join(cmd[-2:]) if len(cmd) >= 2 else "",
        }
        try:
            res = run_one(cmd, timeout)
            rec.update(
                {
                    "rc": getattr(res, "returncode", None),
                    "stdout": getattr(res, "stdout", "") or "",
                    "stderr": getattr(res, "stderr", "") or "",
                }
            )
            outcome = classify_grpc_attempt(
                rec["rc"], rec["stdout"], rec["stderr"]
            )
        except Exception as exc:  # noqa: BLE001 - transport failure
            rec.update({"error": f"{type(exc).__name__}: {exc}"})
            outcome = classify_grpc_attempt(None, "", "", exc=exc)
            res = None
        rec["outcome"] = outcome
        attempts.append(rec)
        if on_attempt is not None:
            on_attempt(rec)
        last = rec
        if outcome == STATUS_ACKNOWLEDGED:
            return (
                {
                    "ok": True,
                    "endpoint": endpoint,
                    "attempts": attempts,
                    "last": rec,
                    "stdout": rec.get("stdout", ""),
                    "stderr": rec.get("stderr", ""),
                },
                STATUS_ACKNOWLEDGED,
            )
        if outcome == STATUS_INDETERMINATE:
            # Ambiguous — do NOT try further endpoints; fail closed.
            return (
                {
                    "ok": False,
                    "endpoint": endpoint,
                    "attempts": attempts,
                    "last": rec,
                    "stdout": rec.get("stdout", ""),
                    "stderr": rec.get("stderr", ""),
                    "error": rec.get("error"),
                },
                STATUS_INDETERMINATE,
            )
        saw_rejected = True
    return (
        {
            "ok": False,
            "endpoint": (last or {}).get("endpoint"),
            "attempts": attempts,
            "last": last,
            "stdout": (last or {}).get("stdout", ""),
            "stderr": (last or {}).get("stderr", ""),
            "error": (last or {}).get("error"),
        },
        STATUS_REJECTED if saw_rejected else STATUS_INDETERMINATE,
    )
