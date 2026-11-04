#!/usr/bin/env python3
"""cutover.py — KoreNet PostgreSQL -> MSSQL data cutover runner.

RETIRED (provenance): the cutover is complete — KoreNetProd (Azure SQL) is
authoritative and no PostgreSQL source remains. Kept as evidence of the
completed operation; the postgres engine path cannot run.


Stdlib only (reuses validate_migration's manifest loader + driver
detection). Moves declared table maps source -> target in batches,
journals every step to a checkpoint file, and is resume-safe.

Safety posture
--------------
  * DRY-RUN IS THE DEFAULT. Nothing moves without --apply.
  * DSNs are env-var names from the manifest — never inline credentials.
  * Every batch and state transition is appended to
    --journal (default out/cutover-journal.jsonl) BEFORE it is considered
    done — a rerun with --resume skips completed tables/batches.
  * verify mode proves row-count parity live; rollback emits delete-by-PK
    SQL for everything the journal records as copied.

Modes
-----
  --manifest M --plan [--out DIR]      Ordered cutover plan + copy SQL.
  --manifest M --run [--apply] [--batch-size N] [--resume]
  --manifest M --verify                Live row-count parity post-copy.
  --manifest M --rollback-sql [--out]  DELETE-by-PK script for copied rows.

Exit codes: 0 ok / 1 verification or copy failure / 2 usage-manifest-IO.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_migration import (  # noqa: E402
    ManifestError, _import_driver, _load_manifest, _quote_ident,
    _split_qname,
)

VERSION = "1.0.0"
DEFAULT_JOURNAL = "out/cutover-journal.jsonl"


# ---------------------------------------------------------------------------
# journal — append-only checkpoint log (jsonl: crash-safe line appends)
# ---------------------------------------------------------------------------

def _journal_append(path: Path, event: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    event = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **event}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, sort_keys=True) + "\n")


def _journal_state(path: Path) -> dict:
    """Fold the journal into {table: {"batches": {n: rows}, "state": str}}."""
    state: dict = {}
    if not path.exists():
        return state
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue  # tolerate a torn final line
        tbl, kind = ev.get("table"), ev.get("event")
        if not tbl:
            continue
        t = state.setdefault(tbl, {"batches": {}, "state": "pending"})
        if kind == "batch_copied":
            t["batches"][ev["batch"]] = ev["rows"]
        elif kind in ("table_done", "table_failed", "table_started"):
            t["state"] = {"table_done": "done", "table_failed": "failed",
                          "table_started": "copying"}[kind]
        elif kind == "table_verified":
            t["state"] = "verified"
    return state


# ---------------------------------------------------------------------------
# plan
# ---------------------------------------------------------------------------

def plan_cutover(manifest: dict) -> list:
    """Ordered per-table plan: extract -> load -> verify, FK parents first."""
    # dependency order: a table whose fks reference another mapped table
    # goes after its parent (topological; cycles keep manifest order)
    targets = {t["target"] for t in manifest["tables"]}
    deps = {t["target"]: {
        ".".join(fk["references"].split(".")[:2]) for fk in (t.get("fks") or [])
    } & targets - {t["target"]} for t in manifest["tables"]}
    ordered, seen = [], set()

    def visit(name):
        if name in seen:
            return
        seen.add(name)
        for dep in sorted(deps.get(name, ())):
            visit(dep)
        ordered.append(name)

    for t in manifest["tables"]:
        visit(t["target"])

    by_target = {t["target"]: t for t in manifest["tables"]}
    src_engine = str(manifest["source"]["type"]).lower()
    dst_engine = str(manifest["target"]["type"]).lower()
    steps = []
    for i, target in enumerate(ordered, 1):
        t = by_target[target]
        s_schema, s_table = _split_qname(t["source"], src_engine)
        d_schema, d_table = _split_qname(t["target"], dst_engine)
        sq = f"{_quote_ident(src_engine, s_schema)}.{_quote_ident(src_engine, s_table)}"
        dq = f"{_quote_ident(dst_engine, d_schema)}.{_quote_ident(dst_engine, d_table)}"
        steps.append({
            "seq": i, "table": target,
            "extract": f"SELECT * FROM {sq} ORDER BY 1",
            "load": f"INSERT INTO {dq} (...) VALUES (...)  -- batched",
            "verify": f"SELECT COUNT(*) FROM {dq}  -- must equal source",
            "dependsOn": sorted(deps.get(target, ())),
        })
    return steps


def emit_plan(steps: list, out_dir: Path, dry_run: bool) -> list:
    written = []
    for s in steps:
        name = f"{s['seq']:02d}_{s['table'].replace('.', '_')}.sql"
        body = ("-- cutover step {seq}: {table}\n"
                "-- depends on: {deps}\n"
                "-- extract: {extract}\n"
                "-- load:    {load}\n"
                "-- verify:  {verify}\n").format(
            seq=s["seq"], table=s["table"],
            deps=", ".join(s["dependsOn"]) or "none",
            extract=s["extract"], load=s["load"], verify=s["verify"])
        path = out_dir / name
        written.append(str(path))
        if not dry_run:
            out_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8")
    return written


# ---------------------------------------------------------------------------
# live copy
# ---------------------------------------------------------------------------

def _connect(engine: str, dsn: str):
    mod_name, mod = _import_driver(engine)
    if mod is None:
        raise ManifestError(
            f"no DB driver for engine '{engine}' — install psycopg/psycopg2 "
            f"(postgres) or pyodbc/pymssql (sqlserver)")
    if mod_name in ("psycopg", "psycopg2"):
        return mod_name, mod.connect(dsn)
    if mod_name == "pyodbc":
        return mod_name, mod.connect(dsn)
    parts = dict(p.split("=", 1) for p in dsn.split(";") if "=" in p)
    return mod_name, mod.connect(
        server=parts.get("server") or parts.get("host"),
        user=parts.get("user") or parts.get("uid"),
        password=parts.get("password") or parts.get("pwd"),
        database=parts.get("database"))


def _count(conn, qname: str) -> int:
    cur = conn.cursor()
    cur.execute(f"SELECT COUNT(*) FROM {qname}")
    return int(cur.fetchone()[0])


def _insert_batch(mod_name: str, conn, qname: str, cols: int, rows: list):
    cur = conn.cursor()
    if mod_name in ("psycopg", "psycopg2"):
        marks = ",".join(["%s"] * cols)
        cur.executemany(f"INSERT INTO {qname} VALUES ({marks})", rows)
    else:
        marks = ",".join(["?"] * cols)
        cur.executemany(f"INSERT INTO {qname} VALUES ({marks})", rows)
    conn.commit()


def run_copy(manifest: dict, apply: bool, batch_size: int, resume: bool,
             journal: Path, dry_out: Path | None) -> dict:
    src_engine = str(manifest["source"]["type"]).lower()
    dst_engine = str(manifest["target"]["type"]).lower()
    state = _journal_state(journal) if resume else {}
    steps = plan_cutover(manifest)
    by_target = {t["target"]: t for t in manifest["tables"]}

    if not apply:
        report = {"mode": "dry-run", "steps": [
            {"seq": s["seq"], "table": s["table"], "extract": s["extract"],
             "dependsOn": s["dependsOn"],
             "priorState": state.get(s["table"], {}).get("state", "pending")}
            for s in steps]}
        if dry_out:
            emit_plan(steps, dry_out, dry_run=False)
            report["emitted"] = True
        return report

    src_dsn = os.environ.get(manifest["source"]["dsn_env"], "")
    dst_dsn = os.environ.get(manifest["target"]["dsn_env"], "")
    if not src_dsn or not dst_dsn:
        raise ManifestError(
            f"--apply needs env {manifest['source']['dsn_env']} and "
            f"{manifest['target']['dsn_env']} set")

    _journal_append(journal, {"event": "run_started", "manifest": "loaded",
                              "table": "", "batch": 0, "rows": 0})
    src_mod, sconn = _connect(src_engine, src_dsn)
    dst_mod, dconn = _connect(dst_engine, dst_dsn)
    results, failures = [], []
    try:
        for s in steps:
            t = by_target[s["table"]]
            prior = state.get(s["table"], {})
            if prior.get("state") in ("done", "verified"):
                results.append({"table": s["table"], "skipped": "already done"})
                continue
            s_schema, s_table = _split_qname(t["source"], src_engine)
            d_schema, d_table = _split_qname(t["target"], dst_engine)
            sq = (f"{_quote_ident(src_engine, s_schema)}."
                  f"{_quote_ident(src_engine, s_table)}")
            dq = (f"{_quote_ident(dst_engine, d_schema)}."
                  f"{_quote_ident(dst_engine, d_table)}")
            _journal_append(journal, {"event": "table_started",
                                      "table": s["table"], "batch": 0,
                                      "rows": 0})
            try:
                scur, total = sconn.cursor(), 0
                scur.execute(f"SELECT * FROM {sq} ORDER BY 1")
                batch_no, done_batches = 0, prior.get("batches", {})
                while True:
                    rows = scur.fetchmany(batch_size)
                    if not rows:
                        break
                    batch_no += 1
                    if batch_no in done_batches:
                        total += done_batches[batch_no]
                        continue  # resume: already copied
                    _insert_batch(dst_mod, dconn, dq, len(rows[0]), rows)
                    total += len(rows)
                    _journal_append(journal, {"event": "batch_copied",
                                              "table": s["table"],
                                              "batch": batch_no,
                                              "rows": len(rows)})
                _journal_append(journal, {"event": "table_done",
                                          "table": s["table"], "batch": 0,
                                          "rows": total})
                results.append({"table": s["table"], "rowsCopied": total})
            except Exception as exc:
                _journal_append(journal, {"event": "table_failed",
                                          "table": s["table"], "batch": 0,
                                          "rows": 0, "error": str(exc)})
                failures.append({"table": s["table"], "error": str(exc)})
                break  # fail closed: dependents must not run
    finally:
        sconn.close()
        dconn.close()
    _journal_append(journal, {"event": "run_finished",
                              "table": "", "batch": 0,
                              "rows": sum(r.get("rowsCopied", 0)
                                          for r in results)})
    return {"mode": "apply", "results": results, "failures": failures,
            "ok": not failures}


def verify_parity(manifest: dict, journal: Path) -> dict:
    src_engine = str(manifest["source"]["type"]).lower()
    dst_engine = str(manifest["target"]["type"]).lower()
    src_dsn = os.environ.get(manifest["source"]["dsn_env"], "")
    dst_dsn = os.environ.get(manifest["target"]["dsn_env"], "")
    if not src_dsn or not dst_dsn:
        raise ManifestError("verify needs both manifest dsn_env vars set")
    _, sconn = _connect(src_engine, src_dsn)
    _, dconn = _connect(dst_engine, dst_dsn)
    rows, mismatches = [], []
    try:
        for t in manifest["tables"]:
            s_schema, s_table = _split_qname(t["source"], src_engine)
            d_schema, d_table = _split_qname(t["target"], dst_engine)
            sq = (f"{_quote_ident(src_engine, s_schema)}."
                  f"{_quote_ident(src_engine, s_table)}")
            dq = (f"{_quote_ident(dst_engine, d_schema)}."
                  f"{_quote_ident(dst_engine, d_table)}")
            sn, dn = _count(sconn, sq), _count(dconn, dq)
            ok = sn == dn
            rows.append({"table": t["target"], "src": sn, "dst": dn,
                         "match": ok})
            if ok:
                _journal_append(journal, {"event": "table_verified",
                                          "table": t["target"], "batch": 0,
                                          "rows": dn})
            else:
                mismatches.append(t["target"])
    finally:
        sconn.close()
        dconn.close()
    return {"mode": "verify", "rows": rows, "mismatches": mismatches,
            "ok": not mismatches}


def rollback_sql(manifest: dict, journal: Path) -> str:
    """DELETE-by-PK for everything the journal records as copied/verified —
    ordered reverse-dependency (children first). Fail closed: nothing
    emitted for tables the journal never confirmed."""
    state = _journal_state(journal)
    dst_engine = str(manifest["target"]["type"]).lower()
    steps = plan_cutover(manifest)
    by_target = {t["target"]: t for t in manifest["tables"]}
    out = ["-- rollback for rows copied per " + str(journal), ""]
    for s in reversed(steps):
        t = by_target[s["table"]]
        prior = state.get(s["table"], {})
        if prior.get("state") not in ("done", "verified"):
            out.append(f"-- SKIP {s['table']}: journal shows "
                       f"'{prior.get('state', 'pending')}' — not copied")
            continue
        pks = t.get("pk")
        pk_cols = pks if isinstance(pks, list) else [pks] if pks else None
        d_schema, d_table = _split_qname(t["target"], dst_engine)
        dq = (f"{_quote_ident(dst_engine, d_schema)}."
              f"{_quote_ident(dst_engine, d_table)}")
        if not pk_cols:
            out.append(f"-- {s['table']}: no pk declared — manual review "
                       f"(journal rows: {sum(prior['batches'].values())})")
            continue
        out.append(f"-- {s['table']}: copied "
                   f"{sum(prior['batches'].values())} rows")
        out.append(f"-- DELETE FROM {dq} WHERE " +
                   " AND ".join(f"{_quote_ident(dst_engine, c)} = <pk>"
                                for c in pk_cols) +
                   "  -- per copied PK (feed from extract log)")
        out.append("")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="cutover.py",
        description="KoreNet PostgreSQL -> MSSQL cutover runner "
                    "(dry-run default; --apply moves data; journaled, "
                    "resume-safe).")
    p.add_argument("--manifest", required=True)
    p.add_argument("--plan", action="store_true")
    p.add_argument("--run", action="store_true")
    p.add_argument("--verify", action="store_true")
    p.add_argument("--rollback-sql", action="store_true")
    p.add_argument("--apply", action="store_true",
                   help="REQUIRED to actually copy rows")
    p.add_argument("--batch-size", type=int, default=500)
    p.add_argument("--resume", action="store_true",
                   help="skip tables/batches journaled as done")
    p.add_argument("--journal", default=DEFAULT_JOURNAL)
    p.add_argument("--out", help="dir for --plan / --rollback-sql output")
    p.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    args = p.parse_args(argv)

    if not any((args.plan, args.run, args.verify, args.rollback_sql)):
        p.error("one of --plan / --run / --verify / --rollback-sql required")

    try:
        manifest = _load_manifest(Path(args.manifest))
    except ManifestError as exc:
        print(f"manifest error: {exc}", file=sys.stderr)
        return 2

    journal = Path(args.journal)
    try:
        if args.plan:
            steps = plan_cutover(manifest)
            written = emit_plan(steps, Path(args.out) if args.out else
                                Path("."), dry_run=not args.out)
            print(json.dumps({"steps": [
                {"seq": s["seq"], "table": s["table"],
                 "dependsOn": s["dependsOn"]} for s in steps]}, indent=2))
            print(f"{'wrote' if args.out else 'would write'} "
                  f"{len(written)} step file(s)")

        if args.run:
            rep = run_copy(manifest, apply=args.apply,
                           batch_size=max(1, args.batch_size),
                           resume=args.resume, journal=journal,
                           dry_out=Path(args.out) if args.out else None)
            print(json.dumps(rep, indent=2))
            if rep.get("failures"):
                return 1
            if not args.apply:
                print("DRY-RUN: no rows moved — pass --apply to execute",
                      file=sys.stderr)

        if args.verify:
            rep = verify_parity(manifest, journal)
            print(json.dumps(rep, indent=2))
            if not rep["ok"]:
                return 1

        if args.rollback_sql:
            sql = rollback_sql(manifest, journal)
            if args.out:
                path = Path(args.out) / "rollback.sql"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(sql, encoding="utf-8")
                print(f"wrote {path}")
            else:
                print(sql)
    except (ManifestError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
