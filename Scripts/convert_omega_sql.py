"""Offline structured conversion of the Omega report-store SQL family."""

from __future__ import annotations

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run."
)


import argparse
import ast
import json
import re
from pathlib import Path

import sqlglot
from sqlglot import exp


def table_name(table):
    name = "_".join(part for part in (table.db, table.name) if part)
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}", name):
        raise ValueError("Unsupported report table identifier")
    return name


def normalize(expression):
    expression = expression.copy()
    for table in list(expression.find_all(exp.Table)):
        if table.name:
            name = table_name(table)
            table.set("this", exp.to_identifier(name))
            table.set("db", exp.to_identifier("dbo"))
    for parameter in list(expression.find_all(exp.Parameter)):
        value = parameter.this
        if not isinstance(value, exp.Literal) or not value.this.isdigit():
            raise ValueError("Unsupported report SQL parameter")
        parameter.set("this", exp.Var(this=f"p{value.this}"))
    for datatype in list(expression.find_all(exp.DataType)):
        source = datatype.sql(dialect="postgres").upper()
        replacements = {
            "JSONB": "NVARCHAR(MAX)",
            "JSON": "NVARCHAR(MAX)",
            "TEXT": "NVARCHAR(MAX)",
            "TIMESTAMPTZ": "DATETIMEOFFSET(7)",
            "DOUBLE PRECISION": "FLOAT",
        }
        if source in replacements:
            datatype.replace(exp.DataType.build(replacements[source], dialect="tsql"))
    return expression


def convert_statement(statement, bounded_columns=None):
    original = sqlglot.parse_one(statement, read="postgres")
    if isinstance(original, exp.Create) and original.args.get("kind") == "SCHEMA":
        return None, None
    expression = normalize(original)
    if isinstance(expression, exp.Create):
        expression.set("exists", False)
        kind = expression.args.get("kind")
        if kind == "TABLE":
            table = expression.this.this
            name = table.name
            for column in expression.this.expressions:
                if isinstance(column, exp.ColumnDef) and column.name in (
                    bounded_columns or {}
                ).get(name, set()):
                    if column.kind.sql(dialect="tsql").upper() == "NVARCHAR(MAX)":
                        column.set(
                            "kind", exp.DataType.build("NVARCHAR(256)", dialect="tsql")
                        )
            sql = expression.sql(
                dialect="tsql", unsupported_level=sqlglot.ErrorLevel.RAISE
            )
            return (
                f"IF OBJECT_ID(N'dbo.{name}', N'U') IS NULL\nBEGIN\n{sql};\nEND;",
                f"SELECT TOP (0) * FROM dbo.[{name}];",
            )
        if kind == "INDEX":
            index = expression.this
            for ordering in index.find_all(exp.Ordered):
                ordering.set("nulls_first", not bool(ordering.args.get("desc")))
            name = index.this.name
            table = index.args["table"]
            parameters = index.args.get("params")
            if parameters and str(parameters.args.get("using", "")).lower() == "gin":
                keys = parameters.args.get("columns") or []
                key = keys[0].this if len(keys) == 1 else None
                if isinstance(key, exp.Opclass):
                    key = key.this
                if not isinstance(key, exp.Column) or key.name != "report":
                    raise ValueError(
                        "Only report JSON GIN indexes have a covering-index replacement"
                    )
                parameters.set("using", None)
                parameters.set(
                    "columns",
                    [exp.Ordered(this=exp.column("correlation_id"), nulls_first=True)],
                )
                parameters.set("include", [exp.to_identifier("report")])
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}", name):
                raise ValueError("Unsupported index identifier")
            sql = expression.sql(
                dialect="tsql", unsupported_level=sqlglot.ErrorLevel.RAISE
            )
            return (
                f"IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'{name}' "
                f"AND object_id = OBJECT_ID(N'dbo.{table.name}'))\n{sql};"
            ), None
        raise ValueError(f"Unsupported schema operation: {kind}")
    if isinstance(expression, exp.Insert):
        conflict = expression.args.get("conflict")
        expression.set("conflict", None)
        returning = expression.args.get("returning")
        if returning:
            for column in returning.find_all(exp.Column):
                column.set("table", exp.to_identifier("INSERTED"))
        sql = expression.sql(dialect="tsql", unsupported_level=sqlglot.ErrorLevel.RAISE)
        if conflict:
            if str(conflict.args.get("action")).upper() != "DO NOTHING":
                raise ValueError(
                    "Conflict updates require an explicit service-specific port"
                )
            columns = expression.this.expressions
            values = expression.expression.expressions
            if len(values) != 1 or not isinstance(expression.expression, exp.Values):
                raise ValueError(
                    "Only single-row report inserts support conflict deduplication"
                )
            value_by_column = {
                column.name: value
                for column, value in zip(columns, values[0].expressions)
            }
            keys = []
            for key in conflict.args.get("conflict_keys") or []:
                column = key.this if isinstance(key, exp.Ordered) else key
                value = value_by_column.get(column.name)
                if value is None:
                    raise ValueError("Conflict column is not present in report insert")
                keys.append(f"[{column.name}] = {value.sql(dialect='tsql')}")
            if not keys:
                raise ValueError("Conflict insert requires explicit unique keys")
            table = expression.this.this.sql(dialect="tsql")
            sql = (
                "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;\n"
                f"IF NOT EXISTS (SELECT 1 FROM {table} WITH (UPDLOCK, HOLDLOCK) WHERE {' AND '.join(keys)})\n{sql}"
            )
        return sql, None
    if not isinstance(expression, (exp.Select, exp.Delete, exp.Update)):
        raise ValueError(f"Unsupported SQL statement: {type(expression).__name__}")
    return (
        expression.sql(dialect="tsql", unsupported_level=sqlglot.ErrorLevel.RAISE),
        None,
    )


