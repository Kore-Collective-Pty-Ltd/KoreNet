"""Root Cause Analysis engine (capability #23) — PROPOSE-ONLY.

Consumes the structured error/event *signals* the KoreNet fabric already emits
(each carrying correlationId, severity, source, category, timestamp, message),
correlates them into incidents, and produces an explainable root-cause report:

  * clusters signals into incidents (primary key: correlationId; fallback:
    same source+category within a time window),
  * within an incident selects the probable ROOT CAUSE = earliest signal at the
    peak severity (a downstream HIGH that fired after an upstream CRITICAL is
    correctly ranked below the CRITICAL),
  * emits the temporal CAUSAL CHAIN (propagation order),
  * computes a deterministic, explainable CONFIDENCE in [0, 0.99] (never claims
    absolute certainty), and
  * maps the root-cause category to a PROPOSE-ONLY remediation runbook with the
    exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase a human must supply to
    runbook-executor.

Doctrine (shadow-mode-governance / AGENTS.md):
  * READ + ANALYZE + PROPOSE only. It NEVER executes, approves, or reverses any
    payment, settlement, or state change. `executed` is always False.
  * FAIL_CLOSED: invalid signal input raises RootCauseError; an unknown category
    maps to a generic diagnostic runbook (never silently dropped).
  * Deterministic: identical input -> identical report (stable ordering, tie-break
    by signal id), so it is fully testable and auditable.
"""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

SEVERITIES = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
_SEVERITY_RANK = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}

_DEFAULT_WINDOW_SECONDS = 300.0
_MAX_SIGNALS = 5000
_MAX_REPORTS = 200

# Category -> PROPOSE-ONLY gated remediation runbook. Every entry is executed
# only by runbook-executor after a human supplies the confirmation phrase and the
# PNR preflight (armed + kill-switch clear) passes. This table proposes; it never
# executes.
_REMEDIATION_RUNBOOKS: Dict[str, Dict[str, str]] = {
    "settlement": {
        "runbookId": "RB-SETTLEMENT-RETRY-001",
        "action": "Re-drive the stalled settlement leg through the state machine.",
    },
    "payment": {
        "runbookId": "RB-PAYMENT-RECON-001",
        "action": "Run payment reconciliation to converge ledger vs rail state.",
    },
    "infrastructure": {
        "runbookId": "RB-INFRA-ROLLOUT-RESTART-001",
        "action": "Restart / roll the affected workload to clear the fault.",
    },
    "network": {
        "runbookId": "RB-INFRA-ROLLOUT-RESTART-001",
        "action": "Restart / roll the affected workload to clear the fault.",
    },
    "vault": {
        "runbookId": "RB-VAULT-SECRET-REPROVISION-001",
        "action": "Re-provision the secret/identity material via Key Vault + Workload Identity.",
    },
    "auth": {
        "runbookId": "RB-VAULT-SECRET-REPROVISION-001",
        "action": "Re-provision the secret/identity material via Key Vault + Workload Identity.",
    },
    "compliance": {
        "runbookId": "RB-COMPLIANCE-REVIEW-001",
        "action": "Open a human compliance review of the flagged condition.",
    },
}
_DEFAULT_REMEDIATION = {
    "runbookId": "RB-INFRA-DIAGNOSE-001",
    "action": "Run guided diagnostics; category unknown so no targeted remediation is asserted.",
}


class RootCauseError(ValueError):
    """Raised on invalid signal input (fail-closed)."""


def _parse_ts(value: Any) -> float:
    """Parse an epoch float/int or ISO-8601 string into an epoch float.

    Fail-closed: a missing/unparseable timestamp raises (RCA is meaningless
    without temporal ordering).
    """
    if value is None:
        raise RootCauseError("signal.timestamp is required")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise RootCauseError("signal.timestamp is required")
        try:
            if text.endswith("Z"):
                text = text[:-1] + "+00:00"
            return datetime.fromisoformat(text).timestamp()
        except ValueError as exc:
            raise RootCauseError(
                f"signal.timestamp not ISO-8601 or epoch: {value!r}"
            ) from exc
    raise RootCauseError(
        f"signal.timestamp must be epoch or ISO-8601, got {type(value).__name__}"
    )


