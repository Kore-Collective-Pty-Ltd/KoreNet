"""Load FCMO sovereign go-live env vars from Azure Key Vault koreconfigsa.

Cross-platform equivalent of Scripts/load_fcmo_env.ps1 and Scripts/fcmo_env.sh.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from typing import Any


def _resolve_az_executable() -> str:
    """Resolve Azure CLI on Windows (az.cmd) and POSIX."""
    for candidate in ("az", "az.cmd", "az.bat"):
        found = shutil.which(candidate)
        if found:
            return found
    if sys.platform == "win32":
        for pat in (
            os.path.join(
                os.environ.get("ProgramFiles", ""),
                "Microsoft SDKs",
                "Azure",
                "CLI2",
                "wbin",
                "az.cmd",
            ),
            os.path.join(
                os.environ.get("ProgramFiles(x86)", ""),
                "Microsoft SDKs",
                "Azure",
                "CLI2",
                "wbin",
                "az.cmd",
            ),
        ):
            if pat and os.path.isfile(pat):
                return pat
    return "az"


VAULT = "koreconfigsa"

# Secrets pulled from Key Vault (name -> env var)
_KV_SECRETS: dict[str, str] = {
    "LICK-HMAC-KEY": "LICK_HMAC_KEY",
    "ARMING-BEARER-TOKEN": "ARMING_BEARER_TOKEN",
    "KOREBTC-RPC-USER": "KOREBTC_BITCOIND_RPC_USER",
    "KOREBTC-RPC-PASSWORD": "KOREBTC_BITCOIND_RPC_PASSWORD",
    "KOREBTC-FEDERATION-PUBKEYS": "KOREBTC_FEDERATION_PUBKEYS",
    "KORECHAIN-DEPLOYER-KEY": "KORECHAIN_DEPLOYER_KEY",
    "KORECHAIN-SIGNER-KEY": "KORECHAIN_SIGNER_KEY",
}

_SB_SECRET_ALIASES = (
    "ServiceBus-ConnectionString",
    "SERVICEBUS-CONNECTION-STRING",
    "SERVICE-BUS-CONNECTION-STRING",
    "sb-connection-string",
)

_EH_SECRET_ALIASES = (
    "EVENTHUB-CONNECTION-STRING",
    "KORENET-EVENTHUB-CONNECTION-STRING",
)

# Static defaults (not from KV)
_STATIC_DEFAULTS: dict[str, str] = {
    "KOREBTC_BITCOIND_RPC_URL": "http://127.0.0.1:38332",
    "KOREBTC_FEDERATION_THRESHOLD": "2",
    "KORECHAIN_RPC_URL": "http://127.0.0.1:18545",
    "KORECHAIN_CHAIN_ID": "7777",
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
    "AZURE_KEYVAULT_URL": "https://koreconfigsa.vault.azure.net",
    "ACR_REGISTRY": "korenetsacr.azurecr.io",
    "SERVICE_BUS_NAMESPACE_FQDN": "korenet-sbus-alias.servicebus.windows.net",
    "SERVICE_BUS_NAMESPACE": "korenet-servicebus",
    "AZURE_SERVICEBUS_NAMESPACE": "korenet-sbus-alias.servicebus.windows.net",
    "KORENET_EVENTHUB_NAME": "korenet-infrastructure-errors",
}

_REQUIRED_FOR_FCMO = (
    "LICK_HMAC_KEY",
    "ARMING_BEARER_TOKEN",
    "KOREBTC_BITCOIND_RPC_USER",
    "KOREBTC_BITCOIND_RPC_PASSWORD",
    "KOREBTC_FEDERATION_PUBKEYS",
    "KORECHAIN_DEPLOYER_KEY",
    "KORECHAIN_SIGNER_KEY",
    "KOREBTC_BITCOIND_RPC_URL",
    "KORECHAIN_RPC_URL",
    "ARMING_ENDPOINT",
    "GOVERNANCE_STATE_ENDPOINT",
    "GENESIS_MODE",
    "SOVEREIGN_DEPLOY_SKIP",
)

_PORT_FORWARDS = (
    "kubectl port-forward svc/arming-control-plane 18080:8080 -n korenetprod",
    "kubectl port-forward pod/korechain-besu-0 18545:8545 -n korenetprod",
    "kubectl port-forward svc/korebtc-node 38332:38332 -n korebtc",
)


def _az_kv_get(secret_name: str) -> str | None:
    try:
        az_exe = _resolve_az_executable()
        proc = subprocess.run(
            [
                az_exe,
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                VAULT,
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
    except OSError as exc:
        raise RuntimeError(
            "az CLI not found. Install Azure CLI, run 'az login', "
            "or dot-source Scripts/load_fcmo_env.ps1"
        ) from exc
    if proc.returncode != 0:
        return None
    value = (proc.stdout or "").strip()
    return value or None


def _az_kv_get_first(names: tuple[str, ...]) -> str | None:
    for name in names:
        value = _az_kv_get(name)
        if value:
            return value
    return None


def _set_env(name: str, value: str) -> None:
    os.environ[name] = value


def load_fcmo_env(*, include_service_bus: bool = True) -> dict[str, str]:
    """Load env vars from koreconfigsa. Returns map of var names loaded this call."""
    loaded: dict[str, str] = {}

    for secret_name, env_name in _KV_SECRETS.items():
        value = _az_kv_get(secret_name)
        if not value:
            raise RuntimeError(
                f"Failed to read Key Vault secret '{secret_name}' from {VAULT}"
            )
        _set_env(env_name, value)
        loaded[env_name] = "<redacted>"

    for env_name, value in _STATIC_DEFAULTS.items():
        _set_env(env_name, value)
        loaded[env_name] = value

    if include_service_bus:
        sb_conn = _az_kv_get_first(_SB_SECRET_ALIASES)
        if sb_conn:
            for alias in (
                "SERVICE_BUS_CONNECTION_STRING",
                "SERVICEBUS_CONNECTION_STRING",
                "AZURE_SERVICEBUS_CONNECTION_STRING",
                "BOND_SERVICEBUS_CONNECTION_STRING",
                "OPS_SERVICEBUS_CONNECTION_STRING",
            ):
                _set_env(alias, sb_conn)
                loaded[alias] = "<redacted>"

        eh_conn = _az_kv_get_first(_EH_SECRET_ALIASES)
        if eh_conn:
            for alias in (
                "KORENET_EVENTHUB_CONNECTION_STRING",
                "EVENTHUB_CONNECTION_STRING",
            ):
                _set_env(alias, eh_conn)
                loaded[alias] = "<redacted>"

    return loaded


def fcmo_env_status() -> dict[str, Any]:
    """Return readiness snapshot without exposing secret values."""
    missing = [
        name for name in _REQUIRED_FOR_FCMO if not os.environ.get(name, "").strip()
    ]
    present = [name for name in _REQUIRED_FOR_FCMO if os.environ.get(name, "").strip()]
    return {
        "vault": VAULT,
        "ready": len(missing) == 0,
        "requiredCount": len(_REQUIRED_FOR_FCMO),
        "presentCount": len(present),
        "missing": missing,
        "serviceBusLoaded": bool(os.environ.get("SERVICE_BUS_CONNECTION_STRING")),
        "eventHubLoaded": bool(os.environ.get("KORENET_EVENTHUB_CONNECTION_STRING")),
        "portForwards": list(_PORT_FORWARDS),
    }


def main() -> None:
    import argparse
    import json

    parser = argparse.ArgumentParser(
        description="Load FCMO env from Key Vault koreconfigsa"
    )
    parser.add_argument(
        "--load-env", action="store_true", help="Load env vars into process"
    )
    parser.add_argument(
        "--status", action="store_true", help="Print env readiness JSON"
    )
    args = parser.parse_args()

    if args.load_env:
        load_fcmo_env()
    if args.status or not args.load_env:
        print(json.dumps(fcmo_env_status(), indent=2))


if __name__ == "__main__":
    main()
