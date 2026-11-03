"""Offline AST authoring for the main CRM SQL Server pool."""

from __future__ import annotations

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run."
)


import ast
import itertools
import json
import re
from pathlib import Path

from convert_pool_queries import METHODS, compile_sql

ROOT = Path(__file__).resolve().parents[1]
ARCHIVED_FUNCTIONS = {
    "_crm_pg_dsn_from_env",
    "_parse_pg_connect_kwargs",
    "_normalize_pg_dsn",
    "_split_sql_statements",
    "_stmt_fingerprint",
    "_ensure_tracking_table",
    "_record_migration",
    "_run_schema",
    "_run_schema_extensions",
    "_fabric_dsn",
}
ARCHIVED_CONSTANTS = {"SCHEMA_SQL", "NEW_SCHEMA_EXTENSIONS", "_MIGRATION_TRACKING_DDL"}


def fragment_value(node, scope):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        return scope[node.id]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return fragment_value(node.left, scope) + fragment_value(node.right, scope)
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "len"
    ):
        return len(fragment_value(node.args[0], scope))
    if isinstance(node, ast.JoinedStr):
        return "".join(
            (
                str(fragment_value(item.value, scope))
                if isinstance(item, ast.FormattedValue)
                else item.value
            )
            for item in node.values
        )
    raise ValueError("Expression outside finite fragment authoring grammar")


def marked_sql(source):
    sql, order, arrays = compile_sql(source)
    pieces = sql.split("?")
    if len(pieces) != len(order) + 1:
        raise ValueError("Ambiguous literal question mark")
    return (
        "".join(
            piece
            + (f"__crm_parameter_{order[index] + 1}__" if index < len(order) else "")
            for index, piece in enumerate(pieces)
        ),
        arrays,
    )


def flatten(node, assignments):
    if isinstance(node, ast.Name) and node.id in assignments:
        return flatten(assignments[node.id], {})
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.JoinedStr):
        return [
            item.value if isinstance(item, ast.Constant) else item.value
            for item in node.values
        ]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return flatten(node.left, assignments) + flatten(node.right, assignments)
    return [node]


def candidate_strings(owner):
    identifiers = set()
    for node in ast.walk(owner):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", node.value)
        ):
            identifiers.add(node.value)
    result = set()
    for node in ast.walk(owner):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if len(node.value) < 600:
                result.add(node.value)
        elif isinstance(node, ast.JoinedStr):
            formatted = [
                item for item in node.values if isinstance(item, ast.FormattedValue)
            ]
            names = set().union(
                *(
                    set(n.id for n in ast.walk(item.value) if isinstance(n, ast.Name))
                    for item in formatted
                )
            )
            if not names.issubset({"i", "k", "field", "col", "params", "vals"}):
                continue
            fields = identifiers if names.intersection({"k", "field", "col"}) else {""}
            # enumerate()-driven f"{k}=${i+1}" SET clauses bind $1 at i=0.
            for index, field in itertools.product(range(0, 65), fields):
                scope = {
                    "i": index,
                    "k": field,
                    "field": field,
                    "col": field,
                    "params": [None] * index,
                    "vals": [None] * index,
                }
                try:
                    value = fragment_value(node, scope)
                except (KeyError, TypeError, ValueError):
                    continue
                if len(value) < 600 and not re.search(r"\$0(?!\d)", value):
                    result.add(value)
    return result, identifiers


def compile_fragments(owner, mode, allowed_columns):
    candidates, identifiers = candidate_strings(owner)
    fragments = {}
    for candidate in candidates:
        value = candidate.strip().rstrip(",")
        if not value or not re.search(
            r"\$\d+|=|\b(?:IS|IN|LIKE|ILIKE|NOW)\b", value, re.I
        ):
            continue
        if re.search(
            r"\b(?:SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|DROP)\b|;", value, re.I
        ):
            continue
        try:
            parsed = __import__("sqlglot").parse_one(
                ("SELECT 1 WHERE " if mode == "where" else "UPDATE __crm_fragment SET ")
                + value,
                read="postgres",
            )
            if any(
                column.name not in allowed_columns
                and not column.name.startswith("__crm_")
                for column in parsed.find_all(__import__("sqlglot").exp.Column)
            ):
                continue
            if mode == "where":
                sql, arrays = marked_sql("SELECT 1 FROM __crm_fragment WHERE " + value)
                rendered = sql.split(" WHERE ", 1)[1]
            else:
                sql, arrays = marked_sql("UPDATE __crm_fragment SET " + value)
                rendered = sql.split(" SET ", 1)[1]
            if candidate.rstrip().endswith(","):
                rendered += ","
            fragments[candidate] = {"sql": rendered, "arrays": arrays}
        except Exception:
            continue
    return fragments, identifiers


