#!/usr/bin/env python3
"""validate_migration.py — KoreNet PostgreSQL -> MSSQL migration validator.

RETIRED (provenance): the cutover is complete — KoreNetProd (Azure SQL) is
authoritative. Kept as evidence; the postgres engine path cannot run.


Standard-library only. Runs with NO database drivers installed for
--generate-sql / --dry-run / --compare (CSV) modes. Optional live mode
(--live) tries psycopg / psycopg2 / pyodbc / pymssql via guarded imports
and fails closed with a clear message if no suitable driver is present.

Modes
-----
  --manifest M --generate-sql --out DIR   Emit rendered validation SQL
                                        (rowcount parity, FK orphans,
                                        checksum totals, constraint spot)
                                        per declared table map.
  --manifest M --compare counts.csv       Compare table,src_count,dst_count
                                        CSV rows; JSON report; exit != 0
                                        on any mismatch / missing table.
  --manifest M --compare counts.csv --live
                                        Ignore the CSV counts and instead
                                        query both engines directly using
                                        the manifest's dsn_env variables
                                        (requires a DB driver).
  --manifest M --report                   Full JSON report to stdout.
  --manifest M --generate-sql --dry-run   Print what would be written.

Manifest
--------
Accepts a JSON-compatible YAML subset (parsed internally) or plain JSON
(.json manifest works because JSON is a subset of the accepted grammar):

  source: {type: postgres, dsn_env: PG_DSN}
  target: {type: sqlserver, dsn_env: SQL_DSN}
  tables:
    - source: public.cases
      target: onboarding.applications
      pk: application_id
      fks:
        - column: tenant_id
          references: registry.tenants.tenant_id   # schema.table.column
      not_null: [application_id, tenant_id]        # optional; pk implied
      unique: [[application_id], [tenant_id, case_no]]
      checks: [rowcount, fk, checksum, constraints] # optional; default all

Exit codes
----------
  0  success / all comparisons match
  1  validation failure (count mismatch, missing declared table, live
     driver unavailable mid-run, emitted check marked unexpected result)
  2  usage / manifest / IO error
"""

from __future__ import annotations

import argparse
import csv
import importlib
import json
import os
import re
import sys
from pathlib import Path

VERSION = "1.0.0"
CHECKS_DIR = Path(__file__).resolve().parent / "checks"

# check key -> template file + occurrence index per engine block inside it
CHECK_TEMPLATES = {
    "rowcount": "001_rowcount_parity.sql",
    "fk": "002_fk_integrity.sql",
    "checksum": "003_checksum_totals.sql",
    "constraints": "004_constraint_spot.sql",
}
DEFAULT_CHECKS = ["rowcount", "fk", "checksum", "constraints"]

# 004_constraint_spot.sql holds two engine block pairs: pair 1 = NOT NULL,
# pair 2 = UNIQUE (see the template header comments).
CONSTRAINT_OCCURRENCE = {"not_null": 0, "unique": 1}

DEFAULT_SCHEMA = {"postgres": "public", "postgresql": "public",
                  "sqlserver": "dbo", "mssql": "dbo", "azuresql": "dbo"}

# Manifest engine names -> the '-- >>> <engine>' block label used inside
# checks/*.sql templates.
TEMPLATE_ENGINE = {"postgres": "postgres", "postgresql": "postgres",
                   "sqlserver": "mssql", "mssql": "mssql",
                   "azuresql": "mssql"}


def _template_engine(engine: str) -> str:
    try:
        return TEMPLATE_ENGINE[str(engine).lower()]
    except KeyError:
        raise ManifestError(
            f"unknown engine {engine!r}; expected one of "
            f"{sorted(TEMPLATE_ENGINE)}") from None

ENGINE_MARK = re.compile(r"^\s*--\s*>>>\s*(\w+)\s*$")
ENGINE_END = re.compile(r"^\s*--\s*>>>\s*end\s*$")


class ManifestError(ValueError):
    """Raised for malformed manifests or unsupported YAML constructs."""


# ---------------------------------------------------------------------------
# YAML-subset parser (mappings, lists, scalars, flow []/{}, comments, quotes)
# ---------------------------------------------------------------------------

