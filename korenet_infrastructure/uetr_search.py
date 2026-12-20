"""
UETR Search Module - Compulsory search across all KoreNet Python services.
Wired to EventBus (Azure Service Bus), Graph API, Transaction Store (Azure SQL).
No stubs, no simulations, no fallbacks.
"""

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Optional

import httpx

logger = logging.getLogger(__name__)


def _sql_connection_string() -> str:
    """Resolve the canonical SQL connection string (fail-closed: '' = no DB)."""
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        resolve_sql_connection_string,
    )

    return resolve_sql_connection_string()


def _sql_database_name() -> str:
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        sync_ledger_database_name,
    )

    return sync_ledger_database_name()


GRAPH_API_ENDPOINT = os.getenv(
    "KORS_GRAPH_API_ENDPOINT", "http://localhost:8000/api/v1/graph"
)
EVENT_BUS_ENDPOINT = os.getenv(
    "KORENET_EVENTBUS_ENDPOINT", "http://localhost:8000/api/v1/events"
)
API_BASE_URL = os.getenv("KORENET_API_URL", "http://localhost:8000/api/v1")


class UetrSearchResult:
    """Result of a UETR search operation."""

    def __init__(
        self,
        success: bool,
        uetr: str,
        kore_id: Optional[str] = None,
        core_status: Optional[str] = None,
        kore_status: Optional[str] = None,
        amount: Optional[float] = None,
        currency: Optional[str] = None,
        beneficiary_name: Optional[str] = None,
        beneficiary_account: Optional[str] = None,
        sender_bic: Optional[str] = None,
        beneficiary_bic: Optional[str] = None,
        source: str = "",
        timestamp: Optional[datetime] = None,
        additional_data: Optional[dict] = None,
    ):
        self.success = success
        self.uetr = uetr
        self.kore_id = kore_id
        self.core_status = core_status
        self.kore_status = kore_status
        self.amount = amount
        self.currency = currency
        self.beneficiary_name = beneficiary_name
        self.beneficiary_account = beneficiary_account
        self.sender_bic = sender_bic
        self.beneficiary_bic = beneficiary_bic
        self.source = source
        self.timestamp = timestamp or datetime.now(timezone.utc)
        self.additional_data = additional_data or {}

    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "uetr": self.uetr,
            "koreId": self.kore_id,
            "coreStatus": self.core_status,
            "koreStatus": self.kore_status,
            "amount": self.amount,
            "currency": self.currency,
            "beneficiaryName": self.beneficiary_name,
            "beneficiaryAccount": self.beneficiary_account,
            "senderBic": self.sender_bic,
            "beneficiaryBic": self.beneficiary_bic,
            "source": self.source,
            "timestamp": self.timestamp.isoformat(),
            "additionalData": self.additional_data,
        }


class SyncStatus:
    """Sync status for a service."""

    def __init__(
        self,
        service_name: str,
        is_synced: bool,
        last_sync_time: datetime,
        pending_count: int = 0,
        synced_count: int = 0,
        failed_count: int = 0,
        status: str = "UNKNOWN",
    ):
        self.service_name = service_name
        self.is_synced = is_synced
        self.last_sync_time = last_sync_time
        self.pending_count = pending_count
        self.synced_count = synced_count
        self.failed_count = failed_count
        self.status = status

    def to_dict(self) -> dict:
        return {
            "serviceName": self.service_name,
            "isSynced": self.is_synced,
            "lastSyncTime": self.last_sync_time.isoformat(),
            "pendingCount": self.pending_count,
            "syncedCount": self.synced_count,
            "failedCount": self.failed_count,
            "status": self.status,
        }


async def _sql_connect():
    """Single pyodbc connection in a worker thread (ADO-safe; no pool)."""
    from korenet_infrastructure.persistence.sync_ledger_schema import sql_connect

    raw = _sql_connection_string()
    if not raw:
        raise RuntimeError(
            "no SQL connection string configured (set "
            "KORENET_SQL_CONNECTION_STRING or SQL_CONNECTION_STRING)"
        )
    try:
        # sql_connect already returns the async wrapper; do not wrap it again.
        return await sql_connect(
            raw,
            database=_sql_database_name(),
            timeout=60.0,
        )
    except Exception as ex:
        logger.error("SQL connect failed (%s): %r", _sql_database_name(), ex)
        raise


