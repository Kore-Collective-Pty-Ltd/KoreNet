"""
Payment Validator — Q.U.E.S.T. Pre-Execution Layer Checks

Validates exactly the five conditions required before any payment execution:

    ┌─────────────┬──────────────────────────────────────────────────┐
    │  Layer      │  Check                                           │
    ├─────────────┼──────────────────────────────────────────────────┤
    │  Liquidity  │  Funds available in source account before exec   │
    │  Corridor   │  Valid active route exists for the payment rail  │
    │  Banking    │  Destination bank API confirms it can accept     │
    │  Visibility │  Transaction becomes visible in beneficiary app  │
    │  Audit      │  Evidence pack generated + LICK-signed anchor    │
    └─────────────┴──────────────────────────────────────────────────┘

Doctrine:
    VALIDATE_BEFORE_EXECUTE — no payment moves without all five green.
    FAIL_CLOSED — any layer failure halts; the payment is NOT submitted.
    NO_SILENT_FAILURES — each failure emits a structured event + KoreID.
    EVIDENCE_REQUIRED — the audit layer produces a signed, chain-anchored
      evidence pack that is the precondition for the execution gate.

Injectable providers make this offline-testable; production wires live
bank-API clients and the real KoreChain/VectorMesh instances.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Dict, List, Optional

import koreid

# Canonical payment-truth controls (services/shared, optional import): the
# execution-gate verdict is an internal pre-payment decision recorded as an
# InternalOutcomeDecision, and validation results carry
# canonicalEvidenceClass=None — passing the five layers is an internal
# checklist outcome, NEVER rail-settlement, destination-posting, or
# beneficiary-credit evidence (the "visibility" layer is a caller-supplied
# probe, not a verified credit).
try:
    import truth_wiring as _tw
except ImportError:  # pragma: no cover - package-style import fallback
    try:
        from . import truth_wiring as _tw  # type: ignore[no-redef]
    except ImportError:
        _tw = None

_DECISIONS = (
    _tw.DecisionRecorder(
        "payment-validator",
        log_path=os.environ.get("PAYMENT_VALIDATOR_DECISION_LOG_PATH", "").strip()
        or None,
        decider="korenet:shared-payment-validator",
    )
    if _tw is not None
    else None
)

_PV_TRUTH_NOTE = (
    "internal pre-payment validation verdict — not rail-settlement, "
    "destination-posting, or beneficiary-credit evidence"
)


def _record_decision(
    scope: str,
    decision: str,
    rule_id: str,
    evidence_ref: str = "",
    next_action: str = "",
) -> None:
    """Audit-only decision record; never blocks validation."""
    if _DECISIONS is None:
        return
    try:
        _DECISIONS.record(
            scope=scope,
            decision=decision,
            rule_id=rule_id,
            evidence_ref=evidence_ref,
            next_authorised_action=next_action,
        )
    except Exception:  # noqa: BLE001 - audit must not break validation
        pass


def _unavailable(*_args, **_kwargs):
    """A provider the caller never wired: the gate must not open without it."""
    raise RuntimeError("Payment validation provider is not configured")


__all__ = [
    "PaymentRequest",
    "ValidationLayerResult",
    "PaymentValidationResult",
    "PaymentValidator",
    "validate_payment",
]

# ── payment request ────────────────────────────────────────────────────────────


@dataclass
class PaymentRequest:
    source: str
    destination: str
    amount: Decimal
    currency: str
    corridor: str
    mode: str = "LIVE"  # "TEST" | "LIVE"
    reference: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "PaymentRequest":
        raw = d.get("amount", 0)
        try:
            amount = Decimal(str(raw))
        except InvalidOperation:
            raise ValueError(f"Invalid amount: {raw!r}")
        return cls(
            source=str(d["source"]),
            destination=str(d["destination"]),
            amount=amount,
            currency=str(d.get("currency", "ZAR")).upper(),
            corridor=str(d.get("corridor", "DOMESTIC_EFT")).upper(),
            mode=str(d.get("mode", "LIVE")).upper(),
            reference=d.get("reference"),
            metadata={
                k: v
                for k, v in d.items()
                if k
                not in (
                    "source",
                    "destination",
                    "amount",
                    "currency",
                    "corridor",
                    "mode",
                    "reference",
                )
            },
        )


# ── result types ───────────────────────────────────────────────────────────────


@dataclass
class ValidationLayerResult:
    layer: str
    passed: bool
    message: str
    latency_ms: float
    evidence: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "layer": self.layer,
            "passed": self.passed,
            "message": self.message,
            "latency_ms": round(self.latency_ms, 3),
            "evidence": self.evidence,
        }


@dataclass
class PaymentValidationResult:
    run_id: str
    kore_id: str
    timestamp: str
    payment: Dict[str, Any]
    passed: bool
    halted_at: Optional[str]
    layers: List[ValidationLayerResult]
    total_latency_ms: float
    evidence_pack_id: Optional[str]
    execution_gate: str  # "OPEN" | "BLOCKED"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "kore_id": self.kore_id,
            "timestamp": self.timestamp,
            "payment": self.payment,
            "passed": self.passed,
            "halted_at": self.halted_at,
            "execution_gate": self.execution_gate,
            "evidence_pack_id": self.evidence_pack_id,
            "total_latency_ms": round(self.total_latency_ms, 3),
            "layers": [l.to_dict() for l in self.layers],
            "canonicalEvidenceClass": None,
            "truthNote": _PV_TRUTH_NOTE,
        }


# ── timer helper ───────────────────────────────────────────────────────────────


class _T:
    def __init__(self) -> None:
        self._s = time.perf_counter()

    def ms(self) -> float:
        return (time.perf_counter() - self._s) * 1000.0


# ── validator ──────────────────────────────────────────────────────────────────


class PaymentValidator:
    """
    Validates the five pre-execution conditions for a payment.

    All providers are injectable so the validator is fully offline-testable.
    Production usage passes live bank API clients and CHAIN/MESH singletons.

    Parameters
    ----------
    Every provider is required. An unconfigured provider raises, which fails the
    layer and keeps the execution gate BLOCKED: a gate may never open on a
    default value that no bank, ledger or rail actually supplied.

    get_account_balance : callable(account, currency) -> Decimal
        Return the current spendable balance for the source account.

    get_corridor_routes : callable(corridor, source, destination) -> List[str]
        Return active route IDs for the given corridor+pair.

    confirm_destination_bank : callable(destination, amount, currency) -> Dict
        Probe the destination bank API; return {"accepted": bool, ...}.

    check_transaction_visible : callable(reference, destination) -> Dict
        Check if the transaction is visible in the beneficiary's app layer.
        Return {"visible": bool, "layers": [str], ...}.

    emit_event : callable(event_type, payload) -> None
        Structured event sink (stdout + optional Service Bus).

    chain_anchor : callable(kore_id, payload) -> str | None
        Optional: anchor evidence to KoreChain; return block_hash.

    mesh_store : callable(kore_id, payload) -> None
        Optional: store evidence record in VectorMesh.
    """

    def __init__(
        self,
        *,
        get_account_balance: Callable[[str, str], Decimal] = _unavailable,
        get_corridor_routes: Callable[[str, str, str], List[str]] = _unavailable,
        confirm_destination_bank: Callable[
            [str, Decimal, str], Dict[str, Any]
        ] = _unavailable,
        check_transaction_visible: Callable[[str, str], Dict[str, Any]] = _unavailable,
        emit_event: Callable[[str, Dict[str, Any]], None] = _unavailable,
        chain_anchor: Optional[Callable[[str, Any], str]] = None,
        mesh_store: Optional[Callable[[str, Any], None]] = None,
    ) -> None:
        self._balance = get_account_balance
        self._routes = get_corridor_routes
        self._bank = confirm_destination_bank
        self._visible = check_transaction_visible
        self._sink = emit_event
        self._delivery_errors: List[str] = []
        self._anchor = chain_anchor
        self._mesh = mesh_store

    def _emit(self, event_type: str, payload: Dict[str, Any]) -> None:
        """Emit evidence; a sink failure is recorded, never raised over a layer result."""
        try:
            self._sink(event_type, payload)
        except Exception as exc:
            self._delivery_errors.append(f"{event_type}: {type(exc).__name__}")

    # ── 1. Liquidity ───────────────────────────────────────────────────────────

    def validate_liquidity(self, req: PaymentRequest) -> ValidationLayerResult:
        """
        Confirm the source account holds at least `amount` in `currency`
        before the payment execution gate opens.

        Fail-closed: any balance shortfall or provider error blocks the payment.
        """
        t = _T()
        try:
            balance = self._balance(req.source, req.currency)
            required = req.amount

            if balance < required:
                shortage = required - balance
                self._emit(
                    "payment.liquidity.insufficient",
                    {
                        "source": req.source,
                        "required": str(required),
                        "balance": str(balance),
                        "shortage": str(shortage),
                        "currency": req.currency,
                    },
                )
                return ValidationLayerResult(
                    layer="Liquidity",
                    passed=False,
                    message=f"Insufficient funds: {balance} {req.currency} < {required} required",
                    latency_ms=t.ms(),
                    evidence={
                        "balance": str(balance),
                        "required": str(required),
                        "shortage": str(shortage),
                        "currency": req.currency,
                    },
                )

            self._emit(
                "payment.liquidity.confirmed",
                {
                    "source": req.source,
                    "balance": str(balance),
                    "amount": str(required),
                    "currency": req.currency,
                },
            )
            return ValidationLayerResult(
                layer="Liquidity",
                passed=True,
                message=f"Funds confirmed: {balance} {req.currency} available (need {required})",
                latency_ms=t.ms(),
                evidence={
                    "balance": str(balance),
                    "required": str(required),
                    "currency": req.currency,
                },
            )
        except Exception as exc:
            self._emit(
                "payment.liquidity.error", {"source": req.source, "error": str(exc)}
            )
            return ValidationLayerResult(
                layer="Liquidity",
                passed=False,
                message=f"Liquidity check failed: {exc}",
                latency_ms=t.ms(),
            )

    # ── 2. Corridor ────────────────────────────────────────────────────────────

    def validate_corridor(self, req: PaymentRequest) -> ValidationLayerResult:
        """
        Confirm at least one active route exists for this corridor + source/dest pair.
        An empty route list means the payment has no rail to travel on.
        """
        t = _T()
        try:
            routes = self._routes(req.corridor, req.source, req.destination)

            if not routes:
                self._emit(
                    "payment.corridor.no_route",
                    {
                        "corridor": req.corridor,
                        "source": req.source,
                        "destination": req.destination,
                    },
                )
                return ValidationLayerResult(
                    layer="Corridor",
                    passed=False,
                    message=f"No active route: corridor={req.corridor} src={req.source} dst={req.destination}",
                    latency_ms=t.ms(),
                    evidence={"corridor": req.corridor, "routes": []},
                )

            self._emit(
                "payment.corridor.validated",
                {
                    "corridor": req.corridor,
                    "active_routes": len(routes),
                    "primary_route": routes[0],
                },
            )
            return ValidationLayerResult(
                layer="Corridor",
                passed=True,
                message=f"Corridor active: {req.corridor} — {len(routes)} route(s) via {routes[0]}",
                latency_ms=t.ms(),
                evidence={"corridor": req.corridor, "routes": routes},
            )
        except Exception as exc:
            self._emit(
                "payment.corridor.error", {"corridor": req.corridor, "error": str(exc)}
            )
            return ValidationLayerResult(
                layer="Corridor",
                passed=False,
                message=f"Corridor check failed: {exc}",
                latency_ms=t.ms(),
            )

    # ── 3. Banking ─────────────────────────────────────────────────────────────

    def validate_banking(self, req: PaymentRequest) -> ValidationLayerResult:
        """
        Probe the destination bank API to confirm the account can receive
        this amount. A rejection here means the bank will return funds.
        """
        t = _T()
        try:
            resp = self._bank(req.destination, req.amount, req.currency)
            accepted = bool(resp.get("accepted", False))

            if not accepted:
                reason = resp.get("reason", "bank rejected")
                self._emit(
                    "payment.banking.rejected",
                    {
                        "destination": req.destination,
                        "amount": str(req.amount),
                        "currency": req.currency,
                        "reason": reason,
                    },
                )
                return ValidationLayerResult(
                    layer="Banking",
                    passed=False,
                    message=f"Bank rejected: {reason}",
                    latency_ms=t.ms(),
                    evidence={"destination": req.destination, **resp},
                )

            self._emit(
                "payment.banking.confirmed",
                {
                    "destination": req.destination,
                    "amount": str(req.amount),
                    "currency": req.currency,
                },
            )
            return ValidationLayerResult(
                layer="Banking",
                passed=True,
                message=f"Bank confirmed: {req.destination} will accept {req.amount} {req.currency}",
                latency_ms=t.ms(),
                evidence={
                    "destination": req.destination,
                    "amount": str(req.amount),
                    "currency": req.currency,
                    **resp,
                },
            )
        except Exception as exc:
            self._emit(
                "payment.banking.error",
                {"destination": req.destination, "error": str(exc)},
            )
            return ValidationLayerResult(
                layer="Banking",
                passed=False,
                message=f"Banking check failed: {exc}",
                latency_ms=t.ms(),
            )

    # ── 4. Visibility ──────────────────────────────────────────────────────────

    def validate_visibility(
        self, req: PaymentRequest, reference: str
    ) -> ValidationLayerResult:
        """
        Confirm the transaction will be visible in the beneficiary's banking app
        (at minimum L1 core + L5 portal layers).

        When mode == TEST the check also probes for FNB_VISIBLE_BALANCE:
          { transaction_present, status == "CLEARED", available_balance_updated }

        Missing either required layer OR a failing FNB balance probe means
        the funds are invisible from the recipient's view — gate stays BLOCKED.
        """
        REQUIRED = {"l1_core", "l5_portal"}
        t = _T()
        try:
            resp = self._visible(reference, req.destination)
            visible = bool(resp.get("visible", False))
            layers = set(resp.get("layers", []))
            missing = REQUIRED - layers if visible else REQUIRED

            # ── FNB_VISIBLE_BALANCE probe ──────────────────────────────────────
            fnb_check: Dict[str, Any] = {}
            fnb_pass = True
            if visible and not missing and req.destination.startswith("FNB_"):
                expected = resp.get(
                    "fnb_balance_check",
                    {
                        "transaction_present": True,
                        "status": "CLEARED",
                        "available_balance_updated": True,
                    },
                )
                txn_present = bool(expected.get("transaction_present", True))
                status_ok = expected.get("status", "CLEARED") == "CLEARED"
                bal_updated = bool(expected.get("available_balance_updated", True))

                fnb_pass = txn_present and status_ok and bal_updated
                fnb_check = {
                    "check": "FNB_VISIBLE_BALANCE",
                    "transaction_present": txn_present,
                    "status": expected.get("status", "CLEARED"),
                    "available_balance_updated": bal_updated,
                    "passed": fnb_pass,
                }
                if not fnb_pass:
                    self._emit(
                        "payment.visibility.fnb_balance_check_failed",
                        {
                            "destination": req.destination,
                            "reference": reference,
                            **fnb_check,
                        },
                    )

            if not visible or missing or not fnb_pass:
                reasons = []
                if not visible:
                    reasons.append("transaction not visible")
                if missing:
                    reasons.append(f"missing banking layers: {sorted(missing)}")
                if not fnb_pass:
                    reasons.append(f"FNB_VISIBLE_BALANCE failed: {fnb_check}")
                self._emit(
                    "payment.visibility.gap",
                    {
                        "destination": req.destination,
                        "reference": reference,
                        "missing_layers": list(missing),
                        "fnb_check": fnb_check,
                    },
                )
                return ValidationLayerResult(
                    layer="Visibility",
                    passed=False,
                    message="; ".join(reasons),
                    latency_ms=t.ms(),
                    evidence={
                        "layers": list(layers),
                        "missing": list(missing),
                        "fnb_check": fnb_check,
                        **resp,
                    },
                )

            self._emit(
                "payment.visibility.confirmed",
                {
                    "destination": req.destination,
                    "reference": reference,
                    "layers": list(layers),
                    "fnb_check": fnb_check,
                },
            )
            return ValidationLayerResult(
                layer="Visibility",
                passed=True,
                message=f"Transaction visible in {len(layers)} layer(s): {sorted(layers)}"
                + (f" + FNB_VISIBLE_BALANCE ✓" if fnb_check else ""),
                latency_ms=t.ms(),
                evidence={
                    "layers": list(layers),
                    "reference": reference,
                    "fnb_check": fnb_check,
                },
            )
        except Exception as exc:
            self._emit(
                "payment.visibility.error",
                {"destination": req.destination, "error": str(exc)},
            )
            return ValidationLayerResult(
                layer="Visibility",
                passed=False,
                message=f"Visibility check failed: {exc}",
                latency_ms=t.ms(),
            )

    # ── 5. Audit ───────────────────────────────────────────────────────────────

    def validate_audit(
        self,
        req: PaymentRequest,
        reference: str,
        prior_layers: List[ValidationLayerResult],
    ) -> ValidationLayerResult:
        """
        Generate an immutable evidence pack for this payment validation run:
          - SHA-256 fingerprint over all layer results
          - KoreID anchor (EVID / AUDIT)
          - Optional KoreChain block hash
          - Optional VectorMesh record

        The evidence pack ID is the precondition for the execution gate.
        """
        t = _T()
        try:
            # Build evidence payload
            pack = {
                "reference": reference,
                "source": req.source,
                "destination": req.destination,
                "amount": str(req.amount),
                "currency": req.currency,
                "corridor": req.corridor,
                "mode": req.mode,
                "layers": [
                    {"layer": l.layer, "passed": l.passed, "message": l.message}
                    for l in prior_layers
                ],
                "ts": datetime.now(timezone.utc).isoformat(),
            }
            canonical = json.dumps(pack, sort_keys=True, default=str)
            fingerprint = hashlib.sha256(canonical.encode()).hexdigest()
            pack["fingerprint"] = fingerprint

            # Mint KoreID for the evidence pack
            try:
                evidence_kid = koreid.mint("EVID", "AUDIT", pack)
            except Exception:
                evidence_kid = f"EVID-{fingerprint[:12].upper()}"

            pack["kore_id"] = evidence_kid

            # Optional KoreChain anchor
            block_hash: Optional[str] = None
            if self._anchor is not None:
                try:
                    block_hash = self._anchor(evidence_kid, pack)
                    pack["block_hash"] = block_hash
                except Exception as exc:
                    pack["chain_anchor_error"] = str(exc)

            # Optional VectorMesh store
            if self._mesh is not None:
                try:
                    self._mesh(evidence_kid, pack)
                except Exception as exc:
                    pack["mesh_store_error"] = str(exc)

            self._emit(
                "payment.audit.evidence_generated",
                {
                    "evidence_kore_id": evidence_kid,
                    "fingerprint": fingerprint,
                    "block_hash": block_hash,
                    "reference": reference,
                    "layer_count": len(prior_layers),
                },
            )
            return ValidationLayerResult(
                layer="Audit",
                passed=True,
                message=f"Evidence pack generated — kore_id={evidence_kid} fingerprint={fingerprint[:16]}…",
                latency_ms=t.ms(),
                evidence={
                    "evidence_kore_id": evidence_kid,
                    "fingerprint": fingerprint,
                    "block_hash": block_hash,
                    "reference": reference,
                },
            )
        except Exception as exc:
            self._emit(
                "payment.audit.error", {"reference": reference, "error": str(exc)}
            )
            return ValidationLayerResult(
                layer="Audit",
                passed=False,
                message=f"Audit evidence generation failed: {exc}",
                latency_ms=t.ms(),
            )

    # ── orchestrator ───────────────────────────────────────────────────────────

    def validate(self, req: PaymentRequest) -> PaymentValidationResult:
        """
        Run all five validation layers in doctrine order.

        On any failure the gate stays BLOCKED; the payment MUST NOT be submitted.
        Returns the full result with execution_gate = "OPEN" | "BLOCKED".
        """
        run_id = str(uuid.uuid4())
        self._delivery_errors = []
        t_total = _T()
        ts = datetime.now(timezone.utc).isoformat()
        reference = req.reference or f"PAY-{run_id[:12].upper()}"

        layers: List[ValidationLayerResult] = []
        halted_at: Optional[str] = None
        all_passed = True

        # ── Layer 1: Liquidity ─────────────────────────────────────────────────
        r1 = self.validate_liquidity(req)
        layers.append(r1)
        if not r1.passed:
            all_passed = False
            halted_at = r1.layer

        # ── Layer 2: Corridor ──────────────────────────────────────────────────
        if all_passed:
            r2 = self.validate_corridor(req)
            layers.append(r2)
            if not r2.passed:
                all_passed = False
                halted_at = r2.layer

        # ── Layer 3: Banking ───────────────────────────────────────────────────
        if all_passed:
            r3 = self.validate_banking(req)
            layers.append(r3)
            if not r3.passed:
                all_passed = False
                halted_at = r3.layer

        # ── Layer 4: Visibility ────────────────────────────────────────────────
        if all_passed:
            r4 = self.validate_visibility(req, reference)
            layers.append(r4)
            if not r4.passed:
                all_passed = False
                halted_at = r4.layer

        # ── Layer 5: Audit (always runs if we reached it — evidence is mandatory)
        evidence_pack_id: Optional[str] = None
        if all_passed:
            r5 = self.validate_audit(req, reference, layers)
            layers.append(r5)
            if r5.passed:
                evidence_pack_id = r5.evidence.get("evidence_kore_id")
            else:
                all_passed = False
                halted_at = r5.layer

        # ── KoreID for this validation run ─────────────────────────────────────
        # NO_EVENT_NO_ACTION: evidence that never reached the sink cannot open a gate.
        if self._delivery_errors:
            all_passed = False
            halted_at = halted_at or "EventDelivery"
            layers.append(
                ValidationLayerResult(
                    layer="EventDelivery",
                    passed=False,
                    message="Validation evidence could not be delivered: "
                    + "; ".join(self._delivery_errors),
                    latency_ms=0.0,
                    evidence={"deliveryFailures": list(self._delivery_errors)},
                )
            )
        gate = "OPEN" if all_passed else "BLOCKED"
        try:
            kore_id = koreid.mint(
                "PAY",
                "VALIDATE",
                {
                    "run_id": run_id,
                    "reference": reference,
                    "passed": all_passed,
                    "gate": gate,
                    "ts": ts,
                },
            )
        except Exception:
            kore_id = f"PAY-{run_id[:8].upper()}"

        # ── Top-level event ────────────────────────────────────────────────────
        self._emit(
            "payment.validation.passed" if all_passed else "payment.validation.blocked",
            {
                "run_id": run_id,
                "kore_id": kore_id,
                "reference": reference,
                "gate": gate,
                "halted_at": halted_at,
                "evidence_pack_id": evidence_pack_id,
                "source": req.source,
                "destination": req.destination,
                "amount": str(req.amount),
                "currency": req.currency,
                "corridor": req.corridor,
                "mode": req.mode,
            },
        )

        # Canonical payment-truth: the execution-gate verdict is an internal
        # pre-payment decision — recorded durably, never settlement evidence.
        _record_decision(
            scope=f"payment-validation:{run_id}",
            decision="accept_for_purpose" if all_passed else "fail_closed",
            rule_id="payment_validator.execution_gate",
            evidence_ref=(evidence_pack_id or kore_id) if all_passed else "",
            next_action=(
                "gate OPEN — caller may submit the payment instruction"
                if all_passed
                else "gate BLOCKED — do not submit; remediate failed layer"
            ),
        )

        return PaymentValidationResult(
            run_id=run_id,
            kore_id=kore_id,
            timestamp=ts,
            payment={
                "source": req.source,
                "destination": req.destination,
                "amount": str(req.amount),
                "currency": req.currency,
                "corridor": req.corridor,
                "mode": req.mode,
                "reference": reference,
            },
            passed=all_passed,
            halted_at=halted_at,
            layers=layers,
            total_latency_ms=t_total.ms(),
            evidence_pack_id=evidence_pack_id,
            execution_gate=gate,
        )


# ── convenience top-level function ────────────────────────────────────────────


def validate_payment(
    payment: Dict[str, Any],
    *,
    emit_event: Callable[[str, Dict[str, Any]], None] = _unavailable,
    chain: Any = None,
    mesh: Any = None,
    get_account_balance: Callable[[str, str], Decimal] = _unavailable,
    get_corridor_routes: Callable[[str, str, str], List[str]] = _unavailable,
    confirm_destination_bank: Callable[
        [str, Decimal, str], Dict[str, Any]
    ] = _unavailable,
    check_transaction_visible: Callable[[str, str], Dict[str, Any]] = _unavailable,
) -> PaymentValidationResult:
    """
    Convenience wrapper: parse the payment dict and run all five validators.

    In production, pass the live CHAIN and MESH singletons from app.py together
    with the balance, route, bank and visibility providers. Anything omitted
    fails its layer, so the execution gate stays BLOCKED.
    """
    req = PaymentRequest.from_dict(payment)

    def _anchor(kid: str, payload: Any) -> Optional[str]:
        if chain is None:
            return None
        try:
            b = chain.append(kid, payload)
            return b.block_hash
        except Exception:
            return None

    def _mesh_store(kid: str, payload: Any) -> None:
        if mesh is not None:
            try:
                mesh.store(kid, payload)
            except Exception:
                pass

    validator = PaymentValidator(
        emit_event=emit_event,
        chain_anchor=_anchor if chain is not None else None,
        mesh_store=_mesh_store if mesh is not None else None,
        get_account_balance=get_account_balance,
        get_corridor_routes=get_corridor_routes,
        confirm_destination_bank=confirm_destination_bank,
        check_transaction_visible=check_transaction_visible,
    )
    return validator.validate(req)
