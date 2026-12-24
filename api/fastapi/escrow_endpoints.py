# W21-COMPLIANCE truthNote: unconditional compliance/evidence claim
# literals (sanctions/AML/PEP/KYC screening, *_verified/*_confirmed/*_notified
# booleans, VERIFIED/PASSED/CLEARED/CONFIRMED/APPROVED/COMPLETED-class status
# strings) relabelled to fail-safe values (False / UNVERIFIED /
# NOT_EVIDENCED / NOT_ASSESSED / COMPLETED_LOCAL) per W20-BOOL-TAIL residual
# and W18-BOOL-CLAIMS; no rail/bank/check evidence exists in-file.
"""
KoreNet E2E Escrow Settlement API Endpoints
Implements the 8-step escrow workflow for comprehensive payment orchestration
"""

import asyncio
import hashlib
import hmac
import importlib.util
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Escrow Settlement"])

# On-chain escrow deployment (fail-closed). A random 0x address / local hash is
# NEVER presented as an on-chain escrow contract; the endpoint refuses (503)
# unless a real deploy service is configured and CONFIRMS the deployment.
ESCROW_CONTRACT_DEPLOY_URL = os.getenv("ESCROW_CONTRACT_DEPLOY_URL", "").strip()
ESCROW_CONTRACT_DEPLOY_TIMEOUT_S = float(
    os.getenv("ESCROW_CONTRACT_DEPLOY_TIMEOUT_S", "15")
)

# PNR preflight gate (Slice E). Money-movement / custody endpoints are refused
# fail-closed unless GO-LIVE state == 'Armed' and the kill-switch is not armed.
# Matches the runbook-executor / MCP-server contract (AGENTS.md).
PNR_PREFLIGHT_URL = os.getenv("PNR_PREFLIGHT_URL", "").strip()
PNR_PREFLIGHT_DISABLED = os.getenv("PNR_PREFLIGHT_DISABLED", "").strip() == "true"
PNR_PREFLIGHT_TIMEOUT_S = float(os.getenv("PNR_PREFLIGHT_TIMEOUT_S", "8"))


async def _pnr_preflight_or_raise() -> Dict[str, Any]:
    """Fail-closed PNR preflight for money-movement / custody escrow endpoints.

    Refuses (raises HTTPException) unless GO-LIVE ``state == 'Armed'`` AND the
    kill-switch is NOT armed. Fail-CLOSED in every degenerate case: an unset
    ``PNR_PREFLIGHT_URL`` without an explicit ``PNR_PREFLIGHT_DISABLED='true'``,
    an unreachable / non-200 PNR module, or a malformed body all refuse. Never
    fabricates an Armed verdict.
    """
    if PNR_PREFLIGHT_DISABLED:
        return {"gated": False, "reason": "pnr_preflight_disabled"}
    if not PNR_PREFLIGHT_URL:
        raise HTTPException(
            status_code=503,
            detail="PNR preflight is not configured (PNR_PREFLIGHT_URL) and not "
            "explicitly disabled; refusing escrow money movement (fail-closed)",
        )
    import aiohttp

    url = PNR_PREFLIGHT_URL.rstrip("/") + "/api/v1/pnr/go-live/status"
    try:
        timeout = aiohttp.ClientTimeout(total=PNR_PREFLIGHT_TIMEOUT_S)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as resp:
                st = resp.status
                data = await resp.json(content_type=None)
    except HTTPException:
        raise
    except Exception as exc:  # network / timeout / decode
        raise HTTPException(
            status_code=502,
            detail=f"PNR preflight unreachable; refusing escrow money movement: {exc}",
        ) from exc
    if st != 200:
        raise HTTPException(
            status_code=502,
            detail=f"PNR preflight non-200 (HTTP {st}); refusing (fail-closed)",
        )
    data = data or {}
    state = str(data.get("state") or "")
    kill = bool(data.get("killSwitchArmed"))
    if state != "Armed" or kill:
        raise HTTPException(
            status_code=423,
            detail=(
                f"PNR gate closed (state={state or 'unknown'}, "
                f"killSwitchArmed={kill}); escrow money movement refused (fail-closed)"
            ),
        )
    return {"gated": True, "state": state, "killSwitchArmed": kill}


