#!/usr/bin/env python3
"""Validate the KoreBank UMA/KMA/KoreChain payroll predeployment release."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from verify_omegafinal_product_fabric import _validate_release_ingress_exclusivity

SCHEMA = "korenet.predeployment-release/v1"
EXPECTED_SCOPE = {
    "Payroll Platform",
    "UMA.me",
    "UMA",
    "KMA",
    "KoreBank",
    "Treasury",
    "KoreChain",
    "Settlement",
    "Compliance",
}
EXPECTED_CAPABILITIES = {
    "humanFinancialIdentity",
    "universalMoneyAddress",
    "managedAccounts",
    "payrollAccounts",
    "payrollDisbursement",
    "treasuryManagement",
    "crossBorderPayroll",
    "stablecoinPayroll",
    "digitalAssetSupport",
    "tokenization",
    "smartContracts",
    "settlementEngine",
    "ledgerIntegration",
    "custodyIntegration",
    "auditAndCompliance",
}
EXPECTED_ARCHITECTURE_FLOW = [
    "Employee",
    "UMA.me",
    "UMA",
    "KMA",
    "Payroll Engine",
    "KoreBank",
    "Treasury",
    "KoreChain",
    "Settlement",
    "Ledger",
    "Compliance",
]
EXPECTED_PAYROLL_FEATURES = {
    "Employee payroll account creation",
    "UMA.me identity assignment",
    "KMA managed account creation",
    "Payroll batch creation",
    "Payroll approval workflow",
    "Payroll readiness validation",
    "Treasury-funded payroll",
    "Settlement tracking",
    "Audit logging",
    "Cross-border payroll support",
    "Stablecoin settlement option",
}
EXPECTED_INTEGRATIONS = {
    "banking": {"corebanking", "payments", "settlement", "ledger", "treasury-os"},
    "custody": {"korevaults", "KoreVault", "KoreSafe"},
    "orchestration": {
        "benjii-controlplane",
        "koreorchestrator",
        "runbook",
        "coordinator",
        "eventbus",
    },
    "compliance": {
        "aml-intelligence",
        "fraud-intelligence",
        "verification",
        "koreaudit",
    },
}
EXPECTED_DEPLOYMENT_CHECKLIST = [
    "Deploy UMA.me identity layer",
    "Deploy UMA routing directory",
    "Deploy KMA account framework",
    "Deploy payroll engine",
    "Deploy payroll workflows",
    "Deploy treasury integration",
    "Deploy KoreChain connectors",
    "Deploy settlement adapters",
    "Deploy ledger synchronization",
    "Enable compliance monitoring",
    "Execute end-to-end payroll validation",
]
EXPECTED_ROLLBACK_PLAN = [
    "Disable payroll routing",
    "Disable UMA mappings",
    "Disable KMA bindings",
    "Suspend KoreChain settlement",
    "Restore legacy payroll processing",
    "Reconcile ledger and treasury balances",
]
EXPECTED_BINDINGS = {
    "payrollPlatform",
    "uma",
    "kma",
    "korebank",
    "treasury",
    "korechain",
    "settlement",
    "ledger",
    "custody",
    "compliance",
    "orchestration",
}
EXPECTED_RUNBOOK_BINDINGS = {
    "ingressConsolidation": "RB-KOREBANK-PAYROLL-INGRESS-CONSOLIDATE-001",
    "releaseRollout": "RB-KOREBANK-PAYROLL-RELEASE-ROLLOUT-001",
}
FORBIDDEN_SOURCE_MARKERS = {
    "notimplementedexception": "NotImplementedException",
    "notimplementederror": "NotImplementedError",
    "sample data": "sample data",
    "sample beneficiary": "sample beneficiary",
    "mock response": "mock response",
    "placeholder response": "placeholder response",
}


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _read_mapping(path: Path) -> dict[str, Any]:
    value = yaml.safe_load(path.read_text(encoding="utf-8"))
    _require(isinstance(value, dict), f"{path} must contain an object")
    return value


def _canonical_sha256(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _inventory_age_hours(captured_at: str, now: datetime) -> float:
    _require(isinstance(captured_at, str), "inventory timestamp must be a string")
    captured = datetime.fromisoformat(captured_at.replace("Z", "+00:00"))
    _require(
        captured.utcoffset() is not None, "inventory timestamp must include a timezone"
    )
    _require(
        now.utcoffset() is not None, "evaluation timestamp must include a timezone"
    )
    age = (now.astimezone(timezone.utc) - captured).total_seconds() / 3600
    _require(age >= 0, "inventory timestamp is in the future")
    return age


def _validate_source_binding(path: Path, reference: str) -> None:
    normalized = reference.replace("\\", "/")
    _require(
        "/.stubs/" not in f"/{normalized}", f"stub binding is forbidden: {normalized}"
    )
    _require(path.is_file(), f"source binding does not exist: {normalized}")
    _require(path.stat().st_size > 0, f"source binding is empty: {normalized}")
    content = path.read_text(encoding="utf-8", errors="replace").lower()
    found = sorted(
        label for marker, label in FORBIDDEN_SOURCE_MARKERS.items() if marker in content
    )
    _require(
        not found, f"source binding contains placeholder markers: {normalized}={found}"
    )


EXECUTOR_PAYLOAD_MANIFEST = "Tools/runbook-executor/runtime-payload-manifest.txt"
EXECUTOR_PAYLOAD_STAGER = "Scripts/deploy/stage_runbook_executor_context.py"
EXECUTOR_PAYLOAD_ASSEMBLY_MARKERS = (
    "COPY payload-context/ /context/",
    f"COPY {EXECUTOR_PAYLOAD_MANIFEST} /payload-manifest.txt",
    "done < /payload-manifest.txt",
    "COPY --from=payload-assembler /payload/ ./",
)


def _executor_packaged_payload(repo_root: Path, dockerfile: str) -> set[str]:
    """Return files the executor image ships via its payload manifest.

    The Dockerfile assembles the runtime payload from the manifest in one
    layer; an entry only counts when it lands at the same repo-relative path
    and the assembled payload is copied into the runtime image.
    """
    if not all(marker in dockerfile for marker in EXECUTOR_PAYLOAD_ASSEMBLY_MARKERS):
        return set()
    stager = repo_root / EXECUTOR_PAYLOAD_STAGER
    if not stager.is_file() or not all(
        marker in stager.read_text(encoding="utf-8")
        for marker in ("def stage_payload_context", EXECUTOR_PAYLOAD_MANIFEST)
    ):
        return set()
    manifest = repo_root / EXECUTOR_PAYLOAD_MANIFEST
    if not manifest.is_file():
        return set()
    packaged: set[str] = set()
    for line in manifest.read_text(encoding="utf-8").splitlines():
        source, separator, destination = line.strip().partition("|")
        if separator and source and source == destination:
            packaged.add(source)
    return packaged


def assess(
    repo_root: Path,
    release: dict[str, Any] | None = None,
    inventory: dict[str, Any] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    release_path = (
        repo_root / "config/releases/korebank-uma-kma-korechain-payroll.v1.yaml"
    )
    document = release or _read_mapping(release_path)
    _require(document.get("schema") == SCHEMA, "unsupported release schema")
    _require(
        document.get("handoffType") == "PreDeploymentRelease",
        "handoff type must be PreDeploymentRelease",
    )
    _require(
        document.get("deploymentStatus") == "NOT_DEPLOYED",
        "predeployment release must remain NOT_DEPLOYED",
    )
    _require(
        set(document.get("releaseScope") or []) == EXPECTED_SCOPE,
        "release scope is incomplete",
    )
    capabilities = document.get("newCapabilities") or {}
    _require(
        set(capabilities) == EXPECTED_CAPABILITIES,
        "release capability coverage is incomplete",
    )
    _require(
        capabilities.get("humanFinancialIdentity") == "UMA.me",
        "human financial identity must be UMA.me",
    )
    _require(
        all(
            value is True
            for key, value in capabilities.items()
            if key != "humanFinancialIdentity"
        ),
        "every declared release capability must be enabled",
    )
    _require(
        document.get("architectureFlow") == EXPECTED_ARCHITECTURE_FLOW,
        "architecture flow is incomplete or out of order",
    )
    _require(
        set((document.get("payrollModule") or {}).get("features") or [])
        == EXPECTED_PAYROLL_FEATURES,
        "payroll feature coverage is incomplete",
    )
    integrations = document.get("integrations") or {}
    _require(
        set(integrations) == set(EXPECTED_INTEGRATIONS),
        "integration domain coverage is incomplete",
    )
    for domain, required in EXPECTED_INTEGRATIONS.items():
        _require(
            set(integrations.get(domain) or []) == required,
            f"{domain} integration coverage is incomplete",
        )
    _require(
        document.get("deploymentChecklist") == EXPECTED_DEPLOYMENT_CHECKLIST,
        "deployment checklist is incomplete or out of order",
    )
    _require(
        document.get("rollbackPlan") == EXPECTED_ROLLBACK_PLAN,
        "rollback plan is incomplete or out of order",
    )

    controls = document.get("controls") or {}
    _require(controls.get("noStubs") is True, "no-stubs control is required")
    _require(
        controls.get("missingBindingsFailClosed") is True,
        "missing bindings must fail closed",
    )
    _require(
        controls.get("ingressCollisionsFailClosed") is True,
        "ingress collisions must fail closed",
    )
    _require(
        controls.get("humanFinancialActions") == "BPM_MAKER_CHECKER",
        "human financial actions must use BPM maker-checker",
    )
    _require(
        controls.get("deploymentCommit") == "RUNBOOK_GATED",
        "deployment commit must remain runbook-gated",
    )

    bindings = document.get("sourceBindings") or {}
    _require(
        set(bindings) == EXPECTED_BINDINGS, "source binding coverage is incomplete"
    )
    bound_files: list[str] = []
    for component, references in bindings.items():
        _require(bool(references), f"{component} has no source binding")
        for reference in references:
            normalized = str(reference).replace("\\", "/")
            path = repo_root / normalized
            _validate_source_binding(path, normalized)
            bound_files.append(normalized)

    runbook_bindings = document.get("runbookBindings") or {}
    _require(
        set(runbook_bindings) == set(EXPECTED_RUNBOOK_BINDINGS),
        "runbook binding coverage is incomplete",
    )
    executor_source = (repo_root / "Tools/runbook-executor/src/index.ts").read_text(
        encoding="utf-8"
    )
    executor_dockerfile = (repo_root / "Tools/runbook-executor/Dockerfile").read_text(
        encoding="utf-8"
    )
    packaged_payload = _executor_packaged_payload(repo_root, executor_dockerfile)
    for key, expected_id in EXPECTED_RUNBOOK_BINDINGS.items():
        binding = runbook_bindings.get(key) or {}
        _require(binding.get("runbookId") == expected_id, f"{key} runbook ID mismatch")
        spec = str(binding.get("spec") or "")
        script = str(binding.get("script") or "")
        _require((repo_root / spec).is_file(), f"runbook spec does not exist: {spec}")
        _require(
            (repo_root / script).is_file(), f"runbook script does not exist: {script}"
        )
        _require(
            expected_id in executor_source, f"runbook is not registered: {expected_id}"
        )
        _require(
            f"COPY {script}" in executor_dockerfile or script in packaged_payload,
            f"runbook script is not packaged: {script}",
        )
        _require(
            f"COPY {spec}" in executor_dockerfile or spec in packaged_payload,
            f"runbook spec is not packaged: {spec}",
        )

    ingress_config = document.get("ingressOwnership") or {}
    expected_owners = ingress_config.get("expectedOwners")
    required_hosts = {
        "compliance.korenet.cloud",
        "kcm1.korenet.cloud",
        "kma.korenet.cloud",
        "korebank.korenet.cloud",
        "settlements.korenet.cloud",
        "treasury.korenet.cloud",
        "uma.korenet.cloud",
    }
    _require(
        isinstance(expected_owners, dict) and set(expected_owners) == required_hosts,
        "expected ingress owner coverage is incomplete",
    )
    _require(
        all(
            isinstance(owner, str)
            and len(owner.split("/")) == 2
            and all(part and part == part.strip() for part in owner.split("/"))
            for owner in expected_owners.values()
        ),
        "expected ingress owner identity is invalid",
    )
    age_limit = ingress_config.get("maximumEvidenceAgeHours")
    _require(type(age_limit) in (int, float), "maximum evidence age must be numeric")
    maximum_age = float(age_limit)
    _require(
        math.isfinite(maximum_age) and maximum_age > 0,
        "maximum evidence age must be finite and positive",
    )
    inventory_path = repo_root / str(ingress_config.get("observedInventory") or "")
    observed = inventory or json.loads(inventory_path.read_text(encoding="utf-8"))
    inventory_without_hash = dict(observed)
    inventory_hash = inventory_without_hash.pop("payloadSha256", None)
    _require(
        inventory_hash == _canonical_sha256(inventory_without_hash),
        "observed ingress inventory hash is invalid",
    )

    blockers: list[dict[str, Any]] = []
    try:
        owners = _validate_release_ingress_exclusivity(observed.get("ingresses") or [])
    except ValueError:
        owners = {}
        for ingress in observed.get("ingresses") or []:
            owner = (
                f"{ingress.get('namespace') or 'default'}/{ingress.get('name') or ''}"
            )
            for host in ingress.get("hosts") or []:
                normalized_host = str(host).strip().lower()
                owners.setdefault(normalized_host, []).append(owner)

    for host, expected_owner in expected_owners.items():
        actual_owners = sorted(set(owners.get(host, [])))
        if not actual_owners:
            blockers.append({"code": "INGRESS_OWNER_MISSING", "host": host})
        elif len(actual_owners) > 1:
            blockers.append(
                {
                    "code": "INGRESS_OWNERSHIP_COLLISION",
                    "host": host,
                    "owners": actual_owners,
                }
            )
        elif actual_owners[0] != expected_owner:
            blockers.append(
                {
                    "code": "INGRESS_OWNER_DRIFT",
                    "host": host,
                    "expectedOwner": expected_owner,
                    "actualOwner": actual_owners[0],
                }
            )

    evaluated_at = now or datetime.now(timezone.utc)
    try:
        age_hours = _inventory_age_hours(observed.get("capturedAtUtc"), evaluated_at)
    except ValueError as error:
        age_hours = None
        blockers.append(
            {
                "code": "INGRESS_EVIDENCE_TIME_INVALID",
                "capturedAtUtc": observed.get("capturedAtUtc"),
                "reason": str(error),
            }
        )
    if age_hours is not None and age_hours > maximum_age:
        blockers.append(
            {
                "code": "INGRESS_EVIDENCE_STALE",
                "capturedAtUtc": observed.get("capturedAtUtc"),
                "ageHours": round(age_hours, 2),
                "maximumAgeHours": maximum_age,
            }
        )

    return {
        "schema": SCHEMA,
        "releaseName": document["releaseName"],
        "deploymentStatus": document["deploymentStatus"],
        "status": "READY_FOR_GATED_DEPLOYMENT" if not blockers else "BLOCKED",
        "sourceBindings": len(bound_files),
        "runbookBindings": len(runbook_bindings),
        "expectedIngressOwners": len(ingress_config.get("expectedOwners") or {}),
        "blockers": blockers,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--repo-root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    parser.add_argument(
        "--inventory",
        type=Path,
        help="Optional fresh inventory JSON; the checked-in evidence is used by default.",
    )
    args = parser.parse_args()
    inventory = None
    if args.inventory:
        inventory = json.loads(args.inventory.read_text(encoding="utf-8"))
    result = assess(args.repo_root.resolve(), inventory=inventory)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["status"] == "READY_FOR_GATED_DEPLOYMENT" else 2


if __name__ == "__main__":
    raise SystemExit(main())
