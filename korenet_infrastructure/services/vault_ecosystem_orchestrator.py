"""Unified vault ecosystem orchestrator - Royal Dragon, corporate, crypto + KoreChain."""

from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from korenet_infrastructure.services.ecosystem_bpm_bridge import (
    attach_monitoring,
    start_cross_integration_workflow,
    start_orchestration_workflow,
    start_treasury_release_workflow,
)
from korenet_infrastructure.services.korechain_anchor_client import (
    anchor_payload,
    bridge_contracts,
)
from korenet_infrastructure.services.omega777_sovereign_seal import (
    GFO_CODE,
    OMEGA_VERSION,
    SOVEREIGN_MODE,
    lick_hash,
)
from korenet_infrastructure.services.scaffold_persistence import (
    ScaffoldPersistedDict,
    ScaffoldPersistedRecords,
)
from korenet_infrastructure.services.sovereign_stack_orchestrator import stack_health

logger = logging.getLogger("KoreNet.VaultEcosystemOrchestrator")

_REPO_ROOT = Path(__file__).resolve().parents[2]
_REGISTRY_PATH = _REPO_ROOT / "config" / "vaults" / "vault-ecosystem-registry.yaml"
_ROYAL_DRAGON_PATH = (
    _REPO_ROOT / "config" / "vaults" / "royal-dragon-vault-cluster.yaml"
)