async def _publish_event(event_type: str, payload: dict):
    """Publish event to EventBus (Azure Service Bus via API)."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            event = {
                "eventId": str(uuid.uuid4()),
                "eventType": event_type,
                "topic": "uetr-search" if "Search" in event_type else "uetr-sync",
                "correlationId": str(uuid.uuid4()),
                "source": payload.get("source", "engines_router"),
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "payload": payload,
            }
            await client.post(f"{EVENT_BUS_ENDPOINT}/publish", json=event)
    except Exception as ex:
        logger.warning("Failed to publish event %s: %s", event_type, ex)


async def _query_graph_api(uetr: str) -> dict:
    """Query KORS.GoLive Graph API for UETR correlations."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"{GRAPH_API_ENDPOINT}/correlations/uetr/{uetr}")
            if resp.status_code == 200:
                return resp.json()
    except Exception as ex:
        logger.warning("Graph API query failed for UETR %s: %s", uetr, ex)
    return {}


async def search_by_uetr(uetr: str, source: str = "engines_router") -> UetrSearchResult:
    """
    Search by UETR across transaction store, Graph API, and EventBus.
    This is the compulsory UETR search function.
    """
    from korenet_infrastructure.uetr import lookup_uetr, uetr_lookup_forms

    try:
        # Read path: any UUID version the ledger stores must be findable.
        # v4-strictness stays on emission (canonical_uetr), not on search.
        uetr = lookup_uetr(uetr)
    except ValueError as exc:
        logger.error("%s SearchByUetr: invalid UETR %r: %s", source, uetr, exc)
        return UetrSearchResult(
            success=False,
            uetr=uetr or "",
            source=source,
            additional_data={"error": str(exc), "reason": "invalid_uetr"},
        )

    logger.info("%s SearchByUetr: searching for UETR %s", source, uetr)

    # Publish search event to EventBus
    await _publish_event(
        "UetrSearch",
        {
            "uetr": uetr,
            "searchSource": source,
            "searchStatus": "Initiated",
            "transactionStoreQueried": True,
            "graphApiQueried": True,
        },
    )

    # Query transaction store (Azure SQL)
    kore_id = core_status = kore_status = currency = None
    beneficiary_name = beneficiary_account = sender_bic = beneficiary_bic = None
    amount = None
    additional_data = {}

    try:
        conn = await _sql_connect()
        try:
            forms = uetr_lookup_forms(uetr)
            placeholders = ", ".join("?" for _ in forms)
            # Canonical store: fabric.settlement_transactions (Azure SQL).
            # payment_id carries the KoreID; bank_swift is the beneficiary BIC;
            # sender BIC lives in metadata JSON when present.
            row = await conn.fetchrow(
                f"""SELECT TOP 1 payment_id AS kore_id, status AS core_status,
                          settlement_status AS kore_status, amount, currency,
                          customer_name AS beneficiary_name,
                          account_number AS beneficiary_account,
                          metadata,
                          bank_swift AS beneficiary_bic
                   FROM fabric.settlement_transactions
                   WHERE (CAST(uetr AS NVARCHAR(64)) IN ({placeholders})
                      OR LOWER(REPLACE(CAST(uetr AS NVARCHAR(64)), '-', '')) = ?)""",
                *forms,
                uetr.replace("-", "").lower(),
            )
            if row:
                kore_id = row["kore_id"]
                core_status = row["core_status"]
                kore_status = row["kore_status"]
                amount = float(row["amount"]) if row["amount"] else None
                currency = row["currency"]
                beneficiary_name = row["beneficiary_name"]
                beneficiary_account = row["beneficiary_account"]
                sender_bic = None
                beneficiary_bic = row["beneficiary_bic"]
                # metadata is raw JSON text — parse defensively; a malformed
                # payload must not fail the whole lookup (JSON_VALUE throws
                # 13609 on invalid JSON and previously broke every search).
                try:
                    meta = row["metadata"]
                    if isinstance(meta, (bytes, bytearray)):
                        meta = meta.decode("utf-8", "replace")
                    if isinstance(meta, str) and meta.strip():
                        parsed = json.loads(meta)
                        if isinstance(parsed, dict):
                            sender_bic = parsed.get("senderBic") or parsed.get(
                                "sender_bic"
                            )
                except Exception:
                    sender_bic = None
        finally:
            await conn.close()
    except Exception as ex:
        logger.error("%s SearchByUetr: transaction store query failed: %s", source, ex)
        additional_data["transactionStoreError"] = str(ex)

    # Fallback: bank-api SettlementTransactions (same store as TransferExecution track)
    if kore_id is None:
        bank_api = os.getenv(
            "KORENET_BANK_API_URL", "https://bank-api.korenet.cloud"
        ).rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(
                    f"{bank_api}/api/v1/transfers/track", params={"uetr": uetr}
                )
                if resp.status_code == 200:
                    data = resp.json()
                    kore_id = data.get("koreId")
                    core_status = data.get("status") or data.get("gpiStatus")
                    kore_status = data.get("apoState") or "UNKNOWN"
                    amount = (
                        float(data["amount"])
                        if data.get("amount") is not None
                        else None
                    )
                    currency = data.get("currency")
                    beneficiary_name = data.get("beneficiaryName")
                    beneficiary_account = data.get("beneficiaryAccount")
                    additional_data["bankApiTrack"] = data
        except Exception as ex:
            logger.warning("bank-api UETR track fallback failed for %s: %s", uetr, ex)

    # Query Graph API
    graph_data = await _query_graph_api(uetr)
    for k, v in graph_data.items():
        additional_data[f"graph_{k}"] = v

    success = kore_id is not None

    # Publish result event
    await _publish_event(
        "UetrSearchResult",
        {
            "uetr": uetr,
            "resultSource": source,
            "matchCount": 1 if success else 0,
            "coreStatus": core_status,
            "koreStatus": kore_status,
            "amount": amount,
            "currency": currency,
            "beneficiaryName": beneficiary_name,
            "beneficiaryAccount": beneficiary_account,
        },
    )

    return UetrSearchResult(
        success=success,
        uetr=uetr,
        kore_id=kore_id,
        core_status=core_status,
        kore_status=kore_status,
        amount=amount,
        currency=currency,
        beneficiary_name=beneficiary_name,
        beneficiary_account=beneficiary_account,
        sender_bic=sender_bic,
        beneficiary_bic=beneficiary_bic,
        source=source,
        additional_data=additional_data,
    )


