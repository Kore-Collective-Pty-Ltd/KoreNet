"""Migrate legacy ``crm.ncd_instrument_registry`` rows into the authoritative NCD store.

The October 2026 cutover moved the NCD portal onto the tenant-scoped
``ncd.Documents`` store (``ncd_sql_store``) but never carried the legacy
certified registry across, so the portal only shows instruments issued after
the cutover. This tool plans and (optionally) performs that carry-over.

Dry run is the default and is read-only. ``--apply`` is gated: it requires the
exact runbook confirmation phrase in ``NCD_LEGACY_MIGRATION_CONFIRM`` and
refuses while the NCD event outbox is enabled (migrated records are history,
not new issuances, and must not fan out as new events). Records whose
identifiers are shared with another legacy record, or already locked by a live
record, are never migrated automatically; they are reported for an owner
decision. Every insert goes through ``NcdSqlStore.change`` so identifier locks
and revisions are enforced exactly as for portal writes.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Callable, Iterable

RUNBOOK_ID = "RB-NCD-LEGACY-REGISTRY-MIGRATION-001"
CONFIRMATION_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
IDENTIFIER_FIELDS = ("instrument_kore_id", "isin", "cusip", "cins", "uetr")
REVISION_OPERATION = "LEGACY_REGISTRY_MIGRATION"


def plan_migration(
    legacy: Iterable[tuple[str, dict, int]],
    live_ids: set[str],
    live_identifiers: dict[tuple[str, str], str],
) -> dict[str, Any]:
    """Partition legacy rows into migratable, already-present and blocked sets."""
    rows = list(legacy)
    owners: dict[tuple[str, str], set[str]] = defaultdict(set)
    for ncd_id, document, _ in rows:
        for field in IDENTIFIER_FIELDS:
            value = document.get(field)
            if value:
                owners[(field, str(value))].add(ncd_id)

    blocked: dict[str, list[str]] = defaultdict(list)
    for ncd_id, document, _ in rows:
        if document.get("ncd_id") != ncd_id:
            blocked[ncd_id].append("ncd_id_mismatch")
        if not document.get("instrument_kore_id"):
            blocked[ncd_id].append("missing_instrument_kore_id")
        for field in IDENTIFIER_FIELDS:
            value = document.get(field)
            if not value:
                continue
            key = (field, str(value))
            if len(owners[key]) > 1:
                blocked[ncd_id].append(f"duplicate_legacy_{field}")
            holder = live_identifiers.get(key)
            if holder is not None and holder != ncd_id:
                blocked[ncd_id].append(f"live_{field}_collision")

    present = sorted(ncd_id for ncd_id, _, _ in rows if ncd_id in live_ids)
    migratable = [
        (ncd_id, document, position)
        for ncd_id, document, position in rows
        if ncd_id not in live_ids and ncd_id not in blocked
    ]
    return {
        "legacyCount": len(rows),
        "liveCount": len(live_ids),
        "alreadyPresent": present,
        "migratable": migratable,
        "blocked": {key: sorted(set(value)) for key, value in sorted(blocked.items())},
    }


def apply_migration(
    store: Any,
    migratable: list[tuple[str, dict, int]],
    *,
    actor: str,
    correlation_id: str,
) -> dict[str, Any]:
    inserted: list[str] = []
    failed: dict[str, str] = {}
    for ncd_id, document, position in migratable:
        try:
            store.change(
                "dashboard",
                ncd_id,
                document,
                operation="INSERT",
                position=position,
                actor=actor,
                revision_operation=REVISION_OPERATION,
                revision_id=str(uuid.uuid5(uuid.UUID(correlation_id), ncd_id)),
            )
            inserted.append(ncd_id)
        except Exception as exc:  # reported per record, never swallowed
            failed[ncd_id] = f"{type(exc).__name__}: {exc}"
    return {"inserted": inserted, "failed": failed}


def run(
    *,
    store: Any,
    fetch_legacy: Callable[[], list[tuple[str, dict, int]]],
    fetch_live_identifiers: Callable[[], dict[tuple[str, str], str]],
    outbox_enabled: Callable[[], bool],
    apply: bool,
    confirmation: str,
    actor: str,
    correlation_id: str,
) -> dict[str, Any]:
    live_ids = {document["ncd_id"] for document in store.load_registry()}
    plan = plan_migration(fetch_legacy(), live_ids, fetch_live_identifiers())
    report: dict[str, Any] = {
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "generatedAtUtc": datetime.now(timezone.utc).isoformat(),
        "mode": "APPLY" if apply else "DRY_RUN",
        "legacyCount": plan["legacyCount"],
        "liveCountBefore": plan["liveCount"],
        "alreadyPresent": len(plan["alreadyPresent"]),
        "migratable": len(plan["migratable"]),
        "blockedCount": len(plan["blocked"]),
        "blocked": plan["blocked"],
    }
    if not apply:
        return report
    if confirmation != CONFIRMATION_PHRASE:
        raise PermissionError(f"Exact confirmation required: {CONFIRMATION_PHRASE}")
    if outbox_enabled():
        raise RuntimeError(
            "Refusing legacy migration while the NCD event outbox is enabled"
        )
    report.update(
        apply_migration(
            store, plan["migratable"], actor=actor, correlation_id=correlation_id
        )
    )
    report["liveCountAfter"] = len(store.load_registry())
    return report


def _from_environment() -> dict[str, Callable[..., Any]]:
    import ncd_sql_store

    from korenet_infrastructure.persistence import ncd_event_outbox

    store = ncd_sql_store.from_env()

    def fetch_legacy() -> list[tuple[str, dict, int]]:
        with store.transaction() as cursor:
            rows = cursor.execute(
                "SELECT ncd_id, instrument, position FROM crm.ncd_instrument_registry "
                "ORDER BY position, created_at"
            ).fetchall()
        return [(row[0], json.loads(row[1]), int(row[2])) for row in rows]

    def fetch_live_identifiers() -> dict[tuple[str, str], str]:
        with store.transaction() as cursor:
            rows = cursor.execute(
                "SELECT Kind, Value, RecordId FROM ncd.Identifiers WHERE TenantId=?",
                store.tenant,
            ).fetchall()
        return {(row[0], row[1]): row[2] for row in rows}

    return {
        "store": store,
        "fetch_legacy": fetch_legacy,
        "fetch_live_identifiers": fetch_live_identifiers,
        "outbox_enabled": ncd_event_outbox.enabled,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--actor", default=os.environ.get("NCD_MIGRATION_ACTOR", ""))
    parser.add_argument("--correlation-id", default=str(uuid.uuid4()))
    args = parser.parse_args(argv)
    if args.apply and "@" not in args.actor:
        parser.error("--apply requires --actor <approver email>")
    report = run(
        **_from_environment(),
        apply=args.apply,
        confirmation=os.environ.get("NCD_LEGACY_MIGRATION_CONFIRM", ""),
        actor=args.actor or "dry-run",
        correlation_id=str(uuid.UUID(args.correlation_id)),
    )
    json.dump(report, sys.stdout, indent=2, sort_keys=True)
    sys.stdout.write("\n")
    return 1 if report.get("failed") else 0


if __name__ == "__main__":
    raise SystemExit(main())
