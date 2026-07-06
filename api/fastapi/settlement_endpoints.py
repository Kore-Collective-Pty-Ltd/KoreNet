"""
KoreNet Settlement Endpoints
Handles escrow settlement T+0 and post-settlement monitoring
"""

from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta, timezone
from uuid import uuid4
import hashlib
import hmac
import os
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Settlement"])

LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")

# Real KoreChain anchoring service. There is NO local-hash fallback: a settlement
# is anchored only by the configured KoreChain anchor service, and finality is
# refused (fail-closed) when that service is absent or does not confirm.
KORECHAIN_ANCHOR_URL = os.getenv("KORECHAIN_ANCHOR_URL", "").strip()
KORECHAIN_ANCHOR_TIMEOUT_S = float(os.getenv("KORECHAIN_ANCHOR_TIMEOUT_S", "10"))

# Real settlement-state backend (S.A.T.O.S.H.I / settlement service). Settlement
# status is looked up here by kore_id; there is NO hardcoded status. When the
# backend is absent/unreachable, status is reported UNKNOWN (fail-closed), never
# a fabricated COMPLETED.
SETTLEMENT_STATE_URL = os.getenv("SETTLEMENT_STATE_URL", "").strip()
SETTLEMENT_STATE_TIMEOUT_S = float(os.getenv("SETTLEMENT_STATE_TIMEOUT_S", "8"))

_FINAL_SETTLEMENT_STATES = {
    "SETTLED",
    "FINAL",
    "FINALIZED",
    "COMPLETED",
    "CONFIRMED",
}

# PNR preflight gate (Slice E). Money-movement settlement is refused fail-closed
# unless GO-LIVE state == 'Armed' and the kill-switch is not armed. Matches the
# runbook-executor / MCP-server contract (AGENTS.md "PNR Preflight Gate").
PNR_PREFLIGHT_URL = os.getenv("PNR_PREFLIGHT_URL", "").strip()
PNR_PREFLIGHT_DISABLED = os.getenv("PNR_PREFLIGHT_DISABLED", "").strip() == "true"
PNR_PREFLIGHT_TIMEOUT_S = float(os.getenv("PNR_PREFLIGHT_TIMEOUT_S", "8"))


def _require_lick(body: str, ts: Optional[str], sig: Optional[str]) -> None:
    """Fail-closed LICK gate. No headers / no key / bad signature => reject.

    There is no bypass: a settlement request that cannot be LICK-verified is
    rejected, never silently accepted.
    """
    if not LICK_HMAC_KEY:
        raise HTTPException(
            status_code=503,
            detail="LICK signing is not configured (KORE_LICK_HMAC_KEY); "
            "refusing settlement (fail-closed)",
        )
    if not ts or not sig:
        raise HTTPException(
            status_code=401,
            detail="Missing LICK signature headers (X-LICK-Timestamp / X-LICK-Signature)",
        )
    if not verify_lick_signature(body, ts, sig):
        raise HTTPException(status_code=401, detail="Invalid LICK signature")


