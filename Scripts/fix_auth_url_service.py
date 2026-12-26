#!/usr/bin/env python3
"""Bulk-fix nginx auth-url to point at korenet-korenet-api (has validate endpoint)."""
import json
import subprocess

OLD = (
    "http://korenet-api.default.svc.cluster.local:8080/api/v1/fleet/zero-trust/validate"
)
NEW = "http://korenet-korenet-api.default.svc.cluster.local:8080/api/v1/fleet/zero-trust/validate"

data = json.loads(
    subprocess.check_output(
        ["kubectl", "get", "ingress", "-A", "-o", "json"], text=True
    )
)
fixed = 0
for ing in data["items"]:
    ann = ing.get("metadata", {}).get("annotations", {}) or {}
    url = ann.get("nginx.ingress.kubernetes.io/auth-url", "")
    if OLD not in url and url != NEW:
        continue
    ns = ing["metadata"]["namespace"]
    name = ing["metadata"]["name"]
    subprocess.run(
        [
            "kubectl",
            "annotate",
            "ingress",
            name,
            "-n",
            ns,
            f"nginx.ingress.kubernetes.io/auth-url={NEW}",
            "--overwrite",
        ],
        check=True,
    )
    fixed += 1
    print(f"fixed {ns}/{name}")

print(f"TOTAL_FIXED={fixed}")