def _normalise_signal(raw: Any, index: int) -> Dict[str, Any]:
    if not isinstance(raw, dict):
        raise RootCauseError(f"signal[{index}] must be an object")
    severity = str(raw.get("severity", "")).upper()
    if severity not in SEVERITIES:
        raise RootCauseError(f"signal[{index}].severity must be one of {SEVERITIES}")
    sig_id = str(raw.get("id") or raw.get("signalId") or f"sig-{index}")
    ts = _parse_ts(raw.get("timestamp") or raw.get("ts"))
    source = str(raw.get("source") or "unknown").strip() or "unknown"
    category = str(raw.get("category") or "unknown").strip().lower() or "unknown"
    correlation_id = raw.get("correlationId") or raw.get("correlation_id")
    correlation_id = str(correlation_id).strip() if correlation_id else None
    message = str(raw.get("message") or raw.get("error") or "").strip()
    return {
        "id": sig_id,
        "timestamp": ts,
        "severity": severity,
        "source": source,
        "category": category,
        "correlationId": correlation_id,
        "message": message,
    }


class RootCauseAnalyzer:
    """Deterministic, thread-safe, propose-only root-cause analyzer."""

    def __init__(self, window_seconds: float = _DEFAULT_WINDOW_SECONDS) -> None:
        if window_seconds <= 0:
            raise RootCauseError("window_seconds must be > 0")
        self._window = float(window_seconds)
        self._lock = threading.RLock()
        self._reports: Dict[str, Dict[str, Any]] = {}
        self._order: List[str] = []

    # -- clustering ---------------------------------------------------------
    def _cluster(
        self, signals: List[Dict[str, Any]], window: float
    ) -> List[List[Dict[str, Any]]]:
        """Group signals into incidents. Primary key = correlationId. Signals
        without a correlationId are grouped with others sharing source+category
        whose timestamps fall within `window` of the growing cluster."""
        incidents: List[List[Dict[str, Any]]] = []
        by_corr: Dict[str, List[Dict[str, Any]]] = {}
        uncorrelated: List[Dict[str, Any]] = []
        for s in signals:
            if s["correlationId"]:
                by_corr.setdefault(s["correlationId"], []).append(s)
            else:
                uncorrelated.append(s)
        incidents.extend(by_corr.values())

        # time+source+category windowing for uncorrelated signals (stable order)
        uncorrelated.sort(
            key=lambda s: (s["source"], s["category"], s["timestamp"], s["id"])
        )
        current: List[Dict[str, Any]] = []
        for s in uncorrelated:
            if not current:
                current = [s]
                continue
            prev = current[-1]
            same_bucket = (
                s["source"] == prev["source"] and s["category"] == prev["category"]
            )
            within = (s["timestamp"] - prev["timestamp"]) <= window
            if same_bucket and within:
                current.append(s)
            else:
                incidents.append(current)
                current = [s]
        if current:
            incidents.append(current)
        return incidents

    # -- per-incident analysis ---------------------------------------------
    @staticmethod
    def _root_cause(incident: List[Dict[str, Any]]) -> Dict[str, Any]:
        # earliest signal at the peak severity (highest rank, then earliest ts,
        # then id for a deterministic tie-break).
        return sorted(
            incident,
            key=lambda s: (-_SEVERITY_RANK[s["severity"]], s["timestamp"], s["id"]),
        )[0]

    @staticmethod
    def _confidence(
        incident: List[Dict[str, Any]], root: Dict[str, Any], window: float
    ) -> float:
        score = 0.30
        # cohesion: a single correlationId binds the incident
        corr_ids = {s["correlationId"] for s in incident if s["correlationId"]}
        if len(corr_ids) == 1 and all(s["correlationId"] for s in incident):
            score += 0.25
        # single dominant source
        sources = [s["source"] for s in incident]
        dominant = max(set(sources), key=sources.count)
        if sources.count(dominant) / len(sources) >= 0.60:
            score += 0.20
        # peak severity strength
        peak = max(_SEVERITY_RANK[s["severity"]] for s in incident)
        score += 0.15 if peak == 4 else 0.10 if peak == 3 else 0.0
        # temporal tightness
        span = max(s["timestamp"] for s in incident) - min(
            s["timestamp"] for s in incident
        )
        if span <= window / 2:
            score += 0.10
        return round(min(score, 0.99), 3)

    @staticmethod
    def _remediation(category: str, correlation_id: str) -> Dict[str, Any]:
        entry = _REMEDIATION_RUNBOOKS.get(category, _DEFAULT_REMEDIATION)
        runbook_id = entry["runbookId"]
        return {
            "runbookId": runbook_id,
            "action": entry["action"],
            "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {runbook_id}",
            "executed": False,
            "note": (
                "PROPOSE-ONLY. A human must supply the confirmation phrase to "
                "runbook-executor; PNR preflight (armed + kill-switch clear) is "
                "enforced there. KoreNet Prime never executes."
            ),
            "correlationId": correlation_id,
        }

    def _analyze_incident(
        self, incident: List[Dict[str, Any]], window: float
    ) -> Dict[str, Any]:
        chain = sorted(incident, key=lambda s: (s["timestamp"], s["id"]))
        root = self._root_cause(incident)
        peak = max(incident, key=lambda s: _SEVERITY_RANK[s["severity"]])["severity"]
        sources = sorted({s["source"] for s in incident})
        corr = root["correlationId"] or (chain[0]["correlationId"] or "")
        return {
            "incidentCorrelationId": corr or None,
            "signalCount": len(incident),
            "severityPeak": peak,
            "affectedSources": sources,
            "rootCause": {
                "id": root["id"],
                "severity": root["severity"],
                "source": root["source"],
                "category": root["category"],
                "timestamp": root["timestamp"],
                "message": root["message"],
            },
            "causalChain": [
                {
                    "id": s["id"],
                    "severity": s["severity"],
                    "source": s["source"],
                    "category": s["category"],
                    "timestamp": s["timestamp"],
                }
                for s in chain
            ],
            "confidence": self._confidence(incident, root, window),
            "proposedRemediation": self._remediation(root["category"], corr),
        }

    # -- public API ---------------------------------------------------------
    def analyze(
        self,
        raw_signals: Any,
        window_seconds: Optional[float] = None,
        correlation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        if not isinstance(raw_signals, list):
            raise RootCauseError("signals must be a list")
        if len(raw_signals) > _MAX_SIGNALS:
            raise RootCauseError(f"too many signals (> {_MAX_SIGNALS})")
        window = float(window_seconds) if window_seconds else self._window
        if window <= 0:
            raise RootCauseError("window_seconds must be > 0")

        signals = [_normalise_signal(s, i) for i, s in enumerate(raw_signals)]
        report_id = f"rca-{uuid.uuid4().hex[:12]}"
        generated_at = datetime.now(timezone.utc).isoformat()

        if not signals:
            report = {
                "reportId": report_id,
                "generatedAt": generated_at,
                "correlationId": correlation_id,
                "windowSeconds": window,
                "signalCount": 0,
                "incidentCount": 0,
                "incidents": [],
                "executed": False,
            }
        else:
            incidents = self._cluster(signals, window)
            analyzed = [self._analyze_incident(inc, window) for inc in incidents]
            # most severe, then largest, then earliest root — deterministic order
            analyzed.sort(
                key=lambda a: (
                    -_SEVERITY_RANK[a["severityPeak"]],
                    -a["signalCount"],
                    a["rootCause"]["timestamp"],
                    a["rootCause"]["id"],
                )
            )
            report = {
                "reportId": report_id,
                "generatedAt": generated_at,
                "correlationId": correlation_id,
                "windowSeconds": window,
                "signalCount": len(signals),
                "incidentCount": len(analyzed),
                "incidents": analyzed,
                "executed": False,
            }

        with self._lock:
            self._reports[report_id] = report
            self._order.append(report_id)
            while len(self._order) > _MAX_REPORTS:
                evicted = self._order.pop(0)
                self._reports.pop(evicted, None)
        return report

    def get(self, report_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            return self._reports.get(report_id)

    @staticmethod
    def remediation_catalogue() -> Dict[str, Any]:
        """Read-only view of the category -> propose-only runbook mapping."""
        cat = {
            category: {
                "runbookId": entry["runbookId"],
                "action": entry["action"],
                "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {entry['runbookId']}",
            }
            for category, entry in _REMEDIATION_RUNBOOKS.items()
        }
        cat["_default"] = {
            "runbookId": _DEFAULT_REMEDIATION["runbookId"],
            "action": _DEFAULT_REMEDIATION["action"],
            "confirmationPhrase": f"CONFIRM RUNBOOK EXECUTION: {_DEFAULT_REMEDIATION['runbookId']}",
        }
        return {"categories": cat, "proposeOnly": True, "executed": False}
