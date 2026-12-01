"""Author a versioned, schema-only migration from declared CRM schema history."""

import ast
import json
import re
from pathlib import Path

import sqlglot
from sqlglot import exp
from sqlglot.errors import ErrorLevel

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from main_schema import physical_table  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def main():
    source = (ROOT / 'app.py').read_text(encoding='utf-8')
    archive = ROOT / 'archive/postgres_startup_reference.txt'
    if archive.exists():
        source += '\n' + archive.read_text(encoding='utf-8')
    tree = ast.parse(source)
    constants = {node.targets[0].id: node.value.value for node in tree.body if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)}
    splitter = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == '_split_sql_statements')
    scope = {'re': re}
    exec(compile(ast.Module(body=[splitter], type_ignores=[]), '<isolated-splitter>', 'exec'), scope)
    tables = {}
    constraints = {}
    refused = []
    statements = []
    statements.append("CREATE TABLE crm_pnr_go_live_state (id SMALLINT PRIMARY KEY, go_live_status TEXT NOT NULL, correlation_id TEXT, source TEXT, metadata JSONB DEFAULT '{}'::jsonb, updated_at TIMESTAMPTZ DEFAULT NOW())")
    for name in ('SCHEMA_SQL', 'NEW_SCHEMA_EXTENSIONS', '_MIGRATION_TRACKING_DDL'):
        statements.extend(scope['_split_sql_statements'](constants[name]))
    for value in constants.values():
        statements.extend(re.findall(r'ALTER TABLE\s+\w+\s+ADD COLUMN IF NOT EXISTS[^;]+;', value, re.I))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'execute' and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str) and re.search(r'CREATE TABLE', node.args[0].value, re.I):
            statements.append(node.args[0].value)
    for statement in statements:
        text = re.sub(r'--[^\n]*', '', statement).strip()
        if not re.match(r'(CREATE TABLE|ALTER TABLE)', text, re.I):
            continue
        try:
            parsed = sqlglot.parse_one(text, read='postgres', error_level=ErrorLevel.RAISE)
            if isinstance(parsed, exp.Create) and isinstance(parsed.this, exp.Schema):
                table = parsed.this.this.name
                tables.setdefault(table, {})
                constraints.setdefault(table, [])
                for column in parsed.this.expressions:
                    if isinstance(column, exp.ColumnDef):
                        tables[table].setdefault(column.name, column)
                    else:
                        constraints[table].append(column)
            elif isinstance(parsed, exp.Alter):
                table = parsed.this.name
                for action in parsed.args.get('actions', []):
                    if isinstance(action, exp.ColumnDef):
                        tables.setdefault(table, {}).setdefault(action.name, action)
                    else:
                        refused.append({'statement': text, 'reason': 'Non-column ALTER requires operator review'})
            else:
                refused.append({'statement': text, 'reason': 'Unsupported schema statement'})
        except Exception as exc:
            refused.append({'statement': text, 'reason': str(exc)})
    contract = {}
    ddl = ['SET XACT_ABORT ON;', 'BEGIN TRANSACTION;', "IF SCHEMA_ID(N'crm') IS NULL EXEC(N'CREATE SCHEMA crm');"]
    for table, columns in tables.items():
        rendered = []
        contract[table] = {}
        table_keys = {identifier.name for constraint in constraints.get(table, []) for identifier in constraint.find_all(exp.Identifier)}
        for name, original in columns.items():
            column = original.copy()
            column.args.pop('exists', None)
            datatype = column.args['kind']
            source_type = datatype.sql(dialect='postgres')
            json_column = datatype.is_type(exp.DataType.Type.JSON, exp.DataType.Type.JSONB, exp.DataType.Type.ARRAY)
            if datatype.is_type(exp.DataType.Type.TEXT, exp.DataType.Type.JSON, exp.DataType.Type.JSONB, exp.DataType.Type.ARRAY):
                datatype = exp.DataType.build('NVARCHAR(MAX)', dialect='tsql')
            elif datatype.is_type(exp.DataType.Type.TIMESTAMPTZ):
                datatype = exp.DataType.build('DATETIMEOFFSET(6)', dialect='tsql')
            elif datatype.is_type(exp.DataType.Type.UUID):
                datatype = exp.DataType.build('UNIQUEIDENTIFIER', dialect='tsql')
            elif datatype.is_type(exp.DataType.Type.BOOLEAN):
                datatype = exp.DataType.build('BIT', dialect='tsql')
            elif source_type.upper() in {'BIGSERIAL', 'SERIAL'}:
                datatype = exp.DataType.build('BIGINT' if source_type.upper() == 'BIGSERIAL' else 'INT', dialect='tsql')
                column.append('constraints', exp.ColumnConstraint(kind=exp.GeneratedAsIdentityColumnConstraint()))
            column.set('kind', datatype)
            for cast in list(column.find_all(exp.Cast)):
                if cast.to.is_type(exp.DataType.Type.TEXT, exp.DataType.Type.JSON, exp.DataType.Type.JSONB):
                    cast.set('to', exp.DataType.build('NVARCHAR(MAX)', dialect='tsql'))
            for array in list(column.find_all(exp.Array)):
                array.replace(exp.Literal.string(json.dumps([item.this for item in array.expressions])))
            for function in list(column.find_all(exp.Anonymous)):
                if function.name.lower() in {'gen_random_uuid', 'uuid_generate_v4'}:
                    function.replace(exp.Anonymous(this='NEWID'))
            for now in list(column.find_all(exp.CurrentTimestamp)):
                now.replace(exp.Anonymous(this='SYSUTCDATETIME'))
            for boolean in list(column.find_all(exp.Boolean)):
                boolean.replace(exp.Literal.number(1 if boolean.this else 0))
            for foreign in list(column.find_all(exp.Reference)):
                column.set('constraints', [item for item in column.constraints if not isinstance(item.kind, exp.Reference)])
                refused.append({'table': table, 'column': name, 'reason': 'Foreign-key action requires separately reviewed SQL Server migration'})
            keyed = any(isinstance(item.kind, (exp.PrimaryKeyColumnConstraint, exp.UniqueColumnConstraint)) for item in column.constraints)
            if datatype.is_type(exp.DataType.Type.NVARCHAR) and (keyed or name in table_keys):
                column.set('kind', exp.DataType.build('NVARCHAR(200)', dialect='tsql'))
            sql = column.sql(dialect='tsql', unsupported_level=ErrorLevel.RAISE)
            rendered.append(sql)
            contract[table][name] = {'sourceType': source_type, 'sqlType': column.args['kind'].sql(dialect='tsql'), 'json': json_column, 'nullable': not any(isinstance(item.kind, (exp.NotNullColumnConstraint, exp.PrimaryKeyColumnConstraint)) for item in column.constraints)}
        for constraint in constraints.get(table, []):
            rendered.append(constraint.sql(dialect='tsql', unsupported_level=ErrorLevel.RAISE))
        ddl.append(f"IF OBJECT_ID(N'crm.{physical_table(table)}', N'U') IS NULL\nBEGIN\nCREATE TABLE crm.[{physical_table(table)}] (\n    " + ',\n    '.join(rendered) + '\n);\nEND;')
    ddl.extend([
        "IF OBJECT_ID(N'crm.crm_sql_schema_versions', N'U') IS NULL CREATE TABLE crm.crm_sql_schema_versions (version nvarchar(128) NOT NULL PRIMARY KEY, applied_at datetimeoffset(6) NOT NULL DEFAULT SYSUTCDATETIME());",
        "IF NOT EXISTS (SELECT 1 FROM crm.crm_sql_schema_versions WHERE version=N'crm-main-sqlserver-v1') INSERT INTO crm.crm_sql_schema_versions(version) VALUES(N'crm-main-sqlserver-v1');",
        'COMMIT TRANSACTION;',
    ])
    (ROOT / 'migrations').mkdir(exist_ok=True)
    (ROOT / 'migrations' / '001_main_sqlserver.sql').write_text('\n\n'.join(ddl) + '\n', encoding='utf-8')
    (ROOT / 'main_schema_contract.json').write_text(json.dumps(contract, indent=2) + '\n', encoding='utf-8')
    (ROOT / 'main_schema_review.json').write_text(json.dumps(refused, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'tables': len(contract), 'reviewRequirements': len(refused)}))


if __name__ == '__main__':
    main()