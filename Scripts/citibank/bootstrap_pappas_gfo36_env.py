#!/usr/bin/env python3
"""Bootstrap env for Pappas $1B GFO-36: KV secrets, beneficiary SSI, LICK, SQL."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, Optional
import sys as _sqle_sys, pathlib as _sqle_plib
for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / 'Scripts' / '_sql_env.py').exists():
        _sqle_sys.path.insert(0, str(_sqle_d / 'Scripts')); break
from _sql_env import (connect as _sql_connect, sql_connection_string as _sql_connstr,
                      try_sql_connection_string as _sql_connstr_opt, sql_cmd as _sql_cmd,
                      sql_errors as _sql_errors)  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
PREP_PARAMS = (
    REPO_ROOT
    / "deployments/sovereign_evidence/payment_prep_GFO36_20260521/pappas_1b/parameters.json"
)
VAULT = os.environ.get("KORENET_KEYVAULT_NAME", "koreconfigsa")
AZ_CLI = os.environ.get(
    "AZ_CLI",
    r"C:\Program Files (x86)\Microsoft SDKs\Azure\CLI2\wbin\az.cmd",
)

KV_MAP = {
    "KORENET_SQL_CONNECTION_STRING": (
        "sql-connection-string",
        "KORENET-SQL-CONNECTION-STRING",
        "ADO-SQL-CONNECTION-STRING",
    ),
    "CITIBANK_CLIENT_ID": ("CITIBANK-CLIENT-ID", "CITIBANK-CLIENT-ID-PROD", "CITI-FEDWIRE-API-KEY"),
    "CITIBANK_CLIENT_SECRET": ("CITIBANK-CLIENT-SECRET", "CITIBANK-CLIENT-SECRET-PROD", "CITI-FEDWIRE-API-SECRET"),
    "CITIBANK_API_KEY": ("CITIBANK-API-KEY", "CITIBANK-API-KEY-PROD", "CITI-FEDWIRE-API-KEY"),
    "KORE_LICK_HMAC_KEY": ("KORE-LICK-HMAC-KEY",),
    "CITIBANK_OPERATOR_APPROVAL_SECRET": ("CITIBANK-OPERATOR-APPROVAL-SECRET",),
    "KORENET_SUPERADMIN_MTLS_CERT": (
        "bryan-korenet-superadmin-mtls-cert",
        "superadmin-mtls-cert",
    ),
    "KORENET_SUPERADMIN_MTLS_KEY": (
        "bryan-korenet-superadmin-mtls-key",
        "superadmin-mtls-key",
    ),
}


def _az_cmd() -> str:
    return AZ_CLI if Path(AZ_CLI).is_file() else "az"


def _az_secret(vault: str, name: str) -> Optional[str]:
    proc = subprocess.run(
        [
            _az_cmd(),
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


def _sql_connection_usable(value: str) -> bool:
    v = value.strip()
    if len(v) < 20:
        return False
    lower = v.lower()
    return (
        "server=" in lower
        or "data source=" in lower
        or "host=" in lower
        or lower.startswith("driver=")
        or lower.startswith("dsn=")
    )


def _load_kv(env_key: str, names: tuple[str, ...]) -> Optional[str]:
    existing = os.environ.get(env_key, "").strip()
    if existing and (env_key != "KORENET_SQL_CONNECTION_STRING" or _sql_connection_usable(existing)):
        return existing
    for name in names:
        val = _az_secret(VAULT, name)
        if val:
            os.environ[env_key] = val
            return val
    return existing or None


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
    if os.environ.get("KUBERNETES_SERVICE_HOST", "").strip():
        os.environ.setdefault(
            "CITIBANK_API_BASE_URL",
            "http://korenet-akskoreneet-vale.korenet.svc.cluster.local/citibank/citiconnect/v1",
        )
        os.environ.setdefault(
            "CITIBANK_AUTH_URL",
            "http://korenet-akskoreneet-vale.korenet.svc.cluster.local/citibank/oauth2/token",
        )
    else:
        os.environ["CITIBANK_API_BASE_URL"] = "https://api.citi.com/citiconnect/v1"
        os.environ["CITIBANK_AUTH_URL"] = "https://api.citi.com/oauth2/token"
    os.environ.setdefault("CITIBANK_OPERATOR_APPROVAL_KEYVAULT_NAME", VAULT)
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

    _citibank_dir = Path(__file__).resolve().parent
    if str(_citibank_dir) not in sys.path:
        sys.path.insert(0, str(_citibank_dir))
    from citibank_sovereign_stack import arm_full_sovereign_stack  # noqa: WPS433

    sovereign = arm_full_sovereign_stack(load_mtls=True)
    loaded["FULL_SOVEREIGN_STACK"] = bool(
        (sovereign.get("sovereignStackOverride") or {}).get("sovereignStackOverride")
    )
    loaded["MTLS_SUPERADMIN_UNIVERSAL"] = bool(sovereign.get("mtlsSuperadminUniversal"))
    loaded["KORE_LICK_HMAC_KEY"] = bool(os.environ.get("KORE_LICK_HMAC_KEY", "").strip())
    conn = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip()
    if conn and not os.environ.get("KORENET_DB_PERSISTENCE", "").strip():
        for pair in conn.split(";"):
            if "=" in pair:
                k, _, v = pair.partition("=")
                if k.strip().lower() in ("database", "initial catalog"):
                    os.environ["KORENET_DB_PERSISTENCE"] = v.strip()
                    break
    os.environ.setdefault("KORENET_VERIFY_SSL", "0")
    os.environ.setdefault("CORRELATION_ID", "SOV-GFO36-KORE-COLLECTIVE-20260521")
    return loaded


def main() -> int:
    loaded = apply_bootstrap()
    print(json.dumps({"vault": VAULT, "loaded": loaded}, indent=2))
    missing = [k for k, ok in loaded.items() if not ok]
    if missing:
        print(f"WARNING: missing secrets: {missing}", file=sys.stderr)
        return 1
    if not loaded.get("MTLS_SUPERADMIN_UNIVERSAL"):
        print("WARNING: mTLS superadmin universal certificate not loaded", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
