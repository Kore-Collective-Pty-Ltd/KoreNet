# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""RB-PG-TO-SQL-MIGRATION-001 — OmegaFinal DC8: PostgreSQL -> Azure SQL
domain data migration.

RETIRED: the cutover this runbook executes is complete — KoreNetProd (Azure
SQL) is authoritative and the PostgreSQL source estate no longer exists. This
script is retained as provenance of the completed operation and fails closed
if invoked. Do not re-enable without a standing owner directive.

Copies declared source tables from PostgreSQL (READ ONLY) into the EF-owned
Azure SQL target surface. Copy only — this runbook never cuts authority,
never writes to Postgres, never issues DDL (schemas are
db/azure-sql/001_schemas.sql, tables are KoreNetSqlDbContext migrations or
generated consolidation DDL under db/azure-sql/).

Sources may span many databases on the source server: each spec entry may
carry sourceDb; a pooled read-only connection is opened per database. The
hand-declared DOMAIN_MIGRATIONS may be extended with a generated spec via
parameters.specFile (repo-relative path to a consolidated.spec.json);
duplicate (sourceDb, source, target) entries are dropped.

Fail-closed doctrine (A42):
- money travels as Decimal; float-sourced values are copied via exact repr
  AND recorded as DATA_QUALITY exceptions — never rounded or re-derived
- identifiers are never regenerated; deterministic source keys are reused
- rows that cannot satisfy target constraints are exceptions, not repairs
- settlement rows may claim FINAL/ACKNOWLEDGED only with a linked bank
  acknowledgement (target check constraint enforces; we never bypass)
- internally generated acknowledgements carry is_internally_generated=1

execute=false (default) emits a full migration plan JSON to stdout and
touches nothing. execute=true performs the gated copy with a commit per
table (natural-key dedup makes every table idempotent for retry) and emits
a hash-addressed evidence pack under KORENET_EVIDENCE_DIR.

Required env:
  KORENET_RUNBOOK_PARAMETERS  JSON (executionIntentObject, domain, execute,
                              backupEvidenceSha256, schemaReadinessEvidenceSha256,
                              targetServer, targetDatabase, correlationId,
                              idempotencyKey, evidenceDir)
  KORENET_PG_CONNECTION_STRING   source (session forced read-only)
  KORENET_SQL_CONNECTION_STRING  target ODBC string (or Entra az-token path)
  KORENET_CORRELATION_ID
  KORENET_EVIDENCE_DIR
