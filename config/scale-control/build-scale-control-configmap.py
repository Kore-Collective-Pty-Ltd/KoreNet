#!/usr/bin/env python3
"""Build the omega-scale-control-instructions ConfigMap manifest.

Emits a Kubernetes ConfigMap carrying every ``*.json`` instruction artifact
in ``config/scale-control/instructions/`` so the omega-engine Helm chart can
mount it read-only at ``Omega:ScaleControl:InstructionDirectory``
(``/app/config/scale-control/instructions``).

This mirrors the ``omega-dsm-manifests`` convention: the corpus lives in the
repo, the ConfigMap is generated out-of-band and applied by an operator —
the chart only references the ConfigMap by name.

Notes:
- ``schema.json`` is excluded: it is the script-gate JSON Schema, not an
  instruction artifact, and ``FileScaleInstructionStore`` only scans
  ``*.json`` files as candidate instructions (a schema file would surface as
  a permanent load warning).
- Files that do not conform to the ``ScaleDownInstruction`` contract
  (``scale-down-instructions.schema.json``) are still shipped — the store
  validates fail-closed and skips them with a ``LoadWarnings`` entry. That
  is the designed behaviour; do not "fix" it by hiding files here.
- Instruction artifacts are human-authored intent documents, never
  credentials: ConfigMap, not Secret.

Usage:
    python config/scale-control/build-scale-control-configmap.py \
        [--namespace default] [--name omega-scale-control-instructions] \
        > omega-scale-control-instructions.yaml
    kubectl apply -f omega-scale-control-instructions.yaml
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover - fallback for minimal environments
    yaml = None

INSTRUCTIONS_DIR = Path(__file__).resolve().parent / "instructions"
EXCLUDED_FILES = {"schema.json"}


def collect_instructions(directory: Path) -> dict[str, str]:
    if not directory.is_dir():
        sys.exit(f"error: instructions directory not found: {directory}")
    data: dict[str, str] = {}
    for path in sorted(directory.glob("*.json")):
        if path.name in EXCLUDED_FILES:
            continue
        data[path.name] = path.read_text(encoding="utf-8")
    return data


def render_manifest(name: str, namespace: str, data: dict[str, str]) -> str:
    doc = {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {
            "name": name,
            "namespace": namespace,
            "labels": {
                "app.kubernetes.io/component": "omega-engine-scale-control",
                "app.kubernetes.io/part-of": "korenet",
            },
        },
        "data": data,
    }
    if yaml is not None:
        return yaml.safe_dump(doc, sort_keys=False, default_flow_style=False)
    # Minimal fallback: emit JSON (valid YAML 1.2).
    import json

    return json.dumps(doc, indent=2) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--namespace", default="default")
    parser.add_argument("--name", default="omega-scale-control-instructions")
    parser.add_argument(
        "--directory",
        type=Path,
        default=INSTRUCTIONS_DIR,
        help="instruction corpus directory (default: config/scale-control/instructions)",
    )
    args = parser.parse_args()

    data = collect_instructions(args.directory)
    if not data:
        print(
            "# warning: no *.json instruction artifacts found — emitting an "
            "empty ConfigMap so the mount path exists (store fails closed).",
            file=sys.stderr,
        )
    sys.stdout.write(render_manifest(args.name, args.namespace, data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
