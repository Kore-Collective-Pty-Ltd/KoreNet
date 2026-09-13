from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path

DEFAULT_CONTRACT_PATH = Path(__file__).with_name("platform_handoff.v1.json")
CONTRACT_PATH = Path(os.getenv("KOREBANK_PLATFORM_HANDOFF_PATH", DEFAULT_CONTRACT_PATH))
EQUIPMENT_ENV = {
    "apiGateway": "KORENET_API_URL",
    "bankingModule": "BANKING_MODULE_URL",
    "workloadIdentity": "AZURE_FEDERATED_TOKEN_FILE",
    "eventBus": "SERVICE_BUS_CONNECTION_STRING",
    "teamsAlerts": "TEAMS_WEBHOOK_URL",
    "portalAuthentication": "AUTH_SESSION_SECRET",
}
REQUIRED_CHECKS = frozenset(
    {
        "providerAvailability",
        "commercialAgreements",
        "securityAssessment",
        "networkCertification",
        "productionReadiness",
    }
)
REQUIRED_AGREEMENTS = frozenset(
    {
        "AGR-PAYMENT-PROVIDERS",
        "AGR-WIRE-SWIFT",
        "AGR-CARD-SCHEMES",
        "AGR-FX-CUSTODY",
        "AGR-SECURITY-OPERATIONS",
    }
)


def evaluate_platform_handoff(environment: dict[str, str] | None = None) -> dict:
    env = environment if environment is not None else os.environ
    contract_path = Path(env.get("KOREBANK_PLATFORM_HANDOFF_PATH", CONTRACT_PATH))
    document = json.loads(contract_path.read_text(encoding="utf-8"))
    result = deepcopy(document)
    equipment = {
        name: {
            "status": "PASS" if bool(env.get(variable, "").strip()) else "MISSING",
            "configuration": variable,
            "evidence": (
                "configured"
                if bool(env.get(variable, "").strip())
                else "not_configured"
            ),
        }
        for name, variable in EQUIPMENT_ENV.items()
    }
    checks = result["handoff"].get("requiredChecks")
    raw_agreements = result.get("agreementSupportMatrix")
    agreements = raw_agreements if isinstance(raw_agreements, list) else []
    agreement_ids = [
        item.get("id")
        for item in agreements
        if isinstance(item, dict) and isinstance(item.get("id"), str)
    ]
    coverage_blockers = []
    if not isinstance(checks, dict) or not REQUIRED_CHECKS.issubset(checks):
        coverage_blockers.append("REQUIRED_CHECK_COVERAGE_INCOMPLETE")
    if (
        not isinstance(raw_agreements, list)
        or len(agreement_ids) != len(agreements)
        or len(set(agreement_ids)) != len(agreement_ids)
        or not REQUIRED_AGREEMENTS.issubset(agreement_ids)
    ):
        coverage_blockers.append("REQUIRED_AGREEMENT_COVERAGE_INVALID")
    agreement_blockers = [
        (
            item.get("id", "INVALID_AGREEMENT")
            if isinstance(item, dict)
            else "INVALID_AGREEMENT"
        )
        for item in agreements
        if not isinstance(item, dict) or item.get("status") != "PASS"
    ]
    result["evidenceCoverageBlockers"] = coverage_blockers
    result["equipment"] = equipment
    result["agreementSupport"] = {
        "total": len(agreements),
        "passed": len(agreements) - len(agreement_blockers),
        "pending": len(agreement_blockers),
        "blockers": agreement_blockers,
    }
    result["handoff"]["equipmentReady"] = all(
        item["status"] == "PASS" for item in equipment.values()
    )
    result["handoff"]["productionReady"] = (
        result["handoff"]["equipmentReady"]
        and not coverage_blockers
        and all(value == "PASS" for value in checks.values())
        and not agreement_blockers
    )
    result["implementationStatus"] = (
        "PRODUCTION_READY"
        if result["handoff"]["productionReady"]
        else (
            "EXTERNAL_EVIDENCE_PENDING"
            if document["implementationStatus"] == "PRODUCTION_READY"
            else document["implementationStatus"]
        )
    )
    return result
