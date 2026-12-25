"""
GlobalPipelinesOrchestrator
===========================
The single, unified, transparent control surface for the KoreNet sovereign
financial operating system. It COMPOSES the already-real
``SovereignStackUnifiedOrchestrator`` (the 13 core cycles: migrations,
topology, aiml, hydration, ledger merge/ULL sync, uetr, uv sync, rails,
account unification, settlement finalisation, reconciliation, ledger truth,
instrument validation) and adds the additional sovereign domains requested
for the final go-live end state:

  * cards            — card issuance / ledger / switch (read/reconcile probe)
    * payment_evidence_ingestion — hash-verified, read-only payment evidence
                                             consolidation and operational-ingestion gate reporting
  * trading          — algorithmic trading platform (read/reconcile probe)
  * smart_contracts  — on-chain contract orchestration availability probe
  * ml_feedback      — ML training / feedback loop (the one true gap; runs the
                       feedback cycle when the real pipeline exposes it, else
                       SKIPPED — never faked)
  * benjii_ecosystem — Benjii ecosystem launch bridge (mesh fan-in/fan-out)
  * kcm1             — Bryan's KCM1 launch surface (availability probe)
  * african_deploy   — African complete deployment (tenant + treasury + switch)
  * control_plane    — control-plane / config reconciliation probe
  * kore_orchestrator — KoreOrchestrator availability + kill-switch posture
  * node_desk        — USETTL node-desk reconciliation: member registry,
                       signed pairing manifests, desk inventory (read-only)
  * pipelines        — Pipeline Project operational-topology cycle report
                       (per-domain light state; never claims unverified greens)
                       plus a canonical CI/CD pipeline-definition census
  * rails            — banking-rail surface: rail_dispatcher/account registry
                       import probe + connector census + full BankingRailType
                       enumeration (read-only)
  * treasury_vault_payroll — PROPOSE-ONLY. Reconciles card vault / insurance
                       vault / escrow / Lloyds vault funding status and payroll
                       readiness and EMITS GATED-RUNBOOK PROPOSALS. It NEVER
                       moves money; every funding / payroll execution remains a
                       separate human-gated runbook (signed envelope + exact
                       confirmation phrase + PNR preflight + quorum).

MACHINE LAW (non-negotiable, enforced here):
  * Ships UN-ARMED. ``live_effect`` defaults False and this module never sets
    it True. Only a human, out-of-band via the gated runbook executor, may arm.
  * No direct financial execution. The treasury/vault/payroll domain is
    PROPOSE_ONLY in shadow and ARMED (dispatch intents) under ``live_effect``
    per owner directive 2026-11-26 — but it can never itself fund a vault or
    run payroll. Every movement stays behind the runbook executor gates:
    exact confirmation phrase + PNR preflight Armed + kill-switch clear +
    RS256 approval envelope + quorum.
  * Fail-closed. A missing/unimportable domain is reported ``SKIPPED``; it is
    never fabricated as success.
  * Transparent. Every cycle emits a LICK-signed, correlation-id-tagged
    evidence record to the EventBus (best-effort).

Environment variables (shared with the core orchestrator):
  LICK_HMAC_KEY, SERVICE_BUS_NAMESPACE_FQDN, SOVEREIGN_ORCHESTRATOR_CYCLE_S,
  GLOBALPIPELINES_LIVE_EFFECT (must be the literal "true" to even *consider*
  live effect on non-money domains; ships unset => shadow).
"""

from __future__ import annotations

import asyncio
import hashlib
import importlib
import json
import logging
import os
import time
import uuid
from collections import Counter
from pathlib import Path
from typing import Any, Protocol

import yaml

from korenet_infrastructure.orchestration.sovereign_stack_unified_orchestrator import (
    CycleResult,
    SovereignStackUnifiedOrchestrator,
    _correlation_id,
    _now_iso,
)
from korenet_infrastructure.services.virtual_card_readiness_verification import (
    EmployeeHashBinding,
    LicensedProviderVirtualCardRecord,
    ReadinessVerificationPolicy,
    VirtualCardReadinessVerificationError,
    VirtualCardReadinessVerificationService,
)

logger = logging.getLogger(__name__)


class PipelineStateStore(Protocol):
    async def persist(self, snapshot: dict[str, Any]) -> None: ...


# Money-movement domains. Shadow mode (live_effect=false): PROPOSE-ONLY — the
# cycle names the gated runbook a human must confirm. Armed mode
# (live_effect=true, owner directive 2026-11-26): the cycle emits ARMED
# dispatch intents each cycle — it still cannot move money itself; every
# execution remains gated by the runbook executor (exact confirmation phrase +
# PNR preflight Armed + kill-switch clear + RS256 approval envelope + quorum).
GATED_TREASURY_RUNBOOKS: dict[str, str] = {
    "card_vault": "RB-KRN-VAULT-FUND-001",
    "insurance_vault": "RB-KRN-VAULT-FUND-001",
    "escrow_vault": "RB-KRN-VAULT-FUND-001",
    "lloyds_vault": "RB-KRN-VAULT-FUND-001",
    "emergency_payroll": "RB-EMERGENCY-PAYROLL-NEW-RUN-T0",
}

PIPELINE_PROJECT_DOMAIN_MAP_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "pipeline-project-domain-map.yaml"
)
PIPELINE_PROJECT_PLANNING_RECORD_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "pipeline-project-m365.json"
)
OMEGAFINAL_PRODUCT_FABRIC_PATH = (
    Path(__file__).resolve().parents[2]
    / "services"
    / "shared"
    / "omegafinal_product_fabric.v1.json"
)
OMEGAFINAL_SOFTWARE_INVENTORY_PATH = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "fleet"
    / "omegafinal-observed-software-inventory.v1.json"
)
PIPELINE_PROJECT_TREASURY_PROPOSAL_PATH = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "treasury"
    / "pipeline-project-treasury.proposal.yaml"
)
MASTER_TREASURY_REGISTRY_PATH = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "treasury"
    / "treasury-accounts-global.yaml"
)
USETTL_MEMBER_ROOTS_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "usettl" / "member-bank-roots.json"
)
USETTL_PAIRING_MANIFESTS_DIR = (
    Path(__file__).resolve().parents[2] / "config" / "usettl" / "pairing-manifests"
)
USETTL_PAIRING_ADDENDUMS_DIR = (
    Path(__file__).resolve().parents[2] / "config" / "usettl" / "pairing-addendums"
)
NODE_DESK_INVENTORY_PATH = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "omega-master-directive"
    / "fleet"
    / "node-desk-inventory.json"
)
BANKING_RAILS_DIR = (
    Path(__file__).resolve().parents[2] / "korenet_infrastructure" / "banking_rails"
)
KORE_ORCHESTRATOR_MODULE = "korenet_infrastructure.sovereign.kore_orchestrator"
DESK_AGENT_MANIFESTS_DIR = Path(__file__).resolve().parents[2] / ".github" / "agents"
AZURE_PIPELINES_DIR = Path(__file__).resolve().parents[2] / ".azure" / "pipelines"


def _pairing_manifest_bank_node_id(manifest: dict[str, Any]) -> str | None:
    """Return the manifest bank node id across base and addendum schemas."""

    top_level = manifest.get("bankNodeId")
    bank = manifest.get("bank")
    nested = bank.get("bankNodeId") if isinstance(bank, dict) else None
    if top_level and nested and top_level != nested:
        raise ValueError("top-level bankNodeId does not match bank.bankNodeId")
    value = top_level or nested
    return str(value) if value else None


def _validate_pairing_manifest_file(path: Path, repo_root: Path) -> str:
    """Validate one USETTL pairing artifact and return its artifact kind.

    Base pairing manifests carry ``bankNodeId`` at the top level. Activation
    addenda intentionally use the bank-signature document schema
    (``bank.bankNodeId`` plus ``baseManifestRef``) and must bind back to the
    referenced base manifest rather than being forced into the base schema.
    """

    manifest = json.loads(path.read_text(encoding="utf-8"))
    pairing_id = manifest.get("pairingId")
    bank_node_id = _pairing_manifest_bank_node_id(manifest)
    if not pairing_id or not bank_node_id:
        raise ValueError("manifest missing pairingId/bankNodeId")

    document_type = manifest.get("documentType")
    if document_type is None:
        return "base_manifest"
    if document_type != "USETTL_PAIRING_ACTIVATION_ADDENDUM":
        raise ValueError(f"unsupported pairing documentType: {document_type}")

    missing = [
        key
        for key in ("baseManifestRef", "signatureState", "bank")
        if not manifest.get(key)
    ]
    if missing:
        raise ValueError("activation addendum missing " + "/".join(missing))

    base_ref = manifest["baseManifestRef"]
    if not isinstance(base_ref, str) or not base_ref.strip():
        raise ValueError("activation addendum baseManifestRef is empty")
    root = repo_root.resolve()
    base_path = (root / base_ref).resolve()
    try:
        base_path.relative_to(root)
    except ValueError as exc:
        raise ValueError(
            "activation addendum baseManifestRef escapes repo root"
        ) from exc
    if not base_path.is_file():
        raise ValueError(f"activation addendum base manifest missing: {base_ref}")

    base_manifest = json.loads(base_path.read_text(encoding="utf-8"))
    if base_manifest.get("pairingId") != pairing_id:
        raise ValueError("activation addendum pairingId does not match base manifest")
    if base_manifest.get("bankNodeId") != bank_node_id:
        raise ValueError("activation addendum bankNodeId does not match base manifest")
    return "activation_addendum"


