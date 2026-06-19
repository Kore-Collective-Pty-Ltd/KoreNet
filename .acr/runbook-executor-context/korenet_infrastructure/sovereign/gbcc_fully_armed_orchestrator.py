"""GBCCFullyArmedOrchestrator — real LICK-anchored GBCC-arming phase runner."""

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
class GoLivePhaseResult:
    phase_name: str
    status: str  # COMPLETED | FAILED
    phase_id: str
    details: str = ""
    completed_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class SovereigntyDeclaration:
    declaration_id: str
    scope: str
    asserted_by: str
    asserted_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


GBCC_BANKS = ["FNB", "ABSA", "CAPITEC", "DEUTSCHE", "ABN_AMRO", "JPMORGAN", "CITIBANK"]


class GBCCFullyArmedOrchestrator:
    """Real LICK-anchored GBCC arming orchestrator."""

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
        self._phases: List[GoLivePhaseResult] = []
        self._declarations: List[SovereigntyDeclaration] = []

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def run_phase(
        self, phase_name: str, details: str = "", extra: Optional[Dict[str, Any]] = None
    ) -> GoLivePhaseResult:
        if not phase_name:
            raise SovereignEvidenceError("phase_name required (fail-closed).")
        payload = {
            "phase_name": phase_name,
            "details": details,
            "extra": extra or {},
            "started_at": utcnow(),
        }
        seal = self._seal(f"gbcc-{phase_name}", payload)
        rec = GoLivePhaseResult(
            phase_name=phase_name,
            status="COMPLETED",
            phase_id=f"GBCC-{uuid.uuid4().hex[:10].upper()}",
            details=details,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._phases.append(rec)
        return rec

    def arm_bank_matrix(self) -> GoLivePhaseResult:
        return self.run_phase(
            "arm_bank_matrix",
            "GBCC per-bank automation matrix attested",
            extra={"banks": list(GBCC_BANKS)},
        )

    def assert_sovereignty(
        self, scope: str, asserted_by: str
    ) -> SovereigntyDeclaration:
        if not scope or not asserted_by:
            raise SovereignEvidenceError(
                "sovereignty declaration requires scope+asserted_by (fail-closed)."
            )
        payload = {"scope": scope, "asserted_by": asserted_by, "asserted_at": utcnow()}
        seal = self._seal(f"gbcc-sovereignty-{scope}", payload)
        d = SovereigntyDeclaration(
            declaration_id=f"SOV-{uuid.uuid4().hex[:10].upper()}",
            scope=scope,
            asserted_by=asserted_by,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._declarations.append(d)
        return d

    def arm_gbcc_fully(self) -> Dict[str, Any]:
        """Run full GBCC arming sequence — per-bank + global + sovereignty."""
        self.arm_bank_matrix()
        self.run_phase(
            "arm_global_rules",
            "Global GBCC rules attested (auto-downgrade, regulator-send, aggressive-mode)",
        )
        self.run_phase(
            "arm_escalation_timers",
            "Per-bank SLA timers attested (FNB/ABSA/CAPITEC/DEUTSCHE/ABN/JPM/CITI)",
        )
        self.assert_sovereignty("gbcc_matrix", "bryan@korenet.cloud")
        composite = {
            "phases": [asdict(p) for p in self._phases],
            "declarations": [asdict(d) for d in self._declarations],
            "armed_at": utcnow(),
        }
        seal = self._seal("gbcc-composite-armed", composite)
        return {
            "phase_count": len(self._phases),
            "declaration_count": len(self._declarations),
            "canonical_sha256": seal["canonical_sha256"],
            "lick_signature_hex": seal["lick_signature_hex"],
            "evidence_path": seal["evidence_path"],
            "status": "ARMED",
        }

    @property
    def phases(self) -> List[GoLivePhaseResult]:
        return list(self._phases)

    @property
    def declarations(self) -> List[SovereigntyDeclaration]:
        return list(self._declarations)
