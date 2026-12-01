"""Offline authoring of CRM SQL Server statements and positional bind maps."""

from __future__ import annotations

import ast
import hashlib
import json
import re
from pathlib import Path

import sqlglot
from sqlglot import exp
from sqlglot.errors import ErrorLevel

ROOT = Path(__file__).resolve().parents[1]
METHODS = {"fetch", "fetchrow", "fetchval", "execute", "executemany"}


def compile_sql(
    source: str, *, qualify_tables=True
) -> tuple[str, tuple[int, ...], tuple[int, ...]]:
    # PostgreSQL never binds $N inside a quoted literal (e.g. 'Initial $5,000,000 ...').
    marked = re.sub(
        r"'(?:[^']|'')*'|\$(\d+)",
        lambda match: (
            f"__crm_bind_{match.group(1)}" if match.group(1) else match.group(0)
        ),
        source,
    )
    trees = sqlglot.parse(marked, read="postgres", error_level=ErrorLevel.RAISE)
    if len(trees) != 1 or trees[0] is None:
        raise ValueError("Exactly one SQL statement is required")
    tree = trees[0]
    count_insert = False
    if isinstance(tree, exp.Select) and tree.args.get("with_"):
        ctes = tree.args["with_"].expressions
        if (
            len(ctes) == 1
            and isinstance(ctes[0].this, exp.Insert)
            and len(tree.expressions) == 1
            and isinstance(tree.expressions[0], exp.Cast)
            and isinstance(tree.expressions[0].this, exp.Count)
        ):
            tree = ctes[0].this.copy()
            tree.set("returning", None)
            count_insert = True
    for comparison in list(tree.find_all(exp.NullSafeNEQ)):
        left, right = comparison.this, comparison.expression
        comparison.replace(
            exp.paren(
                exp.or_(
                    exp.NEQ(this=left.copy(), expression=right.copy()),
                    exp.and_(
                        exp.Is(this=left.copy(), expression=exp.Null()),
                        exp.Not(this=exp.Is(this=right.copy(), expression=exp.Null())),
                    ),
                    exp.and_(
                        exp.Not(this=exp.Is(this=left.copy(), expression=exp.Null())),
                        exp.Is(this=right.copy(), expression=exp.Null()),
                    ),
                )
            )
        )
    for lateral in tree.find_all(exp.Lateral):
        lateral.set("cross_apply", False)
        if isinstance(lateral.parent, exp.Join):
            lateral.parent.set("side", None)
            lateral.parent.set("on", None)
    schema_path = ROOT / "main_schema_contract.json"
    schema = json.loads(schema_path.read_text()) if schema_path.exists() else {}
    bit_columns = {
        name
        for columns in schema.values()
        for name, details in columns.items()
        if details["sqlType"] == "BIT"
    }
    for column in list(tree.find_all(exp.Column)):
        if column.name in bit_columns and isinstance(
            column.parent, (exp.Where, exp.And, exp.Or, exp.Not)
        ):
            column.replace(exp.EQ(this=column.copy(), expression=exp.Literal.number(1)))
    for coalesce in list(tree.find_all(exp.Coalesce)):
        if (
            isinstance(coalesce.this, exp.Column)
            and coalesce.this.name in bit_columns
            and isinstance(coalesce.parent, (exp.And, exp.Or, exp.Not))
        ):
            coalesce.replace(
                exp.EQ(this=coalesce.copy(), expression=exp.Literal.number(1))
            )
    for select in tree.find_all(exp.Select):
        for projection in select.expressions:
            value = projection.this if isinstance(projection, exp.Alias) else projection
            unwrapped = value.this if isinstance(value, exp.Paren) else value
            if isinstance(unwrapped, (exp.Or, exp.And, exp.EQ, exp.Exists)):
                value.replace(
                    exp.Case(
                        ifs=[exp.If(this=unwrapped.copy(), true=exp.Literal.number(1))],
                        default=exp.Literal.number(0),
                    )
                )
        group = select.args.get("group")
        if group:
            for projection in select.expressions:
                if isinstance(projection, exp.Column) and isinstance(
                    projection.this, exp.Star
                ):
                    table = next(
                        (
                            table
                            for table in select.find_all(exp.Table)
                            if table.alias_or_name == projection.table
                        ),
                        None,
                    )
                    if table and table.name in schema:
                        group.set(
                            "expressions",
                            group.expressions
                            + [
                                exp.column(name, table=projection.table)
                                for name in schema[table.name]
                                if not any(
                                    isinstance(value, exp.Column)
                                    and value.name == name
                                    and value.table == projection.table
                                    for value in group.expressions
                                )
                            ],
                        )
    if not isinstance(tree, (exp.Select, exp.Insert, exp.Update, exp.Delete)):
        raise ValueError("DDL belongs in the versioned migration, not runtime queries")
    for addition in list(tree.find_all(exp.Add)):
        duration = addition.expression
        if (
            isinstance(addition.this, exp.CurrentTimestamp)
            and isinstance(duration, exp.Cast)
            and duration.to.is_type(exp.DataType.Type.INTERVAL)
        ):
            value = duration.this
            while isinstance(value, exp.Paren):
                value = value.this
            if (
                not isinstance(value, exp.DPipe)
                or not isinstance(value.expression, exp.Literal)
                or value.expression.this != " hours"
            ):
                raise ValueError(
                    "Only explicitly authored bound-hour intervals are supported"
                )
            addition.replace(
                exp.Anonymous(
                    this="DATEADD",
                    expressions=[
                        exp.Var(this="hour"),
                        value.this.copy(),
                        exp.Anonymous(this="SYSUTCDATETIME"),
                    ],
                )
            )
    for escaped in list(tree.find_all(exp.ByteString)):
        escaped.replace(exp.Literal.string(escaped.this))
    for select in tree.find_all(exp.Select):
        locks = select.args.get("locks")
        if locks:
            select.set("locks", None)
            for table in select.find_all(exp.Table):
                table.set(
                    "hints",
                    [
                        exp.WithTableHint(
                            expressions=[
                                exp.Var(this="UPDLOCK"),
                                exp.Var(this="HOLDLOCK"),
                            ]
                        )
                    ],
                )
        if not select.expressions:
            select.set("expressions", [exp.Literal.number(1)])
    for exists in list(tree.find_all(exp.Exists)):
        if isinstance(exists.parent, exp.Select):
            exists.replace(
                exp.Case(
                    ifs=[exp.If(this=exists.copy(), true=exp.Literal.number(1))],
                    default=exp.Literal.number(0),
                )
            )
    returning = tree.args.get("returning")
    if returning and not tree.args.get("conflict"):
        prefix = "deleted" if isinstance(tree, exp.Delete) else "inserted"
        for value in returning.expressions:
            if isinstance(value, exp.Star):
                value.replace(
                    exp.Column(this=exp.Star(), table=exp.to_identifier(prefix))
                )
            elif isinstance(value, exp.Column):
                value.set("table", exp.to_identifier(prefix))
    for insensitive in list(tree.find_all(exp.ILike)):
        insensitive.replace(
            exp.Like(
                this=exp.Lower(this=insensitive.this.copy()),
                expression=exp.Lower(this=insensitive.expression.copy()),
            )
        )
    for boolean in list(tree.find_all(exp.Boolean)):
        if isinstance(boolean.parent, (exp.Where, exp.Join)):
            boolean.replace(
                exp.EQ(
                    this=exp.Literal.number(1),
                    expression=exp.Literal.number(1 if boolean.this else 0),
                )
            )
        else:
            boolean.replace(exp.Literal.number(1 if boolean.this else 0))
    for negative in list(tree.find_all(exp.Not)):
        if (
            isinstance(negative.parent, exp.Tuple)
            and isinstance(negative.this, exp.Column)
            and negative.this.name.startswith("__crm_bind_")
        ):
            negative.replace(
                exp.Case(
                    ifs=[
                        exp.If(
                            this=exp.EQ(
                                this=negative.this.copy(),
                                expression=exp.Literal.number(0),
                            ),
                            true=exp.Literal.number(1),
                        )
                    ],
                    default=exp.Literal.number(0),
                )
            )
    for zoned in list(tree.find_all(exp.AtTimeZone)):
        if (
            isinstance(zoned.this, exp.CurrentTimestamp)
            and isinstance(zoned.args.get("zone"), exp.Literal)
            and zoned.args["zone"].this.lower() == "utc"
        ):
            zoned.replace(exp.Anonymous(this="SYSUTCDATETIME"))
    for now in list(tree.find_all(exp.CurrentTimestamp)):
        now.replace(exp.Anonymous(this="SYSUTCDATETIME"))
    arrays = set()
    for comparison in list(tree.find_all(exp.EQ)):
        right = comparison.expression
        if isinstance(right, exp.Any):
            value = right.this
            while isinstance(value, (exp.Paren, exp.Cast)):
                value = value.this
            if not isinstance(value, exp.Column) or not value.name.startswith(
                "__crm_bind_"
            ):
                raise ValueError("Only bound array membership is supported")
            arrays.add(int(value.name.removeprefix("__crm_bind_")) - 1)
            membership = sqlglot.parse_one(
                f"EXISTS (SELECT 1 FROM OPENJSON({value.name}) AS crm_array WHERE crm_array.[value] = {comparison.this.sql(dialect='tsql')})",
                read="tsql",
            )
            comparison.replace(membership)
    for table in tree.find_all(exp.Table):
        if table.db:
            table.set("db", exp.to_identifier(table.db, quoted=True))
        if (
            qualify_tables
            and not table.db
            and isinstance(table.this, exp.Identifier)
            and not table.name.startswith("__crm_")
        ):
            table.set("db", exp.to_identifier("dbo"))
    for cast in tree.find_all(exp.Cast):
        if cast.to.is_type(exp.DataType.Type.TEXT):
            cast.set("to", exp.DataType.build("NVARCHAR(MAX)", dialect="tsql"))
        elif cast.to.is_type(exp.DataType.Type.JSON, exp.DataType.Type.JSONB):
            cast.set("to", exp.DataType.build("NVARCHAR(MAX)", dialect="tsql"))
    conflict = tree.args.get("conflict") if isinstance(tree, exp.Insert) else None
    if conflict and isinstance(tree.expression, exp.Select):
        if conflict.expressions or tree.args.get("returning"):
            raise ValueError(
                "INSERT SELECT upsert with updates/output requires an explicit contract"
            )
        target = tree.this
        if not isinstance(target, exp.Schema):
            raise ValueError("INSERT SELECT requires explicit destination columns")
        selection = tree.expression
        source_values = dict(
            zip((column.name for column in target.expressions), selection.expressions)
        )
        keys = conflict.args.get("conflict_keys") or []
        conditions = []
        for key in keys:
            key = key.this if isinstance(key, exp.Ordered) else key
            if (
                not isinstance(key, (exp.Identifier, exp.Column))
                or key.name not in source_values
            ):
                raise ValueError(
                    "INSERT SELECT conflict keys must name selected columns"
                )
            conditions.append(
                exp.EQ(
                    this=exp.column(key.name, table="crm_existing"),
                    expression=source_values[key.name].copy(),
                )
            )
        if not conditions:
            raise ValueError("INSERT SELECT requires conflict keys")
        existing = target.this.copy()
        existing.set("alias", exp.TableAlias(this=exp.to_identifier("crm_existing")))
        existing.set(
            "hints",
            [
                exp.WithTableHint(
                    expressions=[exp.Var(this="UPDLOCK"), exp.Var(this="HOLDLOCK")]
                )
            ],
        )
        subquery = exp.select("1").from_(existing).where(exp.and_(*conditions))
        selection.where(
            exp.Not(this=exp.Exists(this=subquery)), append=True, copy=False
        )
        tree.set("conflict", None)
        conflict = None
    if conflict:
        target = tree.this
        if not isinstance(target, exp.Schema) or not isinstance(
            tree.expression, exp.Values
        ):
            raise ValueError("Upsert SELECT requires explicit authored T-SQL")
        columns = target.expressions
        rows = tree.expression.expressions
        if len(rows) != 1:
            raise ValueError("Only one-row upserts are supported")
        keys = conflict.args.get("conflict_keys") or []
        keys = [key.this if isinstance(key, exp.Ordered) else key for key in keys]
        if not keys:
            raise ValueError("Upsert requires explicit conflict keys")
        target_sql = target.this.sql(dialect="tsql")
        column_sql = [column.sql(dialect="tsql") for column in columns]
        values = [
            value.sql(dialect="tsql", unsupported_level=ErrorLevel.RAISE)
            for value in rows[0].expressions
        ]

        def qualified_key(key, alias):
            value = key.copy()
            if isinstance(value, exp.Identifier):
                return alias + "." + value.sql(dialect="tsql")
            for column in value.find_all(exp.Column):
                column.set("table", exp.to_identifier(alias))
            return value.sql(dialect="tsql")

        matches = " AND ".join(
            f"{qualified_key(key, 'crm_target')} = {qualified_key(key, 'crm_source')}"
            for key in keys
        )
        assignments = []
        for assignment in conflict.expressions:
            rewritten = assignment.copy()
            for column in rewritten.find_all(exp.Column):
                if column.table.lower() == "excluded":
                    column.set("table", exp.to_identifier("crm_source"))
                elif column.table:
                    column.set("table", exp.to_identifier("crm_target"))
                elif column is not rewritten.this and not column.name.startswith(
                    "__crm_bind_"
                ):
                    column.set("table", exp.to_identifier("crm_target"))
            assignments.append(
                rewritten.sql(dialect="tsql", unsupported_level=ErrorLevel.RAISE)
            )
        update = (
            " WHEN MATCHED THEN UPDATE SET " + ", ".join(assignments)
            if assignments
            else ""
        )
        returning = tree.args.get("returning")
        output = ""
        if returning:
            output = " OUTPUT " + ", ".join(
                (
                    "inserted.*"
                    if isinstance(value, exp.Star)
                    else "inserted." + value.sql(dialect="tsql")
                )
                for value in returning.expressions
            )
        sql = (
            f"MERGE {target_sql} WITH (HOLDLOCK) AS crm_target USING (VALUES ({', '.join(values)})) AS crm_source ({', '.join(column_sql)}) ON {matches}"
            + update
            + f" WHEN NOT MATCHED THEN INSERT ({', '.join(column_sql)}) VALUES ({', '.join('crm_source.' + column for column in column_sql)})"
            + output
            + ";"
        )
    else:
        sql = tree.sql(dialect="tsql", unsupported_level=ErrorLevel.RAISE)
        if isinstance(tree, exp.Delete) and " OUTPUT " in sql:
            output, target = sql.split(" FROM ", 1)
            projection = output.removeprefix("DELETE OUTPUT ")
            table, separator, condition = target.partition(" WHERE ")
            sql = f"DELETE FROM {table} OUTPUT {projection}" + (
                separator + condition if separator else ""
            )
        if isinstance(tree, exp.Update) and tree.this.alias:
            target = tree.this.sql(dialect="tsql")
            sql = sql.replace("UPDATE " + target, "UPDATE " + tree.this.alias, 1)
            before, separator, condition = sql.partition(" WHERE ")
            sql = before + " FROM " + target + separator + condition
    if re.search(
        r"\b(NOW|UNNEST|JSONB_BUILD_OBJECT|JSONB_AGG|TO_CHAR|ARRAY_AGG)\s*\(|\bILIKE\b|::|\bON CONFLICT\b",
        sql,
        re.I,
    ):
        raise ValueError("Unsupported PostgreSQL function/operator remains")
    order = []

    def bind(match):
        order.append(int(match.group(1)) - 1)
        return "?"

    sql = re.sub(r"\b__crm_bind_(\d+)\b", bind, sql)
    # Keep literal text exact while never emitting "$<digit>", which the runtime
    # adapter rejects as PostgreSQL parameter syntax.
    sql = re.sub(
        r"'(?:[^']|'')*'",
        lambda match: re.sub(r"\$(?=\d)", "$' + '", match.group(0)),
        sql,
    )
    if count_insert:
        sql += "; SELECT @@ROWCOUNT AS inserted_count;"
    if not isinstance(tree, exp.Delete):
        sqlglot.parse(sql, read="tsql", error_level=ErrorLevel.RAISE)
    return sql, tuple(order), tuple(sorted(arrays))