def convert_sql(sql):
    pieces = re.split(r"('(?:''|[^'])*')", sql)
    sql = "".join(
        piece if index % 2 else re.sub(r"\$([1-9][0-9]*)", r"$\1 ", piece)
        for index, piece in enumerate(pieces)
    )
    statements = sqlglot.parse(sql, read="postgres")
    bounded_columns = {}
    for statement in statements:
        if not isinstance(statement, exp.Create):
            continue
        if statement.args.get("kind") == "TABLE":
            name = table_name(statement.this.this)
            for column in statement.this.expressions:
                if isinstance(column, exp.ColumnDef) and any(
                    isinstance(
                        constraint.kind,
                        (exp.PrimaryKeyColumnConstraint, exp.UniqueColumnConstraint),
                    )
                    for constraint in column.constraints
                ):
                    bounded_columns.setdefault(name, set()).add(column.name)
        elif statement.args.get("kind") == "INDEX":
            index = statement.this
            parameters = index.args.get("params")
            if parameters and str(parameters.args.get("using", "")).lower() != "gin":
                name = table_name(index.args["table"])
                for column in index.find_all(exp.Column):
                    bounded_columns.setdefault(name, set()).add(column.name)
    converted = []
    probes = []
    schema = False
    for statement in statements:
        if statement is None:
            continue
        schema = schema or isinstance(statement, exp.Create)
        output, probe = convert_statement(
            statement.sql(dialect="postgres"), bounded_columns
        )
        if output:
            converted.append(output)
        if probe:
            probes.append(probe)
    return "\n".join(probes if schema else converted), (
        "\n".join(converted) if schema else ""
    )