def make_plan(query, owner, assignments):
    parts = flatten(query, assignments)
    contract = json.loads((ROOT / "main_schema_contract.json").read_text())
    fixed_text = " ".join(part for part in parts if isinstance(part, str))
    table_names = set(re.findall(r"\bcrm_[a-z_]+\b", fixed_text)) & contract.keys()
    allowed_columns = (
        set().union(*(set(contract[table]) for table in table_names))
        if table_names
        else set().union(*(set(columns) for columns in contract.values()))
    )
    holes = [part for part in parts if not isinstance(part, str)]
    skeleton = ""
    modes = []
    for part in parts:
        if isinstance(part, str):
            skeleton += part
            continue
        index = len(modes)
        text = ast.unparse(part)
        if skeleton.endswith("$"):
            skeleton += str(9000 + index)
            modes.append({"kind": "ordinal"})
        elif text == "where":
            skeleton += f"__crm_hole_{index} = 1"
            fragments, _ = compile_fragments(owner, "where", allowed_columns)
            modes.append({"kind": "where", "fragments": fragments})
        elif text == "legacy_payment_filter":
            skeleton += f" OR __crm_hole_{index} = 1"
            fragments = {}
            for node in ast.walk(assignments[text]):
                if (
                    not isinstance(node, ast.Constant)
                    or not isinstance(node.value, str)
                    or not node.value
                ):
                    continue
                sql, arrays = marked_sql(
                    "SELECT 1 WHERE " + node.value.strip().removeprefix("OR ")
                )
                fragments[node.value] = {
                    "sql": " OR " + sql.split(" WHERE ", 1)[1],
                    "arrays": arrays,
                }
            modes.append({"kind": "optional", "fragments": fragments})
        elif any(
            word in text
            for word in (
                "sets",
                "set_clauses",
                "fields",
                "updates",
                "resolved_set",
                "closed_set",
                "reopen_clear",
            )
        ):
            skeleton += (
                f"__crm_hole_{index} = 1,"
                if text in {"resolved_set", "closed_set", "reopen_clear"}
                else f"__crm_hole_{index} = 1"
            )
            fragments, _ = compile_fragments(owner, "set", allowed_columns)
            if text in {"resolved_set", "closed_set", "reopen_clear"}:
                declared = {
                    node.value
                    for node in ast.walk(assignments[text])
                    if isinstance(node, ast.Constant) and isinstance(node.value, str)
                }
                fragments = {
                    key: value for key, value in fragments.items() if key in declared
                }
            modes.append({"kind": "set", "fragments": fragments})
        elif text in {"table", "key", "col"} or "join(cols)" in text:
            _, identifiers = candidate_strings(owner)
            allowed = (
                sorted(value for value in identifiers if value in contract)
                if text == "table"
                else sorted(identifiers & allowed_columns)
            )
            skeleton += ("crm." if text == "table" else "") + f"__crm_hole_{index}"
            modes.append(
                {
                    "kind": "columns" if "join(cols)" in text else "identifier",
                    "allowed": allowed,
                }
            )
        else:
            raise ValueError("Unsupported dynamic expression: " + text)
    sql, arrays = marked_sql(skeleton)
    for index, mode in enumerate(modes):
        if mode["kind"] == "optional":
            sql = sql.replace(f" OR __crm_hole_{index} = 1", f" __crm_hole_{index}__")
        elif mode["kind"] in {"where", "set"}:
            suffix = (
                ","
                if ast.unparse(holes[index])
                in {"resolved_set", "closed_set", "reopen_clear"}
                else ""
            )
            sql = sql.replace(
                f"__crm_hole_{index} = 1{suffix}", f"__crm_hole_{index}__"
            )
        else:
            sql = sql.replace(f"__crm_hole_{index}", f"__crm_hole_{index}__")
        if mode["kind"] == "ordinal":
            sql = sql.replace(
                f"__crm_parameter_{9000 + index}__", f"__crm_ordinal_{index}__"
            )
    plan = {"sql": sql, "arrays": arrays, "holes": modes}
    selectors = [
        index
        for index, mode in enumerate(modes)
        if mode["kind"] in {"identifier", "columns"}
    ]
    if selectors:
        pairs = []
        for name in ("ALLOWED", "table_map"):
            if name not in assignments:
                continue
            try:
                mapping = ast.literal_eval(assignments[name])
            except (ValueError, TypeError):
                continue
            for value in mapping.values():
                if isinstance(value, str):
                    value = (value,)
                if not isinstance(value, tuple) or value[0] not in contract:
                    continue
                table = value[0]
                if len(value) > 1:
                    columns = value[1] if isinstance(value[1], list) else [value[1]]
                    if any(column not in contract[table] for column in columns):
                        continue
                    entries = (
                        [",".join(columns), table]
                        if modes[selectors[0]]["kind"] == "columns"
                        else [table, columns[0]]
                    )
                else:
                    entries = [table]
                pairs.append(entries)
        if pairs:
            plan["identifierSets"] = {"slots": selectors, "allowed": pairs}
    return plan, holes


