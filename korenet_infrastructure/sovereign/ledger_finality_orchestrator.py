"""LedgerFinalityOrchestrator — real LICK-anchored ledger finality + epoch seal orchestrator."""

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


@dataclass
class FinalityCheckResult:
    ledger_id: str
    posting_ref: str
    core_status: str
    kore_status: str
    is_final: bool
    checked_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class LedgerFinalitySeal:
    seal_id: str
    ledger_id: str
    epoch: int
    posting_count: int
    sealed_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class FinalityEpochCertificate:
    certificate_id: str
    epoch: int
    seal_count: int
    issued_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


_FINAL_CORE = {"POSTED", "SETTLED"}
_FINAL_KORE = {"SYNCED", "ANCHORED", "VERIFIED"}


class LedgerFinalityOrchestrator:
    """Real LICK-anchored ledger finality + epoch-seal orchestrator."""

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
        self._checks: List[FinalityCheckResult] = []
        self._seals: List[LedgerFinalitySeal] = []
        self._certificates: List[FinalityEpochCertificate] = []

    def _seal_payload(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def check_finality(
        self, ledger_id: str, posting_ref: str, core_status: str, kore_status: str
    ) -> FinalityCheckResult:
        if not ledger_id or not posting_ref:
            raise SovereignEvidenceError(
                "finality check requires ledger_id+posting_ref (fail-closed)."
            )
        is_final = core_status in _FINAL_CORE and kore_status in _FINAL_KORE
        payload = {
            "ledger_id": ledger_id,
            "posting_ref": posting_ref,
            "core_status": core_status,
            "kore_status": kore_status,
            "is_final": is_final,
            "checked_at": utcnow(),
        }
        seal = self._seal_payload(f"finality-check-{ledger_id}-{posting_ref}", payload)
        rec = FinalityCheckResult(
            ledger_id=ledger_id,
            posting_ref=posting_ref,
            core_status=core_status,
            kore_status=kore_status,
            is_final=is_final,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._checks.append(rec)
        return rec

    def seal_ledger(
        self, ledger_id: str, epoch: int, posting_count: int
    ) -> LedgerFinalitySeal:
        if not ledger_id or epoch < 0 or posting_count < 0:
            raise SovereignEvidenceError(
                "seal_ledger requires ledger_id+epoch>=0+posting_count>=0 (fail-closed)."
            )
        payload = {
            "ledger_id": ledger_id,
            "epoch": epoch,
            "posting_count": posting_count,
            "sealed_at": utcnow(),
        }
        seal = self._seal_payload(f"finality-seal-{ledger_id}-{epoch}", payload)
        rec = LedgerFinalitySeal(
            seal_id=f"FIN-SEAL-{uuid.uuid4().hex[:10].upper()}",
            ledger_id=ledger_id,
            epoch=epoch,
            posting_count=posting_count,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._seals.append(rec)
        return rec

    def issue_epoch_certificate(self, epoch: int) -> FinalityEpochCertificate:
        epoch_seals = [s for s in self._seals if s.epoch == epoch]
        payload = {
            "epoch": epoch,
            "seals": [asdict(s) for s in epoch_seals],
            "issued_at": utcnow(),
        }
        seal = self._seal_payload(f"finality-epoch-cert-{epoch}", payload)
        cert = FinalityEpochCertificate(
            certificate_id=f"EPOCH-CERT-{uuid.uuid4().hex[:12].upper()}",
            epoch=epoch,
            seal_count=len(epoch_seals),
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._certificates.append(cert)
        return cert

    @property
    def checks(self) -> List[FinalityCheckResult]:
        return list(self._checks)

    @property
    def seals(self) -> List[LedgerFinalitySeal]:
        return list(self._seals)

    @property
    def certificates(self) -> List[FinalityEpochCertificate]:
        return list(self._certificates)
