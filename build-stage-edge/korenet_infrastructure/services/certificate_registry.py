"""KoreNet Live Certificate Registry — validation & enforcement engine.

Loads the ``config/certificates/certificate-registry.json`` registry (source of
truth) and enforces the certificate governance policy that gates license
activation:

    NO CERTIFICATE  -> NO LICENSE
    EXPIRED         -> BLOCKED
    INVALID CHAIN   -> BLOCKED
    LEGAL PENDING   -> BLOCKED (QUANTUM_LEGAL approval required)

The engine is **fail-closed**: any missing / expired / invalid / malformed
certificate blocks the associated license and routes a structured event to the
mapped Azure Service Bus topic (which the EventBus connector fans out to the
mapped Teams channel). No enforcement decision is ever silently swallowed —
every blocker emits an event carrying a ``correlationId``.

This module performs **no state-changing / financial-execution** work. It reads
the registry, computes ``compliance_status`` per license, and emits
observability/compliance events only.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional

from korenet_infrastructure.services.certificate_chain import verify_chain

logger = logging.getLogger("korenet.certificate_registry")

SOURCE = "certificate-registry-engine"


def _resolve_registry_path() -> str:
    """Resolve the registry config location across dev and in-image layouts.

    Order: ``KORENET_CERT_REGISTRY_PATH`` env override → repo-root
    ``config/certificates/`` (local/dev) → package-bundled
    ``korenet_infrastructure/config/certificates/`` (shipped in the container
    image). Falls back to the repo-root path so the loader fails closed with a
    clear message when the registry is genuinely absent.
    """
    override = os.environ.get("KORENET_CERT_REGISTRY_PATH")
    if override:
        return override
    here = os.path.abspath(__file__)
    pkg_dir = os.path.dirname(os.path.dirname(here))  # korenet_infrastructure/
    repo_root = os.path.dirname(pkg_dir)  # repo root (or /app in-image)
    rel = os.path.join("config", "certificates", "certificate-registry.json")
    candidates = [
        os.path.join(repo_root, rel),
        os.path.join(pkg_dir, rel),
    ]
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate
    return candidates[0]


# Default location of the registry config (resolved across dev / in-image).
_DEFAULT_REGISTRY_PATH = _resolve_registry_path()

# How far ahead of expiry a certificate is considered EXPIRING_SOON (rule 5).
_EXPIRING_SOON_DAYS = int(os.environ.get("KORENET_CERT_EXPIRING_SOON_DAYS", "30"))

# ---------------------------------------------------------------------------
# Status / severity constants
# ---------------------------------------------------------------------------
STATUS_ACTIVE = "ACTIVE"
STATUS_EXPIRING_SOON = "EXPIRING_SOON"
STATUS_EXPIRED = "EXPIRED"
STATUS_REVOKED = "REVOKED"
STATUS_MISSING = "MISSING_CERT_DATA"
STATUS_INVALID_CHAIN = "INVALID_CHAIN"
STATUS_PENDING = "PENDING_VALIDATION"

COMPLIANCE_COMPLIANT = "COMPLIANT"
COMPLIANCE_BLOCKED = "BLOCKED"

SEV_INFO = "INFO"
SEV_WARNING = "WARNING"
SEV_HIGH = "HIGH"
SEV_CRITICAL = "CRITICAL"


class CertificateRegistryError(Exception):
    """Raised when the registry itself is unusable (fail-closed at load time)."""


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------
@dataclass
class RequirementResult:
    """Outcome of validating a single required certificate type on a license."""

    certificate_type: str
    certificate_id: Optional[str]
    status: str
    blocking: bool
    reason: Optional[str] = None


@dataclass
class LicenseResult:
    """Aggregated compliance outcome for one license / addon of an entity."""

    entity: str
    license_type: str
    kind: str  # "license" | "addon"
    compliance_status: str
    requirements: List[RequirementResult] = field(default_factory=list)
    blockers: List[str] = field(default_factory=list)

    @property
    def activation_allowed(self) -> bool:
        return self.compliance_status == COMPLIANCE_COMPLIANT


@dataclass
class ValidationReport:
    """Top-level result of a full registry validation pass."""

    correlation_id: str
    generated_at: str
    licenses: List[LicenseResult] = field(default_factory=list)
    events_emitted: int = 0

    @property
    def blocked(self) -> List[LicenseResult]:
        return [lr for lr in self.licenses if not lr.activation_allowed]

    @property
    def all_compliant(self) -> bool:
        return all(lr.activation_allowed for lr in self.licenses)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "correlationId": self.correlation_id,
            "generatedAt": self.generated_at,
            "allCompliant": self.all_compliant,
            "eventsEmitted": self.events_emitted,
            "licenses": [
                {
                    "entity": lr.entity,
                    "licenseType": lr.license_type,
                    "kind": lr.kind,
                    "complianceStatus": lr.compliance_status,
                    "activationAllowed": lr.activation_allowed,
                    "blockers": lr.blockers,
                    "requirements": [
                        {
                            "certificateType": r.certificate_type,
                            "certificateId": r.certificate_id,
                            "status": r.status,
                            "blocking": r.blocking,
                            "reason": r.reason,
                        }
                        for r in lr.requirements
                    ],
                }
                for lr in self.licenses
            ],
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _parse_iso(value: Any) -> Optional[datetime]:
    """Parse an ISO-8601 timestamp into a tz-aware UTC datetime, else None."""
    if not value or not isinstance(value, str):
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _default_publish(topic: str, payload: Dict[str, Any]) -> None:
    """Publish via the process-wide EventBus singleton.

    Imported lazily so that importing this module (e.g. in unit tests) never
    requires Service Bus wiring. Never raises — publish failures are logged and
    the caller's enforcement decision still stands.
    """
    try:
        from korenet_infrastructure.middleware.event_bus_singleton import _publish

        _publish(topic, payload)
    except Exception as exc:  # pragma: no cover - defensive; singleton is no-raise
        logger.error(
            json.dumps(
                {
                    "source": SOURCE,
                    "severity": SEV_CRITICAL,
                    "message": "eventbus publish failed",
                    "topic": topic,
                    "error": str(exc),
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
        )


# ---------------------------------------------------------------------------
# Engine
# ---------------------------------------------------------------------------
class CertificateRegistryValidator:
    """Validates the certificate registry and enforces the activation policy."""

    def __init__(
        self,
        registry: Dict[str, Any],
        publish_fn: Optional[Callable[[str, Dict[str, Any]], None]] = None,
        now: Optional[datetime] = None,
        correlation_id: Optional[str] = None,
    ) -> None:
        if not isinstance(registry, dict):
            raise CertificateRegistryError("registry must be a dict")
        self.registry = registry
        self._publish = publish_fn or _default_publish
        self._now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
        self.correlation_id = (
            correlation_id or f"CERT-VAL-{uuid.uuid4().hex[:12].upper()}"
        )

        gov = registry.get("governance", {})
        self._block_on_missing = gov.get("block_on_missing_certificate", True)
        self._block_on_expired = gov.get("block_on_expired_certificate", True)
        self._block_on_invalid_chain = gov.get("block_on_invalid_chain", True)
        self._legal_authority = gov.get("legal_authority", "QUANTUM_LEGAL")

        eb = registry.get("eventbus", {})
        self._topics: Dict[str, str] = eb.get("topics", {})
        self._routing: Dict[str, str] = eb.get("routing_rules", {})
        self._teams_channels: Dict[str, str] = registry.get("teams_channels", {})

        # Index the certificate inventory by (entity, license_type, cert_type).
        self._inventory: Dict[tuple, Dict[str, Any]] = {}
        for cert in registry.get("certificate_inventory", []) or []:
            key = (
                cert.get("entity"),
                cert.get("license_type"),
                cert.get("certificate_type"),
            )
            self._inventory[key] = cert

        self._events_emitted = 0

    # -- classification -----------------------------------------------------
    @classmethod
    def load(
        cls,
        path: Optional[str] = None,
        **kwargs: Any,
    ) -> "CertificateRegistryValidator":
        """Load the registry JSON from disk (fail-closed on any read error)."""
        registry_path = path or _resolve_registry_path()
        try:
            with open(registry_path, "r", encoding="utf-8") as fh:
                registry = json.load(fh)
        except (OSError, ValueError) as exc:
            raise CertificateRegistryError(
                f"unable to load certificate registry from {registry_path}: {exc}"
            ) from exc
        return cls(registry, **kwargs)

    def _teams_channel_for_topic(self, topic: str) -> Optional[str]:
        if topic == self._topics.get("compliance_events"):
            return self._teams_channels.get("compliance_errors")
        if topic == self._topics.get("vault_errors"):
            return self._teams_channels.get("vault_errors")
        if topic == self._topics.get("payment_errors"):
            return self._teams_channels.get("payment_errors")
        return None

    def _emit(
        self, topic: str, event_type: str, severity: str, details: Dict[str, Any]
    ) -> None:
        """Emit a structured event to a Service Bus topic and log it as JSON.

        Every event carries correlationId, severity, timestamp and source so
        that no enforcement decision is silently dropped (no_silent_failures).
        """
        if not topic:
            # Fail-closed: a routing gap must not silence an enforcement event.
            topic = self._topics.get("vault_errors", "korenet-vault-errors")
            severity = SEV_CRITICAL
        payload: Dict[str, Any] = {
            "event_type": event_type,
            "severity": severity,
            "correlationId": self.correlation_id,
            "source": SOURCE,
            "timestamp": self._now.isoformat(),
            **details,
        }
        channel = self._teams_channel_for_topic(topic)
        if channel:
            payload["teams_channel"] = channel

        logger.log(
            logging.ERROR if severity in (SEV_HIGH, SEV_CRITICAL) else logging.INFO,
            json.dumps(payload, default=str),
        )
        self._publish(topic, payload)
        self._events_emitted += 1

    # -- per-certificate evaluation ----------------------------------------
    def _evaluate_certificate(
        self, entity: str, license_type: str, cert_type: str
    ) -> RequirementResult:
        cert = self._inventory.get((entity, license_type, cert_type))

        # Rule 1 — NO_CERTIFICATE_NO_LICENSE
        if cert is None:
            self._emit(
                self._routing.get("missing_certificate"),
                "CERTIFICATE_MISSING",
                SEV_HIGH,
                {
                    "entity": entity,
                    "license_type": license_type,
                    "required_certificate_type": cert_type,
                },
            )
            return RequirementResult(
                certificate_type=cert_type,
                certificate_id=None,
                status=STATUS_MISSING,
                blocking=self._block_on_missing,
                reason="required certificate not present in inventory",
            )

        cert_id = cert.get("certificate_id")

        # Fail-closed: malformed record (no parseable expiry) is a runtime failure.
        expiry = _parse_iso(cert.get("expiry_date"))
        if expiry is None:
            self._emit(
                self._routing.get("certificate_runtime_failure"),
                "CERTIFICATE_RUNTIME_FAILURE",
                SEV_CRITICAL,
                {
                    "certificate_id": cert_id,
                    "entity": entity,
                    "license_type": license_type,
                    "certificate_type": cert_type,
                    "reason": "missing or unparseable expiry_date",
                },
            )
            return RequirementResult(
                cert_type,
                cert_id,
                STATUS_MISSING,
                True,
                "missing or unparseable expiry_date",
            )

        # Revoked certificates always block.
        if str(cert.get("status", "")).upper() == STATUS_REVOKED:
            self._emit(
                self._routing.get("invalid_certificate_chain"),
                "CERTIFICATE_REVOKED",
                SEV_CRITICAL,
                {
                    "certificate_id": cert_id,
                    "entity": entity,
                    "license_type": license_type,
                    "certificate_type": cert_type,
                },
            )
            return RequirementResult(
                cert_type, cert_id, STATUS_REVOKED, True, "certificate revoked"
            )

        # Rule 3 — INVALID_CHAIN_BLOCK. Cryptographically verify the chain when
        # PEM material is present. When no PEM is available there is nothing to
        # verify, so we fail closed: the chain passes only on an explicit
        # attested ``chain_valid: true``. An unset (null) or false attestation
        # blocks — no trust-by-absence.
        chain_result = verify_chain(cert, self._now)
        if chain_result.verified is True:
            chain_invalid = False
            chain_reason = None
        elif chain_result.verified is False:
            chain_invalid = True
            chain_reason = chain_result.reason or "chain signature verification failed"
        else:
            attested = cert.get("chain_valid") is True
            chain_invalid = not attested
            chain_reason = (
                "attested chain_valid=false"
                if cert.get("chain_valid") is False
                else "chain unverifiable: no PEM material and chain_valid not attested true"
            )
        if chain_invalid:
            self._emit(
                self._routing.get("invalid_certificate_chain"),
                "CERTIFICATE_INVALID_CHAIN",
                SEV_CRITICAL,
                {
                    "certificate_id": cert_id,
                    "entity": entity,
                    "license_type": license_type,
                    "certificate_type": cert_type,
                    "reason": chain_reason,
                },
            )
            return RequirementResult(
                cert_type,
                cert_id,
                STATUS_INVALID_CHAIN,
                self._block_on_invalid_chain,
                f"certificate chain validation failed: {chain_reason}",
            )

        # Rule 2 — EXPIRED_CERTIFICATE_BLOCK
        if expiry < self._now:
            self._emit(
                self._routing.get("expired_certificate"),
                "CERTIFICATE_EXPIRED",
                SEV_HIGH,
                {
                    "certificate_id": cert_id,
                    "entity": entity,
                    "license_type": license_type,
                    "expiry_date": cert.get("expiry_date"),
                },
            )
            return RequirementResult(
                cert_type,
                cert_id,
                STATUS_EXPIRED,
                self._block_on_expired,
                "certificate expired",
            )

        # Rule 4 — LEGAL_OVERRIDE_REQUIRED (activation blocked until legal approves)
        if cert.get("legal_approval_required") and not cert.get(
            "legal_approval_granted"
        ):
            self._emit(
                self._routing.get("missing_certificate"),
                "CERTIFICATE_LEGAL_APPROVAL_REQUIRED",
                SEV_WARNING,
                {
                    "certificate_id": cert_id,
                    "entity": entity,
                    "license_type": license_type,
                    "certificate_type": cert_type,
                    "legal_authority": self._legal_authority,
                },
            )
            return RequirementResult(
                cert_type,
                cert_id,
                STATUS_PENDING,
                True,
                f"{self._legal_authority} approval required before activation",
            )

        # Rule 5 — AUTO_RENEW_ENFORCEMENT (non-blocking; initiate renewal ahead of expiry)
        if expiry - self._now <= timedelta(days=_EXPIRING_SOON_DAYS):
            if cert.get("auto_renew"):
                self._emit(
                    self._topics.get("certificate_events"),
                    "CERTIFICATE_RENEWAL_INITIATED",
                    SEV_WARNING,
                    {
                        "certificate_id": cert_id,
                        "entity": entity,
                        "license_type": license_type,
                        "certificate_type": cert_type,
                        "expiry_date": cert.get("expiry_date"),
                    },
                )
            return RequirementResult(
                cert_type, cert_id, STATUS_EXPIRING_SOON, False, "expiring soon"
            )

        return RequirementResult(cert_type, cert_id, STATUS_ACTIVE, False, None)

    # -- license / entity aggregation --------------------------------------
    def _validate_license(
        self, entity: str, license_type: str, block: Dict[str, Any], kind: str
    ) -> LicenseResult:
        required = block.get("required_certificate_types", []) or []
        result = LicenseResult(
            entity=entity,
            license_type=license_type,
            kind=kind,
            compliance_status=COMPLIANCE_COMPLIANT,
        )
        for cert_type in required:
            req = self._evaluate_certificate(entity, license_type, cert_type)
            result.requirements.append(req)
            if req.blocking:
                result.blockers.append(f"{cert_type}:{req.status}")

        result.compliance_status = (
            COMPLIANCE_BLOCKED if result.blockers else COMPLIANCE_COMPLIANT
        )
        # Reflect the computed status back onto the in-memory registry block.
        block["compliance_status"] = result.compliance_status

        if result.activation_allowed:
            self._emit(
                self._topics.get("certificate_events"),
                "CERTIFICATE_REGISTERED",
                SEV_INFO,
                {
                    "entity": entity,
                    "license_type": license_type,
                    "kind": kind,
                    "status": COMPLIANCE_COMPLIANT,
                },
            )
        return result

    def validate(self) -> ValidationReport:
        """Run a full validation pass over every entity license and addon."""
        report = ValidationReport(
            correlation_id=self.correlation_id,
            generated_at=self._now.isoformat(),
        )
        for entity, ent_block in (self.registry.get("entities", {}) or {}).items():
            for license_type, lic_block in (
                ent_block.get("licenses", {}) or {}
            ).items():
                report.licenses.append(
                    self._validate_license(entity, license_type, lic_block, "license")
                )
            for addon_type, addon_block in (ent_block.get("addons", {}) or {}).items():
                report.licenses.append(
                    self._validate_license(entity, addon_type, addon_block, "addon")
                )
        report.events_emitted = self._events_emitted
        logger.info(
            json.dumps(
                {
                    "source": SOURCE,
                    "severity": SEV_INFO,
                    "message": "certificate registry validation complete",
                    "correlationId": self.correlation_id,
                    "allCompliant": report.all_compliant,
                    "blockedLicenses": len(report.blocked),
                    "eventsEmitted": report.events_emitted,
                    "timestamp": self._now.isoformat(),
                }
            )
        )
        return report


def validate_registry(path: Optional[str] = None, **kwargs: Any) -> ValidationReport:
    """Convenience: load the registry from disk and run a validation pass."""
    return CertificateRegistryValidator.load(path, **kwargs).validate()
