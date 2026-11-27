"""
Q.U.E.S.T. Diagnostic System — Part 3: Real-Time Layer Validation

Doctrine:
    QUEST_DIAGNOSTIC_PART3 = validate every layer before any authoritative action.
    All six validators run in order; the first failure halts the sequence and
    emits a structured diagnostic event (NO_SILENT_FAILURES).

Layers validated:
    1. Liquidity       — chain balance == bank balance (no mismatch tolerated)
    2. Routing         — at least one active route per configured corridor
    3. BankVisibility  — beneficiary ledger visible across all banking layers
    4. ChainIndexing   — CHAIN head validates + mesh records are indexed
    5. EventEmission   — event sink accepts a probe (not a downstream receipt)
    6. SignalFreshness — timestamped evidence from all seven monitored surfaces

Each validator is fail-closed: on any exception it counts as a failure and the
diagnostic halts. The aggregate result carries correlation identifiers;
these are not evidence of chain anchoring or financial execution.

Pure standard library + koreid; optional korechain / vectormesh for live probes.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Dict, List, Optional, Tuple

if __package__:
    from . import koreid
else:
    import koreid

logger = logging.getLogger("KoreNet.QuestDiagnostics")


def _unavailable(*args):
    raise RuntimeError("Diagnostic provider is not configured")


__all__ = [
    "QuestDiagnosticResult",
    "LayerResult",
    "QuestDiagnostics",
    "run_diagnostics",
]

# ── result types ──────────────────────────────────────────────────────────────


@dataclass
class LayerResult:
    layer: str
    passed: bool
    message: str
    latency_ms: float
    detail: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "layer": self.layer,
            "passed": self.passed,
            "message": self.message,
            "latency_ms": round(self.latency_ms, 3),
            "detail": self.detail,
        }


@dataclass
class QuestDiagnosticResult:
    run_id: str
    kore_id: str
    timestamp: str
    passed: bool
    layers: List[LayerResult]
    halted_at: Optional[str]
    total_latency_ms: float
    summary: Dict[str, Any]
    causation_id: Optional[str] = None
    trigger: str = "manual"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "run_id": self.run_id,
            "correlationId": self.run_id,
            "causationId": self.causation_id or self.run_id,
            "trigger": self.trigger,
            "timestampUtc": self.timestamp,
            "kore_id": self.kore_id,
            "timestamp": self.timestamp,
            "passed": self.passed,
            "halted_at": self.halted_at,
            "total_latency_ms": round(self.total_latency_ms, 3),
            "layers": [l.to_dict() for l in self.layers],
            "summary": self.summary,
        }


# ── helper: safe timer ────────────────────────────────────────────────────────


class _Timer:
    def __init__(self) -> None:
        self._start = time.perf_counter()

    def elapsed_ms(self) -> float:
        return (time.perf_counter() - self._start) * 1000.0


# ── main diagnostic class ─────────────────────────────────────────────────────


class QuestDiagnostics:
    """
    Q.U.E.S.T. Part 3 — real-time layer validator.

    Pass injectable callables for each data-fetch concern so the validator
    can be tested offline. Missing providers fail closed.

    Parameters
    ----------
    get_chain_balance : callable(account) -> Decimal
    get_bank_balance  : callable(account) -> Decimal
    get_active_routes : callable(corridor) -> List[str]  (list of route ids)
    get_bank_layers   : callable(account) -> Dict[str, bool]  (layer -> visible)
    get_chain_head    : callable() -> Dict[str, Any]
    get_mesh_stats    : callable() -> Dict[str, int]
    emit_event        : callable(event_type, payload) -> None
    corridors         : list of corridor codes to probe for routing check
    account           : account identifier for liquidity + bank-visibility checks
    fail_fast         : if True (default), halt on first layer failure
    """

    def __init__(
        self,
        *,
        get_chain_balance: Callable[[str], Decimal] = _unavailable,
        get_bank_balance: Callable[[str], Decimal] = _unavailable,
        get_active_routes: Callable[[str], List[str]] = _unavailable,
        get_bank_layers: Callable[[str], Dict[str, bool]] = _unavailable,
        get_chain_head: Callable[[], Dict[str, Any]] = _unavailable,
        get_mesh_stats: Callable[[], Dict[str, int]] = _unavailable,
        emit_event: Callable[[str, Dict[str, Any]], None] = _unavailable,
        corridors: Optional[List[str]] = None,
        account: str = "DEFAULT_DIAGNOSTIC_ACCOUNT",
        fail_fast: bool = True,
        get_signal_snapshot: Callable[[], Dict[str, Any]] = _unavailable,
        notify_failure: Callable[[Dict[str, Any]], None] = _unavailable,
        max_signal_age_seconds: float = 120,
        now: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ) -> None:
        if not 0 < max_signal_age_seconds < float("inf"):
            raise ValueError("max_signal_age_seconds must be finite and positive")
        self._chain_bal = get_chain_balance
        self._bank_bal = get_bank_balance
        self._routes = get_active_routes
        self._bank_layers = get_bank_layers
        self._chain_head = get_chain_head
        self._mesh_stats = get_mesh_stats
        self._event_sink = emit_event
        self._notify_failure = notify_failure
        self._signal_snapshot = get_signal_snapshot
        self._max_signal_age = max_signal_age_seconds
        self._now = now
        self._correlation_id = str(uuid.uuid4())
        self._causation_id = None
        self._trigger = "manual"
        self._delivery_errors: List[str] = []
        self._corridors = corridors or ["ZA-ZA", "ZA-US", "ZA-EU"]
        self._account = account
        self._fail_fast = fail_fast

    def _emit(self, event_type: str, payload: Dict[str, Any]) -> bool:
        envelope = {
            **payload,
            "eventType": event_type,
            "correlationId": self._correlation_id,
            "causationId": self._causation_id or self._correlation_id,
            "trigger": self._trigger,
            "timestampUtc": self._now().isoformat(),
            "source": "quest.diagnostics",
            "messageId": hashlib.sha256(
                f"{self._correlation_id}:{event_type}".encode()
            ).hexdigest(),
        }
        try:
            self._event_sink(event_type, envelope)
            return True
        except Exception as exc:
            failure = {
                "eventType": "diagnostic.delivery.failed",
                "correlationId": self._correlation_id,
                "causationId": self._causation_id or self._correlation_id,
                "timestampUtc": self._now().isoformat(),
                "source": "quest.diagnostics",
                "severity": "HIGH",
                "failedEventType": event_type,
                "errorType": type(exc).__name__,
            }
            self._delivery_errors.append(event_type)
            logger.error(json.dumps(failure))
            return False

    def validate_signals(self) -> LayerResult:
        timer = _Timer()
        requirements = {
            "eventbus": "silent",
            "events": "missingCount",
            "liquidity": "stale",
            "chain": "stale",
            "banking": "unavailable",
            "reconciliation": "mismatchCount",
            "audit": "gapCount",
        }
        failures = []
        try:
            snapshot = self._signal_snapshot()
            now = self._now()
            if now.utcoffset() is None:
                raise ValueError("Diagnostic clock must be timezone aware")
            for name, field in requirements.items():
                signal = snapshot.get(name)
                if not isinstance(signal, dict):
                    failures.append(f"{name}: missing evidence")
                    continue
                try:
                    observed = datetime.fromisoformat(signal["observedAt"])
                    if observed.utcoffset() is None:
                        raise ValueError("Timestamp requires timezone")
                    age = (now - observed).total_seconds()
                    if not 0 <= age <= self._max_signal_age:
                        failures.append(f"{name}: stale or future evidence")
                    if (
                        not isinstance(signal.get("evidenceRef"), str)
                        or not signal["evidenceRef"].strip()
                    ):
                        failures.append(f"{name}: missing evidence reference")
                    value = signal.get(field)
                    valid = (
                        type(value) is int and value == 0
                        if field.endswith("Count")
                        else value is False
                    )
                    if not valid:
                        failures.append(f"{name}: {field} is not verified clear")
                except (ValueError, TypeError, KeyError):
                    failures.append(f"{name}: malformed evidence")
        except Exception as exc:
            failures.append(f"signal provider failed: {type(exc).__name__}")
        passed = not failures
        self._emit(
            "quest.diagnostic.signals",
            {"status": "PASS" if passed else "FAIL", "failures": failures},
        )
        return LayerResult(
            layer="SignalFreshness",
            passed=passed,
            message="All required signals verified" if passed else "; ".join(failures),
            latency_ms=timer.elapsed_ms(),
            detail={
                "failures": failures,
                "recommendedAction": (
                    "Refresh or repair the named evidence sources"
                    if failures
                    else "Continue monitoring"
                ),
            },
        )

    # ── 1. Liquidity ──────────────────────────────────────────────────────────

    def validate_liquidity(self) -> LayerResult:
        """
        Compare the chain-side balance against the bank-side balance for the
        diagnostic account. Any discrepancy is a hard failure — liquidity
        mismatches indicate ledger drift that must be resolved before any
        payment execution proceeds.
        """
        t = _Timer()
        try:
            balance_chain = self._chain_bal(self._account)
            balance_bank = self._bank_bal(self._account)

            if not all(
                isinstance(value, Decimal) and value.is_finite()
                for value in (balance_chain, balance_bank)
            ):
                raise ValueError("Balances must be finite Decimal values")

            if balance_chain != balance_bank:
                delta = abs(balance_chain - balance_bank)
                self._emit(
                    "liquidity.mismatch",
                    {
                        "account": self._account,
                        "balance_chain": str(balance_chain),
                        "balance_bank": str(balance_bank),
                        "delta": str(delta),
                    },
                )
                return LayerResult(
                    layer="Liquidity",
                    passed=False,
                    message=f"Liquidity mismatch: chain={balance_chain} bank={balance_bank} delta={delta}",
                    latency_ms=t.elapsed_ms(),
                    detail={
                        "chain": str(balance_chain),
                        "bank": str(balance_bank),
                        "delta": str(delta),
                    },
                )

            self._emit(
                "liquidity.validated",
                {
                    "account": self._account,
                    "balance": str(balance_chain),
                },
            )
            return LayerResult(
                layer="Liquidity",
                passed=True,
                message=f"Liquidity balanced: {balance_chain}",
                latency_ms=t.elapsed_ms(),
                detail={"balance": str(balance_chain)},
            )
        except Exception as exc:
            self._emit("liquidity.error", {"account": self._account, "error": str(exc)})
            return LayerResult(
                layer="Liquidity",
                passed=False,
                message=f"Liquidity probe failed: {exc}",
                latency_ms=t.elapsed_ms(),
            )

    # ── 2. Routing ────────────────────────────────────────────────────────────

    def validate_routing(self) -> LayerResult:
        """
        For each configured corridor, assert that at least one active route
        exists. An empty route-set on any corridor means payments on that rail
        would silently fail-open and must be blocked.
        """
        t = _Timer()
        dead: List[str] = []
        route_map: Dict[str, int] = {}
        try:
            for corridor in self._corridors:
                routes = self._routes(corridor)
                route_map[corridor] = len(routes)
                if not routes:
                    dead.append(corridor)

            if dead:
                self._emit("routing.corridors_dead", {"corridors": dead})
                return LayerResult(
                    layer="Routing",
                    passed=False,
                    message=f"Dead corridors (no active route): {dead}",
                    latency_ms=t.elapsed_ms(),
                    detail={"dead": dead, "routes": route_map},
                )

            self._emit("routing.validated", {"corridors": route_map})
            return LayerResult(
                layer="Routing",
                passed=True,
                message=f"All {len(self._corridors)} corridors have active routes",
                latency_ms=t.elapsed_ms(),
                detail={"routes": route_map},
            )
        except Exception as exc:
            self._emit("routing.error", {"error": str(exc)})
            return LayerResult(
                layer="Routing",
                passed=False,
                message=f"Routing probe failed: {exc}",
                latency_ms=t.elapsed_ms(),
            )

    # ── 3. Banking Visibility ─────────────────────────────────────────────────

    def validate_banking_visibility(self) -> LayerResult:
        """
        Check all five banking visibility layers (L1 core → L5 portal) for the
        diagnostic account. A hidden layer means that bank officers cannot trace
        the funds — a blocking compliance failure.
        """
        t = _Timer()
        REQUIRED_LAYERS = {"l1_core", "l2_gl", "l3_nostro", "l4_swift", "l5_portal"}
        try:
            layers = self._bank_layers(self._account)
            invisible = [k for k in REQUIRED_LAYERS if layers.get(k) is not True]
            extra_ok = {k: v for k, v in layers.items() if k not in REQUIRED_LAYERS}

            if invisible:
                self._emit(
                    "banking.visibility_gap",
                    {
                        "account": self._account,
                        "invisible_layers": invisible,
                    },
                )
                return LayerResult(
                    layer="BankingVisibility",
                    passed=False,
                    message=f"Invisible layers: {invisible}",
                    latency_ms=t.elapsed_ms(),
                    detail={"layers": layers, "invisible": invisible},
                )

            self._emit(
                "banking.visibility_confirmed",
                {
                    "account": self._account,
                    "layers_visible": len(REQUIRED_LAYERS),
                },
            )
            return LayerResult(
                layer="BankingVisibility",
                passed=True,
                message=f"All {len(REQUIRED_LAYERS)} banking layers visible",
                latency_ms=t.elapsed_ms(),
                detail={"layers": layers},
            )
        except Exception as exc:
            self._emit(
                "banking.visibility_error",
                {"account": self._account, "error": str(exc)},
            )
            return LayerResult(
                layer="BankingVisibility",
                passed=False,
                message=f"Banking visibility probe failed: {exc}",
                latency_ms=t.elapsed_ms(),
            )

    # ── 4. Chain Indexing ─────────────────────────────────────────────────────

    def validate_chain_indexing(self) -> LayerResult:
        """
        Probe the KoreChain head for structural validity and confirm that the
        VectorMesh index contains at least one verified record — meaning doctrine
        events are being persisted and indexed.
        """
        t = _Timer()
        try:
            head = self._chain_head()
            mesh = self._mesh_stats()

            chain_ok = (
                head.get("valid") is True
                and type(head.get("index")) is int
                and head["index"] >= 0
            )
            mesh_ok = (
                type(mesh.get("verified")) is int
                and type(mesh.get("total")) is int
                and 0 < mesh["verified"] <= mesh["total"]
            )

            issues: List[str] = []
            if not chain_ok:
                issues.append(f"chain head invalid: {head}")
            if mesh.get("total", 0) == 0:
                issues.append("mesh index empty — no records indexed")
            elif not mesh_ok:
                issues.append("mesh verified count missing, invalid or zero")

            if issues:
                self._emit("chain.indexing_error", {"issues": issues})
                return LayerResult(
                    layer="ChainIndexing",
                    passed=False,
                    message="; ".join(issues),
                    latency_ms=t.elapsed_ms(),
                    detail={"chain_head": head, "mesh": mesh},
                )

            self._emit(
                "chain.indexing_validated",
                {
                    "chain_index": head.get("index"),
                    "mesh_verified": mesh.get("verified"),
                    "mesh_total": mesh.get("total"),
                },
            )
            return LayerResult(
                layer="ChainIndexing",
                passed=True,
                message=(
                    f"Chain head #{head.get('index')} valid; "
                    f"mesh {mesh.get('verified')}/{mesh.get('total')} verified"
                ),
                latency_ms=t.elapsed_ms(),
                detail={"chain_head": head, "mesh": mesh},
            )
        except Exception as exc:
            self._emit("chain.indexing_probe_failed", {"error": str(exc)})
            return LayerResult(
                layer="ChainIndexing",
                passed=False,
                message=f"Chain indexing probe failed: {exc}",
                latency_ms=t.elapsed_ms(),
            )

    # ── 5. Event Emission ─────────────────────────────────────────────────────

    def validate_event_emission(self) -> LayerResult:
        """
        Emit a tagged probe event and verify the emission path did not raise.
        This confirms the event sink (stdout + optional Service Bus) is wired
        and the NO_EVENT_NO_ACTION doctrine constraint is honoured at runtime.
        """
        t = _Timer()
        nonce = uuid.uuid4().hex[:12]
        probe_type = "quest.diagnostic.probe"
        try:
            delivered = self._emit(
                probe_type,
                {
                    "nonce": nonce,
                    "layer": "EventEmission",
                    "ts": datetime.now(timezone.utc).isoformat(),
                },
            )
            return LayerResult(
                layer="EventEmission",
                passed=delivered,
                message=(
                    "Event sink accepted probe; downstream receipt not verified"
                    if delivered
                    else "Event delivery failed"
                ),
                latency_ms=t.elapsed_ms(),
                detail={"probe_nonce": nonce, "event_type": probe_type},
            )
        except Exception as exc:
            return LayerResult(
                layer="EventEmission",
                passed=False,
                message=f"Event emission failed: {exc}",
                latency_ms=t.elapsed_ms(),
                detail={"probe_nonce": nonce, "error": str(exc)},
            )

    # ── orchestrator ──────────────────────────────────────────────────────────

    def _publish_failure(self, alert: Dict[str, Any]) -> None:
        logger.error(json.dumps(alert))
        self._emit("diagnostic.failure", alert)
        try:
            self._notify_failure(alert)
        except Exception as exc:
            alert["summary"]["alertDeliveryFailure"] = type(exc).__name__
            logger.error(
                json.dumps(
                    {
                        **alert,
                        "eventType": "diagnostic.alert.failed",
                        "errorType": type(exc).__name__,
                    }
                )
            )
            self._emit("diagnostic.alert.failed", {"errorType": type(exc).__name__})

    def report_failure(
        self,
        *,
        error_type: str,
        trigger: str,
        elapsed_ms: float,
        causation_id: Optional[str] = None,
    ) -> QuestDiagnosticResult:
        self._correlation_id = str(uuid.uuid4())
        self._causation_id = causation_id
        self._trigger = trigger
        self._delivery_errors = []
        timestamp = datetime.now(timezone.utc).isoformat()
        summary = {
            "status": "FAIL",
            "errorType": error_type,
            "recommendedAction": "Repair the diagnostic runner before relying on readiness",
        }
        self._publish_failure(
            {
                "status": "FAIL",
                "eventType": "diagnostic.failure",
                "correlationId": self._correlation_id,
                "causationId": causation_id or self._correlation_id,
                "timestampUtc": timestamp,
                "source": "quest.diagnostics",
                "severity": "HIGH",
                "trigger": trigger,
                "summary": summary,
            }
        )
        summary["deliveryFailures"] = list(self._delivery_errors)
        return QuestDiagnosticResult(
            run_id=self._correlation_id,
            kore_id="",
            timestamp=timestamp,
            passed=False,
            layers=[],
            halted_at="DiagnosticRunner",
            total_latency_ms=elapsed_ms,
            summary=summary,
            causation_id=causation_id,
            trigger=trigger,
        )

    def run(
        self, *, trigger: str = "manual", causation_id: Optional[str] = None
    ) -> QuestDiagnosticResult:
        """
        Execute all six validators in doctrine order. On fail_fast=True (default)
        halts after the first failure, emits a top-level diagnostic event, and
        returns the partial result with halted_at set.

        Returns a QuestDiagnosticResult with a diagnostic identifier for traceability.
        """
        run_id = str(uuid.uuid4())
        self._correlation_id = run_id
        self._causation_id = causation_id
        self._trigger = trigger
        self._delivery_errors = []
        t_total = _Timer()
        ts = datetime.now(timezone.utc).isoformat()

        validators = [
            self.validate_liquidity,
            self.validate_routing,
            self.validate_banking_visibility,
            self.validate_chain_indexing,
            self.validate_event_emission,
            self.validate_signals,
        ]

        results: List[LayerResult] = []
        halted_at: Optional[str] = None
        all_passed: bool = True

        for fn in validators:
            lr = fn()
            results.append(lr)
            if not lr.passed:
                all_passed = False
                halted_at = lr.layer
                if self._fail_fast:
                    break

        total_ms = t_total.elapsed_ms()

        # Mint a KoreID so this diagnostic run is immutable + chain-anchored.
        payload = {
            "run_id": run_id,
            "passed": all_passed,
            "layers": [r.layer for r in results],
            "ts": ts,
        }
        try:
            kore_id = koreid.mint("DIAG", "QUEST3", payload)
        except Exception:
            kore_id = f"DIAG-{run_id[:8].upper()}"

        summary = {
            "total_layers_checked": len(results),
            "passed_layers": sum(1 for r in results if r.passed),
            "failed_layers": sum(1 for r in results if not r.passed),
            "layers": {r.layer: ("PASS" if r.passed else "FAIL") for r in results},
        }

        all_passed = all_passed and not self._delivery_errors
        delivered = self._emit(
            "quest.diagnostic.completed" if all_passed else "quest.diagnostic.failed",
            {
                "run_id": run_id,
                "kore_id": kore_id,
                "passed": all_passed,
                "halted_at": halted_at,
                "summary": summary,
            },
        )

        if not delivered:
            all_passed = False
        summary["deliveryFailures"] = list(self._delivery_errors)
        summary["status"] = "PASS" if all_passed else "FAIL"
        summary["recommendedAction"] = (
            "Continue monitoring"
            if all_passed
            else "Repair failed checks and restore audit delivery before relying on readiness"
        )
        if not all_passed:
            alert = {
                "status": "FAIL",
                "eventType": "diagnostic.failure",
                "correlationId": run_id,
                "causationId": causation_id or run_id,
                "timestampUtc": ts,
                "source": "quest.diagnostics",
                "severity": "HIGH",
                "trigger": trigger,
                "summary": summary,
            }
            self._publish_failure(alert)
        summary["deliveryFailures"] = list(self._delivery_errors)

        return QuestDiagnosticResult(
            run_id=run_id,
            kore_id=kore_id,
            timestamp=ts,
            passed=all_passed,
            layers=results,
            halted_at=halted_at,
            total_latency_ms=total_ms,
            summary=summary,
            causation_id=causation_id,
            trigger=trigger,
        )


# ── convenience top-level function ───────────────────────────────────────────


def run_diagnostics(
    *,
    emit_event: Callable[[str, Dict[str, Any]], None] = _unavailable,
    chain: Any = None,  # korechain.KoreChain instance
    mesh: Any = None,  # vectormesh.VectorMesh instance
    corridors: Optional[List[str]] = None,
    account: str = "QUEST_DIAGNOSTIC",
    fail_fast: bool = True,
    get_chain_balance: Callable[[str], Decimal] = _unavailable,
    get_bank_balance: Callable[[str], Decimal] = _unavailable,
    get_active_routes: Callable[[str], List[str]] = _unavailable,
    get_bank_layers: Callable[[str], Dict[str, bool]] = _unavailable,
    get_signal_snapshot: Callable[[], Dict[str, Any]] = _unavailable,
    notify_failure: Callable[[Dict[str, Any]], None] = _unavailable,
) -> QuestDiagnosticResult:
    """
    Convenience wrapper that wires live chain/mesh instances when provided.

    In production, pass the singleton CHAIN and MESH from app.py.
    Missing providers produce failed diagnostics, never inferred readiness.
    """

    def _chain_head() -> Dict[str, Any]:
        if chain is None:
            return {"index": -1, "valid": False}
        try:
            b = chain.head()
            return {
                "index": b.index,
                "block_hash": b.block_hash,
                "valid": chain.validate(),
            }
        except Exception as exc:
            return {"index": -1, "valid": False, "error": str(exc)}

    def _mesh_stats() -> Dict[str, int]:
        if mesh is None:
            return {"verified": 0, "total": 0}
        try:
            s = mesh.stats()
            return {
                "verified": s.get("verified", 0),
                "quarantined": s.get("quarantined", 0),
                "total": s.get("total", 0),
            }
        except Exception as exc:
            return {"verified": 0, "total": 0, "error": str(exc)}

    diag = QuestDiagnostics(
        emit_event=emit_event,
        get_chain_head=_chain_head,
        get_mesh_stats=_mesh_stats,
        corridors=corridors,
        account=account,
        fail_fast=fail_fast,
        get_chain_balance=get_chain_balance,
        get_bank_balance=get_bank_balance,
        get_active_routes=get_active_routes,
        get_bank_layers=get_bank_layers,
        get_signal_snapshot=get_signal_snapshot,
        notify_failure=notify_failure,
    )
    return diag.run()


# ── verified-balance providers (read-only sql-mcp) ────────────────────────────

_VERIFIED_BALANCE_ACCOUNT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def verified_balance_providers(
    reader: Any, *, sentinel_account: str = "QUEST_DIAGNOSTIC"
) -> Tuple[Callable[[str], Decimal], Callable[[str], Decimal]]:
    """Build Liquidity-layer balance probes from a read-only sql-mcp reader.

    Both probes read ``exchange.verified_balances`` — the estate's chain-vs-bank
    verification table. ``internal_ledger_balance`` is the chain side and
    ``external_verified_balance`` the bank side. The sentinel account aggregates
    across all custody accounts; any other account is scoped to
    ``custody_account_id``. An unconfigured reader, an invalid account, or an
    account with no verified rows raises — the Liquidity layer then reports a
    probe failure and fails closed rather than inferring readiness.
    """

    def _balance(account: str, column: str) -> Decimal:
        if column not in ("internal_ledger_balance", "external_verified_balance"):
            raise ValueError(f"unexpected balance column {column!r}")
        if not getattr(reader, "configured", False):
            raise RuntimeError("SQL_MCP_URL not configured")
        acct = (account or "").strip()
        scoped = bool(acct) and acct != sentinel_account
        if scoped and not _VERIFIED_BALANCE_ACCOUNT_RE.match(acct):
            raise ValueError(f"invalid diagnostic account {acct!r}")
        where = f"custody_account_id = '{acct}'" if scoped else "1 = 1"
        sql = (
            f"SELECT COUNT(*) AS n, COALESCE(SUM({column}), 0) AS bal "
            f"FROM exchange.verified_balances WHERE {where}"
        )
        res = reader.query(sql, max_rows=1)
        rows = res.get("rows") if isinstance(res, dict) else res
        if not rows or int(rows[0].get("n") or 0) == 0:
            raise RuntimeError(
                f"no verified balances for account {acct or '<all>'!r}"
            )
        return Decimal(str(rows[0].get("bal") or 0))

    return (
        lambda account: _balance(account, "internal_ledger_balance"),
        lambda account: _balance(account, "external_verified_balance"),
    )