def _strip_comment(raw: str) -> str:
    out = []
    in_s = in_d = esc = False
    i = 0
    while i < len(raw):
        ch = raw[i]
        if in_d:
            out.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_d = False
            i += 1
            continue
        if in_s:
            out.append(ch)
            if ch == "'":
                # '' is an escaped quote inside single-quoted scalars —
                # swallow the pair and stay inside the string
                if i + 1 < len(raw) and raw[i + 1] == "'":
                    out.append("'")
                    i += 2
                    continue
                in_s = False
            i += 1
            continue
        if ch == "'":
            in_s = True
        elif ch == '"':
            in_d = True
        elif ch == "#" and (i == 0 or raw[i - 1] in " \t"):
            break
        out.append(ch)
        i += 1
    return "".join(out)


def _yaml_tokens(text: str):
    toks = []
    for ln, raw in enumerate(text.splitlines(), 1):
        body = _strip_comment(raw).rstrip()
        if not body.strip():
            continue
        lead = body[: len(body) - len(body.lstrip(" "))]
        if "\t" in lead:
            raise ManifestError(f"line {ln}: tab indentation is not supported")
        toks.append([len(lead), body.lstrip(" "), ln])
    return toks


def _split_key(content: str, ln: int):
    """Split 'key: rest' at the first top-level colon followed by space/EOL."""
    in_s = in_d = esc = False
    depth = 0
    for i, ch in enumerate(content):
        if in_d:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_d = False
            continue
        if in_s:
            if ch == "'":
                in_s = False
            continue
        if ch == "'":
            in_s = True
        elif ch == '"':
            in_d = True
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == ":" and depth == 0 and (i + 1 == len(content)
                                          or content[i + 1] == " "):
            key = content[:i].strip()
            if not key:
                raise ManifestError(f"line {ln}: empty mapping key")
            rest = content[i + 1:].strip()
            return key, (rest if rest else None)
    raise ManifestError(f"line {ln}: expected 'key: ...' mapping entry, "
                        f"got {content!r}")


def _looks_like_map_entry(content: str) -> bool:
    try:
        _split_key(content, 0)
        return True
    except ManifestError:
        return False


def _scalar(s: str, ln: int):
    s = s.strip()
    if s == "":
        return None
    if s[0] in "[{":
        val, pos = _flow(s, 0, ln)
        if s[pos:].strip():
            raise ManifestError(f"line {ln}: trailing content after "
                                f"flow value: {s[pos:]!r}")
        return val
    if s[0] == '"':
        if len(s) < 2 or s[-1] != '"':
            raise ManifestError(f"line {ln}: unterminated double-quoted scalar")
        return bytes(s[1:-1], "utf-8").decode("unicode_escape")
    if s[0] == "'":
        if len(s) < 2 or s[-1] != "'":
            raise ManifestError(f"line {ln}: unterminated single-quoted scalar")
        return s[1:-1].replace("''", "'")
    low = s.lower()
    if low in ("null", "~", "none"):
        return None
    if low in ("true", "yes"):
        return True
    if low in ("false", "no"):
        return False
    try:
        return int(s.replace("_", ""), 10)
    except ValueError:
        pass
    try:
        return float(s.replace("_", ""))
    except ValueError:
        pass
    return s


