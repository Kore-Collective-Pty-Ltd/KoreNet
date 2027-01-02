"""Run the payments convergence reconciler and publish the result.

The reconciler in :mod:`payments_convergence` computes drift across the four
payment stores, but nothing ever ran it: ``to_events()`` was called only by
tests, so divergence was calculated and discarded. This is the entrypoint that
makes it reachable.

Read-only. It runs four SELECTs, publishes what it found, and writes nothing to
any payment store.

    python -m korenet_infrastructure.reconciliation.run_payments_convergence
    python -m korenet_infrastructure.reconciliation.run_payments_convergence --dry-run

``--dry-run`` prints the events instead of publishing, so the reconciler can be
inspected without a broker.

Exit codes:
    0  ran and published
    1  could not run (no connection string, DB unreachable, publish failed)
    2  ran, published, and found drift  -- so a scheduler can alert on it
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import uuid

from korenet_infrastructure.reconciliation.payments_convergence import (
    AsyncSqlPaymentStoreReader,
    DriftPublishError,
    publish_report,
    reconcile,
)

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_DRIFT_FOUND = 2


def _connection_string() -> str:
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        resolve_sql_connection_string,
    )

    value = resolve_sql_connection_string()
    if value:
        return value
    raise RuntimeError(
        "No connection string. Set KORENET_SQL_CONNECTION_STRING "
        "(Key Vault via Workload Identity) or SQL_CONNECTION_STRING."
    )


def _event_bus_publisher():
    """Resolve the broker lazily so this module imports offline."""
    from korenet_infrastructure.middleware.event_bus_connector import EventBusConnector

    return EventBusConnector().publish


async def _collect(correlation_id: str):
    from korenet_infrastructure.persistence.sync_ledger_schema import sql_connect

    conn = await sql_connect(_connection_string())
    try:
        reader = AsyncSqlPaymentStoreReader(conn)
        await reader.load(correlation_id=correlation_id)
        return reconcile(reader), list(reader.quarantined)
    finally:
        await conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print events instead of publishing them",
    )
    parser.add_argument("--correlation-id", default=None)
    args = parser.parse_args(argv)

    correlation_id = args.correlation_id or str(uuid.uuid4())

    try:
        report, quarantined = asyncio.run(_collect(correlation_id))
    except Exception as exc:  # noqa: BLE001 - reported, never suppressed
        print(
            json.dumps(
                {
                    "event": "PAYMENT_STORE_CONVERGENCE_FAILED",
                    "correlationId": correlation_id,
                    "error": str(exc),
                },
                indent=2,
            ),
            file=sys.stderr,
        )
        return EXIT_FAILED

    collected: list[dict] = []

    if args.dry_run:
        collected = [
            report.summary_event(correlation_id),
            *report.to_events(correlation_id),
        ]
        collected.extend(q.to_event() for q in quarantined)
        print(json.dumps(collected, indent=2, default=str))
    else:
        try:
            publisher = _event_bus_publisher()
            collected = publish_report(report, publisher, correlation_id)
            for record in quarantined:
                event = record.to_event()
                publisher(event["topic"], event)
                collected.append(event)
        except DriftPublishError as exc:
            print(f"convergence publish failed: {exc}", file=sys.stderr)
            return EXIT_FAILED
        except Exception as exc:  # noqa: BLE001 - reported, never suppressed
            print(f"convergence publish failed: {exc}", file=sys.stderr)
            return EXIT_FAILED

    print(
        json.dumps(
            {
                "correlationId": correlation_id,
                "distinctUetrs": report.distinct_uetrs,
                "reconciledAll": report.reconciled_all,
                "orphanedSingleStore": report.orphaned_single_store,
                "orphanRate": str(report.orphan_rate),
                "driftCount": len(report.drift),
                "quarantined": len(quarantined),
                "eventsEmitted": len(collected),
                "published": not args.dry_run,
            },
            indent=2,
        )
    )

    return EXIT_DRIFT_FOUND if report.drift else EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
