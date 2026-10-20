"""HydrationOrchestrator — real LICK-anchored vault/liquidity hydration orchestrator.

Hydration is the pre-genesis step that fully populates ledgers, vault pairings,
liquidity pools, and corridors. Each record produces a LICK-signed evidence pack.
"""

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
class VaultHydrationRecord:
    hydration_id: str
    vault_id: str
    amount_usd6: int
    currency: str
    hydrated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class LiquidityPoolRecord:
    pool_id: str
    region: str
    amount_usd6: int
    currency: str
    pool_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class HydrationOrchestrator:
    """Real LICK-anchored vault/liquidity hydration orchestrator."""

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
        self._vaults: List[VaultHydrationRecord] = []
        self._pools: List[LiquidityPoolRecord] = []

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def hydrate_vault(
        self, vault_id: str, amount_usd6: int, currency: str = "USD"
    ) -> VaultHydrationRecord:
        if not vault_id or amount_usd6 <= 0 or not currency:
            raise SovereignEvidenceError(
                "hydrate_vault requires vault_id+amount+currency (fail-closed)."
            )
        payload = {
            "vault_id": vault_id,
            "amount_usd6": amount_usd6,
            "currency": currency,
            "hydrated_at": utcnow(),
        }
        seal = self._seal(f"hydrate-vault-{vault_id}", payload)
        rec = VaultHydrationRecord(
            hydration_id=f"HYD-V-{uuid.uuid4().hex[:10].upper()}",
            vault_id=vault_id,
            amount_usd6=amount_usd6,
            currency=currency,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._vaults.append(rec)
        return rec

    def hydrate_pool(
        self, pool_id: str, region: str, amount_usd6: int, currency: str = "USD"
    ) -> LiquidityPoolRecord:
        if not pool_id or not region or amount_usd6 <= 0:
            raise SovereignEvidenceError(
                "hydrate_pool requires pool_id+region+amount (fail-closed)."
            )
        payload = {
            "pool_id": pool_id,
            "region": region,
            "amount_usd6": amount_usd6,
            "currency": currency,
            "hydrated_at": utcnow(),
        }
        seal = self._seal(f"hydrate-pool-{pool_id}", payload)
        rec = LiquidityPoolRecord(
            pool_id=pool_id,
            region=region,
            amount_usd6=amount_usd6,
            currency=currency,
            canonical_sha256=seal["canonical_sha256"],
            lick_signature_hex=seal["lick_signature_hex"],
            evidence_path=seal["evidence_path"],
        )
        self._pools.append(rec)
        return rec

    def attest_composite(self) -> Dict[str, Any]:
        payload = {
            "vaults": [asdict(v) for v in self._vaults],
            "pools": [asdict(p) for p in self._pools],
            "composite_at": utcnow(),
        }
        seal = self._seal("hydration-composite", payload)
        return {
            "vault_count": len(self._vaults),
            "pool_count": len(self._pools),
            "total_vault_usd6": sum(v.amount_usd6 for v in self._vaults),
            "total_pool_usd6": sum(p.amount_usd6 for p in self._pools),
            "canonical_sha256": seal["canonical_sha256"],
            "lick_signature_hex": seal["lick_signature_hex"],
            "evidence_path": seal["evidence_path"],
        }

    @property
    def vaults(self) -> List[VaultHydrationRecord]:
        return list(self._vaults)

    @property
    def pools(self) -> List[LiquidityPoolRecord]:
        return list(self._pools)

    def run_full_hydration(self) -> Dict[str, Any]:
        """Hydrate vaults and liquidity pools across all global topology regions."""
        from korenet_infrastructure.sovereign.topology_orchestrator import REGIONS

        nations_hydrated = 0
        total_hydrated_usd = 0
        for region_key, cfg in REGIONS.items():
            vault_per = int(cfg.get("vault_per_bank", 1_000_000))
            banks = int(cfg.get("banks", 1))
            currency = cfg.get("currency", "USD")
            for i in range(banks):
                vault_id = f"VAULT-{region_key.upper()}-{i + 1:03d}"
                rec = self.hydrate_vault(vault_id, vault_per, currency)
                nations_hydrated += 1
                total_hydrated_usd += rec.amount_usd6
            pool_id = f"POOL-{region_key.upper()}"
            self.hydrate_pool(pool_id, cfg.get("name", region_key), vault_per * banks // 10, currency)

        composite = self.attest_composite()
        try:
            from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish

            _eb_publish("nostro-events", {
                "event": "full_hydration_complete",
                "nations_hydrated": nations_hydrated,
                "total_hydrated_usd": total_hydrated_usd,
                "liquidity_pools": len(self._pools),
                "composite": composite,
                "ts": utcnow(),
            })
        except ImportError:
            pass
        return {
            "status": "HYDRATED",
            "nations_hydrated": nations_hydrated,
            "total_hydrated_usd": total_hydrated_usd,
            "liquidity_pools": len(self._pools),
            "vault_count": len(self._vaults),
            "composite": composite,
            "no_stubs": True,
        }
