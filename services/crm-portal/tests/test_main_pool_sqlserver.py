import ast
import asyncio
import json
from pathlib import Path
import re
import sys
import uuid

import pyodbc
import pytest

from azure_sql_test import disposable_database

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def test_dashboard_database_status_does_not_invent_backend_health():
    template = (ROOT / 'templates/index.html').read_text(encoding='utf-8')
    assert "statusRow('Azure SQL', 'Not checked', 'yellow')" in template
    assert "statusRow('PostgreSQL'" not in template


def test_legacy_localdb_flag_cannot_open_a_database(monkeypatch):
    import azure_sql_test

    monkeypatch.setenv('CRM_TEST_LOCALDB', '1')
    monkeypatch.delenv('CRM_TEST_AZURE_SQL', raising=False)

    def unexpected_connection(*args, **kwargs):
        pytest.fail('Legacy LocalDB flag must not open a database connection')

    monkeypatch.setattr(azure_sql_test, 'connect', unexpected_connection)
    with pytest.raises(pytest.skip.Exception, match='CRM_TEST_AZURE_SQL=1'):
        with disposable_database('KoreNetCrmMainTest'):
            pytest.fail('Azure SQL opt-in is required')


def test_localdb_connection_is_rejected_before_authentication(monkeypatch):
    import azure_sql_test

    def unexpected_token():
        pytest.fail('LocalDB must be rejected before Azure authentication')

    monkeypatch.setattr(azure_sql_test, '_token_attrs', unexpected_token)
    with pytest.raises(ValueError, match='require Azure SQL'):
        azure_sql_test.connect('SERVER=(localdb)\\MSSQLLocalDB;DATABASE=master;')


@pytest.fixture(scope='module')
def azure_database():
    with disposable_database('KoreNetCrmMainTest') as (dsn, connect):
        connection = connect(dsn)
        try:
            connection.execute((ROOT / 'migrations/001_main_sqlserver.sql').read_text(encoding='utf-8'))
            # External Fabric-owned table read by CRM_20905; shape copied from
            # production KoreNetProd metadata (columns used by the CRM read only).
            connection.execute("IF SCHEMA_ID(N'fabric') IS NULL EXEC(N'CREATE SCHEMA fabric')")
            connection.execute(
                "CREATE TABLE fabric.ncd_issuances (id uniqueidentifier NOT NULL PRIMARY KEY, "
                "ncd_id nvarchar(max) NOT NULL, instrument_name nvarchar(max) NOT NULL, "
                "bank_name nvarchar(max) NOT NULL, country_name nvarchar(max) NOT NULL, "
                "currency nvarchar(max) NOT NULL, face_value_usd decimal(20,2) NOT NULL, "
                "maturity_date datetime2 NULL, isin nchar(12) NULL, status nvarchar(max) NOT NULL, "
                "created_at datetime2 NOT NULL)"
            )
        finally:
            connection.close()
        yield dsn


def test_main_migration_and_preflight_azure_sql(azure_database):
    from main_schema import require_main_schema
    from sqlserver_store import Pool

    asyncio.run(require_main_schema(Pool(azure_database)))


def test_static_catalog_compiles_on_azure_sql(azure_database):
    from azure_sql_test import connect as sql_connect
    from main_pool_queries import CATALOG, main_query

    failures = []
    connection = sql_connect(azure_database, autocommit=False)
    try:
        for key, plan in CATALOG.items():
            if plan['holes']:
                continue
            maximum = max((int(value) for value in re.findall(r'__crm_parameter_(\d+)__', plan['sql'])), default=0)
            sql, *values = main_query(key, (), (None,) * maximum)
            for match in re.finditer(r'TOP \((\?)\)', sql):
                values[sql[:match.start(1)].count('?')] = 1
            for match in re.finditer(r'(?:OFFSET|FETCH FIRST) (\?)', sql):
                values[sql[:match.start(1)].count('?')] = 0 if sql[match.start():].startswith('OFFSET') else 1
            try:
                cursor = connection.execute(sql, values)
                while cursor.nextset():
                    pass
                cursor.close()
            except pyodbc.Error as exc:
                if exc.args[0] in {'42000', '42S22', '42S02', '07002'} or 'parameter markers' in str(exc):
                    failures.append((key, str(exc)))
            finally:
                connection.rollback()
    finally:
        connection.close()
    assert not failures, '\n'.join(f'{key}: {error}' for key, error in failures)


