#!/usr/bin/env python3
"""Load PNR ops auth env vars from koreconfigsa (Python port of load_pnr_env.ps1).

Never prints secret values. Sets process env for downstream runbook scripts.
"""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from pathlib import Path
from typing import Iterable

REPO = Path(__file__).resolve().parents[1]
VAULT_URL = os.getenv("KORENET_KV_URL", "https://koreconfigsa.vault.azure.net")
VAULT_NAMES = ("koreconfigsa", "korenet-kv")
KV_FETCH_TIMEOUT_S = float(os.getenv("KORENET_KV_FETCH_TIMEOUT_S", "8"))

SENTINEL_SECRET_NAMES = ("SENTINEL-BEARER", "SENTINEL_BEARER")
PNR_TOKEN_NAMES = ("PNR-BEARER-TOKEN", "PNR_BEARER_TOKEN", "pnr-bearer-token")
PREFLIGHT_TOKEN_NAMES = ("PNR-PREFLIGHT-TOKEN", "JWT-BEARER", "CRM-API-KEY")
CRM_API_KEY_NAMES = ("CRM-API-KEY", "CRM_API_KEY")
JWT_SECRET_NAMES = ("jwt-secret", "JWT-API-KEY", "JWT__SecretKey")


def _azure_credential_available() -> bool:
    if os.getenv("KORENET_KV_SKIP", "").lower() in {"1", "true", "yes"}:
        return False
    return any(
        os.getenv(name)
        for name in (
            "AZURE_CLIENT_ID",
            "AZURE_TENANT_ID",
            "AZURE_FEDERATED_TOKEN_FILE",
            "MSI_ENDPOINT",
            "IDENTITY_ENDPOINT",
            "AZURE_AUTHORITY_HOST",
        )
    )


def _import_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if not raw or raw.startswith("#") or "=" not in raw:
            continue
        name, value = raw.split("=", 1)
        name = name.strip()
        value = value.strip().strip('"').strip("'")
        if name and value and not os.getenv(name):
            os.environ[name] = value


def _fetch_kv_secret(secret_name: str) -> str | None:
    if not _azure_credential_available():
        return None

    def _inner() -> str | None:
        try:
            from azure.identity import DefaultAzureCredential
            from azure.keyvault.secrets import SecretClient
        except ImportError as exc:
            raise RuntimeError(
                "azure-identity and azure-keyvault-secrets required: pip install azure-identity azure-keyvault-secrets"
            ) from exc

        credential = DefaultAzureCredential(
            exclude_interactive_browser_credential=True,
            exclude_visual_studio_code_credential=True,
        )
        for vault_name in VAULT_NAMES:
            url = f"https://{vault_name}.vault.azure.net"
            try:
                client = SecretClient(vault_url=url, credential=credential)
                value = client.get_secret(secret_name).value
                if value and value.strip():
                    return value.strip()
            except Exception:
                continue
        return None

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(_inner)
        try:
            return future.result(timeout=KV_FETCH_TIMEOUT_S)
        except FuturesTimeoutError:
            return None


def _first_secret(names: Iterable[str]) -> str | None:
    for name in names:
        value = _fetch_kv_secret(name)
        if value:
            return value
    return None


def _set_if_missing(name: str, value: str | None) -> bool:
    if value and not os.getenv(name):
        os.environ[name] = value
        return True
    return False


def load_pnr_env_from_koreconfigsa() -> dict[str, bool | str]:
    _import_dotenv(REPO / ".env")
    _import_dotenv(REPO / "docs" / "treasury" / "sovereign-liquidity" / "scripts" / ".env.phase9")

    loaded: dict[str, bool | str] = {"vaultUrl": VAULT_URL}

    if not os.getenv("SENTINEL_BEARER"):
        _set_if_missing("SENTINEL_BEARER", _first_secret(SENTINEL_SECRET_NAMES))

    if not os.getenv("PNR_BEARER_TOKEN"):
        if os.getenv("SENTINEL_BEARER"):
            _set_if_missing("PNR_BEARER_TOKEN", os.environ["SENTINEL_BEARER"])
        else:
            pnr = _first_secret(PNR_TOKEN_NAMES)
            _set_if_missing("PNR_BEARER_TOKEN", pnr)
            if pnr and not os.getenv("SENTINEL_BEARER"):
                _set_if_missing("SENTINEL_BEARER", pnr)

    if not os.getenv("PNR_PREFLIGHT_TOKEN"):
        if os.getenv("PNR_BEARER_TOKEN"):
            _set_if_missing("PNR_PREFLIGHT_TOKEN", os.environ["PNR_BEARER_TOKEN"])
        else:
            _set_if_missing("PNR_PREFLIGHT_TOKEN", _first_secret(PREFLIGHT_TOKEN_NAMES))

    if not os.getenv("CRM_API_KEY"):
        _set_if_missing("CRM_API_KEY", _first_secret(CRM_API_KEY_NAMES))

    if not os.getenv("KORENET_JWT_SECRET"):
        jwt_secret = _first_secret(JWT_SECRET_NAMES)
        _set_if_missing("KORENET_JWT_SECRET", jwt_secret)

    if not os.getenv("PNR_PREFLIGHT_URL"):
        os.environ["PNR_PREFLIGHT_URL"] = "https://pnr.korenet.cloud"

    loaded.update(
        {
            "azureCredentialDetected": _azure_credential_available(),
            "SENTINEL_BEARER": bool(os.getenv("SENTINEL_BEARER")),
            "PNR_BEARER_TOKEN": bool(os.getenv("PNR_BEARER_TOKEN")),
            "PNR_PREFLIGHT_TOKEN": bool(os.getenv("PNR_PREFLIGHT_TOKEN")),
            "CRM_API_KEY": bool(os.getenv("CRM_API_KEY")),
            "KORENET_JWT_SECRET": bool(os.getenv("KORENET_JWT_SECRET")),
            "PNR_PREFLIGHT_URL": os.getenv("PNR_PREFLIGHT_URL", ""),
        }
    )
    return loaded


def main() -> int:
    status = load_pnr_env_from_koreconfigsa()
    print(json.dumps(status))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
