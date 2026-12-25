#!/usr/bin/env python3
"""RB-KORENET-OMEGAFINAL-MIGRATION-001: migrate the preserved KoreNet estate
INTO the OmegaFinal ledger structures declared in
config/blockchain/omegafinal-ledger-target.v1.json.

Runs read-only against the Azure SQL authority (KoreNetProd): the former
korenet database estate is the [fabric] schema and the former korenet_crm
database is the [crm] schema of the same consolidated database, so a single
connection covers both. Source rows are hashed from the column->value mapping
exactly as re-read here, so the ported RB-JOURNAL-REPAIR-MASTER-VAULT-001 can
reproduce every sourceRowSha256 against the same authority (sha-match).

Fail-closed:
- executionIntentObject must match {runbookId, requestedAction,
  verificationOnly:false, movesMoney:false}
- preserveEvidenceFile + preserveEvidenceSha256 must be supplied and the
  file's canonical digest must equal the stage-1 (RB-KORENET-DATA-PRESERVE-001)
  evidence digest — migration may only run over a preserved snapshot
- an Azure SQL connection string is required (pg-style inputs are refused)
- execute=false emits a transform plan only; execute=true writes the
  hash-addressed OmegaFinal migration pack under KORENET_EVIDENCE_DIR

Transform rules (per the target spec):
- vault rows -> vault_pair records; a vault with no bank-confirmation leg is
  ORPHAN — reconciled, never executed against
- ShadowLedgerEntries/ledger_accounts rows -> double_entry_journal entries;
  rows that cannot resolve to a balanced debit/credit pair are
  MIGRATED_UNPAIRED and cannot post
- chain-coupled tables -> instrument_binding records carrying the row's
  detected chain references for later repoint to chainId 7777
- authority/corridor/evidence tables map to authority_record /
  corridor_route / evidence_anchor respectively
- every remaining [crm] table falls into operational_record (catch-all) so
  the whole CRM estate is preserved in final structures
"""

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "Scripts"))

DATABASE = "KoreNetProd"

import pathlib as _sqle_plib
import sys as _sqle_sys

for _sqle_d in [*_sqle_plib.Path(__file__).resolve().parents, _sqle_plib.Path.cwd()]:
    if (_sqle_d / "Scripts" / "_sql_env.py").exists():
        _sqle_sys.path.insert(0, str(_sqle_d / "Scripts"))
        break
from _sql_env import connect as _sql_connect  # noqa: E402
from _sql_env import sql_connection_string as _sql_connstr
from _sql_env import try_sql_connection_string as _sql_connstr_opt

RUNBOOK_ID = "RB-KORENET-OMEGAFINAL-MIGRATION-001"
REQUESTED_ACTION = "MIGRATE_TO_OMEGAFINAL_STRUCTURES"
DISABLE_ENV = "KORENET_DISABLE_RB_KORENET_OMEGAFINAL_MIGRATION_001"
TARGET_SPEC_PATH = "config/blockchain/omegafinal-ledger-target.v1.json"

# structure name -> source tables, mirroring omegafinal-ledger-target.v1.json.
# fabric estate ([fabric] schema of KoreNetProd):
STRUCTURE_SOURCES = {
    "vault_pair": ["Vaults", "vault_records", "vault_hydration_events"],
    "double_entry_journal": ["ShadowLedgerEntries", "ledger_accounts"],
    "bank_confirmation": ["account_records", "institution_records"],
    "instrument_binding": [
        "instrument_registry",
        "bond_records",
        "bond_issuances",
        "kore_asset_full",
        "kore_network_full",
        "crypto_wallets",
    ],
    "authority_record": ["signatory_records", "treasury_profiles"],
    "corridor_route": ["corridor_records", "liquidity_routes"],
    "evidence_anchor": [
        "genesis_runs",
        "genesis_section_results",
        "genesis_anchors",
        "evidence_bundles",
        "forensic_events",
    ],
}

