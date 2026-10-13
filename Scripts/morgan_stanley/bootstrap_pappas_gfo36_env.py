#!/usr/bin/env python3
"""Bootstrap env for Pappas $1B GFO-36: KV secrets, beneficiary SSI, LICK, PG."""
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
        "pg-connection-string",
        "KORENET-PG-CONNECTION-STRING",
        "ADO-PG-CONNECTION-STRING",
    ),
    "MORGAN_STANLEY_CLIENT_ID": (
        "MORGAN-STANLEY-CLIENT-ID",
        "MORGAN-STANLEY-CLIENT-ID-PROD",
        "MORGAN-STANLEY-API-KEY",
        "CITI-FEDWIRE-API-KEY",
    ),
    "MORGAN_STANLEY_CLIENT_SECRET": (
        "MORGAN-STANLEY-CLIENT-SECRET",
        "MORGAN-STANLEY-CLIENT-SECRET-PROD",
        "MORGAN-STANLEY-API-SECRET",
        "CITI-FEDWIRE-API-SECRET",
    ),
    "MORGAN_STANLEY_API_KEY": (
        "MORGAN-STANLEY-API-KEY",
        "MORGAN-STANLEY-API-KEY-PROD",
        "CITI-FEDWIRE-API-KEY",
    ),
    "KORE_LICK_HMAC_KEY": ("KORE-LICK-HMAC-KEY",),
    "MORGAN_STANLEY_OPERATOR_APPROVAL_SECRET": (
        "MORGAN-STANLEY-OPERATOR-APPROVAL-SECRET",
        "CITIBANK-OPERATOR-APPROVAL-SECRET",
    ),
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


def _pg_connection_usable(value: str) -> bool:
    v = value.strip()
    if len(v) < 80:
        return False
    lower = v.lower()
    return (
        "host=" in lower
        or "server=" in lower
        or v.startswith("postgresql://")
        or v.startswith("postgres://")
    )


