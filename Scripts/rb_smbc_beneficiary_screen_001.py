#!/usr/bin/env python3
"""Idempotently register Koichi Tsuda (SMBC) as a screening-covered beneficiary via Fabric.

Purpose: BEN-SMBC-2265267429 exists only as a config yaml and has never been
hydrated into fabric.beneficiaries, so the /api/v1/sanc/snapshot feed
(WHERE is_active) never screens him. This runbook inserts the row with
is_active=1 so continuous sanctions screening covers the party BEFORE any
activation decision. It does NOT verify the beneficiary: is_verified=0 and
kyc/aml/sanctions statuses remain UNVERIFIED/PENDING until bank-issued
evidence exists.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import requests
from azure.identity import DefaultAzureCredential

RUNBOOK_ID = "RB-SMBC-BENEFICIARY-SCREEN-001"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
BENEFICIARY_ID = "BEN-SMBC-2265267429"
ACCOUNT_NUMBER = "226-5267429"
BENEFICIARY_NAME = "Koichi Tsuda"
SWIFT_CODE = "SMBCJPJT"
BRANCH_CODE = "226"
COUNTRY_CODE = "JP"
BANK_NAME = "Sumitomo Mitsui Banking Corporation"


def emit(status: str, reason: str, correlation_id: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "beneficiary.screening-registration",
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
        "beneficiaryName": BENEFICIARY_NAME,
        "swiftCode": SWIFT_CODE,
        "countryCode": COUNTRY_CODE,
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
            "Screening-registration parameters do not match",
            correlation_id,
        )
        return 5

    metadata = json.dumps(
        {
            "trustStatus": "UNVERIFIED",
            "paymentEnabled": False,
            "currency": "PENDING_BANK_CONFIRMATION",
            "source": "config/accounts/beneficiaries/smbc-2265267429-koichi-tsuda.yaml",
            "sourceDocument": "owner-chat-bank-details-2026-12-04",
            "provenance": "OWNER_ATTESTED_PENDING_BANK_HANDSHAKE",
            "bankSideVerification": "OUTSTANDING",
            "kycStatus": "UNVERIFIED",
            "sanctionsScreening": "ADHOC_NAMESEARCH_NO_EXACT_MATCH",
            "screeningEvidence": {
                "screenedAt": "2026-12-20T05:50:00Z",
                "lists": ["OFAC-SDN-2026-12-18", "UN-SC-CONSOLIDATED-2026-12-20"],
                "notes": "No exact match; surname-level near-match TSUDA Chikara (OFAC uid 24686, TCO) adjudication-limited pending DOB/identifiers",
            },
            "purpose": "pre-activation sanctions screening coverage only; not approved for payout",
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    sql = """MERGE fabric.beneficiaries WITH (HOLDLOCK) AS target
USING (SELECT $1 AS beneficiary_id, $2 AS beneficiary_name, $3 AS account_number, $4 AS bank_name, $5 AS swift_code, $6 AS branch_code, $7 AS metadata) AS source
ON target.beneficiary_id = source.beneficiary_id
WHEN MATCHED THEN UPDATE SET beneficiary_name=source.beneficiary_name, beneficiary_type='INDIVIDUAL', account_number=source.account_number, account_name=source.beneficiary_name, bank_name=source.bank_name, bank_code=source.swift_code, swift_code=source.swift_code, branch_code=source.branch_code, country_code='JP', is_active=1, metadata=source.metadata, updated_at=SYSUTCDATETIME()
WHEN NOT MATCHED THEN INSERT (id, beneficiary_id, beneficiary_name, beneficiary_type, account_number, account_name, bank_name, bank_code, swift_code, branch_code, country_code, kyc_status, aml_status, sanctions_status, is_verified, is_active, metadata, created_at, updated_at) VALUES (NEWID(), source.beneficiary_id, source.beneficiary_name, 'INDIVIDUAL', source.account_number, source.beneficiary_name, source.bank_name, source.swift_code, source.swift_code, source.branch_code, 'JP', 'UNVERIFIED', 'PENDING', 'PENDING', 0, 1, source.metadata, SYSUTCDATETIME(), SYSUTCDATETIME());"""
    if parameters.get("execute") is not True:
        emit(
            "COMPLETED",
            "SMBC beneficiary screening-registration dry-run completed",
            correlation_id,
            mode="DRY_RUN",
            beneficiaryId=BENEFICIARY_ID,
            accountNumberMasked="226-****7429",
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
                    BENEFICIARY_NAME,
                    ACCOUNT_NUMBER,
                    BANK_NAME,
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
        "SMBC beneficiary registered for screening coverage via Fabric gateway",
        correlation_id,
        mode="EXECUTE",
        beneficiaryId=BENEFICIARY_ID,
        accountNumberMasked="226-****7429",
        fabricHttpStatus=response.status_code,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
