"""Read-only main database contract validation. Migrations are operator-applied."""

import json
from pathlib import Path

from import_preflight import METADATA_SQL

CONTRACT = json.loads(Path(__file__).with_name('main_schema_contract.json').read_text(encoding='utf-8'))
SCHEMA = 'crm'  # KoreDb.SchemaMap.g.cs: korenet_crm.public -> crm
# D4 (owner-approved 2026-10-12): the CRM's PNR go-live anchor gets its own table.
# Production's legacy crm.crm_pnr_go_live_state has an unrelated shape (including
# kill_switch_armed) and is intentionally left untouched.
PHYSICAL_TABLES = {'crm_pnr_go_live_state': 'crm_pnr_go_live_anchor'}


def physical_table(table):
    return PHYSICAL_TABLES.get(table, table)


VERSION_SQL = "SELECT version FROM crm.crm_sql_schema_versions WHERE version=N'crm-main-sqlserver-v1'"


async def require_main_schema(pool):
    async with pool.acquire() as connection:
        if await connection.fetchval(VERSION_SQL) != 'crm-main-sqlserver-v1':
            raise RuntimeError('CRM SQL Server schema version crm-main-sqlserver-v1 is required')
        rows = await connection.fetch(METADATA_SQL)
    actual = {(row['schema_name'], row['table_name'], row['column_name']): row for row in rows}
    for logical, columns in CONTRACT.items():
        table = physical_table(logical)
        for column, requirement in columns.items():
            row = actual.get((SCHEMA, table, column))
            if row is None:
                raise RuntimeError(f'CRM SQL Server schema missing {SCHEMA}.{table}.{column}')
            expected = requirement['sqlType'].split('(')[0].lower()
            expected = {'integer': 'int', 'timestamp': 'datetime2', 'numeric': 'decimal'}.get(expected, expected)
            actual_type = {'numeric': 'decimal'}.get(row['type_name'].lower(), row['type_name'].lower())
            # D2 (owner-approved 2026-10-12): production stores TIMESTAMPTZ as UTC
            # datetime2; accepted only with at least microsecond scale.
            if expected == 'datetimeoffset' and actual_type == 'datetime2':
                if row['scale'] < 6:
                    raise RuntimeError(f'CRM SQL Server UTC datetime2 scale below 6 for {SCHEMA}.{table}.{column}')
                continue
            if actual_type != expected:
                raise RuntimeError(f'CRM SQL Server type mismatch {SCHEMA}.{table}.{column}: expected {expected}')
            if expected == 'decimal':
                precision, scale = map(int, requirement['sqlType'].split('(')[1].rstrip(')').split(','))
                if row['precision'] != precision or row['scale'] != scale:
                    raise RuntimeError(f'CRM SQL Server exact decimal contract mismatch {SCHEMA}.{table}.{column}')