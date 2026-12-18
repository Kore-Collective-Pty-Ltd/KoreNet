"""Bank statement tables — the evidence base for reconciliation.

Targets the consolidated ``KoreNetProd`` Azure SQL database. The former
``korenet_fabric``/``settlement`` targets now map onto the ``fabric`` schema,
so the tables live at ``fabric.bank_statements`` etc. Before this migration
the estate had no statement table at all (``BankStatements``,
``BankTransactions``, ``StatementLines``, ``bank_statements`` were all
absent), so nothing could be reconciled against a bank record and
``is_reconciled`` flags elsewhere were self-asserted.

Design decisions that matter:

- **Money is ``NUMERIC``, never floating point.** The legacy vault balance
  columns were floating point and disagreed with their ``numeric`` twins —
  that class of defect is not repeated here.
- **Every statement carries ``source_sha256``** of the raw file it came from, so
  a row can always be traced back to bank-issued bytes.
- **Idempotency is structural**: ``(bank_bic, statement_id)`` and
  ``(statement_pk, entry_ref)`` are unique, so replaying a collection cannot
  double-post.
- **Collection attempts are logged even when they find nothing.** "The bank
  published no statement" is a fact worth recording; silence is not evidence.
- ``balanced`` is stored as the bank's own arithmetic check
  (opening + credits - debits = closing) so an unbalanced statement is visible
  rather than quietly ingested.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

REVISION: str = "20260921000001_bank_statements"
DOWN_REVISION: Optional[str] = None
DEPENDS_ON: Tuple[str, ...] = ()
TARGET_DATABASE: str = "fabric"
# The PostgreSQL version created a dedicated ``settlement`` schema; on the
# consolidated KoreNetProd database the settlement tables live under the
# ``fabric`` schema (the TARGET_DATABASE for this migration).
TARGET_SCHEMA: str = "fabric"
DESCRIPTION: str = (
    "Bank statement, statement entry and collection-attempt tables providing "
    "the bank-issued evidence base for ledger reconciliation."
)

SCHEMA = TARGET_SCHEMA

# T-SQL port of the original PostgreSQL DDL:
#   BIGSERIAL            -> BIGINT IDENTITY(1,1)
#   TIMESTAMPTZ          -> DATETIMEOFFSET, NOW() -> SYSDATETIMEOFFSET()
#   BOOLEAN              -> BIT
#   TEXT                 -> NVARCHAR(MAX) (key/index columns stay bounded)
#   currency ~ regex     -> currency LIKE '[A-Z][A-Z][A-Z]'
#   partial index        -> filtered index (WHERE balanced = 0 / IS NOT NULL)
_SCHEMA = """
IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name = N'{schema}')
    EXEC(N'CREATE SCHEMA {schema}');

IF OBJECT_ID(N'{schema}.bank_statements', 'U') IS NULL
CREATE TABLE {schema}.bank_statements (
    statement_pk        BIGINT IDENTITY(1,1) PRIMARY KEY,
    bank_bic            NVARCHAR(11)  NOT NULL,
    statement_id        NVARCHAR(140) NOT NULL,
    account_identifier  NVARCHAR(64)  NOT NULL,
    account_name        NVARCHAR(255),
    currency            CHAR(3)       NOT NULL,
    opening_balance     NUMERIC(38,2) NOT NULL,
    closing_balance     NUMERIC(38,2) NOT NULL,
    credit_total        NUMERIC(38,2) NOT NULL DEFAULT 0,
    debit_total         NUMERIC(38,2) NOT NULL DEFAULT 0,
    entry_count         INT           NOT NULL DEFAULT 0,
    balanced            BIT           NOT NULL,
    statement_date      DATE,
    period_from         DATETIMEOFFSET,
    period_to           DATETIMEOFFSET,
    source_channel      NVARCHAR(32)  NOT NULL,
    source_format       NVARCHAR(32)  NOT NULL,
    source_file_name    NVARCHAR(512) NOT NULL,
    source_sha256       CHAR(64)      NOT NULL,
    collected_at        DATETIMEOFFSET NOT NULL,
    ingested_at         DATETIMEOFFSET NOT NULL DEFAULT SYSDATETIMEOFFSET(),
    correlation_id      NVARCHAR(64),
    CONSTRAINT bank_statements_identity UNIQUE (bank_bic, statement_id),
    CONSTRAINT bank_statements_currency_iso CHECK (currency LIKE '[A-Z][A-Z][A-Z]'),
    CONSTRAINT bank_statements_totals_nonneg CHECK (credit_total >= 0 AND debit_total >= 0)
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_bank_statements_account'
               AND object_id = OBJECT_ID(N'{schema}.bank_statements'))
    CREATE INDEX ix_bank_statements_account
        ON {schema}.bank_statements (account_identifier, statement_date DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_bank_statements_bic_collected'
               AND object_id = OBJECT_ID(N'{schema}.bank_statements'))
    CREATE INDEX ix_bank_statements_bic_collected
        ON {schema}.bank_statements (bank_bic, collected_at DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_bank_statements_unbalanced'
               AND object_id = OBJECT_ID(N'{schema}.bank_statements'))
    CREATE INDEX ix_bank_statements_unbalanced
        ON {schema}.bank_statements (bank_bic) WHERE balanced = 0;

