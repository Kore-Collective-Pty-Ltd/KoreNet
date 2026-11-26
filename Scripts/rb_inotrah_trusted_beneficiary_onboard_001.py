#!/usr/bin/env python3
"""Idempotently onboard Inotrah as a trusted Standard Bank beneficiary via Fabric."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import requests
from azure.identity import DefaultAzureCredential

RUNBOOK_ID = "RB-INOTRAH-TRUSTED-BENEFICIARY-ONBOARD-001"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
BENEFICIARY_ID = "STDBANK-BENEFICIARY-INOTRAH-001"
ACCOUNT_NUMBER = "020739273"
LEGAL_NAME = "Innovators & Trail Blazers Holdings"
REGISTRATION_NUMBER = "2017/334074/07"
SWIFT_CODE = "SBZAZAJJ"
BRANCH_CODE = "011842"
CIS_SHA256 = "4b37cf30e1a436bb78debfc05d3ea7d4fe0e3ed8e77136162de5ad4a499bf957"
BCL_SHA256 = "d56643b5180d5b968ea3a5715537d5c96c33aa332d360dbef3fba7ba738af869"


def emit(status: str, reason: str, correlation_id: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "trusted-beneficiary.onboarding",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                **extra,
            },
            indent=2,
        )
    )


def require_parameters(parameters: dict[str, object]) -> bool:
    expected = {
        "beneficiaryId": BENEFICIARY_ID,
        "accountNumber": ACCOUNT_NUMBER,
        "legalName": LEGAL_NAME,
        "registrationNumber": REGISTRATION_NUMBER,
        "swiftCode": SWIFT_CODE,
        "branchCode": BRANCH_CODE,
        "cisSha256": CIS_SHA256,
        "bankConfirmationSha256": BCL_SHA256,
    }
    return all(parameters.get(key) == value for key, value in expected.items())


def main() -> int:
    correlation_id = os.getenv("KORENET_CORRELATION_ID", "")
    if os.getenv("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        emit("REJECTED", "Runbook ID mismatch", correlation_id)
        return 2
    if os.getenv("KORENET_CONFIRMATION_PHRASE") != EXPECTED_CONFIRMATION:
        emit("REJECTED", "Confirmation phrase mismatch", correlation_id)
        return 3
    try:
        parameters = json.loads(os.getenv("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        emit("FAILED", f"Invalid parameters JSON: {exc}", correlation_id)
        return 4
    if not isinstance(parameters, dict) or not require_parameters(parameters):
        emit(
            "REJECTED",
            "Evidence-bound beneficiary parameters do not match",
            correlation_id,
        )
        return 5

    metadata = json.dumps(
        {
            "trustStatus": "TRUSTED",
            "paymentEnabled": False,
            "currency": "ZAR",
            "director": "Keketso Mohale",
            "contact": "kmohale@inotrah.com",
            "registrationNumber": REGISTRATION_NUMBER,
            "transferId": "STB-TREAS-20251219105638-D263FC01",
            "uetr": "805107d0-19e5-4a98-8561-c1a09270309f",
            "cisSha256": CIS_SHA256,
            "bankConfirmationSha256": BCL_SHA256,
            "accountOwnershipStatus": "VERIFIED_BY_STANDARD_BANK_CONFIRMATION",
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    sql = """INSERT INTO public.beneficiaries (id, beneficiary_id, beneficiary_name, beneficiary_type, account_number, account_name, bank_name, bank_code, swift_code, branch_code, country_code, kyc_status, aml_status, sanctions_status, is_verified, verified_at, verified_by, is_active, metadata, created_at, updated_at) VALUES (gen_random_uuid(), $1, $2, 'CORPORATE', $3, $2, $4, $5, $5, $6, 'ZA', 'PENDING', 'UNDER_REVIEW', 'UNDER_REVIEW', TRUE, NOW(), 'CIS+BCL', TRUE, $7, NOW(), NOW()) ON CONFLICT (beneficiary_id) DO UPDATE SET beneficiary_name=EXCLUDED.beneficiary_name, beneficiary_type=EXCLUDED.beneficiary_type, account_number=EXCLUDED.account_number, account_name=EXCLUDED.account_name, bank_name=EXCLUDED.bank_name, bank_code=EXCLUDED.bank_code, swift_code=EXCLUDED.swift_code, branch_code=EXCLUDED.branch_code, country_code=EXCLUDED.country_code, is_verified=EXCLUDED.is_verified, verified_at=EXCLUDED.verified_at, verified_by=EXCLUDED.verified_by, is_active=EXCLUDED.is_active, metadata=EXCLUDED.metadata, updated_at=NOW()"""
    if parameters.get("execute") is not True:
        emit(
            "COMPLETED",
            "Trusted-beneficiary onboarding dry-run completed",
            correlation_id,
            mode="DRY_RUN",
            beneficiaryId=BENEFICIARY_ID,
            accountNumberMasked="*****9273",
        )
        return 0

    api_base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
    scope = os.getenv("KORENET_API_SCOPE", f"{api_base}/.default")
    token = DefaultAzureCredential().get_token(scope).token
    response = requests.post(
        f"{api_base}/internal/fabric/execute",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "x-correlation-id": correlation_id,
        },
        json={
            "operation": "postgres.execute",
            "entityId": BENEFICIARY_ID,
            "payload": {
                "sql": sql,
                "parameters": [
                    BENEFICIARY_ID,
                    LEGAL_NAME,
                    ACCOUNT_NUMBER,
                    "The Standard Bank of South Africa Limited",
                    SWIFT_CODE,
                    BRANCH_CODE,
                    metadata,
                ],
            },
            "correlationId": correlation_id,
            "agentId": "copilot-prime",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        timeout=30,
    )
    if response.status_code not in (200, 201, 202):
        emit(
            "FAILED",
            f"Fabric gateway HTTP {response.status_code}: {response.text[:500]}",
            correlation_id,
        )
        return 6
    emit(
        "COMPLETED",
        "Trusted beneficiary onboarded through Fabric gateway",
        correlation_id,
        mode="EXECUTE",
        beneficiaryId=BENEFICIARY_ID,
        accountNumberMasked="*****9273",
        fabricHttpStatus=response.status_code,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
