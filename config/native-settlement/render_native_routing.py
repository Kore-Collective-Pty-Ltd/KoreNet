"""Render required, immutable, namespace-local policy projections in GitOps bundles."""

import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGETS = {
    "deploy/k8s/mcp-sovereign-gateway/deployment.yaml": "korenet-copilot",
    "Infrastructure/k8s/korenet-infrastructure-fastapi.yaml": "korenet",
    "Infrastructure/k8s/korenet-infrastructure-fastapi-default.yaml": "default",
}
START = "# BEGIN generated native settlement policy"
END = "# END generated native settlement policy"


def render(path, namespace, data):
    original = path.read_bytes()
    newline = "\r\n" if b"\r\n" in original else "\n"
    source = original.decode().replace("\r\n", "\n")
    name = "korenet-native-routing-" + hashlib.sha256(data.encode()).hexdigest()[:12]
    block = f"""{START}
apiVersion: v1
kind: ConfigMap
metadata:
  name: {name}
  namespace: {namespace}
immutable: true
data:
  policy.json: '{data.replace("'", "''")}'
---
{END}
"""
    source = re.sub(r"^" + START + r".*?" + END + r"\n", "", source, flags=re.S)
    source, count = re.subn(
        r"(name: korenet-native-routing-)[0-9a-f]{12}", "name: " + name, source
    )
    if count != 1:
        raise ValueError(f"expected one required ConfigMap reference in {path}")
    return (block + source).replace("\n", newline).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    check = parser.parse_args().check
    data = json.dumps(
        json.loads(Path(__file__).with_name("native-routing.json").read_text()),
        sort_keys=True,
        separators=(",", ":"),
    )
    for target, ns in TARGETS.items():
        file = ROOT / target
        expected = render(file, ns, data)
        if file.read_bytes() != expected:
            if check:
                raise SystemExit("stale native routing policy in " + target)
            file.write_bytes(expected)
