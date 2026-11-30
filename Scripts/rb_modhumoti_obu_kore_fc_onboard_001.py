#!/usr/bin/env python3
"""Onboard Modhumoti Bank PLC OBU foreign-currency account for Kore Collective.

Creates the trusted-beneficiary record, vault, bank-account pairing and linked
account for FC account 101-11200000003 held for KORE COLLECTIVE (PTY) LTD at
the Offshore Banking Unit of Modhumoti Bank PLC (MODHBDDH), evidenced by bank
confirmation letter MMBPLC/HO/OBU/2026/2008 dated 2026-10-28.

Create path only: primary-key violations refuse the write, so the runbook can
never overwrite or repurpose an existing record. The vault is created with the
minimum positive limits the live CHECK constraint allows, multiSigThreshold 3
against an empty signer list, and every movement feature off, so onboarding
cannot assert funds or open a payment path. Dry-run unless execute=true.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import requests
from azure.identity import DefaultAzureCredential

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import korenet_mssql  # noqa: E402
from korenet_infrastructure.gates.autonomy_latch import require_autonomy  # noqa: E402

RUNBOOK_ID = "RB-MODHUMOTI-OBU-KORE-FC-ONBOARD-001"
EXPECTED_CONFIRMATION = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"

# Beneficiary identity (evidence-bound, signed over by the approval envelope)
BENEFICIARY_ID = "MODHBDDH-BENEFICIARY-KORE-FC-001"
LEGAL_NAME = "Kore Collective (Pty) Ltd"
REGISTRATION_NUMBER = "2020/118214/07"
ACCOUNT_NUMBER = "101-11200000003"
BANK_NAME = "Modhumoti Bank PLC"
BANK_UNIT = "Offshore Banking Unit"
SWIFT_CODE = "MODHBDDH"
BRANCH_CODE = ""  # empty until a bank-issued value exists
COUNTRY_CODE = "BD"
CURRENCY = "USD"
JURISDICTION = "BD"
ROLE = "BENEFICIARY"

# Vault / pairing / link identities (VARCHAR(34) bounded)
VAULT_ID = "MODHBDDH-USD-VAULT-KORE-FC-001"
VAULT_NAME = "Modhumoti OBU Kore Collective FC USD"
OWNER_ID = "KORE-COLLECTIVE-PTY-LTD"
KORE_ID = "KORE-COLLECTIVE-PTY-LTD"
PAIRING_ID = "BAP-MODHBDDH-KORE-FC-USD-001"
LINK_ID = "LBA-MODHBDDH-KORE-FC-USD-001"

# Evidence
BANK_CONFIRMATION_REF = "MMBPLC/HO/OBU/2026/2008"
BANK_CONFIRMATION_DATE = "2026-10-28"
BANK_CONFIRMATION_SHA256 = (
    "9e3098a9f9cd1f4df871639a717c4a3ffcc0417ed7ce1c0adf55d82d2af4af5c"
)
CIS_SHA256 = ""  # empty until a client-information-sheet hash is supplied

# Vault posture: CK_Vault_Limits_Positive requires limits > 0, so the minimal
# positive value is used. multiSigThreshold 3 with an empty signer list leaves
# the vault unable to authorise anything; all movement features stay off.
MIN_LIMIT = "0.01"


def emit(status: str, reason: str, correlation_id: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "modhumoti-obu-account.onboarding",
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
        "bankName": BANK_NAME,
        "swiftCode": SWIFT_CODE,
        "currency": CURRENCY,
        "jurisdiction": JURISDICTION,
        "role": ROLE,
        "vaultId": VAULT_ID,
        "vaultName": VAULT_NAME,
        "ownerId": OWNER_ID,
        "koreId": KORE_ID,
        "pairingId": PAIRING_ID,
        "linkId": LINK_ID,
        "bankConfirmationSha256": BANK_CONFIRMATION_SHA256,
    }
    if parameters.get("cisSha256") not in (None, "", CIS_SHA256):
        return False
    if parameters.get("branchCode") not in (None, "", BRANCH_CODE):
        return False
    return all(parameters.get(key) == value for key, value in expected.items())


def fabric_execute(api_base: str, token: str, correlation_id: str,
                   entity_id: str, sql: str, parameters: list) -> None:
    scope = os.getenv("KORENET_API_SCOPE", f"{api_base}/.default")
    response = requests.post(
        f"{api_base}/internal/fabric/execute",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "x-correlation-id": correlation_id,
        },
        json={
            "operation": "sql.execute",
            "entityId": entity_id,
            "payload": {"sql": sql, "parameters": parameters},
            "correlationId": correlation_id,
            "agentId": "copilot-prime",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
        timeout=30,
    )
    if response.status_code not in (200, 201, 202):
        raise RuntimeError(
            f"Fabric gateway HTTP {response.status_code}: {response.text[:500]}"
        )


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
            "Evidence-bound onboarding parameters do not match",
            correlation_id,
        )
        return 5

    if parameters.get("execute") is not True:
        emit(
            "COMPLETED",
            "Modhumoti OBU onboarding dry-run completed",
            correlation_id,
            mode="DRY_RUN",
            beneficiaryId=BENEFICIARY_ID,
            vaultId=VAULT_ID,
            accountNumberMasked="*****0003",
        )
        return 0

    api_base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
    scope = os.getenv("KORENET_API_SCOPE", f"{api_base}/.default")
    token = DefaultAzureCredential().get_token(scope).token

    beneficiary_metadata = json.dumps(
        {
            "trustStatus": "TRUSTED",
            "paymentEnabled": False,
            "currency": CURRENCY,
            "accountUnit": BANK_UNIT,
            "registrationNumber": REGISTRATION_NUMBER,
            "bankConfirmationRef": BANK_CONFIRMATION_REF,
            "bankConfirmationDate": BANK_CONFIRMATION_DATE,
            "bankConfirmationSha256": BANK_CONFIRMATION_SHA256,
            "cisSha256": CIS_SHA256,
            "accountOwnershipStatus": "CERTIFIED_BY_MODHUMOTI_BANK_LETTER",
        },
        sort_keys=True,
        separators=(",", ":"),
    )

    statements = [
        (
            "beneficiaries",
            BENEFICIARY_ID,
            """MERGE fabric.beneficiaries WITH (HOLDLOCK) AS target
