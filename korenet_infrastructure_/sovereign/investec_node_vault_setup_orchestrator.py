"""InvestecNodeVaultSetupOrchestrator — real LICK-anchored Investec node vault setup."""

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
class InvestecNodeConfig:
    node_id: str
    bic: str
    region: str
    vault_amount_usd6: int
    corridors: List[str] = field(default_factory=list)


@dataclass
class VaultSetupRecord:
    vault_id: str
    node_id: str
    amount_usd6: int
    status: str = "ATTESTED"
    setup_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class NostroSetupRecord:
    nostro_id: str
    node_id: str
    counterparty_bic: str
    amount_usd6: int
    status: str = "ATTESTED"
    setup_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


DEFAULT_INVESTEC_NODE = InvestecNodeConfig(
    node_id="investec-marjorie",
    bic="IVESZAJJXXX",
    region="sa",
    vault_amount_usd6=20_000_000_000_000_000,  # $20B in USD6
    corridors=["investec->standard_bank", "investec->absa", "investec->capitec"],
)


class InvestecNodeVaultSetupOrchestrator:
    """Real LICK-anchored Investec node vault setup orchestrator."""

    def __init__(
        self,
        hmac_key: Optional[Any] = None,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
        node: Optional[InvestecNodeConfig] = None,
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
        self._node = node or DEFAULT_INVESTEC_NODE
        self._vaults: List[VaultSetupRecord] = []
        self._nostros: List[NostroSetupRecord] = []

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def setup_vault(self) -> VaultSetupRecord:
        payload = {
            "node": asdict(self._node),
            "setup_at": utcnow(),
        }
        seal = self._seal(f"investec-vault-{self._node.node_id}", payload)
        rec = VaultSetupRecord(
            vault_id=f"IVST-VLT-{uuid.uuid4().hex[:10].upper()}",
            node_id=self._node.node_id,
            amount_usd6=self._node.vault_amount_usd6,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._vaults.append(rec)
        return rec

    def setup_nostro(
        self, counterparty_bic: str, amount_usd6: int
    ) -> NostroSetupRecord:
        if not counterparty_bic or amount_usd6 <= 0:
            raise SovereignEvidenceError(
                "nostro setup requires counterparty_bic+amount (fail-closed)."
            )
        payload = {
            "node_id": self._node.node_id,
            "counterparty_bic": counterparty_bic,
            "amount_usd6": amount_usd6,
            "setup_at": utcnow(),
        }
        seal = self._seal(f"investec-nostro-{counterparty_bic}", payload)
        rec = NostroSetupRecord(
            nostro_id=f"IVST-NSTR-{uuid.uuid4().hex[:10].upper()}",
            node_id=self._node.node_id,
            counterparty_bic=counterparty_bic,
            amount_usd6=amount_usd6,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._nostros.append(rec)
        return rec

    def run_full_setup(self) -> Dict[str, Any]:
        """Setup vault + nostros for every corridor counterparty."""
        self.setup_vault()
        for corridor in self._node.corridors:
            # Corridor format: "investec-><counterparty>"
            parts = corridor.split("->")
            counterparty = parts[1] if len(parts) == 2 else corridor
            self.setup_nostro(
                f"{counterparty.upper()}_BIC",
                self._node.vault_amount_usd6 // max(len(self._node.corridors), 1),
            )
        composite = {
            "node": asdict(self._node),
            "vaults": [asdict(v) for v in self._vaults],
            "nostros": [asdict(n) for n in self._nostros],
            "setup_at": utcnow(),
        }
        seal = self._seal("investec-composite-setup", composite)
        return {
            "node_id": self._node.node_id,
            "vault_count": len(self._vaults),
            "nostro_count": len(self._nostros),
            "canonical_sha256": seal["canonical_sha256"],
            "lick_signature_hex": seal["lick_signature_hex"],
            "evidence_path": seal["evidence_path"],
        }

    @property
    def node(self) -> InvestecNodeConfig:
        return self._node

    @property
    def vaults(self) -> List[VaultSetupRecord]:
        return list(self._vaults)

    @property
    def nostros(self) -> List[NostroSetupRecord]:
        return list(self._nostros)