# CRM estate ([crm] schema of KoreNetProd). Every mapped table migrates into
# the OmegaFinal structure; every remaining crm table falls into
# operational_record (catch-all) so the whole CRM estate is preserved in
# final structures.
CRM_STRUCTURE_SOURCES = {
    "vault_pair": ["crm_vaults"],
    "bank_confirmation": [
        "bank_accounts",
        "crm_banking_accounts",
        "crm_bank_entities",
        "crm_institutions",
        "crm_institution_branches",
        "crm_nostro_accounts",
        "crm_vostro_accounts",
    ],
    "instrument_binding": [
        "crm_instruments",
        "crm_wallets",
        "crm_crypto_transactions",
        "ncd_instrument_registry",
        "ncd_instruments",
        "ncd_global_isin_registry",
        "crm_enterprise_sovereign_ncd",
    ],
    "double_entry_journal": [
        "crm_payments",
        "crm_revenue_records",
        "crm_overdrafts",
        "crm_card_fund_settlements",
        "crm_card_loads",
        "crm_card_loads_archive_20260919",
        "overdraft_facilities",
        "overdraft_drawdowns",
        "overdraft_extensions",
        "overdraft_releases",
        "overdraft_courtesy_deposits",
    ],
    "corridor_route": [
        "crm_corridor_links",
        "crm_rails",
        "crm_liquidity_positions",
    ],
    "authority_record": ["crm_treasuries"],
    "evidence_anchor": [
        "crm_audit_trail",
        "crm_cases",
        "crm_case_events",
        "ncd_audit_log",
        "overdraft_audit_log",
    ],
    "party_record": [
        "crm_payroll_employees",
        "crm_m365_users",
        "crm_employee_benefits",
        "crm_emergency_payroll_cases",
        "crm_payroll_runs",
        "crm_payroll_payments",
        "crm_payroll_settings",
        "crm_payroll_mt199_log",
        "crm_contacts",
        "crm_accounts",
        "crm_entities",
        "crm_beneficiaries",
        "crm_beneficiary_links",
        "crm_benefit_schemes",
        "crm_relationships",
        "crm_m365_sync_log",
    ],
}
CRM_INTERNAL_TABLES = {
    "__ef_migrations_history",
    "persistence_schema_migrations",
    "crm_schema_migrations",
}
CRM_EMPLOYEE_TABLE = "crm_payroll_employees"

_PARTY_TYPE = {
    "crm_payroll_employees": "EMPLOYEE",
    "crm_m365_users": "M365_USER",
    "crm_contacts": "CONTACT",
    "crm_accounts": "ACCOUNT",
    "crm_entities": "ENTITY",
    "crm_beneficiaries": "BENEFICIARY",
    "crm_beneficiary_links": "BENEFICIARY_LINK",
    "crm_employee_benefits": "EMPLOYEE_BENEFIT",
    "crm_benefit_schemes": "BENEFIT_SCHEME",
    "crm_emergency_payroll_cases": "PAYROLL_CASE",
    "crm_payroll_runs": "PAYROLL_RUN",
    "crm_payroll_payments": "PAYROLL_PAYMENT",
    "crm_payroll_settings": "PAYROLL_SETTING",
    "crm_payroll_mt199_log": "PAYROLL_MT199",
    "crm_relationships": "RELATIONSHIP",
    "crm_m365_sync_log": "M365_SYNC",
}

_BANK_CONFIRM = re.compile(
    r"(bank|confirm|statement|mt940|ebics|nostro|bic|swift|institution)",
    re.IGNORECASE,
)


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def canonical(obj) -> bytes:
    """Canonical serialization of a row/document. The journal repair runbook
    re-reads the same Azure SQL rows into the same column->value mapping and
    reproduces sourceRowSha256 with exactly this serialization — the two must
    never drift apart."""
    return json.dumps(obj, sort_keys=True, default=str, allow_nan=False).encode("utf-8")


def _connection_string() -> str:
    raw = os.environ.get("KORENET_SQL_CONNECTION_STRING", "").strip()
    if not raw:
        import _sql_env

        raw = _sql_env.try_sql_connection_string()
    if not raw:
        fail("no Azure SQL connection string in environment")
    lowered = raw.lower()
    if lowered.startswith(("postgres://", "postgresql://")) or "host=" in lowered:
        fail(
            "PostgreSQL is retired — refusing pg-style connection input; "
            "provide an Azure SQL connstring (Server=...;Database=...)"
        )
    return raw


def connect_sql(raw: str):
    import _sql_env

    return _sql_env.connect(raw)


def _rows_as_dicts(cursor) -> list[dict]:
    columns = [d[0] for d in cursor.description or []]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def resolve_table(cursor, name: str) -> list[str]:
    """Schemas in which the table exists, as display-qualified '"schema"."name"' keys."""
    cursor.execute(
        "SELECT TABLE_SCHEMA FROM INFORMATION_SCHEMA.TABLES "
        "WHERE TABLE_NAME = ? AND TABLE_SCHEMA <> ? ORDER BY TABLE_SCHEMA",
        (name, "sys"),
    )
    return [f'"{row[0]}"."{name}"' for row in cursor.fetchall()]