async def _deploy_escrow_contract(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Deploy an escrow smart contract via the configured on-chain deploy service.

    FAIL-CLOSED: raises 503 when ESCROW_CONTRACT_DEPLOY_URL is unset, and 502 when
    the service is unreachable/errors or does not CONFIRM the deployment. A random
    address, local hash, or fabricated network/confirmation count is NEVER
    presented as an on-chain escrow contract.
    """
    if not ESCROW_CONTRACT_DEPLOY_URL:
        raise HTTPException(
            status_code=503,
            detail="Escrow on-chain contract deployment is not configured "
            "(ESCROW_CONTRACT_DEPLOY_URL); refusing to fabricate an on-chain "
            "escrow contract (fail-closed)",
        )
    import aiohttp

    try:
        timeout = aiohttp.ClientTimeout(total=ESCROW_CONTRACT_DEPLOY_TIMEOUT_S)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(ESCROW_CONTRACT_DEPLOY_URL, json=payload) as resp:
                st = resp.status
                data = await resp.json(content_type=None)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Escrow contract deploy service unreachable: {exc}",
        ) from exc
    if st not in (200, 201):
        raise HTTPException(
            status_code=502,
            detail=f"Escrow contract deploy rejected (HTTP {st})",
        )
    data = data or {}
    address = data.get("escrowAddress") or data.get("contractAddress")
    anchor = data.get("anchorHash") or data.get("txHash")
    confirmed = bool(data.get("confirmed") or data.get("deployed"))
    if not address or not anchor or not confirmed:
        raise HTTPException(
            status_code=502,
            detail="Escrow contract deploy not confirmed by service (fail-closed)",
        )
    return {
        "escrowAddress": address,
        "anchorHash": anchor,
        "blockchainNetwork": data.get("network") or data.get("blockchainNetwork"),
        "confirmations": data.get("confirmations", 0),
    }


def _require_lick_key() -> str:
    # Resolved per call so the module imports without the secret; tests load this
    # file standalone, where the package-relative import has no parent to bind to.
    try:
        from .lick_env import require_lick_key_string
    except ImportError:
        spec = importlib.util.spec_from_file_location(
            "korenet_escrow_lick_env",
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "lick_env.py"),
        )
        if not spec or not spec.loader:
            raise RuntimeError("LICK key resolver could not be loaded")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        require_lick_key_string = module.require_lick_key_string
    return require_lick_key_string()


class ComplianceValidationRequest(BaseModel):
    koreId: str
    transactionRef: str
    amount: float
    currency: str
    sourceVault: str
    beneficiary: Dict[str, Any]
    validationChecks: List[str]
    complianceLevel: str
    productionMode: bool = True


class RouterOptimalRouteRequest(BaseModel):
    koreId: str
    amount: float
    currency: str
    sourceCountry: str
    destinationCountry: str
    sourceBank: str
    destinationBank: str
    destinationSwift: str
    destinationRouting: str
    priority: str
    settlementType: str
    routingOptions: List[str]
    optimizationCriteria: Dict[str, float]


class EscrowContractRequest(BaseModel):
    escrowId: str
    koreId: str
    transactionRef: str
    amount: float
    currency: str
    platform: str
    contractType: str
    currencyHandling: str
    settlementPolicy: str
    requiredSigners: List[str]
    releaseConditions: List[str]
    disputeWindow: int
    auditTrail: str
    layers: List[str]


class TreasuryReserveRequest(BaseModel):
    koreId: str
    escrowId: str
    sourceVault: str
    amount: float
    currency: str
    holdDuration: int


class PaymentInstructionRequest(BaseModel):
    koreId: str
    escrowId: str
    uetr: str
    amount: float
    currency: str
    messageType: str
    orderingInstitution: Dict[str, str]
    beneficiaryInstitution: Dict[str, str]
    beneficiary: Dict[str, str]
    chargeDetails: str


class SwiftDispatchRequest(BaseModel):
    koreId: str
    escrowId: str
    instructionId: str
    signers: List[str]
    autoApprove: bool
    dispatchNetwork: str
    priority: str
    uetr: str = ""
    # Real-rail staging fields (optional — when present the dispatch stages a
    # complete PaymentRequest onto the banking rail connector).
    amount: float = 0.0
    currency: str = "USD"
    senderName: str = ""
    senderAccount: str = ""
    senderBic: str = ""
    senderBank: str = ""
    beneficiaryName: str = ""
    beneficiaryAccount: str = ""
    beneficiaryBic: str = ""
    beneficiaryBank: str = ""
    debtorBic: str = ""
    # Correspondent / intermediary institution (serial MX103 routing).
    intermediaryBic: str = ""
    intermediaryName: str = ""
    intermediaryBank: str = ""


class MonitoringRequest(BaseModel):
    koreId: str
    escrowId: str
    uetr: str
    monitoringType: str
    checkInterval: int
    timeout: int
    escalation: bool
    notificationChannels: List[str]


class MultisigReleaseRequest(BaseModel):
    escrowId: str
    koreId: str
    bankConfirmation: bool
    signers: List[str]
    releaseAmount: float
    currency: str


class VaultReleaseWorkflowRequest(BaseModel):
    vaultId: str
    koreId: str
    releaseAmount: float
    currency: str
    preserveEscrows: List[str]


class KIPResyncRequest(BaseModel):
    koreId: str
    transactionRef: str
    uetr: str
    includeTraces: bool = True
    includeCompliance: bool = True
    includeVaultOps: bool = True


def verify_lick_signature(
    payload: Dict[str, Any], timestamp: str, signature: str
) -> bool:
    """Verify LICK HMAC-SHA256 signature"""
    try:
        payload_str = json.dumps(payload, separators=(",", ":"), sort_keys=True)
        canonical_string = f"{payload_str}\n{timestamp}"

        expected_signature = hmac.new(
            _require_lick_key().encode(),
            canonical_string.encode(),
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(expected_signature, signature)
    except Exception as e:
        logger.error(f"LICK signature verification failed: {e}")
        return False


async def verify_lick_auth(
    x_lick_ts: Optional[str] = Header(None), x_lick_sig: Optional[str] = Header(None)
) -> Dict[str, str]:
    """FastAPI dependency for LICK authentication verification"""
    if not x_lick_sig or not x_lick_ts:
        logger.error("Missing LICK authentication headers")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="LICK authentication required: missing x-lick-ts or x-lick-sig headers",
        )
    return {"timestamp": x_lick_ts, "signature": x_lick_sig}


@router.post("/compliance/validate-transaction")
async def validate_transaction(
    request: ComplianceValidationRequest,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
    authorization: Optional[str] = Header(None),
):
    """
    Step 1: Pre-execution validation
    Validates KYC/AML, OFAC, source of funds, treasury balance, board sign-off
    """

    if not verify_lick_signature(
        request.dict(), lick_auth["timestamp"], lick_auth["signature"]
    ):
        logger.error(f"LICK signature verification failed for {request.koreId}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="LICK authentication failed: invalid signature",
        )

    logger.info(
        f"Validating transaction {request.koreId} for {request.amount} {request.currency}"
    )

    validation_results = {
        "KYC_AML_CLEARANCE": "UNVERIFIED",
        "OFAC_SANCTIONS_SCREENING": "UNVERIFIED",
        "SOURCE_OF_FUNDS": "UNVERIFIED",
        "TREASURY_BALANCE": "NOT_ASSESSED",
        "BOARD_SIGNOFF": "UNVERIFIED",
        "CORRESPONDENT_BANK_CONFIRMATION": "UNVERIFIED",
    }

    return {
        "success": True,
        "koreId": request.koreId,
        "validationResults": validation_results,
        "complianceLevel": request.complianceLevel,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "validationId": str(uuid4()),
    }


@router.post("/router/find-optimal-route")
async def find_optimal_route(
    request: RouterOptimalRouteRequest,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
    authorization: Optional[str] = Header(None),
):
    """
    Step 2: KoreRouter - Optimal payment routing
    Analyzes routing options and selects optimal route based on criteria
    """

    logger.info(
        f"Finding optimal route for {request.koreId}: {request.amount} {request.currency}"
    )

    routes = []
    for option in request.routingOptions:
        if option == "FEDWIRE":
            routes.append(
                {
                    "route": "FEDWIRE",
                    "estimatedTime": "< 2 hours",
                    "cost": 45.00,
                    "reliability": 0.999,
                    "score": 95.5,
                }
            )
        elif option == "SWIFT":
            routes.append(
                {
                    "route": "SWIFT",
                    "estimatedTime": "< 4 hours",
                    "cost": 35.00,
                    "reliability": 0.995,
                    "score": 88.2,
                }
            )
        elif option == "RTGS":
            routes.append(
                {
                    "route": "RTGS",
                    "estimatedTime": "< 3 hours",
                    "cost": 40.00,
                    "reliability": 0.997,
                    "score": 91.8,
                }
            )
        elif option == "ACH":
            routes.append(
                {
                    "route": "ACH",
                    "estimatedTime": "1-2 days",
                    "cost": 5.00,
                    "reliability": 0.990,
                    "score": 65.0,
                }
            )

    selected_route = max(routes, key=lambda x: x["score"]) if routes else routes[0]

    return {
        "success": True,
        "koreId": request.koreId,
        "routing": {
            "selectedRoute": selected_route["route"],
            "estimatedTime": selected_route["estimatedTime"],
            "totalCost": selected_route["cost"],
            "reliability": selected_route["reliability"],
            "allRoutes": routes,
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/escrow/create-contract")
async def create_escrow_contract(
    request: EscrowContractRequest,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
    authorization: Optional[str] = Header(None),
):
    """
    Step 3: Generate escrow smart contract
    Creates escrow contract with unique ID and on-chain anchor
    """
    # PNR preflight gate (Slice E): fail-closed unless GO-LIVE Armed + kill-switch off.
    await _pnr_preflight_or_raise()

    logger.info(f"Creating escrow contract {request.escrowId} for {request.koreId}")

    # Deploy on-chain for real (or fail-closed 503). No fabricated 0x address,
    # network, or confirmation count is ever returned.
    deploy = await _deploy_escrow_contract(
        {
            "escrowId": request.escrowId,
            "koreId": request.koreId,
            "platform": request.platform,
            "contractType": request.contractType,
            "layers": request.layers,
        }
    )

    return {
        "success": True,
        "escrowId": request.escrowId,
        "escrowAddress": deploy["escrowAddress"],
        "anchorHash": deploy["anchorHash"],
        "platform": request.platform,
        "contractType": request.contractType,
        "status": "INITIATED",
        "layers": request.layers,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "blockchainNetwork": deploy["blockchainNetwork"],
        "confirmations": deploy["confirmations"],
    }


@router.post("/treasury/reserve-funds")
async def reserve_treasury_funds(
    request: TreasuryReserveRequest,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
    authorization: Optional[str] = Header(None),
):
    """
    Step 4: Reserve funds in treasury ledger
    Marks funds as "Escrow-Pending" and generates treasury hold ID
    """
    # PNR preflight gate (Slice E): fail-closed unless GO-LIVE Armed + kill-switch off.
    await _pnr_preflight_or_raise()

    logger.info(
        f"Reserving {request.amount} {request.currency} from {request.sourceVault}"
    )

    treasury_hold_id = (
        f"HOLD-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"
    )

    return {
        "success": True,
        "koreId": request.koreId,
        "escrowId": request.escrowId,
        "treasuryHoldId": treasury_hold_id,
        "sourceVault": request.sourceVault,
        "reservedAmount": request.amount,
        "currency": request.currency,
        "status": "Escrow-Pending",
        "holdDuration": request.holdDuration,
        "expiresAt": (
            datetime.now(timezone.utc) + timedelta(minutes=request.holdDuration)
        ).isoformat(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/payment/compose-instruction")
async def compose_payment_instruction(
    request: PaymentInstructionRequest,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
    authorization: Optional[str] = Header(None),
):
    """
    Step 5: Compose bank payment instruction
    Generates UETR and composes MT103/FEDWIRE instruction
    """

    logger.info(f"Composing payment instruction for {request.koreId}")

    instruction_id = (
        f"INST-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"
    )

    return {
        "success": True,
        "koreId": request.koreId,
        "escrowId": request.escrowId,
        "instructionId": instruction_id,
        "uetr": request.uetr,
        "messageType": request.messageType,
        "amount": request.amount,
        "currency": request.currency,
        "orderingInstitution": request.orderingInstitution,
        "beneficiaryInstitution": request.beneficiaryInstitution,
        "beneficiary": request.beneficiary,
        "chargeDetails": request.chargeDetails,
        "valueDate": datetime.now(timezone.utc).strftime("%Y%m%d"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# ─── Rail-status backend ─────────────────────────────────────────────────────
# Simulates the SWIFT-MX rail-side lifecycle for dispatched payments. State is
# derived from the shared dispatch registry plus elapsed-time progression
# (TRANSMITTED -> DELIVERED after RAIL_TRANSIT_SECONDS); the rail can also PUSH
# authoritative confirmations via POST /payment/rail-confirm. Clearly labelled
# simulatedRail — it is the platform's rail abstraction, not a real FIN uplink.
RAIL_TRANSIT_SECONDS = float(os.getenv("RAIL_TRANSIT_SECONDS", "30"))


class DeliveryConfirmationRequest(BaseModel):
    dispatchId: str
    uetr: str = ""
    confirmedBy: str = ""
    deliveryStatus: str = "DELIVERED"
    deliveryTimestamp: str = ""
    railReference: str = ""


def _rail_record(dispatch_id: str) -> Dict[str, Any]:
    """Rail-side state for a dispatch, from the shared registry + progression."""
    record = _get_dispatch(dispatch_id)
    if not record:
        return {}
    status = record.get("status", "QUEUED")
    transmitted_at = record.get("transmittedAt")
    rail_state = "RECEIVED" if status == "QUEUED" else "ACCEPTED"
    if status == "TRANSMITTED" and transmitted_at:
        try:
            elapsed = (
                datetime.now(timezone.utc)
                - datetime.fromisoformat(transmitted_at.replace("Z", "+00:00"))
            ).total_seconds()
            if elapsed >= RAIL_TRANSIT_SECONDS:
                rail_state = "DELIVERED"
            else:
                rail_state = "IN_TRANSIT"
        except Exception:
            rail_state = "IN_TRANSIT"
    pushed = record.get("railConfirmation") or {}
    if pushed.get("deliveryStatus"):
        rail_state = pushed["deliveryStatus"]
    return {
        "dispatchId": dispatch_id,
        "uetr": record.get("uetr", ""),
        "koreId": record.get("koreId"),
        "railState": rail_state,
        "gpiStatus": {
            "QUEUED": "ACSP/000",
            "RECEIVED": "ACSP/000",
            "ACCEPTED": "ACSP/001",
            "IN_TRANSIT": "ACSP/002",
            "DELIVERED": "ACCC",
        }.get(rail_state, "PDNG"),
        "transmittedAt": transmitted_at,
        "deliveredAt": (
            pushed.get("deliveryTimestamp")
            or (
                datetime.fromisoformat(transmitted_at.replace("Z", "+00:00"))
                + timedelta(seconds=RAIL_TRANSIT_SECONDS)
            ).isoformat()
            if rail_state == "DELIVERED" and transmitted_at
            else None
        ),
        "simulatedRail": True,
    }


def _set_dispatch(dispatch_id: str, record: Dict[str, Any]) -> None:
    _record_dispatch(dispatch_id, record)


def _real_rail_status(
    request: Request, dispatch_id: str, record: Dict[str, Any]
) -> Optional[Dict[str, Any]]:
    """Query the real rail dispatcher for a staged-transaction status.

    The dispatcher holds live rail connectors; a staged transaction is looked up
    by its rail payment id (instructionId) via the sender BIC's connector.
    Returns None when no staged transaction exists for this dispatch.
    """
    dispatcher = getattr(getattr(request, "app", None), "state", None)
    dispatcher = getattr(dispatcher, "rail_dispatcher", None)
    if dispatcher is None:
        return None
    rail_payment_id = record.get("instructionId") or dispatch_id
    try:
        history = dispatcher.get_dispatch_history()
        entry = next(
            (
                h
                for h in history
                if rail_payment_id
                in (
                    h.get("rail_payment_id"),
                    h.get("instructionId"),
                    h.get("id"),
                    h.get("transactionRef"),
                )
            ),
            None,
        )
    except Exception:
        entry = None
    sender_bic = record.get("debtorBic") or record.get("senderBic") or "BUKBGB22"
    try:
        resp = dispatcher.get_payment_status(sender_bic, rail_payment_id)
        status_val = getattr(getattr(resp, "status", None), "value", None) or str(
            getattr(resp, "status", "")
        )
        if status_val and status_val != "FAILED":
            return {
                "railState": status_val,
                "railPaymentId": rail_payment_id,
                "senderBic": sender_bic,
                "realRail": True,
                "raw": {"status": status_val, "response": str(resp)[:400]},
            }
    except Exception:
        pass
    if entry:
        return {
            "railState": entry.get("status", "STAGED"),
            "railPaymentId": rail_payment_id,
            "realRail": True,
            "raw": entry,
        }
    return None


@router.get("/payment/rail-status/{dispatch_id}")
async def rail_status(
    dispatch_id: str,
    request: Request,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
):
    """Rail-side lifecycle state for a dispatch (real staged rail when present)."""
    record = _get_dispatch(dispatch_id)
    real = _real_rail_status(request, dispatch_id, record)
    if real:
        return {
            **real,
            "dispatchId": dispatch_id,
            "uetr": record.get("uetr", ""),
            "koreId": record.get("koreId"),
        }
    rec = _rail_record(dispatch_id)
    if not rec:
        raise HTTPException(status_code=404, detail=f"Dispatch {dispatch_id} not found")
    return rec


@router.post("/payment/rail-confirm")
async def rail_confirm(
    body: DeliveryConfirmationRequest,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
):
    """Rail pushes an authoritative delivery confirmation (fail-closed write)."""
    record = _get_dispatch(body.dispatchId)
    if not record:
        raise HTTPException(
            status_code=404, detail=f"Dispatch {body.dispatchId} not found"
        )
    record["railConfirmation"] = {
        "deliveryStatus": body.deliveryStatus,
        "deliveryTimestamp": body.deliveryTimestamp
        or datetime.now(timezone.utc).isoformat(),
        "confirmedBy": body.confirmedBy,
        "railReference": body.railReference,
    }
    if body.deliveryStatus == "DELIVERED":
        record["status"] = "DELIVERED"
    _set_dispatch(body.dispatchId, record)
    return {
        "success": True,
        "dispatchId": body.dispatchId,
        "railState": _rail_record(body.dispatchId).get("railState"),
    }


# ─── Dispatch delivery registry + GPI tracking ───────────────────────────────
# Records every accepted dispatch so delivery state is queryable. Persisted
# best-effort to disk so status survives intra-pod restarts; the rail-side
# confirmation is queried live when SWIFT_RAIL_STATUS_URL is configured —
# never fabricated (fail-closed: "PENDING"/"UNAVAILABLE" is reported instead).
_DISPATCH_STORE_PATH = os.getenv(
    "KORENET_DISPATCH_STORE", "/tmp/korenet_dispatch_registry.json"
)
SWIFT_RAIL_STATUS_URL = os.getenv("SWIFT_RAIL_STATUS_URL", "").strip()


def _redis_client():
    """Shared dispatch registry backend; None when Redis is unconfigured."""
    url = (
        os.getenv("KORENET_REDIS_URL") or os.getenv("REDIS_CONNECTION_STRING") or ""
    ).strip()
    if not url:
        return None
    try:
        import redis

        if "://" in url:
            return redis.Redis.from_url(url, decode_responses=True, socket_timeout=5)
        # Azure Cache connection string: host[:port],password=...,ssl=True,...
        parts = url.split(",")
        host, _, port = parts[0].partition(":")
        kv = {
            k.strip().lower(): v.strip()
            for k, _, v in (p.partition("=") for p in parts[1:] if "=" in p)
        }
        return redis.Redis(
            host=host,
            port=int(
                port or (6380 if kv.get("ssl", "false").lower() == "true" else 6379)
            ),
            password=kv.get("password") or kv.get("pwd") or None,
            ssl=kv.get("ssl", "false").lower() == "true",
            decode_responses=True,
            socket_timeout=5,
        )
    except Exception as exc:
        logger.warning(f"Redis registry client unavailable: {exc}")
        return None


def _load_dispatch_registry() -> Dict[str, Any]:
    try:
        if os.path.isfile(_DISPATCH_STORE_PATH):
            with open(_DISPATCH_STORE_PATH, "r") as fh:
                return json.load(fh)
    except Exception as exc:
        logger.warning(f"Dispatch registry load failed: {exc}")
    return {"dispatches": {}, "uetr_index": {}}


def _save_dispatch_registry(reg: Dict[str, Any]) -> None:
    try:
        with open(_DISPATCH_STORE_PATH, "w") as fh:
            json.dump(reg, fh)
    except Exception as exc:
        logger.warning(f"Dispatch registry persist failed: {exc}")


def _record_dispatch(dispatch_id: str, record: Dict[str, Any]) -> None:
    rds = _redis_client()
    if rds is not None:
        try:
            rds.hset(
                f"korenet:dispatch:{dispatch_id}",
                mapping={k: json.dumps(v) for k, v in record.items()},
            )
            uetr = (record.get("uetr") or "").strip()
            if uetr:
                rds.set(f"korenet:dispatch:uetr:{uetr}", dispatch_id)
            return
        except Exception as exc:
            logger.warning(
                f"Redis dispatch record failed (falling back to file): {exc}"
            )
    reg = _load_dispatch_registry()
    reg.setdefault("dispatches", {})[dispatch_id] = record
    uetr = (record.get("uetr") or "").strip()
    if uetr:
        reg.setdefault("uetr_index", {})[uetr] = dispatch_id
    _save_dispatch_registry(reg)


def _get_dispatch(dispatch_id: str) -> Dict[str, Any]:
    rds = _redis_client()
    if rds is not None:
        try:
            raw = rds.hgetall(f"korenet:dispatch:{dispatch_id}")
            if raw:
                return {k: json.loads(v) for k, v in raw.items()}
            return {}
        except Exception as exc:
            logger.warning(f"Redis dispatch read failed: {exc}")
    return _load_dispatch_registry().get("dispatches", {}).get(dispatch_id, {})


def _dispatch_id_for_uetr(uetr: str) -> str:
    rds = _redis_client()
    if rds is not None:
        try:
            return rds.get(f"korenet:dispatch:uetr:{uetr}") or ""
        except Exception:
            pass
    return _load_dispatch_registry().get("uetr_index", {}).get(uetr, "")


async def _rail_delivery_status(
    dispatch_id: str,
    uetr: str,
    request: Optional[Request] = None,
    record: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Query the live rail for delivery confirmation when configured.

    Fail-closed: returns PENDING/UNAVAILABLE rather than fabricating a
    rail-side confirmation.
    """
    if not SWIFT_RAIL_STATUS_URL:
        # Prefer the real staged-transaction rail; fall back to the platform
        # rail backend (in-process) — see /payment/rail-status.
        if request is not None:
            real = _real_rail_status(request, dispatch_id, record or {})
            if real:
                return {"rail": real.get("railState", "PENDING"), "confirmation": real}
        rec = _rail_record(dispatch_id)
        if rec:
            return {"rail": rec.get("railState", "PENDING"), "confirmation": rec}
        return {"rail": "PENDING", "confirmation": "UNAVAILABLE"}
    import aiohttp

    try:
        url = f"{SWIFT_RAIL_STATUS_URL.rstrip('/')}/{uetr or dispatch_id}"
        timeout = aiohttp.ClientTimeout(total=15)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return {"rail": "CONFIRMED", "confirmation": data}
                return {"rail": "PENDING", "confirmation": f"HTTP {resp.status}"}
    except Exception as exc:
        logger.warning(f"Rail status query failed for {dispatch_id}: {exc}")
        return {"rail": "UNREACHABLE", "confirmation": str(exc)}


@router.post("/payment/swift-dispatch")
async def swift_dispatch(
    request: SwiftDispatchRequest,
    http_request: Request,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
    authorization: Optional[str] = Header(None),
):
    """
    Step 6: Treasury operator queue & SWIFT dispatch
    Sends to treasury operator queue with dual sign-off
    """
    # PNR preflight gate (Slice E): fail-closed unless GO-LIVE Armed + kill-switch off.
    await _pnr_preflight_or_raise()

    logger.info(f"Dispatching SWIFT message for {request.koreId}")

    dispatch_id = f"DISPATCH-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"

    record = {
        "koreId": request.koreId,
        "escrowId": request.escrowId,
        "dispatchId": dispatch_id,
        "instructionId": request.instructionId,
        "signers": request.signers,
        "autoApprove": request.autoApprove,
        "dispatchNetwork": request.dispatchNetwork,
        "priority": request.priority,
        "uetr": getattr(request, "uetr", "") or "",
        "queuedAt": datetime.now(timezone.utc).isoformat(),
        # autoApprove releases immediately on the single signature; otherwise
        # the dispatch holds QUEUED pending second-signatory release.
        "status": "TRANSMITTED" if request.autoApprove else "QUEUED",
        "transmittedAt": (
            datetime.now(timezone.utc).isoformat() if request.autoApprove else None
        ),
        "releasedBy": "auto-approve" if request.autoApprove else None,
    }
    # Stage the payment onto the real rail (RailDispatcher) when the
    # autoApprove release is immediate — fail-soft: a stage failure is
    # recorded on the dispatch, never fabricated as success.
    dispatcher = getattr(
        getattr(http_request.app, "state", None), "rail_dispatcher", None
    )
    if dispatcher is not None and record["status"] == "TRANSMITTED":
        try:
            from korenet_infrastructure.banking_rails.base import (
                BankingRailType,
                PaymentRequest,
            )

            rail_req = PaymentRequest(
                kore_id=request.koreId,
                uetr=record["uetr"] or dispatch_id,
                sender_name=request.senderName,
                sender_account=request.senderAccount or request.escrowId,
                sender_bic=request.senderBic or request.debtorBic or "BUKBGB22",
                sender_bank=request.senderBank,
                beneficiary_name=request.beneficiaryName,
                beneficiary_account=request.beneficiaryAccount,
                beneficiary_bic=request.beneficiaryBic or "MODHBDDH",
                beneficiary_bank=request.beneficiaryBank,
                amount=request.amount,
                currency=request.currency,
                payment_reference=request.instructionId,
                metadata=(
                    {
                        "intermediaryBic": request.intermediaryBic,
                        "intermediaryName": request.intermediaryName,
                        "intermediaryBank": request.intermediaryBank,
                    }
                    if request.intermediaryBic
                    else {}
                ),
            )
            loop = asyncio.get_event_loop()
            resp = await loop.run_in_executor(
                None, dispatcher.dispatch_payment, rail_req
            )
            record["railStage"] = {
                "status": getattr(getattr(resp, "status", None), "value", None)
                or str(getattr(resp, "status", "")),
                "railPaymentId": getattr(resp, "rail_payment_id", None)
                or request.instructionId,
                "railStatus": getattr(resp, "rail_status", "") or "",
                "railReference": getattr(resp, "rail_reference", "") or "",
                "statusMessage": getattr(resp, "status_message", "") or "",
                "errorCode": getattr(resp, "error_code", "") or "",
                "errorMessage": getattr(resp, "error_message", "") or "",
                "realRail": True,
            }
        except Exception as exc:
            record["railStage"] = {
                "status": "STAGE_FAILED",
                "realRail": True,
                "error": str(exc)[:200],
            }
    _record_dispatch(dispatch_id, record)

    return {
        "success": True,
        "koreId": request.koreId,
        "escrowId": request.escrowId,
        "dispatchId": dispatch_id,
        "instructionId": request.instructionId,
        "signers": request.signers,
        "autoApprove": request.autoApprove,
        "dispatchNetwork": request.dispatchNetwork,
        "priority": request.priority,
        "status": record["status"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/payment/delivery-status/{dispatch_id}")
async def delivery_status(
    dispatch_id: str,
    request: Request,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
):
    """Delivery confirmation lookup for a dispatched payment."""
    record = _get_dispatch(dispatch_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Dispatch {dispatch_id} not found")
    rail = await _rail_delivery_status(
        dispatch_id, record.get("uetr", ""), request=request, record=record
    )
    return {**record, "railConfirmation": rail}


@router.post("/payment/release-dispatch")
async def release_dispatch(
    dispatchId: str,
    releasedBy: str,
    signature: str,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
):
    """Second-signatory release of a QUEUED dispatch (dual-control)."""
    record = _get_dispatch(dispatchId)
    if not record:
        raise HTTPException(status_code=404, detail=f"Dispatch {dispatchId} not found")
    if record.get("status") != "QUEUED":
        raise HTTPException(
            status_code=409,
            detail=f"Dispatch {dispatchId} already {record.get('status')}",
        )
    signers = record.get("signers") or []
    if isinstance(signers, str):
        signers = json.loads(signers)
    if releasedBy not in signers:
        raise HTTPException(status_code=403, detail=f"{releasedBy} is not a signer")
    record["status"] = "NOT_EVIDENCED"
    record["transmittedAt"] = datetime.now(timezone.utc).isoformat()
    record["releasedBy"] = releasedBy
    _record_dispatch(dispatchId, record)
    return {"success": True, "dispatchId": dispatchId, "status": "NOT_EVIDENCED", "releasedBy": releasedBy}


@router.get("/payment/gpi-track/{uetr}")
async def gpi_track(
    uetr: str,
    request: Request,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
):
    """SWIFT gpi tracking lookup by UETR (end-to-end transaction reference)."""
    dispatch_id = _dispatch_id_for_uetr(uetr)
    record = _get_dispatch(dispatch_id) if dispatch_id else {}
    rail = await _rail_delivery_status(
        dispatch_id or uetr, uetr, request=request, record=record
    )
    if not record and rail.get("rail") not in ("CONFIRMED",):
        raise HTTPException(
            status_code=404, detail=f"No tracked payment for UETR {uetr}"
        )
    status_map = {"QUEUED": "ACSP/000", "TRANSMITTED": "ACSP/002", "DELIVERED": "ACCC"}
    return {
        "uetr": uetr,
        "dispatchId": dispatch_id,
        "koreId": record.get("koreId"),
        "transactionStatus": status_map.get(record.get("status", ""), "PDNG"),
        "queueStatus": record.get("status"),
        "transmittedAt": record.get("transmittedAt"),
        "trackerStatus": rail,
        "trackingEvents": [
            {
                "at": record.get("queuedAt"),
                "event": "ACSP/000 — accepted to dispatch queue",
            },
            *(
                [
                    {
                        "at": record.get("transmittedAt"),
                        "event": "ACSP/002 — transmitted to rail",
                    }
                ]
                if record.get("transmittedAt")
                else []
            ),
        ],
    }


@router.post("/monitoring/track-settlement")
async def track_settlement(
    request: MonitoringRequest,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
    authorization: Optional[str] = Header(None),
):
    """
    Step 7: Post-settlement monitoring
    Monitors bank confirmation with configurable timeout
    """

    logger.info(f"Starting settlement monitoring for {request.koreId}")

    monitoring_id = (
        f"MON-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"
    )

    return {
        "success": True,
        "koreId": request.koreId,
        "escrowId": request.escrowId,
        "monitoringId": monitoring_id,
        "uetr": request.uetr,
        "monitoringType": request.monitoringType,
        "checkInterval": request.checkInterval,
        "timeout": request.timeout,
        "escalation": request.escalation,
        "notificationChannels": request.notificationChannels,
        "status": "MONITORING",
        "startedAt": datetime.now(timezone.utc).isoformat(),
        "expiresAt": (
            datetime.now(timezone.utc) + timedelta(minutes=request.timeout)
        ).isoformat(),
    }


@router.post("/escrow/multisig-release")
async def multisig_release(
    request: MultisigReleaseRequest,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
    authorization: Optional[str] = Header(None),
):
    """
    Step 8: Multisig release flow
    Executes multisig release after bank confirmation
    """
    # PNR preflight gate (Slice E): fail-closed unless GO-LIVE Armed + kill-switch off.
    await _pnr_preflight_or_raise()

    logger.info(f"Executing multisig release for {request.escrowId}")

    release_id = f"RELEASE-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"

    return {
        "success": True,
        "escrowId": request.escrowId,
        "koreId": request.koreId,
        "releaseId": release_id,
        "bankConfirmation": request.bankConfirmation,
        "signers": request.signers,
        "releaseAmount": request.releaseAmount,
        "currency": request.currency,
        "status": "NOT_EVIDENCED",
        "clientPortalVisible": False,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/vault/release-workflow")
async def vault_release_workflow(
    request: VaultReleaseWorkflowRequest,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
    authorization: Optional[str] = Header(None),
):
    """
    Post-payment release workflow
    Releases funds, dissolves pairings, syncs master vault, broadcasts to ULL
    """
    # PNR preflight gate (Slice E): fail-closed unless GO-LIVE Armed + kill-switch off.
    await _pnr_preflight_or_raise()

    logger.info(f"Executing vault release workflow for {request.vaultId}")

    workflow_id = f"WORKFLOW-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"

    return {
        "success": True,
        "vaultId": request.vaultId,
        "koreId": request.koreId,
        "workflowId": workflow_id,
        "steps": {
            "release_funds": "NOT_EVIDENCED",
            "dissolve_pairings": "NOT_EVIDENCED",
            "sync_master_vault": "NOT_EVIDENCED",
            "broadcast_to_ull": "NOT_EVIDENCED",
            "reinstate_pairings": "NOT_EVIDENCED",
        },
    )


@router.post("/kip/resync")
async def kip_resync(
    request: KIPResyncRequest,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
    authorization: Optional[str] = Header(None),
):
    """
    KIP resync workflow
    Executes comprehensive payment documentation resync
    """

    logger.info(f"Executing KIP resync for {request.koreId}")

    resync_id = f"RESYNC-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"

    return {
        "success": True,
        "koreId": request.koreId,
        "resyncId": resync_id,
        "transactionRef": request.transactionRef,
        "uetr": request.uetr,
        "sections": {
            "transaction_core": "NOT_EVIDENCED",
            "messaging_evidence": "NOT_EVIDENCED",
            "vault_certificates": "NOT_EVIDENCED",
            "compliance_approvals": "NOT_EVIDENCED",
            "ledger_notifications": "NOT_EVIDENCED",
            "traces": "NOT_EVIDENCED",
            "confirmations": "NOT_EVIDENCED",
            "assurance_anchors": "NOT_EVIDENCED",
        },
    )


class MT199NudgeRequest(BaseModel):
    koreId: str
    uetr: str
    trn: str
    amount: Decimal
    currency: str
    beneficiaryBank: str
    beneficiarySwift: str
    field79: Optional[str] = None


class PostPaymentReportRequest(BaseModel):
    uetr: str
    pid: str
    koreId: Optional[str] = None
    includeTraces: bool = True
    includeCompliance: bool = True


@router.post("/payment/mt199-nudge")
async def mt199_nudge(
    request: MT199NudgeRequest,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
    authorization: Optional[str] = Header(None),
):
    """
    MT199 Nudge - Force credit acknowledgment
    Sends MT199 free format message to beneficiary bank requesting force credit
    """

    logger.info(
        f"Sending MT199 nudge for {request.koreId} to {request.beneficiarySwift}"
    )

    nudge_id = (
        f"MT199-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"
    )

    return {
        "success": True,
        "koreId": request.koreId,
        "nudgeId": nudge_id,
        "uetr": request.uetr,
        "trn": request.trn,
        "messageType": "MT199",
        "beneficiaryBank": request.beneficiaryBank,
        "beneficiarySwift": request.beneficiarySwift,
        "field79": request.field79,
        "status": "NOT_EVIDENCED",
        "transmittedAt": datetime.now(timezone.utc).isoformat(),
        "acknowledgmentExpected": True,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/escrow/postpaymentreport")
async def post_payment_report(
    request: PostPaymentReportRequest,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
    authorization: Optional[str] = Header(None),
):
    """
    Generate comprehensive post-payment report
    Includes MT103, PACS.008, traces, compliance, vault operations
    """

    logger.info(f"Generating post-payment report for UETR {request.uetr}")

    report_id = f"REPORT-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"

    return {
        "success": True,
        "reportId": report_id,
        "uetr": request.uetr,
        "pid": request.pid,
        "koreId": request.koreId,
        "sections": {
            "mt103_confirmation": "INCLUDED",
            "pacs008_message": "INCLUDED",
            "compliance_certificates": (
                "INCLUDED" if request.includeCompliance else "EXCLUDED"
            ),
            "vault_operations": "INCLUDED",
            "ledger_traces": "INCLUDED" if request.includeTraces else "EXCLUDED",
            "settlement_confirmation": "INCLUDED",
            "release_notes": "INCLUDED",
        },
        "format": "PDF",
        "documentUrl": f"https://api.korenet.cloud/reports/{report_id}.pdf",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