def inspect_app() -> dict:
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    result = {"converted": [], "refused": [], "dynamic": []}
    parents = {
        child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)
    }
    for call in ast.walk(tree):
        if (
            not isinstance(call, ast.Call)
            or not isinstance(call.func, ast.Attribute)
            or call.func.attr not in METHODS
            or not call.args
        ):
            continue
        query = call.args[0]
        owner = call
        while owner in parents and not isinstance(
            owner, (ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            owner = parents[owner]
        context = {
            "owner": getattr(owner, "name", "module"),
            "receiver": ast.unparse(call.func.value),
        }
        if not isinstance(query, ast.Constant) or not isinstance(query.value, str):
            result["dynamic"].append(
                {**context, "line": call.lineno, "query": ast.unparse(query)}
            )
            continue
        try:
            sql, order, arrays = compile_sql(query.value)
            result["converted"].append(
                {
                    **context,
                    "line": call.lineno,
                    "sql": sql,
                    "bindOrder": order,
                    "jsonArrayArguments": arrays,
                    "sourceSha256": hashlib.sha256(query.value.encode()).hexdigest(),
                }
            )
        except Exception as exc:
            result["refused"].append(
                {**context, "line": call.lineno, "reason": str(exc), "sql": query.value}
            )
    return result


def apply_secondary_pools():
    path = ROOT / "app.py"
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    replacements = []
    catalog = {}
    owners = {
        "_sync_payroll_card_loads_to_fabric": "fab",
        "_reconcile_crypto_transactions_from_fabric": "fabric_conn",
    }
    expected = {
        "_sync_payroll_card_loads_to_fabric": 2,
        "_reconcile_crypto_transactions_from_fabric": 1,
    }
    for owner_name, connection in owners.items():
        owner = next(
            node
            for node in tree.body
            if isinstance(node, ast.AsyncFunctionDef) and node.name == owner_name
        )
        calls = [
            node
            for node in ast.walk(owner)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == connection
            and node.func.attr in METHODS
        ]
        if len(calls) != expected[owner_name]:
            raise ValueError("Unexpected secondary pool query count")
        for index, call in enumerate(sorted(calls, key=lambda value: value.lineno)):
            sql, order, arrays = compile_sql(
                ast.literal_eval(call.args[0]), qualify_tables=False
            )
            name = (
                ("PAYROLL_CARD_RECORD_SQL", "PAYROLL_LINKED_ACCOUNT_SQL")[index]
                if connection == "fab"
                else "CRYPTO_OUTCOME_SQL"
            )
            catalog[name] = sql
            args = ", ".join(
                ast.get_source_segment(source, value) for value in call.args[1:]
            )
            replacement = f"{ast.unparse(call.func)}({name}, *bind_values(({args},), {order!r}, {arrays!r}))"
            start = offsets[call.lineno - 1] + call.col_offset
            end = offsets[call.end_lineno - 1] + call.end_col_offset
            replacements.append((start, end, replacement))
    for start, end, replacement in sorted(replacements, reverse=True):
        source = source[:start] + replacement + source[end:]
    owner_start = source.index("async def _sync_payroll_card_loads_to_fabric(")
    first = source.index("                    await fab.execute(", owner_start)
    last = source.index("                    synced.append(", first)
    block = source[first:last]
    source = (
        source[:first]
        + "                    async with fab.transaction():\n"
        + "".join(
            "    " + line if line.strip() else line
            for line in block.splitlines(keepends=True)
        )
        + source[last:]
    )
    ast.parse(source)
    (ROOT / "pool_path_queries.py").write_text(
        '"""Authored SQL Server secondary-pool statements; generated offline."""\n\n'
        + "\n\n".join(name + " = " + repr(sql) for name, sql in catalog.items())
        + "\n",
        encoding="utf-8",
    )
    path.write_text(source, encoding="utf-8", newline="")


if __name__ == "__main__":
    import sys

    if "--apply-secondary" in sys.argv:
        apply_secondary_pools()
    result = inspect_app()
    (ROOT / "pool_query_conversion_report.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({key: len(value) for key, value in result.items()}))
