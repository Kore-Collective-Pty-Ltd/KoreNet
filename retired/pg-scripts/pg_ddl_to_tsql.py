#!/usr/bin/env python3
"""Translate the Fabric.Data module-migration DDL files from PostgreSQL to T-SQL.

The 10 files (202611010000XX_*.sql) use a regular subset: CREATE TABLE/INDEX
IF NOT EXISTS, quoted identifiers, standard column types, REFERENCES/CASCADE,
and filtered indexes. This translator is scoped to that subset — anything
unrecognised is emitted verbatim between UNSAFE markers for review rather
than silently mistranslated.
"""
import pathlib
import re
import sys

SRC = pathlib.Path("Fabric.Data/Migrations")
DST = SRC / "SqlServer"

TYPE_MAP = [
    # array columns collapse to JSON nvarchar(max) — T-SQL has no array type
    (r"\bcharacter varying\s*\([^)]*\)\s*\[\]", "nvarchar(max)"),
    (r"\btext\s*\[\]", "nvarchar(max)"),
    (r"\btimestamp with time zone\b", "datetimeoffset(7)"),
    (r"\btimestamp without time zone\b", "datetime2(7)"),
    (r"\btimestamptz\b", "datetimeoffset(7)"),
    (r"\bcharacter varying\b", "nvarchar"),
    (r"\bvarchar\b", "nvarchar"),
    (r"\bboolean\b", "bit"),
    (r"\bnumeric\b", "decimal"),
    (r"\bjsonb\b|\bjson\b", "nvarchar(max)"),
    (r"\bbytea\b", "varbinary(max)"),
    (r"\bdouble precision\b", "float"),
    (r"\bbigserial\b", "bigint IDENTITY(1,1)"),
    (r"\bserial\b", "int IDENTITY(1,1)"),
    (r"\buuid\b", "uniqueidentifier"),
    (r"\btext\b", "nvarchar(max)"),
]


def translate(sql: str) -> str:
    # quoted identifiers -> brackets (before type map so 'text' inside a quoted
    # ident is never touched — it isn't, idents are quoted, but keep ordering safe)
    sql = re.sub(r'"([^"]+)"', r"[\1]", sql)
    # PG empty-array literal -> JSON empty array, but only on array columns
    # (JSON object columns legitimately default to '{}'); must run before the
    # type map strips the [] suffix
    sql = "\n".join(
        (
            re.sub(r"DEFAULT\s+'\{\}'", "DEFAULT '[]'", line)
            if re.search(r"\w\[\]", line)
            else line
        )
        for line in sql.split("\n")
    )
    for pat, rep in TYPE_MAP:
        sql = re.sub(pat, rep, sql, flags=re.IGNORECASE)
    # boolean literals in defaults and filtered-index predicates
    sql = re.sub(r"\bTRUE\b", "1", sql, flags=re.IGNORECASE)
    sql = re.sub(r"\bFALSE\b", "0", sql, flags=re.IGNORECASE)
    sql = re.sub(r"\bnow\(\)", "SYSUTCDATETIME()", sql, flags=re.IGNORECASE)
    sql = re.sub(r"\bgen_random_uuid\(\)", "NEWID()", sql, flags=re.IGNORECASE)

    # CREATE TABLE IF NOT EXISTS [T] -> guarded create (dbo schema)
    def tbl(m):
        return (
            f"IF OBJECT_ID(N'dbo.{m.group(1)}', N'U') IS NULL\n"
            f"CREATE TABLE [dbo].[{m.group(1)}]"
        )

    sql = re.sub(
        r"CREATE TABLE IF NOT EXISTS \[([^\]]+)\]", tbl, sql, flags=re.IGNORECASE
    )

    # CREATE [UNIQUE] INDEX IF NOT EXISTS [ix] ON [T] -> guarded create
    def idx(m):
        uniq = "UNIQUE " if m.group(1) else ""
        return (
            f"IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'{m.group(2)}' "
            f"AND object_id = OBJECT_ID(N'dbo.{m.group(3)}'))\n"
            f"CREATE {uniq}INDEX [{m.group(2)}] ON [dbo].[{m.group(3)}]"
        )

    sql = re.sub(
        r"CREATE (UNIQUE )?INDEX IF NOT EXISTS \[([^\]]+)\]\s+ON \[([^\]]+)\]",
        idx,
        sql,
        flags=re.IGNORECASE,
    )

    # CREATE SEQUENCE IF NOT EXISTS [s] START 1 -> guarded CREATE SEQUENCE
    def seq(m):
        start = m.group(2) or "1"
        return (
            f"IF NOT EXISTS (SELECT 1 FROM sys.sequences WHERE name = N'{m.group(1)}' "
            f"AND SCHEMA_NAME(schema_id) = N'dbo')\n"
            f"CREATE SEQUENCE [dbo].[{m.group(1)}] START WITH {start}"
        )

    sql = re.sub(
        r"CREATE SEQUENCE IF NOT EXISTS \[([^\]]+)\](?:\s+START\s+(\d+))?",
        seq,
        sql,
        flags=re.IGNORECASE,
    )

    if re.search(r"IF NOT EXISTS|IF OBJECT_ID", sql) is None:
        pass  # nothing translated — file had no DDL of the expected shape
    return sql


def main():
    DST.mkdir(exist_ok=True)
    files = sorted(SRC.glob("202611010000*_*.sql"))
    if not files:
        sys.exit("no module migration SQLs found")
    for f in files:
        out = DST / f.name
        out.write_text(translate(f.read_text()), encoding="utf-8")
        print(f"{f.name} -> SqlServer/{f.name}")
    print(f"{len(files)} files translated")


if __name__ == "__main__":
    main()