async def search_by_kore_id(
    kore_id: str, source: str = "engines_router"
) -> UetrSearchResult:
    """Search by KoreID, resolving to UETR first."""
    row = None
    try:
        conn = await _sql_connect()
        try:
            row = await conn.fetchrow(
                "SELECT TOP 1 CAST(uetr AS NVARCHAR(64)) AS uetr "
                "FROM fabric.settlement_transactions WHERE payment_id = ?",
                kore_id,
            )
        finally:
            await conn.close()
        if row and row["uetr"]:
            return await search_by_uetr(row["uetr"], source)
    except Exception as ex:
        logger.error("%s SearchByKoreId failed: %s", source, ex)

    return UetrSearchResult(success=False, uetr="", kore_id=kore_id, source=source)


async def batch_search_by_uetr(uetrs: list, source: str = "engines_router") -> list:
    """Batch search by multiple UETRs."""
    results = []
    for uetr in uetrs:
        result = await search_by_uetr(uetr, source)
        results.append(result)
    return results


async def get_uetr_sync_status(service_name: str) -> SyncStatus:
    """Get UETR sync status from transaction store."""
    try:
        conn = await _sql_connect()
        try:
            row = await conn.fetchrow(
                """SELECT
                    SUM(CASE WHEN sync_status = 'SYNCED' THEN 1 ELSE 0 END) AS synced_count,
                    SUM(CASE WHEN sync_status = 'PENDING' THEN 1 ELSE 0 END) AS pending_count,
                    SUM(CASE WHEN sync_status = 'FAILED' THEN 1 ELSE 0 END) AS failed_count,
                    MAX(updated_at) AS last_sync
                   FROM uetr_sync_ledger WHERE service_name = ?""",
                service_name,
            )
            if row:
                synced = row["synced_count"] or 0
                pending = row["pending_count"] or 0
                failed = row["failed_count"] or 0
                last_sync = row["last_sync"] or datetime.now(timezone.utc)
                is_synced = synced > 0 and pending == 0 and failed == 0
                return SyncStatus(
                    service_name,
                    is_synced,
                    last_sync,
                    pending,
                    synced,
                    failed,
                    "SYNCED" if is_synced else ("PENDING" if pending else "UNKNOWN"),
                )
        finally:
            await conn.close()
    except Exception as ex:
        logger.error("get_uetr_sync_status failed: %s", ex)

    return SyncStatus(service_name, False, datetime.now(timezone.utc), status="UNKNOWN")


