#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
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
HUMAN_OPERATOR_PRODUCTS = {
    "kcm1",
    "kcm2",
    "crm",
    "treasury",
    "settlement",
    "compliance-security",
}
HUMAN_OPERATOR_CAPABILITIES = {"rails", "corridors", "toggles", "control-panes"}
HUMAN_ONLY_EXTERNAL_INTEGRATIONS = {"euroclear"}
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
RELEASE_SCOPE_INGRESS_HOSTS = {
    "compliance.korenet.cloud",
    "kcm1.korenet.cloud",
    "kma.korenet.cloud",
    "korebank.korenet.cloud",
    "korechain.korenet.cloud",
    "settlements.korenet.cloud",
    "treasury.korenet.cloud",
    "uma.korenet.cloud",
}
REQUIRED_CONTROL_PLANES = {
    "apex-elite",
    "koreops",
    "pnr",
    "kors",
    "gbcc",
    "sentinel",
    "watchdog",
}
REQUIRED_GATEWAYS = {
    "api.korenet.cloud",
    "mcp-hub",
    "fabric-proxy-mcp",
    "graph-mcp",
    "eventbus-mcp",
}
REQUIRED_PANELS = {
    "health",
    "readiness",
    "integrations",
    "features",
    "events",
    "audit",
    "exceptions",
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
    "euroclear",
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
REQUIRED_EQUIPMENT_FIELDS = {
    "inventoryPayload",
    "fleetPayload",
    "assetRegistry",
    "serverInventory",
    "rackInventory",
    "nodeInventory",
    "hardwareSerialNumbers",
    "assetTags",
    "physicalTopologyDataset",
    "physicalBlueprintPayload",
    "networkTrunks",
    "lightingTrunks",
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


def _canonical_sha256(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _validate_release_ingress_exclusivity(
    ingresses: list[dict[str, Any]],
) -> dict[str, list[str]]:
    owners: dict[str, set[str]] = {host: set() for host in RELEASE_SCOPE_INGRESS_HOSTS}
    for ingress in ingresses:
        owner = f"{ingress.get('namespace') or 'default'}/{ingress.get('name') or ''}"
        for host in ingress.get("hosts") or []:
            normalized_host = str(host).strip().lower()
            if normalized_host in owners:
                owners[normalized_host].add(owner)

    collisions = {
        host: sorted(host_owners)
        for host, host_owners in owners.items()
        if len(host_owners) > 1
    }
    _require(
        not collisions,
        f"release-scope ingress ownership collision: {collisions}",
    )
    return {host: sorted(host_owners) for host, host_owners in sorted(owners.items())}


def validate(
    repo_root: Path,
    contract: dict[str, Any] | None = None,
    *,
    include_readiness: bool = False,
) -> dict[str, Any]:
    """Validate structure; opt into readiness details without changing legacy results."""
    contract_path = repo_root / "services/shared/omegafinal_product_fabric.v1.json"
    document = contract if contract is not None else _read_json(contract_path)
    inventory = _read_yaml(repo_root / "config/fleet/service-inventory.option3.yaml")
    event_schema = _read_json(
        repo_root / "config/fleet/eventbus-message-schema.v1.json"
    )
    planning_record = _read_json(repo_root / "config/pipeline-project-m365.json")
    planning_map = _read_yaml(repo_root / "config/pipeline-project-domain-map.yaml")
    observed_inventory = _read_json(
        repo_root / "config/fleet/omegafinal-observed-software-inventory.v1.json"
    )

    _require(
        document.get("schema") == "korenet.omegafinal-product-fabric/v1",
        "unsupported product-fabric schema",
    )
    _require(
        document.get("mode") in ("OMEGAFINAL", "OMEGA_FULL"),
        "unsupported product-fabric mode",
    )
    _require(
        document.get("executionMode") == "human-rbac-and-bpm",
        "product fabric must use human RBAC and BPM controls",
    )

    governance = document.get("governance") or {}
    _require(
        governance.get("agentAuthorityMutation") is False,
        "agent authority mutation must remain disabled",
    )
    for key in (
        "autonomousPayment",
        "autonomousSettlement",
        "autonomousMint",
        "autonomousBurn",
        "autonomousBridge",
    ):
        _require(governance.get(key) is False, f"{key} must remain false")
    gate = governance.get("stateChangeGate") or {}
    _require(
        gate.get("scope") == "AI_AUTOMATION_AND_INFRASTRUCTURE_DEPLOYMENT_ONLY",
        "runbook gate scope must exclude ordinary human UI actions",
    )
    _require(
        gate.get("confirmationPhraseRequired") is True,
        "confirmation phrase gate is required",
    )
    _require(gate.get("pnrPreflightRequired") is True, "PNR preflight is required")
    _require(
        gate.get("killSwitch") == "supreme-fail-closed",
        "kill switch must remain supreme and fail-closed",
    )
    human_ui = governance.get("humanUi") or {}
    _require(
        human_ui.get("runbookGateRequired") is False,
        "ordinary human UI actions cannot require a runbook gate",
    )
    _require(
        human_ui.get("ordinaryActions") == "HUMAN_RBAC",
        "ordinary human UI actions must use RBAC",
    )
    _require(
        human_ui.get("approvalActions") == "BPM_APPROVAL",
        "approval actions must use BPM",
    )
    operator_authority = governance.get("operatorAuthority") or {}
    _require(
        operator_authority
        == {
            "mode": "HUMAN_ONLY",
            "sovereigntyTier": "QUANTUM_MASTER_SOVEREIGN",
            "humanAuthentication": "ENTRA_RBAC",
            "financialApproval": "BPM_MAKER_CHECKER",
            "aiOperationalAuthority": "NONE",
            "aiWriteAccess": False,
            "aiApprovalParticipation": False,
            "aiExecutionAccess": False,
        },
        "operator authority must remain human-only with no AI action authority",
    )

    shared = document.get("sharedIntegration") or {}
    operator_plane = shared.get("humanOperatorPlane") or {}
    _require(
        operator_plane.get("mode") == "HUMAN_ONLY",
        "human operator plane mode must be HUMAN_ONLY",
    )
    _require(
        set(operator_plane.get("products") or []) == HUMAN_OPERATOR_PRODUCTS,
        "human operator plane product coverage is incomplete",
    )
    _require(
        set(operator_plane.get("capabilities") or []) == HUMAN_OPERATOR_CAPABILITIES,
        "human operator plane capability coverage is incomplete",
    )
    _require(
        operator_plane.get("ordinaryCommands") == "HUMAN_RBAC"
        and operator_plane.get("sensitiveCommands") == "BPM_APPROVAL"
        and operator_plane.get("makerCheckerRequired") is True
        and operator_plane.get("auditRequired") is True
        and operator_plane.get("aiActionDisposition") == "DENY",
        "human operator plane controls are not fail-closed",
    )
    trunks = shared.get("transportTrunks") or {}
    required_trunks = set(trunks.get("required") or [])
    _require(
        required_trunks == REQUIRED_TRUNKS,
        f"transport trunks mismatch: {sorted(required_trunks ^ REQUIRED_TRUNKS)}",
    )
    bindings = trunks.get("bindings") or {}
    _require(set(bindings) == REQUIRED_TRUNKS, "every trunk requires one binding")
    for trunk, binding in bindings.items():
        _require(bool(binding.get("primary")), f"{trunk} primary transport is missing")
        _require(
            bool(binding.get("fallback")), f"{trunk} fallback transport is missing"
        )
        _require(
            bool(binding.get("contract")), f"{trunk} contract reference is missing"
        )

    surfaces = shared.get("clientSurfaces") or {}
    _require(
        set(surfaces) == REQUIRED_SURFACES,
        "client surfaces must cover M365, GitHub Copilot, Teams and chat.korenet.cloud",
    )
    _require(
        (shared.get("agentAndToolSurface") or {}).get("grantMutation") is False,
        "product integration cannot mutate agent grants",
    )
    _require(
        (shared.get("pipeline") or {}).get("deploymentCommit") == "RUNBOOK_GATED",
        "deployment commit must remain runbook-gated",
    )
    autonomy = shared.get("autonomyOrchestration") or {}
    _require(
        autonomy.get("writeDisposition") == "BPM_PROCESS_STARTED",
        "autonomy interface writes must start BPM",
    )
    _require(
        autonomy.get("directRunbookFromInterface") is False,
        "autonomy interfaces cannot execute runbooks directly",
    )
    _require(
        set(autonomy.get("gates") or [])
        == {"pnr-preflight", "kill-switch", "confirmation-phrase"},
        "autonomy gates are incomplete",
    )
    _require(
        (autonomy.get("evidence") or {}).get("deployment") != "DEPLOYED_VERIFIED",
        "deployment cannot be marked verified before live evidence refresh",
    )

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

    planning_binding = planning_map.get("planningRecord") or {}
    planning_bytes = (repo_root / "config/pipeline-project-m365.json").read_bytes()
    _require(
        hashlib.sha256(planning_bytes).hexdigest() == planning_binding.get("sha256"),
        "PipelineProject planning record hash mismatch",
    )
    _require(
        planning_record.get("status") == "planning",
        "PipelineProject must remain planning",
    )
    verification = planning_record.get("verification") or {}
    verification_evidence = planning_record.get("verificationEvidence") or {}
    bound_domains: dict[str, set] = {}
    for item in planning_map.get("operationalTopology") or []:
        if isinstance(item, dict) and isinstance(item.get("evidenceKey"), str):
            bound_domains.setdefault(item["evidenceKey"], set()).add(item.get("domain"))
    _require(
        bool(verification)
        and all(isinstance(value, bool) for value in verification.values()),
        "PipelineProject verification flags must be boolean",
    )
    for key, value in verification.items():
        if value is False:
            continue
        record = verification_evidence.get(key) or {}
        receipt_ref = record.get("receiptRef") or ""
        receipt_path = repo_root / receipt_ref
        _require(
            key in bound_domains
            and set(record.get("domains") or []) == bound_domains[key]
            and "@" in str(record.get("approvedBy") or "")
            and receipt_ref.startswith("config/")
            and receipt_path.is_file(),
            "PipelineProject cannot claim unverified readiness",
        )
        _require(
            _read_json(receipt_path).get("correlationId")
            == record.get("correlationId"),
            f"PipelineProject {key} receipt correlationId mismatch",
        )
    _require(
        all(verification.get(key) is True for key in verification_evidence),
        "PipelineProject evidence supplied for unclaimed flag",
    )

    equipment_fabric = document.get("equipmentAndSoftwareFabric") or {}
    software = equipment_fabric.get("softwareInventory") or {}
    inventory_hash = observed_inventory.get("payloadSha256")
    inventory_without_hash = dict(observed_inventory)
    inventory_without_hash.pop("payloadSha256", None)
    _require(
        inventory_hash == _canonical_sha256(inventory_without_hash),
        "observed software inventory payload hash is invalid",
    )
    _require(
        software.get("payloadSha256") == inventory_hash,
        "OmegaFinal software inventory hash binding mismatch",
    )
    _require(
        software.get("capturedAtUtc") == observed_inventory.get("capturedAtUtc"),
        "OmegaFinal software inventory timestamp binding mismatch",
    )
    expected_counts = {
        "workloads": len(observed_inventory.get("workloads") or []),
        "images": len(observed_inventory.get("images") or []),
        "ingresses": len(observed_inventory.get("ingresses") or []),
        "cloudNodes": len(observed_inventory.get("cloudNodes") or []),
        "namespaces": len(
            {
                row.get("namespace")
                for row in (observed_inventory.get("workloads") or [])
                + (observed_inventory.get("ingresses") or [])
            }
        ),
    }
    _require(
        all(
            (observed_inventory.get("counts") or {}).get(key) == value
            for key, value in expected_counts.items()
        ),
        "observed inventory counts drift",
    )
    _require(
        all(
            (software.get("counts") or {}).get(key) == value
            for key, value in expected_counts.items()
        ),
        "OmegaFinal software counts drift",
    )
    _require(
        all(
            node.get("classification")
            == "LOGICAL_CLOUD_NODE_NOT_PHYSICAL_ASSET_EVIDENCE"
            for node in observed_inventory.get("cloudNodes") or []
        ),
        "cloud nodes cannot be represented as physical asset evidence",
    )

    physical = equipment_fabric.get("physicalEquipment") or {}
    _require(
        physical.get("status") == "MISSING_AUTHORITATIVE_SOURCE",
        "physical equipment must fail closed",
    )
    _require(
        physical.get("noFabrication") is True,
        "physical equipment no-fabrication rule is required",
    )
    requests = physical.get("missingSourceRequests") or []
    request_fields = {str(item.get("field")) for item in requests}
    _require(
        request_fields == REQUIRED_EQUIPMENT_FIELDS,
        "physical equipment missing-source coverage drift",
    )
    _require(
        all(
            item.get("evidenceStatus") == "NOT_VERIFIED"
            and item.get("requiredSourceType")
            for item in requests
        ),
        "physical equipment requests must remain unverified and name a source type",
    )
    planning_equipment = planning_record.get("equipmentFleetFabric") or {}
    _require(
        all(
            planning_equipment.get(field) == "NOT_VERIFIED"
            for field in REQUIRED_EQUIPMENT_FIELDS
        ),
        "PipelineProject physical equipment fields must remain NOT_VERIFIED",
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
                _require(
                    topic in topics, f"{key} references unknown EventBus topic {topic}"
                )
            if maturity != "DEPLOYED_INTERNAL":
                _require(
                    bool(entry.get("blockingGaps")),
                    f"{key} must disclose blockers for maturity {maturity}",
                )
            if key in HUMAN_ONLY_EXTERNAL_INTEGRATIONS:
                autonomy = entry.get("autonomyScope") or {}
                _require(
                    entry.get("operatorMode") == "HUMAN_ONLY"
                    and entry.get("executionMode") == "BPM_APPROVAL"
                    and entry.get("autonomous") is True,
                    f"{key} must enable bounded autonomy under human-only execution",
                )
                _require(
                    autonomy
                    == {
                        "observability": True,
                        "statusPolling": True,
                        "evidenceCapture": True,
                        "anomalyDetection": True,
                        "reconciliationProposals": True,
                        "instructionSubmission": False,
                        "approvalParticipation": False,
                        "settlementExecution": False,
                        "custodyTruthPromotion": False,
                    },
                    f"{key} autonomy scope must remain non-executing",
                )
                _require(
                    entry.get("externalTruthPolicy")
                    == "EUROCLEAR_ISSUED_REFERENCE_AND_INDEPENDENT_RECONCILIATION_REQUIRED",
                    f"{key} external truth policy is incomplete",
                )

    products = document.get("products") or []
    product_keys = [str(product.get("key")) for product in products]
    _require(len(product_keys) == len(set(product_keys)), "product keys must be unique")
    _require(
        set(product_keys) == REQUIRED_PRODUCTS,
        f"product coverage mismatch: {sorted(set(product_keys) ^ REQUIRED_PRODUCTS)}",
    )

    _require(
        set(shared.get("controlPlanes") or []) == REQUIRED_CONTROL_PLANES,
        "control plane coverage is incomplete",
    )
    _require(
        set(shared.get("gateways") or []) == REQUIRED_GATEWAYS,
        "gateway coverage is incomplete",
    )
    _require(
        set((shared.get("boards") or {}).get("requiredPanels") or [])
        == REQUIRED_PANELS,
        "control panel coverage is incomplete",
    )
    control_graph = shared.get("controlGraph") or {}
    _require(
        control_graph.get("schema") == "korenet.omegafinal-control-graph/v1",
        "unsupported OmegaFinal control graph schema",
    )
    _require(
        control_graph.get("status") == "CONTRACT_DEFINED_RUNTIME_EVIDENCE_REQUIRED",
        "control graph cannot claim unverified runtime deployment",
    )
    master = control_graph.get("masterControlPlane") or {}
    _require(
        master.get("id") == "apex-elite"
        and set(master.get("childControlPlanes") or [])
        == REQUIRED_CONTROL_PLANES - {"apex-elite"}
        and master.get("authority") == "OBSERVE_COORDINATE_PROPOSE"
        and master.get("financialExecution") is False,
        "master control plane must remain non-executing and cover every child plane",
    )
    _require(
        control_graph.get("signalDisposition") == "OBSERVE_AUDIT_PROPOSE"
        and control_graph.get("directExecution") is False,
        "control graph must remain observe-audit-propose only",
    )
    _require(
        set(control_graph.get("fanOut") or [])
        == set((shared.get("autonomyOrchestration") or {}).get("fanOut") or []),
        "control graph fan-out must match autonomous operator fan-out",
    )
    audit_passport = control_graph.get("auditPassport") or {}
    _require(
        audit_passport.get("required") is True
        and audit_passport.get("runtimeEvidenceRequired") is True
        and set(audit_passport.get("fields") or [])
        == {
            "correlationId",
            "causationId",
            "timestampUtc",
            "eventType",
            "source",
            "subject",
        }
        and set(audit_passport.get("anchors") or []) == {"KorePassport", "KoreChain"},
        "audit passport contract is incomplete",
    )
    monitoring = control_graph.get("monitoring") or {}
    _require(
        monitoring
        == {
            "heartbeatRequired": True,
            "healthPanelRequired": True,
            "readinessPanelRequired": True,
            "exceptionsPanelRequired": True,
            "runtimeEvidenceRequired": True,
        },
        "control graph monitoring contract is incomplete",
    )
    product_map = {str(product["key"]): product for product in products}
    routes = control_graph.get("routes") or []
    route_products = [str(route.get("product")) for route in routes]
    _require(
        len(route_products) == len(set(route_products))
        and set(route_products) == REQUIRED_PRODUCTS,
        "every product requires exactly one control graph route",
    )
    routed_gateways: set[str] = set()
    routed_planes: set[str] = set()
    routed_panels: set[str] = set()
    routed_trunks: set[str] = set()
    for route in routes:
        product_key = str(route["product"])
        gateway = str(route.get("gateway"))
        control_plane = str(route.get("controlPlane"))
        route_panels = set(route.get("panels") or [])
        route_trunks = set(route.get("trunks") or [])
        _require(
            gateway in REQUIRED_GATEWAYS, f"{product_key} route has unknown gateway"
        )
        _require(
            control_plane in REQUIRED_CONTROL_PLANES,
            f"{product_key} route has unknown control plane",
        )
        _require(
            bool(route_panels) and route_panels <= REQUIRED_PANELS,
            f"{product_key} route has unknown or empty panels",
        )
        _require(
            bool(route_trunks) and route_trunks <= REQUIRED_TRUNKS,
            f"{product_key} route has unknown or empty trunks",
        )
        _require(
            route.get("linkedSignals") == product_map[product_key].get("eventTopics"),
            f"{product_key} route signals must exactly match product EventBus topics",
        )
        routed_gateways.add(gateway)
        routed_planes.add(control_plane)
        routed_panels.update(route_panels)
        routed_trunks.update(route_trunks)
    _require(routed_gateways == REQUIRED_GATEWAYS, "one or more gateways are orphaned")
    _require(
        routed_planes == REQUIRED_CONTROL_PLANES,
        "one or more control planes are orphaned",
    )
    _require(
        routed_panels == REQUIRED_PANELS, "one or more control panels are orphaned"
    )
    _require(
        routed_trunks == REQUIRED_TRUNKS, "one or more transport trunks are orphaned"
    )

    toggle_count = 0
    for product in products:
        key = str(product["key"])
        _require(
            product.get("inherits") == "sharedIntegration",
            f"{key} must inherit sharedIntegration",
        )
        _require(bool(product.get("panels")), f"{key} must expose at least one panel")
        for service_ref in product.get("serviceRefs") or []:
            _require(
                service_ref in inventory_keys,
                f"{key} references unknown service {service_ref}",
            )
        for topic in product.get("eventTopics") or []:
            _require(
                topic in topics, f"{key} references unknown EventBus topic {topic}"
            )
        seen_toggles: set[str] = set()
        for toggle in product.get("toggles") or []:
            toggle_count += 1
            toggle_key = str(toggle.get("key"))
            _require(
                toggle_key and toggle_key not in seen_toggles,
                f"{key} has duplicate or empty toggle {toggle_key}",
            )
            seen_toggles.add(toggle_key)
            mode = toggle.get("mode")
            _require(
                mode in ALLOWED_TOGGLE_MODES,
                f"{key}.{toggle_key} has invalid mode {mode}",
            )
            if toggle.get("financial") is True:
                _require(
                    toggle.get("autonomous") is False,
                    f"{key}.{toggle_key} financial control must set autonomous=false",
                )
            if key in HUMAN_OPERATOR_PRODUCTS and mode != "STATUS":
                _require(
                    toggle.get("autonomous") is False,
                    f"{key}.{toggle_key} human operator control must set autonomous=false",
                )
            if toggle_key in BPM_TOGGLES:
                _require(
                    mode == "BPM_APPROVAL", f"{key}.{toggle_key} must use BPM approval"
                )

    result = {
        "valid": True,
        "schema": document["schema"],
        "products": len(products),
        "toggles": toggle_count,
        "trunks": len(required_trunks),
        "controlRoutes": len(routes),
        "clientSurfaces": len(surfaces),
        "integrations": integration_count,
        "serviceReferences": len(
            {ref for product in products for ref in product.get("serviceRefs") or []}
        ),
        "observedSoftware": expected_counts,
        "physicalEquipmentStatus": physical["status"],
    }
    if include_readiness:
        result.update(
            {
                "validationScope": "STRUCTURAL_ONLY",
                "structuralValid": True,
                "equipmentReady": False,
                "equipmentBlockingReasons": [physical["status"]],
            }
        )
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--repo-root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    args = parser.parse_args()
    print(
        json.dumps(
            validate(args.repo_root.resolve(), include_readiness=True), sort_keys=True
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