def test_main_source_compile_and_no_pg_runtime():
    tree = ast.parse((ROOT / 'app.py').read_text(encoding='utf-8'))
    compile(tree, 'app.py', 'exec')
    assert not any(isinstance(node, ast.Name) and node.id == 'asyncpg' for node in ast.walk(tree))
    assert not any(isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.startswith(('postgres://', 'postgresql://')) for node in ast.walk(tree))


def test_catalog_is_tsql_and_complete():
    from main_pool_queries import CATALOG
    from sqlglot.errors import ErrorLevel
    import sqlglot

    report = json.loads((ROOT / 'main_pool_port_report.json').read_text(encoding='utf-8'))
    assert len(CATALOG) == len(report['ported'])
    for key, plan in CATALOG.items():
        sql = plan['sql']
        assert not re.search(r'\$\d+|\bJSONB\b|\bNOW\s*\(|\bILIKE\b|\bON CONFLICT\b|::', sql, re.I), key
        if not plan['holes'] and not sql.startswith('DELETE '):
            sqlglot.parse(sql, read='tsql', error_level=ErrorLevel.RAISE)


def test_dynamic_catalog_compiles_on_azure_sql(azure_database):
    from azure_sql_test import connect as sql_connect
    from main_pool_queries import CATALOG, main_query

    failures = []
    connection = sql_connect(azure_database, autocommit=False)
    try:
        for key, plan in CATALOG.items():
            if not plan['holes']:
                continue
            holes = []
            for mode in plan['holes']:
                kind = mode['kind']
                if kind == 'ordinal':
                    holes.append(1)
                elif kind == 'where':
                    holes.append('1=1')
                elif kind == 'set':
                    holes.append('' if key == 'CRM_3500' else next(iter(mode['fragments']), ''))
                else:
                    holes.append(mode['allowed'][0])
            if plan.get('identifierSets'):
                identifiers = plan['identifierSets']
                for index, value in zip(identifiers['slots'], identifiers['allowed'][0]):
                    holes[index] = value
            try:
                sql, *values = main_query(key, tuple(holes), (None,) * 65)
                for match in re.finditer(r'TOP \((\?)\)|(?:OFFSET|FETCH FIRST) (\?)', sql):
                    position = match.start(1) if match.group(1) else match.start(2)
                    values[sql[:position].count('?')] = 0 if sql[match.start():].startswith('OFFSET') else 1
                cursor = connection.execute(sql, values)
                while cursor.nextset():
                    pass
                cursor.close()
            except (pyodbc.Error, ValueError) as exc:
                if not isinstance(exc, pyodbc.Error) or exc.args[0] in {'42000', '42S22', '42S02', '07002'} or 'parameter markers' in str(exc):
                    failures.append((key, str(exc)))
            finally:
                connection.rollback()
    finally:
        connection.close()
    assert not failures, '\n'.join(f'{key}: {error}' for key, error in failures)


def test_dynamic_binding_and_rejection():
    from main_pool_queries import CATALOG, main_query
    plan_id, plan = next((key, plan) for key, plan in CATALOG.items() if any(mode['kind'] == 'where' and '(name ILIKE $1 OR email ILIKE $1 OR company ILIKE $1)' in mode['fragments'] for mode in plan['holes']))
    holes = tuple('1=1 AND (name ILIKE $1 OR email ILIKE $1 OR company ILIKE $1)' if mode['kind'] == 'where' else 2 + index for index, mode in enumerate(plan['holes']))
    values = ('%fixture%', 10, 0, 0, 0)
    sql, *bound = main_query(plan_id, holes, values)
    assert 'LOWER(name)' in sql
    assert bound[:3] == ['%fixture%'] * 3
    bad = tuple('1=1; DROP TABLE crm_contacts' if mode['kind'] == 'where' else 2 + index for index, mode in enumerate(plan['holes']))
    with pytest.raises(ValueError, match='Unregistered'):
        main_query(plan_id, bad, values)

