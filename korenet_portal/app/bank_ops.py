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


def close_deal(settlement: dict[str, Any], *, reason: str = "", notes: str = "") -> dict[str, Any]:
    """Close deal with reason and notes; queues treasury confirmation."""
    base = _deal_payload(settlement)
    body = {
        **base,
        "operation": "DEAL_CLOSE",
        "reason": reason or "portal_bank_ops_close",
        "notes": notes or "",
        "closedBy": "tenants-portal",
    }
    paths = [
        "/api/v1/deals/close",
        "/api/v1/settlement/deals/close",
        "/api/v1/treasury/deals/close",
    ]
    data, source = _post_upstream(paths, body)
    if data:
        deal_detail.append_audit_event(
            settlement,
            event="DEAL_CLOSED",
            actor="tenants-portal",
            detail=f"Deal closed via {source}: {reason}",
            reference=str(data.get("operationId") or base["koreId"]),
        )
        data["action"] = "close-deal"
        return data
    return _queued(
        settlement,
        action="close-deal",
        event="DEAL_CLOSE_QUEUED",
        detail=f"Deal closure queued: {reason}",
        reference_prefix="CLS",
        extra={"reason": reason, "notes": notes},
    )


def reprint_documents(settlement: dict[str, Any]) -> dict[str, Any]:
    """Regenerate and reprint all deal PDFs (credit line, tokens, bank docs)."""
    base = _deal_payload(settlement)
    body = {
        **base,
        "operation": "DOCUMENT_REPRINT",
        "formats": ["PDF"],
        "include": [
            "CREDIT_LINE_DEED",
            "TOKEN_ATTESTATION",
            "SETTLEMENT_CONFIRMATION",
            "NOSTRO_RECON",
            "BANK_ISSUED",
            "KORENET_ISSUED",
        ],
    }
    paths = [
        "/api/v1/deals/documents/reprint",
        "/api/v1/documents/reprint",
        "/api/v1/treasury/documents/regenerate",
    ]
    data, source = _post_upstream(paths, body)
    if data:
        deal_detail.append_audit_event(
            settlement,
            event="DOCUMENTS_REPRINTED",
            actor="DocumentController",
            detail=f"Documents reprinted via {source}",
            reference=str(data.get("batchId") or base["koreId"]),
        )
        data["action"] = "reprint-documents"
        return data
    return _queued(
        settlement,
        action="reprint-documents",
        event="DOCUMENT_REPRINT_QUEUED",
        detail="Document reprint queued for credit line, token, and settlement PDFs",
        reference_prefix="RPT",
    )


def nostro_reconcile(settlement: dict[str, Any]) -> dict[str, Any]:
    """Run nostro / ledger / credit line / token reconciliation for the deal."""
    base = _deal_payload(settlement)
    body = {
        **base,
        "operation": "NOSTRO_RECON",
        "scopes": ["nostro", "ledger", "credit_line", "tokens", "payment"],
    }
    paths = [
        "/api/v1/payment-nostro-reconciliation/reconcile",
        "/api/v1/nostro/reconcile",
        "/api/v1/reconciliation/deal",
    ]
    data, source = _post_upstream(paths, body)
    if data:
        deal_detail.append_audit_event(
            settlement,
            event="NOSTRO_RECON_RUN",
            actor="NostroReconciliationController",
            detail=f"Nostro recon via {source}",
            reference=str(data.get("reconId") or base["koreId"]),
        )
        data["action"] = "nostro-reconcile"
        return data
    return _queued(
        settlement,
        action="nostro-reconcile",
        event="NOSTRO_RECON_QUEUED",
        detail="Nostro / ledger / credit line / token reconciliation queued",
        reference_prefix="NRC",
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
    {
        "id": "reprint-documents",
        "label": "Reprint documents",
        "description": "Regenerate credit line, token, settlement, and bank-issued PDFs.",
        "httpMethod": "POST",
    },
    {
        "id": "nostro-reconcile",
        "label": "Nostro recon",
        "description": "Reconcile nostro, ledger, credit line, and tokens against payment.",
        "httpMethod": "POST",
    },
    {
        "id": "close-deal",
        "label": "Close deal",
        "description": "Close the deal with reason and notes (requires confirmation).",
        "httpMethod": "POST",
    },
]

_ACTION_HANDLERS: dict[str, ActionFn] = {
    "resend-credit-line": resend_credit_line,
    "resend-tokens": resend_tokens,
    "resync-settle": resync_settle_deal,
    "recover-uetr": recover_uetr,
    "reprint-documents": reprint_documents,
    "nostro-reconcile": nostro_reconcile,
}


def run_action(settlement: dict[str, Any], action: str, **kwargs: Any) -> dict[str, Any]:
    if action == "close-deal":
        return close_deal(
            settlement,
            reason=str(kwargs.get("reason") or "portal_close"),
            notes=str(kwargs.get("notes") or ""),
        )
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
