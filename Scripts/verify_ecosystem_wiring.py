#!/usr/bin/env python3
# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals (sanctions/AML/PEP/KYC screening, *_verified/*_confirmed/*_notified
# booleans, VERIFIED/PASSED/CLEARED/CONFIRMED/APPROVED/COMPLETED-class status
# strings) relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL residual
# and W18-BOOL-CLAIMS; no rail/bank/check evidence exists in-file.
"""Fail-closed verification for APIM coverage and shadow-mode ecosystem fan-out."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "config" / "fleet" / "apim-api-catalog.v1.json"
FANOUT = ROOT / "config" / "fleet" / "ecosystem-fanout.v1.yaml"
INVENTORY = ROOT / "config" / "fleet" / "service-inventory.option3.yaml"
COMMUNICATION = ROOT / "config" / "fleet" / "communication-fabric.v777.yaml"
LOGIC_APPS = ROOT / "config" / "fleet" / "logic-app-inventory.v1.json"

REQUIRED_TRUNKS = {
    "pipelines", "cards", "blockchain", "gateways", "master-control-planes",
    "orchestrators", "fleet", "crm", "ncd", "treasury", "compliance",
    "security", "fabric", "apim", "payroll-readiness", "logic-apps",
    "portals-dashboards", "global-audit",
}
REQUIRED_PROFILES = {
    "master-quantum-apex-elite-sovereign", "omega777", "omegafinal",
    "primeval-grandmaster", "passport", "symbolic", "universal", "omniversal",
    "totality", "imax", "omnivision", "onekore", "korehq", "novision",
    "eternal-supreme-satoshi", "korenation",
    "world-expert", "enterprise", "ultra", "celestial", "transcendental",
    "infinity-prime",
}
REQUIRED_APIS = {
    "korenet-unified-v1", "korenet-fastapi", "korenet-open-banking",
    "korenet-v13", "kcm1", "kcm2",
}


def load() -> tuple[dict, dict, dict, dict, dict]:
    return (
        json.loads(CATALOG.read_text(encoding="utf-8")),
        yaml.safe_load(FANOUT.read_text(encoding="utf-8")),
        yaml.safe_load(INVENTORY.read_text(encoding="utf-8")),
        yaml.safe_load(COMMUNICATION.read_text(encoding="utf-8")),
        json.loads(LOGIC_APPS.read_text(encoding="utf-8")),
    )


def verify_once(pass_number: int) -> dict:
    catalog, fanout, inventory, communication, logic_apps = load()
    errors: list[str] = []

    apis = catalog.get("apis", [])
    api_ids = [api.get("id") for api in apis]
    api_paths = [api.get("path") for api in apis]
    if len(api_ids) != len(set(api_ids)):
        errors.append("duplicate APIM API ids")
    if len(api_paths) != len(set(api_paths)):
        errors.append("duplicate APIM API paths")
    errors.extend(
        f"invalid APIM backend for {api.get('id')}"
        for api in apis
        if not str(api.get("backendUrl", "")).startswith("https://")
    )
    missing_apis = REQUIRED_APIS - set(api_ids)
    if missing_apis:
        errors.append(f"missing required APIs: {sorted(missing_apis)}")

    public_keys = {
        service["key"] for service in inventory["services"] if service.get("host")
    }
    catalog_service_keys = {
        api["serviceKey"] for api in apis if api.get("serviceKey")
    }
    missing_public = public_keys - catalog_service_keys
    if missing_public:
        errors.append(f"public services missing from APIM: {sorted(missing_public)}")

    trunks = {trunk["id"]: trunk for trunk in fanout.get("trunks", [])}
    missing_trunks = REQUIRED_TRUNKS - set(trunks)
    if missing_trunks:
        errors.append(f"missing trunks: {sorted(missing_trunks)}")
    for trunk_id, trunk in trunks.items():
        if len(set(trunk.get("transports", []))) < 2:
            errors.append(f"trunk {trunk_id} is a transport silo")
        if not trunk.get("targets"):
            errors.append(f"trunk {trunk_id} has no targets")

    discovered_logic_apps = {
        f"{item['resourceGroup']}/{item['name']}" for item in logic_apps["workflows"]
    }
    configured_logic_apps = set(trunks.get("logic-apps", {}).get("targets", []))
    if discovered_logic_apps != configured_logic_apps:
        errors.append(
            "Logic App fan-out drift: "
            f"missing={sorted(discovered_logic_apps - configured_logic_apps)} "
            f"extra={sorted(configured_logic_apps - discovered_logic_apps)}"
        )

    missing_profiles = REQUIRED_PROFILES - set(fanout.get("sovereignProfiles", []))
    if missing_profiles:
        errors.append(f"missing sovereign profiles: {sorted(missing_profiles)}")

    governance = communication["governance"]
    if fanout.get("mode") != "SHADOW":
        errors.append("fanout mode must be SHADOW")
    if fanout.get("financialAuthority") is not False:
        errors.append("fanout must not have financial authority")
    if fanout.get("autonomousArming") is not False:
        errors.append("autonomous arming must be false")
    if governance["autonomy"]["autonomousPaymentExecution"] is not False:
        errors.append("communication fabric permits autonomous payment execution")
    if governance["autonomy"]["autonomousSettlementExecution"] is not False:
        errors.append("communication fabric permits autonomous settlement execution")
    required_fields = set(fanout["messageContract"]["required"])
    if required_fields != {"correlationId", "causationId", "timestampUtc", "eventType", "source"}:
        errors.append("message contract fields do not match event law")

    result = {
        "pass": pass_number,
        "apiCount": len(apis),
        "publicServiceCount": len(public_keys),
        "trunkCount": len(trunks),
        "profileCount": len(fanout.get("sovereignProfiles", [])),
        "status": "PASS" if not errors else "FAIL",
        "errors": errors,
    }
    if errors:
        raise RuntimeError(json.dumps(result, sort_keys=True))
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--passes", type=int, default=5)
    parser.add_argument("--output")
    args = parser.parse_args()
    if args.passes != 5:
        raise SystemExit("verification must run exactly 5 passes")
    results = [verify_once(index) for index in range(1, args.passes + 1)]
    receipt = {
        "schema": "korenet.ecosystem-wiring-verification/v1",
        "status": "PASS" if not any(r.get("errors") for r in results) else "FAIL",
        "mode": "SHADOW",
        "passes": results,
    }
    rendered = json.dumps(receipt, indent=2) + "\n"
    if args.output:
        Path(args.output).write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
