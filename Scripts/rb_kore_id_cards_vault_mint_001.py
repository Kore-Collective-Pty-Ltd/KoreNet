#!/usr/bin/env python3
"""Mint the Kore ID Cards Vault as a locked, zero-balance operational vault.

RB-KORE-ID-CARDS-VAULT-MINT-001. Creates exactly ONE operational vault record
in the canonical vault tables (fabric.[Vaults] / fabric.[VaultBalances] — the
same tables RB-BANK-VAULT-CREATE-001 writes) under a SERIALIZABLE transaction,
AFTER the compulsory KoreID gate issues the vault's sovereign identity.

The runbook never funds, unlocks, or raises a limit — those remain separate,
separately-confirmed Tier-2 operations. Currency is the operator-supplied
decision and must match the reviewed provisioning proposal
(config/vaults/koreid-vault-provisioning.proposal.yaml).
"""

from __future__ import annotations

import json
import os
import re
import sys
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import try_sql_connection_string as _sql_connstr_opt  # noqa: E402

RUNBOOK_ID = "RB-KORE-ID-CARDS-VAULT-MINT-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "MINT_KORE_ID_CARDS_VAULT_ZERO_BALANCE"

VAULT_NAME = "Kore ID Cards Vault"
KORE_ID = "koreid_kore_cards_vault"
PROPOSAL_REF = "config/vaults/koreid-vault-provisioning.proposal.yaml"

REPO_ROOT = Path(os.environ.get("REPO_ROOT", Path(__file__).resolve().parents[1]))

VAULT_ID_PATTERN = re.compile(r"^KORE-VLT-CARDS-[0-9A-F]{8}-[0-9A-F]{4}$")
CURRENCY_PATTERN = re.compile(r"^[A-Z]{3}$")

# Same rule as RB-BANK-VAULT-CREATE-001: any of these means the caller is
# trying to fund or unlock through a mint runbook. Refuse, never ignore.
FORBIDDEN_PARAMETER_KEYS = {
    "balance",
    "openingbalance",
    "availablebalance",
    "reservedbalance",
    "amount",
    "credit",
    "fund",
    "funding",
    "islocked",
    "unlock",
    "dailylimit",
    "pertxlimit",
    "weeklylimit",
}

# VaultType enum mirror (see rb_bank_vault_create_001.py). Operational card
# vaults are not a sovereign reserve mandate.
VAULT_TYPE_OPERATIONAL = 0  # "standard"

INSERT_VAULT_SQL = r"""
INSERT INTO fabric.[Vaults] (
    [Id], [OwnerId], [Balance], [VaultType], [OrganizationType],
    [IsPayLockXVault], [MultiSigThreshold], [AuthorizedSigners],
    [WeeklyLimit], [DailyLimit], [PerTxLimit], [RegulatoryComplianceLevel],
    [CreatedAt], [LastModified], [AuditTrail], [IsLocked], [Currency],
    [VaultName], [PairedWallets], [IssuedCards], [IntegrationTags]
)
SELECT
    ?, ?, 0, ?, 0, 0, 1, N'[]', 0, 0, 0, N'QUARANTINED',
    SYSUTCDATETIME(), SYSUTCDATETIME(), ?, 1, ?, ?, N'[]', N'[]', ?
WHERE NOT EXISTS (
    SELECT 1 FROM fabric.[Vaults] WITH (UPDLOCK, HOLDLOCK)
    WHERE [Id] = ?
)
"""

INSERT_BALANCE_SQL = r"""
INSERT INTO fabric.[VaultBalances]
    ([VaultId], [Currency], [AvailableBalance], [ReservedBalance], [UpdatedAt])
SELECT ?, ?, 0, 0, SYSUTCDATETIME()
WHERE NOT EXISTS (
    SELECT 1 FROM fabric.[VaultBalances] WITH (UPDLOCK, HOLDLOCK)
    WHERE [VaultId] = ?
)
"""

EXISTING_SQL = r"""
SELECT TOP 1 v.[Id]
  FROM fabric.[Vaults] v
 WHERE v.[VaultName] = ?
    OR v.[IntegrationTags] LIKE N'%' + ? + N'%'
 ORDER BY v.[CreatedAt]
"""

VERIFY_SQL = r"""
SELECT v.[Balance], v.[IsLocked], v.[Currency], v.[DailyLimit], v.[PerTxLimit],
       v.[WeeklyLimit], b.[AvailableBalance], b.[ReservedBalance]
  FROM fabric.[Vaults] v
  JOIN fabric.[VaultBalances] b ON b.[VaultId] = v.[Id]
 WHERE v.[Id] COLLATE Latin1_General_100_BIN2 = ?
"""


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "vault.cards.mint",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "createsNonZeroBalance": False,
                **extra,
            },
            indent=2,
            default=str,
        )
    )


def fail(correlation_id: str, reason: str, **extra: Any) -> None:
    emit("FAILED", correlation_id, reason, **extra)
    raise SystemExit(1)


SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"
DATABASE = "KoreNetProd"


