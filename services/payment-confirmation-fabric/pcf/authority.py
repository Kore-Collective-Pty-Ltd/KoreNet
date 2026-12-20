"""Authoritative source registry, evidence lineage, readiness vectors,
safety controls, and governance records (addendum §112-§153).

* §112 — AuthoritativeEvidenceRegistry: per bank×rail×account-type×state,
  the declared authoritative + fallback evidence source. No component may
  decide for itself that it is authoritative — authority is config, not code.
* §113 — lineage: FINALITY → normalised evidence → raw evidence → bank
  source → agent → access profile → authority entry. "Why do we believe
  this state?" is answerable programmatically.
* §134-§135 — attestation + expiry forecasting (never rely indefinitely on
  onboarding-time validation).
* §137-§141 — readiness ladder, BankReadinessVector, EVIDENCE_LIMITED and
  the OMEGAFINAL_READY gate; infra health ≠ delivery health.
* §128-§132 — safe mode, per-bank execution pause (observation survives),
  kill-switch governance record, privileged action journal.
* §125-§127 — FinancialEffectId + FINANCIAL_EFFECT_LOCK for ambiguous state.
* §146-§150 — incident snapshot, evidence export, exception ownership.
* §122-§124 — BankIntegrationContract + version compatibility matrix.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import yaml

DEFAULT_AUTHORITY_CONFIG = os.environ.get(
    "PCF_AUTHORITY_CONFIG", "config/omegafinal/bank-evidence-authority.v1.yaml"
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _canon(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


# ---------------------------------------------------------------------------
# §112 AuthoritativeEvidenceRegistry
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class AuthorityEntry:
    """One (bank, rail, account_type, state) → authoritative source rule."""

    bank: str
    rail: str
    account_type: str
    state: str  # vector leg, e.g. bankGlPosted
    authoritative_source: str
    fallback_sources: Tuple[str, ...] = ()
    evidence_type: str = ""
    required_identifiers: Tuple[str, ...] = ()
    freshness_seconds: Optional[int] = None
    verification_method: str = ""
    classification: str = "AUTHORITATIVE"
    owner: str = "OWNER_REQUIRED"  # §149 — never invented


class AuthoritativeEvidenceRegistry:
    """§112 — authority is declared in config; nothing self-declares."""

    def __init__(self, entries: List[AuthorityEntry], config_hash: str) -> None:
        self._entries = entries
        self.config_hash = config_hash
        self._by_key = {(e.bank, e.rail, e.account_type, e.state): e for e in entries}
        self._by_bank_state = {(e.bank, e.state): e for e in entries}

    @classmethod
    def load(cls, path: Optional[str] = None) -> "AuthoritativeEvidenceRegistry":
        p = path or DEFAULT_AUTHORITY_CONFIG
        raw: Dict[str, Any] = {}
        if os.path.exists(p):
            with open(p, encoding="utf-8") as fh:
                raw = yaml.safe_load(fh) or {}
        cfg_hash = hashlib.sha256(_canon(raw).encode()).hexdigest()
        entries = [
            AuthorityEntry(
                bank=e["bank"],
                rail=e.get("rail", "*"),
                account_type=e.get("accountType", "*"),
                state=e["state"],
                authoritative_source=e["authoritativeSource"],
                fallback_sources=tuple(e.get("fallbackSources", [])),
                evidence_type=e.get("evidenceType", ""),
                required_identifiers=tuple(e.get("requiredIdentifiers", [])),
                freshness_seconds=e.get("freshnessSeconds"),
                verification_method=e.get("verificationMethod", ""),
                classification=e.get("classification", "AUTHORITATIVE"),
                owner=e.get("owner", "OWNER_REQUIRED"),
            )
            for e in raw.get("entries", [])
        ]
        return cls(entries, cfg_hash)

    def authority_for(
        self, bank: str, state: str, *, rail: str = "*", account_type: str = "*"
    ) -> Optional[AuthorityEntry]:
        exact = self._by_key.get((bank, rail, account_type, state))
        if exact:
            return exact
        return self._by_bank_state.get((bank, state)) or self._by_bank_state.get(
            ("*", state)
        )

    def is_authoritative(
        self, bank: str, state: str, source: str, *, rail: str = "*"
    ) -> bool:
        entry = self.authority_for(bank, state, rail=rail)
        if entry is None:
            return False
        return source == entry.authoritative_source or source in entry.fallback_sources

    def as_dict(self) -> Dict[str, Any]:
        return {
            "configHash": self.config_hash,
            "entries": [
                {
                    "bank": e.bank,
                    "rail": e.rail,
                    "accountType": e.account_type,
                    "state": e.state,
                    "authoritativeSource": e.authoritative_source,
                    "fallbackSources": list(e.fallback_sources),
                    "requiredIdentifiers": list(e.required_identifiers),
                    "freshnessSeconds": e.freshness_seconds,
                    "verificationMethod": e.verification_method,
                    "classification": e.classification,
                    "owner": e.owner,
                }
                for e in self._entries
            ],
        }


# ---------------------------------------------------------------------------
# §113 Evidence lineage — WHY DO WE BELIEVE THIS STATE?
# ---------------------------------------------------------------------------


def evidence_lineage(
    *,
    leg: str,
    leg_result: Any,
    bank: str,
    authority_entry: Optional[AuthorityEntry],
    access_profile: Optional[Any] = None,
    agent: Optional[str] = None,
) -> Dict[str, Any]:
    """§113 — full provenance chain for a finality assertion."""
    ev = leg_result.evidence[0] if leg_result and leg_result.evidence else None
    return {
        "finalityState": leg,
        "legState": leg_result.state.value if leg_result else "UNOBSERVED",
        "normalisedEvidence": (
            {"id": ev.evidence_id, "authority": ev.authority.value} if ev else None
        ),
        "rawEvidenceRef": ev.reference if ev else None,
        "bankSource": ev.source if ev else None,
        "bankAgent": agent,
        "accessProfile": (
            getattr(access_profile, "bank", None) if access_profile else None
        ),
        "authorityRegistry": (
            {
                "authoritativeSource": authority_entry.authoritative_source,
                "classification": authority_entry.classification,
                "owner": authority_entry.owner,
                "verificationMethod": authority_entry.verification_method,
            }
            if authority_entry
            else None
        ),
        "answer": (
            f"{leg} believed because {ev.source} (authority "
            f"{ev.authority.value}, ref {ev.reference or ev.evidence_id})"
            if ev
            else f"{leg} not believed — no authority-sufficient evidence"
        ),
    }


# ---------------------------------------------------------------------------
# §114 EvidenceReceipt — emitted when evidence enters the vault
# ---------------------------------------------------------------------------


def evidence_receipt(
    *,
    evidence_id: str,
    source: str,
    retrieved_at: str,
    effective_at: Optional[str],
    content_hash: str,
    previous_hash: Optional[str],
    bank_agent: Optional[str],
    trace_id: str,
    flight_recorder_ref: Optional[str],
) -> Dict[str, Any]:
    body = {
        "schemaVersion": "1.0",
        "type": "EvidenceReceipt",
        "evidenceId": evidence_id,
        "source": source,
        "retrievedAt": retrieved_at,
        "effectiveAt": effective_at,
        "hash": content_hash,
        "previousHash": previous_hash,
        "bankAgent": bank_agent,
        "traceId": trace_id,
        "flightRecorderReference": flight_recorder_ref,
    }
    body["receiptHash"] = hashlib.sha256(_canon(body).encode()).hexdigest()
    return body


# ---------------------------------------------------------------------------
# §137-§141 readiness vector + readiness ladder + OMEGAFINAL_READY gate
# ---------------------------------------------------------------------------

READINESS_COMPONENTS = (
    "connectivityReady",
    "authenticationReady",
    "executionReady",
    "evidenceReady",
    "operationsMessagingReady",
    "settlementObservable",
    "glObservable",
    "customerLedgerObservable",
    "visibilityObservable",
    "availabilityObservable",
    "holdObservable",
    "reconciliationReady",
    "flightRecorderReady",
    "krptReady",
    "securityReady",
    "drReady",
    "productionDataAuthorityReady",  # amendment A37
)

# §139 ladder — never collapse to one READY flag.
READINESS_LEVELS = (
    "DISCOVERED",
    "CONFIGURED",
    "CONNECTED",
    "PARTIALLY_READY",
    "OBSERVATION_READY",
    "EXECUTION_READY",
    "DELIVERY_ASSURANCE_READY",
    "OMEGAFINAL_READY",
)

# capability → readiness component it feeds
_CAP_COMPONENT = {
    "SETTLEMENT_STATUS": "settlementObservable",
    "GL_ENTRY": "glObservable",
    "GL_POSTING_STATUS": "glObservable",
    "CUSTOMER_LEDGER": "customerLedgerObservable",
    "TRANSACTION_HISTORY": "visibilityObservable",
    "STATEMENTS": "visibilityObservable",
    "AVAILABLE_BALANCE": "availabilityObservable",
    "LEDGER_BALANCE": "availabilityObservable",
    "HOLDS": "holdObservable",
    "RECONCILIATION": "reconciliationReady",
}


def bank_readiness_vector(profile: Any) -> Dict[str, Any]:
    """§138 — derive readiness from the access profile's honest capability
    classification. A running pod does not make a bank ready (§137)."""
    vec = {c: False for c in READINESS_COMPONENTS}
    caps = getattr(profile, "capabilities", {}) or {}
    authorised = {c for c, s in caps.items() if s == "AVAILABLE_AUTHORISED"}
    for cap, comp in _CAP_COMPONENT.items():
        if cap in authorised:
            vec[comp] = True
    vec["connectivityReady"] = bool(getattr(profile, "network_path", None)) and bool(
        getattr(profile, "channels", None)
    )
    vec["authenticationReady"] = bool(
        getattr(profile, "authentication_method", None)
    ) and any(s != "AVAILABLE_CREDENTIAL_MISSING" for s in caps.values())
    vec["operationsMessagingReady"] = getattr(profile, "ops_messaging", "") == (
        "AVAILABLE_AUTHORISED"
    )
    vec["evidenceReady"] = vec["glObservable"] and vec["customerLedgerObservable"]
    # A37 — no bank is OMEGAFINAL_READY while its transactional domains still
    # rely on an unresolved PG→SQL migration.
    vec["productionDataAuthorityReady"] = bool(
        getattr(profile, "data_authority_verified", False)
    )
    # flight recorder / KRPT / security / DR are platform components —
    # marked by the caller; a profile alone cannot prove them.
    level = "DISCOVERED"
    if getattr(profile, "bank_agent", None) or getattr(profile, "network_path", None):
        level = "CONFIGURED"
    if vec["connectivityReady"] and vec["authenticationReady"]:
        level = "CONNECTED"
    observable_core = vec["settlementObservable"] and vec["glObservable"]
    if level == "CONNECTED" and any(vec[c] for c in READINESS_COMPONENTS[5:]):
        level = "PARTIALLY_READY"
    if observable_core and vec["customerLedgerObservable"]:
        level = "OBSERVATION_READY"
    evidence_limited = observable_core and not (
        vec["visibilityObservable"] and vec["availabilityObservable"]
    )
    delivery_ready = (
        observable_core
        and vec["customerLedgerObservable"]
        and vec["visibilityObservable"]
        and vec["availabilityObservable"]
        and vec["holdObservable"]
        and vec["reconciliationReady"]
    )
    if delivery_ready:
        level = "DELIVERY_ASSURANCE_READY"
    classification = (
        "EVIDENCE_LIMITED"
        if evidence_limited
        else ("DELIVERY_FINALITY_CAPABLE" if delivery_ready else "PARTIAL")
    )
    return {
        "bank": getattr(profile, "bank", "?"),
        "vector": vec,
        "readinessLevel": level,
        "observabilityClass": classification,
        "omegafinalReady": level == "DELIVERY_ASSURANCE_READY"
        and vec["flightRecorderReady"]
        and vec["krptReady"]
        and vec["securityReady"]
        and vec["drReady"]
        and vec["productionDataAuthorityReady"],  # A37
        "explicitLimitation": (
            "customer visibility/spendability not directly observable"
            if not vec["visibilityObservable"] or not vec["holdObservable"]
            else None
        ),
    }


def golive_readiness_report(profiles: Sequence[Any]) -> Dict[str, Any]:
    """§151 — per-bank OMEGAFINAL_READY / PARTIAL / BLOCKED with reasons."""
    rows = []
    for p in profiles:
        rv = bank_readiness_vector(p)
        missing = [c for c, ok in rv["vector"].items() if not ok]
        status = (
            "OMEGAFINAL_READY"
            if rv["omegafinalReady"]
            else ("PARTIAL" if any(rv["vector"].values()) else "BLOCKED")
        )
        rows.append(
            {
                "bank": rv["bank"],
                "status": status,
                "readinessLevel": rv["readinessLevel"],
                "observabilityClass": rv["observabilityClass"],
                "missingComponents": missing,
                "explicitLimitation": rv["explicitLimitation"],
            }
        )
    return {
        "generatedAt": _now(),
        "banks": rows,
        "readyCount": sum(1 for r in rows if r["status"] == "OMEGAFINAL_READY"),
        "blockedCount": sum(1 for r in rows if r["status"] == "BLOCKED"),
    }


# ---------------------------------------------------------------------------
# §125-§127 FinancialEffectId + effect lock
# ---------------------------------------------------------------------------


def financial_effect_id(payment: Mapping[str, Any]) -> str:
    """§126 — one immutable id per intended value movement. A new message
    never implies a new financial effect."""
    basis = {
        "koreId": payment.get("kore_id"),
        "uetr": payment.get("uetr"),
        "endToEndId": payment.get("end_to_end_id"),
        "amount": str(payment.get("amount") or ""),
        "currency": payment.get("currency"),
        "creditor": payment.get("creditor_name") or payment.get("payee_identifier"),
    }
    return "FE-" + hashlib.sha256(_canon(basis).encode()).hexdigest()[:24].upper()


class FinancialEffectLock:
    """§127 — while a payment's bank outcome is ambiguous, the same
    FinancialEffectId may not be re-submitted unless explicitly authorised."""

    def __init__(self) -> None:
        self._locks: Dict[str, Dict[str, Any]] = {}

    def acquire(
        self, effect_id: str, *, reason: str, correlation_id: str
    ) -> Dict[str, Any]:
        lock = self._locks.setdefault(
            effect_id,
            {
                "locked": True,
                "reason": reason,
                "correlationId": correlation_id,
                "at": _now(),
            },
        )
        return {"effectId": effect_id, **lock}

    def release(self, effect_id: str, *, actor: str, reason: str) -> bool:
        if effect_id not in self._locks:
            return False
        self._locks[effect_id].update(
            {
                "locked": False,
                "releasedBy": actor,
                "releaseReason": reason,
                "releasedAt": _now(),
            }
        )
        return True

    def is_locked(self, effect_id: str) -> bool:
        return bool(self._locks.get(effect_id, {}).get("locked"))


# ---------------------------------------------------------------------------
# §118-§121 time integrity + monotonic state + finality revocation
# ---------------------------------------------------------------------------

CLOCK_DRIFT_THRESHOLD_SECONDS = 5


def check_clock_drift(
    source: str, source_ts: str, *, now: Optional[datetime] = None
) -> Optional[Dict[str, Any]]:
    """§118 — CLOCK_INTEGRITY_WARNING when a source clock could invalidate
    ordering or SLA measurement."""
    now = now or datetime.now(timezone.utc)
    try:
        t = datetime.fromisoformat(source_ts.replace("Z", "+00:00"))
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
    except (ValueError, AttributeError):
        return {
            "alert": "CLOCK_INTEGRITY_WARNING",
            "source": source,
            "reason": "unparseable timestamp",
        }
    drift = abs((now - t).total_seconds())
    if drift > CLOCK_DRIFT_THRESHOLD_SECONDS:
        return {
            "alert": "CLOCK_INTEGRITY_WARNING",
            "source": source,
            "driftSeconds": drift,
        }
    return None


def monotonic_check(previous: str, new: str) -> Optional[str]:
    """§120-§121 — lifecycle is monotonic. Apparent regression produces a
    distinct event; it never rewrites history."""
    rank = {
        "UNOBSERVED": 0,
        "UNAVAILABLE": 0,
        "PROVEN": 2,
        "RESTRICTED": 2,
        "REFUTED": 3,
    }
    if rank.get(new, 0) < rank.get(previous, 0) and previous in (
        "PROVEN",
        "RESTRICTED",
        "REFUTED",
    ):
        return "STATE_CHANGE_AFTER_FINALITY"
    return None


POST_FINALITY_EVENTS = ("RETURN", "REVERSAL", "RECALL", "LEGAL_RESTRICTION")


# ---------------------------------------------------------------------------
# §122-§124 integration contract + compatibility matrix
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BankIntegrationContract:
    """§122 — machine-readable contract; unknown values stay UNKNOWN, never
    guessed."""

    bank: str
    version: str
    interfaces: Tuple[str, ...] = ()
    authentication: str = "UNKNOWN"
    evidence_capabilities: Tuple[str, ...] = ()
    authorised_accounts: Tuple[str, ...] = ()
    rate_limits: Mapping[str, Any] = field(default_factory=dict)
    schemas: Mapping[str, str] = field(default_factory=dict)
    message_types: Tuple[str, ...] = ()
    finality_rules: Mapping[str, Any] = field(default_factory=dict)
    sla: Mapping[str, Any] = field(default_factory=dict)
    operational_contacts: Tuple[str, ...] = ()
    unsupported: Tuple[str, ...] = ()
    environment: str = "PRODUCTION"


SCHEMA_VERSIONS = {
    "PaymentLifecycleEvent": "1.0",
    "EvidenceRequest": "1.0",
    "EvidenceResponse": "1.0",
    "BankOperationalMessage": "1.0",
    "DeliveryFinalityVector": "2.0",
    "PaymentDeliveryProof": "1.0",
    "EvidenceReceipt": "1.0",
    "BankIntegrationContract": "1.0",
}


def compatibility_check(
    *, agent_version: str, contract_version: str, matrix: Mapping[str, Any]
) -> Dict[str, Any]:
    """§123 — prevent incompatible deployments; unknown pairings are not
    assumed compatible."""
    key = f"{agent_version}|{contract_version}"
    known = matrix.get("compatible", [])
    return {
        "pair": key,
        "compatible": key in known,
        "status": "COMPATIBLE" if key in known else "UNKNOWN_NOT_ASSUMED_COMPATIBLE",
    }


# ---------------------------------------------------------------------------
# §128-§132 safe mode + kill switch + privileged action journal
# ---------------------------------------------------------------------------


class SafetyControls:
    """§128-§131 — safe mode stops execution, never observation. A kill
    switch record always carries reason/initiator/scope/recovery."""

    def __init__(self) -> None:
        self.safe_mode = False
        self._paused_banks: Dict[str, Dict[str, Any]] = {}
        self._journal: List[Dict[str, Any]] = []
        self.kill_switch: Optional[Dict[str, Any]] = None

    def engage_safe_mode(self, *, initiator: str, reason: str) -> Dict[str, Any]:
        self.safe_mode = True
        rec = {
            "type": "OMEGAFINAL_SAFE_MODE",
            "initiator": initiator,
            "reason": reason,
            "at": _now(),
            "preserves": [
                "MONITORING",
                "EVIDENCE_RETRIEVAL",
                "RECONCILIATION",
                "BANK_COMMUNICATIONS",
                "FLIGHT_RECORDER",
                "ESCALATION",
            ],
        }
        self._journal.append(rec)
        self._audit_mirror(rec)
        return rec

    def _audit_mirror(self, rec: Dict[str, Any]) -> None:
        """Mirror journal entries to the append-only blob audit trail.
        Never raises — the in-process journal stays the hot path."""
        try:
            import json as _json

            from . import blobsink

            sink = blobsink.shared_sink()
            if sink is not None:
                sink.append(
                    "audit-trail/safety-journal.jsonl", _json.dumps(rec, default=str)
                )
        except Exception:  # noqa: BLE001
            pass

    def pause_bank_execution(
        self, bank: str, *, initiator: str, reason: str
    ) -> Dict[str, Any]:
        """§129 — BANK_EXECUTION_PAUSED ≠ bank blind. Observation continues."""
        rec = {
            "type": "BANK_EXECUTION_PAUSED",
            "bank": bank,
            "initiator": initiator,
            "reason": reason,
            "at": _now(),
            "observationContinues": True,
        }
        self._paused_banks[bank] = rec
        self._journal.append(rec)
        self._audit_mirror(rec)
        return rec

    def execution_paused(self, bank: str) -> bool:
        return self.safe_mode or bank in self._paused_banks

    def observation_active(self, bank: str) -> bool:
        """§131 — observation is never killed by execution shutdown."""
        return True

    def engage_kill_switch(
        self,
        *,
        initiator: str,
        authorisation: str,
        reason: str,
        scope: str,
        affected_banks: Sequence[str],
        affected_rails: Sequence[str],
        recovery_requirements: str,
    ) -> Dict[str, Any]:
        """§130 — requires authorisation; never a silent disable."""
        if not authorisation:
            raise PermissionError("kill switch requires explicit authorisation")
        rec = {
            "type": "GLOBAL_KILL_SWITCH",
            "initiator": initiator,
            "authorisation": authorisation,
            "reason": reason,
            "timestamp": _now(),
            "scope": scope,
            "affectedBanks": list(affected_banks),
            "affectedRails": list(affected_rails),
            "recoveryRequirements": recovery_requirements,
        }
        self.kill_switch = rec
        self._journal.append(rec)
        return rec

    def journal(self) -> List[Dict[str, Any]]:
        """§132 privileged action journal — append-only."""
        return list(self._journal)


# ---------------------------------------------------------------------------
# §134-§135 access attestation + expiry forecasting
# ---------------------------------------------------------------------------


def attest_access(profile: Any, *, observed: Mapping[str, Any]) -> Dict[str, Any]:
    """§134 — verify the profile still reflects reality."""
    return {
        "bank": profile.bank,
        "lastSuccessfulAuth": observed.get("last_successful_auth"),
        "lastSuccessfulQuery": observed.get("last_successful_query"),
        "lastSuccessfulEvidence": observed.get("last_successful_evidence"),
        "currentScope": observed.get("current_scope"),
        "currentCertificate": observed.get("current_certificate"),
        "currentCapability": dict(profile.capabilities),
        "attestedAt": _now(),
    }


def expiry_forecast(
    profiles: Sequence[Any], *, now: Optional[datetime] = None, horizon_days: int = 30
) -> List[Dict[str, Any]]:
    """§135 — warn before evidence access is lost to expiry."""
    now = now or datetime.now(timezone.utc)
    out = []
    for p in profiles:
        exp = getattr(p, "expiry", None)
        if not exp:
            continue
        try:
            t = datetime.fromisoformat(str(exp).replace("Z", "+00:00"))
            if t.tzinfo is None:
                t = t.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        days = (t - now).days
        if days <= horizon_days:
            out.append(
                {
                    "bank": p.bank,
                    "expiresAt": str(exp),
                    "daysRemaining": days,
                    "alert": "KRPT.BEV.CREDENTIAL_EXPIRING",
                }
            )
    return out


# ---------------------------------------------------------------------------
# §146-§150 incident snapshot, export, exception ownership
# ---------------------------------------------------------------------------


def incident_snapshot(
    *,
    payment_key: str,
    recorder_ref: Mapping[str, Any],
    twin: Mapping[str, Any],
    config_hashes: Mapping[str, str],
    agent_health: Mapping[str, Any],
    evidence_health: Mapping[str, Any],
) -> Dict[str, Any]:
    """§146 — freeze forensic context before environmental change."""
    body = {
        "type": "INCIDENT_SNAPSHOT",
        "paymentKey": payment_key,
        "capturedAt": _now(),
        "flightRecorder": dict(recorder_ref),
        "transactionTwin": dict(twin),
        "configHashes": dict(config_hashes),
        "bankAgentHealth": dict(agent_health),
        "evidenceSourceHealth": dict(evidence_health),
    }
    body["snapshotHash"] = hashlib.sha256(_canon(body).encode()).hexdigest()
    return body


def export_evidence_package(
    *,
    payment_key: str,
    exported_by: str,
    purpose: str,
    evidence: Mapping[str, Any],
    journal: SafetyControls,
) -> Dict[str, Any]:
    """§147 — authorised export; the export itself is audited."""
    rec = {
        "type": "EVIDENCE_EXPORT",
        "paymentKey": payment_key,
        "exportedBy": exported_by,
        "purpose": purpose,
        "at": _now(),
    }
    journal._journal.append(rec)
    return {"audit": rec, "package": dict(evidence)}


@dataclass
class ExceptionOwnership:
    """§150 — no orphaned exceptions: owner + state + next action + review,
    or an explicit automated watcher."""

    exception_id: str
    kind: str
    owner: str = "OWNER_REQUIRED"
    state: str = "OPEN"
    next_action: str = ""
    next_review: str = ""
    watcher: Optional[str] = None

    @property
    def orphaned(self) -> bool:
        return self.owner == "OWNER_REQUIRED" and not self.watcher