_REQUIRED_PIPELINE_PROJECT_OWNERSHIP: dict[str, list[str]] = {
    "Payroll": ["KCM1", "KCM2", "NCD"],
    "Cards": ["CRM"],
    "KoreBank": ["CRM", "KCM1", "KCM2", "Trading", "NCD"],
    "Benefits": ["CRM"],
    "Insurance": ["CRM"],
    "Security": ["Compliance"],
    "Trading": ["Trading"],
}

_REQUIRED_PIPELINE_PROJECT_PACKAGES: dict[str, list[str]] = {
    "payroll_website_korebank_cloud": [
        "CRM",
        "KCM1",
        "KCM2",
        "Trading",
        "NCD",
    ],
    "crm_and_ncd_package": ["CRM", "NCD"],
    "swift_treasury_compliance_security_package": [
        "SWIFT",
        "Treasury",
        "Compliance",
    ],
    "kcm_package": ["KCM1", "KCM2"],
    "trading_package": ["Trading"],
    "pog_package": [],
}

_REQUIRED_PIPELINE_PROJECT_PLANNING_ROUTES: dict[str, list[str]] = {
    **_REQUIRED_PIPELINE_PROJECT_PACKAGES,
    "payroll_website_korebank_cloud": ["KCM1", "KCM2", "NCD"],
}


def _load_pipeline_project_domain_map(path: Path) -> dict[str, Any]:
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise RuntimeError(f"Pipeline Project domain map unavailable: {exc}") from exc

    if not isinstance(payload, dict):
        raise RuntimeError("Pipeline Project domain map must be a YAML object")
    if payload.get("schema") != "korenet.pipeline-project-domain-map/v1":
        raise RuntimeError("Pipeline Project domain map schema is unsupported")

    domains = payload.get("domains")
    if not isinstance(domains, list) or "Security" in domains:
        raise RuntimeError(
            "Pipeline Project domains must group Security under Compliance"
        )

    ownership = payload.get("ownership")
    if not isinstance(ownership, dict):
        raise RuntimeError("Pipeline Project ownership map is missing")
    for subject, expected_domains in _REQUIRED_PIPELINE_PROJECT_OWNERSHIP.items():
        if ownership.get(subject) != expected_domains:
            raise RuntimeError(
                f"Pipeline Project ownership drift for {subject}: "
                f"expected {expected_domains}"
            )

    packages = payload.get("packages")
    if not isinstance(packages, dict):
        raise RuntimeError("Pipeline Project package map is missing")
    for package, expected_domains in _REQUIRED_PIPELINE_PROJECT_PACKAGES.items():
        package_config = packages.get(package)
        if (
            not isinstance(package_config, dict)
            or package_config.get("owningDomains") != expected_domains
        ):
            raise RuntimeError(
                f"Pipeline Project package drift for {package}: "
                f"expected {expected_domains}"
            )

    return payload


def _project_pipeline_project_operational_topology(
    domain_map: dict[str, Any], planning_record: dict[str, Any]
) -> dict[str, Any]:
    domains = domain_map["domains"]
    configured = domain_map.get("operationalTopology")
    if not isinstance(configured, list) or len(configured) != len(domains):
        raise RuntimeError(
            "Pipeline Project operational topology must bind every domain"
        )

    verification = planning_record["verification"]
    planning_domains = planning_record.get("domains")
    if not isinstance(planning_domains, dict):
        raise RuntimeError("Pipeline Project planning domains are missing")
    projected: list[dict[str, Any]] = []
    seen_domains: set[str] = set()
    seen_trunks: set[str] = set()
    for item in configured:
        if not isinstance(item, dict):
            raise RuntimeError("Pipeline Project topology entries must be objects")
        domain = item.get("domain")
        trunk_id = item.get("trunkId")
        datasource = item.get("datasource")
        signal = item.get("signal")
        evidence_key = item.get("evidenceKey")
        if domain not in domains or domain in seen_domains:
            raise RuntimeError(f"Pipeline Project topology domain drift: {domain}")
        if not isinstance(trunk_id, str) or not trunk_id or trunk_id in seen_trunks:
            raise RuntimeError(f"Pipeline Project topology trunk drift: {trunk_id}")
        if not isinstance(datasource, dict) or not isinstance(signal, dict):
            raise RuntimeError(
                f"Pipeline Project topology binding missing for {domain}"
            )
        expected_datasource = {
            "sourceRef": "config/pipeline-project-m365.json",
            "recordPath": f"domains.{domain}",
        }
        if datasource != expected_datasource or domain not in planning_domains:
            raise RuntimeError(f"Pipeline Project datasource drift for {domain}")
        if (
            signal.get("type") not in {"https", "kubernetes-service"}
            or not isinstance(signal.get("target"), str)
            or not signal["target"]
        ):
            raise RuntimeError(f"Pipeline Project signal missing for {domain}")
        if evidence_key not in verification or not isinstance(
            verification[evidence_key], bool
        ):
            raise RuntimeError(
                f"Pipeline Project evidence key unsupported for {domain}: {evidence_key}"
            )

        verified = verification[evidence_key]
        projected.append(
            {
                "domain": domain,
                "trunk_id": trunk_id,
                "datasource": datasource,
                "signal": signal,
                "evidence_key": evidence_key,
                "verification_state": "VERIFIED" if verified else "NOT_VERIFIED",
                "light": "GREEN" if verified else "AMBER",
            }
        )
        seen_domains.add(domain)
        seen_trunks.add(trunk_id)

    if seen_domains != set(domains):
        missing = sorted(set(domains) - seen_domains)
        raise RuntimeError(f"Pipeline Project topology domains missing: {missing}")
    green = sum(item["light"] == "GREEN" for item in projected)
    return {
        "status": "VERIFIED" if green == len(projected) else "CONFIGURED_UNVERIFIED",
        "trunk_count": len(projected),
        "green_count": green,
        "amber_count": len(projected) - green,
        "red_count": 0,
        "trunks": projected,
    }


def load_pipeline_project_operational_topology() -> dict[str, Any]:
    domain_map = _load_pipeline_project_domain_map(PIPELINE_PROJECT_DOMAIN_MAP_PATH)
    planning_record = _load_pipeline_project_planning_record(
        PIPELINE_PROJECT_PLANNING_RECORD_PATH, domain_map
    )
    return _project_pipeline_project_operational_topology(domain_map, planning_record)


def _read_yaml_object(path: Path, label: str) -> dict[str, Any]:
    try:
        payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise RuntimeError(f"{label} unavailable: {exc}") from exc
    if not isinstance(payload, dict):
        raise RuntimeError(f"{label} must be a YAML object")
    return payload


def _require_evidenced_verification_claims(
    payload: dict[str, Any], domain_map: dict[str, Any]
) -> None:
    """Fail closed unless every true verification flag is human-approved evidence.

    A flag may only be ``true`` when ``verificationEvidence[flag]`` names the
    exact set of topology domains bound to that flag, a receipt reference, a
    correlation id and the approving human. Flags with no bound trunk can never
    be claimed. Non-boolean values are rejected.
    """
    verification = payload["verification"]
    evidence = payload.get("verificationEvidence", {})
    if not isinstance(evidence, dict):
        raise RuntimeError("Pipeline Project verificationEvidence must be an object")
    bound: dict[str, set[str]] = {}
    for item in domain_map.get("operationalTopology") or []:
        if isinstance(item, dict) and isinstance(item.get("evidenceKey"), str):
            bound.setdefault(item["evidenceKey"], set()).add(item.get("domain"))
    for key, value in verification.items():
        if not isinstance(value, bool):
            raise RuntimeError(f"Pipeline Project verification flag not boolean: {key}")
    for key in evidence:
        if verification.get(key) is not True:
            raise RuntimeError(
                f"Pipeline Project evidence supplied for unclaimed flag: {key}"
            )
    for key, value in verification.items():
        if value is False:
            continue
        record = evidence.get(key)
        if not isinstance(record, dict) or key not in bound:
            raise RuntimeError("Pipeline Project cannot claim unverified readiness")
        domains = record.get("domains")
        if not isinstance(domains, list) or set(domains) != bound[key] or len(domains) != len(bound[key]):
            raise RuntimeError(f"Pipeline Project evidence domain drift for {key}")
        receipt = record.get("receiptRef")
        approver = record.get("approvedBy")
        try:
            uuid.UUID(str(record.get("correlationId")))
        except ValueError as exc:
            raise RuntimeError(f"Pipeline Project evidence correlationId invalid for {key}") from exc
        if (
            not isinstance(receipt, str)
            or not receipt.startswith("config/")
            or not receipt.endswith(".json")
            or not isinstance(approver, str)
            or "@" not in approver
            or not isinstance(record.get("approvedAtUtc"), str)
            or not isinstance(record.get("scope"), str)
            or not record["scope"].strip()
        ):
            raise RuntimeError(f"Pipeline Project evidence incomplete for {key}")


