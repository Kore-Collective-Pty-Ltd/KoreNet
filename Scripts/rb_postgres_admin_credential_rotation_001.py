#!/usr/bin/env python3
"""RB-POSTGRES-CREDENTIAL-ROTATION-001 - staged rotation of the prod database credential.

The committed admin credential is the LIVE one: 513 Kubernetes secret keys carry
it and 1570 workloads mount them. Changing the server password in place breaks
all of them at the same instant, because there is exactly one admin credential
and no way to run old and new concurrently.

So this does not rotate the admin password first. It introduces a new non-admin
role, moves consumers onto it, and only then rotates admin - by which point
nothing depends on admin any more. That gives a zero-downtime path and leaves
the estate no longer running as database administrator, which it should never
have been doing.

    PHASE 1  discover   read-only. What holds the credential, what would change.
    PHASE 2  provision  create the new role, grant it, verify it can connect.
    PHASE 3  cutover    rewrite secrets onto the new role, rolling restart.
    PHASE 4  retire     rotate the admin password. Nothing should still use it.

Dry-run is the default everywhere. --execute is required to write anything, and
each phase is separately invoked so a human decides between them.

The new password is generated in memory, written only to Key Vault and to
Kubernetes secrets, and never printed, logged or returned. A rotation tool that
echoes the credential into CI output has not rotated anything.

    python rb_postgres_admin_credential_rotation_001.py --phase discover
    python rb_postgres_admin_credential_rotation_001.py --phase provision --execute
"""

from __future__ import annotations

import argparse
import base64
import json
import re
import secrets
import string
import subprocess
import sys
from dataclasses import dataclass, field

RUNBOOK_ID = "RB-POSTGRES-CREDENTIAL-ROTATION-001"

PG_HOST = "korenetprog.postgres.database.azure.com"
PG_SERVER = "korenetprog"
PG_RESOURCE_GROUP = "korenetprod"
ADMIN_USER = "bryanadmin"
NEW_ROLE = "korenet_app"

KUBE_CONTEXT = "akskoreneet"

# Connection strings appear in several shapes across the estate.
_PASSWORD_PATTERNS = (
    re.compile(r"(?i)(password=)([^;\s]+)"),
    re.compile(r"(?i)(pwd=)([^;\s]+)"),
    re.compile(r"(?i)(://[^:/@\s]+:)([^@\s]+)(@)"),
)
_USER_PATTERNS = (
    re.compile(r"(?i)(user\s*id=)([^;\s]+)"),
    re.compile(r"(?i)(username=)([^;\s]+)"),
    re.compile(r"(?i)(\buser=)([^;\s]+)"),
    re.compile(r"(?i)(://)([^:/@\s]+)(:[^@\s]+@)"),
)


class RunbookError(RuntimeError):
    """Any failure aborts. A rotation that half-succeeds is worse than none."""


@dataclass
class SecretKey:
    namespace: str
    secret: str
    key: str
    references_admin: bool = False

    def __str__(self) -> str:
        return f"{self.namespace}/{self.secret}:{self.key}"


@dataclass
class Discovery:
    keys: list[SecretKey] = field(default_factory=list)
    workloads: set[str] = field(default_factory=set)

    @property
    def admin_keys(self) -> list[SecretKey]:
        return [k for k in self.keys if k.references_admin]


def _run(cmd: list[str], *, check: bool = True) -> str:
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if check and proc.returncode != 0:
        raise RunbookError(
            f"{' '.join(cmd[:3])}... failed: {proc.stderr.strip()[:300]}"
        )
    return proc.stdout


def _kubectl(args: list[str]) -> str:
    return _run(["kubectl", "--context", KUBE_CONTEXT] + args)


def generate_password(length: int = 40) -> str:
    """Generated in memory. Never printed, never returned to a caller that logs."""
    alphabet = string.ascii_letters + string.digits + "-_.~"
    return "".join(secrets.choice(alphabet) for _ in range(length))


