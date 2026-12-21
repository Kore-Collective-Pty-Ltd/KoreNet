#!/usr/bin/env python3
"""Extract a subchart values block from prod-values-akskoreneet.yaml."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML required: pip install pyyaml", file=sys.stderr)
    sys.exit(1)

REPO = Path(__file__).resolve().parents[1]
PROD_VALUES = REPO / "Infrastructure/helm/prod-values-akskoreneet.yaml"
OUT_DIR = REPO / "Infrastructure/helm/releases"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("subchart", help="Top-level key in prod-values (e.g. fabric-data)")
    parser.add_argument("-o", "--output", help="Output path (default: releases/<subchart>.yaml)")
    args = parser.parse_args()

    data = yaml.safe_load(PROD_VALUES.read_text(encoding="utf-8"))
    block = data.get(args.subchart)
    if block is None:
        print(f"Key not found: {args.subchart}", file=sys.stderr)
        return 1

    if not isinstance(block, dict):
        print(f"Key {args.subchart} is not a mapping", file=sys.stderr)
        return 1

    # Match existing AKS workload labels/names.
    override_names = {
        "licksovereign": "licksovereign",
        "bitcoin-node": "korenet-akskoreneet-bitcoin-node",
        "kbtcnode": "korebtc-node-korebtc-node",
    }
    instance_overrides = {
        "kbtcnode": "korebtc-node",
    }
    block["helmInstance"] = instance_overrides.get(args.subchart, "korenet-akskoreneet")
    block["fullnameOverride"] = override_names.get(
        args.subchart, f"korenet-akskoreneet-{args.subchart}"
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = Path(args.output) if args.output else OUT_DIR / f"{args.subchart}.yaml"
    out.write_text(yaml.dump(block, default_flow_style=False, sort_keys=False), encoding="utf-8")
    print(str(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