def _read_table(cursor, qualified: str) -> list[dict]:
    schema, table = qualified.strip('"').split('"."')
    cursor.execute(f"SELECT * FROM [{schema}].[{table}] t")
    return _rows_as_dicts(cursor)


def _normkey(key) -> str:
    # PascalCase / camelCase / snake_case insensitive: VaultId, vault_id and
    # vaultId all normalise to "vaultid". The estate mixes EF-Core PascalCase
    # tables (fabric.Vaults, ShadowLedgerEntries) with snake_case schemas.
    return str(key).replace("_", "").lower()


def norm(row: dict) -> dict:
    return {_normkey(k): v for k, v in row.items()}


def g(nrow: dict, *names):
    for name in names:
        key = _normkey(name)
        if key in nrow and nrow[key] not in (None, ""):
            return nrow[key]
    return None


def row_has_bank_leg(nrow: dict, row: dict) -> bool:
    if any(
        _BANK_CONFIRM.search(str(k)) and v not in (None, "", 0)
        for k, v in (row.items() if isinstance(row, dict) else [])
    ):
        return True
    # owner-approved rule for the PascalCase Vaults estate: a custodian or
    # ownership-evidence reference IS the bank-confirmation leg for those rows
    return bool(g(nrow, "custodian", "ownershipevidenceref"))


def transform_vault_pair(rows_by_table: dict):
    pairs = []
    for table, rows in rows_by_table.items():
        for row in rows:
            if not isinstance(row, dict):
                continue
            nrow = norm(row)
            pairs.append(
                {
                    "vaultPairId": g(nrow, "id", "vault_id", "vaultId"),
                    "korenetVaultRef": table,
                    "bankLegRef": (
                        g(nrow, "bank_ref", "bankRef", "account_ref")
                        or g(nrow, "custodian")
                        or g(nrow, "ownershipevidenceref")
                        or g(nrow, "institution_id", "institutionid")
                    ),
                    "currency": g(nrow, "currency", "ccy"),
                    "openingBalance": g(nrow, "balance", "amount"),
                    "status": "ACTIVE" if row_has_bank_leg(nrow, row) else "ORPHAN",
                    "sourceTable": table,
                    "sourceRowSha256": hashlib.sha256(canonical(row)).hexdigest(),
                }
            )
    return pairs


def verify_shadow_chain(rows) -> dict:
    """ShadowLedgerEntries is a single-entry hash-chain journal (no debit/
    credit account columns — integrity is carried by
    PreviousEntryHash -> EntryHash per vault). Verify continuity."""
    by_vault: dict[str, list] = {}
    for row in rows:
        if isinstance(row, dict):
            nrow = norm(row)
            by_vault.setdefault(str(g(nrow, "vaultid") or ""), []).append(nrow)
    stats = {"chainVaults": 0, "chainRows": 0, "chainBreaks": 0, "unchainedRows": 0}
    for vault_rows in by_vault.values():
        vault_rows.sort(key=lambda r: str(g(r, "createdat") or ""))
        stats["chainVaults"] += 1
        prev_hash = None
        for r in vault_rows:
            entry_hash = g(r, "entryhash")
            prev = g(r, "previousentryhash")
            if not entry_hash:
                stats["unchainedRows"] += 1
                continue
            stats["chainRows"] += 1
            if prev_hash is not None and prev != prev_hash:
                stats["chainBreaks"] += 1
            prev_hash = entry_hash
    return stats


def _cents_to_amount_exact(value):
    """Exact major-unit amount from integer cents — never via float division."""
    if isinstance(value, bool) or not isinstance(value, (int, Decimal)):
        return value
    return Decimal(int(value)) / Decimal(100)


