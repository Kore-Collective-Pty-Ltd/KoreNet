import ast
import asyncio
import json
from pathlib import Path
import re
import sys
import uuid

import pyodbc
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope='module')
def local_database():
    name = 'crm_main_test_' + uuid.uuid4().hex
    master_dsn = 'DRIVER={ODBC Driver 17 for SQL Server};SERVER=(localdb)\\MSSQLLocalDB;DATABASE=master;Trusted_Connection=yes;'
    master = pyodbc.connect(master_dsn, autocommit=True, timeout=10)
    master.execute(f'CREATE DATABASE [{name}]')
    dsn = master_dsn.replace('DATABASE=master', 'DATABASE=' + name)
    try:
        connection = pyodbc.connect(dsn, autocommit=True, timeout=10)
        try:
            connection.execute((ROOT / 'migrations/001_main_sqlserver.sql').read_text(encoding='utf-8'))
        finally:
            connection.close()
        yield dsn
    finally:
        master.execute(f'ALTER DATABASE [{name}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE')
        master.execute(f'DROP DATABASE [{name}]')
        master.close()


def test_main_migration_and_preflight_localdb(local_database):
    from main_schema import require_main_schema
    from sqlserver_store import Pool

    asyncio.run(require_main_schema(Pool(local_database)))


def test_static_catalog_compiles_on_localdb(local_database):
    from main_pool_queries import CATALOG, main_query

    failures = []
    connection = pyodbc.connect(local_database, autocommit=False)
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
                if exc.args[0] in {'42000', '42S22', '42S02', '07002'}:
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


def test_dynamic_catalog_compiles_on_localdb(local_database):
    from main_pool_queries import CATALOG, main_query

    failures = []
    connection = pyodbc.connect(local_database, autocommit=False)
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
                if not isinstance(exc, pyodbc.Error) or exc.args[0] in {'42000', '42S22', '42S02', '07002'}:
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