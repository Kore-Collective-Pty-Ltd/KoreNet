#!/usr/bin/env python3
"""Durable idempotency guard for payment-moving dispatch paths.

CANONICAL LOCATION: ``services/shared/payment_idempotency.py``.

W16-FABRIC-SHARED promotion: this module was previously
``Scripts/payment_idempotency.py`` — a gitignored tree that library code
(``korenet_infrastructure.fabric.client``, ``korenet_infrastructure.payment``)
could not legally depend on. The implementation now lives here, beside
``payment_truth.py`` (the truth machinery it is built on), and
``Scripts/payment_idempotency.py`` is a thin compatibility shim that
re-exports this module so existing ``import payment_idempotency`` callers
keep working unchanged.

Problem this solves (audit: docs/omega-master-directive/fleet/IDEMP-FENCING.md):
the payment executors used random ``X-Idempotency-Key`` UUIDs and timestamp
transaction IDs, so a retry after a timeout produced a *second* payment, and a
debit-after-dispatch ordering could double-pay on resubmission.

Contract enforced here, BEFORE any dispatch:

  * Every dispatch is claimed durably on ``(payment_id, instruction_hash)`` via
    ``payment_truth.JsonlDedupeStore`` — the record survives process restart and
    is shared by every dispatch on this host (cross-process safe via the
    store's ``<path>.lock`` advisory lock).
  * Same payment_id + same instruction hash + prior ``acknowledged`` outcome
    => ``DUPLICATE`` — the caller must NOT dispatch again.
  * Same payment_id + different instruction hash => ``PaymentConflict``
    (fail-closed — an instruction mutated mid-flight is ambiguous).
  * Claimed but outcome unknown (crash between claim and finish, or an
    ambiguous transport timeout / HTTP 5xx / gRPC non-definitive error)
    => ``INDETERMINATE`` — the caller must NOT auto-resubmit; an operator
    must reconcile the original attempt.
  * A definitive refusal (HTTP 4xx, gRPC INVALID_ARGUMENT/NOT_FOUND/etc.) is
    recorded ``rejected`` and a later identical retry may proceed — the
    payment was never accepted.

Usage::

    from payment_idempotency import payment_post, PaymentConflict

    try:
        resp = payment_post(
            url,
            payment_id="bofa-5m-ach-mlg-iolta",
            instruction={"amount": "5000000.00", "currency": "USD", ...},
            json=payload, headers=headers, timeout=60,
        )
    except DuplicateSubmission as exc:
        ...  # already dispatched — do not resubmit
    except IndeterminateSubmission as exc:
        ...  # outcome unknown — reconcile, never auto-resubmit

Environment:
  * ``KORENET_PAYMENT_IDEMPOTENCY_PATH`` — override the JSONL store path.
    Default: ``<repo>/data/payment-idempotency.jsonl``.
  * ``KORENET_PAYMENT_IDEMPOTENCY=off`` — explicit opt-out (in-memory only,
    restart duplicates possible again). NOT recommended for money movement.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import dataclass
from typing import Any, Mapping, Optional

__all__ = [
    "STATUS_CLAIMED",
    "STATUS_ACKNOWLEDGED",
    "STATUS_REJECTED",
    "STATUS_INDETERMINATE",
    "DEFAULT_STORE_PATH",
    "PaymentIdempotencyError",
    "DuplicateSubmission",
    "IndeterminateSubmission",
    "PaymentConflict",
    "PaymentAlreadyExecuted",
    "Claim",
    "PaymentGuard",
    "payment_request",
    "payment_post",
    "payment_get",
    "wire_idempotency_key",
    "PaymentIdempotency",
    "record_script_decision",
]

_log = logging.getLogger("payment_idempotency")

# Locate services/shared/payment_truth.py regardless of caller cwd. This
# module sits in the same directory, so its own directory is the shared root.
_SHARED = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.abspath(os.path.join(_SHARED, os.pardir, os.pardir))
for _p in (_SHARED,):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

try:
    import payment_truth as _pt
except ImportError:  # pragma: no cover - shared module absent
    _pt = None

try:
    import requests as _requests
except ImportError:  # pragma: no cover
    _requests = None

# Claim lifecycle statuses stored on the dedupe record.
STATUS_CLAIMED = "claimed"          # reserved; dispatch outcome not yet recorded
STATUS_ACKNOWLEDGED = "acknowledged"  # transport accepted the dispatch (HTTP <500)
STATUS_REJECTED = "rejected"        # definitive refusal (HTTP 4xx) — safe to retry
STATUS_INDETERMINATE = "indeterminate"  # timeout/conn-error/HTTP 5xx — NEVER resubmit

DEFAULT_STORE_PATH = os.path.join(_REPO_ROOT, "data", "payment-idempotency.jsonl")


class PaymentIdempotencyError(RuntimeError):
    """Base class for idempotency guard failures."""


class DuplicateSubmission(PaymentIdempotencyError):
    """This (payment_id, instruction) was already dispatched successfully."""


class IndeterminateSubmission(PaymentIdempotencyError):
    """A previous attempt's outcome is unknown — reconcile, do NOT resubmit."""


