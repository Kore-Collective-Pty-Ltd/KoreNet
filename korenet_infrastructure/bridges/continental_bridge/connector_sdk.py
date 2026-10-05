"""Continental Bridge connector SDK (§4, §26, §29).

Every institution integration is *configuration + adapter*: a subclass of
``BridgeConnectorAdapter`` that overrides only the verbs the institution
genuinely supports. Unsupported verbs raise ``CapabilityNotSupported`` — they
never return a synthesised answer.

Safety contract enforced by the base class (adapters cannot bypass it):

* ``submitInstruction`` / ``cancelInstruction`` are NO_RETRY by default. A
  retry is attempted only when the adapter declares the rail idempotent for
  that verb AND the instruction carries an idempotency key whose content
  fingerprint matches the original submission.
* Read verbs are SAFE_RETRY with exponential backoff.
* A circuit breaker opens after consecutive failures; while open, calls fail
  fast with ``ConnectorDegraded`` and the health state is DEGRADED/OFFLINE.
* Every response is wrapped in ``ConnectorResult`` carrying an
  ``EvidenceOrigin``; adapters may only claim EXTERNALLY_AUTHORITATIVE when the
  data came from the institution's response, never for KoreNet-side state.
"""

from __future__ import annotations

import hashlib
import json
import random
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from .canonical import (
    BridgeCapability,
    BridgeConnector,
    BridgeEvidence,
    BridgeHealth,
    BridgeInstruction,
    EvidenceOrigin,
    Hosting,
    InstitutionClass,
    Protocol,
    _iso,
)
from .models import CapabilityState, HealthState, RetryClass

VERBS = (
    "connect",
    "authenticate",
    "healthCheck",
    "submitInstruction",
    "cancelInstruction",
    "queryInstruction",
    "queryAccount",
    "queryBalance",
    "queryLedger",
    "queryTransaction",
    "queryConfirmation",
    "querySettlement",
    "receiveEvent",
    "normalizeEvent",
    "produceEvidence",
)

FINANCIAL_VERBS = frozenset({"submitInstruction", "cancelInstruction"})
READ_VERBS = frozenset(VERBS) - FINANCIAL_VERBS - {"receiveEvent", "normalizeEvent", "produceEvidence"}


class ConnectorError(RuntimeError):
    pass


class CapabilityNotSupported(ConnectorError):
    def __init__(self, connector_id: str, verb: str):
        super().__init__(f"{connector_id}: '{verb}' not supported by this institution integration")
        self.verb = verb


class ConnectorDegraded(ConnectorError):
    pass


class UnsafeRetryRefused(ConnectorError):
    pass


class TransientConnectorError(ConnectorError):
    """Raised by adapters for errors that are safe to retry on read verbs."""


@dataclass
class ConnectorResult:
    verb: str
    origin: EvidenceOrigin
    data: Dict[str, Any]
    evidence: Optional[BridgeEvidence] = None
    attempts: int = 1
    latency_ms: int = 0


@dataclass
class CircuitBreaker:
    failure_threshold: int = 5
    reset_after_s: float = 60.0
    failures: int = 0
    opened_at: Optional[float] = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def allow(self) -> bool:
        with self._lock:
            if self.opened_at is None:
                return True
            if time.monotonic() - self.opened_at >= self.reset_after_s:
                return True  # half-open: one trial call
            return False

    def record(self, ok: bool) -> None:
        with self._lock:
            if ok:
                self.failures, self.opened_at = 0, None
            else:
                self.failures += 1
                if self.failures >= self.failure_threshold:
                    self.opened_at = time.monotonic()

    @property
    def state(self) -> str:
        if self.opened_at is None:
            return "CLOSED"
        return "HALF_OPEN" if time.monotonic() - self.opened_at >= self.reset_after_s else "OPEN"