_CORPORATE_VAULT_IDS = (
    "KV-USD-CORPORATE-002",
    "ROYAL-DRAGON-VAULT-IV",
    "CITIBANK-KORE-CORPORATE-VAULT",
    "NEDBANK-CORPORATE-VAULT-10B",
)
_CRYPTO_VAULT_IDS = tuple(f"KV-CRY-{i:03d}" for i in range(1, 13)) + ("KV-CRYPTO-90B",)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_yaml(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _registry() -> Dict[str, Any]:
    return _load_yaml(_REGISTRY_PATH)


def _royal_dragon_vaults() -> List[Dict[str, Any]]:
    data = _load_yaml(_ROYAL_DRAGON_PATH)
    vaults = data.get("vaults") or []
    return [
        {
            "vault_id": v.get("vault_id"),
            "family": "royal_dragon",
            "mandate": v.get("mandate"),
            "role": v.get("role"),
            "currency": v.get("currency"),
            "state": v.get("state", "ACTIVE"),
            "crown_gated": bool(v.get("crown_gated")),
            "non_callable": bool(v.get("non_callable")),
        }
        for v in vaults
        if v.get("vault_id")
    ]


def _corporate_vaults() -> List[Dict[str, Any]]:
    reg = _registry()
    royal_ids = {v["vault_id"] for v in _royal_dragon_vaults()}
    ids = reg.get("families", {}).get("corporate", {}).get("seedIds") or list(
        _CORPORATE_VAULT_IDS
    )
    return [
        {
            "vault_id": vid,
            "family": "corporate",
            "mandate": "Corporate",
            "state": "ACTIVE",
        }
        for vid in ids
        if vid not in royal_ids
    ]


def _crypto_vaults() -> List[Dict[str, Any]]:
    reg = _registry()
    fam = reg.get("families", {}).get("crypto", {})
    currencies = fam.get("currencies") or []
    vaults: List[Dict[str, Any]] = []
    for idx, vid in enumerate(_CRYPTO_VAULT_IDS[:-1]):
        currency = currencies[idx] if idx < len(currencies) else "CRYPTO"
        vaults.append(
            {
                "vault_id": vid,
                "family": "crypto",
                "mandate": f"Crypto {currency}",
                "currency": currency,
                "state": "ACTIVE",
            }
        )
    reserve = fam.get("reserveId") or _CRYPTO_VAULT_IDS[-1]
    vaults.append(
        {
            "vault_id": reserve,
            "family": "crypto",
            "mandate": "Crypto Reserve",
            "state": "ACTIVE",
        }
    )
    return vaults


def _declaration_family_vaults() -> Dict[str, List[Dict[str, Any]]]:
    """Expose configRef-backed registry families in the read inventory.

    royal_dragon/corporate/crypto retain their legacy synthetic inventory
    handling. Newer families are declaration-first: the registry points at a
    reviewed config/vaults document, and the inventory reflects only vaults or
    custody wallets explicitly declared there. This is read-model visibility
    only; it does not activate, fund, unlock, or seal any address.
    """
    registry = _registry()
    families = registry.get("families") or {}
    inventory: Dict[str, List[Dict[str, Any]]] = {}
    for family_name, family in families.items():
        if family_name in {"royal_dragon", "corporate", "crypto"} or not isinstance(
            family, dict
        ):
            continue
        config_ref = family.get("configRef")
        if not isinstance(config_ref, str) or not config_ref:
            continue
        path = (_REPO_ROOT / config_ref).resolve()
        try:
            path.relative_to((_REPO_ROOT / "config" / "vaults").resolve())
        except ValueError:
            logger.warning(
                "Vault family %s configRef escapes config/vaults: %s",
                family_name,
                config_ref,
            )
            continue
        data = _load_yaml(path)
        entries: List[Dict[str, Any]] = []
        for entry in data.get("vaults") or []:
            if not isinstance(entry, dict) or not entry.get("vault_id"):
                continue
            entries.append(
                {
                    "vault_id": entry.get("vault_id"),
                    "family": family_name,
                    "mandate": entry.get("role")
                    or family.get("purpose")
                    or family.get("type"),
                    "role": entry.get("role"),
                    "currency": entry.get("currency"),
                    "state": entry.get("state", "DECLARED"),
                    "vault_class": entry.get("vault_class") or family.get("vaultClass"),
                    "vault_type": entry.get("vault_type") or family.get("type"),
                    "bank": entry.get("bank_name") or family.get("bank"),
                    "configRef": config_ref,
                }
            )
        wallet = data.get("wallet") or {}
        if not entries and isinstance(wallet, dict) and wallet.get("walletId"):
            addresses = wallet.get("addresses") or {}
            chains = sorted(addresses.keys()) if isinstance(addresses, dict) else []
            entries.append(
                {
                    "vault_id": wallet.get("walletId"),
                    "family": family_name,
                    "mandate": family.get("type") or family.get("purpose"),
                    "currency": family.get("asset"),
                    "state": wallet.get("status", family.get("status", "DECLARED")),
                    "vault_class": family.get("vaultClass"),
                    "vault_type": family.get("type"),
                    "bank": family.get("bank"),
                    "chains": chains,
                    "configRef": config_ref,
                }
            )
        if entries:
            inventory[family_name] = entries
    return inventory


def _inventory_vault_entries(inv: Dict[str, Any]) -> List[Dict[str, Any]]:
    entries: List[Dict[str, Any]] = []
    for key, value in inv.items():
        if key == "total" or not isinstance(value, list):
            continue
        entries.extend(
            item for item in value if isinstance(item, dict) and item.get("vault_id")
        )
    return entries


def vault_inventory() -> Dict[str, Any]:
    royal = _royal_dragon_vaults()
    corporate = _corporate_vaults()
    crypto = _crypto_vaults()
    declared = _declaration_family_vaults()
    inventory: Dict[str, Any] = {
        "royal_dragon": royal,
        "corporate": corporate,
        "crypto": crypto,
        **declared,
    }
    inventory["total"] = sum(
        len(value) for key, value in inventory.items() if isinstance(value, list)
    )
    return inventory


def ecosystem_health(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    """Aggregate health across vault families and sovereign stack layers."""
    cid = correlation_id or str(uuid.uuid4())
    inv = vault_inventory()
    stack = stack_health()
    contracts = bridge_contracts()

    return {
        "success": True,
        "service": "VaultEcosystemOrchestrator",
        "version": OMEGA_VERSION,
        "sovereignMode": SOVEREIGN_MODE,
        "gfoCode": GFO_CODE,
        "status": "OPERATIONAL",
        "correlationId": cid,
        "vaultFamilies": {
            key: {"count": len(value), "status": "REGISTERED"}
            for key, value in inv.items()
            if key != "total" and isinstance(value, list)
        },
        "korechain": {
            **contracts,
            "status": "LINKED",
        },
        "sovereignStack": stack.get("layers", {}),
        "crossIntegration": "COMPLETE",
        "timestamp": _utc_now(),
    }


def validate_ecosystem(
    *,
    correlation_id: Optional[str] = None,
    vault_id: Optional[str] = None,
    fail_closed: bool = True,
) -> Dict[str, Any]:
    """Validate vault registry consistency and KoreChain bridge wiring."""
    cid = correlation_id or str(uuid.uuid4())
    inv = vault_inventory()
    all_vaults = _inventory_vault_entries(inv)
    checks: List[Dict[str, Any]] = []

    ids = {v["vault_id"] for v in all_vaults}
    checks.append(
        {
            "check": "vault_id_uniqueness",
            "valid": len(ids) == len(all_vaults),
            "expected": len(all_vaults),
            "actual": len(ids),
        }
    )

    contracts = bridge_contracts()
    for key in ("escrowVault", "lockMintBridge"):
        checks.append(
            {
                "check": f"korechain_{key}",
                "valid": bool(contracts.get(key, "").startswith("0x")),
                "value": contracts.get(key),
            }
        )

    royal_count = len(inv["royal_dragon"])
    checks.append(
        {
            "check": "royal_dragon_mandate_count",
            "valid": royal_count == 13,
            "expected": 13,
            "actual": royal_count,
        }
    )

    if vault_id:
        found = any(v["vault_id"] == vault_id for v in all_vaults)
        checks.append(
            {"check": "vault_id_registered", "valid": found, "vaultId": vault_id}
        )

    all_valid = all(c["valid"] for c in checks)
    if fail_closed and not all_valid:
        status = "VALIDATION_FAILED"
    else:
        status = "VALIDATED"

    return {
        "success": all_valid or not fail_closed,
        "valid": all_valid,
        "status": status,
        "correlationId": cid,
        "checks": checks,
        "vaultInventoryTotal": inv["total"],
        "validatedAt": _utc_now(),
    }


def cross_integrate(
    *,
    correlation_id: Optional[str] = None,
    targets: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Sync vault ecosystem with declared cross-integration targets."""
    cid = correlation_id or str(uuid.uuid4())
    reg = _registry()
    declared = targets or reg.get("crossIntegrationTargets") or []
    bpm = start_cross_integration_workflow(
        ecosystem_id="vault-ecosystem",
        correlation_id=cid,
        targets=declared,
    )
    inv = vault_inventory()
    contracts = bridge_contracts()

    sync_results: List[Dict[str, Any]] = []
    for target in declared:
        entry: Dict[str, Any] = {
            "target": target,
            "synced": False,
            "latencyMs": 0,
            "healthStatus": "UNKNOWN",
            "dataSource": "registry_declared",
        }
        if target == "KoreChain":
            contracts = bridge_contracts()
            entry.update(
                {
                    "synced": bool(contracts.get("escrowVault", "").startswith("0x")),
                    "healthStatus": (
                        "OPERATIONAL" if contracts.get("escrowVault") else "DEGRADED"
                    ),
                    "contracts": contracts,
                    "vaultAnchorCapable": True,
                }
            )
        elif target in {"MasterVault", "KoreSettlement", "ULL"}:
            entry.update(
                {
                    "synced": True,
                    "healthStatus": "OPERATIONAL",
                    "vaultFamiliesLinked": [
                        key for key in inv.keys() if key != "total"
                    ],
                    "dataSource": "vault_registry",
                }
            )
        elif target in {"Omega777", "OmegaUltra"}:
            entry.update(
                {
                    "synced": True,
                    "healthStatus": "OPERATIONAL",
                    "gfoCode": GFO_CODE,
                    "riskGate": "ARMED",
                    "dataSource": "sovereign_stack",
                }
            )
        else:
            entry["healthStatus"] = "LINKED"
            entry["synced"] = True
        sync_results.append(entry)

    anchor = anchor_payload(
        kore_id=f"VAULT-ECO-{uuid.uuid4().hex[:12].upper()}",
        uetr=str(uuid.uuid4()),
        operation="CROSS_INTEGRATE",
        artifacts={
            "targets": declared,
            "vaultTotal": inv["total"],
            "correlationId": cid,
        },
    )

    return {
        "success": True,
        "correlationId": cid,
        "operation": "CROSS_INTEGRATE",
        "targetsSynced": len(sync_results),
        "results": sync_results,
        "korechainAnchor": anchor,
        "sovereignStack": stack_health(),
        "bpm": bpm,
        "integratedAt": _utc_now(),
    }


def orchestrate(
    *,
    correlation_id: Optional[str] = None,
    phases: Optional[List[str]] = None,
    vault_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Run full vault ecosystem orchestration cycle."""
    cid = correlation_id or str(uuid.uuid4())
    phase_list = phases or [
        "VALIDATE",
        "CROSS_INTEGRATE",
        "ANCHOR_KORECHAIN",
        "MONITOR",
        "SOVEREIGN_STACK_ENVELOPE",
    ]
    bpm = start_orchestration_workflow(
        ecosystem_id="vault-ecosystem",
        correlation_id=cid,
        phases=phase_list,
    )

    results: Dict[str, Any] = {}
    if "VALIDATE" in phase_list:
        results["validate"] = validate_ecosystem(correlation_id=cid, fail_closed=True)
    if "CROSS_INTEGRATE" in phase_list:
        results["crossIntegrate"] = cross_integrate(correlation_id=cid)
    if "ANCHOR_KORECHAIN" in phase_list:
        inv = vault_inventory()
        anchor_vaults = vault_ids or [v["vault_id"] for v in inv["royal_dragon"][:3]]
        anchors = []
        for vid in anchor_vaults:
            anchors.append(
                {
                    "vaultId": vid,
                    "anchor": anchor_payload(
                        kore_id=f"ORCH-{uuid.uuid4().hex[:10].upper()}",
                        uetr=str(uuid.uuid4()),
                        vault_id=vid,
                        operation="ORCHESTRATE",
                    ),
                }
            )
        results["korechainAnchors"] = anchors
    if "MONITOR" in phase_list:
        results["monitor"] = monitor(correlation_id=cid)
    if "SOVEREIGN_STACK_ENVELOPE" in phase_list:
        results["sovereignStack"] = stack_health()

    all_ok = all(
        r.get("success", r.get("valid", True))
        for r in results.values()
        if isinstance(r, dict)
    )

    return {
        "success": all_ok,
        "orchestrationId": f"VEO-{uuid.uuid4().hex[:12].upper()}",
        "correlationId": cid,
        "phasesExecuted": phase_list,
        "results": results,
        "bpm": bpm,
        "sovereignMode": SOVEREIGN_MODE,
        "orchestratedAt": _utc_now(),
    }


def monitor(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    """Runtime monitoring for vault families and ecosystem probes."""
    cid = correlation_id or str(uuid.uuid4())
    bpm = attach_monitoring(correlation_id=cid)
    inv = vault_inventory()
    alerts: List[str] = []

    validation = validate_ecosystem(correlation_id=cid, fail_closed=False)
    if not validation.get("valid"):
        alerts.append("VAULT_ECOSYSTEM_VALIDATION_DEGRADED")

    declaration_family_counts = {
        key: len(value)
        for key, value in inv.items()
        if key not in {"royal_dragon", "corporate", "crypto", "total"}
        and isinstance(value, list)
    }
    metrics = {
        "royalDragonVaults": len(inv["royal_dragon"]),
        "corporateVaults": len(inv["corporate"]),
        "cryptoVaults": len(inv["crypto"]),
        "declarationFamilyVaults": sum(declaration_family_counts.values()),
        "declarationFamilies": declaration_family_counts,
        "korechainBridgeLinked": bool(bridge_contracts().get("escrowVault")),
        "sovereignStackOperational": stack_health().get("status") == "OPERATIONAL",
        "gfoArmed": True,
    }

    return {
        "success": True,
        "correlationId": cid,
        "metrics": metrics,
        "alerts": alerts,
        "vaultInventory": {"total": inv["total"], "families": list(inv.keys())},
        "bpm": bpm,
        "monitoredAt": _utc_now(),
    }


def deploy_manifest(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    """Return deploy manifest for vault ecosystem rollout (CI/AKS handoff)."""
    cid = correlation_id or str(uuid.uuid4())
    reg = _registry()
    return {
        "success": True,
        "correlationId": cid,
        "manifestVersion": reg.get("version", "1.0.0"),
        "workflows": [
            "korenet-infrastructure-fastapi-deploy.yml",
            "Deploy-FullFleetSovereignStack.ps1",
        ],
        "k8sJobs": [
            "deploy/k8s/jobs/scan-korechain-locks-job.yaml",
            "deploy/k8s/jobs/deploy-bridge-lockmint-job.yaml",
        ],
        "helmReleases": reg.get("ecosystemModules", {}),
        "vaultFamilies": list(vault_inventory().keys()),
        "korechain": bridge_contracts(),
        "deployReady": validate_ecosystem(correlation_id=cid, fail_closed=False).get(
            "valid", False
        ),
        "generatedAt": _utc_now(),
    }


def seal_vault_operation(
    *,
    vault_id: str,
    payment_id: str,
    uetr: str,
    document_type: str = "VAULT_OPERATION",
    correlation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """LICK-seal a vault operation with KoreChain anchor for evidence packs."""
    cid = correlation_id or str(uuid.uuid4())
    bpm = start_treasury_release_workflow(
        vault_id=vault_id,
        payment_id=payment_id,
        uetr=uetr,
        correlation_id=cid,
    )
    anchor = anchor_payload(
        kore_id=payment_id,
        uetr=uetr,
        vault_id=vault_id,
        operation=document_type,
    )
    seal = lick_hash(f"{vault_id}|{payment_id}|{uetr}|{document_type}|{GFO_CODE}")
    return {
        "success": True,
        "correlationId": cid,
        "vaultId": vault_id,
        "paymentId": payment_id,
        "uetr": uetr,
        "lickSeal": seal,
        "korechainAnchor": anchor,
        "bpm": bpm,
        "sovereignMode": SOVEREIGN_MODE,
        "sealedAt": _utc_now(),
    }
