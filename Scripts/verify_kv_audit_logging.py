#!/usr/bin/env python3
"""
verify_kv_audit_logging.py — Omega gap G-P0-012 verification (READ-ONLY).

Enumerates every Azure Key Vault and Managed HSM in the current subscription
and reports any that lack an enabled `AuditEvent` diagnostic log setting
streaming to Log Analytics.

Exit codes:
    0 — every vault/HSM has an AuditEvent-enabled diagnostic setting.
    1 — one or more vaults/HSMs are missing coverage (gap list printed).
    2 — tooling/subscription error (az CLI missing, not logged in, etc.).

Requires: Azure CLI (`az`) logged in with Reader on the subscription.

Usage:
    python Scripts/verify_kv_audit_logging.py [--expected-workspace korenet-kv]
"""

import argparse
import json
import os
import shutil
import subprocess
import sys

DIAGNOSTIC_SETTINGS_API = "2021-05-01-preview"


def resolve_az():
    """Locate the Azure CLI executable across bash shims and Windows installs."""
    for candidate in ("az", "az.cmd"):
        path = shutil.which(candidate)
        if path:
            return path
    for candidate in (
        r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd",
        r"C:\Program Files (x86)\Microsoft SDKs\Azure\CLI2\Wbin\az.cmd",
    ):
        if os.path.exists(candidate):
            return candidate
    return "az"  # let subprocess raise FileNotFoundError for a clean error


AZ = resolve_az()


def az_json(args):
    """Run an `az ... -o json` command and return parsed JSON."""
    proc = subprocess.run(
        [AZ] + args + ["-o", "json"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"az {' '.join(args)} failed: {proc.stderr.strip()[:400]}")
    return json.loads(proc.stdout)


def az_rest_json(method, url):
    proc = subprocess.run(
        [AZ, "rest", "--method", method, "--url", url],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"az rest {method} {url} failed: {proc.stderr.strip()[:400]}")
    return json.loads(proc.stdout)


def parse_resource_id(rid):
    """Return (resource_group, name, kind) from a full ARM resource ID."""
    parts = rid.lower().split("/")
    # ['', 'subscriptions', <sub>, 'resourcegroups', <rg>, 'providers', <ns>, <type...>, <name>]
    rg = parts[4]
    name = parts[-1]
    kind = "managedHSMs" if "managedhsms" in rid.lower() else "vaults"
    return rg, name, kind


def diagnostic_settings_for(rid):
    """Return list of diagnostic settings on a resource via ARM REST."""
    base = rid.lower()
    url = f"https://management.azure.com{base}/providers/microsoft.insights/diagnosticSettings?api-version={DIAGNOSTIC_SETTINGS_API}"
    payload = az_rest_json("get", url)
    return payload.get("value", [])


def has_audit_event(settings):
    """True if any diagnostic setting has an enabled AuditEvent log."""
    for s in settings:
        for log in s.get("properties", {}).get("logs", []):
            if log.get("category") == "AuditEvent" and log.get("enabled"):
                return True
    return False


def workspace_of(settings):
    for s in settings:
        ws = s.get("properties", {}).get("workspaceId")
        if ws:
            return ws.rsplit("/", 1)[-1]
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--expected-workspace",
        default="korenet-kv",
        help="Log Analytics workspace name expected as the AuditEvent target "
        "(default: korenet-kv). Pass '' to skip the workspace-name check.",
    )
    args = parser.parse_args()

    try:
        az_json(["account", "show"])
    except (RuntimeError, json.JSONDecodeError, FileNotFoundError) as exc:
        print(f"ERROR: cannot reach Azure CLI / not logged in: {exc}", file=sys.stderr)
        return 2

    try:
        vaults = az_json(["keyvault", "list"])
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    resources = [v for v in vaults]  # keyvault list returns vaults + managedHSMs
    gaps = []
    checked = 0

    for v in resources:
        rid = v["id"]
        rg, name, kind = parse_resource_id(rid)
        try:
            settings = diagnostic_settings_for(rid)
        except RuntimeError as exc:
            gaps.append((name, kind, f"QUERY-FAILED: {exc}"))
            continue
        checked += 1
        if not has_audit_event(settings):
            gaps.append((name, kind, "no AuditEvent-enabled diagnostic setting"))
            continue
        if args.expected_workspace:
            ws = workspace_of(settings)
            if ws and ws.lower() != args.expected_workspace.lower():
                gaps.append(
                    (name, kind, f"AuditEvent targets workspace '{ws}', "
                                 f"expected '{args.expected_workspace}'")
                )

    print(f"Checked {checked} Key Vault / Managed HSM resources.")
    if not gaps:
        print("PASS: every vault/HSM has an enabled AuditEvent diagnostic setting"
              + (f" targeting '{args.expected_workspace}'." if args.expected_workspace else "."))
        return 0

    print(f"FAIL: {len(gaps)} gap(s):")
    for name, kind, reason in gaps:
        print(f"  - {name} ({kind}): {reason}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
