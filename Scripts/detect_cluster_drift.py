"""Detect drift between committed Kubernetes manifests and the live cluster.

Exists because the mcp-graph "cancelled tool call" incident (PR #6055) was caused
by ingress session-affinity annotations that were correct in git but missing from
the live cluster. Manifests were never wrong; the cluster silently diverged.

Read-only. Never mutates the cluster. Exits non-zero on drift so CI can gate.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import yaml

# Annotations whose absence reintroduces the lost-session bug.
CRITICAL_INGRESS_ANNOTATIONS = (
    "nginx.ingress.kubernetes.io/affinity",
    "nginx.ingress.kubernetes.io/affinity-mode",
    "nginx.ingress.kubernetes.io/session-cookie-name",
)

# Every manifest under deploy/k8s -- MCP resources are split across ~13 files, so
# reading only mcp-ingresses.yaml silently checks 18 of 70 ingresses.
DEFAULT_MANIFEST_GLOB = "deploy/k8s/*.yaml"

# Ingresses carrying this annotation value are declared ahead of their gated
# tenant/edge onboarding runbook (e.g. RB-LLOYDS-TENANT-DEPLOY-001). They are
# reported as pending, not drifted. If a pending ingress exists live, its
# critical annotations are still verified -- the marker only suppresses the
# MISSING_IN_CLUSTER finding.
DEPLOY_STATE_ANNOTATION = "korenet.cloud/deploy-state"
PENDING_ONBOARDING = "pending-onboarding"


def load_manifest_docs(
    paths: list[Path], default_ns: str
) -> dict[tuple[str, str, str], dict]:
    """Index every document in the given manifests by (kind, namespace, name)."""
    indexed: dict[tuple[str, str, str], dict] = {}
    for path in paths:
        if not path.is_file():
            print(f"  WARN manifest not found: {path}", file=sys.stderr)
            continue
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            # Not fatal, but flag it: a mis-encoded manifest is itself a defect.
            print(f"  WARN not valid UTF-8, decoded lossily: {path}", file=sys.stderr)
            text = raw.decode("utf-8", "replace")
        try:
            docs = list(yaml.safe_load_all(text))
        except yaml.YAMLError as exc:
            print(
                f"  WARN unparseable YAML, skipped: {path} ({str(exc)[:80]})",
                file=sys.stderr,
            )
            continue
        for doc in docs:
            if not isinstance(doc, dict) or "kind" not in doc:
                continue
            meta = doc.get("metadata") or {}
            name = meta.get("name")
            if name:
                indexed[(doc["kind"], meta.get("namespace") or default_ns, name)] = doc
    return indexed


def fetch_live(kind: str) -> dict[tuple[str, str], dict]:
    """Return live objects of one kind across all namespaces, keyed by (namespace, name)."""
    result = subprocess.run(
        ["kubectl", "get", kind, "-A", "-o", "json", "--request-timeout=60s"],
        capture_output=True,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"kubectl get {kind} failed: {result.stderr.decode('utf-8', 'replace').strip()[:200]}"
        )
    payload = json.loads(result.stdout.decode("utf-8", "replace"))
    return {
        (i["metadata"]["namespace"], i["metadata"]["name"]): i
        for i in payload.get("items", [])
    }


def compare_ingresses(
    desired: dict, live: dict[tuple[str, str], dict]
) -> tuple[list[dict], list[str]]:
    findings = []
    pending = []
    for (kind, namespace, name), doc in sorted(desired.items()):
        if kind != "Ingress":
            continue
        ref = f"{namespace}/{name}"
        want = (doc.get("metadata") or {}).get("annotations") or {}
        actual = live.get((namespace, name))
        if actual is None:
            if want.get(DEPLOY_STATE_ANNOTATION) == PENDING_ONBOARDING:
                pending.append(ref)
            else:
                findings.append(
                    {"resource": ref, "issue": "MISSING_IN_CLUSTER", "detail": ""}
                )
            continue
        have = (actual["metadata"].get("annotations")) or {}
        for key in CRITICAL_INGRESS_ANNOTATIONS:
            if key not in want:
                continue
            if key not in have:
                findings.append(
                    {"resource": ref, "issue": "ANNOTATION_MISSING", "detail": key}
                )
            elif have[key] != want[key]:
                findings.append(
                    {
                        "resource": ref,
                        "issue": "ANNOTATION_MISMATCH",
                        "detail": f"{key.split('/')[-1]}: git={want[key]!r} live={have[key]!r}",
                    }
                )
    return findings, pending


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--namespace",
        default="korenet-copilot",
        help="namespace assumed for manifests that do not declare one",
    )
    parser.add_argument("--manifest", action="append", default=None)
    parser.add_argument("--json", action="store_true", help="emit findings as JSON")
    args = parser.parse_args()

    paths = (
        [Path(p) for p in args.manifest]
        if args.manifest
        else sorted(Path().glob(DEFAULT_MANIFEST_GLOB))
    )
    desired = load_manifest_docs(paths, args.namespace)
    if not desired:
        print("no manifest documents loaded", file=sys.stderr)
        return 2

    try:
        live = fetch_live("ingress")
    except RuntimeError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2

    findings, pending = compare_ingresses(desired, live)
    declared = sum(1 for k in desired if k[0] == "Ingress")

    if args.json:
        print(
            json.dumps(
                {
                    "namespace": args.namespace,
                    "checked": declared,
                    "pending_onboarding": pending,
                    "findings": findings,
                },
                indent=2,
            )
        )
    else:
        print(f"  default ns  : {args.namespace} (used only when a manifest omits one)")
        print(f"  manifests   : {len(paths)} file(s) scanned")
        print(f"  ingresses   : {declared} declared in git")
        print(
            f"  pending     : {len(pending)} declared-ahead onboarding (awaiting gated runbook)"
        )
        for ref in pending:
            print(f"    PENDING_ONBOARDING    {ref}")
        print(f"  drift found : {len(findings)}")
        for f in findings:
            print(f"    {f['issue']:<20} {f['resource']:<44} {f['detail']}")
        if not findings:
            print("  OK - live cluster matches committed manifests")

    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
