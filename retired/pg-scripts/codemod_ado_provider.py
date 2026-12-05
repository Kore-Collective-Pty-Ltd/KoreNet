#!/usr/bin/env python3
"""Codemod 2: port direct ADO.NET Npgsql call sites to the provider-neutral
KoreDb shim (KoreNet.Common.Persistence).

Transforms:
  new NpgsqlConnection(EXPR)        -> KoreDb.CreateResolved(EXPR)
  new NpgsqlCommand(SQL, conn[,tx]) -> conn.Command(KoreDb.Sql(SQL, null, "SRCDB")[, tx])
  X.Parameters.AddWithValue(a, b)   -> X.AddParam(a, b)
  cmd.CommandText = EXPR            -> cmd.CommandText = KoreDb.Sql(EXPR, null, "SRCDB")
  NpgsqlTransaction                 -> DbTransaction
  NpgsqlException                   -> DbException
  adds using System.Data.Common / KoreNet.Common.Persistence

SRCDB is inferred from `Database=<name>` literals in the file; ambiguous or
missing -> "null" emitted and file flagged in the report for manual review.

Manual-review flags: NpgsqlDataSource, NpgsqlParameter, NpgsqlConnectionStringBuilder,
conn.Open() sync opens on non-async sites are left as-is (DbConnection.Open exists).
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError(
    "RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run."
)
import csv
import re
import sys
from pathlib import Path

ROOT = Path(r"C:\Code\KoreNetFinal\KoreNet")
EXCLUDE_DIRS = {
    "bin",
    "obj",
    ".git",
    ".tmp-buildctx",
    ".buildctx-executor",
    ".buildctx",
    "korenet-fresh",
    ".acr",
    "node_modules",
    ".vs",
    "KoreEcoSystem",
}  # vendored sub-repos — separate lifecycle
SKIP_FILES = {"KoreDb.cs", "KoreDb.SchemaMap.g.cs", "SovereignDb.cs"}
MANUAL_TOKENS = [
    "NpgsqlDataSource",
    "NpgsqlParameter",
    "NpgsqlConnectionStringBuilder",
    "NpgsqlDataReader",
    "NpgsqlBatch",
    "NpgsqlCopy",
    "NpgsqlNotification",
]

DB_RE = re.compile(r"Database=([A-Za-z_]\w*)")
NP_CONN_RE = re.compile(r"new\s+NpgsqlConnection\s*\(")
NP_CMD_RE = re.compile(r"new\s+NpgsqlCommand\s*\(")
ADDVAL_RE = re.compile(r"(\w+)\.Parameters\.AddWithValue\s*\(")
CMDTEXT_RE = re.compile(r"(CommandText\s*=\s*)")
USING_RE = re.compile(r"^using\s+(?!var\b|\()([\w\.=]+\s+)*[\w\.]+;")


def iter_cs_files():
    for p in ROOT.rglob("*.cs"):
        rel = p.relative_to(ROOT)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        if p.name in SKIP_FILES:
            continue
        yield p


def find_matching_paren(text, open_idx):
    depth, i, in_str, verb = 0, open_idx, None, False
    while i < len(text):
        c = text[i]
        if in_str:
            if in_str == '"':
                if verb:
                    if c == '"':
                        if i + 1 < len(text) and text[i + 1] == '"':
                            i += 2
                            continue
                        in_str = None
                else:
                    if c == "\\":
                        i += 2
                        continue
                    if c == '"':
                        in_str = None
            else:
                if c == in_str:
                    in_str = None
            i += 1
            continue
        if c == '"' or c == "'":
            # detect verbatim @"..." by checking previous non-space char
            in_str = c
            verb = c == '"' and i > 0 and text[i - 1] == "@"
        elif c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def split_top_args(argstr):
    args, depth, start, in_str, verb = [], 0, 0, None, False
    i = 0
    while i < len(argstr):
        c = argstr[i]
        if in_str:
            if in_str == '"':
                if verb:
                    if c == '"':
                        if i + 1 < len(argstr) and argstr[i + 1] == '"':
                            i += 2
                            continue
                        in_str = None
                else:
                    if c == "\\":
                        i += 2
                        continue
                    if c == '"':
                        in_str = None
            elif c == in_str:
                in_str = None
        elif c in ('"', "'"):
            in_str = c
            verb = c == '"' and i > 0 and argstr[i - 1] == "@"
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
        elif c == "," and depth == 0:
            args.append(argstr[start:i])
            start = i + 1
        i += 1
    tail = argstr[start:]
    if tail.strip():
        args.append(tail)
    return args


def src_db_for(text):
    dbs = set(DB_RE.findall(text))
    if len(dbs) == 1:
        return dbs.pop(), False
    return None, len(dbs) > 1


def sqlexpr(expr, srcdb):
    lit = f'"{srcdb}"' if srcdb else "null"
    return f"KoreDb.Sql({expr.strip()}, null, {lit})"


def rewrite(text, srcdb):
    out, i, n = [], 0, 0
    # Phase 1: new NpgsqlCommand(SQL, conn[, tx])
    while True:
        j = text.find("new NpgsqlCommand(", i)
        if j < 0:
            out.append(text[i:])
            break
        open_idx = j + len("new NpgsqlCommand")
        close_idx = find_matching_paren(text, open_idx)
        if close_idx < 0:
            out.append(text[i:])
            break
        args = split_top_args(text[open_idx + 1 : close_idx])
        out.append(text[i:j])
        if len(args) >= 2:
            conn = args[1].strip()
            sql = args[0].strip()
            tx = f", {args[2].strip()}" if len(args) >= 3 else ""
            out.append(f"{conn}.Command({sqlexpr(sql, srcdb)}{tx})")
            n += 1
        else:
            out.append(text[j : close_idx + 1])
        i = close_idx + 1
    text = "".join(out)

    # Phase 2: new NpgsqlConnection(EXPR) -> KoreDb.CreateResolved(EXPR)
    text, c = NP_CONN_RE.subn("KoreDb.CreateResolved(", text)
    n += c

    # Phase 3: .Parameters.AddWithValue -> .AddParam
    text, c = ADDVAL_RE.subn(r"\1.AddParam(", text)
    n += c

    # Phase 4: cmd.CommandText = EXPR;  -> KoreDb.Sql(EXPR,...)
    # wrap the expression up to statement end (semicolon) — only when not already wrapped
    def wrap_cmdtext(m):
        nonlocal n
        start = m.end()
        # find statement end: first unquoted ';' (these are simple assignments)
        seg_end = start
        in_str, verb = None, False
        while seg_end < len(text):
            ch = text[seg_end]
            if in_str:
                if in_str == '"':
                    if verb:
                        if ch == '"':
                            if seg_end + 1 < len(text) and text[seg_end + 1] == '"':
                                seg_end += 2
                                continue
                            in_str = None
                    else:
                        if ch == "\\":
                            seg_end += 2
                            continue
                        if ch == '"':
                            in_str = None
                elif ch == in_str:
                    in_str = None
            elif ch in ('"', "'"):
                in_str = ch
                verb = ch == '"' and seg_end > 0 and text[seg_end - 1] == "@"
            elif ch == ";":
                break
            seg_end += 1
        expr = text[start:seg_end].strip()
        if "KoreDb.Sql" in expr or not expr:
            return m.group(0) + " " + expr if False else m.group(0) + expr
        n += 1
        return (
            m.group(0) + " " + sqlexpr(expr, srcdb)
            if m.group(0).endswith("= ")
            else m.group(0) + sqlexpr(expr, srcdb)
        )

    # simpler: regex the assignment then wrap via function on match object offsets
    out2 = []
    pos = 0
    for m in re.finditer(r"\.CommandText\s*=\s*", text):
        start = m.end()
        seg_end = start
        in_str, verb = None, False
        while seg_end < len(text):
            ch = text[seg_end]
            if in_str:
                if in_str == '"':
                    if verb:
                        if ch == '"':
                            if seg_end + 1 < len(text) and text[seg_end + 1] == '"':
                                seg_end += 2
                                continue
                            in_str = None
                    else:
                        if ch == "\\":
                            seg_end += 2
                            continue
                        if ch == '"':
                            in_str = None
                elif ch == in_str:
                    in_str = None
            elif ch in ('"', "'"):
                in_str = ch
                verb = ch == '"' and seg_end > 0 and text[seg_end - 1] == "@"
            elif ch == ";":
                break
            seg_end += 1
        expr = text[start:seg_end].rstrip()
        out2.append(text[pos : m.end()])
        if "KoreDb.Sql" in expr or not expr:
            out2.append(expr)
        else:
            out2.append(sqlexpr(expr, srcdb))
            n += 1
        pos = seg_end
    out2.append(text[pos:])
    text = "".join(out2)

    # Phase 5: types
    text, c = re.subn(r"\bNpgsqlTransaction\b", "DbTransaction", text)
    n += c
    text, c = re.subn(r"\bNpgsqlException\b", "DbException", text)
    n += c

    return text, n


def ensure_usings(text):
    add = []
    if "using System.Data.Common;" not in text:
        add.append("using System.Data.Common;")
    if (
        "using KoreNet.Common.Persistence;" not in text
        and "namespace KoreNet.Common.Persistence" not in text
    ):
        add.append("using KoreNet.Common.Persistence;")
    if not add:
        return text
    lines = text.split("\n")
    insert_at = -1
    for idx, l in enumerate(lines[:120]):
        s = l.strip()
        if USING_RE.match(s):
            insert_at = idx
        elif (
            s == ""
            or s.startswith("//")
            or s.startswith("/*")
            or s.startswith("*")
            or s.startswith("#")
        ):
            continue
        else:
            break
    if insert_at >= 0:
        for off, u in enumerate(add):
            lines.insert(insert_at + 1 + off, u)
        return "\n".join(lines)
    return "\n".join(add) + "\n" + text


def main():
    report = []
    for p in sorted(iter_cs_files()):
        src = p.read_text(encoding="utf-8", errors="replace")
        if not re.search(r"\bNpgsql(Connection|Command|Transaction|Exception)\b", src):
            continue
        srcdb, ambiguous = src_db_for(src)
        manual = [t for t in MANUAL_TOKENS if t in src]
        new, n = rewrite(src, srcdb)
        status = []
        if ambiguous:
            status.append("AMBIGUOUS_DB")
        if not srcdb and not ambiguous:
            status.append("NO_DB_LITERAL")
        if manual:
            status.append("MANUAL:" + "|".join(manual))
        if n == 0:
            status.append("no-rewrite")
        else:
            new = ensure_usings(new)
            p.write_text(new, encoding="utf-8")
        report.append(
            (str(p.relative_to(ROOT)), n, srcdb or "", ";".join(status) or "ok")
        )
        flag = (" [" + ";".join(status) + "]") if status else ""
        print(f"{n:3d}  {srcdb or '-':22s} {p.relative_to(ROOT)}{flag}")
    with open(
        ROOT / "Scripts" / "_ado_report.csv", "w", newline="", encoding="utf-8"
    ) as f:
        w = csv.writer(f)
        w.writerow(["file", "rewrites", "srcdb", "status"])
        w.writerows(report)
    print(
        f"\n{sum(r[1] for r in report)} rewrites in {sum(1 for r in report if r[1])} files; "
        f"{sum(1 for r in report if 'MANUAL' in r[3] or 'AMBIGUOUS' in r[3])} flagged"
    )


if __name__ == "__main__":
    main()