IF OBJECT_ID(N'{schema}.bank_statement_entries', 'U') IS NULL
CREATE TABLE {schema}.bank_statement_entries (
    entry_pk            BIGINT IDENTITY(1,1) PRIMARY KEY,
    statement_pk        BIGINT        NOT NULL
        REFERENCES {schema}.bank_statements (statement_pk) ON DELETE CASCADE,
    entry_ref           NVARCHAR(140) NOT NULL,
    side                NVARCHAR(6)   NOT NULL,
    amount              NUMERIC(38,2) NOT NULL,
    currency            CHAR(3)       NOT NULL,
    value_date          DATE,
    booking_date        DATE,
    counterparty        NVARCHAR(255),
    counterparty_account NVARCHAR(64),
    remittance          NVARCHAR(MAX),
    uetr                NVARCHAR(36),
    end_to_end_id       NVARCHAR(140),
    bank_reference      NVARCHAR(140),
    CONSTRAINT bank_statement_entries_identity UNIQUE (statement_pk, entry_ref),
    CONSTRAINT bank_statement_entries_side CHECK (side IN ('CREDIT','DEBIT')),
    CONSTRAINT bank_statement_entries_amount_positive CHECK (amount > 0),
    CONSTRAINT bank_statement_entries_currency_iso CHECK (currency LIKE '[A-Z][A-Z][A-Z]')
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_bank_statement_entries_statement'
               AND object_id = OBJECT_ID(N'{schema}.bank_statement_entries'))
    CREATE INDEX ix_bank_statement_entries_statement
        ON {schema}.bank_statement_entries (statement_pk);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_bank_statement_entries_uetr'
               AND object_id = OBJECT_ID(N'{schema}.bank_statement_entries'))
    CREATE INDEX ix_bank_statement_entries_uetr
        ON {schema}.bank_statement_entries (uetr) WHERE uetr IS NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_bank_statement_entries_e2e'
               AND object_id = OBJECT_ID(N'{schema}.bank_statement_entries'))
    CREATE INDEX ix_bank_statement_entries_e2e
        ON {schema}.bank_statement_entries (end_to_end_id) WHERE end_to_end_id IS NOT NULL;

IF OBJECT_ID(N'{schema}.bank_statement_collections', 'U') IS NULL
CREATE TABLE {schema}.bank_statement_collections (
    collection_pk       BIGINT IDENTITY(1,1) PRIMARY KEY,
    bank_bic            NVARCHAR(11) NOT NULL,
    account_identifier  NVARCHAR(64),
    source_channel      NVARCHAR(32) NOT NULL,
    attempted_at        DATETIMEOFFSET NOT NULL DEFAULT SYSDATETIMEOFFSET(),
    outcome             NVARCHAR(32) NOT NULL,
    files_found         INT          NOT NULL DEFAULT 0,
    statements_ingested INT          NOT NULL DEFAULT 0,
    detail              NVARCHAR(MAX),
    correlation_id      NVARCHAR(64),
    CONSTRAINT bank_statement_collections_outcome CHECK (
        outcome IN ('INGESTED','NO_STATEMENT','UNBALANCED','PARSE_FAILED',
                    'TRANSPORT_FAILED','NOT_CONFIGURED')
    )
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_bank_statement_collections_bic'
               AND object_id = OBJECT_ID(N'{schema}.bank_statement_collections'))
    CREATE INDEX ix_bank_statement_collections_bic
        ON {schema}.bank_statement_collections (bank_bic, attempted_at DESC);

IF OBJECT_ID(N'{schema}.fabric_schema_migrations', 'U') IS NULL
CREATE TABLE {schema}.fabric_schema_migrations (
    migration_id NVARCHAR(450) PRIMARY KEY,
    applied_at DATETIMEOFFSET NOT NULL DEFAULT SYSDATETIMEOFFSET(),
    description NVARCHAR(MAX)
);
"""


def _split_sql_block(block: str) -> List[str]:
    statements: List[str] = []
    for stmt in block.split(";"):
        cleaned = stmt.strip()
        if cleaned:
            statements.append(cleaned + ";")
    return statements


def up() -> List[str]:
    schema = SCHEMA
    statements = _split_sql_block(_SCHEMA.format(schema=schema))
    statements.append(
        f"""
        IF NOT EXISTS (SELECT 1 FROM {schema}.fabric_schema_migrations
                       WHERE migration_id = '{REVISION}')
        INSERT INTO {schema}.fabric_schema_migrations (migration_id, description)
        VALUES (
            '{REVISION}',
            '{DESCRIPTION.replace("'", "''")}'
        )
        """.strip()
    )
    return statements


def down() -> List[str]:
    schema = SCHEMA
    return [
        f"IF OBJECT_ID(N'{schema}.bank_statement_collections', 'U') IS NOT NULL DROP TABLE {schema}.bank_statement_collections",
        f"IF OBJECT_ID(N'{schema}.bank_statement_entries', 'U') IS NOT NULL DROP TABLE {schema}.bank_statement_entries",
        f"IF OBJECT_ID(N'{schema}.bank_statements', 'U') IS NOT NULL DROP TABLE {schema}.bank_statements",
        f"DELETE FROM {schema}.fabric_schema_migrations WHERE migration_id = '{REVISION}'",
    ]
