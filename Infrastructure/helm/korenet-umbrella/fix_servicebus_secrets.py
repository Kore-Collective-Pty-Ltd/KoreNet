#!/usr/bin/env python3
"""
Bulk-injects AZURE_SERVICEBUS_CONNECTION_STRING, JWT__SecretKey, and LICK__HmacKey
into all KoreNet Helm chart values.yaml files that are missing them.

Run from:  Infrastructure/helm/KoreNet-umbrella/
Usage:     python fix_servicebus_secrets.py [--dry-run]
"""

import os
import re
import sys

CHARTS_DIR = os.path.join(os.path.dirname(__file__), "charts")
DRY_RUN = "--dry-run" in sys.argv

# Each entry: (env_var_name, secret_name, secret_key)
REQUIRED_SECRETS = [
    ("AZURE_SERVICEBUS_CONNECTION_STRING", "korenet-secrets", "azure-servicebus-connection-string"),
    ("JWT__SecretKey",                     "korenet-secrets", "jwt-secret"),
    ("LICK__HmacKey",                      "korenet-secrets", "UNIVERSAL_LICK_HMAC_KEY"),
]

def make_entry(name, secret_name, secret_key):
    return (
        f"  - name: {name}\n"
        f"    valueFrom:\n"
        f"      secretKeyRef:\n"
        f"        name: {secret_name}\n"
        f"        key: {secret_key}\n"
    )

def find_env_section_end(lines):
    """
    Returns the index (0-based) of the first line AFTER the env: section.
    The env: section is a root-level key whose items are 2-space indented.
    It ends when we hit the next root-level key (non-blank, not starting with space).
    Returns None if no env: section found.
    """
    in_env = False
    env_end = None
    for i, line in enumerate(lines):
        stripped = line.rstrip()
        if re.match(r'^env:', stripped):
            in_env = True
            continue
        if in_env:
            # Next root-level key (not blank, not indented, not a comment continuation)
            if stripped and not stripped[0].isspace() and not stripped.startswith('#'):
                env_end = i
                break
    if in_env and env_end is None:
        env_end = len(lines)  # env is last section
    return env_end

def inject_secrets_into_file(filepath):
    """
    Injects missing secret env vars into a values.yaml file.
    Returns a list of var names that were injected, or [] if no changes needed.
    """
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # Only process .NET service charts (have ASPNETCORE_ENVIRONMENT)
    if "ASPNETCORE_ENVIRONMENT" not in content:
        return []

    # Check which secrets are missing
    missing = [
        (name, sname, skey)
        for name, sname, skey in REQUIRED_SECRETS
        if name not in content
    ]
    if not missing:
        return []

    lines = content.splitlines(keepends=True)
    env_end = find_env_section_end(lines)
    if env_end is None:
        return ["NO_ENV_SECTION"]

    # Build insertion block (entries to add)
    insert_block = "".join(make_entry(n, sn, sk) for n, sn, sk in missing)

    # Insert just before the line at env_end
    # Ensure there's a blank line before the next top-level key if needed
    new_lines = lines[:env_end] + [insert_block] + lines[env_end:]
    new_content = "".join(new_lines)

    if not DRY_RUN:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(new_content)

    return [name for name, _, _ in missing]


def main():
    stats = {"fixed": 0, "skipped": 0, "no_env": 0, "errors": 0}
    no_env_charts = []
    fixed_charts = []

    for root, dirs, files in os.walk(CHARTS_DIR):
        if "values.yaml" in files:
            fpath = os.path.join(root, "values.yaml")
            chart_name = os.path.relpath(root, CHARTS_DIR)
            try:
                injected = inject_secrets_into_file(fpath)
                if injected == ["NO_ENV_SECTION"]:
                    stats["no_env"] += 1
                    no_env_charts.append(chart_name)
                elif injected:
                    stats["fixed"] += 1
                    fixed_charts.append((chart_name, injected))
                else:
                    stats["skipped"] += 1
            except Exception as e:
                stats["errors"] += 1
                print(f"  ERROR {chart_name}: {e}")

    print(f"\n{'[DRY-RUN] ' if DRY_RUN else ''}Results:")
    print(f"  Fixed  : {stats['fixed']} charts")
    print(f"  Skipped: {stats['skipped']} (already ok or not .NET)")
    print(f"  No env : {stats['no_env']} (need deployment.yaml fix too)")
    print(f"  Errors : {stats['errors']}")

    if no_env_charts:
        print(f"\nCharts with NO env: section in values.yaml (need deployment.yaml update):")
        for c in no_env_charts:
            print(f"  - {c}")

    if DRY_RUN and fixed_charts:
        print(f"\nWould inject into:")
        for chart, names in sorted(fixed_charts):
            print(f"  {chart}: {', '.join(names)}")

if __name__ == "__main__":
    main()