class BridgeConnectorAdapter:
    """Base adapter. Subclasses implement ``_<verb>`` methods for supported verbs."""

    template: str = "GENERIC"
    institution_class: InstitutionClass = InstitutionClass.COMMERCIAL_BANK
    protocols: tuple = ()
    hosting: Hosting = Hosting.KORENET_HOSTED
    #: verbs for which the rail itself dedupes on idempotency key (declared, evidence-backed)
    rail_idempotent_verbs: frozenset = frozenset()

    def __init__(self, connector_id: str, institution_id: str, *, config: Optional[Dict[str, Any]] = None,
                 credential_resolver: Optional[Callable[[str], Optional[str]]] = None,
                 max_read_attempts: int = 3, backoff_base_s: float = 0.2,
                 breaker: Optional[CircuitBreaker] = None, sleep: Callable[[float], None] = time.sleep):
        self.connector_id = connector_id
        self.institution_id = institution_id
        self.config = config or {}
        self._resolve = credential_resolver or (lambda _ref: None)
        self.max_read_attempts = max_read_attempts
        self.backoff_base_s = backoff_base_s
        self.breaker = breaker or CircuitBreaker()
        self._sleep = sleep
        self._submissions: Dict[str, str] = {}  # idempotency key → fingerprint
        self.health = BridgeHealth()

    # -- descriptor -------------------------------------------------------
    def supported_verbs(self) -> List[str]:
        return [v for v in VERBS if callable(getattr(self, f"_{v}", None))]

    def descriptor(self) -> BridgeConnector:
        cred_ref = self.config.get("credentialRef")
        return BridgeConnector(
            connector_id=self.connector_id,
            institution_id=self.institution_id,
            template=self.template,
            protocols=list(self.protocols),
            capabilities={
                v: BridgeCapability(v, CapabilityState.SUPPORTED if v in self.supported_verbs() else CapabilityState.UNSUPPORTED)
                for v in VERBS
            },
            hosting=self.hosting,
            credentials_present=bool(cred_ref and self._resolve(cred_ref)),
            health=self.health,
        )

    # -- dispatch ---------------------------------------------------------
    def call(self, verb: str, *args: Any, **kwargs: Any) -> ConnectorResult:
        if verb not in VERBS:
            raise ValueError(f"unknown connector verb {verb!r}")
        impl = getattr(self, f"_{verb}", None)
        if not callable(impl):
            raise CapabilityNotSupported(self.connector_id, verb)
        if not self.breaker.allow():
            self._set_health(HealthState.DEGRADED, f"circuit {self.breaker.state}")
            raise ConnectorDegraded(f"{self.connector_id}: circuit breaker open")
        if verb in FINANCIAL_VERBS:
            return self._financial(verb, impl, *args, **kwargs)
        attempts = self.max_read_attempts if verb in READ_VERBS else 1
        return self._with_retry(verb, impl, attempts, *args, **kwargs)

    def retry_class(self, verb: str) -> RetryClass:
        if verb in FINANCIAL_VERBS:
            return RetryClass.IDEMPOTENT_RETRY if verb in self.rail_idempotent_verbs else RetryClass.NO_RETRY
        return RetryClass.SAFE_RETRY if verb in READ_VERBS else RetryClass.NO_RETRY

    def _with_retry(self, verb: str, impl: Callable, attempts: int, *args: Any, **kwargs: Any) -> ConnectorResult:
        last: Optional[Exception] = None
        for n in range(1, attempts + 1):
            t0 = time.monotonic()
            try:
                res = impl(*args, **kwargs)
            except TransientConnectorError as exc:
                last = exc
                self.breaker.record(False)
                if n < attempts:
                    self._sleep(self.backoff_base_s * (2 ** (n - 1)) * (1 + random.random() * 0.1))
                continue
            except Exception:
                self.breaker.record(False)
                raise
            self.breaker.record(True)
            res.attempts, res.latency_ms = n, int((time.monotonic() - t0) * 1000)
            return self._guard_origin(verb, res)
        self._set_health(HealthState.DEGRADED, f"{verb} failed after {attempts} attempts")
        raise ConnectorDegraded(f"{self.connector_id}: {verb} failed after {attempts} attempts: {last}")

    def _financial(self, verb: str, impl: Callable, instruction: BridgeInstruction, **kwargs: Any) -> ConnectorResult:
        if not instruction.idempotency_key:
            raise UnsafeRetryRefused("financial verbs require an idempotency key")
        fp = instruction.fingerprint()
        key = f"{verb}:{instruction.idempotency_key}"
        prior = self._submissions.get(key)
        if prior is not None and prior != fp:
            raise UnsafeRetryRefused("idempotency key reused with different instruction content")
        if prior is not None and verb not in self.rail_idempotent_verbs:
            raise UnsafeRetryRefused(
                f"{verb} already attempted for this key and the rail does not dedupe — "
                "query status (queryInstruction) instead of resubmitting"
            )
        self._submissions[key] = fp
        t0 = time.monotonic()
        try:
            res = impl(instruction, **kwargs)
        except Exception:
            self.breaker.record(False)
            raise  # never auto-retried: outcome is ambiguous, the caller must query
        self.breaker.record(True)
        res.latency_ms = int((time.monotonic() - t0) * 1000)
        return self._guard_origin(verb, res)

    def _guard_origin(self, verb: str, res: ConnectorResult) -> ConnectorResult:
        if res.origin is EvidenceOrigin.EXTERNALLY_AUTHORITATIVE and not res.data.get("_institutionResponse"):
            # adapters must mark data that came from the institution; anything else is downgraded
            res.origin = EvidenceOrigin.INFERRED
        if res.evidence is None:
            payload = json.dumps(res.data, sort_keys=True, default=str)
            res.evidence = BridgeEvidence(
                evidence_id=f"BE-{hashlib.sha256((self.connector_id + verb + payload).encode()).hexdigest()[:24]}",
                connector_id=self.connector_id,
                origin=res.origin,
                evidence_type=f"CONNECTOR.{verb}",
                payload_hash=hashlib.sha256(payload.encode()).hexdigest(),
            )
        return res

    def _set_health(self, state: HealthState, detail: str) -> None:
        self.health = BridgeHealth(state=state, observed_at=_iso(), source=f"connector:{self.connector_id}", detail=detail)

    # -- default healthCheck uses the breaker + adapter probe -------------
    def probe(self) -> BridgeHealth:
        if not callable(getattr(self, "_healthCheck", None)):
            self.health = BridgeHealth(state=HealthState.UNKNOWN, observed_at=_iso(), source="NO_PROBE", detail="healthCheck not supported")
            return self.health
        try:
            res = self.call("healthCheck")
            ok = bool(res.data.get("ok"))
            self._set_health(HealthState.HEALTHY if ok else HealthState.DEGRADED, res.data.get("detail", ""))
            self.health.latency_ms = res.latency_ms
        except ConnectorError as exc:
            self._set_health(HealthState.OFFLINE if self.breaker.state == "OPEN" else HealthState.DEGRADED, str(exc))
        return self.health