def test_mapping_review_refusals_and_schema_binding():
    from main_pool_queries import CATALOG, REPORT

    assert [item['plan'] for item in REPORT['refused']] == ['CRM_20744']
    assert {'CRM_5021', 'CRM_8081', 'CRM_20601', 'CRM_20905'} <= set(CATALOG)
    for key, plan in CATALOG.items():
        texts = [plan['sql']] + [fragment['sql'] for mode in plan['holes'] for fragment in mode.get('fragments', {}).values()]
        assert not any(re.search(r'\bdbo\.', text) for text in texts), key


def test_dynamic_table_combinations_use_the_reviewed_main_schema():
    from main_pool_queries import CATALOG, main_query
    from main_schema import CONTRACT, SCHEMA

    for key in ('CRM_5294', 'CRM_20288', 'CRM_21217'):
        plan = CATALOG[key]
        identifiers = plan['identifierSets']
        for combination in identifiers['allowed']:
            holes = [None] * len(plan['holes'])
            for index, value in zip(identifiers['slots'], combination):
                holes[index] = value
            sql, *_ = main_query(key, tuple(holes), (None,))
            for value in combination:
                if value in CONTRACT:
                    assert re.search(rf'(?:\[{SCHEMA}\]|\b{SCHEMA})\.\[{value}\]', sql), (key, sql)
        for index, mode in enumerate(plan['holes']):
            if mode['kind'] == 'identifier' and all(name.startswith('crm_') for name in mode['allowed']):
                assert re.search(rf'(?:\[{SCHEMA}\]|\b{SCHEMA})\.__crm_hole_{index}__', plan['sql']), key


def test_literal_dollar_text_is_not_a_bind_marker():
    from main_pool_queries import CATALOG, main_query
    from sqlserver_store import compile_query

    for key in ('CRM_6461', 'CRM_7963'):
        assert "'Initial $' + '5,000,000 USD sovereign credit allocation" in CATALOG[key]['sql']
        assert '__crm_parameter_5__' not in CATALOG[key]['sql']
    sql, *values = main_query('CRM_6461', (), ('E-1',))
    assert sql.count('?') == len(values) == 2
    compile_query(sql, tuple(values))


def test_payroll_run_detail_always_binds_legacy_slot():
    from main_pool_queries import main_query

    for pattern in (None, 'PAY-PR-OCT-%'):
        sql, *values = main_query('CRM_8081', (), ('RUN-1', 'PAY-PR-OCT-', pattern))
        assert sql.count('?') == len(values)
        assert values.count(pattern) == 2