"""

import hashlib
import itertools
import json
import os
import re
import struct
import subprocess
import sys
import time
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

RUNBOOK_ID = "RB-PG-TO-SQL-MIGRATION-001"
REQUESTED_ACTION = "MIGRATE_POSTGRES_TO_SQL"
DISABLE_ENV = "KORENET_DISABLE_RB_PG_TO_SQL_MIGRATION_001"

BATCH_SIZE = 500
PG_STATEMENT_TIMEOUT_MS = 600000

# Check-constraint vocabularies owned by the EF model
# (src/KoreNet.AzureSql). A value outside the list is a row-level exception —
# the row is skipped and reported, never coerced.
TARGET_ENUMS = {
    "tier": {"DEFENSIBLE", "UNPOSTED", "IMPLAUSIBLE", "UNCLASSIFIED"},
    "charge_bearer": {"OUR", "SHA", "BEN"},
    "side": {"CREDIT", "DEBIT"},
    "direction": {"DEBIT", "CREDIT"},
    "purpose": {
        "SAFEGUARDING",
        "OPERATIONAL",
        "SETTLEMENT",
        "NOSTRO",
        "SUSPENSE",
        "FEE",
    },
    "state": {
        "PENDING",
        "SUBMITTED",
        "ACKNOWLEDGED",
        "FINAL",
        "REJECTED",
        "RETURNED",
        "OPEN",
        "INVESTIGATING",
        "RESOLVED",
        "WRITTEN_OFF",
    },
    "outcome": {
        "INGESTED",
        "NO_STATEMENT",
        "UNBALANCED",
        "PARSE_FAILED",
        "TRANSPORT_FAILED",
        "NOT_CONFIGURED",
    },
    "provenance": {
        "EXTERNAL_BANK",
        "EXTERNAL_PROVIDER",
        "INTERNAL_GENERATED",
        "DERIVED",
    },
    "reporting_state": {
        "CODE_DEFINED",
        "RESOURCE_DISCOVERED",
        "RESOURCE_PROVISIONED",
        "RESOURCE_HEALTHY",
        "RESOURCE_CERTIFIED",
        "BLOCKED_BY_EXTERNAL_DEPENDENCY",
    },
    "signer_kind": {"HUMAN", "AUTOMATED"},
    "severity": {"BLOCKING", "HIGH", "MEDIUM", "LOW"},
    "compliance_status": {"PENDING", "PASS", "FAIL", "ERROR"},
}

# settlement.payment.current_state -> settlement.settlements.state when bank
# acknowledgement evidence is NOT linked. FINAL/ACKNOWLEDGED are unreachable
# without ack evidence — never manufactured.
SETTLEMENT_STATE_FALLBACK = {
    "SETTLED": "SUBMITTED",
    "SETTLED_INTERNAL": "SUBMITTED",
    "SUBMITTED": "SUBMITTED",
    "PENDING": "PENDING",
    "REJECTED": "REJECTED",
    "RETURNED": "RETURNED",
}
SETTLEMENT_STATE_WITH_ACK = {
    "SETTLED": "FINAL",
    "SETTLED_INTERNAL": "FINAL",
    "ACKNOWLEDGED": "ACKNOWLEDGED",
}

_UUID_RE = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-" r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)


def fail(message: str) -> None:
    print(json.dumps({"status": "FAILED", "error": message}), file=sys.stderr)
    raise SystemExit(2)


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, default=str, allow_nan=False).encode("utf-8")


def sha256(obj) -> str:
    return hashlib.sha256(canonical(obj)).hexdigest()


def _row_key_value(v):
    """Deterministic per-value normalisation for row identity hashing —
    bytea hex (memory addresses in str() would differ run to run), temporal
    isoformat, exact numerics, recursive containers."""
    if isinstance(v, (bytes, bytearray, memoryview)):
        return "0x" + bytes(v).hex()
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, dict):
        return {
            str(k): _row_key_value(x)
            for k, x in sorted(v.items(), key=lambda i: str(i[0]))
        }
    if isinstance(v, (list, tuple)):
        return [_row_key_value(x) for x in v]
    return v


def row_digest(row) -> str:
    norm = {str(k): _row_key_value(v) for k, v in row.items()}
    return hashlib.sha256(canonical(norm)).hexdigest()


def _nk_str(v, ml=0) -> str:
    """Natural-key canonicalisation shared by dedup and reconciliation.
    psycopg2 yields uuid.UUID (lowercase); pyodbc yields uppercase,
    brace-wrapped GUID strings — without folding, cross-driver key
    comparisons never match (observed: every PG row re-inserted, then
    reconciliation reporting targetRows=0)."""
    if v is None:
        return "None"
    s = str(v)
    if ml > 0 and isinstance(v, str):
        s = s[:ml]
    return s.strip().lower().strip("{}")


# ---------------------------------------------------------------------------
# Declared domain migrations. Every table pair is explicit — nothing is
# crawled, nothing is guessed. `candidates` lists are resolved against the
# real source schema at run time; the first existing column wins and the
# resolution is recorded in the evidence pack.
# ---------------------------------------------------------------------------

DOMAIN_MIGRATIONS = {
    "PAYMENT_LIFECYCLE": [
        {
            "source": "railsync.canonical_payment",
            "target": "payments.payment_instructions",
            "naturalKey": ["idempotency_key"],
            "candidates": {
                "idempotency_key": ["idempotency_key", "uetr", "id"],
                "uetr": ["uetr"],
                "kore_id": ["kore_id"],
                "end_to_end_id": ["end_to_end_id"],
                "instruction_id": ["instruction_id", "id"],
                "external_reference": ["external_reference", "reference"],
                "status": ["status", "payment_status", "current_state"],
                "instruction_type": ["instruction_type", "payment_type", "rail"],
                "amount": ["amount", "expected_net_amount", "expected_gross_amount"],
                "currency": ["currency"],
                "settlement_amount": ["settlement_amount"],
                "settlement_currency": ["settlement_currency"],
                "charge_bearer": ["charge_bearer"],
                "debtor_account": [
                    "debtor_account",
                    "ordering_account_id",
                    "payer_account",
                ],
                "debtor_name": ["debtor_name", "payer_name"],
                "debtor_bic": ["debtor_bic", "ordering_bic", "payer_bic"],
                "creditor_account": [
                    "creditor_account",
                    "receiving_account",
                    "payee_account",
                ],
                "creditor_name": ["creditor_name", "beneficiary_name", "payee_name"],
                "creditor_bic": ["creditor_bic", "beneficiary_bic", "payee_bic"],
                "clearing_rail": ["clearing_rail", "rail"],
                "remittance_information": [
                    "remittance_information",
                    "remittance",
                    "narrative",
                ],
                "value_date": ["value_date", "value_date_expected"],
                "correlation_id": ["correlation_id"],
                "created_at": ["created_at"],
                "created_by": ["created_by", "initiated_by"],
                "source_system": ["source_system"],
            },
            "literals": {
                "instruction_type": "MIGRATED",
                "tier": "UNCLASSIFIED",
                "charge_bearer": "SHA",
                "status": "MIGRATED",
                "created_by": "pg-sql-migration",
            },
            "computed": {"correlation_id": "correlation_fallback"},
        },
        # Escrow-dispatched instructions are the real parents of the
        # settlement.payment rows whose instruction_id/uetr never reached
        # railsync.canonical_payment (BANK-LEG-*, DDMM-pattern internal and
        # INTERNAL-JOINT-ESCROW refs). Migrating them as payment_instructions
        # keeps the settlements' instruction_pk resolvable via the uetr keymap.
        {
            "source": "public.EscrowSettlements",
            "target": "payments.payment_instructions",
            "naturalKey": ["idempotency_key"],
            "candidates": {
                "idempotency_key": ["EscrowId"],
                "uetr": ["Uetr"],
                "end_to_end_id": ["Uetr"],
                "instruction_id": ["BankInstructionReference"],
                "external_reference": ["ClientPortalRef"],
                "provider_reference": ["TreasuryHoldId"],
                "status": ["FinalStatus"],
                "amount": ["Amount"],
                "currency": ["Currency"],
                "creditor_name": ["BeneficiaryAccountName"],
                "creditor_account": ["BeneficiaryAccountNumber"],
                "creditor_bic": ["BeneficiaryRoutingNumber"],
                "remittance_information": ["Purpose"],
                "value_date": ["CompletedAt"],
                "created_at": ["CreatedAt"],
                "created_by": ["TreasurySignerName"],
            },
            "literals": {
                "instruction_type": "ESCROW",
                "tier": "UNCLASSIFIED",
                "charge_bearer": "SHA",
                "debtor_name": "KoreNet Treasury Escrow",
                "source_system": "public.EscrowSettlements",
            },
            "computed": {"correlation_id": "correlation_fallback"},
        },
    ],
    "SETTLEMENT_STATE": [
        {
            "source": "settlement.inward_statements",
            "target": "settlement.bank_statements",
            "naturalKey": ["bank_bic", "statement_id"],
            "candidates": {
                "statement_id": [
                    "statement_id",
                    "statement_reference",
                    "statement_number",
                ],
                "account_identifier": ["account_identifier", "account", "account_id"],
                "account_name": ["account_name", "bank_name"],
                "currency": ["currency"],
                "credit_total": ["credit_total"],
                "debit_total": ["debit_total"],
                "entry_count": ["entry_count"],
                "statement_date": ["statement_date", "closing_balance_date"],
                "period_from": ["period_from", "opening_balance_date"],
                "period_to": ["period_to", "closing_balance_date"],
                "collected_at": [
                    "collected_at",
                    "captured_at",
                    "created_at",
                    "ingested_at",
                ],
                "correlation_id": ["correlation_id"],
            },
            "literals": {
                "source_channel": "PG_MIGRATION",
                "source_format": "POSTGRES_ROW",
                "source_file_name": "settlement.inward_statements",
                "balanced": 0,
            },
            "computed": {
                "source_sha256": "row_sha256",
                "bank_bic": "nostro_bic",
                "correlation_id": "correlation_fallback",
                "opening_balance": "fallback:nostro_balance:opening",
                "closing_balance": "fallback:nostro_balance:closing",
            },
        },
        {
            "source": "settlement.inward_statement_entries",
            "target": "settlement.bank_statement_entries",
            "naturalKey": ["statement_pk", "entry_ref"],
            "candidates": {
                "entry_ref": ["entry_ref", "entry_reference", "reference", "id"],
                "amount": ["amount"],
                "currency": ["currency"],
                "value_date": ["value_date"],
                "booking_date": ["booking_date"],
                "counterparty": ["counterparty", "counter_party", "counterparty_name"],
                "counterparty_account": ["counterparty_account", "counterparty_acct"],
                "remittance": ["remittance", "narrative", "remittance_information"],
                "uetr": ["uetr"],
                "end_to_end_id": ["end_to_end_id"],
                "bank_reference": [
                    "bank_reference",
                    "account_servicer_reference",
                    "account_owner_reference",
                ],
            },
            "literals": {},
            # credit_debit carries ISO 20022 codes -> target CREDIT/DEBIT vocab
            "computed": {
                "side": 'map:credit_debit|{"CRDT": "CREDIT", "DBIT": "DEBIT", "C": "CREDIT", "D": "DEBIT", "CREDIT": "CREDIT", "DEBIT": "DEBIT"}'
            },
            "parentKey": {
                "column": "statement_pk",
                "parentTarget": "settlement.bank_statements",
                "childSourceJoin": ["statement_id"],
                # child.statement_id carries the parent SOURCE row's `id`
                # (uuid), not the natural key — resolve via a two-hop map:
                # src id -> src natural key -> target surrogate pk.
                "parentSourceJoin": ["id"],
                "parentKeyColumns": ["statement_id"],
            },
        },
        {
            "source": "settlement.bank_ack",
            "target": "settlement.bank_acknowledgements",
            "naturalKey": ["bank_bic", "bank_reference"],
            "candidates": {
                "bank_reference": [
                    "bank_reference",
                    "instruction_ref",
                    "reference",
                    "bank_ref",
                    "stmt_ref",
                ],
                "message_type": ["message_type", "msg_type"],
                "status": ["ack_status", "status"],
                "reason_code": ["reason_code", "reason"],
                "acknowledged_amount": ["acknowledged_amount", "amount"],
                "currency": ["currency"],
                "uetr": ["uetr", "payment_id"],
                "end_to_end_id": ["end_to_end_id"],
                "bank_timestamp": ["bank_timestamp", "acknowledged_at", "created_at"],
                "correlation_id": ["correlation_id"],
            },
            "literals": {
                "message_type": "MIGRATED",
                "source_channel": "PG_MIGRATION",
            },
            "computed": {
                "source_sha256": "row_sha256",
                "bank_bic": "coalesce:swift,bank_name",
                "bank_reference": "internal_ref_fallback",
                "is_internally_generated": "internal_ack_flag",
                "correlation_id": "correlation_fallback",
            },
        },
        {
            "source": "settlement.inward_confirmations",
            "target": "settlement.bank_acknowledgements",
            "naturalKey": ["bank_bic", "bank_reference"],
            "candidates": {
                "bank_reference": [
                    "bank_reference",
                    "statement_ref",
                    "instruction_ref",
                    "reference",
                    "id",
                ],
                "message_type": ["message_type", "source", "msg_type"],
                "status": ["ack_status", "status"],
                "reason_code": ["reason_code", "reason"],
                "acknowledged_amount": ["acknowledged_amount", "amount"],
                "currency": ["currency"],
                "uetr": ["uetr"],
                "end_to_end_id": ["end_to_end_id"],
                "bank_timestamp": ["bank_timestamp", "captured_at", "created_at"],
                "correlation_id": ["correlation_id"],
            },
            "literals": {"source_channel": "PG_MIGRATION"},
            "computed": {
                "source_sha256": "row_sha256",
                "bank_bic": "coalesce:swift,bank_name",
                "bank_reference": "internal_ref_fallback",
                "is_internally_generated": "internal_ack_flag",
                "message_type": "confirmation_msg_type",
                "correlation_id": "correlation_fallback",
            },
        },
        {
            "source": "settlement.payment",
            "target": "settlement.settlements",
            "naturalKey": ["settlement_reference"],
            "candidates": {
                "settlement_reference": ["settlement_reference", "reference", "id"],
                "amount": ["amount"],
                "currency": ["currency"],
                "submitted_at": ["submitted_at", "created_at"],
                "acknowledged_at": ["acknowledged_at"],
                "became_final_at": ["became_final_at", "final_at", "settled_at"],
                "correlation_id": ["correlation_id"],
                "created_at": ["created_at"],
                "last_error": ["last_error", "error"],
            },
            "literals": {},
            "computed": {
                "state": "settlement_state_map",
                "instruction_pk": "instruction_pk_remap",
                "acknowledgement_pk": "ack_pk_remap",
            },
            "parentKey": None,  # handled by computed remaps above
        },
    ],
    "LEDGER_ENTRIES": [
        {
            "source": "ledger.ledger_accounts",
            "target": "ledger.accounts",
            "naturalKey": ["account_code"],
            "candidates": {
                "account_code": [
                    "account_code",
                    "code",
                    "account_id",
                    "ledger_account_code",
                ],
                "account_name": ["account_name", "name", "title"],
                "currency": ["currency"],
                "kore_id": ["kore_id"],
                "beneficial_owner": ["beneficial_owner", "owner_id", "owner"],
                "opened_at": ["opened_at", "created_at"],
                "closed_at": ["closed_at"],
            },
            "literals": {"purpose": "OPERATIONAL"},
            # Declared source account_type -> target purpose vocabulary map
            # (auditable in columnResolution). Anything unmapped surfaces as
            # an ENUM_MISMATCH exception rather than being coerced silently.
            "computed": {
                "is_active": "active_flag",
                "purpose": 'map:account_type|{"NOSTRO": "NOSTRO", "NOSTRO_CLIENT": "NOSTRO", "VAULT": "OPERATIONAL", "MASTER_VAULT_REPAIR": "OPERATIONAL", "SEED_SOURCE": "SUSPENSE", "SEED_PROVENANCE": "SUSPENSE", "ESCROW_PENDING": "SUSPENSE", "MASTER": "OPERATIONAL", "BENEFICIARY": "OPERATIONAL", "MIGRATED_SOURCE": "OPERATIONAL", "FEE": "FEE", "SETTLEMENT": "SETTLEMENT", "SUSPENSE": "SUSPENSE", "OPERATIONAL": "OPERATIONAL", "SAFEGUARDING": "SAFEGUARDING"}',
            },
        },
        # ShadowLedgerEntries -> ledger.journal_* is declared BLOCKED in the
        # spec: double-entry pairing needs an account-resolution policy, and
        # the raw shadow surface needs its own shadow_ledger tables. Reported
        # in the plan; never guessed.
    ],
    "RECONCILIATION_STATE": [
        {
            "source": "railsync.reconciliation_break",
            "target": "reconciliation.breaks",
            "naturalKey": ["break_reference"],
            "candidates": {
                "break_reference": ["break_reference", "break_id", "reference", "id"],
                "break_type": ["break_type", "type", "category"],
                "state": ["state", "status"],
                "severity": ["severity"],
                "internal_amount": ["internal_amount", "expected_amount", "our_amount"],
                "external_amount": ["external_amount", "actual_amount", "bank_amount"],
                "variance": ["variance", "amount_variance", "difference"],
                "currency": ["currency"],
                "opened_at": ["opened_at", "created_at"],
                "first_escalated_at": ["first_escalated_at", "last_escalated_at"],
                "closed_at": ["closed_at", "resolved_at"],
                "resolution": ["resolution", "resolution_notes"],
                "assigned_to": ["assigned_to", "owner_queue", "resolved_by"],
                "correlation_id": ["correlation_id"],
            },
            "literals": {
                "break_type": "MIGRATED",
                "state": "OPEN",
                "severity": "MEDIUM",
            },
            "computed": {
                "detail": "json_detail",
                "correlation_id": "correlation_fallback",
            },
        },
    ],
}

# Columns SQL Server generates itself — never supplied by the copy.
IDENTITY_SUFFIX = ("_pk",)


# ---------------------------------------------------------------------------
# Connections
# ---------------------------------------------------------------------------


def _pg_base_params(raw: str) -> dict:
    """Parse either DSN shape into psycopg2 kwargs (dbname filled later)."""
    if raw.startswith(("postgres://", "postgresql://")) or ";" not in raw:
        u = urllib.parse.urlparse(raw)
        return {
            "host": u.hostname,
            "port": u.port or 5432,
            "user": urllib.parse.unquote(u.username or ""),
            "password": urllib.parse.unquote(u.password or ""),
            "dbname": (u.path or "").lstrip("/") or None,
            "sslmode": "require",
        }
    values = {}
    for item in raw.split(";"):
        if "=" not in item:
            continue
        key, value = item.split("=", 1)
        values[key.strip().lower().replace(" ", "")] = value.strip()
    return {
        "host": values.get("host") or values.get("server"),
        "port": values.get("port", "5432"),
        "dbname": values.get("database"),
        "user": values.get("username") or values.get("userid") or values.get("user"),
        "password": values.get("password"),
        "sslmode": "require",
    }


def connect_postgres(raw: str, dbname: str = None):
    """Source session, forced read-only. dbname overrides the DSN's database —
    the consolidated migration fans out across many source databases on the
    same server from one connection string."""
    try:
        import psycopg2
    except ImportError:
        fail("psycopg2 is not installed")
    if dbname is None and (
        raw.startswith(("postgres://", "postgresql://")) or ";" not in raw
    ):
        conn = psycopg2.connect(raw)
    else:
        params = _pg_base_params(raw)
        if dbname:
            params["dbname"] = dbname
        conn = psycopg2.connect(**params)
    conn.set_session(readonly=True)
    with conn.cursor() as cur:
        cur.execute(f"SET statement_timeout = {PG_STATEMENT_TIMEOUT_MS}")
    return conn


def _datetimeoffset_converter(raw):
    """pyodbc lacks SQL_SS_TIMESTAMPOFFSET (-155) support in some builds;
    wire format is 'YYYY-MM-DD HH:MM:SS[.ffffff] +HH:MM'. Instant preserved."""
    if raw is None:
        return None
    if isinstance(raw, (bytes, bytearray)):
        for enc in ("utf-8", "utf-16-le"):
            try:
                s = raw.decode(enc)
                break
            except UnicodeDecodeError:
                s = None
        if s is None:
            return bytes(raw)
    else:
        s = str(raw)
    s = s.strip()
    date_part, _, off = s.rpartition(" ")
    try:
        dt = datetime.fromisoformat(date_part)
    except ValueError:
        return s
    if off:
        try:
            sign = 1 if off[0] == "+" else -1
            hh, mm = off[1:].split(":")
            dt = dt - sign * timedelta(hours=int(hh), minutes=int(mm))
        except (ValueError, IndexError):
            pass
    return dt


def connect_sql(parameters: dict):
    """Target: KORENET_SQL_CONNECTION_STRING when present; otherwise the
    Entra-token ODBC path used by db/azure-sql/apply_sql.py."""
    import pyodbc  # noqa: F401 — imported late so plan tooling degrades cleanly

    raw = os.environ.get("KORENET_SQL_CONNECTION_STRING", "").strip()
    if raw:
        conn = pyodbc.connect(raw, autocommit=False)
        conn.timeout = 300
        conn.add_output_converter(-155, _datetimeoffset_converter)
        return conn

    server = parameters.get("targetServer", "korenet-sql-san-prod.database.windows.net")
    database = parameters.get("targetDatabase", "KoreNetProd")
    tok = subprocess.run(
        [
            "az",
            "account",
            "get-access-token",
            "--resource",
            "https://database.windows.net/",
            "--query",
            "accessToken",
            "-o",
            "tsv",
        ],
        capture_output=True,
        shell=True,
    )
    if tok.returncode != 0:
        fail("KORENET_SQL_CONNECTION_STRING unset and az Entra token failed")
    blob = tok.stdout.decode().strip().encode("utf-16-le")
    packed = struct.pack(f"<I{len(blob)}s", len(blob), blob)
    cs = (
        "Driver={ODBC Driver 17 for SQL Server};"
        f"Server=tcp:{server},1433;Database={database};"
        "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=60;"
    )
    conn = pyodbc.connect(cs, attrs_before={1256: packed}, autocommit=False)
    conn.timeout = 300
    conn.add_output_converter(-155, _datetimeoffset_converter)
    return conn


# ---------------------------------------------------------------------------
# Schema resolution
# ---------------------------------------------------------------------------


def pg_columns(pg_conn, schema: str, table: str):
    with pg_conn.cursor() as cur:
        cur.execute(
            "SELECT column_name, is_nullable, data_type "
            "FROM information_schema.columns "
            "WHERE table_schema=%s AND table_name=%s ORDER BY ordinal_position",
            (schema, table),
        )
        return {r[0]: {"nullable": r[1] == "YES", "type": r[2]} for r in cur.fetchall()}


def sql_columns(sql_conn, schema: str, table: str):
    cur = sql_conn.cursor()
    cur.execute(
        "SELECT c.COLUMN_NAME, c.IS_NULLABLE, c.DATA_TYPE, "
        "COLUMNPROPERTY(OBJECT_ID(QUOTENAME(?)+'.'+QUOTENAME(?)), "
        "             c.COLUMN_NAME, 'IsIdentity') AS IS_IDENTITY, "
        "CASE WHEN EXISTS (SELECT 1 FROM sys.default_constraints dc "
        "  JOIN sys.columns sc ON sc.object_id = dc.parent_object_id "
        "  AND sc.column_id = dc.parent_column_id "
        "  WHERE dc.parent_object_id = OBJECT_ID(QUOTENAME(?)+'.'+QUOTENAME(?)) "
        "  AND sc.name = c.COLUMN_NAME) THEN 1 ELSE 0 END AS HAS_DEFAULT, "
        "c.CHARACTER_MAXIMUM_LENGTH, c.NUMERIC_SCALE "
        "FROM INFORMATION_SCHEMA.COLUMNS c "
        "WHERE c.TABLE_SCHEMA=? AND c.TABLE_NAME=? ORDER BY c.ORDINAL_POSITION",
        (schema, table, schema, table, schema, table),
    )
    return {
        r[0]: {
            "nullable": r[1] == "YES",
            "type": r[2],
            "identity": bool(r[3]),
            "has_default": bool(r[4]),
            "max_length": r[5],
            "scale": r[6],
        }
        for r in cur.fetchall()
    }


def resolve_map(spec: dict, src_cols: dict, tgt_cols: dict):
    """target col -> (source col | literal | computed). Unmapped REQUIRED
    target cols (not null, no default, not identity) are REQUIRED_GAP — the
    table is blocked, never partially filled."""
    mapping, literals, computed, gaps = {}, {}, {}, []
    renames = spec.get("candidates", {})
    for tcol, meta in tgt_cols.items():
        if meta["identity"]:
            continue
        # _pk heuristic marks surrogate identity cols; a spec that explicitly
        # declares a computed/literal remap for the column means to WRITE it
        # (e.g. instruction_pk FK on settlement.settlements) — never skip those.
        if (
            tcol.endswith(IDENTITY_SUFFIX)
            and tcol not in spec.get("computed", {})
            and tcol not in spec.get("literals", {})
        ):
            continue
        src = None
        for cand in renames.get(tcol, []):
            if cand in src_cols:
                src = cand
                break
        ck = spec.get("computed", {}).get(tcol, "")
        # a `fallback:` computed kind is a declared fill-if-empty override —
        # it takes precedence over the implicit same-name column match and
        # never overwrites a populated source value (materialise guards)
        if src is None and tcol in src_cols and not str(ck).startswith("fallback:"):
            src = tcol
        if src is not None:
            mapping[tcol] = src
        elif tcol in spec.get("computed", {}):
            computed[tcol] = spec["computed"][tcol]
        elif tcol in spec.get("literals", {}):
            literals[tcol] = spec["literals"][tcol]
        elif not meta["nullable"] and not meta["has_default"]:
            gaps.append(tcol)
    return mapping, literals, computed, gaps


# ---------------------------------------------------------------------------
# Row materialisation
# ---------------------------------------------------------------------------

MONEY_TYPES = {"decimal", "numeric", "money", "smallmoney"}


def to_param(value, tgt_meta, col, exceptions, row_id):
    """Convert a psycopg2 value for a pyodbc parameter. Float-sourced money is
    preserved via exact repr and reported — A42: never silently re-round."""
    if value is None:
        return None
    if value == "" and tgt_meta.get("nullable"):
        # Source "" means "absent"; writing it into a nullable column both
        # stores a phantom value and trips same-value CHECK guards like
        # provider_ref/external_ref_not_internal.
        return None
    if isinstance(value, float):
        if tgt_meta.get("type") in MONEY_TYPES:
            exceptions.append(
                {
                    "row": row_id,
                    "column": col,
                    "type": "DATA_QUALITY",
                    "detail": "float-sourced money value copied as exact repr; "
                    "source column is float8 — review before cutover",
                }
            )
            return Decimal(str(value))
        return value
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True, default=str)
    if isinstance(value, Decimal):
        return value
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.astimezone(timezone.utc).replace(tzinfo=None)
        return value
    if isinstance(value, date):
        return value
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value)
    if isinstance(value, str):
        ml = tgt_meta.get("max_length")
        if ml and ml > 0 and len(value) > ml:
            exceptions.append(
                {
                    "row": row_id,
                    "column": col,
                    "type": "TRUNCATED",
                    "detail": f"value truncated from {len(value)} to {ml} chars to "
                    f"fit target column",
                }
            )
            return value[:ml]
        return value
    return value


def materialise(spec, row, resolved, tgt_cols, ctx, exceptions):
    """Build the target column -> parameter dict for one source row."""
    out = {}
    mapping, literals, computed, _ = resolved
    row_id = str(row.get("id") or row.get("statement_id") or sha256(row)[:12])
    for tcol, scol in mapping.items():
        out[tcol] = row.get(scol)
    for tcol, val in literals.items():
        if tcol not in out or out[tcol] in (None, ""):
            out[tcol] = val
    for tcol, kind in computed.items():
        if str(kind).startswith("fallback:"):
            kind = kind[9:]
        if kind == "row_sha256":
            out[tcol] = row_digest(row)
        elif kind == "internal_ref_fallback":
            if tcol not in out or out[tcol] in (None, ""):
                ref = next(
                    (
                        row.get(c)
                        for c in (
                            "ack_ref",
                            "bank_reference",
                            "related_reference",
                            "reference",
                            "instruction_ref",
                            "stmt_ref",
                        )
                        if row.get(c) not in (None, "")
                    ),
                    None,
                )
                if ref is not None:
                    out[tcol] = ref
                else:
                    out[tcol] = f"MIG-INTERNAL-{row_id}"
                    exceptions.append(
                        {
                            "row": row_id,
                            "column": tcol,
                            "type": "INTERNAL_REFERENCE",
                            "detail": "no bank-issued reference in source; labelled "
                            "internally generated",
                        }
                    )
        elif kind.startswith("nostro_balance:"):
            # Source statement rows carry no balance fields. Derive from the
            # account's recorded nostro position (internal booking view, not
            # bank-reported): opening = position, closing = position + net
            # statement entries. balanced=0 flags it unreconciled; rows whose
            # account has no nostro record stay NULL and fail closed.
            if out.get(tcol) in (None, ""):
                direct = row.get(tcol)
                if direct not in (None, ""):
                    # a real source value always wins over derivation
                    out[tcol] = direct
                    continue
                rec = (
                    ctx["keymaps"]
                    .get("nostro_by_account", {})
                    .get(str(row.get("account") or ""))
                )
                if rec is not None and rec[0] is not None:
                    pos = rec[0]
                    net = ctx["keymaps"].get("stmt_entry_net", {}).get(
                        str(row.get("id"))
                    ) or Decimal(0)
                    out[tcol] = pos if kind.endswith(":opening") else pos + net
                    exceptions.append(
                        {
                            "row": row_id,
                            "column": tcol,
                            "type": "DERIVED_BALANCE",
                            "detail": "no balance fields in source; derived from "
                            "nostro_accounts.current_balance + net "
                            "entries (balanced=0, not bank evidence)",
                        }
                    )
        elif kind == "nostro_bic":
            # bank_bic is a length-bounded natural key; a bank_name fallback
            # overflows it. Prefer the row's own swift, then the account's
            # recorded nostro BIC, then the mapped/coalesced value — the
            # first that fits the target width.
            ml = (tgt_cols.get(tcol) or {}).get("max_length") or 0
            nostro = (
                ctx["keymaps"]
                .get("nostro_by_account", {})
                .get(str(row.get("account") or ""))
            )
            for cand in (
                row.get("swift"),
                nostro[1] if nostro else None,
                out.get(tcol),
            ):
                if cand not in (None, "") and (ml <= 0 or len(str(cand)) <= ml):
                    out[tcol] = cand
                    break
        elif kind == "correlation_fallback":
            # deterministic migration correlation id — traceable in the
            # evidence pack; source rows carry no correlation column
            out[tcol] = f"MIG-{sha256(row)[:32]}"
        elif kind.startswith("coalesce:"):
            out[tcol] = next(
                (
                    row.get(c)
                    for c in kind[9:].split(",")
                    if row.get(c) not in (None, "")
                ),
                None,
            )
        elif kind == "active_flag":
            out[tcol] = (
                1
                if str(row.get("status") or "").upper() in ("ACTIVE", "ENABLED", "OPEN")
                else 0
            )
        elif kind == "internal_ack_flag":
            ack = str(row.get("ack_status") or row.get("source") or "").upper()
            vbc = row.get("verifiedBankCredit")
            out[tcol] = (
                1
                if (
                    "INTERNAL" in ack
                    or (
                        vbc is not None
                        and str(vbc).lower() == "false"
                        and "CREDITED" not in ack
                    )
                )
                else 0
            )
        elif kind.startswith("map:"):
            # map:SOURCE_COL|{...}: declared source->target vocabulary
            # translation; unmapped values materialise as None and are then
            # caught by the enum/nullability checks as declared exceptions.
            src_part, _, map_json = kind[4:].partition("|")
            src_val = row.get(src_part.strip())
            mapped = json.loads(map_json).get(str(src_val))
            if mapped is None:
                # Sentinel outside any target vocabulary -> the enum/nullable
                # checks below skip the row and record the unmapped value.
                out[tcol] = f"UNMAPPED:{src_val}"
            else:
                out[tcol] = mapped
        elif kind == "confirmation_msg_type":
            out[tcol] = str(row.get("source") or "MIGRATED")[:32]
        elif kind == "json_detail":
            meta = row.get("metadata_json")
            out[tcol] = (
                json.dumps(meta, sort_keys=True, default=str)
                if meta is not None
                else None
            )
        elif kind in ("settlement_state_map", "instruction_pk_remap", "ack_pk_remap"):
            pass  # resolved in the settlement-specific pass below
    return out


# ---------------------------------------------------------------------------
# Table copy
# ---------------------------------------------------------------------------


def _flush(sql_conn, tgt_schema, tgt_table, tcols_order, insert_rows, result):
    """One executemany batch; caller clears the list after. Row buffers stay
    bounded so multi-million-row tables stream rather than materialise."""
    col_list = ", ".join(f"[{c}]" for c in tcols_order)
    marks = "(" + ", ".join("?" for _ in tcols_order) + ")"
    ins_sql = f"INSERT INTO [{tgt_schema}].[{tgt_table}] ({col_list}) VALUES "
    ins_cur = sql_conn.cursor()
    # fast_executemany stays OFF: its bulk path infers parameter types from the
    # first row and mis-binds datetimeoffset/date mixes (observed as a phantom
    # 22008 Datetime field overflow on rows that insert cleanly one-by-one).
    # Instead, batch N rows per multi-VALUES INSERT to cut per-row round
    # trips — same binding semantics, SQL Server's 2100-param cap honoured.
    per_stmt = max(1, 1900 // max(1, len(tcols_order)))
    try:
        for i in range(0, len(insert_rows), per_stmt):
            chunk = insert_rows[i : i + per_stmt]
            stmt = ins_sql + ", ".join([marks] * len(chunk))
            params = [p for r in chunk for p in r]
            try:
                ins_cur.execute(stmt, params)
            except Exception:
                # multi-row VALUES is atomic; replay the chunk row-at-a-time
                # so the offending row fails at the same granularity plain
                # executemany would have produced
                for r in chunk:
                    ins_cur.execute(ins_sql + marks, r)
        sql_conn.commit()
    except Exception as e:
        ins_cur.close()
        raise RuntimeError(
            f"insert into {tgt_schema}.{tgt_table} failed on batch of "
            f"{len(insert_rows)} rows: {e}"
        ) from e
    ins_cur.close()
    result["inserted"] += len(insert_rows)
    insert_rows.clear()


def copy_table(pg_for, sql_conn, spec, execute, ctx):
    """pg_for(sourceDb) -> pooled read-only psycopg2 connection; spec may name
    a sourceDb outside the DSN's own database."""
    pg_conn = pg_for(spec.get("sourceDb"))
    # fresh read txn per table — a long-lived transaction accumulates
    # AccessShare locks on every scanned table and deadlocks against live
    # writers taking AccessExclusive (seen against crm-portal DDL)
    try:
        pg_conn.rollback()
    except Exception:
        pass
    src_schema, src_table = spec["source"].split(".", 1)
    tgt_schema, tgt_table = spec["target"].split(".", 1)
    exceptions = []
    result = {
        "source": spec["source"],
        "target": spec["target"],
        "status": "PLANNED",
        "sourceRows": 0,
        "inserted": 0,
        "alreadyPresent": 0,
        "exceptions": exceptions,
    }

    src_cols = pg_columns(pg_conn, src_schema, src_table)
    if not src_cols:
        result["status"] = "BLOCKED_SOURCE_MISSING"
        return result
    tgt_cols = sql_columns(sql_conn, tgt_schema, tgt_table)
    if not tgt_cols:
        result["status"] = "BLOCKED_NO_TARGET_TABLE"
        return result

    resolved = resolve_map(spec, src_cols, tgt_cols)
    if resolved[3]:
        result["status"] = "BLOCKED_REQUIRED_GAP"
        result["requiredGaps"] = resolved[3]
        return result
    result["columnResolution"] = {
        "map": resolved[0],
        "literals": resolved[1],
        "computed": list(resolved[2].keys()),
    }

    # natural-key columns must resolve or dedupe is impossible
    for nk in spec["naturalKey"]:
        if nk not in resolved[0] and nk not in resolved[1] and nk not in resolved[2]:
            if nk == (spec.get("parentKey") or {}).get("column"):
                continue  # supplied by parent remap
            result["status"] = "BLOCKED_NATURAL_KEY_UNRESOLVED"
            result["missingNaturalKey"] = nk
            return result

    with pg_conn.cursor() as cur:
        cur.execute(f'SELECT COUNT(*) FROM "{src_schema}"."{src_table}"')
        result["sourceRows"] = cur.fetchone()[0]

    # Parent remap data: natural-key -> target surrogate for this run's
    # parents. Read-only, so it is built in plan mode too — a plan that can't
    # resolve parents would misreport the child table as unfeasible.
    parent_map = {}
    pk = spec.get("parentKey")
    if pk:
        cache_key = f"{pk['parentTarget']}|{'/'.join(pk['childSourceJoin'])}"
        parent_map = ctx["keymaps"].get(cache_key)
        if parent_map is None:
            parent_map = {}
            psch, ptb = pk["parentTarget"].split(".", 1)
            ptcols = sql_columns(sql_conn, psch, ptb)
            join_cols = pk["parentKeyColumns"]
            psj = pk.get("parentSourceJoin")
            # target keymap: parent key-column tuple -> surrogate pk
            tgt_by_nk = build_keymap(sql_conn, pk["parentTarget"], join_cols)
            # For every spec feeding the parent target, resolve the source
            # columns that produce the parent's natural key, then key
            # parent_map by the values the child actually carries.
            pspecs = [
                s
                for spec_list in ctx["migrations"].values()
                for s in spec_list
                if s["target"] == pk["parentTarget"]
            ]
            for pspec in pspecs:
                pssch, pstb = pspec["source"].split(".", 1)
                ppg = pg_for(pspec.get("sourceDb"))
                psrc_cols = pg_columns(ppg, pssch, pstb)
                if not psrc_cols:
                    continue
                pmap, plits, _pcomp, _g = resolve_map(pspec, psrc_cols, ptcols)
                nk_src = []
                for jc in join_cols:
                    if jc in pmap:
                        nk_src.append(("col", pmap[jc]))
                    elif jc in plits:
                        nk_src.append(("lit", plits[jc]))
                    else:
                        nk_src.append(None)
                if any(s is None for s in nk_src):
                    continue
                cur3 = ppg.cursor()
                if psj:
                    # Two-hop: child carries parent source join cols (e.g. a
                    # source-side surrogate id); map them through the parent
                    # source row's natural key to the target surrogate pk.
                    sel = [f'"{c}"' for c in psj]
                    sel += [f'"{s[1]}"' for s in nk_src if s[0] == "col"]
                    cur3.execute(f'SELECT {", ".join(sel)} ' f'FROM "{pssch}"."{pstb}"')
                    for prow in cur3.fetchall():
                        jkey = tuple(str(v) for v in prow[: len(psj)])
                        vals, ci = [], len(psj)
                        for kind, v in nk_src:
                            vals.append(str(prow[ci]) if kind == "col" else v)
                            if kind == "col":
                                ci += 1
                        # plan mode: target is empty, surrogate -1 means
                        # "resolvable once parents copy" — never inserted.
                        parent_map[jkey] = tgt_by_nk.get(
                            tuple(vals), None if execute else -1
                        )
                else:
                    # Direct: child carries the parent natural-key values.
                    sel = ", ".join(f'"{s[1]}"' for s in nk_src if s[0] == "col")
                    cur3.execute(f"SELECT DISTINCT {sel} " f'FROM "{pssch}"."{pstb}"')
                    for prow in cur3.fetchall():
                        vals, ci = [], 0
                        for kind, v in nk_src:
                            vals.append(str(prow[ci]) if kind == "col" else v)
                            if kind == "col":
                                ci += 1
                        parent_map.setdefault(
                            tuple(vals),
                            tgt_by_nk.get(tuple(vals), None if execute else -1),
                        )
                cur3.close()
            ctx["keymaps"][cache_key] = parent_map

    tcols_order = [
        c
        for c in tgt_cols
        if c in resolved[0]
        or c in resolved[1]
        or c in resolved[2]
        or (pk and c == pk["column"])
    ]

    # Settlement-specific remaps (instruction_pk / acknowledgement_pk / state)
    is_settlement = spec["target"] == "settlement.settlements"

    # Load existing natural keys for idempotency
    cur = sql_conn.cursor()
    nk_cols = spec["naturalKey"]
    if execute:
        sel = ", ".join(f"[{c}]" for c in nk_cols)
        cur.execute(f"SELECT {sel} FROM [{tgt_schema}].[{tgt_table}]")
        existing = {sha256([_nk_str(v) for v in r]) for r in cur.fetchall()}
    else:
        existing = set()

    cur = pg_conn.cursor(name=f"mig_{src_schema}_{src_table}")
    cur.itersize = 5000
    try:
        cur.execute(f'SELECT * FROM "{src_schema}"."{src_table}"')
        # named (server-side) cursors populate .description lazily — only
        # after the first row is fetched
        first = cur.fetchone()
        colnames = [d[0] for d in cur.description]
        rows = (
            dict(zip(colnames, r))
            for r in itertools.chain([first] if first else [], cur)
        )

        insert_rows = []
        for row in rows:
            out = materialise(spec, row, resolved, tgt_cols, ctx, exceptions)

            if pk:
                join_key = tuple(str(row.get(c)) for c in pk["childSourceJoin"])
                new_pk = parent_map.get(join_key)
                if new_pk is None:
                    exceptions.append(
                        {
                            "row": join_key,
                            "column": pk["column"],
                            "type": "PARENT_UNRESOLVED",
                            "detail": "no migrated parent row matches the child join key",
                        }
                    )
                    continue
                out[pk["column"]] = new_pk

            if is_settlement:
                # instruction_pk via canonical_payment uetr -> payment_instructions;
                # internal escrow-dispatched settlements carry the instruction's
                # UETR in end_to_end_id instead (uetr is NULL there). The target
                # uetr column is nvarchar(36) (ISO width), so over-length
                # internal UETRs are stored truncated there but intact in
                # end_to_end_id — try both maps against both source values.
                pi_uetr = ctx["keymaps"].get("payments.payment_instructions", {})
                pi_e2e = ctx["keymaps"].get("payments.payment_instructions_by_e2e", {})
                uetr = str(row.get("uetr") or "")
                e2e = str(row.get("end_to_end_id") or "")
                ins_pk = None
                for k in (uetr, e2e):
                    if not k:
                        continue
                    ins_pk = pi_uetr.get((k,)) or pi_e2e.get((k,))
                    if ins_pk is not None:
                        break
                uetr = uetr or e2e
                out["instruction_pk"] = ins_pk
                if ins_pk is None:
                    exceptions.append(
                        {
                            "row": str(row.get("id")),
                            "column": "instruction_pk",
                            "type": "PARENT_UNRESOLVED",
                            "detail": f"no migrated payment_instructions row for uetr {uetr}",
                        }
                    )
                    continue
                # acknowledgement via bank_ack -> bank_acknowledgements.
                # bank_ack carries no uetr column; the spec resolves uetr to
                # payment_id, so the map is keyed on the child's own id —
                # uetr/end_to_end_id remain fallbacks for rail-keyed acks.
                ack_by_uetr = ctx["keymaps"].get(
                    "settlement.bank_acknowledgements_by_uetr", {}
                )
                ack_rec = ack_by_uetr.get(str(row.get("id"))) or (
                    ack_by_uetr.get(uetr) if uetr else None
                )
                ack_pk = ack_rec[0] if ack_rec else None
                out["acknowledgement_pk"] = ack_pk
                src_state = str(
                    row.get("current_state") or row.get("status") or ""
                ).upper()
                if ack_rec is not None and not ack_rec[1]:
                    out["state"] = SETTLEMENT_STATE_WITH_ACK.get(
                        src_state, "ACKNOWLEDGED"
                    )
                    if out["state"] == "FINAL" and out.get("became_final_at") is None:
                        out["became_final_at"] = row.get("created_at") or datetime.now(
                            timezone.utc
                        )
                else:
                    mapped = SETTLEMENT_STATE_FALLBACK.get(src_state, "PENDING")
                    out["state"] = mapped
                    if src_state in ("SETTLED", "SETTLED_INTERNAL"):
                        kind = (
                            "with only an internally generated " "acknowledgement"
                            if ack_rec is not None
                            else "without linked bank acknowledgement"
                        )
                        exceptions.append(
                            {
                                "row": str(row.get("id")),
                                "column": "state",
                                "type": "DATA_QUALITY",
                                "detail": f"source claimed {src_state} {kind}; "
                                "migrated as SUBMITTED (target requires "
                                "external bank evidence for FINAL)",
                            }
                        )

            # required-field guard — a NULL in a NOT NULL no-default target
            # column must fail closed per row (auditable), never abort the
            # whole batch at the driver
            missing_required = [
                c
                for c in tcols_order
                if not tgt_cols[c].get("nullable")
                and not tgt_cols[c].get("identity")
                and not tgt_cols[c].get("has_default")
                and out.get(c) is None
            ]
            if missing_required:
                exceptions.append(
                    {
                        "row": row_id(row),
                        "column": ",".join(missing_required),
                        "type": "REQUIRED_FIELD_NULL",
                        "detail": "required target column(s) resolved to NULL; "
                        "row skipped fail-closed",
                    }
                )
                continue

            # enum validation — wrong vocab => exception, never coercion.
            # TARGET_ENUMS are check-constraint vocabularies owned by the
            # declared EF surface; generated verbatim targets carry no such
            # checks so their values pass through unfettered.
            bad_enum = False
            for col, allowed in TARGET_ENUMS.items() if spec.get("_declared") else ():
                v = out.get(col)
                if v is not None and str(v).upper() not in allowed:
                    exceptions.append(
                        {
                            "row": row_id(row),
                            "column": col,
                            "type": "ENUM_MISMATCH",
                            "detail": f"value {v!r} not in target vocabulary; row skipped",
                        }
                    )
                    bad_enum = True
                    break
            if bad_enum:
                continue

            # natural-key overflow: truncating a key column would corrupt
            # dedup identity (two distinct keys could fold to one) — skip
            # the row fail-closed instead of silently narrowing it
            nk_overflow = [
                c
                for c in nk_cols
                if isinstance(out.get(c), str)
                and tgt_cols[c].get("max_length")
                and tgt_cols[c]["max_length"] > 0
                and len(out[c]) > tgt_cols[c]["max_length"]
            ]
            if nk_overflow:
                exceptions.append(
                    {
                        "row": row_id(row),
                        "column": ",".join(nk_overflow),
                        "type": "KEY_OVERFLOW",
                        "detail": "natural-key value exceeds bounded target "
                        "length; row skipped fail-closed",
                    }
                )
                continue

            # natural-key dedup must compare the STORED form: apply the same
            # parameter conversion (truncation etc.) to key columns, else a
            # truncated key never matches `existing` and inserts a duplicate
            for c in nk_cols:
                out[c] = to_param(out.get(c), tgt_cols[c], c, exceptions, row_id(row))
            nk_digest = sha256([_nk_str(out.get(c)) for c in nk_cols])
            if execute:
                if nk_digest in existing:
                    result["alreadyPresent"] += 1
                    continue
                params = [
                    to_param(out.get(c), tgt_cols[c], c, exceptions, nk_digest)
                    for c in tcols_order
                ]
                insert_rows.append(params)
                existing.add(nk_digest)
                if len(insert_rows) >= BATCH_SIZE:
                    _flush(
                        sql_conn,
                        tgt_schema,
                        tgt_table,
                        tcols_order,
                        insert_rows,
                        result,
                    )
            else:
                pass  # plan mode: counting only

        if execute and insert_rows:
            _flush(sql_conn, tgt_schema, tgt_table, tcols_order, insert_rows, result)
    finally:
        cur.close()

    result["status"] = "COPIED" if execute else "PLANNED"
    return result