def _load_pipeline_project_planning_record(
    path: Path, domain_map: dict[str, Any]
) -> dict[str, Any]:
    try:
        raw = path.read_bytes()
        payload = json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(
            f"Pipeline Project planning record unavailable: {exc}"
        ) from exc
    if not isinstance(payload, dict):
        raise RuntimeError("Pipeline Project planning record must be a JSON object")

    record = domain_map.get("planningRecord")
    if not isinstance(record, dict):
        raise RuntimeError("Pipeline Project planningRecord binding is missing")
    if record.get("sourceFile") != "config/pipeline-project-m365.json":
        raise RuntimeError("Pipeline Project planningRecord sourceFile is unsupported")
    if hashlib.sha256(raw).hexdigest() != record.get("sha256"):
        raise RuntimeError(
            "Pipeline Project planning record hash does not match the map"
        )
    if payload.get("project") != "PipelineProject":
        raise RuntimeError("Pipeline Project planning record project is unsupported")
    if payload.get("version") != record.get("version"):
        raise RuntimeError("Pipeline Project planning record version drift")
    if payload.get("status") != "planning" or record.get("status") != "planning":
        raise RuntimeError("Pipeline Project planning record must remain planning")

    authority = payload.get("authority")
    expected_authority = {
        "humanGovernanceRetained": True,
        "aiApprovalAuthority": False,
        "aiBlockingAuthority": False,
        "aiFinancialAuthority": False,
        "aiLegalAuthority": False,
    }
    if authority != expected_authority:
        raise RuntimeError("Pipeline Project authority boundary drift")

    verification = payload.get("verification")
    if not isinstance(verification, dict) or not verification:
        raise RuntimeError("Pipeline Project verification boundary is missing")
    _require_evidenced_verification_claims(payload, domain_map)

    routing = payload.get("orchestratorRouting")
    if not isinstance(routing, dict):
        raise RuntimeError("Pipeline Project orchestrator routing is missing")
    for package, expected_domains in _REQUIRED_PIPELINE_PROJECT_PLANNING_ROUTES.items():
        if package == "pog_package":
            continue
        if routing.get(package) != expected_domains:
            raise RuntimeError(f"Pipeline Project planning routing drift for {package}")
    if (
        payload.get("payrollOwnership")
        != _REQUIRED_PIPELINE_PROJECT_OWNERSHIP["Payroll"]
    ):
        raise RuntimeError("Pipeline Project planning payroll ownership drift")

    equipment = payload.get("equipmentFleetFabric")
    if (
        not isinstance(equipment, dict)
        or equipment.get("architectureReference") != "VERIFIED"
    ):
        raise RuntimeError(
            "Pipeline Project equipment architecture reference is missing"
        )
    if any(
        value != "NOT_VERIFIED"
        for key, value in equipment.items()
        if key != "architectureReference"
    ):
        raise RuntimeError("Pipeline Project equipment evidence boundary drift")
    return payload


