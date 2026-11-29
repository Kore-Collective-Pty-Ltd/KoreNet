#!/usr/bin/env python3
"""Generate the governed APIM ecosystem catalog from canonical fleet inventory."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "config" / "fleet" / "service-inventory.option3.yaml"
OUTPUT = ROOT / "config" / "fleet" / "apim-api-catalog.v1.json"

CORE_APIS: list[dict[str, Any]] = [
    {
        "id": "korenet-unified-v1",
        "displayName": "KoreNet Unified API v1",
        "path": "korenet/v1",
        "backendUrl": "https://api-origin.korenet.cloud",
        "contract": "gateway",
        "openapi": "https://api.korenet.cloud/swagger/v1/swagger.json",
        "domain": "gateway",
    },
    {
        "id": "korenet-fastapi",
        "displayName": "KoreNet FastAPI",
        "path": "fastapi",
        "backendUrl": "https://api.korenet.cloud",
        "contract": "openapi",
        "openapi": "https://api.korenet.cloud/openapi.json",
        "domain": "gateway",
    },
    {
        "id": "korenet-open-banking",
        "displayName": "KoreNet Open Banking API",
        "path": "open-banking",
        "backendUrl": "https://api.korenet.cloud/api/open-banking",
        "contract": "openapi",
        "openapi": "api/openapi/korenet-api.yaml",
        "domain": "open-banking",
    },
    {
        "id": "korenet-v13",
        "displayName": "KoreNet v13 API",
        "path": "v13",
        "backendUrl": "https://v13api.korenet.cloud/api/v13",
        "contract": "openapi-runtime",
        "openapi": "https://v13api.korenet.cloud/openapi.json",
        "domain": "routing",
        "settlementAuthority": False,
    },
    {
        "id": "kcm1",
        "displayName": "KCM1 API",
        "path": "ecosystem/kcm1",
        "backendUrl": "https://kcm1.korenet.cloud",
        "contract": "wildcard",
        "openapi": None,
        "domain": "payroll-readiness",
    },
    {
        "id": "kcm2",
        "displayName": "KCM2 API",
        "path": "ecosystem/kcm2",
        "backendUrl": "https://kcm2.korenet.cloud",
        "contract": "wildcard",
        "openapi": None,
        "domain": "payroll-readiness",
    },
]


def _catalog_entry(service: dict[str, Any]) -> dict[str, Any]:
    key = service["key"]
    return {
        "id": f"service-{key}",
        "displayName": f"KoreNet {key} API",
        "path": f"ecosystem/{key}",
        "backendUrl": f"https://{service['host']}",
        "contract": "wildcard",
        "openapi": None,
        "domain": service["domain"],
        "serviceKey": key,
        "aliases": service.get("aliases", []),
    }


def generate() -> dict[str, Any]:
    inventory = yaml.safe_load(INVENTORY.read_text(encoding="utf-8"))
    public_services = sorted(
        (service for service in inventory["services"] if service.get("host")),
        key=lambda item: item["key"],
    )
    core_service_keys = {"kcm1", "kcm2"}
    # A core API whose id is also a public inventory service (kcm1) is ONE
    # service, not two: the core entry is its APIM representation, so it
    # absorbs the fleet serviceKey/aliases instead of emitting a duplicate
    # service- entry with a colliding path.
    public_by_key = {service["key"]: service for service in public_services}
    entries = []
    for core in CORE_APIS:
        entry = dict(core)
        service = public_by_key.get(core["id"])
        if service is not None:
            entry["serviceKey"] = service["key"]
            entry["aliases"] = service.get("aliases", [])
        entries.append(entry)
    entries.extend(
        _catalog_entry(service)
        for service in public_services
        if service["key"] not in core_service_keys
    )
    ecosystem_entries = [
        entry
        for entry in entries
        if entry["id"] not in {"korenet-unified-v1", "korenet-v13"}
    ]
    return {
        "schema": "korenet.apim-api-catalog/v1",
        "mode": "shadow-read-governed-write",
        "apimService": "apim-korenet-prod",
        "deployed": False,
        "deploymentRunbook": "RB-DEPLOY-001",
        "auth": {
            "type": "jwt",
            "issuer": "https://auth.korenet.cloud",
            "audience": "korenet-fleet",
            "failClosed": True,
        },
        "apis": entries,
        "ecosystemApis": ecosystem_entries,
        "coverage": {
            "canonicalInventory": str(INVENTORY.relative_to(ROOT)).replace("\\", "/"),
            "publicServiceCount": len(public_services),
            "apiCount": len(entries),
            "requiredClasses": [
                "unified",
                "fastapi",
                "open-banking",
                "v13",
                "kcm1",
                "kcm2",
            ],
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    generated = generate()
    rendered = json.dumps(generated, indent=2, sort_keys=False) + "\n"
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != rendered:
            raise SystemExit("APIM catalog is stale; run Scripts/generate_apim_ecosystem_catalog.py")
        print(f"APIM catalog current: {generated['coverage']['apiCount']} APIs")
        return 0
    OUTPUT.write_text(rendered, encoding="utf-8")
    print(f"Wrote {OUTPUT}: {generated['coverage']['apiCount']} APIs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
