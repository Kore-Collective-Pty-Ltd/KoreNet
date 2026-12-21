"""Bank-facing portal feeds: settlements, payments, POR, documents, redemption."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Iterator, Optional
from urllib.request import urlopen

from app import bank_ops
from app import deal_detail as deal_detail_feed
from app.deals import DEALS_HOST_FILTERS, _candidate_paths
from app.portal_operators import matches_deals_scope

POR_URL = os.getenv(
    "POR_URL",
    "https://verify.korenet.cloud/comprehensive_vault_proof_of_reserves.json",
)

DOCUMENT_TYPES = [
    {"slug": slug, "label": label}
    for slug, label in deal_detail_feed.DOC_TYPES
]

REDEMPTION_METHODS = [
    {
        "id": "m1-treasury-release",
        "label": "M1 Treasury Release",
        "stablecoinType": "M1",
        "description": "Redeem M1 tokens against underlying settled asset via KoreNet treasury.",
        "httpMethod": "POST",
        "contentType": "application/json",
        "requiredFields": ["dealId", "amount", "toAccount"],
    },
    {
        "id": "stablecoin-redeem",
        "label": "Stablecoin Redeem",
        "stablecoinType": "KUSD|M1|USDC",
        "description": "Burn stablecoin and release fiat to nominated account.",
        "httpMethod": "POST",
        "contentType": "application/json",
        "requiredFields": ["amount", "toAccount", "stablecoinType"],
    },
]


def portal_base(host: str) -> str:
    return f"https://{host}"


def api_base(host: str) -> str:
    return f"https://{host}/api/v1"


def _load_settlements_raw() -> list[dict[str, Any]]:
    for path in _candidate_paths():
        if not path.exists():
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
            settlements = doc.get("settlements") or []
            if settlements:
                return settlements
        except (OSError, json.JSONDecodeError):
            continue
    return []


def _filter_settlements(host: str, scope: Optional[str] = None) -> list[dict[str, Any]]:
    bank_filter = DEALS_HOST_FILTERS.get(host.lower())
    rows = _load_settlements_raw()
    if scope:
        rows = [s for s in rows if matches_deals_scope(s, scope)]
    if not bank_filter:
        return rows
    return [s for s in rows if matches_deals_scope(s, bank_filter)]


def fetch_proof_of_reserves() -> dict[str, Any]:
    try:
        with urlopen(POR_URL, timeout=8) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as exc:
        return {
            "success": False,
            "error": "proof_of_reserves_unavailable",
            "detail": str(exc),
            "source": POR_URL,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


def proof_of_reserves_feed(host: str, scope: Optional[str] = None) -> dict[str, Any]:
    payload = fetch_proof_of_reserves()
    bank_filter = DEALS_HOST_FILTERS.get(host.lower())
    if payload.get("success") is False:
        return {**payload, "host": host, "scope": scope, "scoped": True}
    if not bank_filter and not scope:
        return payload
    scoped = dict(payload)
    collection_found = False
    for key in ("vaults", "assets", "reserves"):
        entries = payload.get(key)
        if not isinstance(entries, list):
            continue
        collection_found = True
        scoped[key] = [
            entry for entry in entries
            if isinstance(entry, dict)
            and (not scope or matches_deals_scope(entry, scope))
            and (not bank_filter or matches_deals_scope(entry, bank_filter))
        ]
    if not collection_found:
        return {
            "success": False,
            "status": "NOT_AVAILABLE",
            "error": "scoped_proof_of_reserves_unavailable",
            "detail": "The attestation has no bank-identifiable reserve collection.",
            "host": host,
            "scope": scope,
            "scoped": True,
            "source": POR_URL,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    for key in tuple(scoped):
        if "total" in key.lower() and key not in {"total_vaults", "total_assets"}:
            scoped[key] = None
    scoped["total_vaults"] = len(scoped.get("vaults", []))
    scoped["total_assets"] = len(scoped.get("assets", []))
    scoped.update({"host": host, "scope": scope, "scoped": True})
    return scoped


def build_integration_pack(host: str) -> dict[str, Any]:
    base = portal_base(host)
    api = api_base(host)
    return {
        "success": True,
        "portal": base,
        "host": host,
        "zeroTrust": "exempt",
        "purpose": (
            "Bank integration pack - portal pages and JSON feeds for deals, settlements, "
            "payments, documents, proof of reserves, and token redemption."
        ),
        "portalPages": {
            "home": f"{base}/",
            "deals": f"{base}/deals",
            "settlements": f"{base}/settlements",
            "payments": f"{base}/payments",
            "proofOfReserves": f"{base}/proof-of-reserves",
            "signIn": f"{base}/signin",
            "dashboard": f"{base}/dashboard",
        },
        "feeds": {
            "integration": f"{api}/tenants/portal/integration",
            "deals": f"{api}/tenants/deals/feed",
            "settlements": f"{api}/tenants/portal/settlements/feed",
            "settlementsStream": f"{api}/tenants/portal/settlements/stream",
            "bankSettlementsStream": f"{api}/bank/settlements/stream",
            "payments": f"{api}/tenants/portal/payments/feed",
            "proofOfReserves": f"{api}/tenants/portal/proof-of-reserves/feed",
            "proofOfReservesPdf": f"{api}/tenants/portal/proof-of-reserves/pdf",
            "documentTypes": f"{api}/tenants/portal/documents/types",
            "dealBundle": f"{api}/tenants/portal/deals/{{dealId}}/bundle",
        },
        "bankOps": {
            "actions": bank_ops.BANK_OPS_ACTIONS,
            "dealOpsPattern": f"{api}/tenants/portal/deals/{{dealId}}/ops/{{action}}",
            "bankDealOpsPattern": f"{api}/bank/deals/{{dealId}}/{{action}}",
        },
        "documents": {
            "types": DOCUMENT_TYPES,
            "viewUrl": f"{base}/api/v1/deals/documents/{{docType}}?dealId={{dealId}}",
            "jsonUrl": f"{base}/api/v1/deals/documents/{{docType}}?dealId={{dealId}}&format=json",
            "portalDealPage": f"{base}/deals/{{dealId}}",
        },
        "redemption": {
            "methods": REDEMPTION_METHODS,
            "m1": f"{api}/tenants/portal/redeem/m1",
            "stablecoin": f"{api}/tenants/portal/redeem/stablecoin",
            "portalM1": f"{base}/api/v1/deals/redeem-m1",
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def settlements_feed(
    host: str, limit: Optional[int] = None, scope: Optional[str] = None
) -> dict[str, Any]:
    items = _filter_settlements(host, scope=scope)
    if limit and limit > 0:
        items = items[:limit]
    base = portal_base(host)
    api = api_base(host)
    enriched = []
    for s in items:
        deal_id = s.get("koreId") or s.get("reference") or ""
        enriched.append(
            {
                **s,
                "dealId": deal_id,
                "portalUrl": f"{base}/deals/{deal_id}",
                "bundleFeed": f"{api}/tenants/portal/deals/{deal_id}/bundle",
                "documents": deal_detail_feed.fetch_documents(s),
            }
        )
    return {
        "success": True,
        "host": host,
        "count": len(enriched),
        "settlements": enriched,
        "feed": f"{api}/tenants/portal/settlements/feed",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def payments_feed(
    host: str, limit: Optional[int] = None, scope: Optional[str] = None
) -> dict[str, Any]:
    """Payments mirror settlements visibility registry (portal-visible spendable items)."""
    feed = settlements_feed(host, limit=limit, scope=scope)
    payments = []
    for s in feed.get("settlements", []):
        payments.append(
            {
                "paymentId": s.get("dealId"),
                "koreId": s.get("koreId"),
                "reference": s.get("reference"),
                "uetr": s.get("uetr"),
                "amount": s.get("amount"),
                "currency": s.get("currency"),
                "beneficiary": s.get("beneficiary"),
                "bank": s.get("bank"),
                "status": s.get("status"),
                "confirmationCode": s.get("confirmation_code"),
                "settlementTime": s.get("settlement_time"),
                "portalUrl": s.get("portalUrl"),
                "documentFeeds": s.get("documents"),
            }
        )
    api = api_base(host)
    return {
        "success": True,
        "host": host,
        "count": len(payments),
        "payments": payments,
        "feed": f"{api}/tenants/portal/payments/feed",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


def build_por_pdf(por: Optional[dict[str, Any]] = None) -> bytes:
    payload = por if por is not None else fetch_proof_of_reserves()
    body = json.dumps(payload, indent=2, default=str)
    return deal_detail_feed.build_text_pdf("KoreNet Proof of Reserves", body)


def settlements_stream_lines(
    host: str, limit: Optional[int] = None, scope: Optional[str] = None
) -> Iterator[str]:
    feed = settlements_feed(host, limit=limit, scope=scope)
    meta = {
        "type": "stream-meta",
        "host": host,
        "count": feed.get("count", 0),
        "feed": feed.get("feed"),
        "timestamp": feed.get("timestamp"),
    }
    yield json.dumps(meta, default=str) + "\n"
    for item in feed.get("settlements", []):
        yield json.dumps({"type": "settlement", **item}, default=str) + "\n"


def deal_bundle(host: str, deal_id: str, scope: Optional[str] = None) -> dict[str, Any]:
    settlement = deal_detail_feed.lookup_settlement(deal_id, host, scope=scope)
    if not settlement:
        return {"success": False, "error": "deal_not_found", "dealId": deal_id}
    from app.settlement_reconciliation import enrich_settlement

    enriched = enrich_settlement(settlement)
    base = portal_base(host)
    api = api_base(host)
    docs = deal_detail_feed.fetch_documents(settlement)
    audit = deal_detail_feed.build_audit_trail(settlement)
    return {
        "success": True,
        "host": host,
        "dealId": deal_id,
        "settlement": enriched,
        "reconciliation": enriched.get("reconciliation"),
        "portalUrl": f"{base}/deals/{deal_id}",
        "documents": docs,
        "auditTrail": audit,
        "redemption": {
            "methods": REDEMPTION_METHODS,
            "availableM1": deal_detail_feed.available_m1_amount(settlement),
            "m1Endpoint": f"{api}/tenants/portal/redeem/m1",
            "stablecoinEndpoint": f"{api}/tenants/portal/redeem/stablecoin",
        },
        "bankOps": {
            "actions": bank_ops.BANK_OPS_ACTIONS,
            "endpoints": bank_ops.ops_endpoints(host, deal_id),
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
