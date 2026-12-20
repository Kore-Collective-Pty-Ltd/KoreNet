"""Wire KoreChain deployment addresses into sovereign liquidity evidence registry."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[4]
EVIDENCE = (
    Path(os.environ.get("KORENET_SOVEREIGN_EVIDENCE_DIR", "") or (REPO / "evidence"))
    / "sovereign-liquidity"
)
REGISTRY_PATH = EVIDENCE / "contracts" / "address-registry-v1.json"

DEFAULT_KORECHAIN = (
    REPO / "KoreNet.Blockchain/deployments/korechain-production-20260611.json"
)
DEFAULT_LOCKMINT = (
    REPO / "KoreNet.Blockchain/deployments/lockmint-bridge-korechain.json"
)
DEFAULT_KOREBTC = REPO / "KoreNet.Blockchain/deployments/korebtc-bridge-korechain.json"

PLACEHOLDER_PREFIXES = ("<", "TEMPLATE", "PENDING")


def _utcnow() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"deployment file missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _contract_addr(deployment: dict[str, Any], *names: str) -> str | None:
    contracts = deployment.get("contracts") or {}
    for name in names:
        entry = contracts.get(name)
        if isinstance(entry, dict) and entry.get("address"):
            return str(entry["address"])
        if isinstance(entry, str) and entry.startswith("0x"):
            return entry
    return None


def _resolve_lick_key() -> bytes:
    if str(REPO) not in sys.path:
        sys.path.insert(0, str(REPO))
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure

    return fetch_lick_hmac_key_from_azure()


def load_deployment_addresses(
    korechain_path: Path,
    lockmint_path: Path,
    korebtc_path: Path,
) -> dict[str, Any]:
    """Load and map deployment JSON files to evidence registry fields."""
    korechain = _read_json(korechain_path)
    lockmint = _read_json(lockmint_path)
    korebtc = _read_json(korebtc_path)

    kc_contracts = korechain.get("contracts") or {}
    lm_contracts = lockmint.get("contracts") or {}
    kb_contracts = korebtc.get("contracts") or {}

    treasury_safe = _contract_addr(korechain, "MasterWallet")
    stable_vault = _contract_addr(korechain, "KoreStableV2", "KoreStable")
    bridge_escrow = lm_contracts.get("EscrowVault") or _contract_addr(
        korechain, "CentralBankEscrowSystem"
    )
    kbtc = kb_contracts.get("WrappedKoreBTC")
    btc_vault = kb_contracts.get("KoreBTCBridge") or kbtc
    eth_vault = stable_vault or treasury_safe

    return {
        "treasurySafe": treasury_safe or "<TREASURY_SAFE_ADDRESS>",
        "btcVault": btc_vault or "<BTC_VAULT_SOURCE>",
        "ethVault": eth_vault or "<ETH_VAULT_SOURCE>",
        "stableVault": stable_vault or "<STABLE_VAULT_SOURCE>",
        "bridgeEscrow": bridge_escrow or "<BRIDGE_ESCROW_ADDRESS>",
        "kbtc": kbtc or "<KBTC_TOKEN_ADDRESS>",
        "lockMintBridge": lm_contracts.get("LockMintBridge")
        or _contract_addr(korechain, "LockMintBridge"),
        "koreBtcBridge": kb_contracts.get("KoreBTCBridge")
        or _contract_addr(korechain, "KoreBTCBridge"),
        "centralBankEscrow": _contract_addr(korechain, "CentralBankEscrowSystem"),
        "monetaryLayer": _contract_addr(korechain, "MonetaryLayerV2"),
        "masterWallet": treasury_safe,
        "chainId": korechain.get("chainId"),
        "network": korechain.get("network"),
        "sovereignProtocols": korechain.get("sovereignProtocols"),
        "deploymentSources": {
            "korechain": str(korechain_path.relative_to(REPO)).replace("\\", "/"),
            "lockmint": str(lockmint_path.relative_to(REPO)).replace("\\", "/"),
            "korebtc": str(korebtc_path.relative_to(REPO)).replace("\\", "/"),
        },
        "contractRefs": {
            k: v.get("address") if isinstance(v, dict) else v
            for k, v in kc_contracts.items()
        },
    }


ADDRESS_KEYS = (
    "treasurySafe",
    "btcVault",
    "ethVault",
    "stableVault",
    "bridgeEscrow",
    "kbtc",
    "lockMintBridge",
    "koreBtcBridge",
    "centralBankEscrow",
    "monetaryLayer",
    "masterWallet",
)


def _has_placeholders(addresses: dict[str, Any]) -> list[str]:
    missing = []
    for key in ADDRESS_KEYS:
        value = addresses.get(key)
        if not isinstance(value, str):
            continue
        if (
            not value
            or value.startswith(PLACEHOLDER_PREFIXES)
            or not value.startswith("0x")
        ):
            missing.append(key)
    return missing


def wire_address_registry(
    *,
    korechain_path: Path,
    lockmint_path: Path,
    korebtc_path: Path,
    correlation_id: str,
    seal: bool = True,
) -> dict[str, Any]:
    """Replace placeholders in address-registry-v1.json with deployment addresses."""
    addresses = load_deployment_addresses(korechain_path, lockmint_path, korebtc_path)
    missing = _has_placeholders(addresses)
    ts = _utcnow()

    registry = {
        "registryVersion": "v1",
        "status": "ATTESTED" if not missing else "PARTIAL",
        "policyVersion": "1.0.0",
        "correlationId": correlation_id,
        "timestamp": ts,
        "treasurySafe": addresses["treasurySafe"],
        "btcVault": addresses["btcVault"],
        "ethVault": addresses["ethVault"],
        "stableVault": addresses["stableVault"],
        "bridgeEscrow": addresses["bridgeEscrow"],
        "kbtc": addresses["kbtc"],
        "lockMintBridge": addresses.get("lockMintBridge"),
        "koreBtcBridge": addresses.get("koreBtcBridge"),
        "centralBankEscrow": addresses.get("centralBankEscrow"),
        "monetaryLayer": addresses.get("monetaryLayer"),
        "chainId": addresses.get("chainId"),
        "network": addresses.get("network"),
        "sovereignProtocols": addresses.get("sovereignProtocols"),
        "deploymentSources": addresses.get("deploymentSources"),
        "sovereignStack": {
            "stackId": "korenet-sovereign-liquidity-v1",
            "modules": [
                "KoreBridge",
                "KoreVault",
                "KoreOracle",
                "KoreChain",
                "PNR",
                "Sentinel",
                "ULL",
                "KoreSwiftNet",
            ],
            "evidenceContract": "korenet_infrastructure.sovereign._evidence.seal_phase",
            "lickKeyShim": "kore_lick_key_shim.fetch_lick_hmac_key_from_azure",
        },
        "openItems": missing,
    }

    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    if seal and not missing:
        hmac_key = _resolve_lick_key()
        from korenet_infrastructure.sovereign._evidence import seal_phase

        sealed = seal_phase(
            hmac_key, EVIDENCE, "contracts-address-registry-v1", registry
        )
        registry["lickSignatureHex"] = sealed.get("lick_signature_hex")
        registry["evidencePackPath"] = sealed.get("evidence_path")

    REGISTRY_PATH.write_text(json.dumps(registry, indent=2) + "\n", encoding="utf-8")
    return {
        "status": "COMPLETE" if not missing else "PARTIAL",
        "registryPath": str(REGISTRY_PATH),
        "addresses": addresses,
        "missingFields": missing,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Wire deployment addresses into evidence registry"
    )
    parser.add_argument("--korechain", type=Path, default=DEFAULT_KORECHAIN)
    parser.add_argument("--lockmint", type=Path, default=DEFAULT_LOCKMINT)
    parser.add_argument("--korebtc", type=Path, default=DEFAULT_KOREBTC)
    parser.add_argument(
        "--correlation-id", default=f"sl-wire-registry-{_utcnow()[:10]}"
    )
    parser.add_argument(
        "--no-seal", action="store_true", help="Skip LICK seal (testing only)"
    )
    args = parser.parse_args()
    result = wire_address_registry(
        korechain_path=args.korechain,
        lockmint_path=args.lockmint,
        korebtc_path=args.korebtc,
        correlation_id=args.correlation_id,
        seal=not args.no_seal,
    )
    print(json.dumps(result, indent=2))
    if result.get("missingFields"):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
