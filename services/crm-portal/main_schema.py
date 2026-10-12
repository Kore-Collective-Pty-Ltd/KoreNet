"""Read-only main database contract validation. Migrations are operator-applied."""

import json
from pathlib import Path

from import_preflight import METADATA_SQL

CONTRACT = json.loads(Path(__file__).with_name('main_schema_contract.json').read_text(encoding='utf-8'))
VERSION_SQL = "SELECT version FROM dbo.crm_sql_schema_versions WHERE version=N'crm-main-sqlserver-v1'"


async def require_main_schema(pool):
    async with pool.acquire() as connection:
        if await connection.fetchval(VERSION_SQL) != 'crm-main-sqlserver-v1':
            raise RuntimeError('CRM SQL Server schema version crm-main-sqlserver-v1 is required')
        rows = await connection.fetch(METADATA_SQL)
    actual = {(row['schema_name'], row['table_name'], row['column_name']): row for row in rows}
    for table, columns in CONTRACT.items():
        for column, requirement in columns.items():
            row = actual.get(('dbo', table, column))
            if row is None:
                raise RuntimeError(f'CRM SQL Server schema missing dbo.{table}.{column}')
            expected = requirement['sqlType'].split('(')[0].lower()
            expected = {'integer': 'int', 'timestamp': 'datetime2'}.get(expected, expected)
            if row['type_name'].lower() != expected:
                raise RuntimeError(f'CRM SQL Server type mismatch dbo.{table}.{column}: expected {expected}')
            if expected in {'decimal', 'numeric'}:
                precision, scale = map(int, requirement['sqlType'].split('(')[1].rstrip(')').split(','))
                if row['precision'] != precision or row['scale'] != scale:
                    raise RuntimeError(f'CRM SQL Server exact decimal contract mismatch dbo.{table}.{column}')