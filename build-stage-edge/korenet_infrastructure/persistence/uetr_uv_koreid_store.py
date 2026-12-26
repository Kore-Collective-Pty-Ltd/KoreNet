# -*- coding: utf-8 -*-
"""UETR + UV persistence with multi-tier failover and KoreID cross-search."""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

from korenet_infrastructure.uetr import canonical_uetr

logger = logging.getLogger(__name__)

VALID_UV_STATES = frozenset(
    {"VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE", "SETTLED", "PENDING"}
)
FAILOVER_ROOT = Path(
    os.getenv(
        "UETR_UV_FAILOVER_DIR",
        str(
            Path(__file__).resolve().parents[2]
            / "artifacts"
            / "uetr_uv_koreid_failover"
        ),
    )
)


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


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


class _AsyncSqlConn:
    """Asyncpg-shaped async facade over a pyodbc connection.

    Methods run in a worker thread via ``asyncio.to_thread``; ``fetch`` and
    ``fetchrow`` return plain dicts keyed by column name.
    """

    def __init__(self, conn) -> None:
        self._conn = conn

    async def execute(self, sql: str, *params):
        import asyncio

        return await asyncio.to_thread(self._execute_sync, sql, params)

    def _execute_sync(self, sql: str, params):
        cur = self._conn.cursor()
        try:
            cur.execute(sql, *params)
            self._conn.commit()
            return cur.rowcount
        except Exception:
            self._conn.rollback()
            raise

    async def fetch(self, sql: str, *params):
        import asyncio

        return await asyncio.to_thread(self._fetch_sync, sql, params)

    def _fetch_sync(self, sql: str, params):
        cur = self._conn.cursor()
        cur.execute(sql, *params)
        cols = [c[0] for c in cur.description] if cur.description else []
        return [dict(zip(cols, row)) for row in cur.fetchall()]

    async def fetchrow(self, sql: str, *params):
        rows = await self.fetch(sql, *params)
        return rows[0] if rows else None

    async def close(self):
        import asyncio

        await asyncio.to_thread(self._conn.close)


async def _sql_connect() -> _AsyncSqlConn:
    from korenet_infrastructure.persistence.sync_ledger_schema import sql_connect

    raw = _sql_connection_string()
    if not raw:
        raise RuntimeError(
            "no SQL connection string configured (set "
            "KORENET_SQL_CONNECTION_STRING or SQL_CONNECTION_STRING)"
        )
    conn = await sql_connect(
        raw,
        database=_sql_database_name(),
        timeout=60.0,
    )
    return _AsyncSqlConn(conn)


def _failover_path(kind: str, key: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in key.lower())
    return FAILOVER_ROOT / kind / f"{safe}.json"


def _write_failover(kind: str, key: str, payload: Dict[str, Any]) -> Path:
    path = _failover_path(kind, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {"persistedAt": _utcnow(), **payload}
    path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")
    return path


def _read_failover(kind: str, key: str) -> Optional[Dict[str, Any]]:
    path = _failover_path(kind, key)
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


@dataclass
class PersistResult:
    ok: bool
    tier: str
    uetr: str = ""
    kore_id: str = ""
    uv_state: str = ""
    evidence_path: str = ""
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "tier": self.tier,
            "uetr": self.uetr,
            "koreId": self.kore_id,
            "uvState": self.uv_state,
            "evidencePath": self.evidence_path,
            "error": self.error,
        }


@dataclass
class SearchResult:
    success: bool
    tier: str
    uetr: str = ""
    kore_id: str = ""
    uv_state: str = ""
    core_status: str = ""
    kore_status: str = ""
    source: str = ""
    additional: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "tier": self.tier,
            "uetr": self.uetr,
            "koreId": self.kore_id,
            "uvState": self.uv_state,
            "coreStatus": self.core_status,
            "koreStatus": self.kore_status,
            "source": self.source,
            "additionalData": self.additional,
        }


