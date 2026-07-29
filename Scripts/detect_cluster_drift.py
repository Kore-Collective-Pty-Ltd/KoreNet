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


<<<<<<< HEAD
def load_manifest_docs(paths: list[Path], default_ns: str) -> dict[tuple[str, str, str], dict]:
    """Index every document in the given manifests by (kind, namespace, name)."""
    indexed: dict[tuple[str, str, str], dict] = {}
    for path in paths:
        if not path.is_file():
            print(f"  WARN manifest not found: {path}", file=sys.stderr)
            continue
        raw = path.read_bytes()
=======
def tracked_manifests(glob: str) -> list[Path]:
    """Git-tracked manifests only.

    Untracked scratch files in deploy/k8s are not a source of truth, and treating
    them as declared state produces drift findings for things git never promised.
    """
    result = subprocess.run(
        ["git", "ls-files", "--", glob], capture_output=True
    )
    if result.returncode != 0:
        print("  WARN git ls-files failed; falling back to filesystem glob", file=sys.stderr)
        return sorted(Path().glob(glob))
    listed = result.stdout.decode("utf-8", "replace").splitlines()
    return [Path(p) for p in listed if p.strip()]


def read_committed(path: Path) -> bytes | None:
    """Committed content of a tracked path.

    Read from git, not disk: this repo uses sparse-checkout, so ~90k tracked files
    are absent from the working tree. Reading the filesystem skipped 123 of 134
    manifests and still reported a clean scan.
    """
    result = subprocess.run(
        ["git", "show", f"HEAD:{path.as_posix()}"], capture_output=True
    )
    if result.returncode != 0:
        return None
    return result.stdout


def load_manifest_docs(paths: list[Path], default_ns: str) -> dict[tuple[str, str, str], dict]:
    """Index every document in the given manifests by (kind, namespace, name)."""
    indexed: dict[tuple[str, str, str], dict] = {}
    unreadable = 0
    for path in paths:
        raw = read_committed(path)
        if raw is None:
            unreadable += 1
            print(f"  WARN not readable from HEAD: {path}", file=sys.stderr)
            continue
>>>>>>> origin/main
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            # Not fatal, but flag it: a mis-encoded manifest is itself a defect.
            print(f"  WARN not valid UTF-8, decoded lossily: {path}", file=sys.stderr)
            text = raw.decode("utf-8", "replace")
        try:
            docs = list(yaml.safe_load_all(text))
        except yaml.YAMLError as exc:
            print(f"  WARN unparseable YAML, skipped: {path} ({str(exc)[:80]})", file=sys.stderr)
            continue
        for doc in docs:
            if not isinstance(doc, dict) or "kind" not in doc:
                continue
            meta = doc.get("metadata") or {}
            name = meta.get("name")
            if name:
                indexed[(doc["kind"], meta.get("namespace") or default_ns, name)] = doc
<<<<<<< HEAD
=======
    if unreadable:
        print(f"  WARN {unreadable} tracked manifest(s) unreadable from HEAD", file=sys.stderr)
>>>>>>> origin/main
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
    return {(i["metadata"]["namespace"], i["metadata"]["name"]): i for i in payload.get("items", [])}


def compare_ingresses(desired: dict, live: dict[tuple[str, str], dict]) -> list[dict]:
    findings = []
    for (kind, namespace, name), doc in sorted(desired.items()):
        if kind != "Ingress":
            continue
        ref = f"{namespace}/{name}"
        want = (doc.get("metadata") or {}).get("annotations") or {}
        actual = live.get((namespace, name))
        if actual is None:
            findings.append({"resource": ref, "issue": "MISSING_IN_CLUSTER", "detail": ""})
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
    return findings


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

<<<<<<< HEAD
    paths = [Path(p) for p in args.manifest] if args.manifest else sorted(Path().glob(DEFAULT_MANIFEST_GLOB))
=======
    paths = [Path(p) for p in args.manifest] if args.manifest else tracked_manifests(DEFAULT_MANIFEST_GLOB)
>>>>>>> origin/main
    desired = load_manifest_docs(paths, args.namespace)
    if not desired:
        print("no manifest documents loaded", file=sys.stderr)
        return 2

    try:
        live = fetch_live("ingress")
    except RuntimeError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 2

    findings = compare_ingresses(desired, live)
    declared = sum(1 for k in desired if k[0] == "Ingress")

    if args.json:
        print(json.dumps({"namespace": args.namespace, "checked": declared, "findings": findings}, indent=2))
    else:
        print(f"  default ns  : {args.namespace} (used only when a manifest omits one)")
<<<<<<< HEAD
        print(f"  manifests   : {len(paths)} file(s) scanned")
=======
        print(f"  manifests   : {len(paths)} tracked file(s) scanned")
>>>>>>> origin/main
        print(f"  ingresses   : {declared} declared in git")
        print(f"  drift found : {len(findings)}")
        for f in findings:
            print(f"    {f['issue']:<20} {f['resource']:<44} {f['detail']}")
        if not findings:
            print("  OK - live cluster matches committed manifests")

    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