def analyze(path):
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    changes = []
    migrations = []
    lines = source.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        value = node.value.strip()
        if not re.match(
            r"^(CREATE|INSERT|SELECT|UPDATE|DELETE)\s", value, re.IGNORECASE
        ):
            continue
        replacement, migration = convert_sql(value)
        start = offsets[node.lineno - 1] + node.col_offset
        end = offsets[node.end_lineno - 1] + node.end_col_offset
        changes.append((start, end, repr(replacement)))
        if migration:
            migrations.append(migration)
    for start, end, value in sorted(changes, reverse=True):
        source = source[:start] + value + source[end:]
    source = source.replace("import asyncpg", "from . import omega_sql as asyncpg")
    source = re.sub(r"\bpg_(connection_string|min_pool|max_pool)\b", r"sql_\1", source)
    source = source.replace('"postgres"', '"sqlserver"').replace(
        "PostgreSQL", "SQL Server"
    )
    source = source.replace("_PG_", "_SQL_")
    source = source.replace("as asyncpg", "as sql_driver").replace(
        "asyncpg.create_pool", "sql_driver.create_pool"
    )
    parsed = ast.parse(source)
    source_lines = source.splitlines(keepends=True)
    insertions = []
    for method in ast.walk(parsed):
        if not isinstance(method, ast.AsyncFunctionDef):
            continue
        for handler in (
            node for node in ast.walk(method) if isinstance(node, ast.ExceptHandler)
        ):
            if not handler.body or isinstance(handler.body[-1], ast.Raise):
                continue
            indent = " " * handler.body[0].col_offset
            if method.name == "start":
                insertions.append(
                    (
                        handler.body[0].lineno - 1,
                        indent
                        + "if self._pool is not None:\n"
                        + indent
                        + "    await self._pool.close()\n",
                    )
                )
            insertions.append((handler.end_lineno, indent + "raise\n"))
    for line, addition in sorted(insertions, reverse=True):
        source_lines.insert(line, addition)
    source = "".join(source_lines)
    ast.parse(source)
    return (
        source,
        "SET XACT_ABORT ON;\nBEGIN TRANSACTION;\n"
        + "\n".join(migrations)
        + "\nCOMMIT TRANSACTION;\n",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--root", type=Path, default=Path(__file__).resolve().parents[1]
    )
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--service")
    args = parser.parse_args()
    outcomes = []
    refused = []
    for path in sorted((args.root / "services").glob("omega*/**/persistence.py")):
        if args.service and path.parent.parent.name != args.service:
            continue
        original = path.read_text(encoding="utf-8")
        if "import asyncpg" not in original:
            continue
        try:
            converted, migration = analyze(path)
            outcomes.append((path, converted, migration))
        except Exception as error:
            refused.append(
                {"path": path.relative_to(args.root).as_posix(), "reason": str(error)}
            )
    if args.apply:
        adapter = (args.root / "services" / "shared" / "omega_sql.py").read_text(
            encoding="utf-8"
        )
        plans = []
        for path, converted, migration in outcomes:
            service = path.parent.parent
            config_path = path.with_name("config.py")
            config = config_path.read_text(encoding="utf-8")
            config = re.sub(
                r"\bpg_(connection_string|min_pool|max_pool)\b", r"sql_\1", config
            )
            config = config.replace(
                "KORENET_PG_CONNECTION_STRING", "KORENET_SQL_CONNECTION_STRING"
            )
            config = config.replace("_PG_", "_SQL_").replace("PostgreSQL", "SQL Server")
            ast.parse(config)
            requirements_path = service / "requirements.txt"
            requirements = requirements_path.read_text(encoding="utf-8")
            requirements, replacements = re.subn(
                r"(?m)^asyncpg[^\r\n]*", "pyodbc==5.2.0", requirements
            )
            if replacements != 1:
                raise ValueError(f"Expected one asyncpg dependency in {service}")
            docker_path = service / "Dockerfile"
            docker = docker_path.read_text(encoding="utf-8")
            docker, replacements = re.subn(
                r"(FROM python:[0-9.]+)-slim(?!-)", r"\1-slim-bookworm", docker
            )
            if replacements != 1:
                raise ValueError(f"Unrecognized base image for {service}")
            install = (
                "ADD https://packages.microsoft.com/config/debian/12/packages-microsoft-prod.deb /tmp/packages-microsoft-prod.deb\n"
                "RUN dpkg -i /tmp/packages-microsoft-prod.deb \\\n"
                "    && apt-get update \\\n"
                "    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 unixodbc \\\n"
                "    && rm -rf /var/lib/apt/lists/* /tmp/packages-microsoft-prod.deb\n"
            )
            docker_lines = docker.splitlines(keepends=True)
            base_line = next(
                index
                for index, line in enumerate(docker_lines)
                if line.startswith("FROM ")
            )
            docker_lines.insert(base_line + 1, install)
            docker = "".join(docker_lines)
            plans.extend(
                [
                    (path, converted),
                    (config_path, config),
                    (requirements_path, requirements),
                    (docker_path, docker),
                    (path.with_name("omega_sql.py"), adapter),
                    (service / "sql" / "001_report_store.sql", migration),
                ]
            )
        for path, content in plans:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
    print(
        json.dumps(
            {
                "convertible": [
                    path.relative_to(args.root).as_posix() for path, _, _ in outcomes
                ],
                "refused": refused,
                "filesChanged": len(outcomes) * 6 if args.apply else 0,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