async def persist_payment_bundle(
    *,
    uetr: str,
    kore_id: str,
    service_name: str = "korenet-api",
    uv_state: str = "SPENDABLE",
    core_status: str = "SETTLED",
    kore_status: str = "SYNCED",
    correlation_id: str = "",
    amount: Optional[float] = None,
    currency: str = "ZAR",
    beneficiary_name: str = "",
    beneficiary_account: str = "",
) -> PersistResult:
    """Persist UETR + UV + KoreID linkage. SQL primary, JSON evidence failover."""
    try:
        uetr_norm = canonical_uetr(uetr)
    except ValueError as exc:
        return PersistResult(ok=False, tier="none", uetr=uetr, error=str(exc))

    if uv_state not in VALID_UV_STATES:
        return PersistResult(
            ok=False,
            tier="none",
            uetr=uetr_norm,
            kore_id=kore_id,
            error=f"invalid uv_state: {uv_state}",
        )

    cid = correlation_id or f"UETR-UV-{uuid.uuid4().hex[:12].upper()}"

    try:
        conn = await _sql_connect()
        try:
            await conn.execute(
                """
                MERGE transactions WITH (HOLDLOCK) AS target
                USING (
                    SELECT ? AS kore_id, ? AS uetr, ? AS status, ? AS core_status,
                           ? AS kore_status, ? AS beneficiary_name,
                           ? AS beneficiary_account, ? AS amount, ? AS currency,
                           ? AS data
                ) AS source
                ON target.kore_id = source.kore_id
                WHEN MATCHED THEN UPDATE SET
                    uetr = source.uetr,
                    status = source.status,
                    core_status = source.core_status,
                    kore_status = source.kore_status,
                    beneficiary_name = source.beneficiary_name,
                    beneficiary_account = source.beneficiary_account,
                    amount = source.amount,
                    currency = source.currency,
                    sync_status = 'SYNCED',
                    updated_at = SYSUTCDATETIME(),
                    data = source.data
                WHEN NOT MATCHED THEN INSERT
                    (kore_id, uetr, status, core_status, kore_status,
                     beneficiary_name, beneficiary_account, amount, currency,
                     sync_status, created_at, updated_at, data)
                    VALUES (source.kore_id, source.uetr, source.status,
                            source.core_status, source.kore_status,
                            source.beneficiary_name, source.beneficiary_account,
                            source.amount, source.currency, 'SYNCED',
                            SYSUTCDATETIME(), SYSUTCDATETIME(), source.data);
                """,
                kore_id,
                uetr_norm,
                core_status,
                core_status,
                kore_status,
                beneficiary_name,
                beneficiary_account,
                amount,
                currency,
                json.dumps({"correlationId": cid, "uvState": uv_state}),
            )
            await conn.execute(
                """
                INSERT INTO uetr_sync_ledger
                    (service_name, uetr, sync_status, correlation_id, updated_at)
                VALUES (?, ?, 'SYNCED', ?, SYSUTCDATETIME())
                """,
                service_name,
                uetr_norm,
                cid,
            )
            await conn.execute(
                """
                INSERT INTO uv_sync_ledger
                    (service_name, uetr, current_state, updated_at)
                VALUES (?, ?, ?, SYSUTCDATETIME())
                """,
                service_name,
                uetr_norm,
                uv_state,
            )
        finally:
            await conn.close()
        return PersistResult(
            ok=True,
            tier="sql",
            uetr=uetr_norm,
            kore_id=kore_id,
            uv_state=uv_state,
        )
    except Exception as exc:
        logger.warning("SQL persist failed for uetr=%s: %s", uetr_norm, exc)
        payload = {
            "uetr": uetr_norm,
            "koreId": kore_id,
            "serviceName": service_name,
            "uvState": uv_state,
            "coreStatus": core_status,
            "koreStatus": kore_status,
            "correlationId": cid,
            "amount": amount,
            "currency": currency,
            "beneficiaryName": beneficiary_name,
            "beneficiaryAccount": beneficiary_account,
            "sqlError": str(exc),
        }
        path = _write_failover("payments", uetr_norm, payload)
        return PersistResult(
            ok=True,
            tier="evidence_failover",
            uetr=uetr_norm,
            kore_id=kore_id,
            uv_state=uv_state,
            evidence_path=str(path),
            error=str(exc),
        )


