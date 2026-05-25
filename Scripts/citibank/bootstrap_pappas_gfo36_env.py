#!/usr/bin/env python3
"""Bootstrap env for Pappas $1B GFO-36: KV secrets, beneficiary SSI, LICK, PG."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
PREP_PARAMS = (
    REPO_ROOT
    / "deployments/sovereign_evidence/payment_prep_GFO36_20260521/pappas_1b/parameters.json"
)
VAULT = os.environ.get("KORENET_KEYVAULT_NAME", "koreconfigsa")

KV_MAP = {
    "KORENET_PG_CONNECTION_STRING": (
        "pg-connection-string",
        "KORENET-PG-CONNECTION-STRING",
        "ADO-PG-CONNECTION-STRING",
    ),
    "CITIBANK_CLIENT_ID": ("CITIBANK-CLIENT-ID", "CITIBANK-CLIENT-ID-PROD"),
    "CITIBANK_CLIENT_SECRET": ("CITIBANK-CLIENT-SECRET", "CITIBANK-CLIENT-SECRET-PROD"),
    "CITIBANK_API_KEY": ("CITIBANK-API-KEY", "CITIBANK-API-KEY-PROD"),
    "KORE_LICK_HMAC_KEY": ("KORE-LICK-HMAC-KEY",),
}


def _az_secret(vault: str, name: str) -> Optional[str]:
    proc = subprocess.run(
        [
            "az",
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            vault,
            "--name",
            name,
            "--query",
            "value",
            "-o",
            "tsv",
        ],
        capture_output=True,
        text=True,
        timeout=45,
    )
    if proc.returncode == 0 and proc.stdout.strip():
        return proc.stdout.strip()
    return None


def _load_kv(env_key: str, names: tuple[str, ...]) -> Optional[str]:
    existing = os.environ.get(env_key, "").strip()
    if existing:
        return existing
    for name in names:
        val = _az_secret(VAULT, name)
        if val:
            os.environ[env_key] = val
            return val
    return None


def _load_prep_defaults() -> None:
    if not PREP_PARAMS.is_file():
        return
    params = json.loads(PREP_PARAMS.read_text(encoding="utf-8"))
    os.environ.setdefault("ELAINE_D_PAPA_ATTORNEY_ACCOUNT", "6877035346")
    hint = params.get("beneficiary", {}).get("readmeAccountHint", "6877035346")
    if hint:
        os.environ.setdefault("ELAINE_D_PAPA_ATTORNEY_ACCOUNT", str(hint))
    os.environ.setdefault("ELAINE_D_PAPA_ATTORNEY_BIC", "CITIUS33")
    os.environ.setdefault("ELAINE_D_PAPA_ATTORNEY_ABA", "021000089")
    os.environ.setdefault(
        "CITIBANK_OPERATOR_APPROVAL_KEYVAULT_NAME", VAULT
    )
    os.environ.setdefault(
        "CITIBANK_OPERATOR_APPROVAL_SECRET_NAME", "CITIBANK-OPERATOR-APPROVAL-SECRET"
    )


def _load_lick_shim() -> None:
    if os.environ.get("KORE_LICK_HMAC_KEY", "").strip():
        return
    sys.path.insert(0, str(REPO_ROOT))
    try:
        import kore_lick_key_shim  # noqa: WPS433

        key = kore_lick_key_shim.fetch_lick_hmac_key_from_azure()
        if key:
            os.environ["KORE_LICK_HMAC_KEY"] = key
    except Exception:
        pass


def apply_bootstrap() -> Dict[str, bool]:
    _load_prep_defaults()
    loaded: Dict[str, bool] = {}
    for env_key, names in KV_MAP.items():
        loaded[env_key] = _load_kv(env_key, names) is not None
    _load_lick_shim()
    loaded["KORE_LICK_HMAC_KEY"] = bool(os.environ.get("KORE_LICK_HMAC_KEY", "").strip())
    os.environ.setdefault("KORENET_VERIFY_SSL", "0")
    os.environ.setdefault("CORRELATION_ID", "SOV-GFO36-KORE-COLLECTIVE-20260521")
    return loaded


def main() -> int:
    status = apply_bootstrap()
    print(json.dumps({"vault": VAULT, "loaded": status}, indent=2))
    missing = [k for k, ok in status.items() if not ok]
    if missing:
        print(f"WARNING: missing secrets: {missing}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