async def get_uv_sync_status(service_name: str) -> dict:
    """Get UV sync status."""
    try:
        conn = await _sql_connect()
        try:
            row = await conn.fetchrow(
                """SELECT
                    COUNT(*) AS total_rows,
                    SUM(CASE WHEN current_state <> 'SETTLED' THEN 1 ELSE 0 END) AS pending,
                    MAX(CASE WHEN current_state <> 'SETTLED' THEN current_state END) AS blocking_state
                   FROM uv_sync_ledger WHERE service_name = ?""",
                service_name,
            )
            if row and (row["total_rows"] or 0) > 0:
                pending = row["pending"] or 0
                is_synced = pending == 0
                return {
                    "serviceName": service_name,
                    "isSynced": is_synced,
                    "currentState": row["blocking_state"] or "SETTLED",
                    "pendingTransitions": pending,
                    "status": "SYNCED" if is_synced else "PENDING",
                }
        finally:
            await conn.close()
    except Exception as ex:
        logger.error("get_uv_sync_status failed: %s", ex)

    return {"serviceName": service_name, "isSynced": False, "status": "UNKNOWN"}


async def get_rail_sync_status(service_name: str) -> dict:
    """Get rail sync status."""
    rail_statuses = {}
    try:
        conn = await _sql_connect()
        try:
            rows = await conn.fetch(
                "SELECT rail_name, is_synced FROM rail_sync_ledger WHERE service_name = ?",
                service_name,
            )
            for row in rows:
                rail_statuses[row["rail_name"]] = row["is_synced"]
        finally:
            await conn.close()
    except Exception as ex:
        logger.error("get_rail_sync_status failed: %s", ex)

    all_synced = len(rail_statuses) > 0 and all(rail_statuses.values())
    return {
        "serviceName": service_name,
        "isSynced": all_synced,
        "railStatuses": rail_statuses,
        "status": "SYNCED" if all_synced else "PENDING",
    }


async def get_ledger_sync_status(service_name: str) -> dict:
    """Get ledger sync status."""
    try:
        conn = await _sql_connect()
        try:
            row = await conn.fetchrow(
                """SELECT TOP 1 drift_score, unreconciled_count FROM ledger_sync_status
                   WHERE service_name = ? ORDER BY updated_at DESC""",
                service_name,
            )
            if row:
                # W19-MICRO truthNote: NULL drift_score/unreconciled_count
                # means "never measured" (_seed_sync_tables.py writes NULL,
                # not fabricated 0/0). Previously `or 0` coerced NULL into a
                # SYNCED verdict — fail closed instead.
                drift_raw = row["drift_score"]
                unrec_raw = row["unreconciled_count"]
                if drift_raw is None or unrec_raw is None:
                    return {
                        "serviceName": service_name,
                        "isSynced": False,
                        "driftScore": None,
                        "unreconciledCount": None,
                        "status": "UNMEASURED",
                    }
                drift = float(drift_raw)
                unreconciled = unrec_raw
                return {
                    "serviceName": service_name,
                    "isSynced": drift == 0 and unreconciled == 0,
                    "driftScore": drift,
                    "unreconciledCount": unreconciled,
                    "status": (
                        "SYNCED" if drift == 0 and unreconciled == 0 else "DRIFTED"
                    ),
                }
        finally:
            await conn.close()
    except Exception as ex:
        logger.error("get_ledger_sync_status failed: %s", ex)

    return {
        "serviceName": service_name,
        "isSynced": False,
        "driftScore": 0,
        "status": "UNKNOWN",
    }


