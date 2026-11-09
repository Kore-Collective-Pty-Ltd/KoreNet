#!/usr/bin/env python3
"""Find and (optionally) strip plaintext ``last-applied-configuration`` copies from Secrets.

``kubectl apply`` stores the full applied manifest - including Secret ``data`` and
``stringData`` - in the ``kubectl.kubernetes.io/last-applied-configuration``
annotation, readable by anyone allowed to read Secret metadata. Removing the
annotation leaves ``data`` untouched; the exposed values still need rotation.

Dry-run by default (names only, never values). ``--execute`` requires explicit
``--namespace`` selection and verifies that each Secret's data digest is
unchanged after the edit.

Usage:
  python Scripts/secret_last_applied_sweep.py                     # inventory
  python Scripts/secret_last_applied_sweep.py --namespace default --execute
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys

ANNOTATION = "kubectl.kubernetes.io/last-applied-configuration"
PROTECTED_NAMESPACES = {"kube-system", "kube-public", "kube-node-lease"}


def _kubectl(*args: str) -> str:
    return subprocess.run(["kubectl", *args], capture_output=True, text=True, check=True).stdout


def exposes_values(secret: dict) -> bool:
    raw = (secret.get("metadata", {}).get("annotations") or {}).get(ANNOTATION)
    if not raw:
        return False
    try:
        body = json.loads(raw)
    except ValueError:
        return True  # unparseable: treat as exposure, never assume safe
    return bool(body.get("data") or body.get("stringData"))


def data_digest(secret: dict) -> str:
    return hashlib.sha256(json.dumps(secret.get("data") or {}, sort_keys=True).encode()).hexdigest()


def inventory(secrets: list[dict]) -> list[dict]:
    rows = []
    for secret in secrets:
        if not exposes_values(secret):
            continue
        meta = secret["metadata"]
        rows.append({
            "namespace": meta["namespace"],
            "name": meta["name"],
            "type": secret.get("type"),
            "helmManaged": (meta.get("labels") or {}).get("app.kubernetes.io/managed-by") == "Helm",
            "argoTracked": "argocd.argoproj.io/tracking-id" in (meta.get("annotations") or {})
            or "app.kubernetes.io/instance" in (meta.get("labels") or {}),
            "protectedNamespace": meta["namespace"] in PROTECTED_NAMESPACES,
        })
    return sorted(rows, key=lambda row: (row["namespace"], row["name"]))


def strip(namespace: str, name: str) -> dict:
    before = json.loads(_kubectl("get", "secret", name, "-n", namespace, "-o", "json"))
    _kubectl("annotate", "secret", name, "-n", namespace, f"{ANNOTATION}-")
    after = json.loads(_kubectl("get", "secret", name, "-n", namespace, "-o", "json"))
    unchanged = data_digest(before) == data_digest(after)
    return {"namespace": namespace, "name": name, "dataUnchanged": unchanged,
            "annotationRemoved": not exposes_values(after) and ANNOTATION not in (after["metadata"].get("annotations") or {})}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--namespace", action="append", default=[])
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--include-argo-tracked", action="store_true")
    args = parser.parse_args(argv)
    if args.execute and not args.namespace:
        parser.error("--execute requires at least one explicit --namespace")
    if set(args.namespace) & PROTECTED_NAMESPACES:
        parser.error("system namespaces are excluded")
    found = inventory(json.loads(_kubectl("get", "secret", "-A", "-o", "json"))["items"])
    selected = [row for row in found if not args.namespace or row["namespace"] in args.namespace]
    report = {"mode": "execute" if args.execute else "dry-run", "exposed": len(found), "selected": len(selected), "secrets": selected}
    if args.execute:
        results = []
        for row in selected:
            if row["protectedNamespace"] or (row["argoTracked"] and not args.include_argo_tracked):
                results.append({**row, "skipped": True})
                continue
            results.append(strip(row["namespace"], row["name"]))
        report["results"] = results
        report["status"] = "PASS" if all(r.get("skipped") or (r["dataUnchanged"] and r["annotationRemoved"]) for r in results) else "FAIL"
    print(json.dumps(report, indent=1))
    return 0 if report.get("status", "PASS") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