def transform_double_entry(rows_by_table: dict):
    entries = []
    chain_stats = {}
    for table, rows in rows_by_table.items():
        table_lower = table.lower()
        is_shadow = "shadowledgerentries" in table_lower
        is_accounts = "ledger_accounts" in table_lower
        if is_shadow:
            chain_stats = verify_shadow_chain(rows)
        for row in rows:
            if not isinstance(row, dict):
                continue
            nrow = norm(row)
            if is_shadow:
                # hash-chain journal entry: direction + vault/kore pair forms
                # the legs; chain linkage carries integrity
                direction = str(g(nrow, "direction") or "").upper()
                vault = g(nrow, "vaultid")
                kore = g(nrow, "koreid")
                if direction.startswith("CR"):
                    debit, credit = vault, (kore or vault)
                else:
                    debit, credit = (kore or vault), vault
                chained = bool(g(nrow, "entryhash"))
                amount = g(nrow, "amount")
                entries.append(
                    {
                        "journalId": g(nrow, "entryid", "id"),
                        "debitAccount": debit,
                        "creditAccount": credit,
                        "amount": amount,
                        "currency": g(nrow, "currency", "ccy"),
                        "correlationId": g(nrow, "correlationid"),
                        "entryKind": "HASH_CHAIN",
                        "direction": direction or None,
                        "evidenceSha256": g(nrow, "entryhash"),
                        "chainPreviousHash": g(nrow, "previousentryhash"),
                        "postedAt": g(nrow, "createdat"),
                        "status": (
                            "NOT_POSTED"
                            if direction and amount is not None and chained
                            else "MIGRATED_UNPAIRED"
                        ),
                        "sourceTable": table,
                        "sourceRowSha256": hashlib.sha256(canonical(row)).hexdigest(),
                    }
                )
            elif is_accounts:
                # account master, not a journal: migrate each account as its
                # opening-balance representation so no estate row is dropped
                balance_cents = g(nrow, "balancecents")
                amount = (
                    _cents_to_amount_exact(balance_cents)
                    if balance_cents is not None
                    else g(nrow, "balance", "amount")
                )
                entries.append(
                    {
                        "journalId": g(nrow, "accountid", "id"),
                        "debitAccount": g(nrow, "accountid", "id"),
                        "creditAccount": "OPENING_BALANCE",
                        "amount": amount,
                        "currency": g(nrow, "currency", "ccy"),
                        "correlationId": None,
                        "entryKind": "ACCOUNT_MASTER_OPENING_BALANCE",
                        "accountType": g(nrow, "accounttype"),
                        "vaultRef": g(nrow, "vaultid"),
                        "koreId": g(nrow, "koreid"),
                        "status": "NOT_POSTED",
                        "sourceTable": table,
                        "sourceRowSha256": hashlib.sha256(canonical(row)).hexdigest(),
                    }
                )
            else:
                debit = g(
                    nrow,
                    "debit",
                    "debitaccount",
                    "draccount",
                    "fromaccount",
                    "sourceaccount",
                    "payeraccount",
                )
                credit = g(
                    nrow,
                    "credit",
                    "creditaccount",
                    "craccount",
                    "toaccount",
                    "destinationaccount",
                    "payeeaccount",
                )
                entries.append(
                    {
                        "journalId": g(nrow, "id", "entryid", "journalid", "paymentid"),
                        "debitAccount": debit,
                        "creditAccount": credit,
                        "amount": g(nrow, "amount"),
                        "currency": g(nrow, "currency", "ccy"),
                        "correlationId": g(nrow, "correlationid"),
                        "status": (
                            "NOT_POSTED" if debit and credit else "MIGRATED_UNPAIRED"
                        ),
                        "sourceTable": table,
                        "sourceRowSha256": hashlib.sha256(canonical(row)).hexdigest(),
                    }
                )
    if chain_stats:
        for entry in entries:
            if entry.get("entryKind") == "HASH_CHAIN":
                entry.setdefault(
                    "chainIntegrityNote",
                    "see reconciliationExceptions.shadowChainIntegrity",
                )
    transform_double_entry.chain_stats = chain_stats
    return entries


def transform_instrument_binding(rows_by_table: dict):
    bindings = []
    for table, rows in rows_by_table.items():
        for row in rows:
            if not isinstance(row, dict):
                continue
            nrow = norm(row)
            bindings.append(
                {
                    "instrumentId": g(nrow, "id", "instrument_id", "registry_id"),
                    "contractAddress": g(
                        nrow, "contract", "contract_address", "address"
                    ),
                    "chainId": g(nrow, "chain_id", "chainId"),
                    "deployTxHash": g(nrow, "tx_hash", "deploy_tx", "txhash"),
                    "status": "PENDING_REPOINT_TO_7777",
                    "sourceTable": table,
                    "sourceRowSha256": hashlib.sha256(canonical(row)).hexdigest(),
                }
            )
    return bindings


