"""SELECT-only destination schema checks. Never migrate or seed source data."""

from __future__ import annotations

import argparse
import asyncio
import json
from decimal import Decimal
from pathlib import Path

from import_source_queries import SOURCE_CATALOG
from sqlserver_store import Pool, connection_string

IDENTITY_SQL = "SELECT DB_NAME() AS database_name, CONVERT(nvarchar(128), DATABASEPROPERTYEX(DB_NAME(), 'Collation')) AS collation"
METADATA_SQL = """SELECT schema_name = SCHEMA_NAME(objects.schema_id),
       table_name = objects.name, column_name = columns.name,
       type_name = types.name, columns.precision, columns.scale
FROM sys.objects AS objects
JOIN sys.columns AS columns ON columns.object_id = objects.object_id
JOIN sys.types AS types ON types.user_type_id = columns.user_type_id
WHERE objects.type IN ('U', 'V')"""

SECONDARY_METADATA_SQL = (
    METADATA_SQL
    + " AND objects.name IN ('CardRecords', 'linked_bank_accounts', 'crypto_transactions', 'fabric_ledger_transactions')"
)
DEFAULT_SCHEMA_SQL = "SELECT SCHEMA_NAME() AS default_schema"
SECONDARY_COLUMNS = {
    "payroll": {
        "CardRecords": "Id CardNumberHash LastFourDigits CardBrand CardType VaultId CardholderName CardholderEmail HolderKoreId Status Currency IsVirtual IsPrimaryFunding Balance AvailableBalance PendingBalance OnlineTransactionsEnabled InternationalTransactionsEnabled ActivatedAt CreatedAt UpdatedAt AuditTrail ExpiryMonth ExpiryYear".split(),
        "linked_bank_accounts": "id vault_id kore_id role account_name bank_name swift_code account_number currency jurisdiction available_balance pending_balance is_reconciled linked_at linked_by".split(),
    },
    "crypto": {
        "crypto_transactions": "transaction_id tx_hash status confirmations block_number confirmed_at created_at".split(),
        "fabric_ledger_transactions": "transaction_id transaction_hash status currency metadata_json created_at".split(),
    },
}


def exact_payroll_amount(value):
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError("Payroll amount must be a finite exact Decimal")
    digits = list(value.as_tuple().digits)
    exponent = value.as_tuple().exponent
    while digits and digits[-1] == 0:
        digits.pop()
        exponent += 1
    if digits and (exponent < -2 or len(digits) + exponent > 16):
        raise ValueError("Payroll amount exceeds the source NUMERIC(18,2) contract")
    return value


async def require_secondary_schema(connection, owner):
    if owner not in SECONDARY_COLUMNS:
        raise ValueError("Unknown secondary pool contract")
    default_schema = await connection.fetchval(DEFAULT_SCHEMA_SQL)
    schema = "fabric" if owner == "crypto" else default_schema
    metadata = await connection.fetch(SECONDARY_METADATA_SQL)
    actual = {
        (row["schema_name"], row["table_name"], row["column_name"]): row
        for row in metadata
    }
    money = {
        "Balance",
        "AvailableBalance",
        "PendingBalance",
        "available_balance",
        "pending_balance",
    }
    for table, columns in SECONDARY_COLUMNS[owner].items():
        for column in columns:
            row = actual.get((schema, table, column))
            if row is None:
                raise RuntimeError(
                    f"Required SQL schema contract missing: {schema}.{table}.{column}"
                )
            if column in money and (
                row["type_name"].lower() not in {"numeric", "decimal"}
                or row["scale"] < 2
                or row["precision"] - row["scale"] < 16
            ):
                raise RuntimeError(
                    f"Exact NUMERIC(18,2) range required: {schema}.{table}.{column}"
                )


def schema_gaps(source: str, metadata: list[dict]) -> list[dict]:
    requirements = json.loads(
        Path(__file__)
        .with_name("import_source_schema.json")
        .read_text(encoding="utf-8")
    )
    actual = {
        (row["schema_name"], row["table_name"], row["column_name"]): row
        for row in metadata
    }
    missing = set()
    inexact = set()
    money_columns = {
        "balance",
        "amount",
        "face_value",
        "fee",
        "AvailableBalance",
        "Balance",
        "Amount",
        "AmountUsd",
        "DailyLimit",
        "MonthlyLimit",
        "limit_amount",
        "daily_limit",
        "monthly_limit",
        "MaxTransactionAmount",
        "UllValue",
        "Aggregated",
    }
    for requirement in requirements:
        if requirement["source"] != source:
            continue
        for column in requirement["columns"]:
            if requirement["query"] == "fabric_forced" and column == "created_at":
                continue
            key = (requirement["schema"], requirement["table"], column)
            row = actual.get(key)
            if row is None:
                missing.add(key)
            elif column in money_columns and row["type_name"].lower() not in {
                "decimal",
                "numeric",
                "bigint",
                "int",
                "smallint",
                "tinyint",
            }:
                inexact.add(key)
    return [
        {
            "reason": "missing_column_or_table",
            "schema": schema,
            "table": table,
            "column": column,
        }
        for schema, table, column in sorted(missing)
    ] + [
        {
            "reason": "exact_numeric_type_required",
            "schema": schema,
            "table": table,
            "column": column,
        }
        for schema, table, column in sorted(inexact)
    ]


async def preflight(source: str) -> dict:
    if source not in SOURCE_CATALOG:
        raise ValueError("Unknown import source")
    pool = Pool(
        connection_string(env_name=SOURCE_CATALOG[source]["environment"]), max_size=1
    )
    try:
        async with pool.acquire() as connection:
            async with connection.transaction():
                identity = await connection.fetchrow(IDENTITY_SQL)
                metadata = await connection.fetch(METADATA_SQL)
        gaps = schema_gaps(source, metadata)
        return {
            "source": source,
            "database": identity,
            "schemaGaps": gaps,
            "schemaReady": not gaps,
            "dataEquivalenceVerified": False,
            "precisionScale": [
                {
                    "schema": row["schema_name"],
                    "table": row["table_name"],
                    "column": row["column_name"],
                    "type": row["type_name"],
                    "precision": row["precision"],
                    "scale": row["scale"],
                }
                for row in metadata
                if row["type_name"].lower() in {"decimal", "numeric"}
            ],
        }
    finally:
        await pool.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=tuple(SOURCE_CATALOG))
    arguments = parser.parse_args()
    result = asyncio.run(preflight(arguments.source))
    print(json.dumps(result))
    raise SystemExit(0 if result["schemaReady"] else 1)
