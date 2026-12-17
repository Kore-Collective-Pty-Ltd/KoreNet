# -*- coding: utf-8 -*-
"""KoreID searchability - cross-linked UETR and UV resolution."""

from __future__ import annotations

from typing import Any, Dict, List

from korenet_infrastructure.persistence.uetr_uv_koreid_store import (
    search_koreid_prefix,
    search_koreid_with_failover,
    search_uv_by_uetr,
)


async def search_kore_id(kore_id: str, source: str = "koreid_search") -> Dict[str, Any]:
    result = await search_koreid_with_failover(kore_id, source=source)
    return result.to_dict()


async def search_kore_id_prefix(prefix: str, *, limit: int = 20, source: str = "koreid_search") -> Dict[str, Any]:
    matches = await search_koreid_prefix(prefix, limit=limit)
    return {
        "success": bool(matches),
        "prefix": prefix,
        "matchCount": len(matches),
        "matches": matches,
        "source": source,
    }


async def resolve_koreid_uetr_uv(kore_id: str, source: str = "koreid_search") -> Dict[str, Any]:
    """Full KoreID -> UETR -> UV ladder resolution."""
    kid = await search_koreid_with_failover(kore_id, source=source)
    out = kid.to_dict()
    if kid.success and kid.uetr:
        uv = await search_uv_by_uetr(kid.uetr, source=source)
        out["uv"] = uv.to_dict()
        out["globallySearchable"] = bool(uv.uv_state)
    else:
        out["globallySearchable"] = False
    return out