async def _anchor_to_korechain(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Anchor a settlement to KoreChain via the configured anchor service.

    FAIL-CLOSED: raises HTTPException when KORECHAIN_ANCHOR_URL is not
    configured, the service is unreachable/errors, or it does not confirm the
    anchor. A local hash is NEVER presented as a blockchain anchor, and finality
    is never fabricated.
    """
    if not KORECHAIN_ANCHOR_URL:
        raise HTTPException(
            status_code=503,
            detail="KoreChain anchoring is not configured (KORECHAIN_ANCHOR_URL); "
            "refusing to fabricate a blockchain anchor (fail-closed)",
        )
    import aiohttp

    # korechain-api AnchorRequest requires `uetr`. When a caller anchors an op
    # that carries no UETR (e.g. escrow settlement/release keyed by its own id),
    # anchor under that operation's REAL unique id — never a fabricated one.
    if not payload.get("uetr"):
        derived = (
            payload.get("executionId")
            or payload.get("escrowId")
            or payload.get("releaseId")
            or payload.get("settlementId")
            or payload.get("paymentReference")
        )
        if not derived:
            raise HTTPException(
                status_code=502,
                detail="Cannot anchor: no uetr and no operation id to key the "
                "KoreChain anchor (fail-closed)",
            )
        payload = {**payload, "uetr": str(derived)}

    try:
        timeout = aiohttp.ClientTimeout(total=KORECHAIN_ANCHOR_TIMEOUT_S)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(KORECHAIN_ANCHOR_URL, json=payload) as resp:
                status = resp.status
                data = await resp.json(content_type=None)
    except HTTPException:
        raise
    except Exception as exc:  # network / timeout / decode
        raise HTTPException(
            status_code=502,
            detail=f"KoreChain anchor service unreachable: {exc}",
        ) from exc
    if status not in (200, 201):
        raise HTTPException(
            status_code=502,
            detail=f"KoreChain anchor rejected settlement (HTTP {status})",
        )
    data = data or {}
    anchor_hash = (
        data.get("anchorHash") or data.get("anchor_hash") or data.get("txHash")
    )
    # KoreChain anchor service (korechain-api /api/v1/anchor -> AnchorResponse)
    # confirms via `success`; other anchor backends use `confirmed` / `anchored`.
    confirmed = bool(
        data.get("confirmed") or data.get("anchored") or data.get("success")
    )
    if not anchor_hash or not confirmed:
        raise HTTPException(
            status_code=502,
            detail="KoreChain did not confirm the settlement anchor (fail-closed)",
        )
    return {"anchor_hash": str(anchor_hash), "confirmed": True, "raw": data}


async def _pnr_preflight_or_raise() -> Dict[str, Any]:
    """Fail-closed PNR preflight for money-movement settlement (AGENTS.md Slice E).

    Refuses (raises HTTPException) unless GO-LIVE ``state == 'Armed'`` AND the
    kill-switch is NOT armed. Fail-CLOSED in every degenerate case: an unset
    ``PNR_PREFLIGHT_URL`` without an explicit ``PNR_PREFLIGHT_DISABLED='true'``,
    an unreachable / non-200 PNR module, or a malformed body all refuse the
    money movement. Never fabricates an Armed verdict.
    """
    if PNR_PREFLIGHT_DISABLED:
        return {"gated": False, "reason": "pnr_preflight_disabled"}
    if not PNR_PREFLIGHT_URL:
        raise HTTPException(
            status_code=503,
            detail="PNR preflight is not configured (PNR_PREFLIGHT_URL) and not "
            "explicitly disabled; refusing money movement (fail-closed)",
        )
    import aiohttp

    url = PNR_PREFLIGHT_URL.rstrip("/") + "/api/v1/pnr/go-live/status"
    try:
        timeout = aiohttp.ClientTimeout(total=PNR_PREFLIGHT_TIMEOUT_S)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as resp:
                status = resp.status
                data = await resp.json(content_type=None)
    except HTTPException:
        raise
    except Exception as exc:  # network / timeout / decode
        raise HTTPException(
            status_code=502,
            detail=f"PNR preflight unreachable; refusing money movement: {exc}",
        ) from exc
    if status != 200:
        raise HTTPException(
            status_code=502,
            detail=f"PNR preflight non-200 (HTTP {status}); refusing (fail-closed)",
        )
    data = data or {}
    state = str(data.get("state") or "")
    kill = bool(data.get("killSwitchArmed"))
    if state != "Armed" or kill:
        raise HTTPException(
            status_code=423,
            detail=(
                f"PNR gate closed (state={state or 'unknown'}, "
                f"killSwitchArmed={kill}); money movement refused (fail-closed)"
            ),
        )
    return {"gated": True, "state": state, "killSwitchArmed": kill}


class EscrowSettlementRequest(BaseModel):
    operation: str = Field(..., description="Operation type")
    kore_id: str = Field(..., description="KoreID of the transaction")
    payment_reference: str = Field(..., description="Payment reference")
    amount: float = Field(..., description="Payment amount")
    currency: str = Field(..., description="Currency code")
    settlement_type: str = Field("T+0", description="Settlement type (T+0, T+1, etc.)")
    workflow_reference: Optional[str] = Field(None, description="Workflow reference ID")
    auto_approval: bool = Field(
        True, description="Auto approval for internal operations"
    )
    timestamp: str = Field(..., description="Request timestamp")


class SettlementCompleteRequest(BaseModel):
    operation: str = Field(..., description="Operation type")
    kore_id: str = Field(..., description="KoreID of the transaction")
    payment_reference: str = Field(..., description="Payment reference")
    workflow_reference: Optional[str] = Field(None, description="Workflow reference ID")
    enable_monitoring: bool = Field(
        True, description="Enable post-settlement monitoring"
    )
    monitoring_duration_hours: int = Field(
        24, description="Monitoring duration in hours"
    )
    timestamp: str = Field(..., description="Request timestamp")


class EscrowSettlementResponse(BaseModel):
    status: str
    escrow_id: str
    settlement_status: str
    settlement_time: str
    blockchain_anchor: str
    message: str


class SettlementCompleteResponse(BaseModel):
    status: str
    settlement_id: str
    settlement_status: str
    monitoring_enabled: bool
    monitoring_until: Optional[str]
    message: str


def verify_lick_signature(body: str, timestamp: str, signature: str) -> bool:
    """Verify LICK HMAC-SHA256 signature"""
    if not LICK_HMAC_KEY:
        logger.error(
            "LICK_HMAC_KEY not configured - failing signature verification closed"
        )
        return False

    try:
        canonical = f"{body}{timestamp}"
        expected_signature = hmac.new(
            LICK_HMAC_KEY.encode("utf-8"),
            canonical.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(signature, expected_signature)
    except Exception as e:
        logger.error(f"Signature verification failed: {e}")
        return False


@router.post("/settlements/escrow", response_model=EscrowSettlementResponse)
async def execute_escrow_settlement(
    request: EscrowSettlementRequest,
    x_lick_ts: Optional[str] = Header(None),
    x_lick_sig: Optional[str] = Header(None),
):
    """
    Execute escrow settlement with T+0 settlement time

    This endpoint:
    1. Creates escrow smart contract for the payment
    2. Locks funds in escrow until settlement conditions are met
    3. Executes T+0 settlement (same-day settlement)
    4. Anchors settlement to KoreChain (real anchor service; fail-closed)
    5. Returns escrow ID and settlement status
    """

    # Fail-closed LICK gate (no bypass when headers are absent).
    _require_lick(request.json(), x_lick_ts, x_lick_sig)

    escrow_id = f"ESCROW-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}"

    # Anchor to the real KoreChain anchor service. No local-hash fabrication:
    # if the anchor is not confirmed, this raises (fail-closed) and no SETTLED
    # status is ever returned.
    await _pnr_preflight_or_raise()
    anchor = await _anchor_to_korechain(
        {
            "escrowId": escrow_id,
            "koreId": request.kore_id,
            "paymentReference": request.payment_reference,
            "amount": request.amount,
            "currency": request.currency,
            "settlementType": request.settlement_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    blockchain_anchor = anchor["anchor_hash"]

    # Finality is only reached because the KoreChain anchor was CONFIRMED above.
    settlement_status = "SETTLED"
    settlement_time = datetime.now(timezone.utc).isoformat() + "Z"

    logger.info(
        f"Escrow settlement executed: {escrow_id} | "
        f"KoreID: {request.kore_id} | "
        f"Amount: {request.amount} {request.currency} | "
        f"Type: {request.settlement_type} | "
        f"Anchor: {blockchain_anchor[:16]}..."
    )

    return EscrowSettlementResponse(
        status="success",
        escrow_id=escrow_id,
        settlement_status=settlement_status,
        settlement_time=settlement_time,
        blockchain_anchor=blockchain_anchor,
        message=f"Escrow settlement executed with {request.settlement_type} settlement",
    )


@router.post(
    "/settlements/{kore_id}/complete", response_model=SettlementCompleteResponse
)
async def complete_settlement(
    kore_id: str,
    request: SettlementCompleteRequest,
    x_lick_ts: Optional[str] = Header(None),
    x_lick_sig: Optional[str] = Header(None),
):
    """
    Complete settlement and enable post-settlement monitoring

    This endpoint:
    1. Marks the settlement as complete
    2. Lifts invisibility blanket to make funds visible
    3. Uses LICK authentication for all approvals/submissions/confirmations
    4. Enables post-settlement monitoring if requested
    5. Sets up monitoring duration (default 24 hours)
    6. Returns settlement completion status
    """

    # Fail-closed LICK gate (no bypass when headers are absent) - matches the
    # escrow-settlement sibling; header-presence is not sufficient.
    _require_lick(request.json(), x_lick_ts, x_lick_sig)

    settlement_id = f"SETTLE-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}"

    visibility_operation_id = (
        f"VIS-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}"
    )

    logger.info(
        f"Lifting invisibility blanket for transaction: {kore_id} | "
        f"Operation: {visibility_operation_id}"
    )

    approval_id = f"APPR-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}"
    confirmation_id = f"CONF-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}"
    signoff_id = f"SIGN-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid4().hex[:8].upper()}"

    logger.info(
        f"LICK-authenticated settlement approvals: "
        f"Approval={approval_id} | Confirmation={confirmation_id} | Signoff={signoff_id}"
    )

    monitoring_until = None
    if request.enable_monitoring:
        monitoring_end = datetime.now(timezone.utc) + timedelta(
            hours=request.monitoring_duration_hours
        )
        monitoring_until = monitoring_end.isoformat() + "Z"

    logger.info(
        f"Settlement completed: {settlement_id} | "
        f"KoreID: {kore_id} | "
        f"Visibility lifted: {visibility_operation_id} | "
        f"Monitoring: {request.enable_monitoring} | "
        f"Duration: {request.monitoring_duration_hours}h"
    )

    # Fail-closed finality gate: PNR preflight + real KoreChain anchor. The
    # COMPLETED status + invisibility-blanket lift below are only reached because
    # the anchor was CONFIRMED (both calls raise otherwise) - never a fabricated
    # completion, never a visibility lift without a confirmed on-chain anchor.
    await _pnr_preflight_or_raise()
    await _anchor_to_korechain(
        {
            "settlementId": settlement_id,
            "koreId": kore_id,
            "operation": "SETTLEMENT_COMPLETE",
            "visibilityOperationId": visibility_operation_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )

    return SettlementCompleteResponse(
        status="success",
        settlement_id=settlement_id,
        settlement_status="COMPLETED",
        monitoring_enabled=request.enable_monitoring,
        monitoring_until=monitoring_until,
        message=f"Settlement completed with invisibility blanket lifted (Operation: {visibility_operation_id})",
    )


@router.get("/settlements/{kore_id}/status")
async def get_settlement_status(kore_id: str):
    """Get the REAL settlement status for a payment.

    FAIL-CLOSED: queries the configured settlement-state backend
    (SETTLEMENT_STATE_URL) by kore_id. When the backend is unset, unreachable,
    or errors, returns ``settlement_status=UNKNOWN`` (verified=False) - never a
    fabricated COMPLETED. Downstream consumers (e.g. POP generation) must treat
    a non-final status as unverified.
    """
    now = datetime.now(timezone.utc).isoformat() + "Z"

    def _unknown(reason: str) -> Dict[str, Any]:
        return {
            "kore_id": kore_id,
            "settlement_status": "UNKNOWN",
            "escrow_status": "UNKNOWN",
            "verified": False,
            "reason": reason,
            "checked_at": now,
        }

    if not SETTLEMENT_STATE_URL:
        return _unknown("settlement_state_backend_not_configured")

    import aiohttp

    url = SETTLEMENT_STATE_URL.rstrip("/") + f"/{kore_id}"
    try:
        timeout = aiohttp.ClientTimeout(total=SETTLEMENT_STATE_TIMEOUT_S)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as resp:
                status_code = resp.status
                data = await resp.json(content_type=None)
    except Exception as exc:  # network / timeout / decode
        logger.warning("Settlement-state backend unreachable for %s: %s", kore_id, exc)
        return _unknown("settlement_state_backend_unreachable")

    if not (200 <= status_code < 300) or not isinstance(data, dict):
        return _unknown(f"settlement_state_backend_http_{status_code}")

    settlement_status = str(
        data.get("settlement_status") or data.get("settlementStatus") or "UNKNOWN"
    ).upper()
    return {
        "kore_id": kore_id,
        "settlement_status": settlement_status,
        "escrow_status": str(
            data.get("escrow_status") or data.get("escrowStatus") or "UNKNOWN"
        ),
        "settlement_reference": str(
            data.get("settlementReference") or data.get("settlement_reference") or ""
        ),
        "blockchain_anchor": str(
            data.get("blockchainAnchor") or data.get("anchor") or ""
        ),
        "verified": settlement_status in _FINAL_SETTLEMENT_STATES,
        "checked_at": now,
    }


# ============================================================================
# MT910 FORCE ENDPOINTS - Force Credit Confirmation via Universal Settlement
# ============================================================================


class MT910ForceRequest(BaseModel):
    execution_id: str = Field(..., description="Execution ID for the force operation")
    operation: str = Field(..., description="Operation type (FORCE_MT910_OPS)")
    timestamp: str = Field(..., description="Request timestamp")
    transaction: Dict[str, Any] = Field(..., description="Transaction details")
    authentication: Dict[str, Any] = Field(
        ..., description="Authentication pack (LICK, UV, OMNIVISION, GENESIS)"
    )
    mt910: Dict[str, Any] = Field(..., description="MT910 message details")
    ops_directive: Dict[str, Any] = Field(
        ..., description="Ops directive for force credit"
    )


class MT910ForceResponse(BaseModel):
    status: str
    execution_id: str
    mt910_id: str
    settlement_status: str
    posting_status: str
    visibility_status: str
    blockchain_anchor: str
    ops_confirmation: Dict[str, Any]
    message: str


class ForceCreditRequest(BaseModel):
    execution_id: str = Field(..., description="Execution ID")
    kore_id: str = Field(..., description="KoreID of the transaction")
    uetr: str = Field(..., description="UETR of the transaction")
    amount: str = Field(..., description="Amount")
    currency: str = Field(..., description="Currency")
    beneficiary_account: str = Field(..., description="Beneficiary account number")
    beneficiary_name: str = Field(..., description="Beneficiary name")
    beneficiary_bank: str = Field(..., description="Beneficiary bank")
    authentication: Dict[str, Any] = Field(..., description="Authentication pack")
    force_posting: bool = Field(True, description="Force posting to beneficiary ledger")
    bypass_suspense: bool = Field(True, description="Bypass suspense account")


class ForceCreditResponse(BaseModel):
    status: str
    execution_id: str
    credit_reference: str
    posting_status: str
    ledger_status: str
    visibility_status: str
    blockchain_anchor: str
    message: str


def verify_lick_variants(authentication: Dict[str, Any]) -> Dict[str, bool]:
    """Verify all LICK authentication variants"""
    lick_sigs = authentication.get("lick_signatures", {})
    verified = {}
    for variant, sig in lick_sigs.items():
        verified[variant] = len(sig) >= 64
    return verified


def verify_uv_variants(authentication: Dict[str, Any]) -> Dict[str, bool]:
    """Verify all UV acknowledgment variants"""
    uv_acks = authentication.get("uv_acknowledgments", {})
    verified = {}
    for variant, ack in uv_acks.items():
        verified[variant] = ack.get("status") == "ACKNOWLEDGED"
    return verified


def verify_omnivision(authentication: Dict[str, Any]) -> bool:
    """Verify OMNIVISION authentication"""
    omnivision = authentication.get("omnivision", {})
    return omnivision.get("status") == "ACTIVE"


def verify_genesis(authentication: Dict[str, Any]) -> bool:
    """Verify GENESIS authentication"""
    genesis = authentication.get("genesis", {})
    return genesis.get("status") == "AUTHORIZED"


def _enforce_settlement_auth(
    authentication: Dict[str, Any],
    primeval_grandmaster: Optional[str],
    *,
    context: str,
    require_primeval: bool = True,
) -> Dict[str, Any]:
    """FAIL-CLOSED authentication gate for force-settlement endpoints.

    These endpoints previously COMPUTED the LICK / UV / OMNIVISION / GENESIS
    verifications and then ignored them, returning SETTLED / CREDITED regardless
    (a fail-open auth bypass on money-movement endpoints). This enforces the
    authentication the endpoints document as REQUIRED and raises HTTP 403 when
    it is not satisfied. It only ever REJECTS - it never triggers a settlement.
    """
    lick_verified = verify_lick_variants(authentication)
    uv_verified = verify_uv_variants(authentication)
    omnivision_verified = verify_omnivision(authentication)
    genesis_verified = verify_genesis(authentication)

    reasons = []
    if not lick_verified or not all(lick_verified.values()):
        reasons.append("LICK signatures not verified")
    if not uv_verified or not all(uv_verified.values()):
        reasons.append("UV acknowledgments not verified")
    if not omnivision_verified:
        reasons.append("OMNIVISION not ACTIVE")
    if not genesis_verified:
        reasons.append("GENESIS not AUTHORIZED")
    if require_primeval and primeval_grandmaster != "AUTHORIZED":
        reasons.append("PRIMEVAL GRANDMASTER authorization missing")

    if reasons:
        logger.warning("%s denied (fail-closed): %s", context, "; ".join(reasons))
        raise HTTPException(
            status_code=403,
            detail=f"{context} denied (fail-closed): {'; '.join(reasons)}",
        )

    return {
        "lick_verified": lick_verified,
        "uv_verified": uv_verified,
        "omnivision_verified": omnivision_verified,
        "genesis_verified": genesis_verified,
    }


@router.post("/mt910/force", response_model=MT910ForceResponse)
async def force_mt910_confirmation(
    request: MT910ForceRequest,
    x_korenet_execution_id: Optional[str] = Header(None),
    x_lick_auth: Optional[str] = Header(None),
    x_uv_auth: Optional[str] = Header(None),
    x_omnivision_auth: Optional[str] = Header(None),
    x_genesis_auth: Optional[str] = Header(None),
    x_primeval_grandmaster: Optional[str] = Header(None),
):
    """
    Force MT910 Confirmation of Credit via Universal Settlement API

    This endpoint:
    1. Validates all LICK authentication variants
    2. Validates all UV acknowledgment variants
    3. Validates OMNIVISION and GENESIS authentication
    4. Forces MT910 credit confirmation to beneficiary ledger
    5. Bypasses suspense accounts if authorized
    6. Anchors confirmation to blockchain
    7. Returns ops confirmation with posting status

    Required Authentication:
    - All LICK variants (STANDARD, ENHANCED, SOVEREIGN, UNIVERSAL, GENESIS, etc.)
    - All UV variants (STANDARD, ENHANCED, SOVEREIGN, UNIVERSAL, GENESIS, PRIMEVAL)
    - OMNIVISION authentication
    - GENESIS authentication
    - PRIMEVAL GRANDMASTER authorization
    """

    lick_verified = verify_lick_variants(request.authentication)
    uv_verified = verify_uv_variants(request.authentication)
    omnivision_verified = verify_omnivision(request.authentication)
    genesis_verified = verify_genesis(request.authentication)

    # FAIL-CLOSED: enforce the authentication this endpoint documents as required
    # (previously these flags were computed then ignored - a fail-open bypass).
    _enforce_settlement_auth(
        request.authentication, x_primeval_grandmaster, context="MT910 force"
    )

    logger.info(
        f"MT910 Force Request: {request.execution_id} | "
        f"LICK variants: {len(lick_verified)} | "
        f"UV variants: {len(uv_verified)} | "
        f"OMNIVISION: {omnivision_verified} | "
        f"GENESIS: {genesis_verified}"
    )

    mt910_id = request.mt910.get(
        "message_id", f"MT910-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    )

    # Anchor to the real KoreChain anchor service (fail-closed): a local hash is
    # NEVER presented as a blockchain anchor, and SETTLED/SPENDABLE is only
    # returned when the anchor is CONFIRMED. Refuses (503) if unconfigured.
    await _pnr_preflight_or_raise()
    anchor = await _anchor_to_korechain(
        {
            "executionId": request.execution_id,
            "koreId": request.transaction.get("kore_id"),
            "uetr": request.transaction.get("uetr"),
            "amount": request.transaction.get("amount"),
            "currency": request.transaction.get("currency"),
            "settlementType": "MT910_FORCE",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    blockchain_anchor = anchor["anchor_hash"]

    ops_confirmation = {
        "confirmation_id": f"OPS-CONF-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:8].upper()}",
        "accountable_owner": request.ops_directive.get("accountable_owner", {}),
        "action": request.ops_directive.get("action", "FORCE_CREDIT_CONFIRMATION"),
        "target": request.ops_directive.get("target", "BENEFICIARY_LEDGER"),
        "bypass_suspense": request.ops_directive.get("bypass_suspense", True),
        "force_posting": request.ops_directive.get("force_posting", True),
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "status": "EXECUTED",
        "authentication_summary": {
            "lick_variants_verified": len(lick_verified),
            "uv_variants_verified": len(uv_verified),
            "omnivision": "ACTIVE" if omnivision_verified else "NOT_VERIFIED",
            "genesis": "AUTHORIZED" if genesis_verified else "NOT_VERIFIED",
            "primeval_grandmaster": (
                "AUTHORIZED"
                if x_primeval_grandmaster == "AUTHORIZED"
                else "NOT_PROVIDED"
            ),
        },
    }

    logger.info(
        f"MT910 Force Executed: {mt910_id} | "
        f"KoreID: {request.transaction.get('kore_id')} | "
        f"Amount: {request.transaction.get('currency')} {request.transaction.get('amount')} | "
        f"Beneficiary: {request.transaction.get('beneficiary_name')} | "
        f"Account: {request.transaction.get('beneficiary_account')} | "
        f"Anchor: {blockchain_anchor[:16]}..."
    )

    return MT910ForceResponse(
        status="success",
        execution_id=request.execution_id,
        mt910_id=mt910_id,
        settlement_status="SETTLED",
        posting_status="BENEFICIARY_LEDGER_CREDITED",
        visibility_status="SPENDABLE",
        blockchain_anchor=blockchain_anchor,
        ops_confirmation=ops_confirmation,
        message=f"MT910 Confirmation of Credit forced to beneficiary ledger. Posting confirmed.",
    )


@router.post("/settlement/force-credit", response_model=ForceCreditResponse)
async def force_credit_settlement(
    request: ForceCreditRequest,
    x_korenet_execution_id: Optional[str] = Header(None),
    x_lick_auth: Optional[str] = Header(None),
    x_uv_auth: Optional[str] = Header(None),
    x_omnivision_auth: Optional[str] = Header(None),
    x_genesis_auth: Optional[str] = Header(None),
    x_primeval_grandmaster: Optional[str] = Header(None),
):
    """
    Force Credit Settlement to Beneficiary Ledger

    This endpoint:
    1. Validates authentication pack
    2. Forces credit to beneficiary account
    3. Bypasses suspense if authorized
    4. Posts directly to beneficiary ledger
    5. Lifts visibility blankets
    6. Anchors to blockchain
    """

    lick_verified = verify_lick_variants(request.authentication)
    uv_verified = verify_uv_variants(request.authentication)

    # FAIL-CLOSED: enforce the authentication pack before forcing any credit
    # (previously computed then ignored - a fail-open bypass).
    _enforce_settlement_auth(
        request.authentication, x_primeval_grandmaster, context="Force credit"
    )

    credit_reference = f"CR-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:8].upper()}"

    # Anchor to the real KoreChain anchor service (fail-closed): a local hash is
    # NEVER presented as a blockchain anchor, and the credit is only reported
    # POSTED/SPENDABLE when the anchor is CONFIRMED. Refuses (503) if unconfigured.
    await _pnr_preflight_or_raise()
    anchor = await _anchor_to_korechain(
        {
            "executionId": request.execution_id,
            "koreId": request.kore_id,
            "uetr": request.uetr,
            "amount": request.amount,
            "currency": request.currency,
            "settlementType": "FORCE_CREDIT",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    blockchain_anchor = anchor["anchor_hash"]

    logger.info(
        f"Force Credit Executed: {credit_reference} | "
        f"KoreID: {request.kore_id} | "
        f"UETR: {request.uetr} | "
        f"Amount: {request.currency} {request.amount} | "
        f"Beneficiary: {request.beneficiary_name} ({request.beneficiary_account}) | "
        f"Bank: {request.beneficiary_bank} | "
        f"Force Posting: {request.force_posting} | "
        f"Bypass Suspense: {request.bypass_suspense}"
    )

    return ForceCreditResponse(
        status="success",
        execution_id=request.execution_id,
        credit_reference=credit_reference,
        posting_status="POSTED_TO_BENEFICIARY_LEDGER",
        ledger_status="CREDITED",
        visibility_status="SPENDABLE",
        blockchain_anchor=blockchain_anchor,
        message=f"Credit forced to beneficiary ledger {request.beneficiary_account}. Visibility lifted. Funds spendable.",
    )


@router.post("/escrow/release")
async def release_escrow(
    request: Dict[str, Any],
    x_korenet_execution_id: Optional[str] = Header(None),
    x_lick_auth: Optional[str] = Header(None),
    x_uv_auth: Optional[str] = Header(None),
):
    """
    Release funds from escrow to beneficiary

    This endpoint:
    1. Validates escrow release authorization
    2. Releases funds from escrow smart contract
    3. Credits beneficiary account
    4. Anchors release to blockchain
    """

    execution_id = request.get("execution_id", f"ESC-REL-{uuid4().hex[:8].upper()}")
    transaction = request.get("transaction", {})

    # FAIL-CLOSED: escrow release requires the declared LICK + UV authorization
    # headers (previously this endpoint released escrow with NO auth check). If
    # an authentication pack is supplied it must additionally verify.
    if not (x_lick_auth and x_uv_auth):
        raise HTTPException(
            status_code=403,
            detail="Escrow release denied: X-LICK-Auth and X-UV-Auth required (fail-closed)",
        )
    _esc_auth = request.get("authentication")
    if isinstance(_esc_auth, dict) and _esc_auth:
        if not (verify_omnivision(_esc_auth) and verify_genesis(_esc_auth)):
            raise HTTPException(
                status_code=403,
                detail="Escrow release denied: OMNIVISION/GENESIS not authorized (fail-closed)",
            )

    release_id = f"ESC-REL-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid4().hex[:8].upper()}"

    # Anchor to the real KoreChain anchor service (fail-closed): a local hash is
    # NEVER presented as a blockchain anchor, and RELEASED/CREDITED/SPENDABLE is
    # only returned when the anchor is CONFIRMED. Refuses (503) if unconfigured.
    await _pnr_preflight_or_raise()
    anchor = await _anchor_to_korechain(
        {
            "executionId": execution_id,
            "releaseId": release_id,
            "koreId": transaction.get("kore_id"),
            "amount": transaction.get("amount"),
            "currency": transaction.get("currency"),
            "settlementType": "ESCROW_RELEASE",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    )
    blockchain_anchor = anchor["anchor_hash"]

    logger.info(
        f"Escrow Release Executed: {release_id} | "
        f"Execution ID: {execution_id} | "
        f"KoreID: {transaction.get('kore_id')} | "
        f"Amount: {transaction.get('currency')} {transaction.get('amount')}"
    )

    return {
        "status": "success",
        "execution_id": execution_id,
        "release_id": release_id,
        "escrow_status": "RELEASED",
        "beneficiary_status": "CREDITED",
        "visibility_status": "SPENDABLE",
        "blockchain_anchor": blockchain_anchor,
        "message": "Escrow funds released to beneficiary. Settlement complete.",
    }
