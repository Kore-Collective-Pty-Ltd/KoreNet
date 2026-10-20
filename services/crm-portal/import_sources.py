"""Read-only SQL Server owner for the five KoreNet CRM import sources."""

from __future__ import annotations

import json
import asyncio
import logging
import os
from datetime import datetime, timezone
from typing import Callable

from import_source_queries import SOURCE_CATALOG
from sqlserver_store import Pool, connection_string

log = logging.getLogger("crm-portal.import-sources")


def missing_source_configuration() -> list[str]:
    return [
        source["environment"]
        for source in SOURCE_CATALOG.values()
        if not os.environ.get(source["environment"], "").strip()
    ]


async def read_import_sources(
    correlation_id: str,
    *,
    tenant_id: str | None = None,
    report_error: Callable[[dict], None] | None = None,
) -> tuple[dict, list[str]]:
    records = {
        name: [] for source in SOURCE_CATALOG.values() for name in source["queries"]
    }
    errors = []
    for source in SOURCE_CATALOG.values():
        pool = None
        try:
            pool = Pool(connection_string(env_name=source["environment"]), max_size=1)
            async with pool.acquire() as connection:
                async with connection.transaction():
                    for name, query in source["queries"].items():
                        if isinstance(query, dict):
                            query = (
                                query["present"]
                                if await connection.fetchval(query["probe"])
                                else query["absent"]
                            )
                        records[name] = await connection.fetch(query)
        except Exception as exc:
            errors.append(
                f'{source["label"]}: SQL Server read failed ({type(exc).__name__})'
            )
            event = {
                "eventType": "crm.import.source.failed",
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "tenantId": tenant_id,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "severity": "HIGH",
                "source": "crm-portal",
                "databaseSource": source["label"],
                "errorType": type(exc).__name__,
            }
            log.error(json.dumps(event))
            if report_error is not None:
                await asyncio.to_thread(report_error, event)
        finally:
            if pool is not None:
                await pool.close()
    return records, errors
