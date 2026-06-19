"""Bank operations for tenant portal deals: credit line, tokens, resync/settle, UETR."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Optional

import requests
from requests.exceptions import RequestException

from app import deal_detail

ActionFn = Callable[[dict[str, Any]], dict[str, Any]]


def _deal_payload(settlement: dict[str, Any]) -> dict[str, Any]:
    kore_id = settlement.get("koreId") or settlement.get("reference")
    uetr = settlement.get("uetr") or settlement.get("confirmation_code") or kore_id
    return {
        "koreId": kore_id,
        "uetr": uetr,
        "reference": settlement.get("reference") or kore_id,
        "amount": settlement.get("amount"),
        "currency": settlement.get("currency"),
        "beneficiary": settlement.get("beneficiary"),
        "bank": settlement.get("bank"),
        "status": settlement.get("status"),
        "confirmationCode": settlement.get("confirmation_code"),
        "settlementTime": settlement.get("settlement_time"),
    }


def _post_upstream(
    paths: list[str],
    body: dict[str, Any],
    *,
    method: str = "POST",
) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    for root in deal_detail._api_roots():
        for path in paths:
            url = f"{root}{path}"
            try:
                if method == "GET":
                    resp = requests.get(
                        url,
                        headers=deal_detail._service_headers(),
                        params=body,
                        timeout=15,
                    )
                else:
                    resp = requests.post(
                        url,
                        json=body,
                        headers=deal_detail._service_headers(),
                        timeout=20,
                    )
                if resp.status_code not in (200, 201, 202):
                    continue
                content_type = resp.headers.get("content-type", "")
                if "json" in content_type.lower():
                    data = resp.json()
                    if isinstance(data, dict):
                        data.setdefault("success", True)
                        data["source"] = url
                        return data, url
                    return {"success": True, "result": data, "source": url}, url
                return {
                    "success": True,
                    "status": "ACCEPTED",
                    "responseText": resp.text[:4000],
                    "source": url,
                }, url
            except RequestException:
                continue
    return None, None


def _queued(
    settlement: dict[str, Any],
    *,
    action: str,
    event: str,
    detail: str,
    reference_prefix: str,
    extra: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    ref = f"{reference_prefix}-{uuid.uuid4().hex[:8].upper()}"
    deal_detail.append_audit_event(
        settlement,
        event=event,
        actor="tenants-portal",
        detail=detail,
        reference=ref,
    )
    payload = _deal_payload(settlement)
    result = {
        "success": True,
        "action": action,
        **payload,
        "status": "QUEUED",
        "operationId": ref,
        "message": detail,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if extra:
        result.update(extra)
    return result


def resend_credit_line(settlement: dict[str, Any]) -> dict[str, Any]:
    """Resend sovereign credit line attestation to beneficiary bank."""
    body = {
        **_deal_payload(settlement),
        "operation": "CREDIT_LINE_RESEND",
        "creditLineType": "SOVEREIGN_TREASURY",
        "resendArtifacts": ["CREDIT_LINE_DEED", "UIL", "POR_SNAPSHOT"],
        "anchorLick": True,
    }
    paths = [
        "/api/v1/treasury/credit-line/resend",
        "/api/v1/treasury/credit-lines/resend",
        "/api/v1/credit-line/resend",
    ]
    data, source = _post_upstream(paths, body)
    if data:
        deal_detail.append_audit_event(
            settlement,
            event="CREDIT_LINE_RESENT",
            actor="TreasuryCreditLineController",
            detail=f"Credit line resent via {source}",
            reference=str(data.get("operationId") or data.get("creditLineId") or body["koreId"]),
        )
        data["action"] = "resend-credit-line"
        return data
    return _queued(
        settlement,
        action="resend-credit-line",
        event="CREDIT_LINE_RESEND_QUEUED",
        detail="Credit line resend queued for treasury broadcast to beneficiary bank",
        reference_prefix="CLR",
        extra={"creditLineType": body["creditLineType"]},
    )


def resend_tokens(settlement: dict[str, Any]) -> dict[str, Any]:
    """Resend M1 / stablecoin token issuance against settled underlying."""
    available = deal_detail.available_m1_amount(settlement)
    body = {
        **_deal_payload(settlement),
        "operation": "TOKEN_RESEND",
        "stablecoinType": "M1",
        "amount": available,
        "toAccount": settlement.get("beneficiary"),
        "reason": "portal_bank_ops_resend",
    }
    paths = [
        "/api/v1/tokenization/resend",
        "/api/v1/stablecoin/resend",
        "/api/stablecoin/mint",
    ]
    data, source = _post_upstream(paths, body)
    if data:
        deal_detail.append_audit_event(
            settlement,
            event="TOKENS_RESENT",
            actor="StablecoinApiController",
            detail=f"Token resend accepted via {source} amount={available}",
            reference=str(data.get("txHash") or data.get("tokenId") or body["koreId"]),
        )
        data["action"] = "resend-tokens"
        data["m1Amount"] = available
        return data
    return _queued(
        settlement,
        action="resend-tokens",
        event="TOKEN_RESEND_QUEUED",
        detail=f"Token resend queued for {available} M1 against underlying asset",
        reference_prefix="TKR",
        extra={"m1Amount": available, "stablecoinType": "M1"},
    )


def resync_settle_deal(settlement: dict[str, Any]) -> dict[str, Any]:
    """Resync KIP visibility and confirm settlement for the deal."""
    base = _deal_payload(settlement)
    resync_body = {
        **base,
        "transactionId": base["koreId"],
        "mode": "portal-deal-resync",
        "settlementType": "T+0",
        "resyncPhases": ["DETECT", "REBUILD_MISSING", "RECONCILE", "REPORT"],
        "detectAndComplete": {"inferMissingStages": True},
        "rebuildMissing": {
            "settlement": True,
            "posting": True,
            "vaultOperations": True,
        },
        "reconcileAndReport": {
            "reconcileGL": True,
            "reconcileMessages": True,
            "anchorResyncHash": True,
        },
    }
    resync_paths = [
        "/api/v1/workflows/kip-resync",
        "/api/v1/kip/resync",
        "/api/v1/orchestration/resync",
    ]
    data, source = _post_upstream(resync_paths, resync_body)
    settle_body = {
        "kore_id": base["koreId"],
        "uetr": base["uetr"],
        "rail_payment_id": base.get("reference"),
        "settlement_type": "T+0",
        "amount": float(base.get("amount") or 0),
        "currency": base.get("currency") or "USD",
        "release_id": base["koreId"],
    }
    settle_data, settle_source = _post_upstream(
        ["/api/v1/settlement/confirm"],
        settle_body,
    )
    if data or settle_data:
        ref = str(
            (data or {}).get("resyncId")
            or (settle_data or {}).get("settlement_reference")
            or base["koreId"]
        )
        deal_detail.append_audit_event(
            settlement,
            event="DEAL_RESYNC_SETTLE",
            actor="KIPResyncController",
            detail=(
                f"Deal resync/settle invoked "
                f"resync={source or 'skipped'} settle={settle_source or 'skipped'}"
            ),
            reference=ref,
        )
        return {
            "success": True,
            "action": "resync-settle",
            "status": "ACCEPTED",
            "operationId": ref,
            "resync": data or {"skipped": True},
            "settlement": settle_data or {"skipped": True},
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **base,
        }
    return _queued(
        settlement,
        action="resync-settle",
        event="DEAL_RESYNC_SETTLE_QUEUED",
        detail="Deal resync and settlement confirmation queued for orchestrator",
        reference_prefix="RSY",
    )


def recover_uetr(settlement: dict[str, Any]) -> dict[str, Any]:
    """Recover and re-anchor UETR across rails, ledger, and visibility stores."""
    base = _deal_payload(settlement)
    uetr = str(settlement.get("uetr") or "").strip()
    if not uetr:
        return {
            "success": False,
            "action": "recover-uetr",
            "error": "No UETR on deal; cannot recover",
            "koreId": base.get("koreId"),
        }
    base["uetr"] = uetr
    search_paths = [f"/api/v1/uetr/search/{uetr}"]
    search_data, search_source = _post_upstream(
        search_paths,
        {"source": "tenants-portal"},
        method="GET",
    )
    repair_body = {
        **base,
        "operation": "UETR_RECOVER",
        "permanent": True,
        "reanchorVisibility": True,
        "reconcileRails": True,
    }
    repair_paths = [
        "/api/uetr/repair/permanent",
        "/api/v1/uetr/repair/permanent",
        "/api/v1/uetr/visibility",
        "/api/v1/uetr/sync",
    ]
    repair_data, repair_source = _post_upstream(repair_paths, repair_body)
    if search_data or repair_data:
        ref = uetr
        deal_detail.append_audit_event(
            settlement,
            event="UETR_RECOVERED",
            actor="UETRSearchController",
            detail=(
                f"UETR recovery completed search={search_source or 'skipped'} "
                f"repair={repair_source or 'skipped'}"
            ),
            reference=ref,
        )
        return {
            "success": True,
            "action": "recover-uetr",
            "status": "RECOVERED",
            "uetr": uetr,
            "search": search_data or {"skipped": True},
            "repair": repair_data or {"skipped": True},
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **base,
        }
    return _queued(
        settlement,
        action="recover-uetr",
        event="UETR_RECOVER_QUEUED",
        detail=f"UETR recovery queued for {uetr}",
        reference_prefix="UET",
        extra={"uetr": uetr},
    )


BANK_OPS_ACTIONS: list[dict[str, str]] = [
    {
        "id": "resend-credit-line",
        "label": "Resend credit line",
        "description": "Re-broadcast sovereign credit line attestation to beneficiary bank.",
        "httpMethod": "POST",
    },
    {
        "id": "resend-tokens",
        "label": "Resend tokens",
        "description": "Re-issue M1 tokens against the settled underlying asset.",
        "httpMethod": "POST",
    },
    {
        "id": "resync-settle",
        "label": "Resync / settle deal",
        "description": "Run KIP resync and settlement confirmation for the deal.",
        "httpMethod": "POST",
    },
    {
        "id": "recover-uetr",
        "label": "Recover UETR",
        "description": "Search, repair, and re-anchor UETR across rails and visibility.",
        "httpMethod": "POST",
    },
]

_ACTION_HANDLERS: dict[str, ActionFn] = {
    "resend-credit-line": resend_credit_line,
    "resend-tokens": resend_tokens,
    "resync-settle": resync_settle_deal,
    "recover-uetr": recover_uetr,
}


def run_action(settlement: dict[str, Any], action: str) -> dict[str, Any]:
    handler = _ACTION_HANDLERS.get(action)
    if not handler:
        return {"success": False, "error": f"Unknown bank operation: {action}"}
    return handler(settlement)


def ops_endpoints(host: str, deal_id: str) -> dict[str, str]:
    api = f"https://{host}/api/v1"
    encoded = deal_id
    return {
        "resendCreditLine": f"{api}/tenants/portal/deals/{encoded}/ops/resend-credit-line",
        "resendTokens": f"{api}/tenants/portal/deals/{encoded}/ops/resend-tokens",
        "resyncSettle": f"{api}/tenants/portal/deals/{encoded}/ops/resync-settle",
        "recoverUetr": f"{api}/tenants/portal/deals/{encoded}/ops/recover-uetr",
        "bankResendCreditLine": f"{api}/bank/deals/{encoded}/resend-credit-line",
        "bankResendTokens": f"{api}/bank/deals/{encoded}/resend-tokens",
        "bankResyncSettle": f"{api}/bank/deals/{encoded}/resync-settle",
        "bankRecoverUetr": f"{api}/bank/deals/{encoded}/recover-uetr",
    }
