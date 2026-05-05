"""
KoreNet Licensing Orchestrator — Sovereign Rail License Management

Manages licenses for all KoreNet sovereign rails and services:
- Issue and renew rail operating licenses
- Track license expiry and compliance
- Revoke licenses for non-compliant rails
- Sovereign license ledger with LICK evidence

Kill-switch: LICENSING-KILL-OVERRIDE-OMEGA
VERSION: 7.7.7
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

logger = logging.getLogger("KoreNet.Sovereign.LicensingOrchestrator")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "LICENSING-KILL-OVERRIDE-OMEGA"

LICENSING_API_URL = os.environ.get(
    "LICENSING_ORCHESTRATOR_API_URL",
    "https://api.korenet.cloud/api/v1/licensing",
)

LICENSE_VALIDITY_DAYS = 365

LICENSED_RAILS = [
    "SAMOS_RTGS", "PASA_EFT", "SWIFT_GPI", "ZIG_RAIL",
    "EUROCLEAR", "CLEARSTREAM", "FNB_EFT", "ABSA_EFT",
    "INVESTEC", "STANLIB", "CAPITEC_EFT",
]

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [licensing_orchestrator]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [licensing_orchestrator]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class RailLicense:
    license_id: str
    rail: str
    license_type: str
    status: str
    issued_at: str = field(default_factory=utcnow)
    expires_at: str = ""
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class LicenseRevocation:
    revocation_id: str
    license_id: str
    rail: str
    reason: str
    revoked_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class LicensingOrchestrator:
    """
    KoreNet sovereign rail licensing orchestrator.
    """

    def __init__(self, hmac_key=None, env=None, evidence_root=None) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._licenses: Dict[str, RailLicense] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("LICENSING_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — LicensingOrchestrator halted")

    def issue_license(self, rail: str, license_type: str = "OPERATIONAL") -> RailLicense:
        """Issue a sovereign rail operating license."""
        self._kill_check()
        license_id = f"LIC-{rail}-{uuid.uuid4().hex.upper()[:8]}"
        issued_dt = datetime.now(timezone.utc)
        expires_dt = issued_dt + timedelta(days=LICENSE_VALIDITY_DAYS)

        lic = RailLicense(
            license_id=license_id,
            rail=rail,
            license_type=license_type,
            status="ACTIVE",
            issued_at=issued_dt.isoformat(),
            expires_at=expires_dt.isoformat(),
        )
        sealed = self._seal(
            f"license_{license_id}",
            {"license_id": license_id, "rail": rail, "license_type": license_type, "expires_at": lic.expires_at, "version": VERSION},
        )
        lic.canonical_sha256 = sealed.get("canonical_sha256", "")
        lic.lick_signature_hex = sealed.get("lick_signature_hex", "")
        lic.evidence_path = sealed.get("evidence_path", "")
        self._licenses[license_id] = lic

        _eb_publish("licensing-events", {
            "event": "license_issued",
            "license_id": license_id,
            "rail": rail,
            "license_type": license_type,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("LicensingOrchestrator: license issued — %s for %s (expires %s)", license_id, rail, lic.expires_at)
        return lic

    def revoke_license(self, license_id: str, reason: str = "COMPLIANCE_BREACH") -> LicenseRevocation:
        """Revoke a rail operating license."""
        self._kill_check()
        lic = self._licenses.get(license_id)
        if lic:
            lic.status = "REVOKED"

        revocation_id = f"REV-{uuid.uuid4().hex.upper()[:10]}"
        revocation = LicenseRevocation(
            revocation_id=revocation_id,
            license_id=license_id,
            rail=lic.rail if lic else "UNKNOWN",
            reason=reason,
        )
        sealed = self._seal(
            f"revocation_{revocation_id}",
            {"revocation_id": revocation_id, "license_id": license_id, "reason": reason, "version": VERSION},
        )
        revocation.canonical_sha256 = sealed.get("canonical_sha256", "")
        revocation.lick_signature_hex = sealed.get("lick_signature_hex", "")
        revocation.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("licensing-events", {
            "event": "license_revoked",
            "revocation_id": revocation_id,
            "license_id": license_id,
            "reason": reason,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.warning("LicensingOrchestrator: license revoked — %s (%s)", license_id, reason)
        return revocation

    def bootstrap_all_rails(self) -> List[RailLicense]:
        """Issue licenses for all known rails."""
        self._kill_check()
        return [self.issue_license(rail) for rail in LICENSED_RAILS]

    def get_license_status(self) -> Dict[str, Any]:
        """Summary of all current licenses."""
        self._kill_check()
        active = sum(1 for l in self._licenses.values() if l.status == "ACTIVE")
        return {
            "version": VERSION,
            "total": len(self._licenses),
            "active": active,
            "revoked": len(self._licenses) - active,
            "ts": utcnow(),
        }


if __name__ == "__main__":
    orch = LicensingOrchestrator()
    licenses = orch.bootstrap_all_rails()
    print(f"Issued {len(licenses)} licenses")
    for lic in licenses:
        print(f"  {lic.license_id} — {lic.rail} — {lic.status}")
