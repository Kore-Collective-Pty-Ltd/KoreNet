#!/usr/bin/env python3
"""
Patch Kubernetes (and optionally Key Vault) PostgreSQL secrets to korenetprog.

Rewrites legacy hosts (pgbouncer, postgres-primary, edge PG, private IPs) and
normalizes all PG connection keys to ADO.NET format:
  Host=korenetprog.postgres.database.azure.com;...

Usage:
  python Scripts/infra/patch_pg_secrets_korenetprog.py              # dry-run
  python Scripts/infra/patch_pg_secrets_korenetprog.py --apply
  python Scripts/infra/patch_pg_secrets_korenetprog.py --apply --update-keyvault
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    KORENET_PROG_HOST,
    format_ado_pg_connection_string,
    parse_pg_connect_kwargs,
)

KUBECTL = ["kubectl"]
AZ = ["cmd", "/c", "az"]
KV_VAULT = "koreconfigsa"
KV_CANONICAL = "pg-connection-string"

PG_KEY_RE = re.compile(
    r"(pg|postgres|fabric|database|crm|ledger|persistence|onboarding|genesis|sentinel|sovereign|sql)",
    re.I,
)

SECRET_TARGETS: list[tuple[str, str]] = [
    ("default", "korenet-secrets"),
    ("default", "gfo36-pappas-exec-env"),
    ("default", "korenet-postgres-env"),
    ("default", "korenet-connections"),
    ("korenet-umbrella", "korenet-secrets"),
    ("kip-system", "korenet-secrets"),
]

KV_PG_SECRETS = (
    "pg-connection-string",
    "FabricDb-ConnectionString",
    "PaymentsSA-PostgresConnection",
)


def _is_pg_value(key: str, value: str) -> bool:
    if not value or len(value) < 20:
        return False
    kl = key.lower()
    if not PG_KEY_RE.search(kl):
        return False
    low = value.lower()
    return (
        "host=" in low
        or "server=" in low
        or low.startswith("postgresql://")
        or low.startswith("postgres://")
        or KORENET_PROG_HOST in low
        or "postgres.database.azure.com" in low
        or any(
            m in low
            for m in (
                "pgbouncer",
                "postgres-primary",
                "korenet-onboarding-pg",
                "pg-korenet-edge",
            )
        )
    )


def _patch_value(raw: str) -> str:
    kwargs = parse_pg_connect_kwargs(raw)
    db = kwargs.get("dbname")
    return format_ado_pg_connection_string(raw, database=db)


def _get_secret(ns: str, name: str) -> dict[str, str] | None:
    proc = subprocess.run(
        KUBECTL + ["get", "secret", name, "-n", ns, "-o", "json"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return None
    data = json.loads(proc.stdout).get("data") or {}
    return {k: base64.b64decode(v).decode("utf-8") for k, v in data.items()}


def _patch_secret(ns: str, name: str, apply: bool) -> tuple[int, int]:
    decoded = _get_secret(ns, name)
    if decoded is None:
        print(f"SKIP missing {ns}/{name}")
        return 0, 0

    changes: dict[str, str] = {}
    for key, raw in decoded.items():
        if not _is_pg_value(key, raw):
            continue
        patched = _patch_value(raw)
        if patched != raw:
            changes[key] = patched

    if not changes:
        print(f"OK   {ns}/{name} (already korenetprog / no PG key changes)")
        return 0, len(decoded)

    print(f"PATCH {ns}/{name}: {len(changes)} key(s)")
    for key in sorted(changes):
        before = parse_pg_connect_kwargs(decoded[key])
        after = parse_pg_connect_kwargs(changes[key])
        print(
            f"  {key}: host {before.get('host')!r} -> {after.get('host')!r} "
            f"db {before.get('dbname')!r}"
        )

    if not apply:
        return len(changes), len(decoded)

    patch_body = {
        "data": {k: base64.b64encode(v.encode()).decode() for k, v in changes.items()}
    }
    proc = subprocess.run(
        KUBECTL
        + [
            "patch",
            "secret",
            name,
            "-n",
            ns,
            "--type",
            "merge",
            "-p",
            json.dumps(patch_body),
        ],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        print(proc.stderr or proc.stdout, file=sys.stderr)
        raise SystemExit(proc.returncode)
    print(f"  applied merge patch to {ns}/{name}")
    return len(changes), len(decoded)


def _kv_get(name: str) -> str:
    proc = subprocess.run(
        AZ
        + [
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            KV_VAULT,
            "--name",
            name,
            "--query",
            "value",
            "-o",
            "tsv",
        ],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return ""
    return proc.stdout.strip()


def _patch_keyvault(apply: bool) -> None:
    for name in KV_PG_SECRETS:
        raw = _kv_get(name)
        if not raw:
            print(f"SKIP KV {name} (missing)")
            continue
        patched = _patch_value(raw)
        if patched == raw:
            print(f"OK   KV {name}")
            continue
        print(f"PATCH KV {name}")
        if not apply:
            continue
        proc = subprocess.run(
            AZ
            + [
                "keyvault",
                "secret",
                "set",
                "--vault-name",
                KV_VAULT,
                "--name",
                name,
                "--value",
                patched,
            ],
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            print(proc.stderr or proc.stdout, file=sys.stderr)
            raise SystemExit(proc.returncode)
        print(f"  updated KV {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply patches (default is dry-run)",
    )
    parser.add_argument(
        "--update-keyvault",
        action="store_true",
        help="Also normalize pg-connection-string* in koreconfigsa",
    )
    args = parser.parse_args()

    total_changes = 0
    for ns, name in SECRET_TARGETS:
        n, _ = _patch_secret(ns, name, apply=args.apply)
        total_changes += n

    if args.update_keyvault:
        _patch_keyvault(apply=args.apply)

    mode = "APPLIED" if args.apply else "DRY-RUN"
    print(f"\n{mode}: {total_changes} secret key(s) would change" if not args.apply else f"\n{mode}: {total_changes} secret key(s) changed")
    if not args.apply and total_changes:
        print("Re-run with --apply to patch cluster secrets.")


if __name__ == "__main__":
    main()
