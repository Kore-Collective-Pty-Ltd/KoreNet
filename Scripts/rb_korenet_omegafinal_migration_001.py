"""RB-KORENET-OMEGAFINAL-MIGRATION-001: migrate the preserved Postgres
estate INTO the OmegaFinal ledger structures declared in
config/blockchain/omegafinal-ledger-target.v1.json.

Runs read-only against Postgres. After this stage Postgres is demoted to
evidence + read-replica only and is never again the system of record.

Fail-closed:
- executionIntentObject must match {runbookId, requestedAction,
  verificationOnly:false, movesMoney:false}
- preserveEvidenceFile + preserveEvidenceSha256 must be supplied and the
  file's canonical digest must equal the stage-1 (RB-KORENET-DATA-PRESERVE-001)
  evidence digest — migration may only run over a preserved snapshot
- KORENET_PG_CONNECTION_STRING required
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
from datetime import datetime, timezone
from pathlib import Path

RUNBOOK_ID = "RB-KORENET-OMEGAFINAL-MIGRATION-001"
REQUESTED_ACTION = "MIGRATE_TO_OMEGAFINAL_STRUCTURES"
DISABLE_ENV = "KORENET_DISABLE_RB_KORENET_OMEGAFINAL_MIGRATION_001"
TARGET_SPEC_PATH = "config/blockchain/omegafinal-ledger-target.v1.json"

# structure name -> source tables, mirroring omegafinal-ledger-target.v1.json.
# korenet_fabric (KORENET_PG_CONNECTION_STRING):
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

# korenet_crm (KORENET_CRM_PG_CONNECTION_STRING) - separate database, same
# server. Every mapped table migrates into the OmegaFinal structure; every
# remaining public table falls into operational_record (catch-all) so the
# whole CRM estate is preserved in final structures.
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
    return json.dumps(obj, sort_keys=True, default=str, allow_nan=False).encode("utf-8")


def connect_postgres(raw: str):
    try:
        import psycopg2
    except ImportError:
        fail("psycopg2 is not installed")
    if raw.startswith(("postgres://", "postgresql://")) or ";" not in raw:
        return psycopg2.connect(raw)
    values = {}
    for item in raw.split(";"):
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        values[key.strip().lower().replace(" ", "")] = value.strip()
    return psycopg2.connect(
        host=values.get("host") or values.get("server"),
        port=values.get("port", "5432"),
        dbname=values.get("database"),
        user=values.get("username") or values.get("userid") or values.get("user"),
        password=values.get("password"),
        sslmode="require",
    )


def resolve_table(cursor, name: str):
    cursor.execute(
        "SELECT table_schema FROM information_schema.tables "
        "WHERE table_name = %s AND table_schema NOT IN ('pg_catalog', 'information_schema') "
        "ORDER BY table_schema",
        (name,),
    )
    return [f'"{row[0]}"."{name}"' for row in cursor.fetchall()]


def row_has_bank_leg(row) -> bool:
    return any(
        _BANK_CONFIRM.search(str(k)) and v not in (None, "", 0)
        for k, v in (row.items() if isinstance(row, dict) else [])
    )


def cget(row: dict, *names):
    """Case-insensitive dict get — source tables mix Id/id, Balance/balance."""
    lowered = {str(k).lower(): v for k, v in row.items()}
    for n in names:
        v = lowered.get(n.lower())
        if v not in (None, ""):
            return v
    return None


def transform_vault_pair(rows_by_table: dict):
    pairs = []
    for table, rows in rows_by_table.items():
        for row in rows:
            if not isinstance(row, dict):
                continue
            pairs.append(
                {
                    "vaultPairId": cget(row, "id", "vault_id", "vaultId"),
                    "korenetVaultRef": table,
                    "bankLegRef": cget(row, "bank_ref", "bankRef", "account_ref"),
                    "currency": cget(row, "currency", "ccy"),
                    "openingBalance": cget(row, "balance", "amount", "openingBalance"),
                    "status": "ACTIVE" if row_has_bank_leg(row) else "ORPHAN",
                    "sourceRowSha256": hashlib.sha256(canonical(row)).hexdigest(),
                }
            )
    return pairs


def transform_double_entry(rows_by_table: dict):
    entries = []
    for table, rows in rows_by_table.items():
        for row in rows:
            if not isinstance(row, dict):
                continue
            debit = (
                row.get("debit") or row.get("debit_account") or row.get("dr_account")
            )
            credit = (
                row.get("credit") or row.get("credit_account") or row.get("cr_account")
            )
            entries.append(
                {
                    "journalId": row.get("id")
                    or row.get("entry_id")
                    or row.get("journal_id"),
                    "debitAccount": debit,
                    "creditAccount": credit,
                    "amount": row.get("amount"),
                    "currency": row.get("currency") or row.get("ccy"),
                    "correlationId": row.get("correlation_id")
                    or row.get("correlationId"),
                    "status": "POSTED" if debit and credit else "MIGRATED_UNPAIRED",
                    "sourceTable": table,
                    "sourceRowSha256": hashlib.sha256(canonical(row)).hexdigest(),
                }
            )
    return entries


def transform_instrument_binding(rows_by_table: dict):
    bindings = []
    for table, rows in rows_by_table.items():
        for row in rows:
            if not isinstance(row, dict):
                continue
            bindings.append(
                {
                    "instrumentId": row.get("id")
                    or row.get("instrument_id")
                    or row.get("registry_id"),
                    "contractAddress": row.get("contract")
                    or row.get("contract_address")
                    or row.get("address"),
                    "chainId": row.get("chain_id") or row.get("chainId"),
                    "deployTxHash": row.get("tx_hash")
                    or row.get("deploy_tx")
                    or row.get("txhash"),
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
            records.append(
                {
                    "partyId": (
                        row.get("id")
                        or row.get("employee_id")
                        or row.get("case_id")
                        or row.get("payment_ref")
                        or row.get("m365_user_id")
                        or row.get("contact_id")
                    ),
                    "partyType": party_type,
                    "displayName": (
                        row.get("full_name")
                        or row.get("display_name")
                        or row.get("name")
                    ),
                    "email": row.get("email"),
                    "m365ObjectId": row.get("m365_object_id")
                    or row.get("m365_user_id"),
                    "koreId": row.get("kore_id"),
                    "kycStatus": row.get("kyc_status"),
                    "sanctionsStatus": row.get("sanctions_status"),
                    "pepStatus": row.get("pep_status"),
                    "riskRating": row.get("risk_rating"),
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
            out.append(
                {
                    f"{structure}Id": row.get("id"),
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

    raw_connection = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not raw_connection:
        fail("KORENET_PG_CONNECTION_STRING is not configured")
    crm_connection = os.environ.get("KORENET_CRM_PG_CONNECTION_STRING", "").strip()
    if not crm_connection:
        fail(
            "KORENET_CRM_PG_CONNECTION_STRING is not configured - "
            "korenet_crm estate must migrate too"
        )

    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    execute = parameters.get("execute") is True
    evidence_dir = parameters.get("evidenceDir") or os.environ.get(
        "KORENET_EVIDENCE_DIR", "deployments/sovereign_evidence"
    )

    source_rows: dict[str, dict[str, list]] = {}
    with connect_postgres(raw_connection) as connection:
        connection.set_session(readonly=True)
        with connection.cursor() as cursor:
            for structure, tables in STRUCTURE_SOURCES.items():
                source_rows[structure] = {}
                for name in tables:
                    for qualified in resolve_table(cursor, name):
                        cursor.execute(f"SELECT row_to_json(t) FROM {qualified} t")
                        source_rows[structure][qualified] = [
                            row[0] for row in cursor.fetchall()
                        ]

    crm_employee_snapshot = {}
    with connect_postgres(crm_connection) as connection:
        connection.set_session(readonly=True)
        with connection.cursor() as cursor:
            mapped = set()
            for structure, tables in CRM_STRUCTURE_SOURCES.items():
                source_rows.setdefault(structure, {})
                for name in tables:
                    mapped.add(name)
                    cursor.execute(
                        "SELECT 1 FROM information_schema.tables "
                        "WHERE table_schema = 'public' AND table_name = %s",
                        (name,),
                    )
                    if not cursor.fetchone():
                        continue
                    qualified = f'korenet_crm.public."{name}"'
                    cursor.execute(f'SELECT row_to_json(t) FROM public."{name}" t')
                    source_rows[structure][qualified] = [
                        row[0] for row in cursor.fetchall()
                    ]
            # operational_record catch-all: every remaining public table.
            cursor.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' "
                "AND table_name <> ALL(%s) "
                "AND table_name <> ALL(%s) ORDER BY table_name",
                (list(mapped), list(CRM_INTERNAL_TABLES)),
            )
            source_rows.setdefault("operational_record", {})
            for (name,) in cursor.fetchall():
                qualified = f'korenet_crm.public."{name}"'
                cursor.execute(f'SELECT row_to_json(t) FROM public."{name}" t')
                source_rows["operational_record"][qualified] = [
                    row[0] for row in cursor.fetchall()
                ]
            # employee-schema fingerprint, echoed into the pack so a stale
            # field set is visible to downstream verification
            cursor.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'public' AND table_name = %s "
                "ORDER BY ordinal_position",
                (CRM_EMPLOYEE_TABLE,),
            )
            cols = [r[0] for r in cursor.fetchall()]
            emp = source_rows.get("party_record", {}).get(
                f'korenet_crm.public."{CRM_EMPLOYEE_TABLE}"', []
            )
            crm_employee_snapshot = {
                "rowCount": len(emp),
                "columnCount": len(cols),
                "columnsSha256": hashlib.sha256(canonical(cols)).hexdigest(),
            }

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
        "postgresPostState": "EVIDENCE_AND_READ_REPLICA_ONLY",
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