async def search_uetr_with_failover(uetr: str, source: str = "store") -> SearchResult:
    """Search UETR across SQL, UV service, bank-api, and evidence failover."""
    try:
        uetr_norm = canonical_uetr(uetr)
    except ValueError as exc:
        return SearchResult(
            success=False,
            tier="none",
            uetr=uetr or "",
            source=source,
            additional={"error": str(exc)},
        )

    # Tier 1: Azure SQL
    try:
        conn = await _sql_connect()
        try:
            row = await conn.fetchrow(
                """
                SELECT TOP 1 t.kore_id, t.core_status, t.kore_status, t.uetr,
                       u.current_state AS uv_state
                FROM transactions t
                LEFT JOIN uv_sync_ledger u ON u.uetr = t.uetr
                WHERE t.uetr IN (?, 'urn:uuid:' + ?)
                ORDER BY CASE WHEN u.updated_at IS NULL THEN 1 ELSE 0 END,
                         u.updated_at DESC
                """,
                uetr_norm,
                uetr_norm,
            )
            if row:
                return SearchResult(
                    success=True,
                    tier="sql",
                    uetr=uetr_norm,
                    kore_id=row["kore_id"] or "",
                    uv_state=row["uv_state"] or "",
                    core_status=row["core_status"] or "",
                    kore_status=row["kore_status"] or "",
                    source=source,
                )
        finally:
            await conn.close()
    except Exception as exc:
        logger.warning("SQL UETR search failed: %s", exc)

    # Tier 2: UV service
    uv_base = os.getenv("KORENET_UV_URL", "https://uv.korenet.cloud").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.get(f"{uv_base}/api/v1/uv/status/{uetr_norm}")
            if resp.status_code == 200:
                data = resp.json()
                return SearchResult(
                    success=True,
                    tier="uv_service",
                    uetr=uetr_norm,
                    uv_state=data.get("uv_status") or data.get("status") or "",
                    core_status=data.get("ledger_status") or "",
                    kore_status=data.get("rails_status") or "",
                    source=source,
                    additional={"uvPayload": data},
                )
    except Exception as exc:
        logger.warning("UV service search failed: %s", exc)

    # Tier 3: bank-api track
    bank_api = os.getenv(
        "KORENET_BANK_API_URL", "https://bank-api.korenet.cloud"
    ).rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{bank_api}/api/v1/transfers/track", params={"uetr": uetr_norm}
            )
            if resp.status_code == 200:
                data = resp.json()
                return SearchResult(
                    success=True,
                    tier="bank_api",
                    uetr=uetr_norm,
                    kore_id=data.get("koreId") or "",
                    uv_state=data.get("apoState") or data.get("uvState") or "",
                    core_status=data.get("status") or "",
                    source=source,
                    additional={"bankApiTrack": data},
                )
    except Exception as exc:
        logger.warning("bank-api UETR search failed: %s", exc)

    # Tier 4: evidence failover (payments bundle or UV-only record)
    fb = _read_failover("payments", uetr_norm) or _read_failover("uv", uetr_norm)
    if fb:
        return SearchResult(
            success=True,
            tier="evidence_failover",
            uetr=uetr_norm,
            kore_id=fb.get("koreId") or "",
            uv_state=fb.get("uvState") or "",
            core_status=fb.get("coreStatus") or "",
            kore_status=fb.get("koreStatus") or "",
            source=source,
            additional={"failoverRecord": fb, "uvSearchable": True},
        )

    return SearchResult(success=False, tier="none", uetr=uetr_norm, source=source)


async def search_uv_by_uetr(uetr: str, source: str = "store") -> SearchResult:
    """Resolve UV ladder state for a UETR with failover."""
    base = await search_uetr_with_failover(uetr, source=source)
    if base.success and base.uv_state:
        base.additional["uvSearchable"] = True
        return base

    # Explicit uv_sync_ledger probe when transaction row lacks UV join
    try:
        uetr_norm = canonical_uetr(uetr)
        conn = await _sql_connect()
        try:
            row = await conn.fetchrow(
                """
                SELECT TOP 1 current_state, service_name, updated_at
                FROM uv_sync_ledger
                WHERE uetr IN (?, 'urn:uuid:' + ?)
                ORDER BY updated_at DESC
                """,
                uetr_norm,
                uetr_norm,
            )
            if row:
                return SearchResult(
                    success=True,
                    tier="sql_uv_ledger",
                    uetr=uetr_norm,
                    uv_state=row["current_state"] or "",
                    source=source,
                    additional={
                        "serviceName": row["service_name"],
                        "updatedAt": (
                            row["updated_at"].isoformat() if row["updated_at"] else None
                        ),
                        "uvSearchable": True,
                    },
                )
        finally:
            await conn.close()
    except Exception as exc:
        logger.warning("uv_sync_ledger search failed: %s", exc)

    return base


