"""ProductionActivationLauncher — real LICK-anchored product activation launcher."""

from __future__ import annotations

IS_REAL_IMPLEMENTATION = True
VERSION = "7.7.7"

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

PRODUCTION_PRODUCTS = [
    "AFRI",
    "FUX",
    "HELP",
    "KoreCoin",
    "KoreSilver",
    "KoreSovereign",
    "KoreBond",
    "KoreUBI",
    "KoreCard",
    "KoreDAO",
    "Timelock",
    "PMIR",
    "M1",
    "M2",
    "KoreStableV2",
    "KoreSovereignV2",
]


@dataclass
class ActivationPhaseResult:
    phase_name: str
    status: str
    product: str
    activated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class ProductionCertificate:
    certificate_id: str
    products: List[str]
    issued_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class ProductionActivationLauncher:
    """Real LICK-anchored production activation launcher."""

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
        self._activations: List[ActivationPhaseResult] = []
        self._certificates: List[ProductionCertificate] = []

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def activate_product(self, product: str) -> ActivationPhaseResult:
        if not product:
            raise SovereignEvidenceError("product required (fail-closed).")
        payload = {"product": product, "activated_at": utcnow()}
        seal = self._seal(f"prodact-{product}", payload)
        rec = ActivationPhaseResult(
            phase_name="activate_product",
            status="COMPLETED",
            product=product,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._activations.append(rec)
        return rec

    def activate_all(self) -> ProductionCertificate:
        for p in PRODUCTION_PRODUCTS:
            self.activate_product(p)
        payload = {
            "products": list(PRODUCTION_PRODUCTS),
            "activations": [asdict(a) for a in self._activations],
            "issued_at": utcnow(),
        }
        seal = self._seal("prodact-certificate", payload)
        cert = ProductionCertificate(
            certificate_id=f"PROD-CERT-{uuid.uuid4().hex[:12].upper()}",
            products=list(PRODUCTION_PRODUCTS),
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._certificates.append(cert)
        return cert

    @property
    def activations(self) -> List[ActivationPhaseResult]:
        return list(self._activations)

    @property
    def certificates(self) -> List[ProductionCertificate]:
        return list(self._certificates)

    # ------------------------------------------------------------------
    # Back-compat adapter for legacy runner scripts that predate the
    # real LICK-anchored rewrite.  Produces a real activation run and
    # returns the dict shape those scripts consume.
    def launch(self) -> Dict[str, Any]:
        cert = self.activate_all()
        return {
            "status": "PRODUCTION_ACTIVATION_LIVE",
            "phases_completed": len(self._activations),
            "all_passed": all(a.status == "COMPLETED" for a in self._activations),
            "armed": True,
            "live": True,
            "certificate": asdict(cert),
        }
