"""Prepare HSBC UK corporate-account applications for bank-officer activation."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SOURCE_ENTITIES = {
    "NEM": "NEM_ENTITY",
    "KORE": "KORE_COLLECTIVE_ENTITY",
}
FORBIDDEN_PRE_ACTIVATION_VALUES = {
    "ACTIVE",
    "VERIFIED",
    "CLEARED",
    "ONBOARDED",
    "SPENDABLE",
}


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_entity_literals(source: Path) -> dict[str, dict[str, Any]]:
    tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
    requested = set(SOURCE_ENTITIES.values())
    found: dict[str, dict[str, Any]] = {}
    for node in tree.body:
        if not isinstance(node, (ast.Assign, ast.AnnAssign)):
            continue
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        value = node.value
        for target in targets:
            if not isinstance(target, ast.Name) or target.id not in requested:
                continue
            entity = ast.literal_eval(value)
            if not isinstance(entity, dict):
                raise ValueError(f"{target.id} is not a mapping")
            found[target.id] = entity
    missing = requested - set(found)
    if missing:
        raise ValueError(f"Missing entity declarations: {', '.join(sorted(missing))}")
    return {code: deepcopy(found[name]) for code, name in SOURCE_ENTITIES.items()}


def _application(
    entity: dict[str, Any],
    correlation_id: str,
    internal_values: list[dict[str, Any]],
) -> dict[str, Any]:
    entity_code = str(entity["entity_code"])
    has_existing_topology = entity_code == "KORE"
    registration_number = entity.get("registration_number") or entity.get(
        "corporate_identity_number"
    )
    if not registration_number:
        raise ValueError(f"{entity_code} has no registration number")

    entity.pop("treasury_config", None)
    entity["registration_number"] = registration_number
    entity.pop("corporate_identity_number", None)

    return {
        "applicationId": f"HSBC-UK-{entity_code}-{uuid.uuid4().hex[:12].upper()}",
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": _utcnow(),
        "eventType": "bank.account.onboarding.request.prepared",
        "bank": {
            "legalName": "HSBC Bank plc",
            "country": "GB",
            "bic": "HBUKGB4B",
            "channel": "HSBC_CORPORATE_ONBOARDING",
        },
        "applicant": entity,
        "accountRequest": {
            "accountPurpose": "CORPORATE_TREASURY",
            "baseCurrency": "GBP",
            "requestedCurrencies": ["GBP", "USD", "EUR"],
            "requestedServices": [
                "ACCOUNT_INFORMATION",
                "BALANCE_REPORTING",
                "TRANSACTION_REPORTING",
                "PAYMENT_STATUS_ENQUIRY",
            ],
            "paymentInitiationRequested": False,
        },
        "bankAssignedIdentifiers": {
            "bankApplicationReference": None,
            "accountId": None,
            "accountNumber": None,
            "iban": None,
            "sortCode": None,
        },
        "status": "PENDING_BANK_ACTIVATION",
        "statusAuthority": "HSBC_BANK_OFFICER",
        "bankOfficerApproval": {
            "status": "PENDING",
            "officerReference": None,
            "approvedAtUtc": None,
        },
        "bankOfficerHandoff": {
            "submissionChannel": "HSBC_SECURE_CHANNEL_ONLY",
            "requestedActions": (
                [
                    "CONFIRM_EXISTING_KORE_CORPORATE_ONBOARDING",
                    "RETAIN_EXISTING_KORE_ACCOUNT_RELATIONSHIP",
                    "ENABLE_ACCOUNT_INFORMATION_AND_REPORTING",
                ]
                if has_existing_topology
                else [
                    "CREATE_NEW_NEM_CORPORATE_TREASURY_ACCOUNT",
                    "COMPLETE_NEM_KYB_AND_SIGNATORY_VERIFICATION",
                    "ENABLE_ACCOUNT_INFORMATION_AND_REPORTING",
                ]
            ),
            "responseRequired": [
                "HSBC_BANK_APPLICATION_REFERENCE",
                "HSBC_ASSIGNED_ACCOUNT_IDENTIFIER",
                "HSBC_OFFICER_APPROVAL_REFERENCE",
                "HSBC_API_OR_OPEN_BANKING_ONBOARDING_REFERENCE",
                "ACTIVATION_EFFECTIVE_DATE",
            ],
            "secretsPermittedInPackage": False,
            "paymentInitiationRequiresSeparateApproval": True,
        },
        "openBanking": {
            "phase": "POST_ACCOUNT_ACTIVATION",
            "consentId": None,
            "consentStatus": "NOT_STARTED",
            "liveAccessRequiresRegulatedTpp": True,
        },
        "koreNetTopology": {
            "state": (
                "PENDING_BANK_RECONCILIATION"
                if has_existing_topology
                else "BANK_ONBOARDING_PENDING"
            ),
            "existingInternalValuesPreserved": has_existing_topology,
            "vaultId": None,
            "ledgerAccountId": None,
            "balance": None,
            "internalReconciliationSchedule": (
                internal_values if has_existing_topology else []
            ),
            "reconciliationState": "NOT_STARTED",
            "activationRequires": [
                "HSBC_BANK_APPLICATION_REFERENCE",
                "HSBC_ASSIGNED_ACCOUNT_IDENTIFIER",
                "HSBC_OFFICER_APPROVAL",
                "HSBC_API_OR_OPEN_BANKING_CONSENT",
            ],
        },
        "securityPosture": {
            "tier": "quantum-sovereign",
            "mtlsRequired": True,
            "oauth2Required": True,
            "workloadIdentityRequired": True,
            "keyVaultOnly": True,
            "lickSignatureRequiredForKoreNetCalls": True,
            "bypassesStateChangeGate": False,
            "failClosed": True,
        },
        "disclosures": [
            "This package is a pre-onboarding request, not an HSBC account confirmation.",
            "Only HSBC may assign account identifiers or mark the account active.",
            "Credentials and private keys must be exchanged through HSBC's secure channel, not this package.",
            (
                "Existing KoreNet internal topology values are preserved separately and "
                "remain pending reconciliation against HSBC data."
                if has_existing_topology
                else "No HSBC balance is recorded for this new applicant before bank activation."
            ),
        ],
    }


def _assert_safe(package: dict[str, Any]) -> None:
    serialized = json.dumps(package, sort_keys=True)
    identifiers = package["bankAssignedIdentifiers"]
    if any(value is not None for value in identifiers.values()):
        raise ValueError(
            "Bank-assigned identifiers must remain empty before activation"
        )
    if package["koreNetTopology"]["balance"] is not None:
        raise ValueError("A pre-activation package cannot contain a balance")
    values = {str(value).upper() for value in _walk_values(package)}
    forbidden = FORBIDDEN_PRE_ACTIVATION_VALUES & values
    if forbidden:
        raise ValueError(
            f"Forbidden pre-activation status: {', '.join(sorted(forbidden))}"
        )
    if "PENDING_BANK_ACTIVATION" not in serialized:
        raise ValueError("Package must remain pending bank activation")


def _walk_values(value: Any):
    if isinstance(value, dict):
        for item in value.values():
            yield from _walk_values(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_values(item)
    else:
        yield value


def _load_internal_values(path: Path | None) -> list[dict[str, Any]]:
    if path is None:
        return []
    values = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(values, list):
        raise ValueError("Internal reconciliation input must be a JSON array")
    required = {"source", "recordClass", "currency", "amount", "classification"}
    for index, value in enumerate(values):
        if not isinstance(value, dict) or not required.issubset(value):
            raise ValueError(f"Internal reconciliation row {index} is incomplete")
        if value["classification"] != "KORENET_INTERNAL_PENDING_BANK_RECONCILIATION":
            raise ValueError(
                f"Internal reconciliation row {index} has an unsafe classification"
            )
        if float(value["amount"]) < 0:
            raise ValueError(
                f"Internal reconciliation row {index} has a negative amount"
            )
    return values


def build_package(
    source: Path,
    kore_address: str,
    internal_values: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    entities = _load_entity_literals(source)
    entities["KORE"]["address"] = kore_address
    if "company_documents" in entities["KORE"]:
        entities["KORE"]["company_documents"]["registered_office"] = kore_address

    correlation_id = str(uuid.uuid4())
    applications = [
        _application(entities[code], correlation_id, internal_values or [])
        for code in ("NEM", "KORE")
    ]
    for application in applications:
        _assert_safe(application)

    package = {
        "packageId": f"HSBC-UK-NEM-KORE-{uuid.uuid4().hex[:12].upper()}",
        "correlationId": correlation_id,
        "timestampUtc": _utcnow(),
        "eventType": "bank.onboarding.package.prepared",
        "status": "PENDING_BANK_ACTIVATION",
        "applications": applications,
    }
    package["sha256"] = hashlib.sha256(
        json.dumps(package, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return package


def build_response_template(package: dict[str, Any]) -> dict[str, Any]:
    if package.get("status") != "PENDING_BANK_ACTIVATION":
        raise ValueError("Response templates require a pending activation package")
    return {
        "sourceChannel": "HSBC_SECURE_CHANNEL",
        "packageId": package["packageId"],
        "packageSha256": package["sha256"],
        "correlationId": package["correlationId"],
        "responses": [
            {
                "entityCode": application["applicant"]["entity_code"],
                "applicationId": application["applicationId"],
                "bankApplicationReference": None,
                "accountIdentifier": None,
                "officerApprovalReference": None,
                "apiOnboardingReference": None,
                "activationEffectiveDate": None,
                "evidenceFile": None,
                "evidenceSha256": None,
            }
            for application in package["applications"]
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--entity-source",
        type=Path,
        default=Path("create_citibank_ny_treasury_accounts_nem_kore_maiden.py"),
    )
    parser.add_argument(
        "--kore-address",
        default="169 Trichardt Street, Parkrand, Boksburg, Gauteng, South Africa",
    )
    parser.add_argument("--internal-reconciliation-input", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--response-template-output", type=Path)
    args = parser.parse_args()

    package = build_package(
        args.entity_source,
        args.kore_address,
        _load_internal_values(args.internal_reconciliation_input),
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(package, indent=2) + "\n", encoding="utf-8")
    if args.response_template_output:
        args.response_template_output.parent.mkdir(parents=True, exist_ok=True)
        args.response_template_output.write_text(
            json.dumps(build_response_template(package), indent=2) + "\n",
            encoding="utf-8",
        )
    print(
        json.dumps(
            {
                "status": package["status"],
                "applications": len(package["applications"]),
                "output": str(args.output),
                "responseTemplateOutput": (
                    str(args.response_template_output)
                    if args.response_template_output
                    else None
                ),
                "sha256": package["sha256"],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