async def search_koreid_with_failover(
    kore_id: str, source: str = "store"
) -> SearchResult:
    """Search KoreID and resolve linked UETR + UV state."""
    kid = (kore_id or "").strip()
    if not kid:
        return SearchResult(
            success=False,
            tier="none",
            kore_id="",
            source=source,
            additional={"error": "kore_id required"},
        )

    try:
        conn = await _sql_connect()
        try:
            row = await conn.fetchrow(
                """
                SELECT TOP 1 t.kore_id, t.uetr, t.core_status, t.kore_status,
                       u.current_state AS uv_state
                FROM transactions t
                LEFT JOIN uv_sync_ledger u ON u.uetr = t.uetr
                WHERE t.kore_id = ?
                ORDER BY CASE WHEN u.updated_at IS NULL THEN 1 ELSE 0 END,
                         u.updated_at DESC
                """,
                kid,
            )
            if row and row["uetr"]:
                uetr_result = await search_uv_by_uetr(row["uetr"], source=source)
                uetr_result.kore_id = kid
                uetr_result.tier = (
                    "sql_koreid" if uetr_result.tier == "sql" else uetr_result.tier
                )
                uetr_result.additional["koreIdSearchable"] = True
                return uetr_result
            if row:
                return SearchResult(
                    success=True,
                    tier="sql_koreid",
                    kore_id=kid,
                    uetr=row["uetr"] or "",
                    core_status=row["core_status"] or "",
                    kore_status=row["kore_status"] or "",
                    source=source,
                    additional={"koreIdSearchable": True, "uvPending": True},
                )
        finally:
            await conn.close()
    except Exception as exc:
        logger.warning("SQL KoreID search failed: %s", exc)

    # Failover index scan (prefix match)
    index_dir = FAILOVER_ROOT / "payments"
    if index_dir.is_dir():
        kid_lower = kid.lower()
        for path in index_dir.glob("*.json"):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            stored = str(data.get("koreId") or "")
            if stored.lower() == kid_lower or kid_lower in stored.lower():
                return SearchResult(
                    success=True,
                    tier="evidence_failover",
                    kore_id=stored,
                    uetr=data.get("uetr") or "",
                    uv_state=data.get("uvState") or "",
                    source=source,
                    additional={"koreIdSearchable": True, "failoverRecord": data},
                )

    return SearchResult(
        success=False,
        tier="none",
        kore_id=kid,
        source=source,
        additional={"koreIdSearchable": False},
    )


def map_portal_status_to_uv_state(status: str, portal_visibility: str = "") -> str:
    """Map portal settlement status / visibility to UV ladder state."""
    raw = (status or "").strip().upper()
    visibility = (portal_visibility or "").strip().upper()
    if raw in VALID_UV_STATES:
        return raw
    if raw in {"POSTED", "COMPLETE", "COMPLETED"}:
        return "SETTLED"
    if "SPENDABLE" in raw or visibility == "FULLY_VISIBLE":
        return "SPENDABLE"
    if "VISIBLE" in raw or visibility:
        return "VISIBLE"
    if raw in {"IN_PROGRESS", "PROCESSING", "QUEUED"}:
        return "PENDING"
    return "PENDING"


async def persist_uv_state(
    *,
    uetr: str,
    uv_state: str,
    service_name: str = "korenet-api",
    kore_id: str = "",
    correlation_id: str = "",
) -> PersistResult:
    """Persist UV ladder state only (uv_sync_ledger primary, evidence failover)."""
    try:
        uetr_norm = canonical_uetr(uetr)
    except ValueError as exc:
        return PersistResult(ok=False, tier="none", uetr=uetr, error=str(exc))

    if uv_state not in VALID_UV_STATES:
        return PersistResult(
            ok=False,
            tier="none",
            uetr=uetr_norm,
            uv_state=uv_state,
            error=f"invalid uv_state: {uv_state}",
        )

    cid = correlation_id or f"UV-{uuid.uuid4().hex[:12].upper()}"
    try:
        conn = await _sql_connect()
        try:
            await conn.execute(
                """
                INSERT INTO uv_sync_ledger
                    (service_name, uetr, current_state, updated_at)
                VALUES (?, ?, ?, SYSUTCDATETIME())
                """,
                service_name,
                uetr_norm,
                uv_state,
            )
        finally:
            await conn.close()
        return PersistResult(
            ok=True,
            tier="sql_uv_ledger",
            uetr=uetr_norm,
            kore_id=kore_id,
            uv_state=uv_state,
        )
    except Exception as exc:
        logger.warning("SQL UV persist failed for uetr=%s: %s", uetr_norm, exc)
        payload = {
            "uetr": uetr_norm,
            "koreId": kore_id,
            "serviceName": service_name,
            "uvState": uv_state,
            "correlationId": cid,
            "sqlError": str(exc),
        }
        path = _write_failover("uv", uetr_norm, payload)
        return PersistResult(
            ok=True,
            tier="evidence_failover",
            uetr=uetr_norm,
            kore_id=kore_id,
            uv_state=uv_state,
            evidence_path=str(path),
            error=str(exc),
        )


