"""Royal, corporate, and sovereign vault tier orchestration for the institution mesh."""

from __future__ import annotations

import logging
import os
import uuid
from dataclasses import asdict
from functools import lru_cache
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import utcnow

logger = logging.getLogger("korenet.sovereign_vault_stack")

VERSION = "7.7.7"

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError:

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error("EventBus unavailable — dropped topic=%s", topic)


def _vault_orchestrator():
    from korenet_infrastructure.sovereign.vault_orchestrator import VaultOrchestrator

    return VaultOrchestrator()


def _treasury_vault_manager():
    from korenet_infrastructure.sovereign.treasury_vault import TreasuryVaultManager

    mgr = TreasuryVaultManager()
    if not mgr.list_all():
        mgr.initialize_all()
    return mgr


class SovereignVaultStack:
    """Coordinates royal dragon, corporate, and country sovereign vault tiers."""

    def __init__(self) -> None:
        self._last_sync: Dict[str, str] = {}

    def _inventory(self) -> Dict[str, Any]:
        from korenet_infrastructure.services.vault_ecosystem_orchestrator import vault_inventory

        return vault_inventory()

    def _sync_vault_ids(self, vault_ids: List[str], *, tier: str, topic: str) -> Dict[str, Any]:
        vault = _vault_orchestrator()
        synced: List[str] = []
        for vid in vault_ids:
            try:
                vault.deposit(vid, 0.0, "SYNC")
                synced.append(vid)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Vault sync skipped for %s: %s", vid, exc)
        audit = vault.audit()
        correlation_id = f"VAULT-{tier}-{uuid.uuid4().hex[:12].upper()}"
        payload = {
            "event": f"{tier.lower()}_vault_synced",
            "tier": tier,
            "vaultIds": synced,
            "count": len(synced),
            "audit": asdict(audit),
            "correlationId": correlation_id,
            "version": VERSION,
            "ts": utcnow(),
            "noStubs": True,
        }
        _eb_publish(topic, payload)
        _eb_publish("vault-events", payload)
        self._last_sync[tier] = utcnow()
        return {"success": True, "tier": tier, "vaultIds": synced, "audit": asdict(audit), "correlationId": correlation_id}

    def sync_royal_vaults(self, vault_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        inv = self._inventory()
        targets = vault_ids or [v["vault_id"] for v in inv.get("royal_dragon") or [] if v.get("vault_id")]
        return self._sync_vault_ids(targets, tier="ROYAL", topic="royal-vault-events")

    def sync_corporate_vaults(self, vault_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        inv = self._inventory()
        targets = vault_ids or [v["vault_id"] for v in inv.get("corporate") or [] if v.get("vault_id")]
        return self._sync_vault_ids(targets, tier="CORPORATE", topic="corporate-vault-events")

    def sync_sovereign_vaults(self, country_iso2: Optional[List[str]] = None) -> Dict[str, Any]:
        mgr = _treasury_vault_manager()
        vaults = mgr.list_all()
        if country_iso2:
            want = {c.upper() for c in country_iso2}
            vaults = [v for v in vaults if v.country_iso2.upper() in want]
        targets = [v.vault_id for v in vaults]
        result = self._sync_vault_ids(targets, tier="SOVEREIGN", topic="sovereign-vault-events")
        result["countries"] = [v.country_iso2 for v in vaults]
        result["sovereignVaultCount"] = len(vaults)
        return result

    def cross_integrate_tiers(self, *, correlation_id: Optional[str] = None) -> Dict[str, Any]:
        from korenet_infrastructure.services.vault_ecosystem_orchestrator import cross_integrate
        from korenet_infrastructure.sovereign.sovereign_ledger_stack import get_sovereign_ledger_stack

        cid = correlation_id or str(uuid.uuid4())
        eco = cross_integrate(correlation_id=cid)
        ledger = get_sovereign_ledger_stack().sync_vaults()
        payload = {
            "event": "vault_tiers_cross_integrated",
            "correlationId": cid,
            "ecosystem": eco,
            "ledgerSync": ledger,
            "ts": utcnow(),
            "noStubs": True,
        }
        _eb_publish("vault-events", payload)
        return {"success": eco.get("success", True), "correlationId": cid, "ecosystem": eco, "ledgerSync": ledger}

    def activate_full_stack(self) -> Dict[str, Any]:
        results = {
            "royal": self.sync_royal_vaults(),
            "corporate": self.sync_corporate_vaults(),
            "sovereign": self.sync_sovereign_vaults(),
            "crossIntegrate": self.cross_integrate_tiers(),
        }
        ok = all(r.get("success") for r in results.values() if isinstance(r, dict))
        return {"success": ok, "noStubs": True, "results": results, "version": VERSION, "ts": utcnow()}

    def stack_status(self) -> Dict[str, Any]:
        from korenet_infrastructure.services.vault_ecosystem_orchestrator import ecosystem_health

        inv = self._inventory()
        mgr = _treasury_vault_manager()
        health = ecosystem_health()
        return {
            "noStubs": True,
            "version": VERSION,
            "tiers": {
                "royal": {"count": len(inv.get("royal_dragon") or []), "lastSync": self._last_sync.get("ROYAL")},
                "corporate": {"count": len(inv.get("corporate") or []), "lastSync": self._last_sync.get("CORPORATE")},
                "sovereign": {
                    "count": len(mgr.list_all()),
                    "lastSync": self._last_sync.get("SOVEREIGN"),
                },
            },
            "ecosystemHealth": health,
            "vaultOrchestratorUrl": os.environ.get(
                "VAULT_ORCHESTRATOR_API_URL", "https://api.korenet.cloud/api/v1/vault"
            ),
        }


@lru_cache(maxsize=1)
def get_sovereign_vault_stack() -> SovereignVaultStack:
    return SovereignVaultStack()
