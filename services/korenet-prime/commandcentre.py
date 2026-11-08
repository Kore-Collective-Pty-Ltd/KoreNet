"""Inspector Gadget Command Centre (foundation capability #4).

A read-only operational aggregation surface: it ingests observability *signals*
(agent heartbeats, threat alerts, compliance results, risk items) and rolls them
up into fleet-health, threat, compliance and risk centres plus a single overall
posture (GREEN / AMBER / RED). It NEVER mutates financial or settlement state —
it only records and summarises observability data (the `gadget.korenet.cloud`
mission-control UI renders these rollups).

Doctrine: fail-closed on unknown enum values; thread-safe; heartbeats age out via
a staleness threshold so a silent agent surfaces as ``stale`` (Q.U.E.S.T.-style
silence detection) rather than being assumed healthy.
"""

from __future__ import annotations

import threading
import time
from typing import Any, Dict, List, Optional

# "unknown" = registered but never self-reported (e.g. startup-seeded roster
# entries). A seed must not claim "healthy" — only a live heartbeat may.
HEARTBEAT_STATUSES = ("healthy", "degraded", "down", "unknown")
SEVERITIES = ("LOW", "MEDIUM", "HIGH", "CRITICAL")
COMPLIANCE_STATUSES = ("PASS", "WARN", "FAIL")
RISK_LEVELS = ("LOW", "MEDIUM", "HIGH", "CRITICAL")

_DEFAULT_STALE_SECONDS = 90


class CommandCentreError(ValueError):
    """Raised on invalid signal input (fail-closed)."""


def _now() -> float:
    return time.time()


class CommandCentre:
    def __init__(self, stale_seconds: int = _DEFAULT_STALE_SECONDS) -> None:
        self._lock = threading.RLock()
        self._stale = stale_seconds
        # agent_id -> {"status": str, "ts": float}
        self._heartbeats: Dict[str, Dict[str, Any]] = {}
        # id -> {"severity","source","summary","ts"}
        self._alerts: Dict[str, Dict[str, Any]] = {}
        # check_id -> {"status","framework","ts"}
        self._compliance: Dict[str, Dict[str, Any]] = {}
        # id -> {"level","category","summary","ts"}
        self._risks: Dict[str, Dict[str, Any]] = {}

    # -- ingestion (observability writes only; never financial) --------------
    def record_heartbeat(self, agent_id: str, status: str,
                         ts: Optional[float] = None) -> None:
        if not agent_id:
            raise CommandCentreError("agentId is required")
        if status not in HEARTBEAT_STATUSES:
            raise CommandCentreError(f"status must be one of {HEARTBEAT_STATUSES}")
        with self._lock:
            self._heartbeats[agent_id] = {"status": status, "ts": ts or _now()}

    def seed_heartbeat(self, agent_id: str) -> bool:
        """Record an 'unknown' marker only if the agent has never reported."""
        if not agent_id:
            raise CommandCentreError("agentId is required")
        with self._lock:
            if agent_id in self._heartbeats:
                return False
            self._heartbeats[agent_id] = {"status": "unknown", "ts": _now()}
            return True

    def record_alert(self, alert_id: str, severity: str, source: str,
                     summary: str) -> None:
        if not alert_id:
            raise CommandCentreError("alertId is required")
        if severity not in SEVERITIES:
            raise CommandCentreError(f"severity must be one of {SEVERITIES}")
        with self._lock:
            self._alerts[alert_id] = {
                "severity": severity,
                "source": source,
                "summary": summary,
                "ts": _now(),
            }

    def clear_alert(self, alert_id: str) -> bool:
        with self._lock:
            return self._alerts.pop(alert_id, None) is not None

    def record_compliance(self, check_id: str, status: str, framework: str) -> None:
        if not check_id:
            raise CommandCentreError("checkId is required")
        if status not in COMPLIANCE_STATUSES:
            raise CommandCentreError(f"status must be one of {COMPLIANCE_STATUSES}")
        with self._lock:
            self._compliance[check_id] = {
                "status": status,
                "framework": framework,
                "ts": _now(),
            }

    def record_risk(self, risk_id: str, level: str, category: str,
                    summary: str) -> None:
        if not risk_id:
            raise CommandCentreError("riskId is required")
        if level not in RISK_LEVELS:
            raise CommandCentreError(f"level must be one of {RISK_LEVELS}")
        with self._lock:
            self._risks[risk_id] = {
                "level": level,
                "category": category,
                "summary": summary,
                "ts": _now(),
            }

    # -- rollups (read-only) -------------------------------------------------
    def _effective_status(self, rec: Dict[str, Any]) -> str:
        if rec["status"] != "down" and (_now() - rec["ts"]) > self._stale:
            return "stale"
        return rec["status"]

    def fleet_health(self) -> Dict[str, Any]:
        with self._lock:
            counts = {s: 0 for s in (*HEARTBEAT_STATUSES, "stale")}
            agents: List[Dict[str, Any]] = []
            for agent_id, rec in self._heartbeats.items():
                eff = self._effective_status(rec)
                counts[eff] += 1
                agents.append({"agentId": agent_id, "status": eff})
            total = len(self._heartbeats)
            healthy_ratio = counts["healthy"] / total if total else 1.0
            return {
                "total": total,
                "counts": counts,
                "healthyRatio": round(healthy_ratio, 3),
                "agents": sorted(agents, key=lambda a: a["agentId"]),
            }

    def threat_centre(self) -> Dict[str, Any]:
        with self._lock:
            by_sev = {s: 0 for s in SEVERITIES}
            for rec in self._alerts.values():
                by_sev[rec["severity"]] += 1
            return {
                "active": len(self._alerts),
                "bySeverity": by_sev,
                "alerts": [
                    {"alertId": k, **v} for k, v in sorted(self._alerts.items())
                ],
            }

    def compliance_centre(self) -> Dict[str, Any]:
        with self._lock:
            by_status = {s: 0 for s in COMPLIANCE_STATUSES}
            for rec in self._compliance.values():
                by_status[rec["status"]] += 1
            return {
                "total": len(self._compliance),
                "byStatus": by_status,
                "failing": [
                    {"checkId": k, **v}
                    for k, v in sorted(self._compliance.items())
                    if v["status"] == "FAIL"
                ],
            }

    def risk_centre(self) -> Dict[str, Any]:
        with self._lock:
            by_level = {lvl: 0 for lvl in RISK_LEVELS}
            for rec in self._risks.values():
                by_level[rec["level"]] += 1
            return {
                "total": len(self._risks),
                "byLevel": by_level,
                "risks": [{"riskId": k, **v} for k, v in sorted(self._risks.items())],
            }

    def overview(self) -> Dict[str, Any]:
        fleet = self.fleet_health()
        threats = self.threat_centre()
        compliance = self.compliance_centre()
        risk = self.risk_centre()

        red = (
            threats["bySeverity"]["CRITICAL"] > 0
            or compliance["byStatus"]["FAIL"] > 0
            or risk["byLevel"]["CRITICAL"] > 0
            or fleet["counts"]["down"] > 0
        )
        amber = (
            threats["bySeverity"]["HIGH"] > 0
            or risk["byLevel"]["HIGH"] > 0
            or fleet["counts"]["degraded"] > 0
            or fleet["counts"]["stale"] > 0
            or compliance["byStatus"]["WARN"] > 0
        )
        posture = "RED" if red else ("AMBER" if amber else "GREEN")
        return {
            "posture": posture,
            "fleet": fleet,
            "threats": threats,
            "compliance": compliance,
            "risk": risk,
        }