def transform_party_record(rows_by_table: dict):
    records = []
    for table, rows in rows_by_table.items():
        table_name = table.rsplit(".", 1)[-1].strip('"')
        party_type = _PARTY_TYPE.get(table_name, "OPERATIONAL")
        for row in rows:
            if not isinstance(row, dict):
                continue
            nrow = norm(row)
            records.append(
                {
                    "partyId": g(
                        nrow,
                        "id",
                        "employee_id",
                        "case_id",
                        "payment_ref",
                        "m365_user_id",
                        "contact_id",
                    ),
                    "partyType": party_type,
                    "displayName": g(nrow, "full_name", "display_name", "name"),
                    "email": g(nrow, "email"),
                    "m365ObjectId": g(nrow, "m365_object_id", "m365_user_id"),
                    "koreId": g(nrow, "kore_id"),
                    "kycStatus": g(nrow, "kyc_status"),
                    "sanctionsStatus": g(nrow, "sanctions_status"),
                    "pepStatus": g(nrow, "pep_status"),
                    "riskRating": g(nrow, "risk_rating"),
                    "status": "MIGRATED",
                    "sourceTable": table,
                    "sourceRowSha256": hashlib.sha256(canonical(row)).hexdigest(),
                    "payload": row,
                }
            )
    return records


TRANSFORMS = {
    "vault_pair": transform_vault_pair,
    "double_entry_journal": transform_double_entry,
    "instrument_binding": transform_instrument_binding,
    "party_record": transform_party_record,
}


def transform_generic(structure: str, rows_by_table: dict):
    out = []
    for table, rows in rows_by_table.items():
        for row in rows:
            if not isinstance(row, dict):
                continue
            nrow = norm(row)
            out.append(
                {
                    f"{structure}Id": g(nrow, "id"),
                    "status": "MIGRATED",
                    "sourceTable": table,
                    "sourceRowSha256": hashlib.sha256(canonical(row)).hexdigest(),
                    "payload": row,
                }
            )
    return out