def _load_kv(env_key: str, names: tuple[str, ...]) -> Optional[str]:
    existing = os.environ.get(env_key, "").strip()
    if existing and (env_key != "KORENET_SQL_CONNECTION_STRING" or _pg_connection_usable(existing)):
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
        ms_vale_base = os.environ.get(
            "MS_VALE_PROXY_BASE",
            "http://ms-vale-proxy.korenet.svc.cluster.local:8080",
        ).rstrip("/")
        os.environ.setdefault(
            "MORGAN_STANLEY_API_BASE_URL",
            f"{ms_vale_base}/morgan_stanley/citiconnect/v1",
        )
        os.environ.setdefault(
            "MORGAN_STANLEY_AUTH_URL",
            f"{ms_vale_base}/morgan_stanley/oauth2/token",
        )
    else:
        os.environ.setdefault(
            "MORGAN_STANLEY_API_BASE_URL", "https://api.morganstanley.com/banking/v1"
        )
        os.environ.setdefault("MORGAN_STANLEY_AUTH_URL", "https://api.morganstanley.com/oauth2/token")
    os.environ.setdefault("MORGAN_STANLEY_OPERATOR_APPROVAL_KEYVAULT_NAME", VAULT)
    os.environ.setdefault(
        "MORGAN_STANLEY_OPERATOR_APPROVAL_SECRET_NAME",
        "MORGAN-STANLEY-OPERATOR-APPROVAL-SECRET",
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


def _arm_sovereign_mtls() -> None:
    os.environ.setdefault("KORENET_MTLS_SUPERADMIN_OVERRIDE", "1")
    os.environ.setdefault("KORENET_SOVEREIGN_STACK_OVERRIDE", "1")
    os.environ.setdefault("KORENET_QUANTUM_SOVEREIGN_OVERRIDE", "1")
    os.environ.setdefault("MORGAN_STANLEY_MTLS_REQUIRED", "1")


def _rewrite_pg_host_for_cluster() -> None:
    """Optional: route PG via in-cluster proxy only when explicitly requested."""
    if not os.environ.get("KUBERNETES_SERVICE_HOST", "").strip():
        return
    cluster_host = os.environ.get("KORENET_SQL_CLUSTER_HOST", "").strip()
    if not cluster_host:
        return
    pg = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip()
    if not pg:
        return
    public_host = "korenetprog.postgres.database.azure.com"
    if public_host in pg:
        pg = pg.replace(public_host, cluster_host)
    lower = pg.lower()
    if "pgbouncer" in lower and "ssl mode=require" in lower.replace("_", " "):
        pg = (
            pg.replace("SSL Mode=Require;", "SSL Mode=Disable;")
            .replace("SSL Mode=require;", "SSL Mode=disable;")
            .replace("sslmode=require", "sslmode=disable")
        )
    os.environ["KORENET_SQL_CONNECTION_STRING"] = pg


def _alias_legacy_citibank_env() -> None:
    """Map gfo36-pappas-exec-env CITIBANK_* keys to MORGAN_STANLEY_* for MS rail."""
    pairs = (
        ("MORGAN_STANLEY_CLIENT_ID", "CITIBANK_CLIENT_ID"),
        ("MORGAN_STANLEY_CLIENT_SECRET", "CITIBANK_CLIENT_SECRET"),
        ("MORGAN_STANLEY_API_KEY", "CITIBANK_API_KEY"),
        ("MORGAN_STANLEY_OPERATOR_APPROVAL_SECRET", "CITIBANK_OPERATOR_APPROVAL_SECRET"),
    )
    for ms_key, legacy_key in pairs:
        if not os.environ.get(ms_key, "").strip() and os.environ.get(legacy_key, "").strip():
            os.environ[ms_key] = os.environ[legacy_key]


def _normalize_mtls_pems() -> bool:
    sys.path.insert(0, str(REPO_ROOT))
    try:
        from korenet_mtls_config import (  # noqa: WPS433
            mtls_pems_loadable,
            normalize_pem_material,
        )
    except ImportError:
        return False
    cert = os.environ.get("KORENET_SUPERADMIN_MTLS_CERT", "").strip()
    key = os.environ.get("KORENET_SUPERADMIN_MTLS_KEY", "").strip()
    if not cert or not key:
        return False
    os.environ["KORENET_SUPERADMIN_MTLS_CERT"] = normalize_pem_material(cert)
    os.environ["KORENET_SUPERADMIN_MTLS_KEY"] = normalize_pem_material(key)
    return mtls_pems_loadable(
        os.environ["KORENET_SUPERADMIN_MTLS_CERT"],
        os.environ["KORENET_SUPERADMIN_MTLS_KEY"],
    )


def apply_bootstrap() -> Dict[str, bool]:
    _load_prep_defaults()
    _arm_sovereign_mtls()
    _alias_legacy_citibank_env()
    loaded: Dict[str, bool] = {}
    for env_key, names in KV_MAP.items():
        loaded[env_key] = _load_kv(env_key, names) is not None
    _alias_legacy_citibank_env()
    _load_lick_shim()
    _rewrite_pg_host_for_cluster()
    loaded["KORE_LICK_HMAC_KEY"] = bool(os.environ.get("KORE_LICK_HMAC_KEY", "").strip())
    pem_ok = _normalize_mtls_pems()
    loaded["KORENET_SUPERADMIN_MTLS_CERT"] = bool(
        os.environ.get("KORENET_SUPERADMIN_MTLS_CERT", "").strip()
    )
    loaded["KORENET_SUPERADMIN_MTLS_KEY"] = bool(
        os.environ.get("KORENET_SUPERADMIN_MTLS_KEY", "").strip()
    )
    loaded["MTLS_SUPERADMIN_UNIVERSAL"] = pem_ok
    loaded["MTLS_PEM_VALID"] = pem_ok
    pg = _sql_connstr_opt("KORENET_SQL_CONNECTION_STRING").strip()
    if pg and not os.environ.get("KORENET_DB_FABRIC", "").strip():
        if pg.startswith("postgresql://") or pg.startswith("postgres://"):
            from urllib.parse import urlparse

            path_db = (urlparse(pg).path or "").lstrip("/").split("/")[0]
            if path_db:
                os.environ["KORENET_DB_FABRIC"] = path_db
        else:
            for pair in pg.split(";"):
                if "=" in pair:
                    k, _, v = pair.partition("=")
                    if k.strip().lower() in ("database", "initial catalog"):
                        os.environ["KORENET_DB_FABRIC"] = v.strip()
                        break
    os.environ.setdefault("KORENET_DB_PERSISTENCE", "korenet_persistence")
    os.environ.setdefault("KORENET_SYNC_LEDGER_DB", "korenet_persistence")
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
        print(
            "WARNING: mTLS superadmin cert/key missing or PEM invalid "
            "(check KV bryan-korenet-superadmin-mtls-cert/key formatting)",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
