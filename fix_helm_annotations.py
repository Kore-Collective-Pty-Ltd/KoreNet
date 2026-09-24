#!/usr/bin/env python3
"""
Patch meta.helm.sh/release-name and meta.helm.sh/release-namespace
annotations on all resources in the korenet-umbrella namespace that
have the old value "korenet" (should be "korenet-umbrella").
"""
import subprocess
import json
import sys

NAMESPACE = "korenet-umbrella"
CONTEXT = "akskoreneet-admin"
OLD_RELEASE_NAME = "korenet"
NEW_RELEASE_NAME = "korenet-umbrella"
NEW_RELEASE_NAMESPACE = "korenet-umbrella"

RESOURCE_TYPES = [
    "roles", "rolebindings", "clusterroles", "clusterrolebindings",
    "deployments", "statefulsets", "daemonsets", "replicasets",
    "services", "configmaps", "serviceaccounts", "ingresses",
    "persistentvolumeclaims", "jobs", "cronjobs",
    "horizontalpodautoscalers", "poddisruptionbudgets",
    "networkpolicies", "secrets",
]

CLUSTER_SCOPED = {"clusterroles", "clusterrolebindings"}

patched = 0
skipped = 0
errors = 0

for rtype in RESOURCE_TYPES:
    is_cluster = rtype in CLUSTER_SCOPED
    cmd = [
        "kubectl", "get", rtype,
        "--context", CONTEXT,
        "-o", "json",
    ]
    if not is_cluster:
        cmd += ["-n", NAMESPACE]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        # resource type may not exist in this cluster
        continue

    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError:
        continue

    items = data.get("items", [])
    for item in items:
        meta = item.get("metadata", {})
        annotations = meta.get("annotations") or {}
        name = meta.get("name", "")

        release_name = annotations.get("meta.helm.sh/release-name", "")
        release_ns = annotations.get("meta.helm.sh/release-namespace", "")

        # Only fix if still pointing at the old release
        if release_name != OLD_RELEASE_NAME and release_ns != OLD_RELEASE_NAME:
            skipped += 1
            continue

        print(f"  Patching {rtype}/{name}  ({release_name!r}, {release_ns!r})")

        patch_cmd = [
            "kubectl", "annotate", rtype, name,
            "--overwrite",
            "--context", CONTEXT,
            f"meta.helm.sh/release-name={NEW_RELEASE_NAME}",
            f"meta.helm.sh/release-namespace={NEW_RELEASE_NAMESPACE}",
        ]
        if not is_cluster:
            patch_cmd += ["-n", NAMESPACE]

        patch_result = subprocess.run(patch_cmd, capture_output=True, text=True)
        if patch_result.returncode == 0:
            patched += 1
        else:
            print(f"    ERROR: {patch_result.stderr.strip()}")
            errors += 1

print(f"\nDone. patched={patched}  skipped={skipped}  errors={errors}")
