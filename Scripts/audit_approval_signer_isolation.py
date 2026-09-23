#!/usr/bin/env python3
"""Audit who can sign KoreNet runbook approval envelopes.

An approval envelope is only meaningful if exactly one identity can produce it.
Azure Key Vault RBAC has no deny, so a vault-wide data-plane role silently grants
`keys/sign/action` on EVERY key in the vault -- including the per-person approval
keys. This audit reports any principal that can sign an approval key other than
the authority that key represents.

Read-only. It never signs, never mutates RBAC, and never reads secret material:
role assignments and key metadata are not secrets.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from fnmatch import fnmatchcase
from typing import Any, Iterable, Sequence

SIGN_ACTION = "Microsoft.KeyVault/vaults/keys/sign/action"


class AuditError(RuntimeError):
    """Audit could not be completed. Never used to report a policy finding."""


def action_permits(
    data_actions: Iterable[str],
    not_data_actions: Iterable[str],
    action: str = SIGN_ACTION,
) -> bool:
    """Azure wildcards span '/', so 'Microsoft.KeyVault/vaults/*' covers sign."""
    if not any(fnmatchcase(action, pattern) for pattern in data_actions):
        return False
    return not any(fnmatchcase(action, pattern) for pattern in not_data_actions)


def scope_covers(assignment_scope: str, key_scope: str) -> bool:
    assignment = assignment_scope.rstrip("/").lower()
    key = key_scope.rstrip("/").lower()
    return key == assignment or key.startswith(f"{assignment}/")


def classify_key(
    key_scope: str,
    expected_principal_id: str,
    assignments: Sequence[dict[str, Any]],
    sign_capable_roles: frozenset[str],
) -> dict[str, Any]:
    """Split principals that can sign this key into authorized vs unauthorized.

    Authorized means scoped to THIS key AND held by the authority the key
    represents. A vault-wide grant is never authorized, even for that authority:
    it also confers signing over every other authority's key.
    """
    authorized: list[dict[str, str]] = []
    unauthorized: list[dict[str, str]] = []
    for assignment in assignments:
        role = str(assignment.get("roleDefinitionName", ""))
        if role not in sign_capable_roles:
            continue
        scope = str(assignment.get("scope", ""))
        if not scope_covers(scope, key_scope):
            continue
        principal_id = str(assignment.get("principalId", ""))
        record = {
            "role": role,
            "principalId": principal_id,
            "principalName": str(assignment.get("principalName", "")) or "(unresolved)",
            "principalType": str(assignment.get("principalType", "")),
            "scope": scope,
            "scopeLevel": (
                "KEY"
                if scope.rstrip("/").lower() == key_scope.rstrip("/").lower()
                else "INHERITED"
            ),
        }
        key_scoped = record["scopeLevel"] == "KEY"
        if key_scoped and principal_id.lower() == expected_principal_id.lower():
            authorized.append(record)
        else:
            unauthorized.append(record)
    return {
        "keyScope": key_scope,
        "expectedPrincipalId": expected_principal_id,
        "authorized": authorized,
        "unauthorized": unauthorized,
        "isolated": not unauthorized and bool(authorized),
    }


def _az_executable() -> str:
    # On Windows the CLI is az.cmd; shell=False cannot resolve it from PATH alone.
    for candidate in ("az", "az.cmd", "az.exe"):
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
    raise AuditError("Azure CLI (az) was not found on PATH")


def _az(args: Sequence[str]) -> Any:
    completed = subprocess.run(
        [_az_executable(), *args, "-o", "json"],
        capture_output=True,
        text=True,
        shell=False,
    )
    if completed.returncode != 0:
        raise AuditError(
            f"az {' '.join(args)} failed: {completed.stderr.strip()[:300]}"
        )
    return json.loads(completed.stdout or "null")


def discover_sign_capable_roles(candidates: Sequence[str]) -> frozenset[str]:
    capable: set[str] = set()
    for name in candidates:
        definitions = _az(["role", "definition", "list", "--name", name])
        if not definitions:
            raise AuditError(f"Role definition not found: {name}")
        for permission in definitions[0].get("permissions", []):
            if action_permits(
                permission.get("dataActions", []), permission.get("notDataActions", [])
            ):
                capable.add(name)
    return frozenset(capable)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--vault-id",
        required=True,
        help="Full ARM id of the vault holding approval keys",
    )
    parser.add_argument(
        "--key",
        action="append",
        required=True,
        metavar="KEYNAME=PRINCIPALID",
        help="Approval key and the object id of the sole authority permitted to sign it",
    )
    parser.add_argument("--json", action="store_true", help="Emit the finding as JSON")
    args = parser.parse_args(argv)

    bindings: dict[str, str] = {}
    for item in args.key:
        name, _, principal = item.partition("=")
        if not name or not principal:
            raise AuditError(f"--key must be KEYNAME=PRINCIPALID, got: {item}")
        bindings[name] = principal

    roles = discover_sign_capable_roles(
        ["Key Vault Administrator", "Key Vault Crypto Officer", "Key Vault Crypto User"]
    )
    assignments = _az(
        ["role", "assignment", "list", "--scope", args.vault_id, "--include-inherited"]
    )

    results = [
        classify_key(f"{args.vault_id}/keys/{name}", principal, assignments, roles)
        for name, principal in bindings.items()
    ]
    report = {
        "vaultId": args.vault_id,
        "signCapableRoles": sorted(roles),
        "keys": results,
    }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"sign-capable roles: {', '.join(sorted(roles))}")
        for result in results:
            name = result["keyScope"].rsplit("/", 1)[-1]
            print(f"\n{name}: {'ISOLATED' if result['isolated'] else 'NOT ISOLATED'}")
            if not result["authorized"]:
                print("  no key-scoped grant for the designated authority")
            for record in result["unauthorized"]:
                print(
                    f"  CAN FORGE  {record['role']:<26} {record['principalName']:<42}"
                    f" [{record['scopeLevel']}]"
                )

    return 0 if all(result["isolated"] for result in results) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AuditError as error:
        print(f"[audit-approval-signer-isolation] {error}", file=sys.stderr)
        sys.exit(2)
