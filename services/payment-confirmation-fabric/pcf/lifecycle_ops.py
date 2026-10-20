"""Operational schedulers + governance engines — E16-E21 remediation.

* §5/E16  ClockIntegrityMonitor — source/observed/ingested times, offset,
          WARNING/CRITICAL thresholds.
* §6/E17  BankCapabilityAttestationScheduler — periodic revalidation of
          auth/scope/certificate/capability/agent-version; never trusts
          onboarding-time success indefinitely.
* §7-8/E18 DeploymentChangeCorrelationEngine + DeploymentEvent — "did a
          deployment or config change precede this anomaly?"
* §9-10/E19 EvidenceRetentionExecutor — config-driven lifecycle
          ACTIVE→ARCHIVE→EXPIRED→ELIGIBLE_FOR_DELETION, LEGAL_HOLD wins,
          every action audited, dry-run first.
* §11-13/E21 contract builder + BankOnboardingGapPackage — populate
          BankIntegrationContract only from real configured data; unknowns
          stay UNKNOWN, grouped into an actionable gap package.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

import yaml

from .authority import BankIntegrationContract, _canon, _now

DEFAULT_RETENTION_CONFIG = os.environ.get(
    "PCF_RETENTION_CONFIG", "config/omegafinal/evidence-retention.v1.yaml"
)


# ---------------------------------------------------------------------------
# E16 ClockIntegrityMonitor
# ---------------------------------------------------------------------------

WARN_OFFSET_SECONDS = 5
CRITICAL_OFFSET_SECONDS = 30


class ClockIntegrityMonitor:
    """§5 — monitor clock integrity across agents, nodes, consumers and
    reconciliation services. Records source/observed/ingested timestamps."""

    def __init__(
        self,
        warn_seconds: int = WARN_OFFSET_SECONDS,
        critical_seconds: int = CRITICAL_OFFSET_SECONDS,
        alerter: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> None:
        self.warn_seconds = warn_seconds
        self.critical_seconds = critical_seconds
        self._alerter = alerter or (lambda a: None)
        self._measurements: List[Dict[str, Any]] = []
        self._alerts: List[Dict[str, Any]] = []

    def observe(self, *, source: str, source_time: str,
                ingested_time: Optional[str] = None) -> Dict[str, Any]:
        observed = datetime.now(timezone.utc)
        try:
            t = datetime.fromisoformat(str(source_time).replace("Z", "+00:00"))
            if t.tzinfo is None:
                t = t.replace(tzinfo=timezone.utc)
        except (ValueError, AttributeError):
            alert = {
                "alert": "KRPT_CLOCK_INTEGRITY_CRITICAL",
                "source": source,
                "reason": "unparseable source timestamp",
                "at": _now(),
            }
            self._alerts.append(alert)
            self._alerter(alert)
            return {"source": source, "clockOffset": None, "alert": alert["alert"]}
        offset = (observed - t).total_seconds()
        rec = {
            "source": source,
            "sourceTime": str(source_time),
            "observedTime": observed.isoformat(),
            "ingestedTime": ingested_time or observed.isoformat(),
            "clockOffset": offset,
            "driftThreshold": self.warn_seconds,
        }
        self._measurements.append(rec)
        if abs(offset) > self.critical_seconds:
            alert = {**rec, "alert": "KRPT_CLOCK_INTEGRITY_CRITICAL"}
        elif abs(offset) > self.warn_seconds:
            alert = {**rec, "alert": "KRPT_CLOCK_INTEGRITY_WARNING"}
        else:
            return rec
        self._alerts.append(alert)
        self._alerter(alert)
        return rec

    def alerts(self) -> List[Dict[str, Any]]:
        return list(self._alerts)

    def health(self) -> Dict[str, Any]:
        return {
            "sourcesMeasured": len({m["source"] for m in self._measurements}),
            "alerts": len(self._alerts),
            "critical": sum(1 for a in self._alerts if a["alert"].endswith("CRITICAL")),
        }


# ---------------------------------------------------------------------------
# E17 BankCapabilityAttestationScheduler
# ---------------------------------------------------------------------------


@dataclass
class AttestationRecord:
    bank: str
    last_successful_auth: Optional[str] = None
    last_successful_query: Optional[str] = None
    last_successful_evidence: Optional[str] = None
    current_scope: Optional[str] = None
    current_certificate: Optional[str] = None
    current_network_path: Optional[str] = None
    current_capability: Optional[str] = None
    bank_agent_version: Optional[str] = None
    attested_at: str = ""


class BankCapabilityAttestationScheduler:
    """§6 — periodic revalidation. ``run_due`` executes the attestation
    probe against every profile whose attestation is stale; results update
    the profile (and can downgrade capabilities — history does not grant
    continued access)."""

    def __init__(self, *, interval_seconds: int = 3600,
                 probe: Optional[Callable[[Any], AttestationRecord]] = None) -> None:
        self.interval_seconds = interval_seconds
        self._probe = probe  # None → real probe unwired; record stays UNKNOWN
        self._last_run: Dict[str, datetime] = {}
        self._records: Dict[str, AttestationRecord] = {}

    def due(self, bank: str, now: Optional[datetime] = None) -> bool:
        now = now or datetime.now(timezone.utc)
        last = self._last_run.get(bank)
        return last is None or (now - last).total_seconds() >= self.interval_seconds

    def run_due(self, profiles: Sequence[Any],
                now: Optional[datetime] = None) -> List[Dict[str, Any]]:
        now = now or datetime.now(timezone.utc)
        results = []
        for p in profiles:
            if not self.due(p.bank, now):
                continue
            rec = self._probe(p) if self._probe else config_attestation_probe(p)
            rec.attested_at = now.isoformat()
            if rec.current_capability:
                reported = (
                    json.loads(rec.current_capability)
                    if isinstance(rec.current_capability, str)
                    else dict(rec.current_capability)
                )
                if reported != dict(p.capabilities or {}):
                    # capability change detected — update via setattr on the
                    # frozen profile so downstream classification sees it
                    object.__setattr__(p, "capabilities", reported)
            self._records[p.bank] = rec
            self._last_run[p.bank] = now
            results.append({
                "bank": p.bank,
                "attestedAt": rec.attested_at,
                "probe": "executed" if self._probe else "CONFIG_DERIVED",
                "lastSuccessfulEvidence": rec.last_successful_evidence,
            })
        return results

    def record(self, bank: str) -> Optional[AttestationRecord]:
        return self._records.get(bank)


def config_attestation_probe(profile: Any) -> AttestationRecord:
    """D3 remediation — default probe deriving attestation facts from the
    configured profile. Honest: it reports what configuration proves, not
    live connectivity — `lastSuccessfulAuth/Query/Evidence` stay None until
    a live probe records a real success (§134 never infers access)."""
    return AttestationRecord(
        bank=profile.bank,
        last_successful_auth=None,       # never fabricated
        last_successful_query=None,
        last_successful_evidence=None,
        current_scope="CONFIGURED" if profile.authentication_method else None,
        current_certificate=profile.expiry,  # cert/credential expiry from config
        current_network_path=profile.network_path,
        current_capability=json.dumps(dict(profile.capabilities or {})),
        bank_agent_version=None,          # live version requires agent heartbeat
    )


# ---------------------------------------------------------------------------
# E18 DeploymentChangeCorrelationEngine + DeploymentEvent
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DeploymentEvent:
    """§8 — every deployment is a recorded, correlatable event."""
    deployment_id: str
    environment: str
    region: str
    component: str
    version: str
    commit: str = ""
    container_digest: str = ""
    helm_release: str = ""
    configuration_hash: str = ""
    started_at: str = ""
    completed_at: str = ""
    result: str = "UNKNOWN"
    trace_id: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {
            "deploymentId": self.deployment_id,
            "environment": self.environment,
            "region": self.region,
            "component": self.component,
            "version": self.version,
            "commit": self.commit,
            "containerDigest": self.container_digest,
            "helmRelease": self.helm_release,
            "configurationHash": self.configuration_hash,
            "startedAt": self.started_at,
            "completedAt": self.completed_at,
            "result": self.result,
            "traceId": self.trace_id,
        }


class DeploymentChangeCorrelationEngine:
    """§7 — correlate operational anomalies against recent changes:
    deployments, config, credentials, certificates, bank profiles, routes,
    schemas, infrastructure."""

    CORRELATION_WINDOW_SECONDS = 3600

    def __init__(self) -> None:
        self._events: List[DeploymentEvent] = []
        self._changes: List[Dict[str, Any]] = []  # non-deploy change records

    def record_deployment(self, event: DeploymentEvent) -> Dict[str, Any]:
        self._events.append(event)
        return event.as_dict()

    def record_change(self, *, kind: str, component: str,
                      changed_at: str, detail: str = "") -> Dict[str, Any]:
        rec = {"kind": kind, "component": component,
               "changedAt": changed_at, "detail": detail}
        self._changes.append(rec)
        return rec

    def correlate(self, *, component: str, anomaly_at: str) -> Dict[str, Any]:
        """§7 — DID_A_DEPLOYMENT_OR_CONFIGURATION_CHANGE_PRECEDE_THIS?"""
        try:
            at = datetime.fromisoformat(str(anomaly_at).replace("Z", "+00:00"))
            if at.tzinfo is None:
                at = at.replace(tzinfo=timezone.utc)
        except ValueError:
            return {"answer": "UNKNOWN", "reason": "unparseable anomaly time"}
        window_start = at - timedelta(seconds=self.CORRELATION_WINDOW_SECONDS)
        deploys = [
            e.as_dict() for e in self._events
            if (e.component in ("*", component) or component in e.component)
            and e.started_at
            and window_start <= _parse(e.started_at) <= at
        ]
        changes = [
            c for c in self._changes
            if c["component"] in ("*", component)
            and window_start <= _parse(c["changedAt"]) <= at
        ]
        return {
            "question": "DID_A_DEPLOYMENT_OR_CONFIGURATION_CHANGE_PRECEDE_THIS?",
            "answer": "YES" if (deploys or changes) else "NO_DEPLOYMENT_IN_WINDOW",
            "windowSeconds": self.CORRELATION_WINDOW_SECONDS,
            "deployments": deploys,
            "changes": changes,
        }


def _parse(ts: str) -> datetime:
    t = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# E19-E20 EvidenceRetentionExecutor
# ---------------------------------------------------------------------------

RETENTION_STATES = ("ACTIVE", "ARCHIVE", "LEGAL_HOLD", "EXPIRED",
                    "ELIGIBLE_FOR_DELETION")


class EvidenceRetentionExecutor:
    """§9-10 — config-driven retention. A category with no configured
    retentionDays retains indefinitely (never invent regulatory periods).
    LEGAL_HOLD overrides deletion. Every action is audited."""

    def __init__(self, config_path: Optional[str] = None,
                 audit: Optional[Callable[[Dict[str, Any]], None]] = None) -> None:
        p = config_path or DEFAULT_RETENTION_CONFIG
        self._policy: Dict[str, Any] = {}
        if os.path.exists(p):
            with open(p, encoding="utf-8") as fh:
                self._policy = yaml.safe_load(fh) or {}
        self._audit = audit or (lambda r: None)
        self.audit_log: List[Dict[str, Any]] = []
        self._holds: set = set()  # evidence ids under legal hold

    def policy_for(self, category: str, jurisdiction: str = "*") -> Dict[str, Any]:
        cats = self._policy.get("categories", {})
        entry = cats.get(category, {})
        juris = (entry.get("jurisdictions") or {}).get(jurisdiction, {})
        days = juris.get("retentionDays", entry.get("retentionDays"))
        return {"category": category, "jurisdiction": jurisdiction,
                "retentionDays": days, "configured": days is not None}

    def place_legal_hold(self, evidence_id: str, *, by: str, reason: str) -> None:
        self._holds.add(evidence_id)
        self._log({"action": "LEGAL_HOLD_PLACED", "evidenceId": evidence_id,
                   "by": by, "reason": reason})

    def classify(self, *, evidence_id: str, category: str, created_at: str,
                 jurisdiction: str = "*") -> str:
        if evidence_id in self._holds:
            return "LEGAL_HOLD"
        pol = self.policy_for(category, jurisdiction)
        if not pol["configured"]:
            return "ACTIVE"  # no configured period → retain
        try:
            created = _parse(created_at)
        except ValueError:
            return "ACTIVE"
        age = (datetime.now(timezone.utc) - created).days
        archive_after = self._policy.get("archiveAfterDays")
        if age >= pol["retentionDays"]:
            return "ELIGIBLE_FOR_DELETION"
        if archive_after is not None and age >= archive_after:
            return "ARCHIVE"
        return "ACTIVE"

    def sweep(self, records: Sequence[Mapping[str, Any]], *,
              dry_run: bool = True) -> Dict[str, Any]:
        """Classify each record; only non-dry-run sweeps mark for deletion —
        and never records under LEGAL_HOLD (§10, §27)."""
        plan = []
        for r in records:
            state = self.classify(
                evidence_id=r["evidenceId"],
                category=r["category"],
                created_at=r["createdAt"],
                jurisdiction=r.get("jurisdiction", "*"),
            )
            action = "RETAIN"
            if state == "ELIGIBLE_FOR_DELETION":
                action = "DELETE" if not dry_run else "WOULD_DELETE"
            elif state == "ARCHIVE":
                action = "ARCHIVE" if not dry_run else "WOULD_ARCHIVE"
            plan.append({"evidenceId": r["evidenceId"], "state": state,
                         "action": action})
        rec = {"action": "RETENTION_SWEEP", "dryRun": dry_run,
               "classified": len(plan), "at": _now(),
               "deletions": sum(1 for p in plan if p["action"] == "DELETE")}
        self._log(rec)
        return {"audit": rec, "plan": plan}

    def _log(self, rec: Dict[str, Any]) -> None:
        rec.setdefault("at", _now())
        self.audit_log.append(rec)
        self._audit(rec)


# ---------------------------------------------------------------------------
# E21 contract builder + onboarding gap package (§11-§13)
# ---------------------------------------------------------------------------

# capability → contract bucket
_CONTRACT_BUCKETS = {
    "SETTLEMENT_STATUS": "evidenceCapabilities",
    "PAYMENT_STATUS": "evidenceCapabilities",
    "GL_ENTRY": "evidenceCapabilities",
    "GL_POSTING_STATUS": "evidenceCapabilities",
    "CUSTOMER_LEDGER": "evidenceCapabilities",
    "TRANSACTION_HISTORY": "evidenceCapabilities",
    "STATEMENTS": "evidenceCapabilities",
    "AVAILABLE_BALANCE": "evidenceCapabilities",
    "LEDGER_BALANCE": "evidenceCapabilities",
    "HOLDS": "evidenceCapabilities",
    "NOSTRO": "evidenceCapabilities",
    "RECONCILIATION": "evidenceCapabilities",
    "MT940_IMPORT": "evidenceCapabilities",
    "CAMT053_IMPORT": "evidenceCapabilities",
    "MT942_IMPORT": "evidenceCapabilities",
    "CAMT054_IMPORT": "evidenceCapabilities",
    "EXECUTION": "executionCapabilities",
    "OPS_MESSAGING": "operationalMessagingCapabilities",
}

# which function owns a missing field (§13)
_GAP_OWNERS = {
    "interfaces": "Bank API/Technology",
    "authentication": "Security",
    "authorisedAccounts": "Treasury Ops",
    "rateLimits": "Bank API/Technology",
    "schemas": "Bank API/Technology",
    "sla": "Bank API/Technology",
    "finalityRules": "Treasury Ops",
    "reconciliationRules": "Treasury Ops",
    "operationalContacts": "Relationship Management",
    "approvalDependencies": "Compliance",
    "evidenceCapabilities": "Payments Ops",
    "executionCapabilities": "Risk",
}


def build_integration_contract(profile: Any) -> Dict[str, Any]:
    """§11-12 — populate a BankIntegrationContract ONLY from real configured
    data. Unknown fields stay UNKNOWN; a partial honest contract beats a
    fictional complete one."""
    authorised = sorted(
        c for c, s in (profile.capabilities or {}).items()
        if s == "AVAILABLE_AUTHORISED"
    )
    buckets: Dict[str, List[str]] = {
        "evidenceCapabilities": [], "executionCapabilities": [],
        "operationalMessagingCapabilities": [],
    }
    for c in authorised:
        buckets[_CONTRACT_BUCKETS.get(c, "evidenceCapabilities")].append(c)
    if profile.ops_messaging == "AVAILABLE_AUTHORISED":
        buckets["operationalMessagingCapabilities"].append("OPS_MESSAGING")
    interfaces = sorted({ch.get("type", "UNKNOWN") for ch in profile.channels})
    approval_deps = sorted(
        c for c, s in (profile.capabilities or {}).items()
        if s == "BANK_APPROVAL_REQUIRED"
    )
    return {
        "schemaVersion": "1.0",
        "bank": profile.bank,
        "environment": "PRODUCTION",
        "bankAgent": profile.bank_agent or "UNKNOWN",
        "interfaces": interfaces or ["UNKNOWN"],
        "authentication": profile.authentication_method or "UNKNOWN",
        "network": profile.network_path or "UNKNOWN",
        "authorisedCapabilities": authorised,
        **buckets,
        "accountsResourceScope": "NOT_PROVIDED",
        "isoProfile": "NOT_PROVIDED",
        "schemaVersions": "NOT_PROVIDED",
        "rateLimits": "NOT_PROVIDED",
        "sla": "NOT_PROVIDED",
        "finalityEvidenceRules": "NOT_PROVIDED",
        "reconciliationRules": "NOT_PROVIDED",
        "unsupportedCapabilities": sorted(
            c for c, s in (profile.capabilities or {}).items()
            if s == "NOT_SUPPORTED"
        ),
        "approvalDependencies": approval_deps,
        "operationalContacts": "NOT_PROVIDED",
        "populatedAt": _now(),
        "honesty": "partial contract — unknown fields retained, never guessed",
    }


def onboarding_gap_package(profile: Any) -> Dict[str, Any]:
    """§13 — missing contract fields grouped by responsible function."""
    contract = build_integration_contract(profile)
    missing: Dict[str, List[str]] = {}
    for f, owner in _GAP_OWNERS.items():
        val = contract.get(f)
        empty = (not val) or val in ("UNKNOWN", "NOT_PROVIDED") or val == ["UNKNOWN"]
        if empty:
            missing.setdefault(owner, []).append(f)
    if contract["authentication"] == "UNKNOWN":
        missing.setdefault("Security", []).append("authentication")
    if not contract["authorisedCapabilities"]:
        missing.setdefault("Bank API/Technology", []).append("no authorised capabilities")
    return {
        "bank": profile.bank,
        "gapsByFunction": missing,
        "totalMissing": sum(len(v) for v in missing.values()),
        "status": "BANK_ONBOARDING_INPUT_REQUIRED" if missing else "COMPLETE",
        "generatedAt": _now(),
    }


def dispatch_onboarding_gap_cases(profiles: Sequence[Any], ops: Any) -> List[Dict[str, Any]]:
    """§13 — route each bank's onboarding gap package into an ops case via
    the Bank Operations Messaging Fabric. ACCESS_REQUEST → TECHNOLOGY_OPERATIONS;
    one case per bank (problem-key dedupe). No secrets in payloads."""
    sent = []
    for p in profiles:
        gaps = onboarding_gap_package(p)
        if gaps["status"] == "COMPLETE":
            continue
        msg, case = ops.send(
            "ACCESS_REQUEST",
            bank=p.bank,
            problem_key=f"onboarding-gaps:{p.bank}",
            payload={"gapPackage": gaps},
        )
        sent.append({"bank": p.bank, "messageId": msg.message_id,
                     "caseId": case.case_id, "destination": msg.destination})
    return sent
