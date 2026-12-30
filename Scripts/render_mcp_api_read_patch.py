#!/usr/bin/env python3
"""Render a strategic merge patch for a reviewed image and scoped read JWT.

Offline only. Never reads secret contents. The operator must verify the image,
service-specific Secret, token issuer, expiry, entitlement and rollback digest.
"""

import argparse
import json
import re


def render(service, image, secret):
    if service not in ("ledger", "ull"):
        raise ValueError("Unsupported service")
    name = f"mcp-{service}"
    prefix = f"korenetsacr.azurecr.io/mcp/{service}@sha256:"
    if not re.fullmatch(re.escape(prefix) + r"[a-f0-9]{64}", image):
        raise ValueError("Expected the exact service repository and image digest")
    if not re.fullmatch(name + r"-api-read(-[a-z0-9]+)*", secret) or len(secret) > 63:
        raise ValueError("Use a service-specific API read Secret")
    base = "KORENET_API_BASE_URL" if service == "ull" else "KORENET_API_URL"
    root = "/var/run/korenet-api-read"
    container = {
        "name": name,
        "image": image,
        "env": [
            {"name": base, "value": "https://api.korenet.cloud"},
            {"name": "KORENET_API_BEARER_FILE", "value": f"{root}/token"},
        ],
        "volumeMounts": [{"name": "api-read", "mountPath": root, "readOnly": True}],
    }
    volume = {
        "name": "api-read",
        "secret": {
            "secretName": secret,
            "optional": False,
            "defaultMode": 0o440,
            "items": [{"key": "KORENET_API_JWT", "path": "token"}],
        },
    }
    pod = {"containers": [container], "volumes": [volume]}
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {"namespace": "korenet-copilot", "name": name},
        "spec": {"template": {"spec": pod}},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", choices=["ledger", "ull"], required=True)
    parser.add_argument("--image", required=True)
    parser.add_argument("--secret-name", required=True)
    args = parser.parse_args()
    print(json.dumps(render(args.service, args.image, args.secret_name), indent=2))