def _flow(s: str, pos: int, ln: int):
    """Parse a flow scalar starting at pos. Returns (value, next_pos)."""
    while pos < len(s) and s[pos] == " ":
        pos += 1
    if pos >= len(s):
        raise ManifestError(f"line {ln}: truncated flow value")
    ch = s[pos]
    if ch == "[":
        pos += 1
        out = []
        while True:
            while pos < len(s) and s[pos] in " \n":
                pos += 1
            if pos >= len(s):
                raise ManifestError(f"line {ln}: unterminated flow list")
            if s[pos] == "]":
                return out, pos + 1
            if s[pos] == ",":
                pos += 1
                continue
            val, pos = _flow(s, pos, ln)
            out.append(val)
    if ch == "{":
        pos += 1
        out = {}
        while True:
            while pos < len(s) and s[pos] in " \n":
                pos += 1
            if pos >= len(s):
                raise ManifestError(f"line {ln}: unterminated flow map")
            if s[pos] == "}":
                return out, pos + 1
            if s[pos] == ",":
                pos += 1
                continue
            kval, pos = _flow(s, pos, ln)
            while pos < len(s) and s[pos] == " ":
                pos += 1
            if pos >= len(s) or s[pos] != ":":
                raise ManifestError(f"line {ln}: expected ':' in flow map")
            pos += 1
            vval, pos = _flow(s, pos, ln)
            out[str(kval)] = vval
    if ch in "\"'":
        quote = ch
        pos += 1
        buf = []
        while pos < len(s):
            c = s[pos]
            if quote == '"' and c == "\\" and pos + 1 < len(s):
                buf.append(s[pos:pos + 2])
                pos += 2
                continue
            if c == quote:
                pos += 1
                joined = "".join(buf)
                if quote == '"':
                    return bytes(joined, "utf-8").decode("unicode_escape"), pos
                return joined.replace("''", "'"), pos
            buf.append(c)
            pos += 1
        raise ManifestError(f"line {ln}: unterminated quoted flow scalar")
    # plain scalar inside flow: read until , ] } at depth 0
    start = pos
    while pos < len(s) and s[pos] not in ",]}":
        pos += 1
    return _scalar(s[start:pos].strip(), ln), pos


class _YamlSubset:
    def __init__(self, text: str):
        self.toks = _yaml_tokens(text)
        self.i = 0

    def parse(self):
        if not self.toks:
            return None
        node = self._node(self.toks[0][0])
        if self.i != len(self.toks):
            _, _, ln = self.toks[self.i]
            raise ManifestError(f"line {ln}: unexpected trailing content")
        return node

    def _node(self, indent: int):
        ind, content, ln = self.toks[self.i]
        if ind != indent:
            raise ManifestError(f"line {ln}: inconsistent indentation "
                                f"({ind}, expected {indent})")
        if content == "-" or content.startswith("- "):
            return self._list(indent)
        return self._map(indent)

    def _map(self, indent: int):
        obj = {}
        while self.i < len(self.toks):
            ind, content, ln = self.toks[self.i]
            if ind < indent:
                break
            if ind > indent:
                raise ManifestError(f"line {ln}: unexpected extra indentation")
            if content == "-" or content.startswith("- "):
                raise ManifestError(f"line {ln}: sequence item inside mapping")
            key, rest = _split_key(content, ln)
            key = str(_scalar(key, ln)) if key[:1] in "\"'" else key
            self.i += 1
            if rest is None:
                if self.i < len(self.toks) and self.toks[self.i][0] > ind:
                    obj[key] = self._node(self.toks[self.i][0])
                else:
                    obj[key] = None
            else:
                obj[key] = _scalar(rest, ln)
        return obj

    def _list(self, indent: int):
        arr = []
        while self.i < len(self.toks):
            ind, content, ln = self.toks[self.i]
            if ind < indent:
                break
            if ind > indent:
                raise ManifestError(f"line {ln}: unexpected extra indentation")
            if not (content == "-" or content.startswith("- ")):
                break
            if content == "-":
                self.i += 1
                if self.i < len(self.toks) and self.toks[self.i][0] > ind:
                    arr.append(self._node(self.toks[self.i][0]))
                else:
                    arr.append(None)
                continue
            # rewrite the token in place: '- x' at indent N becomes 'x' at
            # the column where x begins, so nested map keys align under it
            after = content[1:]
            stripped = after.lstrip(" ")
            new_indent = ind + (len(content) - len(stripped))
            self.toks[self.i][0] = new_indent
            self.toks[self.i][1] = stripped
            if _looks_like_map_entry(stripped):
                arr.append(self._map(new_indent))
            else:
                arr.append(_scalar(stripped, ln))
                self.i += 1
        return arr


# ---------------------------------------------------------------------------
# Manifest loading / validation
# ---------------------------------------------------------------------------

