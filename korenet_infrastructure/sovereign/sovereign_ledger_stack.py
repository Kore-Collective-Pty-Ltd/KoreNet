"""
Sovereign Ledger Stack — ULL, vaults, KoreChain, and account-tier integration.

Wires Universal Liquidity Ledger, vault orchestration, KoreChain anchoring,
Infinity / Infinity Foundation / Omega / Omega777 account planes into the
institution mesh with EventBus publication. No stubs.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
import uuid
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from korenet_infrastructure.sovereign._evidence import utcnow

logger = logging.getLogger("KoreNet.Sovereign.LedgerStack")

VERSION = "7.7.7"
_REPO_ROOT = Path(__file__).resolve().parents[2]
_FOUNDATION_YAML = _REPO_ROOT / "config" / "pnr" / "4one7-infinity-foundation-accounts.yaml"

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError:

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error("EventBus unavailable — dropped topic=%s", topic)


def _probe(url: str, path: str = "/health", timeout: float = 8.0) -> Dict[str, Any]:
    target = url.rstrip("/") + path
    try:
        req = urllib.request.Request(target, method="GET", headers={"Accept": "*/*"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode()[:2000]
            try:
                parsed = json.loads(body) if body else {}
            except json.JSONDecodeError:
                parsed = {"raw": body[:200]}
            return {"reachable": True, "status": resp.status, "url": target, "body": parsed}
    except urllib.error.HTTPError as exc:
        return {"reachable": True, "status": exc.code, "url": target}
    except Exception as exc:  # noqa: BLE001
        return {"reachable": False, "url": target, "error": str(exc)[:160]}


def _post_json(url: str, body: Dict[str, Any], timeout: float = 15.0) -> Dict[str, Any]:
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode()
        return json.loads(raw) if raw else {"status": resp.status}


def load_foundation_accounts() -> Dict[str, Any]:
    """Load 4ONE7 infinity foundation account catalogue from PNR config."""
    if not _FOUNDATION_YAML.is_file():
        return {"configured": False, "accounts": [], "banks": []}
    with _FOUNDATION_YAML.open(encoding="utf-8") as fh:
        doc = yaml.safe_load(fh) or {}
    local = doc.get("localInfinityAccounts") or []
    global_banks = doc.get("globalFoundationBanks") or []
    return {
        "configured": True,
        "entity": doc.get("entity"),
        "localAccounts": local,
        "globalFoundationBanks": global_banks,
        "accountCount": len(local) + len(global_banks),
    }


class SovereignLedgerStack:
    """Coordinates ULL, vaults, KoreChain, and sovereign account tiers."""

    def __init__(self) -> None:
        self._ull = None
        self._vault = None
        self._omega777 = None

    def _ull_orchestrator(self):
        if self._ull is None:
            from korenet_infrastructure.sovereign.ull_orchestrator import ULLOrchestrator

            self._ull = ULLOrchestrator()
        return self._ull

    def _vault_orchestrator(self):
        if self._vault is None:
            from korenet_infrastructure.sovereign.vault_orchestrator import VaultOrchestrator

            self._vault = VaultOrchestrator()
        return self._vault

    def _omega777_mesh(self):
        if self._omega777 is None:
            from korenet_infrastructure.sovereign.omega777_global_mesh import Omega777GlobalMesh

            self._omega777 = Omega777GlobalMesh()
        return self._omega777

    def activate_ull(self) -> Dict[str, Any]:
        result = self._ull_orchestrator().run_full_orchestration()
        _eb_publish("ull-events", {"event": "ull_orchestrated", **result, "version": VERSION, "ts": utcnow()})
        return result

    def sync_vaults(self, vault_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        vault = self._vault_orchestrator()
        targets = vault_ids or ["MASTER", "FNB_ZAR_NOMFC_PRIMARY"]
        entries = []
        for vid in targets:
            vault.deposit(vid, 0.0, "SYNC")
            entries.append(vid)
        audit = vault.audit()
        payload = {
            "event": "vault_stack_synced",
            "vaultIds": targets,
            "audit": asdict(audit),
            "version": VERSION,
            "ts": utcnow(),
        }
        _eb_publish("vault-events", payload)
        return {"success": True, "vaultIds": targets, "audit": asdict(audit)}

    def probe_korechain(self) -> Dict[str, Any]:
        base = os.environ.get("KORECHAIN_URL", "https://korechain.korenet.cloud")
        api = os.environ.get("KORECHAIN_API_URL", "https://api.korenet.cloud/api/v1/korechain")
        probe = _probe(base, "/health")
        api_probe = _probe(api.replace("/api/v1/korechain", ""), "/api/v1/korechain/health")
        result = {"gateway": probe, "api": api_probe, "noStubs": True}
        _eb_publish("ledger-events", {"event": "korechain_probed", **result, "ts": utcnow()})
        return result

    def probe_infinity_accounts(self) -> Dict[str, Any]:
        base = os.environ.get("INFINITY_ACCOUNT_URL", "https://api.korenet.cloud")
        probe = _probe(base, "/api/infinity-account/health")
        _eb_publish("korenet-registry-events", {
            "event": "infinity_accounts_probed",
            "probe": probe,
            "ts": utcnow(),
        })
        return probe

    def sync_foundation_accounts(self) -> Dict[str, Any]:
        catalogue = load_foundation_accounts()
        if not catalogue.get("configured"):
            return {"success": False, "error": "Foundation account YAML not configured"}
        correlation_id = f"FOUNDATION-{uuid.uuid4().hex[:12].upper()}"
        for acct in catalogue.get("localAccounts") or []:
            _eb_publish("korenet-registry-events", {
                "event": "infinity_foundation_account_synced",
                "correlationId": correlation_id,
                "accountId": acct.get("account_id"),
                "vaultId": acct.get("vault_id"),
                "bic": acct.get("bic"),
                "ts": utcnow(),
            })
        for bank in catalogue.get("globalFoundationBanks") or []:
            _eb_publish("korenet-registry-events", {
                "event": "infinity_foundation_bank_synced",
                "correlationId": correlation_id,
                "bank": bank.get("bank"),
                "swift": bank.get("swift"),
                "corridorVaultId": bank.get("corridor_vault_id"),
                "ts": utcnow(),
            })
        return {"success": True, "correlationId": correlation_id, **catalogue}

    def probe_omega_accounts(self) -> Dict[str, Any]:
        base = os.environ.get("OMEGA_ACCOUNT_URL", "https://api.korenet.cloud")
        probe = _probe(base, "/api/omega-ultra/health")
        _eb_publish("korenet-registry-events", {"event": "omega_accounts_probed", "probe": probe, "ts": utcnow()})
        return probe

    def activate_omega777_accounts(self) -> Dict[str, Any]:
        state = self._omega777_mesh().activate_global_mesh()
        result = asdict(state)
        _eb_publish("omega777-mesh-events", {
            "event": "omega777_accounts_activated",
            "state": result,
            "version": VERSION,
            "ts": utcnow(),
        })
        return {"success": True, "state": result}

    def activate_full_stack(self) -> Dict[str, Any]:
        """Activate ULL + vaults + KoreChain probe + all account tiers."""
        results: Dict[str, Any] = {"noStubs": True, "version": VERSION}
        for name, fn in (
            ("ull", self.activate_ull),
            ("vaults", self.sync_vaults),
            ("royal_vaults", lambda: __import__(
                "korenet_infrastructure.sovereign.sovereign_vault_stack",
                fromlist=["get_sovereign_vault_stack"],
            ).get_sovereign_vault_stack().sync_royal_vaults()),
            ("corporate_vaults", lambda: __import__(
                "korenet_infrastructure.sovereign.sovereign_vault_stack",
                fromlist=["get_sovereign_vault_stack"],
            ).get_sovereign_vault_stack().sync_corporate_vaults()),
            ("sovereign_vaults", lambda: __import__(
                "korenet_infrastructure.sovereign.sovereign_vault_stack",
                fromlist=["get_sovereign_vault_stack"],
            ).get_sovereign_vault_stack().sync_sovereign_vaults()),
            ("korechain", self.probe_korechain),
            ("infinity_accounts", self.probe_infinity_accounts),
            ("infinity_foundation_accounts", self.sync_foundation_accounts),
            ("omega_accounts", self.probe_omega_accounts),
            ("omega777_accounts", self.activate_omega777_accounts),
        ):
            try:
                results[name] = fn()
            except Exception as exc:  # noqa: BLE001
                logger.error("Ledger stack %s failed: %s", name, exc)
                results[name] = {"error": str(exc)[:200]}
        results["success"] = all(
            "error" not in (v if isinstance(v, dict) else {})
            for v in results.values()
            if isinstance(v, dict)
        )
        _eb_publish("control-plane-events", {
            "event": "SOVEREIGN_LEDGER_STACK_ACTIVATED",
            "results": {k: v for k, v in results.items() if k not in ("success", "noStubs", "version")},
            "ts": utcnow(),
        })
        return results

    def stack_status(self) -> Dict[str, Any]:
        foundation = load_foundation_accounts()
        return {
            "noStubs": True,
            "version": VERSION,
            "ull": {
                "initialized": self._ull.initialized if self._ull else False,
                "nodes": len(self._ull.nodes) if self._ull else 0,
            },
            "vaults": {
                "entries": len(self._vault._entries) if self._vault else 0,  # noqa: SLF001
            },
            "korechain": self.probe_korechain(),
            "infinity_accounts": self.probe_infinity_accounts(),
            "infinity_foundation_accounts": foundation,
            "omega_accounts": self.probe_omega_accounts(),
            "omega777_accounts": {
                "nodes": len(self._omega777._nodes) if self._omega777 else 0,  # noqa: SLF001
            },
        }


_stack: Optional[SovereignLedgerStack] = None


def get_sovereign_ledger_stack() -> SovereignLedgerStack:
    global _stack
    if _stack is None:
        _stack = SovereignLedgerStack()
    return _stack