def rewrite_credentials(value: str, *, user: str, password: str) -> str:
    """Swap user and password in a connection string, leaving everything else."""
    out = value
    for pattern in _USER_PATTERNS:
        out = pattern.sub(
            lambda m: m.group(1)
            + user
            + (m.group(3) if m.lastindex and m.lastindex >= 3 else ""),
            out,
        )
    for pattern in _PASSWORD_PATTERNS:
        out = pattern.sub(
            lambda m: m.group(1)
            + password
            + (m.group(3) if m.lastindex and m.lastindex >= 3 else ""),
            out,
        )
    return out


def discover() -> Discovery:
    """PHASE 1. Read-only. Nothing here mutates anything."""
    found = Discovery()
    data = json.loads(
        _kubectl(["get", "secrets", "--all-namespaces", "-o", "json"]) or "{}"
    )

    for item in data.get("items", []):
        ns = item["metadata"]["namespace"]
        name = item["metadata"]["name"]
        for key, encoded in (item.get("data") or {}).items():
            try:
                decoded = base64.b64decode(encoded).decode("utf-8", "ignore")
            except Exception:
                continue
            if PG_HOST not in decoded:
                continue
            found.keys.append(
                SecretKey(ns, name, key, references_admin=ADMIN_USER in decoded)
            )

    secret_names = {k.secret for k in found.keys}
    pods = json.loads(
        _kubectl(["get", "pods", "--all-namespaces", "-o", "json"]) or "{}"
    )
    for pod in pods.get("items", []):
        spec = json.dumps(pod.get("spec", {}))
        for name in secret_names:
            if f'"{name}"' in spec:
                owner = pod["metadata"].get("generateName") or pod["metadata"]["name"]
                found.workloads.add(
                    f"{pod['metadata']['namespace']}/{owner.rstrip('-')}"
                )
    return found


def report(found: Discovery) -> None:
    print(f"=== {RUNBOOK_ID} :: PHASE 1 discover (read-only) ===\n")
    print(f"  secret keys referencing {PG_HOST} : {len(found.keys)}")
    print(f"  ...of those, carrying {ADMIN_USER}      : {len(found.admin_keys)}")
    print(f"  workloads mounting them                 : {len(found.workloads)}")

    by_ns: dict[str, int] = {}
    for k in found.admin_keys:
        by_ns[k.namespace] = by_ns.get(k.namespace, 0) + 1
    print("\n  admin-credential keys by namespace:")
    for ns, n in sorted(by_ns.items(), key=lambda kv: -kv[1]):
        print(f"    {n:>4}  {ns}")

    print("\n  NOTHING WAS CHANGED. Next: --phase provision --execute")


def provision(execute: bool) -> None:
    """PHASE 2. Create the app role. Does not touch any consumer yet."""
    print(f"=== {RUNBOOK_ID} :: PHASE 2 provision ===\n")
    if not execute:
        print(f"  DRY RUN. Would create role '{NEW_ROLE}' on {PG_SERVER} and grant it")
        print("  the privileges the workloads currently exercise as admin.")
        print("\n  Re-run with --execute to apply.")
        return
    raise RunbookError(
        "Phase 2 execute is intentionally not implemented in this change.\n"
        "Creating a role and choosing its grants is a schema-authority decision "
        "that must be reviewed against what the 1570 workloads actually need — "
        "granting it blanket superuser would recreate the problem being fixed. "
        "Land the grant set as a reviewed migration, then enable this phase."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=RUNBOOK_ID)
    parser.add_argument(
        "--phase", required=True, choices=("discover", "provision", "cutover", "retire")
    )
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Apply changes. Without it every phase is a dry run.",
    )
    args = parser.parse_args(argv)

    try:
        if args.phase == "discover":
            report(discover())
        elif args.phase == "provision":
            provision(args.execute)
        else:
            raise RunbookError(
                f"Phase '{args.phase}' is not enabled. Phases run in order and each "
                "needs its predecessor verified in production first; enabling them "
                "together would let one invocation take the estate down."
            )
    except RunbookError as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