def test_mapped_plans_return_reviewed_values(azure_database):
    from decimal import Decimal

    from main_pool_queries import main_query
    from sqlserver_store import Pool

    suffix = uuid.uuid4().hex[:8]
    run_ref = f'RUN-{suffix}'
    prefix = f'PAY-PR-{suffix}-'
    beneficiary, first, second = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    async def scenario():
        pool = Pool(azure_database)
        try:
            async with pool.acquire() as conn:
                await conn.execute("INSERT INTO crm.crm_instruments (instrument_id, name, instrument_type, currency, face_value) VALUES (?, ?, ?, ?, ?)", f'INS-{suffix}', 'Note', 'NCD', 'USD', Decimal('1000.25'))
                await conn.execute("INSERT INTO crm.crm_institutions (id, name, bic, country) VALUES (?, ?, ?, ?)", uuid.uuid4(), f'Alpha {suffix}', f'AL{suffix}'.upper(), 'ZA')
                await conn.execute("INSERT INTO crm.crm_beneficiaries (id, beneficiary_id, name) VALUES (?, ?, ?)", beneficiary, f'BEN-{suffix}', 'Payee')
                await conn.execute("INSERT INTO crm.crm_payroll_employees (id, employee_id, full_name, [position]) VALUES (?, ?, ?, ?), (?, ?, ?, ?)", first, f'E1{suffix}', 'First', 'Analyst', second, f'E2{suffix}', 'Second', 'Clerk')
                await conn.execute(
                    "INSERT INTO crm.crm_payments (payment_ref, beneficiary_id, amount, payroll_run_ref, payroll_employee_id, created_at) VALUES "
                    "(?, ?, 10.00, ?, ?, '2026-10-01T00:00:00+00:00'), (?, ?, 20.00, NULL, NULL, '2026-10-02T00:00:00+00:00'), (?, ?, 30.00, ?, NULL, '2026-10-03T00:00:00+00:00')",
                    f'{prefix}E1{suffix}', beneficiary, run_ref, first, f'{prefix}E2{suffix}', beneficiary, f'OTHER-{suffix}', beneficiary, run_ref,
                )
                await conn.execute(
                    "INSERT INTO crm.crm_payroll_mt199_log (run_ref, employee_id, mt199_ref, sender_bic, amount, value_date, created_at) VALUES "
                    "(?, ?, 'MT-DATED', 'KORENETZZ', 10.00, '2026-10-01', '2026-10-01T00:00:00+00:00'), (?, ?, 'MT-UNDATED', 'KORENETZZ', 10.00, '2026-10-01', NULL)",
                    run_ref, f'E1{suffix}', run_ref, f'E1{suffix}',
                )
                instrument = await conn.fetchrow(*main_query('CRM_5021', (), (f'INS-{suffix}',)))
                institutions = await conn.fetch(*main_query('CRM_20601', (), (f'%al{suffix}%', 5)))
                current = await conn.fetch(*main_query('CRM_8081', (), (run_ref, prefix, None)))
                legacy = await conn.fetch(*main_query('CRM_8081', (), (run_ref, prefix, prefix + '%')))
                await conn.execute(
                    "INSERT INTO fabric.ncd_issuances (id, ncd_id, instrument_name, bank_name, country_name, currency, face_value_usd, isin, status, created_at) VALUES (?, ?, 'NCD', 'Bank', 'ZA', 'USD', 5.50, ?, 'ACTIVE', SYSUTCDATETIME())",
                    uuid.uuid4(), f'NCD-{suffix}', 'US12345',
                )
                registry = [row for row in await conn.fetch(*main_query('CRM_20905', (), ())) if row['isin'] == 'US12345']
                await conn.execute(*main_query('CRM_6461', (), (f'E1{suffix}',)))
                note = await conn.fetchval("SELECT notes FROM crm.crm_card_loads WHERE load_ref = ?", f'LOAD-INIT-E1{suffix}')
            return instrument, institutions, current, legacy, registry, note
        finally:
            await pool.close()

    instrument, institutions, current, legacy, registry, note = asyncio.run(scenario())
    assert note == 'Initial $5,000,000 USD sovereign credit allocation - Black Series Global KoreOne'
    assert instrument['issue_date'] is None and instrument['face_value'] == Decimal('1000.25')
    assert [(row['swift_bic'], row['tier']) for row in institutions] == [(f'AL{suffix}'.upper(), None)]
    assert [row['payment_ref'] for row in current] == [f'{prefix}E1{suffix}', f'OTHER-{suffix}']
    assert current[0]['dispatch_ref'] == 'MT-UNDATED' and current[1]['employee_id'] is None
    assert [row['employee_id'] for row in legacy] == [f'E1{suffix}', f'E2{suffix}', None]
    assert registry and registry[0]['is_archived'] is None and registry[0]['face_value_usd'] == Decimal('5.50')