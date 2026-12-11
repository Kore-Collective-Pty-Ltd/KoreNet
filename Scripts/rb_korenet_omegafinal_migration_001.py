"""RB-KORENET-OMEGAFINAL-MIGRATION-001: migrate the preserved KoreNet
estate INTO the OmegaFinal ledger structures declared in
config/blockchain/omegafinal-ledger-target.v1.json.

Runs read-only against the Azure SQL authority (KoreNetProd) through
Scripts/_sql_env.py; the transaction is rolled back, never committed.
PostgreSQL is retired (epic #7978): the former korenet_fabric database maps to
every KoreNetProd schema except [crm], and the former korenet_crm database is
the [crm] schema. Source rows are hashed as column -> value mappings (the
PostgreSQL row_to_json rendering cannot be reproduced on Azure SQL).

Fail-closed:
- executionIntentObject must match {runbookId, requestedAction,
  verificationOnly:false, movesMoney:false}
- preserveEvidenceFile + preserveEvidenceSha256 must be supplied and the
  file's canonical digest must equal the stage-1 (RB-KORENET-DATA-PRESERVE-001)
  evidence digest — migration may only run over a preserved snapshot
- an Azure SQL connection string (KORENET_SQL_CONNECTION_STRING) required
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
"""

import hashlib
import json
import os
import re
import sys
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

RUNBOOK_ID = "RB-KORENET-OMEGAFINAL-MIGRATION-001"
REQUESTED_ACTION = "MIGRATE_TO_OMEGAFINAL_STRUCTURES"
DISABLE_ENV = "KORENET_DISABLE_RB_KORENET_OMEGAFINAL_MIGRATION_001"
TARGET_SPEC_PATH = "config/blockchain/omegafinal-ledger-target.v1.json"

# Azure SQL (PostgreSQL is retired). The database is pinned so a connection
# string naming any other catalogue cannot silently redirect the read.
DATABASE = "KoreNetProd"
SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"
CRM_SCHEMA = "crm"
# PostgreSQL identifier matching is case-exact; the Azure SQL default
# collation is not. A binary collation keeps table resolution exact.
_BIN = "COLLATE Latin1_General_100_BIN2"

# structure name -> source tables, mirroring omegafinal-ledger-target.v1.json.
# former korenet_fabric (every KoreNetProd schema except [crm]):
STRUCTURE_SOURCES = {
    "vault_pair": ["Vaults", "vault_records", "vault_hydration_events"],
    "double_entry_journal": ["ShadowLedgerEntries", "ledger_accounts"],
    "bank_confirmation": ["account_records", "institution_records"],
    "instrument_binding": [
        "instrument_registry", "bond_records", "bond_issuances",
        "kore_asset_full", "kore_network_full", "crypto_wallets",
    ],
    "authority_record": ["signatory_records", "treasury_profiles"],
    "corridor_route": ["corridor_records", "liquidity_routes"],
    "evidence_anchor": [
        "genesis_runs", "genesis_section_results", "genesis_anchors",
        "evidence_bundles", "forensic_events",
    ],
}

