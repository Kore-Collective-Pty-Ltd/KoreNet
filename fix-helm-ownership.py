#!/usr/bin/env python3
"""Patch all Helm ownership annotations in a namespace to point to a new release."""
import subprocess, json, sys

NAMESPACE = "korenet-umbrella"
CONTEXT = "akskoreneet-admin"
RELEASE_NAME = "korenet-umbrella"

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.stdout.strip(), r.stderr.strip(), r.returncode

# Get all namespaced resource types
out, err, rc = run(["kubectl", "api-resources", "--namespaced=true", "--verbs=list", "-o", "name"])
if rc != 0:
    print(f"ERROR getting api-resources: {err}", file=sys.stderr)
    sys.exit(1)

kinds = [l.strip() for l in out.splitlines() if l.strip()]
print(f"Found {len(kinds)} resource types to check")

total_patched = 0
total_skipped = 0

for kind in kinds:
    out, err, rc = run([
        "kubectl", "get", kind, "-n", NAMESPACE, "--context", CONTEXT,
        "-o", "json", "--ignore-not-found"
    ])
    if rc != 0 or not out:
        continue
    
    try:
        data = json.loads(out)
    except json.JSONDecodeError:
        continue
    
    items = data.get("items", [])
    for item in items:
        name = item.get("metadata", {}).get("name", "")
        annotations = item.get("metadata", {}).get("annotations", {}) or {}
        release_name = annotations.get("meta.helm.sh/release-name", "")
        
        if release_name != RELEASE_NAME:
            _, _, rc2 = run([
                "kubectl", "annotate", kind, name,
                "-n", NAMESPACE, "--context", CONTEXT,
                f"meta.helm.sh/release-name={RELEASE_NAME}",
                f"meta.helm.sh/release-namespace={NAMESPACE}",
                "--overwrite"
            ])
            if rc2 == 0:
                total_patched += 1
                print(f"  [PATCHED] {kind}/{name} (was: '{release_name}')")
            else:
                print(f"  [ERROR]   {kind}/{name}")
        else:
            total_skipped += 1

print(f"\nDone. Patched: {total_patched}, Already correct: {total_skipped}")