def _load_pipeline_omegafinal_evidence(
    contract_path: Path,
    inventory_path: Path,
    planning_record: dict[str, Any],
) -> dict[str, Any]:
    try:
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
        inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(
            f"Pipeline Project OmegaFinal evidence unavailable: {exc}"
        ) from exc
    if (
        not isinstance(contract, dict)
        or contract.get("schema") != "korenet.omegafinal-product-fabric/v1"
    ):
        raise RuntimeError("Pipeline Project OmegaFinal contract is invalid")
    if (
        not isinstance(inventory, dict)
        or inventory.get("schema")
        != "korenet.omegafinal-observed-software-inventory/v1"
    ):
        raise RuntimeError("Pipeline Project OmegaFinal software inventory is invalid")

    omega = planning_record.get("omegaFinal")
    if not isinstance(omega, dict):
        raise RuntimeError("Pipeline Project OmegaFinal binding is missing")
    if omega.get("contractRef") != "services/shared/omegafinal_product_fabric.v1.json":
        raise RuntimeError("Pipeline Project OmegaFinal contract reference drift")
    if (
        omega.get("observedSoftwareInventoryRef")
        != "config/fleet/omegafinal-observed-software-inventory.v1.json"
    ):
        raise RuntimeError("Pipeline Project OmegaFinal inventory reference drift")

    inventory_without_hash = dict(inventory)
    inventory_hash = inventory_without_hash.pop("payloadSha256", None)
    calculated_hash = hashlib.sha256(
        json.dumps(
            inventory_without_hash, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
    ).hexdigest()
    if inventory_hash != calculated_hash:
        raise RuntimeError(
            "Pipeline Project OmegaFinal inventory payload hash is invalid"
        )
    if omega.get("observedSoftwarePayloadSha256") != inventory_hash:
        raise RuntimeError("Pipeline Project OmegaFinal inventory hash binding drift")
    if omega.get("observedSoftwareCounts") != inventory.get("counts"):
        raise RuntimeError("Pipeline Project OmegaFinal inventory count drift")

    fabric = contract.get("equipmentAndSoftwareFabric")
    if not isinstance(fabric, dict):
        raise RuntimeError(
            "Pipeline Project OmegaFinal equipment/software fabric is missing"
        )
    software = fabric.get("softwareInventory") or {}
    physical = fabric.get("physicalEquipment") or {}
    if software.get("payloadSha256") != inventory_hash or software.get(
        "counts"
    ) != inventory.get("counts"):
        raise RuntimeError(
            "Pipeline Project OmegaFinal contract inventory binding drift"
        )
    if (
        physical.get("status") != "MISSING_AUTHORITATIVE_SOURCE"
        or physical.get("noFabrication") is not True
    ):
        raise RuntimeError(
            "Pipeline Project physical equipment boundary must fail closed"
        )
    if omega.get("physicalEquipmentStatus") != physical.get("status"):
        raise RuntimeError("Pipeline Project physical equipment status drift")
    if omega.get("missingSourceRequestCount") != len(
        physical.get("missingSourceRequests") or []
    ):
        raise RuntimeError("Pipeline Project missing-source request count drift")
    return {
        "status": omega["status"],
        "observed_software_payload_sha256": inventory_hash,
        "observed_software_counts": inventory["counts"],
        "captured_at_utc": inventory["capturedAtUtc"],
        "physical_equipment_status": physical["status"],
        "missing_source_requests": physical["missingSourceRequests"],
        "continuous_freshness_claimed": False,
    }


def _load_pipeline_treasury_proposal(
    path: Path,
    master_treasury_registry_path: Path,
    domain_map: dict[str, Any],
) -> dict[str, Any]:
    proposal = _read_yaml_object(path, "Pipeline Project treasury proposal")
    if (
        proposal.get("schema")
        != "korenet.pipeline-project.treasury-registration-proposal/v1"
    ):
        raise RuntimeError("Pipeline Project treasury proposal schema is unsupported")

    registration = domain_map.get("treasuryRegistration")
    if not isinstance(registration, dict):
        raise RuntimeError("Pipeline Project treasury registration is missing")
    expected_identity = {
        "project": "Pipeline Project",
        "domain": "Treasury",
        "koreId": "KORE-PIPELINE-TREASURY-20260805-001",
        "vaultId": "VAULT-PIPELINE-TREASURY-20260805-001",
    }
    for field, expected in expected_identity.items():
        if registration.get(field) != expected or proposal.get(field) != expected:
            raise RuntimeError(
                f"Pipeline Project treasury {field} must be {expected!r}"
            )
    allowed_registration_states = {
        "DECLARED_NOT_INDEPENDENTLY_VERIFIED",
        "ADOPTED_CONTROL_REFERENCE",
    }
    if (
        registration.get("registrationState") not in allowed_registration_states
        or proposal.get("registrationState") not in allowed_registration_states
    ):
        raise RuntimeError("Pipeline Project treasury registrationState is unsupported")
    if registration.get("registrationState") != proposal.get("registrationState"):
        raise RuntimeError(
            "Pipeline Project treasury registrationState must match between map and proposal"
        )
    if (
        registration.get("configRef")
        != "config/treasury/pipeline-project-treasury.proposal.yaml"
    ):
        raise RuntimeError("Pipeline Project treasury configRef is unsupported")
    if proposal.get("status") not in {
        "PROPOSED",
        "ADOPTED_CONTROL_REFERENCE",
    }:
        raise RuntimeError(
            "Pipeline Project treasury status must remain PROPOSED or ADOPTED_CONTROL_REFERENCE"
        )
    if proposal.get("treasuryType") != "PERPETUAL_SOVEREIGN_TREASURY":
        raise RuntimeError(
            "Pipeline Project treasury must declare PERPETUAL_SOVEREIGN_TREASURY"
        )

    master_registry = _read_yaml_object(
        master_treasury_registry_path, "Master Treasury registry"
    )
    master_treasury = master_registry.get("masterTreasury")
    if not isinstance(master_treasury, dict):
        raise RuntimeError("Master Treasury registry is missing masterTreasury")
    mirror = proposal.get("mirror")
    if not isinstance(mirror, dict) or mirror.get("mode") != "CONTROL_POSTURE_ONLY":
        raise RuntimeError(
            "Pipeline Project treasury mirror must be CONTROL_POSTURE_ONLY"
        )
    mirrored_fields = {
        "sourceVaultId": master_treasury.get("vaultId"),
        "baseCurrency": master_treasury.get("baseCurrency"),
        "multiSigRequired": master_treasury.get("multiSigRequired"),
        "multiSigThreshold": master_treasury.get("multiSigThreshold"),
    }
    for field, expected in mirrored_fields.items():
        if mirror.get(field) != expected:
            raise RuntimeError(
                f"Pipeline Project treasury mirror {field} must match Master Treasury"
            )
    if mirror.get("signerAuthorityCopied") is not False:
        raise RuntimeError("Pipeline Project treasury cannot copy signer authority")
    if mirror.get("balanceCopied") is not False:
        raise RuntimeError("Pipeline Project treasury cannot copy a balance")

    sync = proposal.get("masterVaultSync")
    if not isinstance(sync, dict):
        raise RuntimeError("Pipeline Project Master Vault sync proposal is missing")
    if sync.get("requested") is not True:
        raise RuntimeError(
            "Pipeline Project Master Vault sync must be explicitly requested"
        )
    if sync.get("masterVaultId") != master_treasury.get("vaultId"):
        raise RuntimeError(
            "Pipeline Project Master Vault ID must match Master Treasury"
        )
    if sync.get("status") not in {"PROPOSED_NOT_EXECUTED", "ADOPTED_NOT_EXECUTED"}:
        raise RuntimeError("Pipeline Project Master Vault sync must remain unexecuted")
    if sync.get("synchronizedAt") is not None:
        raise RuntimeError(
            "Pipeline Project Master Vault sync cannot claim a timestamp"
        )

    lifecycle = proposal.get("lifecycle")
    if not isinstance(lifecycle, dict) or lifecycle.get("perpetual") is not True:
        raise RuntimeError("Pipeline Project treasury must be perpetual")
    if lifecycle.get("initializationStatus") != "NOT_EXECUTED":
        raise RuntimeError(
            "Pipeline Project treasury initialization must remain unexecuted"
        )

    execution = proposal.get("execution")
    if not isinstance(execution, dict):
        raise RuntimeError("Pipeline Project treasury execution posture is missing")
    forbidden_true_fields = (
        "enabled",
        "movementExecuted",
        "fundingExecuted",
        "vaultCreatedByThisProposal",
        "registrationWrittenByThisProposal",
    )
    if any(execution.get(field) is not False for field in forbidden_true_fields):
        raise RuntimeError(
            "Pipeline Project treasury proposal cannot execute or register"
        )

    balance_evidence = proposal.get("balanceEvidence")
    if (
        not isinstance(balance_evidence, dict)
        or balance_evidence.get("status") != "UNAVAILABLE"
    ):
        raise RuntimeError("Pipeline Project treasury balance must remain unavailable")
    if balance_evidence.get("amount") is not None:
        raise RuntimeError("Pipeline Project treasury proposal cannot assert a balance")

    return proposal


class GlobalPipelinesOrchestrator:
    """Unified, transparent, shadow-first sovereign control surface.

    Composes the core SovereignStackUnifiedOrchestrator and layers the
    additional sovereign domains. Ships un-armed and fail-closed. Money
    domains are propose-only in shadow and armed-gated under live_effect.
    """

    def __init__(
        self,
        core: SovereignStackUnifiedOrchestrator | None = None,
        card_attestation_path: Path | None = None,
        payment_evidence_paths: dict[str, Path] | None = None,
        state_store: PipelineStateStore | None = None,
        pipeline_project_map_path: Path | None = None,
        pipeline_project_planning_record_path: Path | None = None,
        omegafinal_product_fabric_path: Path | None = None,
        omegafinal_software_inventory_path: Path | None = None,
        pipeline_treasury_proposal_path: Path | None = None,
        master_treasury_registry_path: Path | None = None,
    ) -> None:
        self._core = core or SovereignStackUnifiedOrchestrator()
        # Shadow by default. When true, money domains emit armed dispatch
        # intents; execution still requires the runbook executor gates.
        self._live_effect = os.environ.get("GLOBALPIPELINES_LIVE_EFFECT", "") == "true"
        self._cycle_s = int(os.environ.get("SOVEREIGN_ORCHESTRATOR_CYCLE_S", "60"))
        self._lick_key = self._core._lick_key  # reuse the core's sealing key
        self._running = False
        self._cycle_count = 0
        self._last_results: dict[str, CycleResult] = {}
        self._last_publish_error: str | None = None
        self._state_store = state_store
        self._last_persistence_error: str | None = None
        self._persisted_once = False
        self._last_persisted_cycle: int | None = None
        self._card_attestation_path = card_attestation_path or Path(
            os.environ.get(
                "GLOBALPIPELINES_CARD_ATTESTATION_PATH",
                Path(__file__).resolve().parents[2]
                / "artifacts"
                / "virtual_card_readiness"
                / "2026-05"
                / "emergency_payroll_virtual_cards_attestation_payload.json",
            )
        )
        self._repo_root = Path(__file__).resolve().parents[2]
        self._payment_evidence_paths = (
            payment_evidence_paths
            if payment_evidence_paths is not None
            else {
                key: Path(value)
                for key, value in {
                    "cis": os.environ.get("GLOBALPIPELINES_CIS_PATH", ""),
                    "bank_confirmation": os.environ.get(
                        "GLOBALPIPELINES_BANK_CONFIRMATION_PATH", ""
                    ),
                    "payment_pack_refresh": os.environ.get(
                        "GLOBALPIPELINES_PAYMENT_PACK_PATH", ""
                    ),
                }.items()
                if value
            }
        )
        self._payment_evidence_enabled = os.environ.get(
            "GLOBALPIPELINES_PAYMENT_EVIDENCE_ENABLED", ""
        ).lower() == "true" or bool(self._payment_evidence_paths)
        self._teams_webhook_url = os.environ.get("TEAMS_WEBHOOK_URL", "").strip()
        self._pipeline_project_map_path = (
            pipeline_project_map_path or PIPELINE_PROJECT_DOMAIN_MAP_PATH
        )
        self._pipeline_project_map = _load_pipeline_project_domain_map(
            self._pipeline_project_map_path
        )
        self._pipeline_project_planning_record = _load_pipeline_project_planning_record(
            pipeline_project_planning_record_path
            or PIPELINE_PROJECT_PLANNING_RECORD_PATH,
            self._pipeline_project_map,
        )
        self._pipeline_project_operational_topology = (
            _project_pipeline_project_operational_topology(
                self._pipeline_project_map,
                self._pipeline_project_planning_record,
            )
        )
        self._pipeline_omegafinal_evidence = _load_pipeline_omegafinal_evidence(
            omegafinal_product_fabric_path or OMEGAFINAL_PRODUCT_FABRIC_PATH,
            omegafinal_software_inventory_path or OMEGAFINAL_SOFTWARE_INVENTORY_PATH,
            self._pipeline_project_planning_record,
        )
        self._pipeline_treasury_proposal = _load_pipeline_treasury_proposal(
            pipeline_treasury_proposal_path or PIPELINE_PROJECT_TREASURY_PROPOSAL_PATH,
            master_treasury_registry_path or MASTER_TREASURY_REGISTRY_PATH,
            self._pipeline_project_map,
        )

    def route_pipeline_subject(self, subject: str) -> tuple[str, ...]:
        """Resolve a Pipeline Project subject to its authoritative domains."""
        normalized = subject.strip().casefold()
        for configured_subject, domains in self._pipeline_project_map[
            "ownership"
        ].items():
            if configured_subject.casefold() == normalized:
                return tuple(domains)
        raise KeyError(f"unknown Pipeline Project subject: {subject}")

    def route_pipeline_package(self, package: str) -> tuple[str, ...]:
        """Resolve a carry-forward package to its authoritative domains."""
        package_config = self._pipeline_project_map["packages"].get(package)
        if not isinstance(package_config, dict):
            raise KeyError(f"unknown Pipeline Project package: {package}")
        return tuple(package_config["owningDomains"])

    # ------------------------------------------------------------------ #
    #  Availability-probe helper (shadow-safe: import only, no side effects)
    # ------------------------------------------------------------------ #
    def _probe(self, domain: str, module_candidates: list[str]) -> CycleResult:
        """Verify a domain's real integration module is importable.

        Shadow-safe: it imports the module (no side-effecting call), so it can
        never move money or mutate state. Reports OK (available) or SKIPPED
        (integration point not present) — never a fabricated success.
        """
        result = CycleResult(domain, _correlation_id(), _now_iso())
        found: str | None = None
        for name in module_candidates:
            try:
                importlib.import_module(name)
                found = name
                break
            except ModuleNotFoundError:
                continue
            except Exception as exc:  # import-time error in a real module
                result.status = "WARN"
                result.errors.append(f"{name}: {exc}")
                logger.warning("[%s] import error in %s: %s", domain, name, exc)
        if found:
            result.items_processed = 1
            result.status = "OK"
        elif result.status == "OK":  # nothing found, no import errors
            result.status = "SKIPPED"
            result.errors.append("no integration module present")
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  Additional sovereign domains                                        #
    # ------------------------------------------------------------------ #
    async def _cycle_cards(self) -> CycleResult:
        """Verify every issuer-attested card without issuing or funding cards."""
        result = CycleResult("cards", _correlation_id(), _now_iso())
        try:
            payload = json.loads(
                self._card_attestation_path.read_text(encoding="utf-8")
            )
            cards = payload.get("cards")
            if not isinstance(cards, list) or not cards:
                raise ValueError("card attestation payload contains no card records")

            service = VirtualCardReadinessVerificationService()
            ready = 0
            failure_counts: Counter[str] = Counter()
            for entry in cards:
                if not isinstance(entry, dict):
                    raise ValueError("card attestation entry must be an object")
                record = LicensedProviderVirtualCardRecord.from_mapping(
                    entry.get("cardRecord") or {}
                )
                employee = EmployeeHashBinding.from_mapping(
                    entry.get("employeeBinding") or {}
                )
                policy = ReadinessVerificationPolicy.from_mapping(entry.get("policy"))
                try:
                    report = service.verify(
                        record,
                        employee,
                        policy=policy,
                        correlation_id=result.correlation_id,
                    )
                except VirtualCardReadinessVerificationError as exc:
                    failure_counts.update(exc.failure_reasons)
                    continue
                if report.overall_ready:
                    ready += 1
                else:
                    failure_counts.update(report.failure_reasons)

            result.items_processed = len(cards)
            result.status = "OK" if ready == len(cards) else "WARN"
            result.errors.append(f"issuer-attested cards ready: {ready}/{len(cards)}")
            result.errors.extend(
                f"{reason} ({count})"
                for reason, count in sorted(failure_counts.items())
            )
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
            result.status = "ERROR"
            result.errors.append(f"card readiness evidence unavailable: {exc}")
            logger.error("[cards] %s", exc)
        result.seal(self._lick_key)
        return result

    async def _cycle_payment_evidence_ingestion(self) -> CycleResult:
        """Consolidate and verify payment evidence; never write settlement state."""
        result = CycleResult(
            "payment_evidence_ingestion", _correlation_id(), _now_iso()
        )
        try:
            from korenet_infrastructure.reconciliation.payments_population import (
                build_repository_evidence_manifest,
            )
        except ImportError as exc:
            # Report the missing builder in both states: enabling the flag cannot
            # work without it, and readiness fails closed on an ERROR domain.
            result.status = "ERROR" if self._payment_evidence_enabled else "SKIPPED"
            result.errors.append(f"payment evidence ingestion is unavailable: {exc}")
            logger.error("[payment_evidence_ingestion] %s", exc)
            result.seal(self._lick_key)
            return result
        if not self._payment_evidence_enabled:
            result.status = "SKIPPED"
            result.errors.append(
                "payment evidence disabled; configure an approved read-only evidence mount"
            )
            result.seal(self._lick_key)
            return result
        try:
            manifest = build_repository_evidence_manifest(
                self._repo_root,
                "KORE-STB-C0DA407176EA",
                external_evidence_paths=self._payment_evidence_paths,
            )
            result.items_processed = len(manifest.files)
            result.status = (
                "READY" if manifest.ready_for_operational_ingestion else "BLOCKED"
            )
            result.errors.append(f"evidence files verified: {len(manifest.files)}")
            result.errors.extend(manifest.blockers)
        except (OSError, ValueError, TypeError) as exc:
            result.status = "ERROR"
            result.errors.append(f"payment evidence ingestion failed: {exc}")
            logger.error("[payment_evidence_ingestion] %s", exc)
        result.seal(self._lick_key)
        return result

    async def _cycle_trading(self) -> CycleResult:
        return self._probe(
            "trading",
            [
                "korenet_infrastructure.services.payment_algorithmic_trading_hub_r476",
                "korenet_infrastructure.services.payment_algorithmic_trading_manager_r476",
            ],
        )

    async def _cycle_smart_contracts(self) -> CycleResult:
        return self._probe(
            "smart_contracts",
            [
                "korenet_infrastructure.services.smart_contract_orchestrator",
                "korenet_infrastructure.services.blockchain_contract_orchestrator",
            ],
        )

    async def _cycle_ml_feedback(self) -> CycleResult:
        """ML training / feedback loop — the one genuine gap.

        Runs the real feedback cycle IF the ML pipeline exposes it; otherwise
        SKIPPED (honestly reported, not faked). Never fabricates a training run.
        """
        result = CycleResult("ml_feedback", _correlation_id(), _now_iso())
        try:
            ml = importlib.import_module(
                "korenet_infrastructure.services.ai_ml_pipeline_orchestrator"
            )
            pipeline = ml.AiMlPipelineOrchestrator()
            feedback = getattr(pipeline, "run_feedback_cycle", None)
            if feedback is None:
                result.status = "SKIPPED"
                result.errors.append(
                    "AiMlPipelineOrchestrator has no run_feedback_cycle "
                    "(GRU/feedback loop not yet implemented)"
                )
            elif not self._live_effect:
                result.status = "SHADOW"
                result.errors.append("feedback loop present; not run in shadow mode")
            else:
                stats = await feedback()
                result.items_processed = int((stats or {}).get("trained", 0))
        except ModuleNotFoundError:
            result.status = "SKIPPED"
        except Exception as exc:
            result.status = "ERROR"
            result.errors.append(str(exc))
            logger.error("[ml_feedback] %s", exc)
        result.seal(self._lick_key)
        return result

    async def _cycle_benjii_ecosystem(self) -> CycleResult:
        return self._probe(
            "benjii_ecosystem",
            [
                "korenet_infrastructure.services.benjii_prime_mesh_bridge",
                "korenet_infrastructure.services.benjii_mesh_fanout",
                "korenet_infrastructure.services.benjii_brain_fanin",
            ],
        )

    async def _cycle_kcm1(self) -> CycleResult:
        return self._probe(
            "kcm1",
            [
                "korenet_infrastructure.services.kcm1_launch_orchestrator",
                "korenet_infrastructure.services.kcm1_orchestrator",
            ],
        )

    async def _cycle_african_deploy(self) -> CycleResult:
        return self._probe(
            "african_deploy",
            [
                "korenet_infrastructure.services.tenant_kore_orchestrator_african_config_r226",
                "korenet_infrastructure.services.payment_african_treasury_r289",
            ],
        )

    async def _cycle_control_plane(self) -> CycleResult:
        return self._probe(
            "control_plane",
            [
                "korenet_infrastructure.services.central_orchestration_orchestrator",
                "korenet_infrastructure.services.system_global_health_orchestrator_r201",
            ],
        )

    async def _cycle_kore_orchestrator(self) -> CycleResult:
        """KoreOrchestrator availability + kill-switch posture (import probe only)."""
        result = CycleResult("kore_orchestrator", _correlation_id(), _now_iso())
        try:
            module = importlib.import_module(KORE_ORCHESTRATOR_MODULE)
        except ModuleNotFoundError:
            result.status = "SKIPPED"
            result.errors.append("KoreOrchestrator module not present")
            result.seal(self._lick_key)
            return result
        except Exception as exc:
            result.status = "WARN"
            result.errors.append(f"KoreOrchestrator import error: {exc}")
            logger.warning("[kore_orchestrator] import error: %s", exc)
            result.seal(self._lick_key)
            return result
        kill_code = getattr(module, "KILL_SWITCH_CODE", "")
        halted = (
            kill_code
            and os.environ.get("KOREORCHESTRATOR_KILL_SWITCH", "") == kill_code
        )
        result.items_processed = 1
        result.status = "HALTED" if halted else "OK"
        result.errors.append(
            f"KoreOrchestrator v{getattr(module, 'VERSION', 'unknown')} importable; "
            f"kill-switch {'ARMED (orchestrator halted)' if halted else 'clear'}"
        )
        result.seal(self._lick_key)
        return result

    @staticmethod
    def _desk_agent_triplets() -> dict[str, Any]:
        """Census per-bank desk agent manifests (bank/edge/rail triplets).

        Read-only directory scan of ``.github/agents``: groups
        ``<bank>-{bank,edge,rail}.agent.md`` manifests by bank prefix and
        reports complete vs incomplete triplets. Never fabricates a desk.
        """
        triplets: dict[str, set[str]] = {}
        manifests = 0
        if DESK_AGENT_MANIFESTS_DIR.is_dir():
            for path in DESK_AGENT_MANIFESTS_DIR.glob("*-*.agent.md"):
                stem = path.name[: -len(".agent.md")]
                bank, _, role = stem.rpartition("-")
                if role not in {"bank", "edge", "rail"} or not bank:
                    continue
                triplets.setdefault(bank, set()).add(role)
                manifests += 1
        banks = len(triplets)
        complete = sum(1 for roles in triplets.values() if len(roles) == 3)
        incomplete = [
            f"desk triplet incomplete: {bank} missing "
            f"{sorted({'bank', 'edge', 'rail'} - roles)}"
            for bank, roles in sorted(triplets.items())
            if len(roles) != 3
        ]
        return {
            "manifests": manifests,
            "banks": banks,
            "complete": complete,
            "incomplete": incomplete,
        }

    async def _cycle_node_desk(self) -> CycleResult:
        """Read-only USETTL node-desk reconciliation.

        Loads the member-bank registry, validates every signed pairing manifest
        on disk, and reads the fleet node-desk inventory counts. Never admits,
        revokes, opens, matches, or settles a crossing — those stay behind the
        node-desk MCP confirmation gates.
        """
        result = CycleResult("node_desk", _correlation_id(), _now_iso())
        try:
            roots = json.loads(USETTL_MEMBER_ROOTS_PATH.read_text(encoding="utf-8"))
            members = roots.get("members")
            if not isinstance(members, list) or not members:
                raise ValueError("member-bank-roots registry contains no members")
            memberships = Counter(
                str(member.get("membership", "UNKNOWN"))
                for member in members
                if isinstance(member, dict)
            )
            manifests_total = 0
            manifests_ok = 0
            addenda_total = 0
            addenda_ok = 0
            manifest_errors: list[str] = []
            pairing_paths: list[Path] = []
            if USETTL_PAIRING_MANIFESTS_DIR.is_dir():
                pairing_paths.extend(
                    sorted(USETTL_PAIRING_MANIFESTS_DIR.glob("*.json"))
                )
            if USETTL_PAIRING_ADDENDUMS_DIR.is_dir():
                pairing_paths.extend(
                    sorted(USETTL_PAIRING_ADDENDUMS_DIR.glob("*.json"))
                )
            for path in pairing_paths:
                try:
                    kind = _validate_pairing_manifest_file(path, self._repo_root)
                    if kind == "activation_addendum":
                        addenda_total += 1
                        addenda_ok += 1
                    else:
                        manifests_total += 1
                        manifests_ok += 1
                except (OSError, json.JSONDecodeError, ValueError) as exc:
                    if ".activation-addendum." in path.name:
                        addenda_total += 1
                    else:
                        manifests_total += 1
                    manifest_errors.append(f"{path.name}: {exc}")
            desk_counts: dict[str, Any] = {}
            if NODE_DESK_INVENTORY_PATH.is_file():
                inventory = json.loads(
                    NODE_DESK_INVENTORY_PATH.read_text(encoding="utf-8")
                )
                counts = inventory.get("counts")
                if isinstance(counts, dict):
                    desk_counts = counts
            desk_triplets = self._desk_agent_triplets()
            result.items_processed = (
                len(members)
                + manifests_total
                + addenda_total
                + desk_triplets["manifests"]
            )
            result.status = "OK" if not manifest_errors else "WARN"
            result.errors.append(
                f"USETTL members: {len(members)} "
                f"({', '.join(f'{k}={v}' for k, v in sorted(memberships.items()))})"
            )
            result.errors.append(
                f"signed pairing manifests verified: {manifests_ok}/{manifests_total}"
            )
            if addenda_total:
                result.errors.append(
                    "pairing activation addenda schema-verified: "
                    f"{addenda_ok}/{addenda_total}"
                )
            result.errors.extend(manifest_errors)
            if desk_counts:
                result.errors.append(
                    "node-desk inventory: "
                    + ", ".join(
                        f"{key}={value}"
                        for key, value in sorted(desk_counts.items())
                        if isinstance(value, int)
                    )
                )
            result.errors.append(
                f"desk agent manifests: {desk_triplets['manifests']} across "
                f"{desk_triplets['banks']} bank desks "
                f"({desk_triplets['complete']} complete bank/edge/rail triplets)"
            )
            result.errors.extend(desk_triplets["incomplete"])
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            result.status = "ERROR"
            result.errors.append(f"node-desk registry unavailable: {exc}")
            logger.error("[node_desk] %s", exc)
        result.seal(self._lick_key)
        return result

    async def _cycle_pipelines(self) -> CycleResult:
        """Pipeline Project topology report + CI/CD pipeline census.

        Surfaces the per-domain light state projected from the verified domain
        map + planning record, and counts the canonical Azure DevOps pipeline
        definitions on disk. Reports AMBER/WARN honestly — it never upgrades
        an unverified trunk to green.
        """
        result = CycleResult("pipelines", _correlation_id(), _now_iso())
        topology = self._pipeline_project_operational_topology
        trunks = topology.get("trunks", [])
        result.items_processed = int(topology.get("trunk_count", len(trunks)))
        result.status = "OK" if topology.get("status") == "VERIFIED" else "WARN"
        result.errors.append(
            f"pipeline topology {topology.get('status')}: "
            f"{topology.get('green_count', 0)}/{result.items_processed} green, "
            f"{topology.get('amber_count', 0)} amber, "
            f"{topology.get('red_count', 0)} red"
        )
        for trunk in trunks:
            if isinstance(trunk, dict):
                result.errors.append(
                    f"{trunk.get('domain')}: {trunk.get('light')} "
                    f"({trunk.get('trunk_id')})"
                )
        pipeline_files = self._cicd_pipeline_files()
        result.items_processed += pipeline_files["total"]
        result.errors.append(
            f"ci/cd pipeline definitions: {pipeline_files['total']} "
            f"({pipeline_files['valid']} valid yaml, "
            f"{pipeline_files['invalid']} invalid)"
        )
        result.errors.extend(pipeline_files["errors"])
        if pipeline_files["invalid"]:
            result.status = "WARN"
        result.seal(self._lick_key)
        return result

    @staticmethod
    def _cicd_pipeline_files() -> dict[str, Any]:
        """Census Azure DevOps pipeline definitions on disk (read-only)."""
        candidates: list[Path] = []
        repo_root = Path(__file__).resolve().parents[2]
        if AZURE_PIPELINES_DIR.is_dir():
            candidates.extend(sorted(AZURE_PIPELINES_DIR.glob("*.y*ml")))
        # Canonical definitions only: repo root + one level of service dirs.
        # Context/scratch copies (kapi-ctx*, _verify_main, .acr-*, .tmp,
        # korenet-fresh) are excluded — they are not deployable pipelines.
        candidates.extend(sorted(repo_root.glob("azure-pipelines*.y*ml")))
        candidates.extend(sorted(repo_root.glob("*/azure-pipelines*.y*ml")))
        excluded = {"kapi-ctx", "kapi-ctx2", "korenet-fresh", "_verify_main"}
        candidates = [
            p
            for p in candidates
            if not any(
                part in excluded or part.startswith((".acr-", ".w")) for part in p.parts
            )
        ]
        total = len(candidates)
        valid = 0
        invalid = 0
        errors: list[str] = []
        for path in candidates:
            try:
                docs = list(yaml.safe_load_all(path.read_text(encoding="utf-8-sig")))
                if not docs or not all(isinstance(doc, dict) for doc in docs):
                    raise ValueError("pipeline yaml did not parse to objects")
                valid += 1
            except (OSError, yaml.YAMLError, ValueError) as exc:
                invalid += 1
                errors.append(f"pipeline definition invalid: {path.name}: {exc}")
        return {"total": total, "valid": valid, "invalid": invalid, "errors": errors}

    async def _cycle_rails(self) -> CycleResult:
        """Banking-rail surface census + core rail module import probe.

        Counts the rail connector modules on disk, enumerates every
        ``BankingRailType`` (all rails), and verifies the rail dispatcher /
        account registry / bank profiles import cleanly. Read-only: it never
        dispatches a rail message, connects a rail, or posts to a ledger.
        """
        result = CycleResult("rails", _correlation_id(), _now_iso())
        connectors = (
            sorted(path.stem for path in BANKING_RAILS_DIR.glob("*_connector.py"))
            if BANKING_RAILS_DIR.is_dir()
            else []
        )
        try:
            dispatcher = importlib.import_module(
                "korenet_infrastructure.banking_rails.rail_dispatcher"
            )
            importlib.import_module(
                "korenet_infrastructure.banking_rails.account_registry"
            )
            importlib.import_module(
                "korenet_infrastructure.banking_rails.bank_profiles"
            )
            base = importlib.import_module("korenet_infrastructure.banking_rails.base")
        except ModuleNotFoundError as exc:
            result.status = "SKIPPED"
            result.errors.append(f"rail module not present: {exc}")
            result.items_processed = len(connectors)
            result.seal(self._lick_key)
            return result
        except Exception as exc:
            result.status = "WARN"
            result.errors.append(f"rail module import error: {exc}")
            logger.warning("[rails] import error: %s", exc)
        result.items_processed = len(connectors)
        result.errors.append(
            f"rail connectors discovered: {len(connectors)} "
            f"({', '.join(connectors[:8])}{'…' if len(connectors) > 8 else ''})"
        )
        result.errors.append(
            f"rail_dispatcher v{getattr(dispatcher, '__version__', 'unknown')} importable"
        )
        rail_type = getattr(base, "BankingRailType", None)
        if rail_type is not None:
            members = list(rail_type)
            groups: dict[str, list[str]] = {
                "SA": [],
                "US": [],
                "UK": [],
                "EU": [],
                "crypto": [],
                "other": [],
            }
            for member in members:
                name = member.name
                if member.is_domestic_sa:
                    groups["SA"].append(name)
                elif member.is_domestic_us:
                    groups["US"].append(name)
                elif member.is_domestic_uk:
                    groups["UK"].append(name)
                elif member.is_domestic_eu:
                    groups["EU"].append(name)
                elif member.is_crypto:
                    groups["crypto"].append(name)
                else:
                    groups["other"].append(name)
            realtime = sum(1 for m in members if m.is_realtime)
            result.items_processed += len(members)
            result.errors.append(
                f"banking rails enumerated: {len(members)} "
                f"({realtime} real-time) — "
                + ", ".join(
                    f"{region}={len(names)}"
                    for region, names in groups.items()
                    if names
                )
            )
            result.errors.append("rail types: " + ", ".join(m.name for m in members))
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  Treasury / vault / payroll — PROPOSE-ONLY (never moves money)       #
    # ------------------------------------------------------------------ #
    async def _cycle_treasury_vault_payroll(self) -> CycleResult:
        """Reconcile vault funding + payroll readiness and emit proposals/requests.

        Shadow (``live_effect`` false): PROPOSE_ONLY — names the gated runbook a
        HUMAN must confirm. Armed (``live_effect`` true, owner directive
        2026-11-26): ARMED — emits a dispatch intent per target each cycle. This
        cycle NEVER funds a vault or runs payroll itself; actual movement runs
        only through the runbook executor behind the confirmation phrase + PNR
        preflight + signed approval envelope + quorum gates.
        """
        result = CycleResult("treasury_vault_payroll", _correlation_id(), _now_iso())
        armed = self._live_effect
        proposals: list[dict[str, str]] = []
        for target, runbook_id in GATED_TREASURY_RUNBOOKS.items():
            proposals.append(
                {
                    "target": target,
                    "action": "EXECUTE_REQUEST" if armed else "PROPOSE",
                    "runbookId": runbook_id,
                    "requiredConfirmation": f"CONFIRM RUNBOOK EXECUTION: {runbook_id}",
                    "note": (
                        "armed dispatch intent; execution remains gated by "
                        "confirmation phrase + PNR preflight + RS256 approval "
                        "envelope + quorum"
                        if armed
                        else "propose-only; money movement is human-gated, never executed here"
                    ),
                }
            )
        # The proposals/intents ARE the output; recorded as items. No execution
        # occurs in this process either way.
        result.items_processed = len(proposals)
        result.status = "ARMED" if armed else "PROPOSE_ONLY"
        # Surface the proposals as (non-error) evidence lines for transparency.
        for p in proposals:
            result.errors.append(
                f"{p['action']} {p['target']} -> {p['runbookId']} "
                f"requires \"{p['requiredConfirmation']}\" + PNR Armed + "
                "RS256 approval envelope"
            )
        result.seal(self._lick_key)
        return result

    # ------------------------------------------------------------------ #
    #  Run one batch of the additional domains (testable, no perpetual loop)
    # ------------------------------------------------------------------ #
    async def run_extended_cycle_once(self) -> list[CycleResult]:
        tasks = [
            self._cycle_cards(),
            self._cycle_payment_evidence_ingestion(),
            self._cycle_trading(),
            self._cycle_smart_contracts(),
            self._cycle_ml_feedback(),
            self._cycle_benjii_ecosystem(),
            self._cycle_kcm1(),
            self._cycle_african_deploy(),
            self._cycle_control_plane(),
            self._cycle_kore_orchestrator(),
            self._cycle_node_desk(),
            self._cycle_pipelines(),
            self._cycle_rails(),
            self._cycle_treasury_vault_payroll(),
        ]
        results: list[CycleResult] = await asyncio.gather(
            *tasks, return_exceptions=False
        )
        for r in results:
            self._last_results[r.domain] = r
        return results

    async def run_shadow(self) -> None:
        """Run only extended read/propose cycles; never start the core writer loop."""
        self._running = True
        logger.info(
            "GlobalPipelines shadow service starting (cycle=%ds); "
            "core writer loop disabled; money domains %s",
            self._cycle_s,
            "ARMED_GATED" if self._live_effect else "PROPOSE_ONLY",
        )
        while self._running:
            started = time.monotonic()
            self._cycle_count += 1
            results = await self.run_extended_cycle_once()
            await self._persist_results(results)
            await self._publish_results(results)
            elapsed = time.monotonic() - started
            await asyncio.sleep(max(0, self._cycle_s - elapsed))

    def set_state_store(self, state_store: PipelineStateStore) -> None:
        if self._running:
            raise RuntimeError(
                "cannot replace state store while GlobalPipelines is running"
            )
        self._state_store = state_store

    def _snapshot(self, results: list[CycleResult]) -> dict[str, Any]:
        if not results:
            raise ValueError("cannot persist an empty GlobalPipelines cycle")
        correlation_id = results[0].correlation_id
        return {
            "eventType": "globalpipelines.shadow.state.persisted",
            "correlationId": correlation_id,
            "causationId": correlation_id,
            "timestampUtc": _now_iso(),
            "cycle": self._cycle_count,
            "shadowMode": not self._live_effect,
            "armed": self._live_effect,
            "liveEffect": self._live_effect,
            "moneyDomains": "ARMED_GATED" if self._live_effect else "PROPOSE_ONLY",
            "results": [
                {
                    "domain": result.domain,
                    "correlationId": result.correlation_id,
                    "status": result.status,
                    "itemsProcessed": result.items_processed,
                    "evidence": result.errors,
                    "lickSignature": result.lick_signature,
                }
                for result in results
            ],
        }

    async def _persist_results(self, results: list[CycleResult]) -> None:
        if self._state_store is None:
            self._last_persistence_error = None
            return
        try:
            await self._state_store.persist(self._snapshot(results))
            self._last_persistence_error = None
            self._persisted_once = True
            self._last_persisted_cycle = self._cycle_count
        except Exception as exc:
            self._last_persistence_error = str(exc)
            logger.error("[globalpipelines.persistence] %s", exc)
            await self._notify_teams_error(str(exc), results)

    # ------------------------------------------------------------------ #
    #  Unified perpetual loop: core 13 cycles + extended domains           #
    # ------------------------------------------------------------------ #
    async def run(self) -> None:
        self._running = True
        logger.info(
            "GlobalPipelinesOrchestrator starting (live_effect=%s, cycle=%ds) — "
            "core 13 cycles + extended domains; money domains %s",
            self._live_effect,
            self._cycle_s,
            "ARMED_GATED" if self._live_effect else "PROPOSE_ONLY",
        )
        # Launch the already-real core orchestrator (its own perpetual loop).
        core_task = asyncio.create_task(self._core.run())
        try:
            while self._running:
                t0 = time.monotonic()
                self._cycle_count += 1
                results = await self.run_extended_cycle_once()
                for r in results:
                    status_str = f"{r.status} ({r.items_processed})"
                    if r.errors and r.status not in (
                        "PROPOSE_ONLY",
                        "ARMED",
                        "SHADOW",
                        "SKIPPED",
                    ):
                        logger.warning(
                            "[%s] %s errors=%s", r.domain, status_str, r.errors[:2]
                        )
                    else:
                        logger.info("[%s] %s", r.domain, status_str)
                await self._persist_results(results)
                await self._publish_results(results)
                elapsed = time.monotonic() - t0
                await asyncio.sleep(max(0, self._cycle_s - elapsed))
        finally:
            self._core.stop()
            core_task.cancel()

    async def _publish_results(self, results: list[CycleResult]) -> None:
        """Publish cycle evidence; surface failures through service readiness."""
        if not self._core._sb_fqdn:
            self._last_publish_error = None
            return
        try:
            import json

            from azure.identity.aio import DefaultAzureCredential
            from azure.servicebus import ServiceBusMessage
            from azure.servicebus.aio import ServiceBusClient

            async with DefaultAzureCredential() as cred:
                async with ServiceBusClient(self._core._sb_fqdn, cred) as client:
                    sender = client.get_topic_sender("korenet-infrastructure-events")
                    async with sender:
                        correlation_id = results[0].correlation_id
                        payload = {
                            "eventType": "globalpipelines.shadow.cycle.completed",
                            "correlationId": correlation_id,
                            "causationId": correlation_id,
                            "source": "globalpipelines-orchestrator",
                            "cycle": self._cycle_count,
                            "live_effect": self._live_effect,
                            "timestampUtc": _now_iso(),
                            "results": [
                                {
                                    "domain": r.domain,
                                    "correlation_id": r.correlation_id,
                                    "status": r.status,
                                    "items_processed": r.items_processed,
                                    "evidence": r.errors,
                                    "lick_signature": r.lick_signature,
                                }
                                for r in results
                            ],
                        }
                        message = ServiceBusMessage(
                            json.dumps(payload),
                            message_id=f"globalpipelines:{correlation_id}",
                            correlation_id=correlation_id,
                            subject="globalpipelines.shadow.cycle.completed",
                        )
                        await sender.send_messages(message)
            self._last_publish_error = None
        except Exception as exc:
            self._last_publish_error = str(exc)
            logger.error("[globalpipelines.publish] %s", exc)
            await self._notify_teams_error(str(exc), results)

    async def report_runtime_error(self, error: str, correlation_id: str) -> None:
        """Publish a fail-closed runtime error and notify the operator channel."""
        payload = {
            "eventType": "globalpipelines.runtime.failed",
            "correlationId": correlation_id,
            "causationId": correlation_id,
            "timestampUtc": _now_iso(),
            "source": "globalpipelines-orchestrator",
            "severity": "HIGH",
            "shadowMode": not self._live_effect,
            "armed": self._live_effect,
            "error": error[:1000],
        }
        try:
            from azure.identity.aio import DefaultAzureCredential
            from azure.servicebus import ServiceBusMessage
            from azure.servicebus.aio import ServiceBusClient

            if not self._core._sb_fqdn:
                raise RuntimeError("SERVICE_BUS_NAMESPACE_FQDN is not configured")
            async with DefaultAzureCredential() as credential:
                async with ServiceBusClient(self._core._sb_fqdn, credential) as client:
                    sender = client.get_topic_sender("korenet-infrastructure-errors")
                    async with sender:
                        await sender.send_messages(
                            ServiceBusMessage(
                                json.dumps(payload),
                                message_id=f"globalpipelines:runtime:{correlation_id}",
                                correlation_id=correlation_id,
                                subject="globalpipelines.runtime.failed",
                            )
                        )
        except Exception as publish_error:
            logger.error("[globalpipelines.runtime.publish] %s", publish_error)
        await self._notify_teams_error(error, [], correlation_id=correlation_id)

    async def _notify_teams_error(
        self,
        error: str,
        results: list[CycleResult],
        *,
        correlation_id: str | None = None,
    ) -> None:
        if not self._teams_webhook_url:
            logger.error("[globalpipelines.teams] TEAMS_WEBHOOK_URL is not configured")
            return
        resolved_correlation_id = correlation_id or results[0].correlation_id
        payload = {
            "text": (
                "GlobalPipelines shadow publication failed\n"
                f"CorrelationId: {resolved_correlation_id}\n"
                f"Error: {error[:500]}"
            )
        }
        try:
            import aiohttp

            timeout = aiohttp.ClientTimeout(total=10)
            # force_close: avoid SSL close_notify hangs leaking the session.
            async with aiohttp.ClientSession(
                timeout=timeout,
                connector=aiohttp.TCPConnector(force_close=True),
            ) as session:
                async with session.post(
                    self._teams_webhook_url, json=payload
                ) as response:
                    if response.status >= 300:
                        raise RuntimeError(
                            f"Teams webhook returned HTTP {response.status}"
                        )
        except Exception as exc:
            logger.error("[globalpipelines.teams] %s", exc)

    def stop(self) -> None:
        self._running = False

    def status(self) -> dict[str, Any]:
        return {
            "orchestrator": "globalpipelines",
            "running": self._running,
            "armed": False,  # this module never arms
            "live_effect": self._live_effect,
            "cycle_count": self._cycle_count,
            "money_domains": "ARMED_GATED" if self._live_effect else "PROPOSE_ONLY",
            "publication_healthy": self._last_publish_error is None,
            "persistence_enabled": self._state_store is not None,
            # A configured store that has never written is not healthy, it is unproven.
            "persistence_healthy": self._state_store is None
            or (self._persisted_once and self._last_persistence_error is None),
            "last_persisted_cycle": self._last_persisted_cycle,
            "extended_domains": {
                d: {"status": r.status, "items_processed": r.items_processed}
                for d, r in self._last_results.items()
            },
            "pipeline_project": {
                "map_id": self._pipeline_project_map["mapId"],
                "name": self._pipeline_project_map["name"],
                "correlation_id": self._pipeline_project_map["correlationId"],
                "status": self._pipeline_project_map["status"],
                "domains": self._pipeline_project_map["domains"],
                "operational_topology": self._pipeline_project_operational_topology,
                "planning_record": {
                    "version": self._pipeline_project_planning_record["version"],
                    "status": self._pipeline_project_planning_record["status"],
                    "authority": self._pipeline_project_planning_record["authority"],
                    "verification": self._pipeline_project_planning_record[
                        "verification"
                    ],
                    "equipment_fleet_fabric": self._pipeline_project_planning_record[
                        "equipmentFleetFabric"
                    ],
                    "evidence_boundary": self._pipeline_project_planning_record[
                        "evidenceBoundary"
                    ],
                    "omega_final": self._pipeline_omegafinal_evidence,
                },
                "carry_forward_receipt": self._pipeline_project_map[
                    "carryForwardReceipt"
                ],
                "treasury": {
                    "kore_id": self._pipeline_treasury_proposal["koreId"],
                    "vault_id": self._pipeline_treasury_proposal["vaultId"],
                    "vault_name": self._pipeline_treasury_proposal["vaultName"],
                    "treasury_type": self._pipeline_treasury_proposal["treasuryType"],
                    "status": self._pipeline_treasury_proposal["status"],
                    "registration_state": self._pipeline_treasury_proposal[
                        "registrationState"
                    ],
                    "master_vault_id": self._pipeline_treasury_proposal[
                        "masterVaultSync"
                    ]["masterVaultId"],
                    "master_vault_sync_status": self._pipeline_treasury_proposal[
                        "masterVaultSync"
                    ]["status"],
                    "execution_enabled": False,
                    "movement_executed": False,
                },
            },
            "core": self._core.status(),
        }


async def _main() -> None:  # pragma: no cover - operational entrypoint
    logging.basicConfig(level=logging.INFO)
    await GlobalPipelinesOrchestrator().run()


if __name__ == "__main__":  # pragma: no cover
    asyncio.run(_main())