class PaymentConflict(PaymentIdempotencyError):
    """Same payment_id under a different instruction hash (mutation)."""


class PaymentAlreadyExecuted(PaymentIdempotencyError):
    """Raised by ``PaymentIdempotency.assert_not_executed`` on replay."""


@dataclass(frozen=True)
class Claim:
    status: str  # "proceed" | "duplicate" | "indeterminate"
    key: str
    instruction_hash: str
    detail: str = ""


def _store_path() -> str:
    return os.getenv("KORENET_PAYMENT_IDEMPOTENCY_PATH") or DEFAULT_STORE_PATH


def _opted_out() -> bool:
    return os.getenv("KORENET_PAYMENT_IDEMPOTENCY", "").strip().lower() in (
        "0", "false", "no", "off", "disabled",
    )


class PaymentGuard:
    """Durable (payment_id, instruction_hash) claim/finish guard.

    Backed by ``payment_truth.JsonlDedupeStore`` when available (the normal
    case — services/shared is on sys.path). When the shared module is absent
    or ``KORENET_PAYMENT_IDEMPOTENCY=off`` is set, falls back to an in-memory
    ``PaymentDedupe`` and logs a loud warning: restart duplicates become
    possible again.
    """

    def __init__(self, store_path: Optional[str] = None) -> None:
        if _pt is None or _opted_out():
            if _opted_out():
                _log.warning(
                    "KORENET_PAYMENT_IDEMPOTENCY=off — durable idempotency "
                    "DISABLED for this run; restart duplicates possible"
                )
            self._dedupe = _pt.PaymentDedupe() if _pt is not None else None
            self._store = None
            self._degraded = True
            return
        path = store_path or _store_path()
        self._store = _pt.JsonlDedupeStore(path)
        self._dedupe = _pt.PaymentDedupe(store=self._store)
        self._degraded = False
        _log.info("durable payment idempotency store: %s", path)

    @property
    def degraded(self) -> bool:
        return self._degraded

    # -- internals ---------------------------------------------------------

    @staticmethod
    def _norm_payment_id(payment_id: str) -> str:
        return str(payment_id or "").strip()

    def _ihash(self, instruction: Mapping[str, Any]) -> str:
        if _pt is not None:
            return _pt.instruction_digest(instruction)
        import hashlib

        return hashlib.sha256(
            json.dumps(dict(instruction), sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()

    def claim(self, payment_id: str, instruction: Mapping[str, Any], *,
              channel: str = "execute") -> Claim:
        """Reserve the right to dispatch. Call BEFORE any payment-moving POST."""
        pid = self._norm_payment_id(payment_id)
        if not pid:
            raise PaymentIdempotencyError("payment_id is required")
        ihash = self._ihash(instruction).lower()
        key = _pt.PaymentDedupe.key(pid, ihash) if _pt is not None else f"{pid}:{ihash}"

        if self._degraded or self._store is None:
            # In-memory fallback: PaymentDedupe.check gives duplicate detection
            # for this process only (documented degraded mode).
            assert self._dedupe is not None
            try:
                res = self._dedupe.check(pid, ihash, channel=channel)
            except _pt.DedupeConflict as exc:  # type: ignore[union-attr]
                raise PaymentConflict(str(exc)) from exc
            return Claim(
                status="duplicate" if res.duplicate else "proceed",
                key=key, instruction_hash=ihash,
            )

        store = self._store
        with store.exclusive():
            # Mutation detection — same payment_id, different instruction.
            for prior in store.find_by_payment(pid):
                prior_hash = str(prior.get("instruction_hash") or "").lower()
                if prior_hash and prior_hash != ihash:
                    raise PaymentConflict(
                        f"payment {pid!r} previously claimed with instruction "
                        f"hash {prior_hash!r}; claim with {ihash!r} is a "
                        "mutation/conflict — refusing (fail-closed)"
                    )
            rec = store.get(key)
            now_record = {
                "payment_id": pid,
                "instruction_hash": ihash,
                "status": STATUS_CLAIMED,
                "channel": channel,
            }
            if rec is None:
                store.put(key, now_record)
                return Claim("proceed", key, ihash)

            status = str(rec.get("status") or "")
            if status == STATUS_ACKNOWLEDGED:
                return Claim(
                    "duplicate", key, ihash,
                    detail="already dispatched and acknowledged — do not resubmit",
                )
            if status == STATUS_INDETERMINATE or status == STATUS_CLAIMED or not status:
                return Claim(
                    "indeterminate", key, ihash,
                    detail=(
                        f"prior attempt status={status or 'unknown'!r} — outcome "
                        "unknown; reconcile the original dispatch, never "
                        "auto-resubmit"
                    ),
                )
            # STATUS_REJECTED (or any definitive non-ack) => safe to retry.
            merged = dict(rec)
            merged.update(now_record)
            store.put(key, merged)
            return Claim("proceed", key, ihash, detail=f"prior status={status!r}")

    def finish(self, payment_id: str, instruction: Mapping[str, Any],
               outcome: str, *, detail: str = "") -> None:
        """Record the dispatch outcome. ``outcome`` is one of the STATUS_*."""
        if outcome not in (
            STATUS_ACKNOWLEDGED, STATUS_REJECTED, STATUS_INDETERMINATE,
        ):
            raise PaymentIdempotencyError(f"invalid outcome {outcome!r}")
        pid = self._norm_payment_id(payment_id)
        ihash = self._ihash(instruction).lower()
        if self._degraded or self._store is None or _pt is None:
            return  # in-memory mode has no outcome channel; documented
        key = _pt.PaymentDedupe.key(pid, ihash)
        store = self._store
        with store.exclusive():
            rec = dict(store.get(key) or {})
            rec.update({
                "payment_id": pid,
                "instruction_hash": ihash,
                "status": outcome,
                "detail": detail[:500],
            })
            store.put(key, rec)


# --------------------------------------------------------------------------- #
# requests convenience wrappers
# --------------------------------------------------------------------------- #

def _require_requests():
    if _requests is None:  # pragma: no cover
        raise PaymentIdempotencyError("requests is required for payment_post")
    return _requests


def _dispatch(session, method: str, url: str, **kwargs):
    req = _require_requests()
    if session is not None:
        return session.request(method, url, **kwargs)
    return req.request(method, url, **kwargs)


def payment_request(method: str, url: str, *, payment_id: str,
                    instruction: Mapping[str, Any], session=None,
                    guard: Optional[PaymentGuard] = None, **kwargs):
    """Idempotent HTTP dispatch for payment-moving calls.

    Claims (payment_id, instruction_hash) durably BEFORE sending. Returns the
    ``requests.Response`` on any completed HTTP exchange. Raises:

      * ``DuplicateSubmission`` — already dispatched; caller must not retry.
      * ``IndeterminateSubmission`` — timeout/connection error/HTTP >=500;
        outcome unknown, reconcile before any resubmission.
      * ``PaymentConflict`` — payment_id reused with a mutated instruction.

    HTTP 4xx responses are returned normally AND recorded ``rejected`` so a
    later identical retry may proceed.
    """
    g = guard or PaymentGuard()
    claim = g.claim(payment_id, instruction, channel=method.lower())
    if claim.status == "duplicate":
        raise DuplicateSubmission(
            f"{payment_id}: {claim.detail or 'already dispatched'}"
        )
    if claim.status == "indeterminate":
        raise IndeterminateSubmission(f"{payment_id}: {claim.detail}")

    try:
        resp = _dispatch(session, method.upper(), url, **kwargs)
    except Exception as exc:  # noqa: BLE001 - transport failure = ambiguous
        g.finish(payment_id, instruction, STATUS_INDETERMINATE,
                 detail=f"{type(exc).__name__}: {exc}")
        raise IndeterminateSubmission(
            f"{payment_id}: dispatch outcome unknown after transport error "
            f"({type(exc).__name__}: {exc}) — reconcile before resubmitting"
        ) from exc

    code = getattr(resp, "status_code", 0) or 0
    if code >= 500:
        g.finish(payment_id, instruction, STATUS_INDETERMINATE,
                 detail=f"HTTP {code}")
        raise IndeterminateSubmission(
            f"{payment_id}: HTTP {code} — server outcome ambiguous; "
            "reconcile before resubmitting"
        )
    if 400 <= code < 500:
        g.finish(payment_id, instruction, STATUS_REJECTED,
                 detail=f"HTTP {code}")
    else:
        g.finish(payment_id, instruction, STATUS_ACKNOWLEDGED,
                 detail=f"HTTP {code}")
    return resp


def payment_post(url: str, *, payment_id: str, instruction: Mapping[str, Any],
                 session=None, guard: Optional[PaymentGuard] = None,
                 **kwargs):
    """``payment_request("POST", ...)`` shorthand."""
    return payment_request("POST", url, payment_id=payment_id,
                           instruction=instruction, session=session,
                           guard=guard, **kwargs)


def payment_get(url: str, *, payment_id: str, instruction: Mapping[str, Any],
                session=None, guard: Optional[PaymentGuard] = None, **kwargs):
    """``payment_request("GET", ...)`` shorthand (status polls are safe to
    dedupe too — a repeated poll must not look like a new instruction)."""
    return payment_request("GET", url, payment_id=payment_id,
                           instruction=instruction, session=session,
                           guard=guard, **kwargs)


def wire_idempotency_key(payment_id: str, instruction: Mapping[str, Any]) -> str:
    """Deterministic ``X-Idempotency-Key`` value for outbound headers.

    Derived from (payment_id, instruction_hash) — NEVER a random UUID — so a
    retried dispatch presents the same key to the gateway and gateway-side
    dedupe can catch it even if our local guard is bypassed.
    """
    import hashlib

    if _pt is not None:
        ihash = _pt.instruction_digest(instruction)
    else:
        ihash = hashlib.sha256(
            json.dumps(dict(instruction), sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()
    return hashlib.sha256(
        f"{payment_id}|{ihash}".encode("utf-8")
    ).hexdigest()[:32]


# --------------------------------------------------------------------------- #
# PaymentIdempotency — runbook-level executed-marker API
#
# Several execute_*/rb_* scripts already consume this contract:
#
#     idem = PaymentIdempotency(runbook_id=RUNBOOK)
#     key = idem.key(seed, {"instruction": ...})
#     idem.assert_not_executed(key)          # raises PaymentAlreadyExecuted
#     ... dispatch ...
#     idem.record_executed(key, evidence)    # returns a marker string
#
# It is backed by the same durable JsonlDedupeStore. Semantics are fail-closed:
# a key recorded as "claimed" but never "executed" (crash mid-dispatch, or a
# run that failed after the assert) ALSO blocks — the outcome is ambiguous and
# an operator must reconcile before the payment may be retried.
# --------------------------------------------------------------------------- #

_IDEM_PREFIX = "runbook-idem:"


class PaymentIdempotency:
    """Durable executed-marker store keyed by ``runbook_id`` + derived key."""

    def __init__(self, runbook_id: str, store_path: Optional[str] = None) -> None:
        self.runbook_id = str(runbook_id or "").strip() or "unknown-runbook"
        if _pt is None or _opted_out():
            self._store = None
            self._mem: dict = {}
            if _opted_out():
                _log.warning(
                    "KORENET_PAYMENT_IDEMPOTENCY=off — runbook idempotency "
                    "markers are in-memory only for this run"
                )
            return
        self._store = _pt.JsonlDedupeStore(store_path or _store_path())

    @staticmethod
    def _digest(seed: Any, instruction: Mapping[str, Any]) -> str:
        import hashlib

        if _pt is not None:
            ihash = _pt.instruction_digest(instruction)
        else:
            ihash = hashlib.sha256(
                json.dumps(dict(instruction), sort_keys=True, default=str).encode("utf-8")
            ).hexdigest()
        canonical = json.dumps(
            {"seed": str(seed), "instruction_hash": ihash},
            sort_keys=True,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def key(self, seed: Any, instruction: Mapping[str, Any]) -> str:
        """Deterministic dedupe key for (runbook_id, seed, instruction)."""
        return f"{_IDEM_PREFIX}{self.runbook_id}:{self._digest(seed, instruction)}"

    def _get(self, key: str) -> Optional[dict]:
        if self._store is None:
            rec = self._mem.get(key)
            return dict(rec) if rec else None
        rec = self._store.get(key)
        return dict(rec) if rec else None

    def _put(self, key: str, rec: dict) -> None:
        if self._store is None:
            self._mem[key] = dict(rec)
            return
        with self._store.exclusive():
            merged = dict(self._store.get(key) or {})
            merged.update(rec)
            merged["key"] = key
            self._store.put(key, merged)

    def assert_not_executed(self, key: str) -> None:
        """Fail closed if this key was already executed OR only claimed.

        Recording "claimed" here reserves the key before dispatch; a crash or
        ambiguous failure leaves it claimed and every later run is refused
        until an operator reconciles (delete/annotate the record explicitly).
        """
        rec = self._get(key)
        if rec is not None:
            status = str(rec.get("status") or "")
            if status != "rejected":
                evidence = rec.get("evidence") or {}
                raise PaymentAlreadyExecuted(
                    f"{self.runbook_id}: idempotency key already recorded "
                    f"(status={status or 'unknown'}) — refusing duplicate "
                    f"execution; reconcile the original attempt first "
                    f"(evidence={evidence})"
                )
            # status == "rejected": a definitive bank refusal (e.g. HTTP 4xx)
            # means the instruction was never accepted — the key is released
            # for a corrected resubmission, mirroring PaymentGuard's
            # STATUS_REJECTED semantics. Claimed/executed/unknown still block.
        self._put(key, {
            "payment_id": self.runbook_id,
            "instruction_hash": key.rsplit(":", 1)[-1],
            "status": "claimed",
            "claimed_at": _utcnow_iso(),
        })

    def record_executed(self, key: str, evidence: Optional[Mapping[str, Any]] = None) -> str:
        """Mark the key executed with bank/audit evidence. Returns marker."""
        marker = f"{self.runbook_id}:{key.rsplit(':', 1)[-1][:16]}"
        self._put(key, {
            "status": "executed",
            "executed_at": _utcnow_iso(),
            "evidence": dict(evidence or {}),
        })
        return marker

    def record_rejected(self, key: str, evidence: Optional[Mapping[str, Any]] = None) -> str:
        """Mark a definitively refused dispatch — frees the key for retry.

        ONLY for outcomes the bank definitively refused (HTTP 4xx). Ambiguous
        outcomes (transport error, HTTP 5xx, unparseable ack) must leave the
        key claimed so every later run stays fail-closed until an operator
        reconciles. Mirrors ``PaymentGuard.finish(..., STATUS_REJECTED)``.
        """
        self._put(key, {
            "status": "rejected",
            "rejected_at": _utcnow_iso(),
            "evidence": dict(evidence or {}),
        })
        return f"{self.runbook_id}:{key.rsplit(':', 1)[-1][:16]}-REJECTED"

    def status(self, key: str) -> str:
        rec = self._get(key)
        return str((rec or {}).get("status") or "")


def _utcnow_iso() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()


# --------------------------------------------------------------------------- #
# record_script_decision — durable InternalOutcomeDecision writer for
# one-shot execute_*/rb_* payment scripts (W6-PY-EXEC).
#
# Same doctrine as services/shared/truth_wiring.DecisionRecorder: decisions
# are KoreID-chained InternalOutcomeDecision records (internal opinions for a
# declared scope) appended to a JSONL log — durable across script runs when
# ``KORENET_SCRIPT_DECISION_LOG_PATH`` is set (default:
# ``<repo>/data/script-payment-decisions.jsonl``). ``fail_closed`` needs no
# evidence_ref; ``accept_for_purpose`` requires one. Decisions are NEVER
# settlement or beneficiary-credit evidence.
# --------------------------------------------------------------------------- #

_SCRIPT_DECISION_LOG = None
_SCRIPT_DECISION_WARNED = False


def _script_decision_path() -> str:
    return os.getenv("KORENET_SCRIPT_DECISION_LOG_PATH") or os.path.join(
        _REPO_ROOT, "data", "script-payment-decisions.jsonl"
    )


def record_script_decision(
    *,
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str = "",
    next_authorised_action: str,
    decider: Optional[str] = None,
    service: str = "script",
    rule_version: str = "1",
) -> Optional[Dict[str, Any]]:
    """Record one InternalOutcomeDecision; returns its dict or None.

    Degrades loudly (logged warning, None) when ``payment_truth`` is not
    importable — callers on money paths should treat None as degraded, and
    the decision values themselves stay truthful either way.
    """
    global _SCRIPT_DECISION_LOG, _SCRIPT_DECISION_WARNED
    if _pt is None:
        if not _SCRIPT_DECISION_WARNED:
            _SCRIPT_DECISION_WARNED = True
            _log.warning(
                "%s: payment_truth unavailable — script outcome decisions "
                "are NOT being recorded", service,
            )
        return None
    try:
        if _SCRIPT_DECISION_LOG is None:
            _SCRIPT_DECISION_LOG = _pt.OutcomeDecisionLog()
        rec = _SCRIPT_DECISION_LOG.record(
            decision=decision,
            scope=scope,
            rule_id=rule_id,
            rule_version=rule_version,
            decider=(decider or f"korenet:{service}").strip(),
            next_authorised_action=next_authorised_action,
            evidence_ref=evidence_ref,
        )
    except Exception as exc:  # noqa: BLE001 - audit must not break the script
        _log.warning("%s: outcome decision rejected: %s", service, exc)
        return None
    body = rec.as_dict()
    path = _script_decision_path()
    try:
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(body, sort_keys=True) + "\n")
    except OSError as exc:
        _log.error(
            "%s: outcome decision log append failed (%s) — decision recorded "
            "in memory only", service, exc,
        )
    return body