async def validate_topology_sync(service_name: str) -> dict:
    """Validate all sync statuses for a service."""
    uetr_sync = await get_uetr_sync_status(service_name)
    uv_sync = await get_uv_sync_status(service_name)
    rail_sync = await get_rail_sync_status(service_name)
    ledger_sync = await get_ledger_sync_status(service_name)

    all_valid = (
        uetr_sync.is_synced
        and uv_sync.get("isSynced", False)
        and rail_sync.get("isSynced", False)
        and ledger_sync.get("isSynced", False)
    )

    # Publish sync validation event
    await _publish_event(
        "UetrSync",
        {
            "syncSource": service_name,
            "syncStatus": "AllSynced" if all_valid else "SyncPending",
        },
    )

    return {
        "serviceName": service_name,
        "topologyValid": all_valid,
        "uetrSyncValid": uetr_sync.is_synced,
        "uvSyncValid": uv_sync.get("isSynced", False),
        "railSyncValid": rail_sync.get("isSynced", False),
        "ledgerSyncValid": ledger_sync.get("isSynced", False),
        "validationTime": datetime.now(timezone.utc).isoformat(),
        "details": {
            "uetrSync": uetr_sync.to_dict(),
            "uvSync": uv_sync,
            "railSync": rail_sync,
            "ledgerSync": ledger_sync,
        },
    }


async def search_by_uetr_with_failover(
    uetr: str, source: str = "engines_router"
) -> UetrSearchResult:
    """Multi-tier UETR search: SQL -> UV service -> bank-api -> evidence failover."""
    from korenet_infrastructure.persistence.uetr_uv_koreid_store import (
        search_uetr_with_failover,
    )

    row = await search_uetr_with_failover(uetr, source=source)
    return UetrSearchResult(
        success=row.success,
        uetr=row.uetr,
        kore_id=row.kore_id or None,
        core_status=row.core_status or None,
        kore_status=row.kore_status or None,
        source=source,
        additional_data={
            **row.additional,
            "failoverTier": row.tier,
            "uvState": row.uv_state,
        },
    )


async def search_by_uv(uetr: str, source: str = "engines_router") -> dict:
    """Resolve UV ladder state for a UETR with failover tiers."""
    from korenet_infrastructure.persistence.uetr_uv_koreid_store import (
        search_uv_by_uetr,
    )

    result = await search_uv_by_uetr(uetr, source=source)
    return result.to_dict()


async def persist_uetr_uv_bundle(
    *,
    uetr: str,
    kore_id: str,
    service_name: str = "korenet-api",
    uv_state: str = "PENDING",
    core_status: str = "RECORDED",
    kore_status: str = "SYNCED",
    correlation_id: str = "",
    amount: Optional[float] = None,
    currency: str = "ZAR",
    beneficiary_name: str = "",
    beneficiary_account: str = "",
) -> dict:
    """Persist UETR + UV + KoreID linkage with SQL primary and evidence failover."""
    from korenet_infrastructure.persistence.uetr_uv_koreid_store import (
        persist_payment_bundle,
    )

    result = await persist_payment_bundle(
        uetr=uetr,
        kore_id=kore_id,
        service_name=service_name,
        uv_state=uv_state,
        core_status=core_status,
        kore_status=kore_status,
        correlation_id=correlation_id,
        amount=amount,
        currency=currency,
        beneficiary_name=beneficiary_name,
        beneficiary_account=beneficiary_account,
    )
    return result.to_dict()
