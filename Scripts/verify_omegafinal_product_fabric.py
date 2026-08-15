#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml

REQUIRED_PRODUCTS = {
    "kcm1",
    "tier-one-trading",
    "koretradex",
    "treasury",
    "settlement",
    "atomic-settlement",
    "escrow",
    "crm",
    "ncd",
    "kcm2",
    "compliance-security",
    "korebank",
    "pipeline-project",
    "pog",
}
REQUIRED_TRUNKS = {
    "servicebus",
    "eventhub",
    "eventgrid",
    "graph",
    "signalr",
    "mcp",
    "fabric",
    "koremesh",
}
REQUIRED_SURFACES = {
    "m365-copilot",
    "github-copilot",
    "teams",
    "chat.korenet.cloud",
}
REQUIRED_REGULATORS = {
    "sarb",
    "pasa",
    "fsca",
    "fic",
    "financial-surveillance",
    "prudential-authority",
    "ncr",
    "banking-ombud",
    "national-treasury",
}
REQUIRED_PAYMENT_INFRASTRUCTURE = {"bankservafrica", "samos", "payshap"}
REQUIRED_PROVIDERS_AND_DOMAINS = {
    "wise",
    "revolut",
    "ebury",
    "clearbank",
    "uma",
    "kma",
    "abn-amro",
    "wells-fargo",
    "vale-liquidity-bridge",
    "infinity-foundation-accounts",
    "omega-platform",
}
ALLOWED_INTEGRATION_MATURITY = {
    "DEPLOYED_INTERNAL",
    "DEPLOYED_EXTERNAL_CONNECTIVITY_UNVERIFIED",
    "DEPLOYED_INTERNAL_POLICY_ONLY",
    "CONFIGURED_NOT_CERTIFIED",
    "CONFIGURED_DOMAIN_ONLY",
    "REPO_DECLARED_ONLY",
    "BLOCKED_ROUTE_OR_HEALTH",
    "BLOCKED_EVIDENCE_INTEGRITY",
    "BLOCKED_NO_CONNECTOR",
}
ALLOWED_TOGGLE_MODES = {"STATUS", "HUMAN_RBAC", "BPM_APPROVAL"}
BPM_TOGGLES = {
    "asset-mint",
    "asset-burn",
    "cross-chain-bridge",
    "settlement",
    "settlement-proposal",
    "funding-workflow",
    "settlement-execution",
    "atomic-commit",
    "escrow-release",
    "issuance-commit",
    "payment-execution",
    "production-activation",
    "production-policy-activation",
}


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return value