def connect_sql(raw: str, correlation_id: str):
    """Open a transactional (autocommit off) Azure SQL connection."""
    try:
        return _sql_connect(raw, autocommit=False, timeout=30, database=DATABASE)
    except ImportError as exc:
        fail(correlation_id, "pyodbc is required", error=str(exc))


def parse_parameters(correlation_id: str) -> dict[str, Any]:
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError as exc:
        fail(correlation_id, "invalid runbook parameters", error=str(exc))
    if not isinstance(parameters, dict):
        fail(correlation_id, "runbook parameters must be an object")
    offending = sorted(
        key
        for key in parameters
        if key != "operatorAmountOrZero"
        and key.replace("_", "").lower() in FORBIDDEN_PARAMETER_KEYS
    )
    if offending:
        fail(
            correlation_id,
            "funding or unlock parameters are not accepted by a mint runbook",
            forbiddenParameters=offending,
        )
    return parameters


def validate_gate(parameters: dict[str, Any], correlation_id: str) -> bool:
    if os.environ.get("KORENET_RUNBOOK_ID") != RUNBOOK_ID:
        fail(correlation_id, "runbook id mismatch")
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != EXPECTED_PHRASE:
        fail(correlation_id, "confirmation phrase mismatch")
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        fail(correlation_id, "executionIntentObject is required")
    if (
        intent.get("runbookId") != RUNBOOK_ID
        or intent.get("requestedAction") != REQUESTED_ACTION
    ):
        fail(correlation_id, "execution intent mismatch")

    amount = parameters.get("operatorAmountOrZero")
    if amount != 0:
        fail(
            correlation_id,
            "operatorAmountOrZero must be exactly 0 — a mint runbook creates no balance",
            operatorAmountOrZero=amount,
        )

    # dryRunByDefault: only an explicit execute=true commits.
    return parameters.get("execute") is True


