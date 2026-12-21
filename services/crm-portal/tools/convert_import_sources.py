"""Offline, owner-scoped conversion of the CRM import SELECTs to static T-SQL.

Run once from the service directory before cutover. Requires sqlglot for authoring
only; the service never imports or invokes a SQL translator at runtime.
"""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
from pprint import pformat

import sqlglot
from sqlglot import exp
from sqlglot.errors import ErrorLevel

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    ("vaults", "KORENET_CRM_VAULTS_SQL_CONNECTION_STRING", "korenet.vaults"),
    (
        "payments",
        "KORENET_CRM_PAYMENTS_SQL_CONNECTION_STRING",
        "korenet_payments.cases",
    ),
    ("fabric", "KORENET_CRM_FABRIC_SQL_CONNECTION_STRING", "korenet_fabric"),
    ("blockscout", "KORENET_CRM_BLOCKSCOUT_SQL_CONNECTION_STRING", "blockscout"),
    ("registry", "KORENET_CRM_REGISTRY_SQL_CONNECTION_STRING", "postgres.genesis"),
)


def compile_select(query: str) -> str:
    trees = sqlglot.parse(query, read="postgres", error_level=ErrorLevel.RAISE)
    if len(trees) != 1 or not isinstance(trees[0], exp.Select):
        raise ValueError("The import-source owner supports SELECT statements only")
    tree = trees[0]
    if tree.find(exp.Parameter):
        raise ValueError("Handle value parameters explicitly before offline conversion")
    for table in tree.find_all(exp.Table):
        if not table.db:
            table.set("db", exp.to_identifier("dbo"))
    return tree.sql(dialect="tsql", unsupported_level=ErrorLevel.RAISE)


def main() -> None:
    path = ROOT / "app.py"
    original = path.read_text(encoding="utf-8")
    tree = ast.parse(original)
    owner = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "import_korenet_data"
    )
    importer = next(
        node
        for node in owner.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name == "_do_import"
    )
    source_tries = [
        node
        for node in importer.body
        if isinstance(node, ast.Try)
        and any(
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Attribute)
            and isinstance(call.func.value, ast.Name)
            and call.func.value.id == "asyncpg"
            and call.func.attr == "create_pool"
            for call in ast.walk(node)
        )
    ]
    if len(source_tries) != 5:
        raise ValueError(
            "Expected exactly five legacy import source pools; refuse a wider rewrite"
        )
    catalog = {}
    manifest = []
    names = []
    for (source, env_name, label), block in zip(SOURCES, source_tries):
        queries = {}
        for node in ast.walk(block):
            if not isinstance(node, ast.Assign) or not isinstance(
                node.value, ast.Await
            ):
                continue
            call = node.value.value
            if (
                not isinstance(call, ast.Call)
                or not isinstance(call.func, ast.Attribute)
                or not isinstance(call.func.value, ast.Name)
                or call.func.value.id != "c"
                or call.func.attr != "fetch"
            ):
                continue
            if (
                len(call.args) != 1
                or len(node.targets) != 1
                or not isinstance(node.targets[0], ast.Name)
            ):
                raise ValueError("Unsupported import source assignment")
            name = node.targets[0].id
            value = call.args[0]
            if isinstance(value, ast.IfExp):
                if name != "fabric_forced":
                    raise ValueError("Unsupported dynamic SELECT: " + name)
                variants = [
                    ast.literal_eval(value.body),
                    ast.literal_eval(value.orelse),
                ]
                queries[name] = {
                    "probe": "SELECT CASE WHEN EXISTS (SELECT 1 FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA='public' AND TABLE_NAME='vault_forced_credits' AND COLUMN_NAME='created_at') THEN CAST(1 AS bit) ELSE CAST(0 AS bit) END AS has_created_at",
                    "present": compile_select(variants[0]),
                    "absent": compile_select(variants[1]),
                }
            else:
                variants = [ast.literal_eval(value)]
                queries[name] = compile_select(variants[0])
            for variant in variants:
                parsed = sqlglot.parse_one(variant, read="postgres")
                tables = list(parsed.find_all(exp.Table))
                if len(tables) != 1:
                    raise ValueError(
                        "Schema expectations require one source table: " + name
                    )
                table = tables[0]
                manifest.append(
                    {
                        "source": source,
                        "query": name,
                        "schema": table.db or "dbo",
                        "table": table.name,
                        "columns": [
                            column.name for column in parsed.find_all(exp.Column)
                        ],
                        "sourceSqlSha256": hashlib.sha256(variant.encode()).hexdigest(),
                    }
                )
            names.append(name)
        catalog[source] = {"environment": env_name, "label": label, "queries": queries}
    content = (
        '"""Static SQL Server import SELECTs. Generated offline; review before cutover."""\n\nSOURCE_CATALOG = '
        + pformat(catalog, width=100, sort_dicts=False)
        + "\n"
    )
    ast.parse(content)
    (ROOT / "import_source_queries.py").write_text(content, encoding="utf-8")
    (ROOT / "import_source_schema.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    start = original.index(
        "        # \u2500\u2500 1. korenet.vaults",
        original.index("def import_korenet_data"),
    )
    end = original.index("        # \u2500\u2500 Write everything into CRM", start)
    replacement = (
        "        source_data, source_errors = await read_import_sources(correlation_id)\n        errors.extend(source_errors)\n"
        + "".join(f'        {name} = source_data["{name}"]\n' for name in names)
        + "\n"
    )
    updated = original[:start] + replacement + original[end:]
    ast.parse(updated)
    path.write_text(updated, encoding="utf-8", newline="")
    print(
        json.dumps(
            {
                "sourcePoolsConverted": len(catalog),
                "namedQueries": len(names),
                "schemaVariants": len(manifest),
            }
        )
    )


if __name__ == "__main__":
    main()
