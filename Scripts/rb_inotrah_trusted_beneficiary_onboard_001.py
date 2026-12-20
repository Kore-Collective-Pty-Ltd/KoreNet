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
    sql = """MERGE fabric.beneficiaries WITH (HOLDLOCK) AS target
USING (SELECT $1 AS beneficiary_id, $2 AS beneficiary_name, $3 AS account_number, $4 AS bank_name, $5 AS swift_code, $6 AS branch_code, $7 AS metadata) AS source
ON target.beneficiary_id = source.beneficiary_id
WHEN MATCHED THEN UPDATE SET beneficiary_name=source.beneficiary_name, beneficiary_type='CORPORATE', account_number=source.account_number, account_name=source.beneficiary_name, bank_name=source.bank_name, bank_code=source.swift_code, swift_code=source.swift_code, branch_code=source.branch_code, country_code='ZA', is_verified=1, verified_at=SYSUTCDATETIME(), verified_by='CIS+BCL', is_active=1, metadata=source.metadata, updated_at=SYSUTCDATETIME()
WHEN NOT MATCHED THEN INSERT (id, beneficiary_id, beneficiary_name, beneficiary_type, account_number, account_name, bank_name, bank_code, swift_code, branch_code, country_code, kyc_status, aml_status, sanctions_status, is_verified, verified_at, verified_by, is_active, metadata, created_at, updated_at) VALUES (NEWID(), source.beneficiary_id, source.beneficiary_name, 'CORPORATE', source.account_number, source.beneficiary_name, source.bank_name, source.swift_code, source.swift_code, source.branch_code, 'ZA', 'PENDING', 'UNDER_REVIEW', 'UNDER_REVIEW', 1, SYSUTCDATETIME(), 'CIS+BCL', 1, source.metadata, SYSUTCDATETIME(), SYSUTCDATETIME());"""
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
            "operation": "sql.execute",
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