def _read_yaml(path: Path) -> dict[str, Any]:
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path} must contain a YAML object")
    return value


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate(repo_root: Path, contract: dict[str, Any] | None = None) -> dict[str, Any]:
    contract_path = repo_root / "services/shared/omegafinal_product_fabric.v1.json"
    document = contract if contract is not None else _read_json(contract_path)
    inventory = _read_yaml(repo_root / "config/fleet/service-inventory.option3.yaml")
    event_schema = _read_json(repo_root / "config/fleet/eventbus-message-schema.v1.json")

    _require(document.get("schema") == "korenet.omegafinal-product-fabric/v1", "unsupported product-fabric schema")
    _require(document.get("executionMode") == "human-rbac-and-bpm", "product fabric must use human RBAC and BPM controls")

    governance = document.get("governance") or {}
    _require(governance.get("agentAuthorityMutation") is False, "agent authority mutation must remain disabled")
    for key in ("autonomousPayment", "autonomousSettlement", "autonomousMint", "autonomousBurn", "autonomousBridge"):
        _require(governance.get(key) is False, f"{key} must remain false")
    gate = governance.get("stateChangeGate") or {}
    _require(gate.get("scope") == "AI_AUTOMATION_AND_INFRASTRUCTURE_DEPLOYMENT_ONLY", "runbook gate scope must exclude ordinary human UI actions")
    _require(gate.get("confirmationPhraseRequired") is True, "confirmation phrase gate is required")
    _require(gate.get("pnrPreflightRequired") is True, "PNR preflight is required")
    _require(gate.get("killSwitch") == "supreme-fail-closed", "kill switch must remain supreme and fail-closed")
    human_ui = governance.get("humanUi") or {}
    _require(human_ui.get("runbookGateRequired") is False, "ordinary human UI actions cannot require a runbook gate")
    _require(human_ui.get("ordinaryActions") == "HUMAN_RBAC", "ordinary human UI actions must use RBAC")
    _require(human_ui.get("approvalActions") == "BPM_APPROVAL", "approval actions must use BPM")

    shared = document.get("sharedIntegration") or {}
    trunks = shared.get("transportTrunks") or {}
    required_trunks = set(trunks.get("required") or [])
    _require(required_trunks == REQUIRED_TRUNKS, f"transport trunks mismatch: {sorted(required_trunks ^ REQUIRED_TRUNKS)}")
    bindings = trunks.get("bindings") or {}
    _require(set(bindings) == REQUIRED_TRUNKS, "every trunk requires one binding")
    for trunk, binding in bindings.items():
        _require(bool(binding.get("primary")), f"{trunk} primary transport is missing")
        _require(bool(binding.get("fallback")), f"{trunk} fallback transport is missing")
        _require(bool(binding.get("contract")), f"{trunk} contract reference is missing")

    surfaces = shared.get("clientSurfaces") or {}
    _require(set(surfaces) == REQUIRED_SURFACES, "client surfaces must cover M365, GitHub Copilot, Teams and chat.korenet.cloud")
    _require((shared.get("agentAndToolSurface") or {}).get("grantMutation") is False, "product integration cannot mutate agent grants")
    _require((shared.get("pipeline") or {}).get("deploymentCommit") == "RUNBOOK_GATED", "deployment commit must remain runbook-gated")

    pipeline_references = (shared.get("pipeline") or {}).get("references") or []
    _require(
        "pipelines/templates/omegafinal-validate.yml" in pipeline_references,
        "OmegaFinal pipeline validation template must be referenced",
    )
    for reference in pipeline_references:
        path = repo_root / reference
        _require(path.is_file(), f"pipeline reference does not exist: {reference}")
        if reference.startswith("pipelines/go-live-") and reference.endswith(".yml"):
            _require(
                "templates/omegafinal-validate.yml" in path.read_text(encoding="utf-8"),
                f"go-live pipeline does not invoke OmegaFinal validation: {reference}",
            )

    inventory_keys = {str(item.get("key")) for item in inventory.get("services") or []}
    topics = set(event_schema["properties"]["topic"]["enum"])

    for name, reference in (document.get("references") or {}).items():
        _require(
            (repo_root / reference).exists(),
            f"top-level reference does not exist: {name}={reference}",
        )

    integration_catalog = document.get("integrationCatalog") or {}
    _require(
        set(integration_catalog.get("statusModel") or [])
        == ALLOWED_INTEGRATION_MATURITY,
        "integration status model is incomplete",
    )
    integration_sections = {
        "regulators": REQUIRED_REGULATORS,
        "paymentInfrastructure": REQUIRED_PAYMENT_INFRASTRUCTURE,
        "providersAndDomains": REQUIRED_PROVIDERS_AND_DOMAINS,
    }
    integration_count = 0
    integration_keys: set[str] = set()
    for section_name, required_keys in integration_sections.items():
        entries = integration_catalog.get(section_name) or []
        keys = [str(entry.get("key")) for entry in entries]
        _require(len(keys) == len(set(keys)), f"{section_name} keys must be unique")
        _require(
            set(keys) == required_keys,
            f"{section_name} coverage mismatch: {sorted(set(keys) ^ required_keys)}",
        )
        for entry in entries:
            integration_count += 1
            key = str(entry["key"])
            _require(key not in integration_keys, f"duplicate integration key {key}")
            integration_keys.add(key)
            maturity = entry.get("maturity")
            _require(
                maturity in ALLOWED_INTEGRATION_MATURITY,
                f"{key} has invalid maturity {maturity}",
            )
            _require(bool(entry.get("panels")), f"{key} must expose panels")
            for reference in entry.get("evidenceRefs") or []:
                _require(
                    (repo_root / reference).is_file(),
                    f"{key} evidence reference does not exist: {reference}",
                )
            for topic in entry.get("eventTopics") or []:
                _require(topic in topics, f"{key} references unknown EventBus topic {topic}")
            if maturity != "DEPLOYED_INTERNAL":
                _require(
                    bool(entry.get("blockingGaps")),
                    f"{key} must disclose blockers for maturity {maturity}",
                )

    products = document.get("products") or []
    product_keys = [str(product.get("key")) for product in products]
    _require(len(product_keys) == len(set(product_keys)), "product keys must be unique")
    _require(set(product_keys) == REQUIRED_PRODUCTS, f"product coverage mismatch: {sorted(set(product_keys) ^ REQUIRED_PRODUCTS)}")

    toggle_count = 0
    for product in products:
        key = str(product["key"])
        _require(product.get("inherits") == "sharedIntegration", f"{key} must inherit sharedIntegration")
        _require(bool(product.get("panels")), f"{key} must expose at least one panel")
        for service_ref in product.get("serviceRefs") or []:
            _require(service_ref in inventory_keys, f"{key} references unknown service {service_ref}")
        for topic in product.get("eventTopics") or []:
            _require(topic in topics, f"{key} references unknown EventBus topic {topic}")
        seen_toggles: set[str] = set()
        for toggle in product.get("toggles") or []:
            toggle_count += 1
            toggle_key = str(toggle.get("key"))
            _require(toggle_key and toggle_key not in seen_toggles, f"{key} has duplicate or empty toggle {toggle_key}")
            seen_toggles.add(toggle_key)
            mode = toggle.get("mode")
            _require(mode in ALLOWED_TOGGLE_MODES, f"{key}.{toggle_key} has invalid mode {mode}")
            if toggle.get("financial") is True:
                _require(toggle.get("autonomous") is False, f"{key}.{toggle_key} financial control must set autonomous=false")
            if toggle_key in BPM_TOGGLES:
                _require(mode == "BPM_APPROVAL", f"{key}.{toggle_key} must use BPM approval")

    return {
        "valid": True,
        "schema": document["schema"],
        "products": len(products),
        "toggles": toggle_count,
        "trunks": len(required_trunks),
        "clientSurfaces": len(surfaces),
        "integrations": integration_count,
        "serviceReferences": len({ref for product in products for ref in product.get("serviceRefs") or []}),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    print(json.dumps(validate(args.repo_root.resolve()), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
