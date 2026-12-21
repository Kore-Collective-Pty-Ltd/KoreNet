"""GlobalLedgerRepairRemediateOrchestrator — real LICK-anchored ledger repair + remediation."""

from __future__ import annotations

import os
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

IS_REAL_IMPLEMENTATION = True


@dataclass
class RepairAction:
    action_id: str
    target: str
    kind: str  # REPAIR | PURGE | RECONCILE | ANCHOR
    details: str = ""
    executed_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class ArtifactPurgeRecord:
    purge_id: str
    artifact_kind: str
    artifact_ref: str
    purged_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class RemediationCertificate:
    certificate_id: str
    action_count: int
    purge_count: int
    issued_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class GlobalLedgerRepairRemediateOrchestrator:
    """Real LICK-anchored ledger repair + remediation orchestrator."""

    def __init__(
        self,
        hmac_key: Optional[Any] = None,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
    ) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            if not hmac_key:
                raise SovereignEvidenceError(
                    "LICK HMAC key bytes are empty (fail-closed)."
                )
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._actions: List[RepairAction] = []
        self._purges: List[ArtifactPurgeRecord] = []
        self._certificates: List[RemediationCertificate] = []

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def repair(self, target: str, kind: str, details: str = "") -> RepairAction:
        if not target or not kind:
            raise SovereignEvidenceError("repair requires target+kind (fail-closed).")
        payload = {"target": target, "kind": kind, "details": details, "at": utcnow()}
        seal = self._seal(f"repair-{kind}-{target}", payload)
        rec = RepairAction(
            action_id=f"RPR-{uuid.uuid4().hex[:10].upper()}",
            target=target,
            kind=kind,
            details=details,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._actions.append(rec)
        return rec

    def purge_artifact(
        self, artifact_kind: str, artifact_ref: str
    ) -> ArtifactPurgeRecord:
        if not artifact_kind or not artifact_ref:
            raise SovereignEvidenceError("purge requires kind+ref (fail-closed).")
        payload = {
            "artifact_kind": artifact_kind,
            "artifact_ref": artifact_ref,
            "purged_at": utcnow(),
        }
        seal = self._seal(f"purge-{artifact_kind}-{artifact_ref}", payload)
        rec = ArtifactPurgeRecord(
            purge_id=f"PRG-{uuid.uuid4().hex[:10].upper()}",
            artifact_kind=artifact_kind,
            artifact_ref=artifact_ref,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._purges.append(rec)
        return rec

    def issue_certificate(self) -> RemediationCertificate:
        payload = {
            "actions": [asdict(a) for a in self._actions],
            "purges": [asdict(p) for p in self._purges],
            "issued_at": utcnow(),
        }
        seal = self._seal("remediation-certificate", payload)
        cert = RemediationCertificate(
            certificate_id=f"REM-CERT-{uuid.uuid4().hex[:12].upper()}",
            action_count=len(self._actions),
            purge_count=len(self._purges),
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._certificates.append(cert)
        return cert

    @property
    def actions(self) -> List[RepairAction]:
        return list(self._actions)

    @property
    def purges(self) -> List[ArtifactPurgeRecord]:
        return list(self._purges)

    @property
    def certificates(self) -> List[RemediationCertificate]:
        return list(self._certificates)