USING (SELECT $1 AS beneficiary_id, $2 AS beneficiary_name, $3 AS account_number, $4 AS bank_name, $5 AS swift_code, $6 AS branch_code, $7 AS country_code, $8 AS metadata) AS source
ON target.beneficiary_id = source.beneficiary_id
WHEN MATCHED THEN UPDATE SET beneficiary_name=source.beneficiary_name, beneficiary_type='CORPORATE', account_number=source.account_number, account_name=source.beneficiary_name, bank_name=source.bank_name, bank_code=source.swift_code, swift_code=source.swift_code, branch_code=source.branch_code, country_code=source.country_code, is_verified=1, verified_at=SYSUTCDATETIME(), verified_by='BANK-CONFIRMATION', is_active=1, metadata=source.metadata, updated_at=SYSUTCDATETIME()
WHEN NOT MATCHED THEN INSERT (id, beneficiary_id, beneficiary_name, beneficiary_type, account_number, account_name, bank_name, bank_code, swift_code, branch_code, country_code, kyc_status, aml_status, sanctions_status, is_verified, verified_at, verified_by, is_active, metadata, created_at, updated_at) VALUES (NEWID(), source.beneficiary_id, source.beneficiary_name, 'CORPORATE', source.account_number, source.beneficiary_name, source.bank_name, source.swift_code, source.swift_code, source.branch_code, source.country_code, 'PENDING', 'UNDER_REVIEW', 'UNDER_REVIEW', 1, SYSUTCDATETIME(), 'BANK-CONFIRMATION', 1, source.metadata, SYSUTCDATETIME(), SYSUTCDATETIME());""",
            [
                BENEFICIARY_ID,
                LEGAL_NAME,
                ACCOUNT_NUMBER,
                f"{BANK_NAME} — {BANK_UNIT}",
                SWIFT_CODE,
                BRANCH_CODE,
                COUNTRY_CODE,
                beneficiary_metadata,
            ],
        ),
        (
            "vaults",
            VAULT_ID,
            """INSERT INTO fabric.Vaults (Id, OwnerId, Balance, EncryptedOwnerId, VaultType, OrganizationType, IsPayLockXVault, MultiSigThreshold, AuthorizedSigners, WeeklyLimit, DailyLimit, PerTxLimit, CallableInsuranceBondId, Jurisdiction, RegulatoryComplianceLevel, EnableInfinityFeatures, EnableDrawdownManagement, EnableImmediateSettlement, Custodian, SecondaryCustodians, JointOwners, OwnershipTier, OwnershipEvidenceRef, IntegrationTags, CreatedAt, LastModified, IsLocked, Currency, VaultName, PairedWallets, IssuedCards) VALUES ($1, $2, 0, $2, 0, 0, 0, 3, '[]', $3, $3, $3, '', NULL, 'PENDING_VERIFICATION', 0, 0, 0, '', '[]', '[]', 0, '', '[]', SYSUTCDATETIME(), SYSUTCDATETIME(), 0, $4, $5, '[]', '[]')""",
            [VAULT_ID, OWNER_ID, MIN_LIMIT, CURRENCY, VAULT_NAME, KORE_ID],
        ),
        (
            "pairings",
            PAIRING_ID,
            """INSERT INTO fabric.BankAccountPairings (Id, VaultId, BankName, SwiftCode, RoutingNumber, IBAN, AccountNumber, AuthorizedSigners, Jurisdiction, IsActive, CreatedAt, LastModified, IsGlobalCollateralAccount, IsNostroAccount, IsInfinityAccount, IsClientFacing, CollateralAccountType, NostroAccountReference, EscrowEnabled, LedgerSyncEnabled, STPEnabled, MoneyCreationEnabled, GoldCertificatesEnabled) VALUES ($1, $2, $3, 'MODHBDDH', '', '', $4, '[]', 'BD', 1, SYSUTCDATETIME(), SYSUTCDATETIME(), 0, 0, 0, 0, '', '', 0, 0, 0, 0, 0)""",
            [PAIRING_ID, VAULT_ID, BANK_NAME, ACCOUNT_NUMBER, KORE_ID, KORE_ID],
        ),
        (
            "linked",
            LINK_ID,
            """INSERT INTO fabric.linked_bank_accounts (id, vault_id, kore_id, role, account_name, bank_name, swift_code, account_number, currency, jurisdiction, available_balance, pending_balance, is_reconciled, linked_at, linked_by) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 0, 0, 0, SYSUTCDATETIME(), $11)""",
            [
                LINK_ID,
                VAULT_ID,
                KORE_ID,
                ROLE,
                LEGAL_NAME,
                BANK_NAME,
                SWIFT_CODE,
                ACCOUNT_NUMBER,
                CURRENCY,
                JURISDICTION,
                "copilot-prime",
            ],
        ),
    ]

    # Latch-bound per write path: the loop below writes financial tables
    # (beneficiaries, vaults, pairings, linked accounts) through the Fabric
    # gateway. The stop has to live in this process, so the latch is read here,
    # before the first write — a write that cannot consult it cannot be stopped.
    latch_conn = korenet_mssql.connect()
    try:
        require_autonomy(
            latch_conn.cursor(), "modhumoti_obu_kore_fc_onboard", dialect="mssql"
        )
    finally:
        latch_conn.close()

    for label, entity_id, sql, params in statements:
        try:
            fabric_execute(api_base, token, correlation_id, entity_id, sql, params)
        except Exception as exc:
            emit(
                "FAILED",
                f"{label} write failed (create-only refusal or gateway error): {exc}",
                correlation_id,
                stage=label,
            )
            return 6
        emit("STEP_COMPLETED", f"{label} write accepted", correlation_id, stage=label)

    emit(
        "COMPLETED",
        "Modhumoti OBU Kore Collective FC account onboarded through Fabric gateway",
        correlation_id,
        mode="EXECUTE",
        beneficiaryId=BENEFICIARY_ID,
        vaultId=VAULT_ID,
        pairingId=PAIRING_ID,
        linkId=LINK_ID,
        accountNumberMasked="*****0003",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