def main():
    path = ROOT / "app.py"
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    parents = {
        child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)
    }
    offsets = [0]
    for line in source.splitlines(keepends=True):
        offsets.append(offsets[-1] + len(line))
    replacements = []
    archive = []
    removed = set()
    constants = {}

    def replace(node, text, whole=False):
        start = offsets[node.lineno - 1] + (0 if whole else node.col_offset)
        end = (
            offsets[node.end_lineno]
            if whole
            else offsets[node.end_lineno - 1] + node.end_col_offset
        )
        replacements.append((start, end, text))

    for node in tree.body:
        names = (
            [target.id for target in node.targets if isinstance(target, ast.Name)]
            if isinstance(node, ast.Assign)
            else []
        )
        name = getattr(node, "name", "")
        if names and isinstance(node.value, ast.Constant):
            constants.update({key: node.value.value for key in names})
        if name in ARCHIVED_FUNCTIONS or any(
            key in ARCHIVED_CONSTANTS or key.startswith(("SEED_", "PATCH_PAYROLL_"))
            for key in names
        ):
            archive.append(ast.get_source_segment(source, node))
            removed.update(ast.walk(node))
            replace(node, "", whole=True)
        elif names and names[0] == "CRM_DSN":
            replace(node, "", whole=True)
        elif names and names[0] == "KORENET_DSN":
            replace(node, "", whole=True)
        elif (
            isinstance(node, ast.If)
            and isinstance(node.test, ast.Name)
            and node.test.id in {"CRM_DSN", "KORENET_DSN"}
        ):
            replace(node, "", whole=True)
        elif name == "_init_pool":
            replace(
                node,
                "async def _init_pool() -> SqlServerPool:\n    pool = SqlServerPool(connection_string(), naive_datetime_utc=True)\n    try:\n        await require_main_schema(pool)\n    except BaseException:\n        await pool.close()\n        raise\n    return pool\n",
                whole=True,
            )
            removed.update(ast.walk(node))
        elif name == "_ensure_pnr_go_live_table":
            replace(
                node,
                'async def _ensure_pnr_go_live_table(conn) -> None:\n    await conn.fetchval("SELECT TOP (0) id FROM crm.crm_pnr_go_live_anchor")\n',
                whole=True,
            )
            removed.update(ast.walk(node))

    plans = {}
    report = {"ported": [], "refused": [], "archived": []}
    for call in sorted(
        (node for node in ast.walk(tree) if isinstance(node, ast.Call)),
        key=lambda node: node.lineno,
    ):
        if (
            not isinstance(call.func, ast.Attribute)
            or call.func.attr not in METHODS
            or not call.args
            or not isinstance(call.func.value, ast.Name)
            or call.func.value.id != "conn"
        ):
            continue
        lineage = []
        parent = call
        while parent in parents:
            parent = parents[parent]
            if isinstance(parent, (ast.FunctionDef, ast.AsyncFunctionDef)):
                lineage.append(parent)
        owner = lineage[-1] if lineage else tree
        owner_name = getattr(owner, "name", "module")
        evidence = {
            "line": call.lineno,
            "owner": owner_name,
            "method": call.func.attr,
            "source": ast.get_source_segment(source, call.args[0]),
        }
        if call in removed:
            report["archived"].append(evidence)
            continue
        assignments = {
            node.targets[0].id: node.value
            for node in ast.walk(owner)
            if isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
        }
        query = call.args[0]
        if (
            isinstance(query, ast.Name)
            and query.id in constants
            and isinstance(constants[query.id], str)
        ):
            query = ast.Constant(constants[query.id])
        key = f"CRM_{call.lineno}"
        try:
            if isinstance(query, ast.Constant) and isinstance(query.value, str):
                sql, arrays = marked_sql(query.value)
                plan, holes = {"sql": sql, "arrays": arrays, "holes": []}, []
            else:
                plan, holes = make_plan(query, owner, assignments)
            plans[key] = plan
            arguments = ", ".join(
                ast.get_source_segment(source, arg) for arg in call.args[1:]
            )
            hole_text = ", ".join(ast.unparse(hole) for hole in holes)
            replacement = f'{ast.unparse(call.func)}(*main_query({key!r}, ({hole_text}{"," if holes else ""}), ({arguments}{"," if arguments else ""})))'
            if call.func.attr == "executemany":
                raise ValueError("executemany requires explicit batch contract")
            replace(call, replacement)
            report["ported"].append({**evidence, "plan": key})
        except Exception as exc:
            report["refused"].append({**evidence, "reason": str(exc)})
            arguments = ", ".join(
                ast.get_source_segment(source, arg) for arg in call.args[1:]
            )
            replace(
                call,
                f'refuse_main_query({key!r}, ({arguments}{"," if arguments else ""}))',
            )

    for start, end, text in sorted(replacements, reverse=True):
        source = source[:start] + text + source[end:]
    source = source.replace("import asyncpg\n", "").replace(
        "asyncpg.Pool", "SqlServerPool"
    )
    source = source.replace("            _run_schema_extensions()\n", "")
    source = source.replace(
        "asyncio.wait_for(_run_schema(_pool), timeout=120)",
        "asyncio.wait_for(require_main_schema(_pool), timeout=120)",
    )
    source = source.replace(
        "await _run_schema(_pool)",
        'raise RuntimeError("CRM schema migration is operator-applied; startup and retry never mutate schema")',
    )
    source = source.replace(
        'await asyncio.wait_for(\n            _record_migration(_pool, "rerun", 0, "-- rerun trigger", "ok"), timeout=5\n        )',
        "",
    )
    source = source.replace(
        "from sqlserver_store import Pool as SqlServerPool, bind_values, connection_string",
        "from sqlserver_store import Pool as SqlServerPool, bind_values, connection_string\nfrom main_pool_queries import main_query, refuse_main_query\nfrom main_schema import require_main_schema",
    )
    source = source.replace(
        '    if not os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip():\n        return None',
        '    if not os.environ.get("KORENET_CRM_IDENTIFIER_SQL_ENABLED", "").strip():\n        return None',
    )
    source = (
        source.replace("PostgreSQL", "SQL Server")
        .replace("via asyncpg", "via ODBC")
        .replace("asyncpg Record", "SQL Server row")
    )
    ast.parse(source)
    (ROOT / "archive").mkdir(exist_ok=True)
    (ROOT / "archive" / "postgres_startup_reference.txt").write_text(
        "\n\n".join(archive) + "\n", encoding="utf-8"
    )
    (ROOT / "main_pool_catalog.json").write_text(
        json.dumps(plans, indent=2) + "\n", encoding="utf-8"
    )
    (ROOT / "main_pool_port_report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    path.write_text(source, encoding="utf-8", newline="")
    print(json.dumps({key: len(value) for key, value in report.items()}))


if __name__ == "__main__":
    main()
