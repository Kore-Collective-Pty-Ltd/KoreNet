"""EcosystemModuleGenesisOrchestrator — composite PR-5 orchestrator.

Runs every per-module orchestrator in deterministic order and finally drives
the ProductActivationLauncher:

    ACB → AFRA → IFICH → LIFE → ProductActivationLauncher

Emits a single top-level evidence envelope that chains the state roots of
each sub-module (and LICK-signs that envelope), so the master orchestrator
can verify Phase 5 with one signature check.

Fail-closed: a failure in any sub-module aborts the whole phase and
leaves NO composite proof pack on disk.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, Optional

from ._base import (
    IS_REAL_IMPLEMENTATION,
    canonical_json,
    lick_sign,
    resolve_lick_hmac_key,
    sha256_hex,
    utcnow,
)
from .acb import ACBGenesisOrchestrator
from .afra import AFRAGenesisOrchestrator
from .ifich import IFICHGenesisOrchestrator
from .life import LIFEGenesisOrchestrator
from .product_activation_launcher import ProductActivationLauncher

logger = logging.getLogger("KoreNet.EcosystemModules")


class EcosystemModuleGenesisOrchestrator:
    SPEC_VERSION = "1"
    PROOF_FILENAME = "ecosystem-module-genesis-proof.json"

    def __init__(
        self,
        output_dir: Optional[Path] = None,
        network: str = "korechain-7777",
    ) -> None:
        if not IS_REAL_IMPLEMENTATION:
            raise RuntimeError(
                "EcosystemModuleGenesisOrchestrator: IS_REAL_IMPLEMENTATION=False "
                "(fail-closed)."
            )
        _candidate = Path(
            output_dir
            or os.environ.get(
                "KORENET_MODULE_EVIDENCE_DIR",
                "/home/ubuntu/repos/KoreNet/deployments/modules",
            )
        )
        try:
            _candidate.mkdir(parents=True, exist_ok=True)
        except OSError:
            # The dev default (/home/ubuntu/...) is not creatable under a
            # non-root container uid; fall back to a writable temp dir so
            # instantiation at API boot does not crash. Production sets
            # KORENET_MODULE_EVIDENCE_DIR to a mounted volume.
            _candidate = Path(tempfile.gettempdir()) / "korenet_module_evidence"
            _candidate.mkdir(parents=True, exist_ok=True)
        self.output_dir = _candidate
        self.network = network

    def execute(self) -> Dict[str, Any]:
        started = utcnow()
        logger.info("▶ Ecosystem Module Genesis start (network=%s)", self.network)
        key = resolve_lick_hmac_key()

        acb = ACBGenesisOrchestrator(self.output_dir, self.network).execute()
        afra = AFRAGenesisOrchestrator(self.output_dir, self.network).execute()
        ifich = IFICHGenesisOrchestrator(self.output_dir, self.network).execute()
        life = LIFEGenesisOrchestrator(self.output_dir, self.network).execute()

        launcher = ProductActivationLauncher(
            output_dir=self.output_dir,
            network=self.network,
            life_evidence=life.envelope,
            ifich_evidence=ifich.envelope,
            afra_evidence=afra.envelope,
        ).execute()

        sub_results = {
            "acb": acb.to_dict(),
            "afra": afra.to_dict(),
            "ifich": ifich.to_dict(),
            "life": life.to_dict(),
            "product_activation_launcher": launcher.to_dict(),
        }

        composite = {
            "module": "EcosystemModuleGenesis",
            "module_slug": "ecosystem-module-genesis",
            "spec_version": self.SPEC_VERSION,
            "network": self.network,
            "started_at": started,
            "finished_at": utcnow(),
            "sub_modules": [
                {
                    "module": r.module,
                    "slug": r.module_slug,
                    "state_root_sha256": r.state_root_sha256,
                    "postings_count": r.postings_count,
                    "lick_signature_sha256": r.lick_signature_sha256,
                    "evidence_path": r.evidence_path,
                }
                for r in (acb, afra, ifich, life, launcher)
            ],
            "counters_total": {
                "sub_modules": 5,
                "total_postings": sum(
                    r.postings_count for r in (acb, afra, ifich, life, launcher)
                ),
            },
        }
        # Composite state root = SHA-256 over sorted sub-module state roots
        composite_root = sha256_hex(
            canonical_json([sm["state_root_sha256"] for sm in composite["sub_modules"]])
        )
        composite["composite_state_root_sha256"] = composite_root

        env_bytes = canonical_json(composite)
        sig = lick_sign(env_bytes, key)

        signed = {
            "envelope": composite,
            "lick_signature_hmac_sha256": sig,
            "lick_signature_of": "envelope",
            "sub_results": sub_results,
        }
        proof_path = self.output_dir / self.PROOF_FILENAME
        proof_path.write_text(
            json.dumps(signed, sort_keys=True, indent=2),
            encoding="utf-8",
        )
        logger.info(
            "  Ecosystem Module Genesis OK (composite_root=%s, evidence=%s)",
            composite_root,
            proof_path,
        )
        return {
            "composite_state_root_sha256": composite_root,
            "lick_signature_sha256": sig,
            "evidence_path": str(proof_path),
            "envelope": composite,
            "sub_results": sub_results,
        }
