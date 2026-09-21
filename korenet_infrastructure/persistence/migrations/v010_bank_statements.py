"""Bank statement tables — the evidence base for reconciliation.

Targets ``korenet_fabric``. Before this migration the estate had no statement
table at all (``BankStatements``, ``BankTransactions``, ``StatementLines``,
``bank_statements`` were all absent), so nothing could be reconciled against a
bank record and ``is_reconciled`` flags elsewhere were self-asserted.

Design decisions that matter:

- **Money is ``NUMERIC``, never floating point.** ``public."Vaults".Balance`` is
  ``double precision`` and disagrees with its ``numeric`` twin on 16 accounts.
  That class of defect is not repeated here.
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
DESCRIPTION: str = (
    "Bank statement, statement entry and collection-attempt tables providing "
    "the bank-issued evidence base for ledger reconciliation."
)

_SCHEMA = """
CREATE SCHEMA IF NOT EXISTS settlement;

CREATE TABLE IF NOT EXISTS settlement.bank_statements (
    statement_pk        BIGSERIAL PRIMARY KEY,
    bank_bic            VARCHAR(11)  NOT NULL,
    statement_id        VARCHAR(140) NOT NULL,
    account_identifier  VARCHAR(64)  NOT NULL,
    account_name        VARCHAR(255),
    currency            CHAR(3)      NOT NULL,
    opening_balance     NUMERIC(38,2) NOT NULL,
    closing_balance     NUMERIC(38,2) NOT NULL,
    credit_total        NUMERIC(38,2) NOT NULL DEFAULT 0,
    debit_total         NUMERIC(38,2) NOT NULL DEFAULT 0,
    entry_count         INTEGER      NOT NULL DEFAULT 0,
    balanced            BOOLEAN      NOT NULL,
    statement_date      DATE,
    period_from         TIMESTAMPTZ,
    period_to           TIMESTAMPTZ,
    source_channel      VARCHAR(32)  NOT NULL,
    source_format       VARCHAR(32)  NOT NULL,
    source_file_name    VARCHAR(512) NOT NULL,
    source_sha256       CHAR(64)     NOT NULL,
    collected_at        TIMESTAMPTZ  NOT NULL,
    ingested_at         TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    correlation_id      VARCHAR(64),
    CONSTRAINT bank_statements_identity UNIQUE (bank_bic, statement_id),
    CONSTRAINT bank_statements_currency_iso CHECK (currency ~ '^[A-Z]{3}$'),
    CONSTRAINT bank_statements_totals_nonneg CHECK (credit_total >= 0 AND debit_total >= 0)
);

CREATE INDEX IF NOT EXISTS ix_bank_statements_account
    ON settlement.bank_statements (account_identifier, statement_date DESC);
CREATE INDEX IF NOT EXISTS ix_bank_statements_bic_collected
    ON settlement.bank_statements (bank_bic, collected_at DESC);
CREATE INDEX IF NOT EXISTS ix_bank_statements_unbalanced
    ON settlement.bank_statements (bank_bic) WHERE balanced = FALSE;

CREATE TABLE IF NOT EXISTS settlement.bank_statement_entries (
    entry_pk            BIGSERIAL PRIMARY KEY,
    statement_pk        BIGINT       NOT NULL
        REFERENCES settlement.bank_statements (statement_pk) ON DELETE CASCADE,
    entry_ref           VARCHAR(140) NOT NULL,
    side                VARCHAR(6)   NOT NULL,
    amount              NUMERIC(38,2) NOT NULL,
    currency            CHAR(3)      NOT NULL,
    value_date          DATE,
    booking_date        DATE,
    counterparty        VARCHAR(255),
    counterparty_account VARCHAR(64),
    remittance          TEXT,
    uetr                VARCHAR(36),
    end_to_end_id       VARCHAR(140),
    bank_reference      VARCHAR(140),
    CONSTRAINT bank_statement_entries_identity UNIQUE (statement_pk, entry_ref),
    CONSTRAINT bank_statement_entries_side CHECK (side IN ('CREDIT','DEBIT')),
    CONSTRAINT bank_statement_entries_amount_positive CHECK (amount > 0),
    CONSTRAINT bank_statement_entries_currency_iso CHECK (currency ~ '^[A-Z]{3}$')
);

CREATE INDEX IF NOT EXISTS ix_bank_statement_entries_statement
    ON settlement.bank_statement_entries (statement_pk);
CREATE INDEX IF NOT EXISTS ix_bank_statement_entries_uetr
    ON settlement.bank_statement_entries (uetr) WHERE uetr IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_bank_statement_entries_e2e
    ON settlement.bank_statement_entries (end_to_end_id) WHERE end_to_end_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS settlement.bank_statement_collections (
    collection_pk       BIGSERIAL PRIMARY KEY,
    bank_bic            VARCHAR(11) NOT NULL,
    account_identifier  VARCHAR(64),
    source_channel      VARCHAR(32) NOT NULL,
    attempted_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    outcome             VARCHAR(32) NOT NULL,
    files_found         INTEGER     NOT NULL DEFAULT 0,
    statements_ingested INTEGER     NOT NULL DEFAULT 0,
    detail              TEXT,
    correlation_id      VARCHAR(64),
    CONSTRAINT bank_statement_collections_outcome CHECK (
        outcome IN ('INGESTED','NO_STATEMENT','UNBALANCED','PARSE_FAILED',
                    'TRANSPORT_FAILED','NOT_CONFIGURED')
    )
);

CREATE INDEX IF NOT EXISTS ix_bank_statement_collections_bic
    ON settlement.bank_statement_collections (bank_bic, attempted_at DESC);

CREATE TABLE IF NOT EXISTS fabric_schema_migrations (
    migration_id TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    description TEXT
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
    statements = _split_sql_block(_SCHEMA)
    statements.append(
        f"""
        INSERT INTO fabric_schema_migrations (migration_id, description)
        VALUES (
            '{REVISION}',
            '{DESCRIPTION.replace("'", "''")}'
        )
        ON CONFLICT (migration_id) DO NOTHING
        """.strip()
    )
    return statements


def down() -> List[str]:
    return [
        "DROP TABLE IF EXISTS settlement.bank_statement_collections",
        "DROP TABLE IF EXISTS settlement.bank_statement_entries",
        "DROP TABLE IF EXISTS settlement.bank_statements",
        f"DELETE FROM fabric_schema_migrations WHERE migration_id = '{REVISION}'",
    ]
