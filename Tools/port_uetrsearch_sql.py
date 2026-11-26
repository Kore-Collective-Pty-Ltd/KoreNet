#!/usr/bin/env python
"""Port *UetrSearchService.cs clones from Npgsql/Postgres to Azure SQL.

Transforms (uniform across the clone family):
  using Npgsql;                      -> using KoreNet.Common.Persistence;
  KORENET_PG_CONNECTION_STRING       -> KoreDb.ResolveConnectionString(null, "FabricSqlDb")
  new NpgsqlConnection(cs)           -> KoreDb.CreateResolved(cs)
  cmd.Parameters.AddWithValue(a, b)  -> cmd.AddParam(a, b)
  unqualified fabric tables          -> fabric.<table>
  LIMIT n / LIMIT @p                 -> TOP n / OFFSET..FETCH (ORDER BY aware)
  COUNT(*) FILTER (WHERE c)          -> SUM(CASE WHEN c THEN 1 ELSE 0 END)
  !=                                 -> <>
  ::text                             -> dropped (nvarchar already)
"""
import re, sys, pathlib

TABLES = ["transactions", "uetr_sync_ledger", "uv_sync_ledger",
          "rail_sync_ledger", "ledger_sync_status"]


def qualify_tables(sql_text: str) -> str:
    # qualify table names after FROM / JOIN / INTO / UPDATE (word boundary, optional schema already absent)
    for t in TABLES:
        sql_text = re.sub(rf'\b(FROM|JOIN|INTO|UPDATE)\s+{t}\b', rf'\1 fabric.{t}', sql_text)
    return sql_text


def fix_limit(sql_text: str) -> str:
    # LIMIT <num> at end of query -> OFFSET 0 ROWS FETCH NEXT n ROWS ONLY (needs ORDER BY)
    # LIMIT @param -> OFFSET 0 ROWS FETCH NEXT @param ROWS ONLY
    def repl(m):
        inner = m.group(0)
        has_order = re.search(r'ORDER\s+BY', inner, re.I)
        lim = re.search(r'LIMIT\s+(@?\w+)', inner, re.I)
        n = lim.group(1) if lim else '1'
        fetch = f'OFFSET 0 ROWS FETCH NEXT {n} ROWS ONLY'
        if has_order:
            return re.sub(r'LIMIT\s+@?\w+\s*;?\s*$', fetch, inner, flags=re.I)
        # no ORDER BY: use SELECT TOP n instead — rewrite first SELECT
        body = re.sub(r'SELECT\s+', f'SELECT TOP {n} ', inner, count=1, flags=re.I)
        body = re.sub(r'LIMIT\s+@?\w+\s*;?\s*$', '', body, flags=re.I).rstrip()
        return body
    # operate per verbatim string literal block: find @"..." chunks
    out, i = [], 0
    for m in re.finditer(r'@"(?:[^"]|"")*"', sql_text, re.S):
        out.append(sql_text[i:m.start()])
        chunk = m.group(0)
        if 'LIMIT' in chunk.upper():
            chunk = fix_limit_inner(chunk)
        out.append(chunk)
        i = m.end()
    out.append(sql_text[i:])
    return ''.join(out)


def fix_limit_inner(chunk: str) -> str:
    # chunk includes surrounding @" and "
    m = re.search(r'LIMIT\s+(@?\w+)\s*;?(\s*")?\s*$', chunk, re.I | re.S)
    if not m:
        return chunk
    n = m.group(1)
    close = m.group(2) or ''
    has_order = re.search(r'ORDER\s+BY', chunk, re.I)
    head = chunk[:m.start()]
    if has_order:
        return head + f'OFFSET 0 ROWS FETCH NEXT {n} ROWS ONLY' + close
    # SELECT -> SELECT TOP n (first SELECT in chunk); TOP needs parens for @params
    topn = f'({n})' if n.startswith('@') else n
    head2 = re.sub(r'SELECT\s+', f'SELECT TOP {topn} ', head, count=1, flags=re.I)
    return head2 + close


def fix_filter(chunk: str) -> str:
    # COUNT(*) FILTER (WHERE cond) -> SUM(CASE WHEN cond THEN 1 ELSE 0 END)
    return re.sub(
        r'COUNT\(\*\)\s+FILTER\s*\(\s*WHERE\s+(.*?)\)',
        r'ISNULL(SUM(CASE WHEN \1 THEN 1 ELSE 0 END),0)',
        chunk, flags=re.I | re.S)


def transform(text: str) -> str:
    text = text.replace('using Npgsql;', 'using KoreNet.Common.Persistence;')
    text = text.replace('using NpgsqlTypes;', '')
    # connection string resolution
    text = re.sub(
        r'Environment\.GetEnvironmentVariable\("KORENET_PG_CONNECTION_STRING"\)',
        'KoreDb.ResolveConnectionString(null, "FabricSqlDb")', text)
    text = text.replace('new NpgsqlConnection(', 'KoreDb.CreateResolved(')
    text = text.replace('cmd.Parameters.AddWithValue(', 'cmd.AddParam(')
    text = text.replace('command.Parameters.AddWithValue(', 'command.AddParam(')
    # strip ::text / ::jsonb casts inside SQL literals
    text = re.sub(r'::(?:text|jsonb|uuid|timestamptz|numeric|int|varchar)\b', '', text)
    # != -> <> inside SQL (only within verbatim strings ideally; apply globally is risky for C# !=)
    # handle only inside @"..." blocks
    def fix_ne(m):
        return m.group(0).replace('!=', '<>')
    text = re.sub(r'@"(?:[^"]|"")*"', fix_ne, text, flags=re.S)
    # FILTER rewrite inside verbatim strings
    def fix_f(m):
        return fix_filter(m.group(0))
    text = re.sub(r'@"(?:[^"]|"")*"', fix_f, text, flags=re.S)
    # qualify tables inside verbatim strings
    def fix_t(m):
        return qualify_tables(m.group(0))
    text = re.sub(r'@"(?:[^"]|"")*"', fix_t, text, flags=re.S)
    # LIMIT handling inside verbatim strings
    text = fix_limit(text)
    return text


def main():
    root = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.')
    changed = []
    for p in root.rglob('*UetrSearchService.cs'):
        if any(x in str(p) for x in ('.acr-', '.tmp', 'bin', 'obj', 'kapi-ctx', 'korenet-fresh', '.wt-')):
            continue
        t = p.read_text(encoding='utf-8-sig')
        if 'Npgsql' not in t:
            continue
        nt = transform(t)
        if nt != t:
            p.write_text(nt, encoding='utf-8')
            changed.append(str(p))
    print(f"{len(changed)} files transformed")
    for c in changed:
        print(" ", c)


if __name__ == '__main__':
    main()
