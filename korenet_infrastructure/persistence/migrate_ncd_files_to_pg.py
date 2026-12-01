"""One-shot migration: NCD portal file store -> shared Azure SQL dashboard store.

Reads the NCD portal's PVC-backed JSON/JSONL files and loads them into the
consolidated KoreNetProd Azure SQL database (``KORENET_DASHBOARD_DB`` selects the
schema, default ``korenet_crm``) via
:mod:`korenet_infrastructure.persistence.ncd_dashboard_store`.

Run this ONCE per environment after the NCD portal image gains the SQL
store wiring, from inside (or with the same env/secret as) an NCD pod so that
``KORENET_SQL_CONNECTION_STRING`` and ``DATA_DIR`` are present:

    python -m korenet_infrastructure.persistence.migrate_ncd_files_to_pg

It is idempotent: instruments upsert by ``ncd_id`` and the global registry
upserts by key, so re-running cannot create duplicates. The audit log is
append-only; pass ``--skip-audit`` on a re-run to avoid re-appending audit
lines.

Exit codes: 0 success, 2 no SQL connection string, 3 a source file was
corrupt/unreadable (fail-closed — does not partially migrate silently).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from korenet_infrastructure.persistence import ncd_dashboard_store as store


def _data_dir() -> str:
    return os.environ.get("DATA_DIR", "/data")


def _load_json(path: str):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def migrate(*, skip_audit: bool = False) -> dict:
    data_dir = _data_dir()
    registry_file = os.path.join(data_dir, "ncd_registry.json")
    global_file = os.environ.get(
        "NCD_GLOBAL_REGISTRY_PATH",
        os.path.join(data_dir, "global_isin_registry.json"),
    )
    audit_file = os.path.join(data_dir, "sovereign_audit_log.jsonl")

    summary = {"instruments": 0, "global_registry": False, "audit_events": 0}

    # --- instrument registry --------------------------------------------------
    if os.path.exists(registry_file):
        data = _load_json(registry_file)
        if not isinstance(data, list):
            raise ValueError(f"{registry_file} is not a JSON list")
        store.save_registry(data)
        summary["instruments"] = len(
            [i for i in data if isinstance(i, dict) and i.get("ncd_id")]
        )

    # --- global ISIN registry -------------------------------------------------
    if os.path.exists(global_file):
        payload = _load_json(global_file)
        if isinstance(payload, dict):
            store.save_global_isin_registry(payload)
            summary["global_registry"] = True

    # --- append-only audit log ------------------------------------------------
    if not skip_audit and os.path.exists(audit_file):
        count = 0
        with open(audit_file, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    # A single malformed audit line must not abort the whole
                    # migration, but it must be surfaced loudly.
                    print(
                        json.dumps(
                            {
                                "event": "ncd_migrate_audit_line_skipped",
                                "severity": "MEDIUM",
                                "line_preview": line[:120],
                            }
                        ),
                        file=sys.stderr,
                    )
                    continue
                store.append_audit(record)
                count += 1
        summary["audit_events"] = count

    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate NCD file store to Azure SQL (KoreNetProd)")
    parser.add_argument(
        "--skip-audit",
        action="store_true",
        help="Do not append the audit log (use on idempotent re-runs)",
    )
    args = parser.parse_args()

    if not store.pg_enabled():
        print(
            json.dumps(
                {
                    "event": "ncd_migrate_no_sql",
                    "severity": "HIGH",
                    "message": "KORENET_SQL_CONNECTION_STRING is not set; cannot migrate.",
                }
            ),
            file=sys.stderr,
        )
        return 2

    try:
        summary = migrate(skip_audit=args.skip_audit)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(
            json.dumps(
                {
                    "event": "ncd_migrate_failed",
                    "severity": "HIGH",
                    "error": str(exc),
                }
            ),
            file=sys.stderr,
        )
        return 3

    print(
        json.dumps(
            {
                "event": "ncd_migrate_complete",
                "severity": "INFO",
                "database": store.dashboard_database_name(),
                **summary,
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
