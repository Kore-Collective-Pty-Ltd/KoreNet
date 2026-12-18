"""Deals visibility feed for tenant portal hosts."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from app.portal_operators import matches_deals_scope

DEALS_HOST_FILTERS: dict[str, Optional[str]] = {
    "tenants.korenet.cloud": None,
    "tenant.korenet.cloud": None,
    "vector.korenet.cloud": "vector",
    "fnb.korenet.cloud": "fnb",
    "standardbank.korenet.cloud": "standardbank",
    "abn-amro.korenet.cloud": "abn-amro",
}


@dataclass(frozen=True)
class DealRow:
    deal_id: str
    reference: str
    amount: float
    currency: str
    beneficiary: str
    bank: str
    status: str
    portal_visibility: str
    confirmation_code: str
    settlement_time: str
    # Non-spendable, ETH-confirmed customer-visible progress mirror (KMIRROR).
    # Shown to the sender for fund-progress tracking ONLY; never spendable.
    mirror_token: str = ""
    mirror_display_value: float = 0.0
    mirror_currency: str = ""
    mirror_spendable: bool = False
    mirror_value_source: str = ""
    mirror_status: str = ""


def _candidate_paths() -> list[Path]:
    base = Path(__file__).resolve().parent.parent.parent
    return [
        base / "config" / "portal" / "visibility_settlements.json",
        Path("/app/config/portal/visibility_settlements.json"),
    ]


def deals_feed_payload(
    host: str,
    limit: Optional[int] = None,
    scope: Optional[str] = None,
) -> dict[str, Any]:
    from dataclasses import asdict

    rows = load_deals(host, limit=limit, scope=scope)
    return {
        "success": True,
        "host": host,
        "count": len(rows),
        "deals": [asdict(row) for row in rows],
        "feed": f"https://{host}/api/v1/tenants/deals/feed",
    }


def load_deals(
    host: str,
    limit: Optional[int] = None,
    scope: Optional[str] = None,
) -> list[DealRow]:
    bank_filter = DEALS_HOST_FILTERS.get(host.lower())
    for path in _candidate_paths():
        if not path.exists():
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        settlements = doc.get("settlements") or []
        rows: list[DealRow] = []
        for s in settlements:
            if scope and not matches_deals_scope(s, scope):
                continue
            if bank_filter and not matches_deals_scope(s, bank_filter):
                continue
            bank = str(s.get("bank") or "")
            beneficiary = str(s.get("beneficiary") or "")
            deal_id = str(s.get("koreId") or s.get("reference") or "")
            mirror = s.get("kmirrorMirror") or {}
            rows.append(
                DealRow(
                    deal_id=deal_id,
                    reference=str(s.get("reference") or deal_id),
                    amount=float(s.get("amount") or 0),
                    currency=str(s.get("currency") or ""),
                    beneficiary=beneficiary,
                    bank=bank,
                    # W17-CLEANUP: absent status evidence must not read as
                    # SPENDABLE.
                    status=str(s.get("status") or "UNCONFIRMED"),
                    portal_visibility=str(s.get("portalVisibility") or ""),
                    confirmation_code=str(s.get("confirmation_code") or ""),
                    settlement_time=str(s.get("settlement_time") or ""),
                    mirror_token=str(mirror.get("token") or ""),
                    mirror_display_value=float(mirror.get("displayValue") or 0),
                    mirror_currency=str(mirror.get("currency") or ""),
                    mirror_spendable=bool(mirror.get("spendable", False)),
                    mirror_value_source=str(mirror.get("valueSource") or ""),
                    mirror_status=str(mirror.get("status") or ""),
                )
            )
        if limit and limit > 0:
            return rows[:limit]
        return rows
    return []