def row_id(row):
    return str(row.get("id") or row.get("statement_id") or sha256(row)[:12])


def _canon_val(v):
    """Cross-driver value normalisation for reconciliation digests. psycopg2
    and pyodbc serialise the same stored value differently (tz-aware vs naive
    datetimes, bit->bool, numeric scale, uuid casing); compare the stored
    value, not the driver's repr of it."""
    if v is None:
        # sentinel keeps row tuples sortable alongside strings without
        # colliding with real values
        return "\x00"
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, datetime):
        if v.tzinfo is not None:
            v = v.astimezone(timezone.utc).replace(tzinfo=None)
        return v.isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Decimal):
        return format(v.normalize(), "f")
    if isinstance(v, float):
        return format(Decimal(str(v)).normalize(), "f")
    if isinstance(v, (bytes, bytearray, memoryview)):
        return bytes(v).hex()
    if isinstance(v, (dict, list)):
        # jsonb source col vs stored nvarchar json — same document either way
        return "json:" + json.dumps(v, sort_keys=True, default=str)
    s = str(v)
    # uuid representation is case-insensitive across drivers
    if _UUID_RE.match(s):
        return s.lower()
    if s[:1] in "[{":
        try:
            return "json:" + json.dumps(json.loads(s), sort_keys=True, default=str)
        except Exception:
            pass
    return s


