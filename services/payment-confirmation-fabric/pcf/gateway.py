"""BankEvidenceGateway — canonical evidence-request interface (§16-§26,
§34-§37, §43-§45, §68-§72, §84, §86-§89).

Universal Settlement asks the gateway for evidence; adapters translate each
canonical verb onto the bank's authorised interface. No adapter fabricates
an endpoint — unsupported capability → ``CAPABILITY_NOT_AVAILABLE``;
missing permission → ``ACCESS_REQUIRED`` (which opens the §10 workflow).

Bank-reported claims (§33, §52) classify ``BANK_REPORTED`` — they are
recorded and corroborate, but never equal verified bank truth.
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from .evidence_access import (
    AccessRequestRegister,
    BankEvidenceAccessProfile,
    CapabilityStatus,
)

# ---------------------------------------------------------------------------
# §17 canonical evidence verbs
# ---------------------------------------------------------------------------

EVIDENCE_VERBS = (
    "GET_PAYMENT_STATUS",
    "GET_BANK_ACKNOWLEDGEMENT",
    "GET_BANK_REFERENCE",
    "GET_SETTLEMENT_STATUS",
    "GET_SETTLEMENT_EVIDENCE",
    "GET_GL_ENTRY",
    "GET_GL_POSTING_STATUS",
    "GET_CUSTOMER_LEDGER_ENTRY",
    "GET_TRANSACTION",
    "GET_BOOKED_TRANSACTION",
    "GET_PENDING_TRANSACTION",
    "GET_ACCOUNT_REPORT",
    "GET_STATEMENT_ENTRY",
    "GET_LEDGER_BALANCE",
    "GET_AVAILABLE_BALANCE",
    "GET_HOLD_STATUS",
    "GET_HOLD_REASON",
    "GET_VALUE_DATE",
    "GET_AVAILABILITY_DATE",
    "GET_NOSTRO_ENTRY",
    "GET_SUSPENSE_ENTRY",
    "GET_RECONCILIATION_STATUS",
    "GET_RETURN_STATUS",
    "GET_REVERSAL_STATUS",
    "GET_CASE_STATUS",
    "GET_PAYMENT_CONFIRMATION",
)

# §36 classification — BANK_REPORTED is assertion, not verified truth.
EVIDENCE_CLASSIFICATIONS = (
    "AUTHORITATIVE",
    "BANK_CONFIRMED",
    "DIRECT_OBSERVATION",
    "DERIVED",
    "INFERRED",
    "BANK_REPORTED",
)

# §36→ leg permission: which classification may advance which vector leg.
# BANK_REPORTED may corroborate but never prove (§33).
LEG_MIN_CLASSIFICATION: Mapping[str, str] = {
    "settlementFinal": "BANK_CONFIRMED",
    "bankReceived": "DIRECT_OBSERVATION",
    "bankAccepted": "BANK_CONFIRMED",
    "bankGlPosted": "BANK_CONFIRMED",
    "customerLedgerPosted": "BANK_CONFIRMED",
    "visible": "DIRECT_OBSERVATION",
    "available": "DIRECT_OBSERVATION",
    "spendable": "DIRECT_OBSERVATION",
    "sourceReconciled": "BANK_CONFIRMED",
    "destinationReconciled": "BANK_CONFIRMED",
    "endToEndReconciled": "DERIVED",  # aggregation of proven sides
}
_CLASS_RANK = {c: i for i, c in enumerate(("INFERRED", "DERIVED", "BANK_REPORTED", "DIRECT_OBSERVATION", "BANK_CONFIRMED", "AUTHORITATIVE"))}


def classification_satisfies(actual: str, required: str) -> bool:
    return _CLASS_RANK.get(actual, 0) >= _CLASS_RANK.get(required, 0)


# verb → evidence capability + leg it may advance
_VERB_CAPABILITY: Mapping[str, Tuple[str, Optional[str]]] = {
    "GET_PAYMENT_STATUS": ("PAYMENT_STATUS", "bankAccepted"),
    "GET_BANK_ACKNOWLEDGEMENT": ("BANK_ACKNOWLEDGEMENT", "bankReceived"),
    "GET_BANK_REFERENCE": ("BANK_ACKNOWLEDGEMENT", None),
    "GET_SETTLEMENT_STATUS": ("SETTLEMENT_STATUS", "settlementFinal"),
    "GET_SETTLEMENT_EVIDENCE": ("SETTLEMENT_STATUS", "settlementFinal"),
    "GET_GL_ENTRY": ("GL_ENTRY", "bankGlPosted"),
    "GET_GL_POSTING_STATUS": ("GL_POSTING_STATUS", "bankGlPosted"),
    "GET_CUSTOMER_LEDGER_ENTRY": ("CUSTOMER_LEDGER", "customerLedgerPosted"),
    "GET_TRANSACTION": ("TRANSACTION_HISTORY", "customerLedgerPosted"),
    "GET_BOOKED_TRANSACTION": ("BOOKED_TRANSACTIONS", "customerLedgerPosted"),
    "GET_PENDING_TRANSACTION": ("PENDING_TRANSACTIONS", None),
    "GET_ACCOUNT_REPORT": ("STATEMENTS", "visible"),
    "GET_STATEMENT_ENTRY": ("STATEMENTS", "destinationReconciled"),
    "GET_LEDGER_BALANCE": ("LEDGER_BALANCE", "available"),
    "GET_AVAILABLE_BALANCE": ("AVAILABLE_BALANCE", "available"),
    "GET_HOLD_STATUS": ("HOLDS", "spendable"),
    "GET_HOLD_REASON": ("HOLDS", "spendable"),
    "GET_VALUE_DATE": ("VALUE_DATE", None),
    "GET_AVAILABILITY_DATE": ("VALUE_DATE", "available"),
    "GET_NOSTRO_ENTRY": ("NOSTRO", "sourceReconciled"),
    "GET_SUSPENSE_ENTRY": ("SUSPENSE", None),
    "GET_RECONCILIATION_STATUS": ("RECONCILIATION", "endToEndReconciled"),
    "GET_RETURN_STATUS": ("RETURNS", None),
    "GET_REVERSAL_STATUS": ("REVERSALS", None),
    "GET_CASE_STATUS": ("CASE_STATUS", None),
    "GET_PAYMENT_CONFIRMATION": ("PAYMENT_STATUS", None),
}


# ---------------------------------------------------------------------------
# §34/§35 envelopes + §69 freshness
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EvidenceRequestEnvelope:
    evidence_request_id: str
    case_id: Optional[str]
    kore_id: Optional[str]
    uetr: Optional[str]
    correlation_id: str
    external_reference: Optional[str]
    bank_reference: Optional[str]
    bank: str
    evidence_type: str
    verb: str
    requested_at: str
    requested_by: str
    purpose: str
    authorisation_context: str
    reply_to: str
    trace_id: str

    @classmethod
    def build(cls, *, bank: str, verb: str, payment: Mapping[str, Any],
              purpose: str, requested_by: str, reply_to: str,
              case_id: Optional[str] = None) -> "EvidenceRequestEnvelope":
        uetr = str(payment.get("uetr") or "")
        return cls(
            evidence_request_id=f"ERQ-{uuid.uuid4().hex[:12].upper()}",
            case_id=case_id,
            kore_id=payment.get("kore_id"),
            uetr=uetr or None,
            correlation_id=str(payment.get("correlation_id") or uetr),
            external_reference=payment.get("external_reference"),
            bank_reference=payment.get("bank_reference"),
            bank=bank,
            evidence_type=_VERB_CAPABILITY.get(verb, ("UNKNOWN", None))[0],
            verb=verb,
            requested_at=datetime.now(timezone.utc).isoformat(),
            requested_by=requested_by,
            purpose=purpose,
            authorisation_context="EVIDENCE_READ_IDENTITY",
            reply_to=reply_to,
            trace_id=str(payment.get("trace_id") or uetr),
        )


@dataclass(frozen=True)
class EvidenceResponseEnvelope:
    evidence_request_id: str
    bank: str
    evidence_type: str
    status: str  # OK | NOT_FOUND | CAPABILITY_NOT_AVAILABLE | ACCESS_REQUIRED | ERROR | STALE
    classification: str  # §36
    observed_at: Optional[str]
    effective_at: Optional[str]
    retrieved_at: str
    source_system: Optional[str]
    bank_reference: Optional[str]
    evidence_reference: Optional[str]
    raw_evidence_hash: Optional[str]
    trace_id: str
    payload: Mapping[str, Any] = field(default_factory=dict)
    freshness_window_seconds: Optional[int] = None

    @property
    def valid_as_of(self) -> Optional[str]:
        return self.effective_at or self.observed_at

    @property
    def expires_at(self) -> Optional[str]:
        if self.freshness_window_seconds is None or not self.retrieved_at:
            return None
        try:
            t = datetime.fromisoformat(self.retrieved_at.replace("Z", "+00:00"))
        except ValueError:
            return None
        return (t + timedelta(seconds=self.freshness_window_seconds)).isoformat()

    def is_stale(self, now: Optional[datetime] = None) -> bool:
        """§70 — evidence outside its freshness window is preserved
        historically but cannot prove current state."""
        if self.freshness_window_seconds is None:
            return False
        try:
            t = datetime.fromisoformat(self.retrieved_at.replace("Z", "+00:00"))
        except ValueError:
            return True
        now = now or datetime.now(timezone.utc)
        return (now - t).total_seconds() > self.freshness_window_seconds


def hash_evidence(raw: Any) -> str:
    """§37 immutable reference — content hash, raw body lives in the vault."""
    return hashlib.sha256(
        json.dumps(raw, sort_keys=True, default=str).encode()
    ).hexdigest()


# ---------------------------------------------------------------------------
# §37 Evidence Vault — hash-anchored, append-only, masked
# ---------------------------------------------------------------------------

_SENSITIVE_KEYS = {"accountnumber", "account_number", "account", "iban", "cardnumber"}


def _mask_value(key: str, value: Any) -> Any:
    if key.lower() in _SENSITIVE_KEYS and isinstance(value, str) and len(value) > 4:
        return value[:2] + "***" + value[-2:]
    return value


def _mask_payload(payload: Any) -> Any:
    if isinstance(payload, Mapping):
        return {k: _mask_payload(v) if not isinstance(v, (str, int, float)) else _mask_value(k, v) for k, v in payload.items()}
    if isinstance(payload, list):
        return [_mask_payload(v) for v in payload]
    return payload


class EvidenceVault:
    """Append-only evidence store. Records carry content hash + chain link.
    Vault unavailability must surface as OBSERVABILITY_FAILURE, never silent."""

    def __init__(self, sink_dir: Optional[str] = None, healthy: bool = True) -> None:
        self._records: List[Dict[str, Any]] = []
        self._sink_dir = sink_dir
        self.healthy = healthy
        if sink_dir:
            try:
                import os as _os

                _os.makedirs(sink_dir, exist_ok=True)
            except OSError:
                self.healthy = False

    def store(
        self,
        response: EvidenceResponseEnvelope,
        raw: Any,
        *,
        masked: bool = True,
    ) -> Dict[str, Any]:
        if not self.healthy:
            return {"stored": False, "alert": "OBSERVABILITY_FAILURE", "detail": "evidence vault unavailable"}
        prev = self._records[-1]["recordHash"] if self._records else "GENESIS"
        body = {
            "seq": len(self._records),
            "requestId": response.evidence_request_id,
            "bank": response.bank,
            "evidenceType": response.evidence_type,
            "classification": response.classification,
            "storedAt": datetime.now(timezone.utc).isoformat(),
            "rawHash": response.raw_evidence_hash or hash_evidence(raw),
            "payload": _mask_payload(raw) if masked else raw,
            "prevHash": prev,
        }
        body["recordHash"] = hashlib.sha256(
            json.dumps(body, sort_keys=True, default=str).encode()
        ).hexdigest()
        self._records.append(body)
        return {"stored": True, "recordHash": body["recordHash"], "seq": body["seq"]}

    def verify(self) -> bool:
        prev = "GENESIS"
        for i, r in enumerate(self._records):
            b = dict(r)
            rh = b.pop("recordHash")
            if r["prevHash"] != prev or hashlib.sha256(
                json.dumps(b, sort_keys=True, default=str).encode()
            ).hexdigest() != rh:
                return False
            prev = rh
        return True

    def records(self) -> List[Dict[str, Any]]:
        return list(self._records)


# ---------------------------------------------------------------------------
# §86-§88 source health, circuit breaker, query governor
# ---------------------------------------------------------------------------


class CircuitBreaker:
    """Per (bank, source) breaker — repeated failure stops aggressive polling
    but observation continues through alternate authorised sources (§87)."""

    def __init__(self, failure_threshold: int = 3, cooldown_seconds: int = 300) -> None:
        self.threshold = failure_threshold
        self.cooldown = cooldown_seconds
        self._failures: Dict[Tuple[str, str], int] = {}
        self._opened_at: Dict[Tuple[str, str], float] = {}

    def allow(self, bank: str, source: str) -> bool:
        key = (bank, source)
        opened = self._opened_at.get(key)
        if opened is not None:
            if time.time() - opened < self.cooldown:
                return False  # open — use alternates
            return True  # half-open probe
        return True

    def record(self, bank: str, source: str, ok: bool) -> Optional[str]:
        key = (bank, source)
        if ok:
            self._failures.pop(key, None)
            self._opened_at.pop(key, None)
            return None
        n = self._failures.get(key, 0) + 1
        self._failures[key] = n
        if n >= self.threshold and key not in self._opened_at:
            self._opened_at[key] = time.time()
            return "EVIDENCE_SOURCE_DEGRADED"
        return None

    def state(self, bank: str, source: str) -> str:
        key = (bank, source)
        if key in self._opened_at and time.time() - self._opened_at[key] < self.cooldown:
            return "OPEN"
        return "CLOSED"


GOVERNOR_PRIORITY = ("CRITICAL_EXCEPTION", "PROTECTED", "SLA_BREACH", "STANDARD")


class BankEvidenceQueryGovernor:
    """§88 — rate/quota governor. Priority affects observation frequency only;
    it never alters bank financial controls."""

    def __init__(self, per_bank_limit_per_minute: int = 60) -> None:
        self.limit = per_bank_limit_per_minute
        self._window: Dict[str, List[float]] = {}

    def admit(self, bank: str, *, priority: str = "STANDARD") -> Tuple[bool, str]:
        now = time.time()
        win = [t for t in self._window.get(bank, []) if now - t < 60]
        # priorities above STANDARD may use the tail of the budget first
        allowed = self.limit if priority != "STANDARD" else int(self.limit * 0.8)
        if len(win) >= allowed:
            return False, "RATE_LIMITED"
        win.append(now)
        self._window[bank] = win
        return True, "ADMITTED"


# ---------------------------------------------------------------------------
# §43 MissingEvidenceResolver + §48 conflict engine + §71/§72 quality
# ---------------------------------------------------------------------------

# leg → ordered recovery verbs (machine-first; ops fallback is upstream)
_RESOLUTION_ORDER: Mapping[str, Tuple[str, ...]] = {
    "bankReceived": ("GET_BANK_ACKNOWLEDGEMENT", "GET_PAYMENT_STATUS"),
    "bankAccepted": ("GET_PAYMENT_STATUS", "GET_BANK_ACKNOWLEDGEMENT"),
    "settlementFinal": ("GET_SETTLEMENT_STATUS", "GET_SETTLEMENT_EVIDENCE"),
    "bankGlPosted": ("GET_GL_ENTRY", "GET_GL_POSTING_STATUS"),
    "customerLedgerPosted": ("GET_CUSTOMER_LEDGER_ENTRY", "GET_TRANSACTION"),
    "visible": ("GET_ACCOUNT_REPORT", "GET_TRANSACTION"),
    "available": ("GET_AVAILABLE_BALANCE", "GET_LEDGER_BALANCE"),
    "spendable": ("GET_HOLD_STATUS", "GET_AVAILABLE_BALANCE"),
    "sourceReconciled": ("GET_NOSTRO_ENTRY", "GET_STATEMENT_ENTRY"),
    "destinationReconciled": ("GET_STATEMENT_ENTRY", "GET_CUSTOMER_LEDGER_ENTRY"),
    "endToEndReconciled": ("GET_RECONCILIATION_STATUS",),
}


def resolve_missing(vector: Mapping[str, str]) -> List[Dict[str, Any]]:
    """§43 — map each unproven leg to the observational verbs that can close it."""
    out = []
    for leg, state in vector.items():
        if state in ("PROVEN", "REFUTED"):
            continue
        for verb in _RESOLUTION_ORDER.get(leg, ()):
            out.append({"leg": leg, "state": state, "verb": verb})
    return out


def detect_conflict(claims: Sequence[Mapping[str, Any]]) -> Optional[Dict[str, Any]]:
    """§48 — EVIDENCE_CONFLICT when sources disagree on the same fact.
    Never guesses: conflict goes to reconciliation/investigation."""
    by_fact: Dict[str, List[Mapping[str, Any]]] = {}
    for c in claims:
        by_fact.setdefault(str(c.get("fact")), []).append(c)
    for fact, rows in by_fact.items():
        values = {str(r.get("value")) for r in rows}
        if len(values) > 1:
            return {
                "type": "EVIDENCE_CONFLICT",
                "fact": fact,
                "claims": [
                    {"source": r.get("source"), "value": r.get("value"),
                     "classification": r.get("classification")}
                    for r in rows
                ],
                "disposition": "RECONCILIATION_INVESTIGATION",
            }
    return None


def completeness_vector(vector: Mapping[str, str], hold_evidence: bool) -> Dict[str, str]:
    """§71 — per-domain completeness; never collapsed to a single number."""
    def _state(legs: Sequence[str]) -> str:
        states = [vector.get(l) for l in legs]
        if all(s == "PROVEN" for s in states):
            return "COMPLETE"
        if any(s == "PROVEN" for s in states):
            return "PARTIAL"
        if any(s == "CONFLICTED" for s in states):
            return "CONFLICTED"
        return "MISSING"

    return {
        "settlementEvidence": _state(["settlementFinal"]),
        "glEvidence": _state(["bankGlPosted"]),
        "customerLedgerEvidence": _state(["customerLedgerPosted"]),
        "visibilityEvidence": _state(["visible"]),
        "availabilityEvidence": _state(["available", "spendable"]),
        "holdEvidence": "COMPLETE" if hold_evidence else "MISSING",
        "reconciliationEvidence": _state(
            ["sourceReconciled", "destinationReconciled", "endToEndReconciled"]
        ),
    }


def data_quality_findings(ev: Mapping[str, List[Mapping[str, Any]]],
                          uetr: Optional[str]) -> List[Dict[str, Any]]:
    """§72 — quality defects that must not silently produce finality."""
    findings = []
    if uetr:
        try:
            uuid.UUID(uetr)
        except (ValueError, AttributeError):
            findings.append({"defect": "MALFORMED_UETR", "value": uetr})
    seen_refs = set()
    for e in ev.get("statement_entries", []):
        ref = e.get("account_servicer_reference")
        if ref:
            if ref in seen_refs:
                findings.append({"defect": "DUPLICATE_STATEMENT_REFERENCE", "ref": ref})
            seen_refs.add(ref)
        if not (e.get("value_date") or e.get("entry_date")):
            findings.append({"defect": "MISSING_VALUE_DATE", "id": e.get("id")})
        if e.get("currency") and e.get("expected_currency") and e["currency"] != e["expected_currency"]:
            findings.append({"defect": "CURRENCY_MISMATCH", "id": e.get("id")})
    return findings


# ---------------------------------------------------------------------------
# §16 BankEvidenceGateway — canonical dispatch
# ---------------------------------------------------------------------------


@dataclass
class GatewayResult:
    request: EvidenceRequestEnvelope
    response: Optional[EvidenceResponseEnvelope]
    outcome: str  # EVIDENCE_RECEIVED | CAPABILITY_NOT_AVAILABLE | ACCESS_REQUIRED | CIRCUIT_OPEN | RATE_LIMITED | ERROR
    alert: Optional[str] = None
    vault_record: Optional[Dict[str, Any]] = None


class BankEvidenceGateway:
    """§16 — canonical interface between Universal Settlement and authorised
    bank evidence sources. Adapters implement the verbs they truly support. """

    def __init__(
        self,
        registry,
        vault: Optional[EvidenceVault] = None,
        requests: Optional[AccessRequestRegister] = None,
    ) -> None:
        self.registry = registry
        self.vault = vault or EvidenceVault()
        self.access_requests = requests or AccessRequestRegister()
        self.breaker = CircuitBreaker()
        self.governor = BankEvidenceQueryGovernor()
        self._adapters: Dict[str, Callable[[EvidenceRequestEnvelope, Mapping[str, Any]], Optional[EvidenceResponseEnvelope]]] = {}
        self.request_log: List[GatewayResult] = []

    def register_adapter(self, verb: str, fn) -> None:
        self._adapters[verb] = fn

    # ------------------------------------------------------------ dispatch
    def request(
        self,
        verb: str,
        *,
        bank: str,
        payment: Mapping[str, Any],
        purpose: str = "delivery evidence",
        requested_by: str = "universal-settlement",
        reply_to: str = "sb://payment.confirmation.events",
        priority: str = "STANDARD",
        case_id: Optional[str] = None,
    ) -> GatewayResult:
        if verb not in EVIDENCE_VERBS:
            raise ValueError(f"unknown evidence verb {verb}")
        env = EvidenceRequestEnvelope.build(
            bank=bank, verb=verb, payment=payment, purpose=purpose,
            requested_by=requested_by, reply_to=reply_to, case_id=case_id,
        )
        profile = self.registry.profile(bank)
        cap, _leg = _VERB_CAPABILITY[verb]
        cap_status = profile.capability(cap)

        admitted, reason = self.governor.admit(bank, priority=priority)
        if not admitted:
            return self._log(GatewayResult(env, None, "RATE_LIMITED", "KRPT.BEV.QUERY_RATE_LIMITED"))

        if not self.breaker.allow(bank, cap):
            return self._log(GatewayResult(env, None, "CIRCUIT_OPEN", "EVIDENCE_SOURCE_DEGRADED"))

        if cap_status == CapabilityStatus.NOT_SUPPORTED:
            return self._log(GatewayResult(env, None, "CAPABILITY_NOT_AVAILABLE"))
        if cap_status != CapabilityStatus.AVAILABLE_AUTHORISED:
            # §45 — do not retry blindly; open the access-request workflow once.
            req = self.access_requests.require(
                bank, cap, justification=f"{verb} blocked: {cap_status}"
            )
            return self._log(
                GatewayResult(
                    env, None, "ACCESS_REQUIRED",
                    "KRPT.BEV.ACCESS_REQUIRED",
                    vault_record={"accessRequestId": req.request_id, "destination": req.destination},
                )
            )

        adapter = self._adapters.get(verb)
        if adapter is None:
            self.breaker.record(bank, cap, ok=False)
            return self._log(GatewayResult(env, None, "CAPABILITY_NOT_AVAILABLE"))
        try:
            resp = adapter(env, payment)
        except Exception:
            alert = self.breaker.record(bank, cap, ok=False)
            return self._log(GatewayResult(env, None, "ERROR", alert or "KRPT.BEV.REQUEST_FAILED"))
        if resp is None:
            self.breaker.record(bank, cap, ok=False)
            return self._log(GatewayResult(env, None, "NOT_FOUND", "KRPT.BEV.EVIDENCE_MISSING"))

        self.breaker.record(bank, cap, ok=True)
        stored = self.vault.store(resp, resp.payload)
        outcome = "EVIDENCE_RECEIVED"
        alert = None
        if not stored.get("stored"):
            alert = "OBSERVABILITY_FAILURE"
        elif resp.is_stale():
            alert = "EVIDENCE_STALE"
        return self._log(
            GatewayResult(env, resp, outcome, alert, vault_record=stored)
        )

    def _log(self, result: GatewayResult) -> GatewayResult:
        self.request_log.append(result)
        return result

    # --------------------------------------------------------------- audit
    def audit_trail(self) -> List[Dict[str, Any]]:
        """§92 — every query records who/what/why/when/bank/result."""
        return [
            {
                "who": r.request.requested_by,
                "what": r.request.verb,
                "why": r.request.purpose,
                "when": r.request.requested_at,
                "bank": r.request.bank,
                "scope": r.request.authorisation_context,
                "result": r.outcome,
            }
            for r in self.request_log
        ]


# ---------------------------------------------------------------------------
# §68 precedence — per-bank/per-state source ordering, never one global rank
# ---------------------------------------------------------------------------


class EvidencePrecedencePolicy:
    """Per (bank, leg) ordered acceptable sources. First source with evidence
    wins; absent config falls back to the global authority ranking."""

    def __init__(self, policy: Optional[Mapping[str, Mapping[str, List[str]]]] = None) -> None:
        # {bank: {leg: [source, source, ...]}}
        self._policy = dict(policy or {})

    def order(self, bank: str, leg: str) -> List[str]:
        return self._policy.get(bank, {}).get(leg, [])

    def select(self, bank: str, leg: str, evidence: Sequence[Mapping[str, Any]]) -> Optional[Mapping[str, Any]]:
        order = self.order(bank, leg)
        if not order:
            return max(
                evidence,
                key=lambda e: _CLASS_RANK.get(e.get("classification", "INFERRED"), 0),
                default=None,
            )
        for src in order:
            for e in evidence:
                if e.get("source") == src:
                    return e
        return None
