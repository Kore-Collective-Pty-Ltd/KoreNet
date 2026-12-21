# -*- coding: utf-8 -*-
"""UV (Universal Visibility) search - persistence, failover, and KoreID cross-link."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from korenet_infrastructure.persistence.uetr_uv_koreid_store import (
    backfill_uv_from_settlements,
    persist_uv_state,
    search_uv_by_kore_id,
    search_uv_by_uetr,
)
from korenet_infrastructure.uetr_search import get_uv_sync_status


async def search_by_uetr(uetr: str, source: str = "uv_search") -> Dict[str, Any]:
    """Resolve UV ladder state for a UETR with PG -> UV service -> bank-api -> failover."""
    result = await search_uv_by_uetr(uetr, source=source)
    return result.to_dict()


async def search_by_kore_id(kore_id: str, source: str = "uv_search") -> Dict[str, Any]:
    """Resolve KoreID to linked UETR and UV ladder state."""
    result = await search_uv_by_kore_id(kore_id, source=source)
    return result.to_dict()


async def persist_uv(
    *,
    uetr: str,
    uv_state: str,
    service_name: str = "korenet-api",
    kore_id: str = "",
    correlation_id: str = "",
) -> Dict[str, Any]:
    """Persist UV state (uv_sync_ledger primary, evidence failover)."""
    result = await persist_uv_state(
        uetr=uetr,
        uv_state=uv_state,
        service_name=service_name,
        kore_id=kore_id,
        correlation_id=correlation_id,
    )
    return result.to_dict()


async def backfill_from_visibility_settlements(
    *,
    settlements_path: Optional[str] = None,
    service_name: str = "korenet-api",
    correlation_id: str = "",
    limit: Optional[int] = None,
) -> Dict[str, Any]:
    """Backfill UV/UETR/KoreID from config/portal visibility_settlements.json."""
    repo = Path(__file__).resolve().parents[1]
    path = Path(
        settlements_path
        or os.getenv(
            "VISIBILITY_SETTLEMENTS_PATH",
            str(repo / "config" / "portal" / "visibility_settlements.json"),
        )
    )
    if not path.is_file():
        return {
            "ok": False,
            "error": f"settlements file not found: {path}",
            "processed": 0,
        }

    payload = json.loads(path.read_text(encoding="utf-8"))
    settlements = payload.get("settlements") or []
    if limit is not None:
        settlements = settlements[:limit]

    report = await backfill_uv_from_settlements(
        settlements,
        service_name=service_name,
        correlation_id=correlation_id,
        persist_transactions=True,
    )
    report["sourcePath"] = str(path)
    report["sourceCount"] = payload.get("count") or len(settlements)
    return report


async def batch_search_by_uetr(uetrs: List[str], source: str = "uv_search") -> List[Dict[str, Any]]:
    """Batch UV search for multiple UETRs."""
    out: List[Dict[str, Any]] = []
    for uetr in uetrs:
        out.append(await search_by_uetr(uetr, source=source))
    return out
