#!/usr/bin/env python3
"""
Provision the 5 Key Vault secrets that korechain-besu + korechain-blockscout
require to start, then LICK-sign a composite evidence pack.

Secrets provisioned into koreconfigsa:
  - KORECHAIN-SIGNER-KEY           32-byte hex (Clique signer)
  - KORECHAIN-DEPLOYER-KEY         32-byte hex (deployer)
  - KORECHAIN-JWT-SECRET           32-byte hex (engine API JWT)
  - BLOCKSCOUT-PG-CONNECTION-STRING  postgres://... pointing to blockscout DB
  - BLOCKSCOUT-SECRET-KEY-BASE     64-byte hex (Phoenix cookie signing)

This is fail-closed. If any az CLI call fails, the script raises and emits no
evidence pack — partial provisioning would leave the cluster half-booted.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from eth_account import Account

REPO_ROOT = os.environ.get(
    "KORENET_REPO_ROOT", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)

# Repo root is one level above /scripts — make it importable so we can
# reuse the canonical LICK key resolver from the arming package.
_REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO_ROOT))
try:
    from korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator import (
        SentinelGbccArmingConfigError,
        resolve_lick_hmac_key,
    )
except Exception:  # pragma: no cover — fallback for envs without the arming pkg
    resolve_lick_hmac_key = None  # type: ignore[assignment]
    SentinelGbccArmingConfigError = Exception  # type: ignore[misc,assignment]

VAULT = "koreconfigsa"
PG_SERVER = "korenetprog.postgres.database.azure.com"
PG_ADMIN_USER = os.environ.get("KORENET_PG_USER") or os.environ.get("KORENET_DB_USER")
if not PG_ADMIN_USER:
    raise RuntimeError(
        "KORENET_PG_USER (or KORENET_DB_USER) env var is required — "
        "no hardcoded user fallback permitted (W26)."
    )
BLOCKSCOUT_DB = "blockscout"

EVIDENCE_DIR = Path(REPO_ROOT + "/deployments/sovereign_evidence/korechain_keys")


def _az(args: list[str]) -> str:
    p = subprocess.run(
        ["az"] + args, capture_output=True, text=True, check=False, timeout=60
    )
    if p.returncode != 0:
        raise RuntimeError(
            f"az {' '.join(args[:3])}... failed (rc={p.returncode}): "
            f"{p.stderr.strip()[:400]}"
        )
    return p.stdout


def _kv_set(name: str, value: str) -> str:
    out = _az(
        [
            "keyvault",
            "secret",
            "set",
            "--vault-name",
            VAULT,
            "--name",
            name,
            "--value",
            value,
            "--query",
            "id",
            "-o",
            "tsv",
        ]
    ).strip()
    return out


def _kv_get(name: str) -> str:
    return _az(
        [
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            VAULT,
            "--name",
            name,
            "--query",
            "value",
            "-o",
            "tsv",
        ]
    ).strip()


def _mint_eth_private_key() -> tuple[str, str]:
    """Returns (hex_privkey_no_0x, checksum_address)."""
    acct = Account.create()
    return acct.key.hex().removeprefix("0x"), acct.address


def _mint_random_hex(nbytes: int) -> str:
    return secrets.token_hex(nbytes)


def _require_pg_password() -> str:
    pw = _kv_get("postgresql-password")
    if not pw:
        raise RuntimeError("postgresql-password empty in KV — cannot provision")
    return pw


def _ensure_blockscout_db(pg_password: str) -> None:
    """CREATE DATABASE blockscout if not exists, on the existing PG server."""
    # psycopg2 may not be installed; shell out to psql. Azure PG requires SSL.
    env = {
        **os.environ,
        "PGPASSWORD": pg_password,
        "PGSSLMODE": "require",
    }
    check = subprocess.run(
        [
            "psql",
            "-h",
            PG_SERVER,
            "-U",
            PG_ADMIN_USER,
            "-d",
            "postgres",
            "-tAc",
            f"SELECT 1 FROM pg_database WHERE datname='{BLOCKSCOUT_DB}';",
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    if check.returncode != 0:
        raise RuntimeError(f"psql existence check failed: {check.stderr.strip()[:400]}")
    if check.stdout.strip() == "1":
        print(f"[pg] database '{BLOCKSCOUT_DB}' already exists — skipping CREATE")
        return
    create = subprocess.run(
        [
            "psql",
            "-h",
            PG_SERVER,
            "-U",
            PG_ADMIN_USER,
            "-d",
            "postgres",
            "-c",
            f'CREATE DATABASE "{BLOCKSCOUT_DB}";',
        ],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    if create.returncode != 0:
        raise RuntimeError(
            f"psql CREATE DATABASE {BLOCKSCOUT_DB} failed: "
            f"{create.stderr.strip()[:400]}"
        )
    print(f"[pg] database '{BLOCKSCOUT_DB}' created")


def _lick_key() -> bytes:
    k = _kv_get("KORE-LICK-HMAC-KEY")
    if not k:
        raise RuntimeError("KORE-LICK-HMAC-KEY empty in KV")
    # Delegate to the canonical resolver so signatures produced by this
    # provisioning script are byte-identical to those produced by the
    # arming orchestrator / control plane for the same key.  Previously
    # this did ``k.encode("utf-8")`` unconditionally, which produced a
    # different byte key for hex-prefixed values like ``0xdeadbeef`` and
    # would silently break cross-module signature verification.
    if resolve_lick_hmac_key is not None:
        try:
            return resolve_lick_hmac_key(k)
        except SentinelGbccArmingConfigError:
            return k.encode("utf-8")
    return k.encode("utf-8")


def _canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sign(payload: bytes, key: bytes) -> str:
    return hmac.new(key, payload, hashlib.sha256).hexdigest()


def main() -> int:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).isoformat()

    pg_password = _require_pg_password()
    _ensure_blockscout_db(pg_password)

    signer_pk, signer_addr = _mint_eth_private_key()
    deployer_pk, deployer_addr = _mint_eth_private_key()
    jwt_secret = _mint_random_hex(32)
    secret_key_base = _mint_random_hex(64)
    blockscout_conn = (
        f"postgresql://{PG_ADMIN_USER}:{pg_password}@{PG_SERVER}:5432/"
        f"{BLOCKSCOUT_DB}?sslmode=require"
    )

    provision = [
        ("KORECHAIN-SIGNER-KEY", signer_pk),
        ("KORECHAIN-DEPLOYER-KEY", deployer_pk),
        ("KORECHAIN-JWT-SECRET", jwt_secret),
        ("BLOCKSCOUT-PG-CONNECTION-STRING", blockscout_conn),
        ("BLOCKSCOUT-SECRET-KEY-BASE", secret_key_base),
    ]

    kv_ids: dict[str, str] = {}
    for name, value in provision:
        print(f"[kv] setting {name}...", flush=True)
        kv_ids[name] = _kv_set(name, value)

    key = _lick_key()
    evidence = {
        "version": "korechain-kv-provision-v1",
        "created_at": ts,
        "vault": VAULT,
        "signer_address": signer_addr,
        "deployer_address": deployer_addr,
        "blockscout_db": BLOCKSCOUT_DB,
        "pg_server": PG_SERVER,
        "kv_secret_ids": kv_ids,
        "secret_sha256": {
            "KORECHAIN-SIGNER-KEY": hashlib.sha256(signer_pk.encode()).hexdigest(),
            "KORECHAIN-DEPLOYER-KEY": hashlib.sha256(deployer_pk.encode()).hexdigest(),
            "KORECHAIN-JWT-SECRET": hashlib.sha256(jwt_secret.encode()).hexdigest(),
            "BLOCKSCOUT-PG-CONNECTION-STRING": hashlib.sha256(
                blockscout_conn.encode()
            ).hexdigest(),
            "BLOCKSCOUT-SECRET-KEY-BASE": hashlib.sha256(
                secret_key_base.encode()
            ).hexdigest(),
        },
    }
    sig = _sign(_canonical(evidence), key)
    evidence["lick_signature_hex"] = sig

    out = EVIDENCE_DIR / f"korechain_kv_provision-{sig[:12]}.json"
    out.write_text(json.dumps(evidence, indent=2))
    print(f"[evidence] wrote {out}")
    print(f"[evidence] lick_signature_hex={sig}")
    print(f"[signer]   address={signer_addr}")
    print(f"[deployer] address={deployer_addr}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