def main() -> None:
    if os.environ.get(DISABLE_ENV) == "true":
        fail(f"runbook is disabled by {DISABLE_ENV}")

    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected_intent = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "verificationOnly": False,
        "movesMoney": False,
    }
    if any(intent.get(key) != value for key, value in expected_intent.items()):
        fail("executionIntentObject mismatch")

    # Gate: may only migrate over a verified stage-1 preservation snapshot.
    preserve_file = parameters.get("preserveEvidenceFile")
    preserve_sha = parameters.get("preserveEvidenceSha256")
    if not preserve_file or not preserve_sha:
        fail("preserveEvidenceFile and preserveEvidenceSha256 are required")
    preserve_path = Path(preserve_file)
    if not preserve_path.is_file():
        fail(f"preserve evidence file not found: {preserve_file}")
    preserved = json.loads(preserve_path.read_text(encoding="utf-8"))
    if hashlib.sha256(canonical(preserved)).hexdigest() != preserve_sha:
        fail("preserve evidence sha256 mismatch — snapshot tampered or wrong file")

    spec_path = Path(TARGET_SPEC_PATH)
    if not spec_path.is_file():
        fail(f"OmegaFinal target spec not found: {TARGET_SPEC_PATH}")
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    spec_sha = hashlib.sha256(canonical(spec)).hexdigest()

    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    execute = parameters.get("execute") is True
    evidence_dir = parameters.get("evidenceDir") or os.environ.get(
        "KORENET_EVIDENCE_DIR", "deployments/sovereign_evidence"
    )

    source_rows: dict[str, dict[str, list]] = {}
    crm_employee_snapshot = {}
    connection = connect_sql(_connection_string())
    try:
        connection.set_session(readonly=True)
        cursor = connection.cursor()

        # fabric estate: resolve each mapped table wherever it lives.
        for structure, tables in STRUCTURE_SOURCES.items():
            source_rows[structure] = {}
            for name in tables:
                for qualified in resolve_table(cursor, name):
                    source_rows[structure][qualified] = _read_table(cursor, qualified)

        # CRM estate: every mapped table migrates into its structure; every
        # remaining crm table falls into operational_record (catch-all).
        mapped = set()
        for structure, tables in CRM_STRUCTURE_SOURCES.items():
            source_rows.setdefault(structure, {})
            for name in tables:
                mapped.add(name)
                cursor.execute(
                    "SELECT 1 FROM INFORMATION_SCHEMA.TABLES "
                    "WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ?",
                    ("crm", name),
                )
                if not cursor.fetchone():
                    continue
                qualified = f'"crm"."{name}"'
                source_rows[structure][qualified] = _read_table(cursor, qualified)

        cursor.execute(
            "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
            "WHERE TABLE_SCHEMA = ? "
            "AND TABLE_NAME NOT IN (SELECT [value] FROM OPENJSON(?)) "
            "AND TABLE_NAME NOT IN (SELECT [value] FROM OPENJSON(?)) "
            "ORDER BY TABLE_NAME",
            (
                "crm",
                json.dumps(sorted(mapped)),
                json.dumps(sorted(CRM_INTERNAL_TABLES)),
            ),
        )
        source_rows.setdefault("operational_record", {})
        for (name,) in cursor.fetchall():
            qualified = f'"crm"."{name}"'
            source_rows["operational_record"][qualified] = _read_table(
                cursor, qualified
            )

        # employee-schema fingerprint, echoed into the pack so a stale
        # field set is visible to downstream verification
        cursor.execute(
            "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
            "WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ? ORDER BY ORDINAL_POSITION",
            ("crm", CRM_EMPLOYEE_TABLE),
        )
        cols = [r[0] for r in cursor.fetchall()]
        emp = source_rows.get("party_record", {}).get(
            f'"crm"."{CRM_EMPLOYEE_TABLE}"', []
        )
        crm_employee_snapshot = {
            "rowCount": len(emp),
            "columnCount": len(cols),
            "columnsSha256": hashlib.sha256(canonical(cols)).hexdigest(),
        }

        # read-only migration source: rolled back, never committed.
        connection.rollback()
    except SystemExit:
        connection.rollback()
        raise
    finally:
        connection.close()

    structures = {}
    counts = {}
    for structure, by_table in source_rows.items():
        transform = TRANSFORMS.get(structure)
        records = (
            transform(by_table) if transform else transform_generic(structure, by_table)
        )
        structures[structure] = records
        counts[structure] = len(records)

    orphan_vaults = sum(
        1 for r in structures.get("vault_pair", []) if r["status"] == "ORPHAN"
    )
    unpaired = sum(
        1
        for r in structures.get("double_entry_journal", [])
        if r["status"] == "MIGRATED_UNPAIRED"
    )

    document = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "correlationId": correlation_id,
        "migratedAt": datetime.now(timezone.utc).isoformat(),
        "targetSpec": TARGET_SPEC_PATH,
        "targetSpecSha256": spec_sha,
        "preserveEvidenceSha256": preserve_sha,
        "sourceDataAuthority": "mssql-azure-sql",
        "structureCounts": counts,
        "reconciliationExceptions": {
            "orphanVaultPairs": orphan_vaults,
            "unpairedJournalEntries": unpaired,
            "shadowChainIntegrity": getattr(transform_double_entry, "chain_stats", {}),
            "note": (
                "ORPHAN vault pairs have no bank-confirmation leg; "
                "MIGRATED_UNPAIRED journal rows cannot post until the bank "
                "leg is confirmed — per omegafinal-ledger-target.v1.json"
            ),
        },
        "crmEmployeeSnapshot": crm_employee_snapshot,
        "structures": structures,
    }
    digest = hashlib.sha256(canonical(document)).hexdigest()

    summary = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "migrationPackSha256": digest,
        "structureCounts": counts,
        "orphanVaultPairs": orphan_vaults,
        "unpairedJournalEntries": unpaired,
        "crmEmployeeRows": crm_employee_snapshot.get("rowCount", 0),
        "crmEmployeeColumns": crm_employee_snapshot.get("columnCount", 0),
        "shadowChainIntegrity": getattr(transform_double_entry, "chain_stats", {}),
        "mode": "EXECUTED" if execute else "DRY_RUN",
    }
    if not execute:
        summary["note"] = "execute=true writes the OmegaFinal migration pack"
        print(json.dumps(summary, sort_keys=True))
        return

    target_dir = Path(evidence_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / f"omegafinal-migration-{digest[:16]}.json"
    target.write_text(
        json.dumps(document, sort_keys=True, default=str, allow_nan=False, indent=2),
        encoding="utf-8",
    )
    summary["evidenceFile"] = str(target)
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