class NotConfiguredConnector(BridgeConnectorAdapter):
    """Placeholder for a catalogued institution with no credentialed channel.

    Supports nothing. Exists so the topology can show the institution honestly
    as NOT_CONFIGURED rather than omitting or faking it.
    """

    template = "NOT_CONFIGURED"


# ---------------------------------------------------------------------------
# §29 institution templates — required/optional verbs + expected evidence
# ---------------------------------------------------------------------------

TEMPLATES: Dict[str, Dict[str, Any]] = {
    "COMMERCIAL_BANK": {
        "institutionClass": InstitutionClass.COMMERCIAL_BANK,
        "protocols": [Protocol.REST, Protocol.ISO20022, Protocol.SFTP, Protocol.SWIFT_FIN],
        "required": ["connect", "authenticate", "healthCheck", "queryBalance", "queryTransaction", "receiveEvent", "normalizeEvent", "produceEvidence"],
        "optional": ["submitInstruction", "cancelInstruction", "queryInstruction", "queryAccount", "queryLedger", "queryConfirmation"],
        "evidence": ["CAMT053_STATEMENT", "CAMT054_NOTIFICATION", "MT940_STATEMENT", "PAIN002", "API_BALANCE_POLL"],
    },
    "CENTRAL_BANK": {
        "institutionClass": InstitutionClass.CENTRAL_BANK,
        "protocols": [Protocol.ISO20022, Protocol.SWIFT_FIN, Protocol.MQ],
        "required": ["connect", "authenticate", "healthCheck", "querySettlement", "receiveEvent", "normalizeEvent", "produceEvidence"],
        "optional": ["queryBalance", "queryLedger", "queryConfirmation"],
        "evidence": ["PACS002_STATUS", "CAMT053_STATEMENT", "CLEARING_CONFIRMATION"],
    },
    "DIGITAL_BANK": {
        "institutionClass": InstitutionClass.DIGITAL_BANK,
        "protocols": [Protocol.REST, Protocol.WEBHOOK],
        "required": ["connect", "authenticate", "healthCheck", "queryBalance", "queryTransaction", "receiveEvent", "normalizeEvent", "produceEvidence"],
        "optional": ["submitInstruction", "cancelInstruction", "queryInstruction", "queryAccount"],
        "evidence": ["API_TRANSACTION_POLL", "API_BALANCE_POLL", "LEDGER_EVENT"],
    },
    "CORRESPONDENT_BANK": {
        "institutionClass": InstitutionClass.CORRESPONDENT_BANK,
        "protocols": [Protocol.SWIFT_FIN, Protocol.ISO20022],
        "required": ["connect", "authenticate", "healthCheck", "queryLedger", "receiveEvent", "normalizeEvent", "produceEvidence"],
        "optional": ["submitInstruction", "queryConfirmation", "querySettlement"],
        "evidence": ["MT950_STATEMENT", "CAMT053_STATEMENT", "MT910_CREDIT_CONFIRMATION"],
    },
    "RTGS": {
        "institutionClass": InstitutionClass.RTGS,
        "protocols": [Protocol.ISO20022, Protocol.MQ],
        "required": ["connect", "authenticate", "healthCheck", "querySettlement", "receiveEvent", "normalizeEvent", "produceEvidence"],
        "optional": ["submitInstruction", "queryInstruction", "queryBalance"],
        "evidence": ["PACS002_STATUS", "CLEARING_CONFIRMATION"],
    },
    "ACH": {
        "institutionClass": InstitutionClass.ACH,
        "protocols": [Protocol.SFTP, Protocol.ISO20022],
        "required": ["connect", "authenticate", "healthCheck", "receiveEvent", "normalizeEvent", "produceEvidence"],
        "optional": ["submitInstruction", "queryInstruction", "querySettlement"],
        "evidence": ["PACS002_STATUS", "CLEARING_CONFIRMATION"],
    },
    "INSTANT_PAYMENTS": {
        "institutionClass": InstitutionClass.INSTANT_PAYMENTS,
        "protocols": [Protocol.ISO20022, Protocol.REST],
        "required": ["connect", "authenticate", "healthCheck", "queryInstruction", "receiveEvent", "normalizeEvent", "produceEvidence"],
        "optional": ["submitInstruction", "queryConfirmation"],
        "evidence": ["PACS002_STATUS"],
    },
    "CSD": {
        "institutionClass": InstitutionClass.CSD,
        "protocols": [Protocol.ISO20022, Protocol.SWIFT_FIN],
        "required": ["connect", "authenticate", "healthCheck", "querySettlement", "queryLedger", "receiveEvent", "normalizeEvent", "produceEvidence"],
        "optional": ["submitInstruction", "cancelInstruction"],
        "evidence": ["CLEARING_CONFIRMATION", "LEDGER_EVENT"],
    },
    "CUSTODIAN": {
        "institutionClass": InstitutionClass.CUSTODIAN,
        "protocols": [Protocol.SWIFT_FIN, Protocol.REST, Protocol.SFTP],
        "required": ["connect", "authenticate", "healthCheck", "queryBalance", "queryLedger", "receiveEvent", "normalizeEvent", "produceEvidence"],
        "optional": ["submitInstruction", "queryTransaction"],
        "evidence": ["MT950_STATEMENT", "LEDGER_EVENT"],
    },
    "TREASURY": {
        "institutionClass": InstitutionClass.TREASURY,
        "protocols": [Protocol.REST, Protocol.DATABASE],
        "required": ["connect", "authenticate", "healthCheck", "queryBalance", "queryLedger", "produceEvidence"],
        "optional": ["queryTransaction", "receiveEvent", "normalizeEvent"],
        "evidence": ["LEDGER_OBSERVATION"],
    },
    "SOVEREIGN_TREASURY": {
        "institutionClass": InstitutionClass.SOVEREIGN_TREASURY,
        "protocols": [Protocol.ISO20022, Protocol.SWIFT_FIN, Protocol.SFTP],
        "required": ["connect", "authenticate", "healthCheck", "queryLedger", "querySettlement", "receiveEvent", "normalizeEvent", "produceEvidence"],
        "optional": ["queryBalance"],
        "evidence": ["CAMT053_STATEMENT", "CLEARING_CONFIRMATION"],
    },
    "DLT_NETWORK": {
        "institutionClass": InstitutionClass.DLT_NETWORK,
        "protocols": [Protocol.DLT_RPC, Protocol.SMART_CONTRACT],
        "required": ["connect", "healthCheck", "queryTransaction", "queryLedger", "receiveEvent", "normalizeEvent", "produceEvidence"],
        "optional": ["submitInstruction", "queryBalance", "querySettlement"],
        "evidence": ["DLT_FINALISED_TX"],
    },
}