# former korenet_crm - the [crm] schema of KoreNetProd. Every mapped table
# migrates into the OmegaFinal structure; every remaining [crm] table falls
# into operational_record (catch-all) so the whole CRM estate is preserved in
# final structures.
CRM_STRUCTURE_SOURCES = {
    "vault_pair": ["crm_vaults"],
    "bank_confirmation": [
        "bank_accounts", "crm_banking_accounts", "crm_bank_entities",
        "crm_institutions", "crm_institution_branches",
        "crm_nostro_accounts", "crm_vostro_accounts",
    ],
    "instrument_binding": [
        "crm_instruments", "crm_wallets", "crm_crypto_transactions",
        "ncd_instrument_registry", "ncd_instruments",
        "ncd_global_isin_registry", "crm_enterprise_sovereign_ncd",
    ],
    "double_entry_journal": [
        "crm_payments", "crm_revenue_records", "crm_overdrafts",
        "crm_card_fund_settlements", "crm_card_loads",
        "crm_card_loads_archive_20260919", "overdraft_facilities",
        "overdraft_drawdowns", "overdraft_extensions",
        "overdraft_releases", "overdraft_courtesy_deposits",
    ],
    "corridor_route": [
        "crm_corridor_links", "crm_rails", "crm_liquidity_positions",
    ],
    "authority_record": ["crm_treasuries"],
    "evidence_anchor": [
        "crm_audit_trail", "crm_cases", "crm_case_events",
        "ncd_audit_log", "overdraft_audit_log",
    ],
    "party_record": [
        "crm_payroll_employees", "crm_m365_users", "crm_employee_benefits",
        "crm_emergency_payroll_cases", "crm_payroll_runs",
        "crm_payroll_payments", "crm_payroll_settings",
        "crm_payroll_mt199_log", "crm_contacts", "crm_accounts",
        "crm_entities", "crm_beneficiaries", "crm_beneficiary_links",
        "crm_benefit_schemes", "crm_relationships", "crm_m365_sync_log",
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
    return json.dumps(obj, sort_keys=True, default=str, allow_nan=False).encode(
        "utf-8"
    )


def _connection_string() -> str:
    """Resolve the Azure SQL connection string, fail closed. Never printed."""
    from _sql_env import try_sql_connection_string

    raw = try_sql_connection_string(SQL_ENV_VAR)
    if not raw:
        fail(f"{SQL_ENV_VAR} is not configured")
    if re.match(r"(?i)^\s*postgres(ql)?://", raw):
        fail(
            "resolved connection string is not an Azure SQL connection string; "
            "PostgreSQL is retired"
        )
    return raw


def connect_sql(raw: str):
    """Open an Azure SQL connection for read-only use (always rolled back)."""
    from _sql_env import connect

    return connect(raw, autocommit=False, timeout=30, database=DATABASE)


def _label(schema: str, table: str) -> str:
    return f'"{schema}"."{table}"'


def fetch_rows(cursor, schema: str, table: str) -> list:
    """Every row of a table as a column -> value mapping."""
    cursor.execute(
        "SELECT * FROM [{}].[{}]".format(
            schema.replace("]", "]]"), table.replace("]", "]]")
        )
    )
    columns = [c[0] for c in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def resolve_table(cursor, name: str):
    """Former korenet_fabric tables: every schema except [crm]."""
    cursor.execute(
        "SELECT TABLE_SCHEMA FROM INFORMATION_SCHEMA.TABLES "
        f"WHERE TABLE_NAME {_BIN} = ? AND TABLE_SCHEMA <> ? "
        "ORDER BY TABLE_SCHEMA",
        (name, CRM_SCHEMA),
    )
    return [row[0] for row in cursor.fetchall()]


def row_has_bank_leg(row) -> bool:
    return any(
        _BANK_CONFIRM.search(str(k)) and v not in (None, "", 0)
        for k, v in (row.items() if isinstance(row, dict) else [])
    )


def transform_vault_pair(rows_by_table: dict):
    pairs = []
    for table, rows in rows_by_table.items():
        for row in rows:
            if not isinstance(row, dict):
                continue
            pairs.append({
                "vaultPairId": row.get("id") or row.get("vault_id") or row.get("vaultId"),
                "korenetVaultRef": table,
                "bankLegRef": row.get("bank_ref") or row.get("bankRef") or row.get("account_ref"),
                "currency": row.get("currency") or row.get("ccy"),
                "openingBalance": row.get("balance") or row.get("amount"),
                "status": "ACTIVE" if row_has_bank_leg(row) else "ORPHAN",
                "sourceRowSha256": hashlib.sha256(canonical(row)).hexdigest(),
            })
    return pairs


def transform_double_entry(rows_by_table: dict):
    entries = []
    for table, rows in rows_by_table.items():
        for row in rows:
            if not isinstance(row, dict):
                continue
            debit = row.get("debit") or row.get("debit_account") or row.get("dr_account")
            credit = row.get("credit") or row.get("credit_account") or row.get("cr_account")
            entries.append({
                "journalId": row.get("id") or row.get("entry_id") or row.get("journal_id"),
                "debitAccount": debit,
                "creditAccount": credit,
                "amount": row.get("amount"),
                "currency": row.get("currency") or row.get("ccy"),
                "correlationId": row.get("correlation_id") or row.get("correlationId"),
                "status": "NOT_POSTED" if debit and credit else "MIGRATED_UNPAIRED",
                "sourceTable": table,
                "sourceRowSha256": hashlib.sha256(canonical(row)).hexdigest(),
            })
    return entries


def transform_instrument_binding(rows_by_table: dict):
    bindings = []
    for table, rows in rows_by_table.items():
        for row in rows:
            if not isinstance(row, dict):
                continue
            bindings.append({
                "instrumentId": row.get("id") or row.get("instrument_id") or row.get("registry_id"),
                "contractAddress": row.get("contract") or row.get("contract_address") or row.get("address"),
                "chainId": row.get("chain_id") or row.get("chainId"),
                "deployTxHash": row.get("tx_hash") or row.get("deploy_tx") or row.get("txhash"),
                "status": "PENDING_REPOINT_TO_7777",
                "sourceTable": table,
                "sourceRowSha256": hashlib.sha256(canonical(row)).hexdigest(),
            })
    return bindings


def transform_party_record(rows_by_table: dict):
    records = []
    for table, rows in rows_by_table.items():
        table_name = table.rsplit(".", 1)[-1].strip('"')
        party_type = _PARTY_TYPE.get(table_name, "OPERATIONAL")
        for row in rows:
            if not isinstance(row, dict):
                continue
            records.append({
                "partyId": (
                    row.get("id") or row.get("employee_id")
                    or row.get("case_id") or row.get("payment_ref")
                    or row.get("m365_user_id") or row.get("contact_id")
                ),
                "partyType": party_type,
                "displayName": (
                    row.get("full_name") or row.get("display_name")
                    or row.get("name")
                ),
                "email": row.get("email"),
                "m365ObjectId": row.get("m365_object_id") or row.get("m365_user_id"),
                "koreId": row.get("kore_id"),
                "kycStatus": row.get("kyc_status"),
                "sanctionsStatus": row.get("sanctions_status"),
                "pepStatus": row.get("pep_status"),
                "riskRating": row.get("risk_rating"),
                "status": "MIGRATED",
                "sourceTable": table,
                "sourceRowSha256": hashlib.sha256(canonical(row)).hexdigest(),
                "payload": row,
            })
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
            out.append({
                f"{structure}Id": row.get("id"),
                "status": "MIGRATED",
                "sourceTable": table,
                "sourceRowSha256": hashlib.sha256(canonical(row)).hexdigest(),
                "payload": row,
            })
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

    # One Azure SQL authority holds both estates; the [crm] schema must be
    # present or the CRM estate cannot migrate (fail closed below).
    raw_connection = _connection_string()

    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    execute = parameters.get("execute") is True
    evidence_dir = parameters.get("evidenceDir") or os.environ.get(
        "KORENET_EVIDENCE_DIR", "deployments/sovereign_evidence"
    )

    source_rows: dict[str, dict[str, list]] = {}
    crm_employee_snapshot = {}
    connection = connect_sql(raw_connection)
    connection.set_session(readonly=True)
    try:
        with closing(connection.cursor()) as cursor:
            for structure, tables in STRUCTURE_SOURCES.items():
                source_rows[structure] = {}
                for name in tables:
                    for schema in resolve_table(cursor, name):
                        source_rows[structure][_label(schema, name)] = fetch_rows(
                            cursor, schema, name
                        )

            cursor.execute(
                "SELECT COUNT(*) FROM INFORMATION_SCHEMA.SCHEMATA "
                f"WHERE SCHEMA_NAME {_BIN} = ?",
                (CRM_SCHEMA,),
            )
            if not cursor.fetchone()[0]:
                fail(
                    f"[{CRM_SCHEMA}] schema not found - korenet_crm estate must "
                    "migrate too"
                )
            mapped = set()
            for structure, tables in CRM_STRUCTURE_SOURCES.items():
                source_rows.setdefault(structure, {})
                for name in tables:
                    mapped.add(name)
                    cursor.execute(
                        "SELECT 1 FROM INFORMATION_SCHEMA.TABLES "
                        f"WHERE TABLE_SCHEMA {_BIN} = ? AND TABLE_NAME {_BIN} = ?",
                        (CRM_SCHEMA, name),
                    )
                    if not cursor.fetchone():
                        continue
                    source_rows[structure][_label(CRM_SCHEMA, name)] = fetch_rows(
                        cursor, CRM_SCHEMA, name
                    )
            # operational_record catch-all: every remaining [crm] table.
            cursor.execute(
                "SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES "
                f"WHERE TABLE_SCHEMA {_BIN} = ? "
                "AND TABLE_NAME NOT IN (SELECT [value] FROM OPENJSON(?)) "
                "AND TABLE_NAME NOT IN (SELECT [value] FROM OPENJSON(?)) "
                "ORDER BY TABLE_NAME",
                (
                    CRM_SCHEMA,
                    json.dumps(sorted(mapped)),
                    json.dumps(sorted(CRM_INTERNAL_TABLES)),
                ),
            )
            source_rows.setdefault("operational_record", {})
            for (name,) in cursor.fetchall():
                source_rows["operational_record"][_label(CRM_SCHEMA, name)] = (
                    fetch_rows(cursor, CRM_SCHEMA, name)
                )
            # employee-schema fingerprint, echoed into the pack so a stale
            # field set is visible to downstream verification
            cursor.execute(
                "SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS "
                f"WHERE TABLE_SCHEMA {_BIN} = ? AND TABLE_NAME {_BIN} = ? "
                "ORDER BY ORDINAL_POSITION",
                (CRM_SCHEMA, CRM_EMPLOYEE_TABLE),
            )
            cols = [r[0] for r in cursor.fetchall()]
            emp = source_rows.get("party_record", {}).get(
                _label(CRM_SCHEMA, CRM_EMPLOYEE_TABLE), []
            )
            crm_employee_snapshot = {
                "rowCount": len(emp),
                "columnCount": len(cols),
                "columnsSha256": hashlib.sha256(canonical(cols)).hexdigest(),
            }
    finally:
        # Read-only by construction: never commit.
        connection.rollback()
        connection.close()

    structures = {}
    counts = {}
    for structure, by_table in source_rows.items():
        transform = TRANSFORMS.get(structure)
        records = (
            transform(by_table)
            if transform
            else transform_generic(structure, by_table)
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
        "structureCounts": counts,
        "reconciliationExceptions": {
            "orphanVaultPairs": orphan_vaults,
            "unpairedJournalEntries": unpaired,
            "note": (
                "ORPHAN vault pairs have no bank-confirmation leg; "
                "MIGRATED_UNPAIRED journal rows cannot post until the bank "
                "leg is confirmed — per omegafinal-ledger-target.v1.json"
            ),
        },
        "sourceDataAuthority": "mssql-azure-sql",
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