def canonical_digest(pg_conn, sql_conn, spec, resolved, ctx):
    """Reconciliation digest: canonical sha256 over mapped columns, both
    sides. Multi-source targets (payment_instructions is fed by both
    canonical_payment and EscrowSettlements) are filtered to this spec's
    natural keys, else every spec digests the union and mismatches.
    Source rows are materialised through the insert path so derived and
    computed values (nostro_balance, NK fallbacks) compare against stored
    form; rows that fail the required-field guard are the documented
    exclusions and are counted, not compared."""
    src_schema, src_table = spec["source"].split(".", 1)
    tgt_schema, tgt_table = spec["target"].split(".", 1)
    mapping, literals, computed, _gaps = resolved
    # compare every column materialise() itself resolves; kinds filled by the
    # post-materialise settlement pass (FK remaps, governed state) can't be
    # reproduced here — their presence is what the digest's count verifies.
    # Provenance kinds (row_sha256, correlation_fallback) fingerprint the
    # source row at insert time; post-migration source edits legitimately
    # change them without implying content drift — counted separately below.
    post_kinds = {"settlement_state_map", "instruction_pk_remap", "ack_pk_remap"}
    provenance_kinds = {"row_sha256", "correlation_fallback"}
    provenance_cols = {
        c
        for c, k in computed.items()
        if str(k).removeprefix("fallback:") in provenance_kinds
    }
    tcols = sorted(
        (
            set(mapping)
            | set(literals)
            | {c for c, k in computed.items() if k not in post_kinds}
        )
        - provenance_cols
    )
    tgt_meta = sql_columns(sql_conn, tgt_schema, tgt_table)
    cur = sql_conn.cursor()
    # datetimeoffset comes back as undecodable -155 bytes in this driver
    # build; read it as datetime2 server-side instead (instant preserved)
    sel_t = [
        (
            f"CONVERT(datetime2(6), [{c}])"
            if tgt_meta.get(c, {}).get("type") == "datetimeoffset"
            else f"[{c}]"
        )
        for c in tcols
    ]
    # extra columns needed for subset filtering but not part of the compared
    # mapping (computed NKs, provenance hash) — appended, then stripped
    nks = spec.get("naturalKey") or []
    extra = [nk for nk in nks if nk not in tcols and nk in tgt_meta]
    have_prov = "source_sha256" in tgt_meta
    if have_prov:
        extra.append("source_sha256")
    # where no source_sha256 column exists, correlation_id materialised via
    # correlation_fallback IS the insert-time row fingerprint — a differing
    # stored value proves the source row changed since the copy
    corr_prov = "correlation_id" in tgt_meta and str(
        computed.get("correlation_id", "")
    ).endswith("correlation_fallback")
    if corr_prov and "correlation_id" not in tcols and "correlation_id" not in extra:
        extra.append("correlation_id")
    sel_t = sel_t + [f"[{c}]" for c in extra]
    cur.execute(
        f"SELECT {', '.join(sel_t)} " f"FROM [{tgt_schema}].[{tgt_table}] ORDER BY 1"
    )
    tgt_rows = [tuple(r) for r in cur.fetchall()]
    nk_pos = {
        nk: (tcols.index(nk) if nk in tcols else len(tcols) + extra.index(nk))
        for nk in nks
        if nk in tcols or nk in extra
    }

    # parent-FK natural-key components (statement_pk) resolve via the
    # parent's source id -> materialised NK -> stored pk chain
    pk = spec.get("parentKey")
    id2pk = {}
    if pk:
        pspec = next(
            (
                s
                for d in DOMAIN_MIGRATIONS.values()
                for s in d
                if s["target"] == pk["parentTarget"]
            ),
            None,
        )
        if pspec:
            psch, ptb = pspec["source"].split(".", 1)
            pts, ptt = pk["parentTarget"].split(".", 1)
            pmeta = sql_columns(sql_conn, pts, ptt)
            pres = resolve_map(pspec, pg_columns(pg_conn, psch, ptb), pmeta)
            c2 = pg_conn.cursor()
            c2.execute(f'SELECT * FROM "{psch}"."{ptb}"')
            pcn = [d[0] for d in c2.description]
            pid2nk = {}
            for pr in c2.fetchall():
                prow = dict(zip(pcn, pr))
                pout = materialise(pspec, prow, pres, pmeta, ctx, [])
                pid2nk[str(prow.get(pk["parentSourceJoin"][0]))] = tuple(
                    str(pout.get(k)) if pout.get(k) is not None else "None"
                    for k in pspec["naturalKey"]
                )
            c2.close()
            c3 = sql_conn.cursor()
            c3.execute(
                f"SELECT [{pk['column']}], "
                + ", ".join(f"[{c}]" for c in pspec["naturalKey"])
                + f" FROM [{pts}].[{ptt}]"
            )
            pnk2pk = {
                tuple(str(x) if x is not None else "None" for x in r[1:]): r[0]
                for r in c3.fetchall()
            }
            id2pk = {i: pnk2pk.get(nk) for i, nk in pid2nk.items()}
    nk_ml = {nk: tgt_meta.get(nk, {}).get("max_length") or 0 for nk in nks}

    def src_nk_of(row, out):
        nk = []
        for c in nks:
            v = out.get(c)
            if v is None and pk and c == pk["column"]:
                v = id2pk.get(str(row.get(pk["childSourceJoin"][0])))
            nk.append(_nk_str(v, nk_ml[c]))
        return tuple(nk)

    def tgt_nk_of(r):
        return tuple(_nk_str(r[nk_pos[nk]]) for nk in nks)

    src_nk_set = set()
    if nks and all(nk in nk_pos for nk in nks) and all(nk in mapping for nk in nks):
        nk_src_cols = [mapping[nk] for nk in nks]
        with pg_conn.cursor() as cur:
            cur.execute(
                "SELECT "
                + ", ".join(f'"{c}"' for c in nk_src_cols)
                + f' FROM "{src_schema}"."{src_table}"'
            )
            src_nk_set = {
                tuple(_nk_str(v, nk_ml[nk]) for v, nk in zip(r, nks))
                for r in cur.fetchall()
            }
    elif nks and all(nk in nk_pos for nk in nks):
        # NK columns are computed — materialise each source row through the
        # same code path the insert used and extract the NK values
        cur = pg_conn.cursor()
        cur.execute(f'SELECT * FROM "{src_schema}"."{src_table}"')
        cn0 = [d[0] for d in cur.description]
        for r in cur.fetchall():
            row = dict(zip(cn0, r))
            out = materialise(spec, row, resolved, tgt_meta, ctx, [])
            src_nk_set.add(src_nk_of(row, out))
        cur.close()
    if src_nk_set:
        tgt_rows = [r for r in tgt_rows if tgt_nk_of(r) in src_nk_set]
    # capture NK + provenance hash BEFORE stripping extras — nk positions
    # can index into the extra region (e.g. statement_pk)
    prov_idx = (
        len(tcols) + extra.index("source_sha256")
        if have_prov and "source_sha256" in extra
        else None
    )
    corr_idx = (
        len(tcols) + extra.index("correlation_id")
        if corr_prov and "correlation_id" in extra
        else None
    )
    nks_ok = nks and all(nk in nk_pos for nk in nks)
    tgt_full = {tgt_nk_of(r): r for r in tgt_rows} if nks_ok else {}
    tgt_hash = (
        {nk: r[prov_idx] for nk, r in tgt_full.items()} if prov_idx is not None else {}
    )
    tgt_corr = (
        {nk: r[corr_idx] for nk, r in tgt_full.items()} if corr_idx is not None else {}
    )
    if extra:
        tgt_rows = [r[: len(tcols)] for r in tgt_rows]

    # source side: materialise each row exactly as the insert path did so
    # computed/derived values compare against stored form; rows the
    # required-field or parent guards would skip are documented exclusions
    src_triples = []  # (nk, canon vals tuple, raw row)
    excluded = 0
    cur2 = pg_conn.cursor()
    cur2.execute(f'SELECT * FROM "{src_schema}"."{src_table}"')
    cn = [d[0] for d in cur2.description]
    for r in cur2.fetchall():
        row = dict(zip(cn, r))
        out = materialise(spec, row, resolved, tgt_meta, ctx, [])
        if any(
            isinstance(out.get(c), str) and out[c].startswith("UNMAPPED:")
            for c in tcols
        ):
            excluded += 1
            continue
        missing = [
            c
            for c in tcols
            if not tgt_meta[c].get("nullable")
            and not tgt_meta[c].get("identity")
            and not tgt_meta[c].get("has_default")
            and out.get(c) is None
        ]
        if missing:
            excluded += 1
            continue
        if pk and id2pk.get(str(row.get(pk["childSourceJoin"][0]))) is None:
            excluded += 1  # PARENT_UNRESOLVED — same fail-closed as insert
            continue
        vals = []
        for c in tcols:
            meta = tgt_meta.get(c, {})
            v = out.get(c)
            if v == "" and meta.get("nullable"):
                v = None
            elif isinstance(v, str):
                ml = meta.get("max_length")
                if ml and ml > 0 and len(v) > ml:
                    v = v[:ml]
            if meta.get("type") == "date" and isinstance(v, datetime):
                # a timestamp landing in a date column stores its date part
                v = v.astimezone(timezone.utc).date() if v.tzinfo else v.date()
            if (
                meta.get("type") in MONEY_TYPES
                and isinstance(v, (Decimal, float))
                and meta.get("scale") is not None
            ):
                # SQL Server rounds decimal input to column scale on write —
                # compare the stored form, not the full-precision parameter
                v = Decimal(str(v)).quantize(Decimal(1).scaleb(-meta["scale"]))
            vals.append(_canon_val(v))
        src_triples.append(
            (src_nk_of(row, out), tuple(vals), row, out.get("correlation_id"))
        )
    cur2.close()
    src_norm = [t[1] for t in src_triples]
    tgt_norm = [tuple(_canon_val(v) for v in r) for r in tgt_rows]
    src_norm.sort()
    tgt_norm.sort()
    diff_cols = set()
    drift_rows = 0
    undrifted_diffs = 0
    missing_tgt = missing_src = 0
    if nks_ok:
        # per-row NK pairing — distinguishes real divergence from
        # post-migration source drift (stored provenance hash proves it)
        src_map = {t[0]: (t[1], t[2], t[3]) for t in src_triples}
        tgt_map = {
            nk: tuple(_canon_val(v) for v in r[: len(tcols)])
            for nk, r in tgt_full.items()
        }
        missing_tgt = len(set(src_map) - set(tgt_map))
        missing_src = len(set(tgt_map) - set(src_map))
        for nk in set(src_map) & set(tgt_map):
            a, row, out_corr = src_map[nk]
            b = tgt_map[nk]
            if a != b:
                diff_cols |= {tcols[i] for i, (x, y) in enumerate(zip(a, b)) if x != y}
                if prov_idx is not None:
                    if tgt_hash.get(nk) != row_digest(row):
                        drift_rows += 1
                        continue
                elif corr_idx is not None and tgt_corr.get(nk) != out_corr:
                    # correlation_fallback fingerprints the source row —
                    # a differing stored value proves post-insert drift
                    drift_rows += 1
                    continue
                undrifted_diffs += 1
        match = not (missing_tgt or missing_src or undrifted_diffs)
    else:
        match = (
            len(src_norm) == len(tgt_norm)
            and hashlib.sha256(canonical(src_norm)).hexdigest()
            == hashlib.sha256(canonical(tgt_norm)).hexdigest()
        )
    return {
        "sourceRows": len(src_norm),
        "targetRows": len(tgt_norm),
        "excludedRows": excluded,
        "missingInTarget": missing_tgt,
        "missingInSource": missing_src,
        "driftedRows": drift_rows,
        "undriftedDiffs": undrifted_diffs,
        "differingColumns": sorted(diff_cols),
        "sourceSha256": hashlib.sha256(canonical(src_norm)).hexdigest(),
        "targetSha256": hashlib.sha256(canonical(tgt_norm)).hexdigest(),
        "match": match,
    }