def template_conformance(adapter: BridgeConnectorAdapter, template: str) -> Dict[str, Any]:
    t = TEMPLATES[template]
    supported = set(adapter.supported_verbs())
    missing = [v for v in t["required"] if v not in supported]
    return {
        "connectorId": adapter.connector_id,
        "template": template,
        "conformant": not missing,
        "missingRequired": missing,
        "optionalSupported": [v for v in t["optional"] if v in supported],
        "retryClasses": {v: adapter.retry_class(v).value for v in supported},
    }


def sdk_contract() -> Dict[str, Any]:
    return {
        "verbs": list(VERBS),
        "financialVerbs": sorted(FINANCIAL_VERBS),
        "readVerbs": sorted(READ_VERBS),
        "retrySemantics": {
            "readVerbs": RetryClass.SAFE_RETRY.value,
            "financialVerbs": f"{RetryClass.NO_RETRY.value} unless rail_idempotent_verbs declares {RetryClass.IDEMPOTENT_RETRY.value}",
        },
        "evidenceOrigins": [o.value for o in EvidenceOrigin],
        "templates": {
            k: {"institutionClass": v["institutionClass"].value, "protocols": [p.value for p in v["protocols"]],
                "required": v["required"], "optional": v["optional"], "evidence": v["evidence"]}
            for k, v in TEMPLATES.items()
        },
    }
