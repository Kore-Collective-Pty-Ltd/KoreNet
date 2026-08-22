#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

SCRIPT_ROOT = Path(__file__).resolve().parent
if str(SCRIPT_ROOT) not in sys.path:
    sys.path.insert(0, str(SCRIPT_ROOT))

from verify_omegafinal_product_fabric import validate

CONFIG_MAP_NAME = "omegafinal-product-fabric-v1"
CONTRACT_KEY = "omegafinal_product_fabric.v1.json"


def render(repo_root: Path, namespace: str) -> dict[str, object]:
    contract_path = repo_root / "services/shared" / CONTRACT_KEY
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    validation = validate(repo_root, contract)
    software = contract["equipmentAndSoftwareFabric"]["softwareInventory"]
    return {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {
            "name": CONFIG_MAP_NAME,
            "namespace": namespace,
            "labels": {
                "app.kubernetes.io/name": "omegafinal-product-fabric",
                "app.kubernetes.io/part-of": "korenet",
                "app.kubernetes.io/component": "control-plane-config",
                "korenet.io/schema-version": str(contract["version"]),
            },
            "annotations": {
                "korenet.io/validated-products": str(validation["products"]),
                "korenet.io/validated-trunks": str(validation["trunks"]),
                "korenet.io/validated-control-routes": str(validation["controlRoutes"]),
                "korenet.io/software-inventory-sha256": software["payloadSha256"],
                "korenet.io/observed-workloads": str(software["counts"]["workloads"]),
                "korenet.io/physical-equipment-status": validation[
                    "physicalEquipmentStatus"
                ],
            },
        },
        "immutable": True,
        "data": {
            CONTRACT_KEY: json.dumps(contract, indent=2, sort_keys=True) + "\n",
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--repo-root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    parser.add_argument("--namespace", default="default")
    args = parser.parse_args()
    if not args.namespace or not all(
        char.isalnum() or char in "-." for char in args.namespace
    ):
        raise ValueError("namespace must be a non-empty Kubernetes name")
    print(
        yaml.safe_dump(
            render(args.repo_root.resolve(), args.namespace), sort_keys=False
        ),
        end="",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