async def search_uv_by_kore_id(kore_id: str, source: str = "store") -> SearchResult:
    """Resolve KoreID to UETR and return UV ladder state with failover tiers."""
    kid = await search_koreid_with_failover(kore_id, source=source)
    if not kid.success:
        return SearchResult(
            success=False,
            tier="none",
            kore_id=kore_id,
            source=source,
            additional={"koreIdSearchable": False},
        )
    if not kid.uetr:
        return SearchResult(
            success=bool(kid.kore_id),
            tier=kid.tier,
            kore_id=kid.kore_id,
            source=source,
            additional={"koreIdSearchable": True, "uvPending": True},
        )
    uv = await search_uv_by_uetr(kid.uetr, source=source)
    uv.kore_id = kid.kore_id or kore_id
    uv.additional["koreIdSearchable"] = True
    uv.additional["resolvedFromKoreId"] = True
    return uv


async def backfill_uv_from_settlements(
    settlements: List[Dict[str, Any]],
    *,
    service_name: str = "korenet-api",
    correlation_id: str = "",
    persist_transactions: bool = True,
) -> Dict[str, Any]:
    """Backfill UETR + UV + KoreID from portal visibility settlement records."""
    results: List[Dict[str, Any]] = []
    ok_count = 0
    skip_count = 0
    fail_count = 0

    for item in settlements:
        uetr_raw = str(item.get("uetr") or "").strip()
        kore_id = str(
            item.get("koreId") or item.get("kore_id") or item.get("reference") or ""
        ).strip()
        if not uetr_raw:
            skip_count += 1
            results.append(
                {"koreId": kore_id, "skipped": True, "reason": "missing_uetr"}
            )
            continue

        uv_state = map_portal_status_to_uv_state(
            str(item.get("status") or ""),
            str(item.get("portalVisibility") or item.get("portal_visibility") or ""),
        )
        amount = item.get("amount")
        currency = str(item.get("currency") or "ZAR")
        beneficiary = str(item.get("beneficiary") or "")

        if persist_transactions and kore_id:
            result = await persist_payment_bundle(
                uetr=uetr_raw,
                kore_id=kore_id,
                service_name=service_name,
                uv_state=uv_state,
                core_status="SETTLED",
                kore_status="SYNCED",
                correlation_id=correlation_id,
                amount=float(amount) if amount is not None else None,
                currency=currency,
                beneficiary_name=beneficiary,
            )
        else:
            result = await persist_uv_state(
                uetr=uetr_raw,
                uv_state=uv_state,
                service_name=service_name,
                kore_id=kore_id,
                correlation_id=correlation_id,
            )

        entry = result.to_dict()
        entry["koreId"] = kore_id
        results.append(entry)
        if result.ok:
            ok_count += 1
        else:
            fail_count += 1

    return {
        "ok": fail_count == 0,
        "processed": len(results),
        "persisted": ok_count,
        "skipped": skip_count,
        "failed": fail_count,
        "results": results[:50],
        "truncated": len(results) > 50,
    }


async def search_koreid_prefix(prefix: str, *, limit: int = 20) -> List[Dict[str, Any]]:
    """Prefix search for KoreID discoverability."""
    pfx = (prefix or "").strip()
    if len(pfx) < 3:
        return []
    results: List[Dict[str, Any]] = []
    try:
        conn = await _sql_connect()
        try:
            rows = await conn.fetch(
                """
                SELECT TOP (?) kore_id, uetr, core_status, kore_status
                FROM transactions
                WHERE kore_id LIKE ?
                ORDER BY updated_at DESC
                """,
                limit,
                f"{pfx}%",
            )
            for row in rows:
                results.append(
                    {
                        "koreId": row["kore_id"],
                        "uetr": row["uetr"],
                        "coreStatus": row["core_status"],
                        "koreStatus": row["kore_status"],
                        "tier": "sql",
                    }
                )
        finally:
            await conn.close()
    except Exception as exc:
        logger.warning("KoreID prefix search failed: %s", exc)
    return results