def resolve_currency(parameters: dict[str, Any], correlation_id: str) -> str:
    """Currency must be the operator-supplied decision AND match the reviewed
    provisioning proposal — the runbook enforces proposal <=> call equality."""
    currency = parameters.get("operatorCurrency")
    if not isinstance(currency, str) or not CURRENCY_PATTERN.match(currency):
        fail(correlation_id, "operatorCurrency must be an ISO 4217 alphabetic code")
    if currency == "XXX":
        fail(correlation_id, "a deliberately minted vault must state a real currency")

    proposal_path = REPO_ROOT / PROPOSAL_REF
    if not proposal_path.is_file():
        fail(
            correlation_id, "provisioning proposal not found", proposalRef=PROPOSAL_REF
        )
    try:
        import yaml

        proposal = yaml.safe_load(proposal_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - fail closed on unreadable proposal
        fail(
            correlation_id, "provisioning proposal could not be parsed", error=str(exc)
        )
    declared = [
        entry
        for entry in (proposal or {}).get("operationalMapping", [])
        if isinstance(entry, dict) and entry.get("koreId") == KORE_ID
    ]
    if not declared:
        fail(correlation_id, "cards vault is not declared in the provisioning proposal")
    declared_currency = declared[0].get("currency")
    if declared_currency in (None, "TBD", "PENDING_OPERATOR_INPUT"):
        fail(
            correlation_id,
            "proposal currency is still PENDING_OPERATOR_INPUT — mint refused until the operator decision is recorded",
            declaredCurrency=declared_currency,
        )
    if declared_currency != currency:
        fail(
            correlation_id,
            "operatorCurrency does not match the recorded operator decision in the proposal",
            requested=currency,
            declared=declared_currency,
        )
    return currency


def mint_vault_id(correlation_id: str) -> str:
    vault_id = (
        f"KORE-VLT-CARDS-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    )
    if not VAULT_ID_PATTERN.match(vault_id):
        fail(correlation_id, "internal mint produced an off-pattern vault id")
    return vault_id


def issue_koreid(correlation_id: str, vault_id: str):
    """Compulsory KoreID gate. Reuses an existing identity for this vault's
    KoreID claim if already issued (idempotent); otherwise issues a new
    LICK-sealed sovereign identity. Fails closed without production signing."""
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    try:
        from korenet_infrastructure.sovereign.koreid_service import KoreIDService
    except Exception as exc:  # noqa: BLE001 - fail closed
        fail(correlation_id, "KoreID service import failed", error=str(exc))

    env = dict(os.environ)
    mounted = env.get("KORE_LICK_HMAC_KEY", "").strip()
    if not env.get("LICK_HMAC_KEY", "").strip() and mounted:
        env["LICK_HMAC_KEY"] = mounted
    if not env.get("LICK_HMAC_KEY", "").strip():
        fail(correlation_id, "production LICK signing configuration is required")

    try:
        service = KoreIDService(env=env)
    except Exception as exc:  # noqa: BLE001 - fail closed
        fail(correlation_id, "KoreID service init failed", error=str(exc))

    for record in service.list_identities().get("identities", []):
        claims = record.get("claims") or {}
        if claims.get("koreId") == KORE_ID:
            emit(
                "INFO",
                correlation_id,
                "KoreID identity already issued for cards vault; reusing",
                koreId=record.get("identity_id"),
            )
            return record.get("identity_id"), record.get("evidence_path", "")

    try:
        record = service.issue_identity(
            VAULT_NAME,
            identity_type="OPERATIONAL_VAULT",
            claims={
                "koreId": KORE_ID,
                "vaultId": vault_id,
                "vaultClass": "operational",
                "scope": "card-issuing",
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
            },
        )
    except Exception as exc:  # noqa: BLE001 - fail closed
        fail(
            correlation_id,
            "KoreID gate failed — vault must not mint without receipt",
            error=str(exc),
        )
    return record.identity_id, record.evidence_path


def run() -> None:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "missing")
    parameters = parse_parameters(correlation_id)
    should_execute = validate_gate(parameters, correlation_id)
    currency = resolve_currency(parameters, correlation_id)

    connection_string = _sql_connstr_opt(SQL_ENV_VAR)
    if not connection_string:
        fail(correlation_id, f"{SQL_ENV_VAR} is required")
    if re.match(r"(?i)^\s*postgres(ql)?://", connection_string):
        fail(
            correlation_id,
            "connection string is not an Azure SQL connection string; PostgreSQL is retired",
        )

    from korenet_infrastructure.gates.autonomy_latch import require_autonomy

    kore_tag = f"koreid:{KORE_ID}"
    with closing(
        connect_sql(connection_string, correlation_id)
    ) as connection, connection:
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            cursor.execute(EXISTING_SQL, (VAULT_NAME, '"' + kore_tag + '"'))
            existing = cursor.fetchone()

            if not should_execute:
                emit(
                    "DRY_RUN",
                    correlation_id,
                    "cards vault mint plan generated",
                    alreadyExists=existing is not None,
                    existingVaultId=existing[0] if existing else None,
                    plan={
                        "vaultName": VAULT_NAME,
                        "koreId": KORE_ID,
                        "currency": currency,
                        "vaultType": VAULT_TYPE_OPERATIONAL,
                        "locked": True,
                        "balance": 0,
                    },
                )
                connection.rollback()
                return

            if existing:
                connection.rollback()
                emit(
                    "COMPLETED",
                    correlation_id,
                    "cards vault already minted; idempotent no-op",
                    createdVaults=0,
                    vaultId=existing[0],
                )
                return

            vault_id = mint_vault_id(correlation_id)
            identity_id, koreid_evidence = issue_koreid(correlation_id, vault_id)
            if not identity_id:
                connection.rollback()
                fail(correlation_id, "KoreID gate returned no identity — mint refused")

            audit = json.dumps(
                {
                    "event": "CARDS_VAULT_MINTED_ZERO_BALANCE_LOCKED",
                    "correlationId": correlation_id,
                    "koreId": KORE_ID,
                    "koreIdIdentityId": identity_id,
                    "koreIdEvidencePath": koreid_evidence,
                    "proposalRef": PROPOSAL_REF,
                    "operatorCurrency": currency,
                },
                separators=(",", ":"),
            )
            tags = [
                "cards-vault-mint",
                "operational",
                "zero-balance",
                "locked",
                kore_tag,
            ]
            require_autonomy(cursor, "kore_id_cards_vault_mint", dialect="mssql")
            cursor.execute(
                INSERT_VAULT_SQL,
                (
                    vault_id,
                    "",
                    VAULT_TYPE_OPERATIONAL,
                    audit,
                    currency,
                    VAULT_NAME,
                    json.dumps(tags, separators=(",", ":")),
                    vault_id,
                ),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                fail(correlation_id, "vault insert did not affect exactly one row")

            cursor.execute(INSERT_BALANCE_SQL, (vault_id, currency, vault_id))
            if cursor.rowcount != 1:
                connection.rollback()
                fail(correlation_id, "balance insert did not affect exactly one row")

            cursor.execute(VERIFY_SQL, (vault_id,))
            row = cursor.fetchone()
            if row is None:
                connection.rollback()
                fail(correlation_id, "minted vault could not be read back")
            balance, is_locked, cur, daily, per_tx, weekly, available, reserved = row
            if (
                balance != 0
                or available != 0
                or reserved != 0
                or not is_locked
                or cur != currency
                or daily != 0
                or per_tx != 0
                or weekly != 0
            ):
                connection.rollback()
                fail(
                    correlation_id,
                    "post-mint invariant failed",
                    balance=balance,
                    isLocked=is_locked,
                    currency=cur,
                    availableBalance=available,
                    reservedBalance=reserved,
                )

            connection.commit()
            emit(
                "COMPLETED",
                correlation_id,
                "cards vault minted locked at zero balance",
                createdVaults=1,
                vaultId=vault_id,
                vaultName=VAULT_NAME,
                koreId=KORE_ID,
                koreIdIdentityId=identity_id,
                currency=currency,
                isLocked=True,
            )


if __name__ == "__main__":
    run()