def _load_manifest(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ManifestError(f"cannot read manifest {path}: {exc}") from exc
    data = None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = _YamlSubset(text).parse()
    if not isinstance(data, dict):
        raise ManifestError("manifest root must be a mapping")
    for side in ("source", "target"):
        blk = data.get(side)
        if not isinstance(blk, dict):
            raise ManifestError(f"manifest missing '{side}' mapping")
        if not blk.get("type"):
            raise ManifestError(f"manifest '{side}' missing 'type'")
        if not blk.get("dsn_env"):
            raise ManifestError(f"manifest '{side}' missing 'dsn_env'")
    tables = data.get("tables")
    if not isinstance(tables, list) or not tables:
        raise ManifestError("manifest 'tables' must be a non-empty list")
    for i, t in enumerate(tables):
        if not isinstance(t, dict):
            raise ManifestError(f"tables[{i}] must be a mapping")
        for req in ("source", "target"):
            if not t.get(req):
                raise ManifestError(f"tables[{i}] missing '{req}'")
        if t.get("fks") is not None and not isinstance(t["fks"], list):
            raise ManifestError(f"tables[{i}].fks must be a list")
        if t.get("checks") is not None and not isinstance(t["checks"], list):
            raise ManifestError(f"tables[{i}].checks must be a list")
        bad = set(t.get("checks") or DEFAULT_CHECKS) - set(CHECK_TEMPLATES)
        if bad:
            raise ManifestError(f"tables[{i}].checks unknown: {sorted(bad)}; "
                                f"valid: {sorted(CHECK_TEMPLATES)}")
    return data


def _split_qname(qname: str, engine: str):
    parts = [p for p in str(qname).split(".") if p]
    if len(parts) >= 2:
        return ".".join(parts[:-1]), parts[-1]
    if len(parts) == 1:
        return DEFAULT_SCHEMA.get(engine, "dbo"), parts[0]
    raise ManifestError(f"empty qualified name {qname!r}")


def _split_ref(ref: str, child_schema: str):
    parts = [p for p in str(ref).split(".") if p]
    if len(parts) >= 3:
        return ".".join(parts[:-2]), parts[-2], parts[-1]
    if len(parts) == 2:
        return child_schema, parts[0], parts[1]
    raise ManifestError(
        f"FK references {ref!r} must be 'schema.table.column' or "
        f"'table.column'")


def _safe(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name)


def _norm(qname: str) -> str:
    return str(qname).strip().lower()


# ---------------------------------------------------------------------------
# Check-template rendering
# ---------------------------------------------------------------------------

def _load_template_blocks(name: str):
    """Return {engine: [sql, ...]} in file order for a checks/*.sql template."""
    path = CHECKS_DIR / name
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        raise ManifestError(f"cannot read check template {path}: {exc}") from exc
    blocks = {}
    engine = None
    buf = []
    for line in lines:
        m = ENGINE_MARK.match(line)
        if m and engine is None:
            engine = m.group(1).strip().lower()
            buf = []
            continue
        if ENGINE_END.match(line) and engine is not None:
            blocks.setdefault(engine, []).append("\n".join(buf).strip() + "\n")
            engine = None
            continue
        if engine is not None:
            buf.append(line)
    return blocks


def _render(sql: str, mapping: dict) -> str:
    for k, v in mapping.items():
        sql = sql.replace("{" + k + "}", str(v))
    left = re.findall(r"\{[A-Za-z_]+\}", sql)
    if left:
        raise ManifestError(f"unsubstituted placeholders remain: {left}")
    return sql


def _header(check_key: str, template: str, engine: str, side: str,
            table_qname: str, detail: str, expected: str) -> str:
    return (
        "-- ============================================================\n"
        f"-- GENERATED by validate_migration.py {VERSION} — do not edit\n"
        f"-- check        : {check_key}\n"
        f"-- template     : checks/{template}\n"
        f"-- engine block : {engine}\n"
        f"-- side         : {side}\n"
        f"-- table        : {table_qname}\n"
        f"-- detail       : {detail}\n"
        f"-- expected     : {expected}\n"
        "-- ============================================================\n\n"
    )


def plan_checks(manifest: dict):
    """Build the full list of rendered SQL artifacts for a manifest."""
    plan = []
    src_engine = str(manifest["source"]["type"]).lower()
    dst_engine = str(manifest["target"]["type"]).lower()
    engines = (("source", _template_engine(src_engine)),
               ("target", _template_engine(dst_engine)))
    templates = {}

    def blocks_for(check_key, engine):
        tpl = CHECK_TEMPLATES[check_key]
        if tpl not in templates:
            templates[tpl] = _load_template_blocks(tpl)
        engine_blocks = templates[tpl].get(engine)
        if not engine_blocks:
            raise ManifestError(
                f"template checks/{tpl} has no '-- >>> {engine}' block")
        return engine_blocks

    for t in manifest["tables"]:
        src_schema, src_table = _split_qname(t["source"], src_engine)
        dst_schema, dst_table = _split_qname(t["target"], dst_engine)
        enabled = [c for c in (t.get("checks") or DEFAULT_CHECKS)]
        names = {"source": f"{src_schema}.{src_table}",
                 "target": f"{dst_schema}.{dst_table}"}
        pk = t.get("pk")
        pk_list = [pk] if isinstance(pk, str) else list(pk or [])
        not_null = list(dict.fromkeys(pk_list + list(t.get("not_null") or [])))
        unique_sets = [list(u) for u in (t.get("unique") or [])]
        if pk_list and pk_list not in unique_sets:
            unique_sets.insert(0, pk_list)

        def emit(check_key, engine, side, sql, detail, expected, variant):
            schema, table = (src_schema, src_table) if side == "source" \
                else (dst_schema, dst_table)
            fname = (f"{CHECK_TEMPLATES[check_key][:-4]}__"
                     f"{_safe(names[side])}{variant}__{engine}.sql")
            plan.append({
                "file": fname,
                "check": check_key,
                "template": f"checks/{CHECK_TEMPLATES[check_key]}",
                "engine": engine,
                "side": side,
                "table": names[side],
                "detail": detail,
                "expected": expected,
                "sql": _header(check_key, CHECK_TEMPLATES[check_key], engine,
                               side, names[side], detail, expected) + sql,
            })

        if "rowcount" in enabled:
            for side, engine in engines:
                schema, table = (src_schema, src_table) if side == "source" \
                    else (dst_schema, dst_table)
                sql = _render(blocks_for("rowcount", engine)[0],
                              {"schema": schema, "table": table})
                emit("rowcount", engine, side, sql,
                     "scalar row count; must equal the other side",
                     "row_count equal on both sides", "")

        if "fk" in enabled:
            for fk in t.get("fks") or []:
                if not isinstance(fk, dict) or not fk.get("column") \
                        or not fk.get("references"):
                    raise ManifestError(
                        f"table {t['target']}: each fks entry needs "
                        f"'column' and 'references'")
                for side, engine in engines:
                    schema, table = (src_schema, src_table) if side == "source" \
                        else (dst_schema, dst_table)
                    if side == "source":
                        fk_col = fk.get("source_column", fk["column"])
                        ref = fk.get("source_references", fk["references"])
                    else:
                        fk_col = fk["column"]
                        ref = fk["references"]
                    p_schema, p_table, p_col = _split_ref(ref, schema)
                    sql = _render(blocks_for("fk", engine)[0], {
                        "schema": schema, "table": table, "fk_col": fk_col,
                        "parent_schema": p_schema, "parent_table": p_table,
                        "parent_col": p_col})
                    emit("fk", engine, side, sql,
                         f"orphans on {fk_col} -> {p_schema}.{p_table}.{p_col}",
                         "orphan_count = 0", f"__{_safe(fk_col)}")

        if "checksum" in enabled:
            for side, engine in engines:
                schema, table = (src_schema, src_table) if side == "source" \
                    else (dst_schema, dst_table)
                sql = _render(blocks_for("checksum", engine)[0],
                              {"schema": schema, "table": table,
                               "pk_list": ",".join(pk_list)})
                emit("checksum", engine, side, sql,
                     "engine-native checksum; compare same-engine "
                     "snapshots only (see template header)",
                     "stable across re-runs on the same engine", "")

        if "constraints" in enabled:
            occ = CONSTRAINT_OCCURRENCE
            for col in not_null:
                for side, engine in engines:
                    schema, table = (src_schema, src_table) \
                        if side == "source" else (dst_schema, dst_table)
                    blks = blocks_for("constraints", engine)
                    if len(blks) <= occ["not_null"]:
                        raise ManifestError(
                            f"template {CHECK_TEMPLATES['constraints']} lacks "
                            f"a {engine} NOT NULL block")
                    sql = _render(blks[occ["not_null"]],
                                  {"schema": schema, "table": table,
                                   "col": col, "col_list": col})
                    emit("constraints", engine, side, sql,
                         f"NOT NULL spot check on {col}",
                         "null_violations = 0", f"__notnull_{_safe(col)}")
            for cols in unique_sets:
                col_list = ", ".join(str(c) for c in cols)
                for side, engine in engines:
                    schema, table = (src_schema, src_table) \
                        if side == "source" else (dst_schema, dst_table)
                    blks = blocks_for("constraints", engine)
                    if len(blks) <= occ["unique"]:
                        raise ManifestError(
                            f"template {CHECK_TEMPLATES['constraints']} lacks "
                            f"a {engine} UNIQUE block")
                    sql = _render(blks[occ["unique"]],
                                  {"schema": schema, "table": table,
                                   "col": cols[0], "col_list": col_list})
                    emit("constraints", engine, side, sql,
                         f"UNIQUE spot check on ({col_list})",
                         "empty result set",
                         f"__unique_{_safe('-'.join(str(c) for c in cols))}")
    return plan


# ---------------------------------------------------------------------------
# Emit / compare
# ---------------------------------------------------------------------------

def emit_plan(plan, out_dir: Path, dry_run: bool) -> list:
    written = []
    if not dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
    for item in plan:
        target = out_dir / item["file"]
        if not dry_run:
            target.write_text(item["sql"], encoding="utf-8")
        written.append(str(target))
    if not dry_run:
        index = [{"file": i["file"], "check": i["check"],
                  "template": i["template"], "engine": i["engine"],
                  "side": i["side"], "table": i["table"],
                  "detail": i["detail"], "expected": i["expected"]}
                 for i in plan]
        (out_dir / "emitted_checks.json").write_text(
            json.dumps(index, indent=2) + "\n", encoding="utf-8")
    return written


def _csv_count(val):
    try:
        return int(str(val).strip())
    except (TypeError, ValueError):
        raise ManifestError(f"non-integer count value {val!r} in compare CSV")


def compare_csv(manifest: dict, csv_path: Path):
    try:
        fh = csv_path.open(newline="", encoding="utf-8-sig")
    except OSError as exc:
        raise ManifestError(f"cannot read compare CSV {csv_path}: {exc}") from exc
    declared = {}
    for t in manifest["tables"]:
        declared[_norm(t["source"])] = t["target"]
        declared[_norm(t["target"])] = t["target"]
        declared[_norm(str(t["target"]).split(".")[-1])] = t["target"]
        declared[_norm(str(t["source"]).split(".")[-1])] = t["target"]
    rows, undeclared, seen_targets = [], [], set()
    with fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ManifestError("compare CSV has no header row")
        lower = {f.lower().strip(): f for f in reader.fieldnames}
        f_table = lower.get("table")
        f_src = next((lower[k] for k in
                      ("src_count", "source_count", "src") if k in lower), None)
        f_dst = next((lower[k] for k in
                      ("dst_count", "target_count", "dst") if k in lower), None)
        if not (f_table and f_src and f_dst):
            raise ManifestError(
                "compare CSV needs columns table,src_count,dst_count "
                f"(got {reader.fieldnames})")
        for rec in reader:
            name = (rec.get(f_table) or "").strip()
            if not name:
                continue
            src_n = _csv_count(rec.get(f_src))
            dst_n = _csv_count(rec.get(f_dst))
            entry = {"table": name, "srcCount": src_n, "dstCount": dst_n,
                     "match": src_n == dst_n}
            tgt = declared.get(_norm(name))
            if tgt is None:
                entry["declaredTarget"] = None
                undeclared.append(name)
            else:
                entry["declaredTarget"] = tgt
                seen_targets.add(tgt)
            rows.append(entry)
    missing = [t["target"] for t in manifest["tables"]
               if t["target"] not in seen_targets]
    mismatches = [r for r in rows if not r["match"]]
    return {
        "mode": "csv",
        "rows": rows,
        "mismatches": [r["table"] for r in mismatches],
        "missingDeclaredTables": missing,
        "undeclaredRows": undeclared,
        "totals": {"rows": len(rows), "matched": len(rows) - len(mismatches),
                   "mismatched": len(mismatches), "missing": len(missing),
                   "undeclared": len(undeclared)},
        "ok": not mismatches and not missing,
    }


# ---------------------------------------------------------------------------
# Optional live mode — guarded driver imports
# ---------------------------------------------------------------------------

def _import_driver(engine: str):
    for mod in ({"postgres": ("psycopg", "psycopg2"),
                 "postgresql": ("psycopg", "psycopg2"),
                 "sqlserver": ("pyodbc", "pymssql"),
                 "mssql": ("pyodbc", "pymssql"),
                 "azuresql": ("pyodbc", "pymssql")}.get(engine, ())):
        try:
            return mod, importlib.import_module(mod)
        except Exception:
            continue
    return None, None


def _quote_ident(engine: str, name: str):
    if engine in ("postgres", "postgresql"):
        return '"' + name.replace('"', '""') + '"'
    return "[" + name.replace("]", "]]" ) + "]"


def _live_count(engine: str, dsn: str, module_name: str, mod,
                schema: str, table: str) -> int:
    qname = f"{_quote_ident(engine, schema)}.{_quote_ident(engine, table)}"
    sql = f"SELECT COUNT(*) FROM {qname}"
    if module_name in ("psycopg", "psycopg2"):
        conn = mod.connect(dsn)
        try:
            cur = conn.cursor()
            cur.execute(sql)
            return int(cur.fetchone()[0])
        finally:
            conn.close()
    if module_name == "pyodbc":
        conn = mod.connect(dsn)
        try:
            cur = conn.cursor()
            cur.execute(sql)
            return int(cur.fetchone()[0])
        finally:
            conn.close()
    if module_name == "pymssql":
        parts = dict(p.split("=", 1) for p in dsn.split(";") if "=" in p)
        conn = mod.connect(server=parts.get("server") or parts.get("host"),
                           user=parts.get("user") or parts.get("uid"),
                           password=parts.get("password") or parts.get("pwd"),
                           database=parts.get("database"))
        try:
            cur = conn.cursor()
            cur.execute(sql)
            return int(cur.fetchone()[0])
        finally:
            conn.close()
    raise ManifestError(f"unsupported driver {module_name!r}")


def compare_live(manifest: dict):
    src_engine = str(manifest["source"]["type"]).lower()
    dst_engine = str(manifest["target"]["type"]).lower()
    src_dsn = os.environ.get(manifest["source"]["dsn_env"], "")
    dst_dsn = os.environ.get(manifest["target"]["dsn_env"], "")
    if not src_dsn:
        raise ManifestError(
            f"--live needs env {manifest['source']['dsn_env']} set")
    if not dst_dsn:
        raise ManifestError(
            f"--live needs env {manifest['target']['dsn_env']} set")
    src_mod_name, src_mod = _import_driver(src_engine)
    dst_mod_name, dst_mod = _import_driver(dst_engine)
    if src_mod is None:
        raise ManifestError(
            f"no driver for engine '{src_engine}'; install psycopg or "
            f"psycopg2, or use --compare counts.csv")
    if dst_mod is None:
        raise ManifestError(
            f"no driver for engine '{dst_engine}'; install pyodbc or "
            f"pymssql, or use --compare counts.csv")
    rows, mismatches = [], []
    for t in manifest["tables"]:
        s_schema, s_table = _split_qname(t["source"], src_engine)
        d_schema, d_table = _split_qname(t["target"], dst_engine)
        src_n = _live_count(src_engine, src_dsn, src_mod_name, src_mod,
                            s_schema, s_table)
        dst_n = _live_count(dst_engine, dst_dsn, dst_mod_name, dst_mod,
                            d_schema, d_table)
        rows.append({"table": t["target"], "srcCount": src_n,
                     "dstCount": dst_n, "match": src_n == dst_n,
                     "declaredTarget": t["target"]})
        if src_n != dst_n:
            mismatches.append(t["target"])
    return {
        "mode": "live",
        "drivers": {"source": src_mod_name, "target": dst_mod_name},
        "rows": rows, "mismatches": mismatches,
        "missingDeclaredTables": [], "undeclaredRows": [],
        "totals": {"rows": len(rows), "matched": len(rows) - len(mismatches),
                   "mismatched": len(mismatches), "missing": 0,
                   "undeclared": 0},
        "ok": not mismatches,
    }


def driver_report():
    return {name: _import_driver(e)[0] is not None
            for name, e in (("postgres", "postgres"),
                            ("sqlserver", "sqlserver"))}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _build_parser():
    p = argparse.ArgumentParser(
        prog="validate_migration.py",
        description="KoreNet PostgreSQL -> MSSQL migration validation runner "
                    "(stdlib only; DB drivers optional).")
    p.add_argument("--manifest", help="manifest.yaml / .json table map")
    p.add_argument("--generate-sql", action="store_true",
                   help="render checks/*.sql per declared table map")
    p.add_argument("--out", help="output directory for --generate-sql")
    p.add_argument("--compare", metavar="COUNTS_CSV",
                   help="CSV of table,src_count,dst_count to compare")
    p.add_argument("--live", action="store_true",
                   help="with --compare: query both DBs directly via "
                        "manifest dsn_env values (needs a DB driver)")
    p.add_argument("--dry-run", action="store_true",
                   help="with --generate-sql: plan only, write nothing")
    p.add_argument("--report", action="store_true",
                   help="emit the full JSON report to stdout")
    p.add_argument("--version", action="version",
                   version=f"%(prog)s {VERSION}")
    return p


def main(argv=None) -> int:
    args = _build_parser().parse_args(argv)
    if not args.manifest:
        _build_parser().error("--manifest is required")
    if args.generate_sql and not (args.out or args.dry_run):
        _build_parser().error("--generate-sql needs --out DIR (or --dry-run)")
    if args.out and not args.generate_sql:
        _build_parser().error("--out is only valid with --generate-sql")
    if args.live and not args.compare:
        _build_parser().error("--live is only valid with --compare")

    try:
        manifest = _load_manifest(Path(args.manifest))
    except ManifestError as exc:
        print(f"manifest error: {exc}", file=sys.stderr)
        return 2

    plan = []
    written = []
    compare = None
    status = "pass"
    exit_code = 0

    if args.generate_sql:
        try:
            plan = plan_checks(manifest)
            written = emit_plan(plan, Path(args.out) if args.out else
                                Path("."), args.dry_run)
        except (ManifestError, OSError) as exc:
            print(f"generate-sql error: {exc}", file=sys.stderr)
            return 2
        if not args.report:
            verb = "would write" if args.dry_run else "wrote"
            print(f"{verb} {len(written)} SQL file(s)"
                  + ("" if args.dry_run else f" under {args.out}"))

    if args.compare:
        try:
            compare = (compare_live(manifest) if args.live else
                       compare_csv(manifest, Path(args.compare)))
        except ManifestError as exc:
            print(f"compare error: {exc}", file=sys.stderr)
            return 2
        if not compare["ok"]:
            status, exit_code = "fail", 1
        if not args.report:
            print(json.dumps(compare["rows"], indent=2))
            for name in compare["mismatches"]:
                print(f"MISMATCH {name}", file=sys.stderr)
            for name in compare["missingDeclaredTables"]:
                print(f"MISSING declared table {name}", file=sys.stderr)
            for name in compare["undeclaredRows"]:
                print(f"warning: undeclared CSV row {name}", file=sys.stderr)

    if args.report:
        report = {
            "tool": "validate_migration.py",
            "version": VERSION,
            "status": status,
            "manifest": {
                "path": str(args.manifest),
                "source": manifest["source"],
                "target": manifest["target"],
                "tableCount": len(manifest["tables"]),
                "tables": [{"source": t["source"], "target": t["target"],
                            "pk": t.get("pk"),
                            "fkCount": len(t.get("fks") or []),
                            "checks": t.get("checks") or DEFAULT_CHECKS}
                           for t in manifest["tables"]],
            },
            "driversAvailable": driver_report(),
            "checks": {
                "planned": len(plan) if args.generate_sql else
                           len(plan_checks(manifest)),
                "emitted": len(written),
                "dryRun": bool(args.dry_run),
                "outDir": str(args.out) if args.out else None,
                "files": written,
            },
            "compare": compare,
            "exitCode": exit_code,
        }
        print(json.dumps(report, indent=2))
    elif not args.generate_sql and not args.compare:
        # manifest-only invocation: validate + short summary
        n = len(plan_checks(manifest))
        print(f"manifest ok: {len(manifest['tables'])} table map(s), "
              f"{n} rendered check(s) available")

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
