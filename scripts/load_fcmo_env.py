#!/usr/bin/env python3
"""Load FCMO sovereign env vars from Azure Key Vault koreconfigsa.

Python equivalent of Scripts/fcmo_env.sh and Scripts/load_fcmo_env.ps1.
Dot-source / import before running Full-Chain Master Orchestrator or go-live
runbooks that need arming, KoreBTC, or KoreChain credentials.

Usage:
    python Scripts/load_fcmo_env.py          # print export lines (bash-friendly)
    python -c "from load_fcmo_env import load_fcmo_env; load_fcmo_env()"
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from typing import Mapping

VAULT_NAME = "koreconfigsa"
AZURE_KEYVAULT_URL = "https://koreconfigsa.vault.azure.net"
ACR_REGISTRY = "korenetsacr.azurecr.io"

# Key Vault secret name -> environment variable
_KV_SECRETS: Mapping[str, str] = {
    "LICK-HMAC-KEY": "LICK_HMAC_KEY",
    "ARMING-BEARER-TOKEN": "ARMING_BEARER_TOKEN",
    "KOREBTC-RPC-USER": "KOREBTC_BITCOIND_RPC_USER",
    "KOREBTC-RPC-PASSWORD": "KOREBTC_BITCOIND_RPC_PASSWORD",
    "KORECHAIN-DEPLOYER-KEY": "KORECHAIN_DEPLOYER_KEY",
    "KORECHAIN-SIGNER-KEY": "KORECHAIN_SIGNER_KEY",
    "KOREBTC-FEDERATION-PUBKEYS": "KOREBTC_FEDERATION_PUBKEYS",
}

_STATIC_VARS: Mapping[str, str] = {
    "KOREBTC_BITCOIND_RPC_URL": "http://127.0.0.1:38332",
    "KORECHAIN_RPC_URL": "http://127.0.0.1:18545",
    "KORECHAIN_CHAIN_ID": "7777",
    "KOREBTC_FEDERATION_THRESHOLD": "2",
    "ARMING_ENDPOINT": "http://127.0.0.1:18080",
    "SENTINEL_ARM_ENDPOINT": "http://127.0.0.1:18080/sentinel/arm",
    "SENTINEL_STATE_ENDPOINT": "http://127.0.0.1:18080/sentinel/state",
    "GBCC_ARM_ENDPOINT": "http://127.0.0.1:18080/gbcc/arm",
    "GBCC_STATE_ENDPOINT": "http://127.0.0.1:18080/gbcc/state",
    "GOVERNANCE_STATE_ENDPOINT": "http://127.0.0.1:18080/governance/state",
    "GENESIS_MODE": "FULL",
    "SOVEREIGN_DEPLOY_SKIP": "true",
    "ECOSYSTEM_DEPLOY_REGISTRY": "KoreNet.Blockchain/deployments/ecosystem-korechain.json",
    "SOVEREIGN_EVIDENCE_DIR": "deployments/sovereign_evidence",
    "SOVEREIGN_EVIDENCE_RUNS_DIR": "deployments/sovereign_evidence/full_chain_runs",
    "AZURE_KEYVAULT_URL": AZURE_KEYVAULT_URL,
    "ACR_REGISTRY": ACR_REGISTRY,
}

PORT_FORWARD_HINTS = (
    "kubectl port-forward svc/arming-control-plane 18080:8080 -n korenetprod",
    "kubectl port-forward pod/korechain-besu-0 18545:8545 -n korenetprod",
    "kubectl port-forward svc/korebtc-node 38332:38332 -n korebtc",
)


def _kv_get(secret_name: str, *, vault_name: str = VAULT_NAME) -> str:
    try:
        proc = subprocess.run(
            [
                "az",
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                vault_name,
                "--name",
                secret_name,
                "--query",
                "value",
                "-o",
                "tsv",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "az CLI not found. Install Azure CLI, run 'az login', "
            "or dot-source Scripts/load_fcmo_env.ps1"
        ) from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"Could not resolve Key Vault secret {secret_name!r}: {detail}")
    value = (proc.stdout or "").strip()
    if not value:
        raise RuntimeError(f"Key Vault secret {secret_name!r} returned empty value")
    return value


def load_fcmo_env(
    *,
    vault_name: str = VAULT_NAME,
    overwrite: bool = False,
    skip_kv: bool = False,
) -> dict[str, str]:
    """Load FCMO env into os.environ. Returns the vars that were set."""
    loaded: dict[str, str] = {}

    for env_name, value in _STATIC_VARS.items():
        if not overwrite and os.environ.get(env_name):
            continue
        os.environ[env_name] = value
        loaded[env_name] = value

    if skip_kv:
        return loaded

    for secret_name, env_name in _KV_SECRETS.items():
        if not overwrite and os.environ.get(env_name):
            continue
        value = _kv_get(secret_name, vault_name=vault_name)
        os.environ[env_name] = value
        loaded[env_name] = value

    return loaded


def fcmo_env_status() -> dict[str, object]:
    """Return readiness snapshot without loading secrets."""
    required = sorted(set(_STATIC_VARS) | set(_KV_SECRETS.values()))
    present = [name for name in required if os.environ.get(name)]
    missing = [name for name in required if not os.environ.get(name)]
    return {
        "vault": VAULT_NAME,
        "requiredCount": len(required),
        "presentCount": len(present),
        "missing": missing,
        "ready": not missing,
        "portForwards": list(PORT_FORWARD_HINTS),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Load FCMO env from Azure Key Vault")
    parser.add_argument("--vault", default=VAULT_NAME)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--skip-kv", action="store_true", help="Set static vars only")
    parser.add_argument("--status", action="store_true", help="Print readiness JSON only")
    parser.add_argument("--export-shell", action="store_true", help="Emit bash export lines")
    args = parser.parse_args()

    if args.status:
        print(json.dumps(fcmo_env_status(), indent=2))
        return 0

    try:
        loaded = load_fcmo_env(
            vault_name=args.vault,
            overwrite=args.overwrite,
            skip_kv=args.skip_kv,
        )
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.export_shell:
        for key, value in loaded.items():
            escaped = value.replace("'", "'\"'\"'")
            print(f"export {key}='{escaped}'")
        return 0

    status = fcmo_env_status()
    print(f"[load_fcmo_env] Loaded {len(loaded)} vars from vault {args.vault}")
    print(f"[load_fcmo_env] ready={status['ready']} missing={status['missing']}")
    print("[load_fcmo_env] Required port-forwards:")
    for hint in PORT_FORWARD_HINTS:
        print(f"  {hint}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