def backfill_settlement_links(pg_conn, sql_conn, ctx):
    """Re-resolve acknowledgement links on already-migrated settlement rows.

    Settlements copied before their bank_ack rows were resolvable keep
    acknowledgement_pk NULL and stay state-downgraded; natural-key dedup then
    skips them forever. This pass fills the NULL FK and applies the governed
    state map. Idempotent: already-linked rows are untouched, and the UPDATE
    only writes values the normal insert path would have written.
    """
    ack_by_uetr = ctx["keymaps"].get("settlement.bank_acknowledgements_by_uetr", {})
    if not ack_by_uetr:
        return 0
    cur = pg_conn.cursor()
    cur.execute(
        "SELECT id, uetr, end_to_end_id, current_state, created_at "
        "FROM settlement.payment"
    )
    updated = 0
    ucur = sql_conn.cursor()
    for pid, uetr, e2e, src_state, created_at in cur.fetchall():
        ack_rec = ack_by_uetr.get(str(pid)) or ack_by_uetr.get(str(uetr or e2e or ""))
        if ack_rec is None:
            continue
        ack_pk, ack_internal = ack_rec
        # internal acks are real links but not external evidence — the target
        # trigger forbids ACKNOWLEDGED/FINAL on them, so state stays at the
        # governed fallback already stored.
        state = (
            SETTLEMENT_STATE_FALLBACK.get(str(src_state or "").upper(), "PENDING")
            if ack_internal
            else SETTLEMENT_STATE_WITH_ACK.get(
                str(src_state or "").upper(), "ACKNOWLEDGED"
            )
        )
        ucur.execute(
            "UPDATE [settlement].[settlements] "
            "SET acknowledgement_pk = ?, "
            "    state = ?, "
            "    became_final_at = CASE WHEN ? = 'FINAL' "
            "        THEN COALESCE(became_final_at, ?) "
            "        ELSE became_final_at END "
            "WHERE settlement_reference = ? AND acknowledgement_pk IS NULL",
            ack_pk,
            state,
            state,
            created_at,
            str(pid),
        )
        updated += ucur.rowcount
    return updated


def build_keymap(sql_conn, target, key_cols, pk_col=None):
    """natural-key tuple -> surrogate pk (or natural tuple when no surrogate)."""
    sch, tb = target.split(".", 1)
    tcols = sql_columns(sql_conn, sch, tb)
    pk = pk_col or next((c for c in tcols if tcols[c]["identity"]), None)
    cur = sql_conn.cursor()
    sel = [pk] + list(key_cols) if pk else list(key_cols)
    cur.execute(f"SELECT {', '.join('[' + c + ']' for c in sel)} FROM [{sch}].[{tb}]")
    return {tuple(str(v) for v in r[1:]): r[0] for r in cur.fetchall()} if pk else {}


def main() -> None:
    fail(
        "RETIRED: the PostgreSQL -> Azure SQL cutover is complete; "
        "KoreNetProd is authoritative and no PostgreSQL source remains. "
        "This runbook cannot run again."
    )
    if os.environ.get(DISABLE_ENV) == "true":
        fail(f"runbook is disabled by {DISABLE_ENV}")

    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "verificationOnly": False,
        "movesMoney": False,
    }
    if any(intent.get(k) != v for k, v in expected.items()):
        fail("executionIntentObject mismatch")

    for req in (
        "backupEvidenceSha256",
        "schemaReadinessEvidenceSha256",
        "correlationId",
        "idempotencyKey",
    ):
        if not parameters.get(req):
            fail(f"{req} is required")

    # Merged migration map: hand-declared domains plus any generated specFile
    # (consolidated.spec.json). Duplicate (sourceDb, source, target) entries
    # are dropped so a generated entry never replays a declared one.
    migrations = {
        d: [dict(s, _declared=True) for s in specs]
        for d, specs in DOMAIN_MIGRATIONS.items()
    }
    spec_file = parameters.get("specFile")
    if spec_file:
        path = (
            spec_file
            if os.path.isabs(spec_file)
            else os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))), spec_file
            )
        )
        try:
            doc = json.loads(Path(path).read_text())
        except Exception as e:
            fail(f"specFile {spec_file!r} unreadable: {e}")
        seen = {
            (s.get("sourceDb"), s["source"], s["target"])
            for sp in migrations.values()
            for s in sp
        }
        added = 0
        for d, specs in (doc.get("domains") or {}).items():
            bucket = migrations.setdefault(d, [])
            for s in specs:
                key = (s.get("sourceDb"), s["source"], s["target"])
                if key in seen:
                    continue
                seen.add(key)
                bucket.append(s)
                added += 1
        print(json.dumps({"specFile": spec_file, "generatedSpecsAdded": added}))

    domain = parameters.get("domain")
    if domain == "ALL":
        domains = list(migrations)
    elif domain in migrations:
        domains = [domain]
    else:
        fail(f"unknown domain {domain!r}; expected one of {list(migrations)} or ALL")

    execute = parameters.get("execute") is True
    correlation_id = parameters.get("correlationId") or os.environ.get(
        "KORENET_CORRELATION_ID", ""
    )
    evidence_dir = parameters.get("evidenceDir") or os.environ.get(
        "KORENET_EVIDENCE_DIR", "deployments/sovereign_evidence"
    )

    raw_pg = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not raw_pg:
        fail("KORENET_PG_CONNECTION_STRING is not configured")

    ctx = {
        "keymaps": {},
        "correlationId": correlation_id,
        "idempotencyKey": parameters["idempotencyKey"],
        "migrations": migrations,
    }
    report = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "correlationId": correlation_id,
        "execute": execute,
        "startedAt": datetime.now(timezone.utc).isoformat(),
        "backupEvidenceSha256": parameters["backupEvidenceSha256"],
        "schemaReadinessEvidenceSha256": parameters["schemaReadinessEvidenceSha256"],
        "specFile": spec_file,
        "tables": [],
        "reconciliation": {},
        "exceptions": [],
    }

    # Source pool: one read-only psycopg2 connection per sourceDb, opened
    # lazily. Specs without sourceDb use the DSN's own database.
    default_db = _pg_base_params(raw_pg).get("dbname")
    pg_pool = {}

    def pg_for(source_db=None):
        key = source_db or default_db
        if key not in pg_pool:
            pg_pool[key] = connect_postgres(raw_pg, dbname=source_db)
            report.setdefault("sourceDatabases", []).append(key)
        return pg_pool[key]

    sql_conn = connect_sql(parameters)
    try:
        # Keymaps the settlement domain needs, built before its copy runs.
        if "PAYMENT_LIFECYCLE" in domains or "SETTLEMENT_STATE" in domains:
            try:
                ctx["keymaps"]["payments.payment_instructions"] = build_keymap(
                    sql_conn, "payments.payment_instructions", ["uetr"]
                )
                # uetr is nvarchar(36) (ISO width): over-length internal UETRs
                # store truncated there but intact in end_to_end_id, so the
                # settlement join needs both maps.
                ctx["keymaps"]["payments.payment_instructions_by_e2e"] = build_keymap(
                    sql_conn, "payments.payment_instructions", ["end_to_end_id"]
                )
            except Exception:
                ctx["keymaps"]["payments.payment_instructions"] = {}
                ctx["keymaps"]["payments.payment_instructions_by_e2e"] = {}
        if "SETTLEMENT_STATE" in domains:
            try:
                cur = sql_conn.cursor()
                cur.execute(
                    "SELECT acknowledgement_pk, uetr, "
                    "is_internally_generated "
                    "FROM [settlement].[bank_acknowledgements] "
                    "WHERE uetr IS NOT NULL"
                )
                ctx["keymaps"]["settlement.bank_acknowledgements_by_uetr"] = {
                    str(u): (p, bool(i)) for p, u, i in cur.fetchall()
                }
            except Exception:
                ctx["keymaps"]["settlement.bank_acknowledgements_by_uetr"] = {}
            try:
                pgf = pg_for()
                cc = pgf.cursor()
                cc.execute(
                    "SELECT account_number::text, current_balance, "
                    "swift_code FROM public.nostro_accounts"
                )
                ctx["keymaps"]["nostro_by_account"] = {
                    str(a): (Decimal(str(b)) if b is not None else None, sw)
                    for a, b, sw in cc.fetchall()
                }
                cc.execute(
                    "SELECT statement_id::text, "
                    "SUM(CASE WHEN credit_debit IN ('CRDT','C','CREDIT') "
                    "THEN amount ELSE -amount END) "
                    "FROM settlement.inward_statement_entries "
                    "GROUP BY statement_id"
                )
                ctx["keymaps"]["stmt_entry_net"] = {
                    str(s): Decimal(str(n)) for s, n in cc.fetchall()
                }
            except Exception:
                ctx["keymaps"]["nostro_by_account"] = {}
                ctx["keymaps"]["stmt_entry_net"] = {}

        for d in domains:
            for spec in migrations[d]:
                res = None
                # deadlock/retry: a live source writer can cycle against our
                # AccessShare locks. Abort, roll back both ends, retry fresh —
                # safe because the SQL transaction only commits after a
                # table completes and copy_table rebuilds all state per call.
                last_err = None
                for attempt in range(3):
                    try:
                        res = copy_table(pg_for, sql_conn, spec, execute, ctx)
                        break
                    except Exception as e:
                        pgcode = getattr(e, "pgcode", "")
                        if pgcode not in ("40P01", "55P03"):
                            raise
                        last_err = str(e)[:300]
                        try:
                            sql_conn.rollback()
                            pg_for(spec.get("sourceDb")).rollback()
                        except Exception:
                            pass
                        time.sleep(2**attempt)
                if res is None:
                    res = {
                        "source": spec["source"],
                        "target": spec["target"],
                        "status": "BLOCKED_DEADLOCK",
                        "detail": last_err,
                        "exceptions": [],
                    }
                res["domain"] = d
                report["tables"].append(res)
                if execute and res["status"] == "COPIED":
                    # per-table transaction boundary — a dead socket or abort
                    # must not strand earlier tables; natural-key dedup makes
                    # every table idempotent for retry
                    sql_conn.commit()
                    pconn = pg_for(spec.get("sourceDb"))
                    resolved = resolve_map(
                        spec,
                        pg_columns(pconn, *spec["source"].split(".", 1)),
                        sql_columns(sql_conn, *spec["target"].split(".", 1)),
                    )
                    # refresh parent keymaps after each parent copy
                    pk = spec.get("parentKey")
                    if pk:
                        pass
                    if spec["target"] == "settlement.bank_statements":
                        ctx["keymaps"][spec["target"]] = build_keymap(
                            sql_conn, spec["target"], spec["naturalKey"]
                        )
                    if spec["target"] == "payments.payment_instructions":
                        # settlements join on uetr — keep the map uetr-keyed,
                        # plus end_to_end_id for over-length internal UETRs
                        ctx["keymaps"][spec["target"]] = build_keymap(
                            sql_conn, spec["target"], ["uetr"]
                        )
                        ctx["keymaps"][spec["target"] + "_by_e2e"] = build_keymap(
                            sql_conn, spec["target"], ["end_to_end_id"]
                        )
                    if spec["target"] == "settlement.bank_acknowledgements":
                        cur5 = sql_conn.cursor()
                        cur5.execute(
                            "SELECT acknowledgement_pk, uetr, "
                            "is_internally_generated "
                            "FROM [settlement].[bank_acknowledgements] "
                            "WHERE uetr IS NOT NULL"
                        )
                        ctx["keymaps"]["settlement.bank_acknowledgements_by_uetr"] = {
                            str(u): (p, bool(i)) for p, u, i in cur5.fetchall()
                        }
                    if spec["target"] == "settlement.settlements":
                        res["ackLinkBackfill"] = backfill_settlement_links(
                            pconn, sql_conn, ctx
                        )
                        sql_conn.commit()
                    # stale child-join maps for this parent must be rebuilt
                    for k in list(ctx["keymaps"]):
                        if k.startswith(spec["target"] + "|"):
                            ctx["keymaps"].pop(k)
                    report["reconciliation"][f'{spec["source"]}->{spec["target"]}'] = (
                        canonical_digest(pconn, sql_conn, spec, resolved, ctx)
                    )

        blocked = [t for t in report["tables"] if t["status"].startswith("BLOCKED")]
        exc = [e for t in report["tables"] for e in t["exceptions"]]
        report["exceptions"] = exc
        report["blockedTables"] = [
            f"{t['source']}->{t['target']}: {t['status']}" for t in blocked
        ]
        tbl_by_spec = {f'{t["source"]}->{t["target"]}': t for t in report["tables"]}
        expected_excl = set()
        recon_fail = []
        for k, v in report["reconciliation"].items():
            if v["match"]:
                continue
            # a spec where every source row was fail-closed by exception and
            # nothing was written is a documented exclusion, not divergence
            t = tbl_by_spec.get(k, {})
            n_ex = len(t.get("exceptions") or [])
            if (
                v["targetRows"] == 0
                and t.get("inserted", 0) == 0
                and t.get("alreadyPresent", 0) == 0
                and n_ex >= v["sourceRows"]
                and n_ex > 0
            ):
                v["expectedExclusion"] = True
                expected_excl.add(k)
            else:
                recon_fail.append(k)
        report["reconciliationSummary"] = {
            "tablesChecked": len(report["reconciliation"]),
            "matched": len(report["reconciliation"])
            - len(recon_fail)
            - len(expected_excl),
            "mismatched": recon_fail,
            "expectedExclusions": sorted(expected_excl),
            "result": "PASS" if not recon_fail else "FAIL",
        }
        report["status"] = "APPLIED" if execute else "PLAN"
        report["completedAt"] = datetime.now(timezone.utc).isoformat()
    except Exception as exc:
        if execute:
            try:
                sql_conn.rollback()
            except Exception:
                pass
        import traceback

        traceback.print_exc(file=sys.stderr)
        report["status"] = "UNKNOWN"
        report["error"] = str(exc)[:500]
        report["completedAt"] = datetime.now(timezone.utc).isoformat()
        report["note"] = (
            "outcome UNKNOWN; reconcile target by natural key "
            "before retry — never assume rollback"
        )
        _emit(report, evidence_dir)
        fail(f"migration failed: {str(exc)[:300]}")
    finally:
        for c in pg_pool.values():
            try:
                c.close()
            except Exception:
                pass
        try:
            sql_conn.close()
        except Exception:
            pass

    _emit(report, evidence_dir)
    print(json.dumps(report, indent=1, default=str))


def _emit(report: dict, evidence_dir: str):
    doc = canonical(report)
    digest = hashlib.sha256(doc).hexdigest()
    path = Path(evidence_dir)
    path.mkdir(parents=True, exist_ok=True)
    out = path / f"pg-sql-migration-{digest[:16]}.json"
    out.write_bytes(doc)
    report["evidencePack"] = {"file": str(out), "sha256": digest}


if __name__ == "__main__":
    main()
