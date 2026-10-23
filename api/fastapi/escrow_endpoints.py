"""
KoreNet E2E Escrow Settlement API Endpoints
Implements the 8-step escrow workflow for comprehensive payment orchestration
"""

from fastapi import APIRouter, HTTPException, Header, status, Depends
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta, timezone
from uuid import uuid4
import hashlib
import hmac
import importlib.util
import os
import logging
import json

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Escrow Settlement"])

# On-chain escrow deployment (fail-closed). A random 0x address / local hash is
# NEVER presented as an on-chain escrow contract; the endpoint refuses (503)
# unless a real deploy service is configured and CONFIRMS the deployment.
ESCROW_CONTRACT_DEPLOY_URL = os.getenv("ESCROW_CONTRACT_DEPLOY_URL", "").strip()
ESCROW_CONTRACT_DEPLOY_TIMEOUT_S = float(
    os.getenv("ESCROW_CONTRACT_DEPLOY_TIMEOUT_S", "15")
)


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


# ---------------------------------------------------------------------------
# Real service wiring (infrastructure services - read-only usage pattern):
#   VaultManager               -> balance checks + real fund releases
#   KoreRouter                 -> real rail selection
#   ComplianceScreeningManager -> deterministic AML/PEP/sanctions screening
# Any missing backend fails the dependent handler closed (503), never fakes it.
# ---------------------------------------------------------------------------
try:
    from korenet_infrastructure.services.vault_manager import VaultManager
except ImportError:  # pragma: no cover - sparse test trees
    VaultManager = None

try:
    from korenet_infrastructure.services.kore_router import KoreRouter
except ImportError:  # pragma: no cover - sparse test trees
    KoreRouter = None

try:
    from korenet_infrastructure.services.compliance_screening import (
        ComplianceScreeningManager,
    )
except ImportError:  # pragma: no cover - sparse test trees
    ComplianceScreeningManager = None

try:
    from . import transaction_endpoints as _tx
except ImportError:  # pragma: no cover - top-level module import style
    try:
        import transaction_endpoints as _tx  # type: ignore
    except ImportError:
        _tx = None

_vault_manager = VaultManager() if VaultManager is not None else None
_kore_router = KoreRouter() if KoreRouter is not None else None
_compliance_screening = (
    ComplianceScreeningManager() if ComplianceScreeningManager is not None else None
)

# In-process workflow state stores. Every record here is created by a real
# gated handler in this module - nothing pre-seeds or fabricates state.
escrow_contracts_db: Dict[str, Dict[str, Any]] = {}
treasury_holds_db: Dict[str, Dict[str, Any]] = {}
payment_instructions_db: Dict[str, Dict[str, Any]] = {}
dispatch_queue_db: Dict[str, Dict[str, Any]] = {}
monitoring_db: Dict[str, Dict[str, Any]] = {}
escrow_releases_db: Dict[str, Dict[str, Any]] = {}


def _backend_unavailable(name: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={
            "code": "ESCROW_BACKEND_UNAVAILABLE",
            "message": f"{name} is not wired in this process (fail-closed)",
        },
    )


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

    validation_results: Dict[str, Any] = {}
    all_passed = True

    # KYC/AML + OFAC sanctions screening: real deterministic screening via the
    # ComplianceScreeningManager against the beneficiary entity. When the
    # screening service is unwired the result is NOT_EVALUATED, never PASSED.
    beneficiary_name = str(
        request.beneficiary.get("name")
        or request.beneficiary.get("beneficiaryName")
        or request.beneficiary.get("accountName")
        or ""
    )
    if _compliance_screening is not None and beneficiary_name:
        screening = _compliance_screening.screen_entity(
            entity_name=beneficiary_name,
            entity_type=str(request.beneficiary.get("type", "ENTITY")),
            screening_type="FULL",
            kore_id=request.koreId,
            amount_zar=(
                request.amount if request.currency.upper() == "ZAR" else 0.0
            ),
        )
        result_value = screening.overall_result.value
        validation_results["KYC_AML_CLEARANCE"] = (
            "PASSED" if result_value == "CLEAR" else "FLAGGED"
        )
        validation_results["OFAC_SANCTIONS_SCREENING"] = (
            "PASSED" if result_value == "CLEAR" else "FLAGGED"
        )
        validation_results["SCREENING_RISK_LEVEL"] = screening.risk_level.value
        validation_results["SCREENING_ID"] = screening.screening_id
        if result_value != "CLEAR":
            all_passed = False
    else:
        validation_results["KYC_AML_CLEARANCE"] = "NOT_EVALUATED"
        validation_results["OFAC_SANCTIONS_SCREENING"] = "NOT_EVALUATED"
        all_passed = False

    # Treasury balance: real check against the managed vault when the vault is
    # registered in this process. Unknown vault => NOT_EVALUATED, never
    # fabricated SUFFICIENT.
    if _vault_manager is not None:
        vault = _vault_manager.get_vault(request.sourceVault)
        if vault is not None:
            validation_results["TREASURY_BALANCE"] = (
                "SUFFICIENT" if vault.balance >= request.amount else "INSUFFICIENT"
            )
            if vault.balance < request.amount:
                all_passed = False
        else:
            validation_results["TREASURY_BALANCE"] = "VAULT_NOT_REGISTERED"
            all_passed = False
    else:
        validation_results["TREASURY_BALANCE"] = "NOT_EVALUATED"
        all_passed = False

    # Source-of-funds, board sign-off and correspondent-bank confirmation have
    # no in-process evidence source - reported honestly as NOT_EVALUATED.
    validation_results["SOURCE_OF_FUNDS"] = "NOT_EVALUATED"
    validation_results["BOARD_SIGNOFF"] = "NOT_EVALUATED"
    validation_results["CORRESPONDENT_BANK_CONFIRMATION"] = "NOT_EVALUATED"

    return {
        "success": True,
        "koreId": request.koreId,
        "validationResults": validation_results,
        "allRequiredPassed": all_passed,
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

    if _kore_router is None:
        raise _backend_unavailable("KoreRouter")

    # Real routing decision via KoreRouter (corridor/amount/currency/urgency).
    route = _kore_router.select_route(
        kore_id=request.koreId,
        uetr=str(uuid4()),
        sender_bic=request.sourceBank,
        receiver_bic=request.destinationSwift or request.destinationBank,
        amount=request.amount,
        currency=request.currency,
        beneficiary_country=request.destinationCountry,
        urgency="urgent" if request.priority.upper() in ("URGENT", "HIGH") else "normal",
    )

    # Reference tariff table for the caller-requested routing options. These
    # are published static tariffs/estimates (labeled as such), NOT measured
    # live costs - the authoritative selection is the KoreRouter rail above.
    _TARIFF_REFERENCE = {
        "FEDWIRE": {"estimatedTime": "< 2 hours", "cost": 45.00, "reliability": 0.999},
        "SWIFT": {"estimatedTime": "< 4 hours", "cost": 35.00, "reliability": 0.995},
        "RTGS": {"estimatedTime": "< 3 hours", "cost": 40.00, "reliability": 0.997},
        "ACH": {"estimatedTime": "1-2 days", "cost": 5.00, "reliability": 0.990},
        "SEPA": {"estimatedTime": "< 1 day", "cost": 2.50, "reliability": 0.995},
        "SAMOS": {"estimatedTime": "< 1 hour", "cost": 50.00, "reliability": 0.999},
        "EFT": {"estimatedTime": "1-2 days", "cost": 3.50, "reliability": 0.990},
        "FASTER_PAYMENTS": {"estimatedTime": "< 15 min", "cost": 4.00, "reliability": 0.997},
    }
    routes = []
    for option in request.routingOptions:
        ref = _TARIFF_REFERENCE.get(option.upper())
        if ref is None:
            routes.append(
                {
                    "route": option,
                    "tariffAvailable": False,
                    "estimateSource": "no published tariff for this option",
                }
            )
            continue
        routes.append(
            {
                "route": option,
                "tariffAvailable": True,
                "estimateSource": "static_tariff_reference",
                **ref,
            }
        )

    selected_route = route["rail"]

    return {
        "success": True,
        "koreId": request.koreId,
        "routing": {
            "selectedRoute": selected_route,
            "routeId": route.get("route_id"),
            "corridor": route.get("corridor"),
            "routeStatus": route.get("status"),
            "selectionSource": "KoreRouter",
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

    # Persist the real deployed escrow contract record - downstream escrow
    # steps (reserve-funds, multisig-release, reports) read this state.
    created_at = datetime.now(timezone.utc).isoformat()
    escrow_contracts_db[request.escrowId] = {
        "escrowId": request.escrowId,
        "koreId": request.koreId,
        "transactionRef": request.transactionRef,
        "amount": request.amount,
        "currency": request.currency,
        "platform": request.platform,
        "contractType": request.contractType,
        "settlementPolicy": request.settlementPolicy,
        "requiredSigners": list(request.requiredSigners),
        "releaseConditions": list(request.releaseConditions),
        "disputeWindow": request.disputeWindow,
        "escrowAddress": deploy["escrowAddress"],
        "anchorHash": deploy["anchorHash"],
        "blockchainNetwork": deploy["blockchainNetwork"],
        "confirmations": deploy["confirmations"],
        "status": "INITIATED",
        "createdAt": created_at,
        "updatedAt": created_at,
    }

    return {
        "success": True,
        "escrowId": request.escrowId,
        "escrowAddress": deploy["escrowAddress"],
        "anchorHash": deploy["anchorHash"],
        "platform": request.platform,
        "contractType": request.contractType,
        "status": "INITIATED",
        "layers": request.layers,
        "timestamp": created_at,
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

    logger.info(
        f"Reserving {request.amount} {request.currency} from {request.sourceVault}"
    )

    # The escrow must really exist (deployed via /escrow/create-contract) -
    # reserving against an unknown escrow is rejected, never faked.
    escrow = escrow_contracts_db.get(request.escrowId)
    if escrow is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Escrow contract {request.escrowId} not found",
        )

    # Real vault sufficiency check when the vault is managed in-process.
    vault_verification: Dict[str, Any] = {"vaultRegistered": False}
    hold_status = "HOLD_RECORDED_VAULT_UNVERIFIED"
    if _vault_manager is not None:
        vault = _vault_manager.get_vault(request.sourceVault)
        if vault is not None:
            vault_verification = {
                "vaultRegistered": True,
                "vaultStatus": vault.status.value,
                "balance": vault.balance,
                "sufficient": vault.balance >= request.amount,
            }
            if vault.balance < request.amount:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "code": "INSUFFICIENT_VAULT_BALANCE",
                        "vaultId": request.sourceVault,
                        "balance": vault.balance,
                        "required": request.amount,
                        "currency": request.currency,
                    },
                )
            hold_status = "Escrow-Pending"

    now = datetime.now(timezone.utc)
    treasury_hold_id = (
        f"HOLD-{int(now.timestamp())}-{uuid4().hex[:8].upper()}"
    )
    expires_at = (now + timedelta(minutes=request.holdDuration)).isoformat()

    # Persist the real hold record.
    treasury_holds_db[treasury_hold_id] = {
        "treasuryHoldId": treasury_hold_id,
        "koreId": request.koreId,
        "escrowId": request.escrowId,
        "sourceVault": request.sourceVault,
        "reservedAmount": request.amount,
        "currency": request.currency,
        "status": hold_status,
        "holdDuration": request.holdDuration,
        "expiresAt": expires_at,
        "vaultVerification": vault_verification,
        "createdAt": now.isoformat(),
    }
    escrow["status"] = "ESCROW_PENDING"
    escrow["treasuryHoldId"] = treasury_hold_id
    escrow["updatedAt"] = now.isoformat()

    return {
        "success": True,
        "koreId": request.koreId,
        "escrowId": request.escrowId,
        "treasuryHoldId": treasury_hold_id,
        "sourceVault": request.sourceVault,
        "reservedAmount": request.amount,
        "currency": request.currency,
        "status": hold_status,
        "vaultVerification": vault_verification,
        "holdDuration": request.holdDuration,
        "expiresAt": expires_at,
        "timestamp": now.isoformat(),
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

    escrow = escrow_contracts_db.get(request.escrowId)
    if escrow is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Escrow contract {request.escrowId} not found",
        )

    now = datetime.now(timezone.utc)
    instruction_id = (
        f"INST-{int(now.timestamp())}-{uuid4().hex[:8].upper()}"
    )
    instruction = {
        "instructionId": instruction_id,
        "koreId": request.koreId,
        "escrowId": request.escrowId,
        "uetr": request.uetr,
        "messageType": request.messageType,
        "amount": request.amount,
        "currency": request.currency,
        "orderingInstitution": request.orderingInstitution,
        "beneficiaryInstitution": request.beneficiaryInstitution,
        "beneficiary": request.beneficiary,
        "chargeDetails": request.chargeDetails,
        "valueDate": now.strftime("%Y%m%d"),
        "status": "COMPOSED",
        "createdAt": now.isoformat(),
    }
    payment_instructions_db[instruction_id] = instruction

    return {
        "success": True,
        **instruction,
        "timestamp": now.isoformat(),
    }


@router.post("/payment/swift-dispatch")
async def swift_dispatch(
    request: SwiftDispatchRequest,
    lick_auth: Dict[str, str] = Depends(verify_lick_auth),
    authorization: Optional[str] = Header(None),
):
    """
    Step 6: Treasury operator queue & SWIFT dispatch
    Sends to treasury operator queue with dual sign-off
    """

    logger.info(f"Dispatching SWIFT message for {request.koreId}")

    # The instruction must really exist (composed via /payment/compose-instruction).
    instruction = payment_instructions_db.get(request.instructionId)
    if instruction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Payment instruction {request.instructionId} not found",
        )

    # Dual sign-off is a real check: at least two distinct signers are required
    # for treasury operator approval, unless autoApprove was granted.
    distinct_signers = {s for s in request.signers if s}
    dual_signoff_met = request.autoApprove or len(distinct_signers) >= 2

    now = datetime.now(timezone.utc)
    dispatch_id = f"DISPATCH-{int(now.timestamp())}-{uuid4().hex[:8].upper()}"

    # There is no in-process SWIFT rail adapter - the dispatch is recorded as
    # QUEUED for the treasury operator/transmission layer. TRANSMITTED is only
    # ever reported by the rail adapter that actually sends the message.
    dispatch_status = (
        "QUEUED_FOR_TRANSMISSION" if dual_signoff_met else "PENDING_DUAL_SIGNOFF"
    )
    dispatch_queue_db[dispatch_id] = {
        "dispatchId": dispatch_id,
        "koreId": request.koreId,
        "escrowId": request.escrowId,
        "instructionId": request.instructionId,
        "signers": list(request.signers),
        "autoApprove": request.autoApprove,
        "dualSignoffMet": dual_signoff_met,
        "dispatchNetwork": request.dispatchNetwork,
        "priority": request.priority,
        "status": dispatch_status,
        "transmitted": False,
        "createdAt": now.isoformat(),
    }
    instruction["status"] = dispatch_status

    return {
        "success": True,
        "koreId": request.koreId,
        "escrowId": request.escrowId,
        "dispatchId": dispatch_id,
        "instructionId": request.instructionId,
        "signers": request.signers,
        "autoApprove": request.autoApprove,
        "dualSignoffMet": dual_signoff_met,
        "dispatchNetwork": request.dispatchNetwork,
        "priority": request.priority,
        "status": dispatch_status,
        "transmitted": False,
        "timestamp": now.isoformat(),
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

    escrow = escrow_contracts_db.get(request.escrowId)
    if escrow is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Escrow contract {request.escrowId} not found",
        )

    now = datetime.now(timezone.utc)
    monitoring_id = (
        f"MON-{int(now.timestamp())}-{uuid4().hex[:8].upper()}"
    )
    expires_at = (now + timedelta(minutes=request.timeout)).isoformat()

    # Real monitoring registration in the in-process registry.
    monitoring_db[monitoring_id] = {
        "monitoringId": monitoring_id,
        "koreId": request.koreId,
        "escrowId": request.escrowId,
        "uetr": request.uetr,
        "monitoringType": request.monitoringType,
        "checkInterval": request.checkInterval,
        "timeout": request.timeout,
        "escalation": request.escalation,
        "notificationChannels": request.notificationChannels,
        "status": "MONITORING",
        "startedAt": now.isoformat(),
        "expiresAt": expires_at,
    }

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
        "startedAt": now.isoformat(),
        "expiresAt": expires_at,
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

    logger.info(f"Executing multisig release for {request.escrowId}")

    escrow = escrow_contracts_db.get(request.escrowId)
    if escrow is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Escrow contract {request.escrowId} not found",
        )

    # Bank confirmation is a real release precondition - without it the release
    # is refused, not silently executed.
    if not request.bankConfirmation:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "BANK_CONFIRMATION_REQUIRED",
                "message": "Multisig release requires bankConfirmation=true",
            },
        )

    # Multisig quorum: the provided signers must satisfy the contract's
    # required signers when declared, else a >=2 distinct-signer quorum.
    provided = {s for s in request.signers if s}
    required = {s for s in escrow.get("requiredSigners", []) if s}
    quorum_met = required.issubset(provided) if required else len(provided) >= 2
    if not quorum_met:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "MULTISIG_QUORUM_NOT_MET",
                "requiredSigners": sorted(required),
                "providedSigners": sorted(provided),
                "message": "Multisig release quorum not satisfied (fail-closed)",
            },
        )

    now = datetime.now(timezone.utc)
    release_id = f"RELEASE-{int(now.timestamp())}-{uuid4().hex[:8].upper()}"

    # Real fund movement is only possible when the escrow record binds a vault
    # managed by VaultManager in this process. Otherwise the release approval
    # is recorded honestly with fundsMoved=false (never faked as RELEASED).
    bound_vault_id = escrow.get("sourceVault")
    vault = (
        _vault_manager.get_vault(bound_vault_id)
        if (_vault_manager is not None and bound_vault_id)
        else None
    )
    funds_moved = False
    release_status = "RELEASE_APPROVED"
    vault_operation = None
    if vault is not None:
        try:
            vault_operation = _vault_manager.release_funds(
                vault_id=bound_vault_id,
                kore_id=request.koreId,
                uetr=str(escrow.get("uetr") or ""),
                amount=request.releaseAmount,
                currency=request.currency,
                rail_payment_id=str(escrow.get("transactionRef") or ""),
            )
            funds_moved = True
            release_status = "RELEASED"
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": "VAULT_RELEASE_REJECTED", "message": str(exc)},
            ) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={"code": "VAULT_RELEASE_FAILED", "message": str(exc)},
            ) from exc

    release_record = {
        "releaseId": release_id,
        "escrowId": request.escrowId,
        "koreId": request.koreId,
        "bankConfirmation": request.bankConfirmation,
        "signers": list(request.signers),
        "quorumMet": True,
        "releaseAmount": request.releaseAmount,
        "currency": request.currency,
        "status": release_status,
        "fundsMoved": funds_moved,
        "vaultId": bound_vault_id if vault is not None else None,
        "vaultOperation": (
            vault_operation.to_dict() if vault_operation is not None else None
        ),
        "createdAt": now.isoformat(),
    }
    escrow_releases_db[release_id] = release_record
    escrow["status"] = release_status
    escrow["releaseId"] = release_id
    escrow["updatedAt"] = now.isoformat()

    return {
        "success": True,
        "escrowId": request.escrowId,
        "koreId": request.koreId,
        "releaseId": release_id,
        "bankConfirmation": request.bankConfirmation,
        "signers": request.signers,
        "quorumMet": True,
        "releaseAmount": request.releaseAmount,
        "currency": request.currency,
        "status": release_status,
        "fundsMoved": funds_moved,
        # Client-portal visibility is only claimed when funds actually moved.
        "clientPortalVisible": funds_moved,
        "timestamp": now.isoformat(),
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

    logger.info(f"Executing vault release workflow for {request.vaultId}")

    if _vault_manager is None:
        raise _backend_unavailable("VaultManager")

    vault = _vault_manager.get_vault(request.vaultId)
    if vault is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vault {request.vaultId} not found in VaultManager",
        )

    workflow_id = f"WORKFLOW-{int(datetime.now(timezone.utc).timestamp())}-{uuid4().hex[:8].upper()}"
    steps: Dict[str, Any] = {}

    # Steps run against the real VaultManager (KoreChain-anchored, fail-closed).
    # A step that raises reports FAILED with the real reason - the workflow does
    # not pretend completion.
    def _run_step(name: str, fn) -> None:
        try:
            op = fn()
            steps[name] = {
                "status": "COMPLETED",
                "operation": op.to_dict() if hasattr(op, "to_dict") else None,
            }
        except Exception as exc:
            steps[name] = {"status": "FAILED", "reason": str(exc)}
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={
                    "code": "VAULT_WORKFLOW_STEP_FAILED",
                    "step": name,
                    "reason": str(exc),
                    "completedSteps": {k: v.get("status") for k, v in steps.items()},
                },
            ) from exc

    _run_step(
        "release_funds",
        lambda: _vault_manager.release_funds(
            vault_id=request.vaultId,
            kore_id=request.koreId,
            uetr="",
            amount=request.releaseAmount,
            currency=request.currency,
        ),
    )
    _run_step(
        "dissolve_pairings",
        lambda: _vault_manager.dissolve_pairings(
            vault_id=request.vaultId,
            kore_id=request.koreId,
            preserved_accounts=list(request.preserveEscrows),
        ),
    )
    _run_step(
        "sync_master_vault",
        lambda: _vault_manager.master_sync(
            vault_id=request.vaultId,
            kore_id=request.koreId,
        ),
    )
    # ULL broadcast has no in-process rail adapter - reported honestly, never
    # faked as COMPLETED.
    steps["broadcast_to_ull"] = {
        "status": "NOT_WIRED",
        "reason": "No in-process ULL broadcast adapter is configured",
    }
    _run_step(
        "reinstate_pairings",
        lambda: _vault_manager.reinstate_pairings(
            vault_id=request.vaultId,
            kore_id=request.koreId,
        ),
    )

    return {
        "success": True,
        "vaultId": request.vaultId,
        "koreId": request.koreId,
        "workflowId": workflow_id,
        "steps": steps,
        "releaseAmount": request.releaseAmount,
        "currency": request.currency,
        "preservedEscrows": request.preserveEscrows,
        "vaultBalanceAfter": vault.balance,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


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

    # Each section reports POPULATED only when real records exist in the live
    # stores - a section is never marked COMPLETED on nothing.
    def _section(populated: bool) -> str:
        return "POPULATED" if populated else "NO_RECORDS"

    tx_record = (_tx.transactions_db.get(request.koreId) if _tx else None)
    orch_record = (_tx.orchestrations_db.get(request.koreId) if _tx else None)
    bridge_id = (
        _tx.bridge_operations_by_kore_id.get(request.koreId) if _tx else None
    )
    bridge_record = (
        _tx.bridge_operations_db.get(bridge_id)
        if (_tx and bridge_id)
        else None
    )
    escrow_records = [
        e for e in escrow_contracts_db.values() if e.get("koreId") == request.koreId
    ]
    instruction_records = [
        i for i in payment_instructions_db.values() if i.get("koreId") == request.koreId
    ]
    dispatch_records = [
        d for d in dispatch_queue_db.values() if d.get("koreId") == request.koreId
    ]
    monitoring_records = [
        m for m in monitoring_db.values() if m.get("koreId") == request.koreId
    ]
    screening_records = [
        s
        for s in (
            _compliance_screening.list_screenings()
            if _compliance_screening is not None
            else []
        )
        if getattr(s, "kore_id", None) == request.koreId
    ]
    vault_ops = (
        [o.to_dict() for o in _vault_manager.get_operations(limit=500)]
        if _vault_manager is not None
        else []
    )
    vault_ops_for_kore = [
        o for o in vault_ops if str(o.get("kore_id") or "") == request.koreId
    ]

    sections = {
        "transaction_core": _section(bool(tx_record)),
        "messaging_evidence": _section(
            bool(instruction_records or dispatch_records or monitoring_records)
        ),
        "vault_certificates": (
            _section(bool(vault_ops_for_kore)) if request.includeVaultOps else "EXCLUDED"
        ),
        "compliance_approvals": (
            _section(bool(screening_records)) if request.includeCompliance else "EXCLUDED"
        ),
        "ledger_notifications": _section(bool(orch_record)),
        "traces": (
            _section(bool(bridge_record)) if request.includeTraces else "EXCLUDED"
        ),
        "confirmations": _section(
            bool(bridge_record and bridge_record.get("confirmationReceived"))
        ),
        "assurance_anchors": _section(
            bool(
                (bridge_record and bridge_record.get("bridgeAnchor"))
                or any(e.get("anchorHash") for e in escrow_records)
                or any(o.get("blockchain_anchor") for o in vault_ops_for_kore)
            )
        ),
    }

    return {
        "success": True,
        "koreId": request.koreId,
        "resyncId": resync_id,
        "transactionRef": request.transactionRef,
        "uetr": request.uetr,
        "sections": sections,
        "includeTraces": request.includeTraces,
        "includeCompliance": request.includeCompliance,
        "includeVaultOps": request.includeVaultOps,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        # No PDF renderer is wired in-process - honest, never a fake URL.
        "documentationAvailable": False,
        "documentationUrl": None,
    }


class MT199NudgeRequest(BaseModel):
    koreId: str
    uetr: str
    trn: str
    amount: float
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

    now = datetime.now(timezone.utc)
    nudge_id = (
        f"MT199-{int(now.timestamp())}-{uuid4().hex[:8].upper()}"
    )

    # No in-process SWIFT adapter is wired - the nudge is recorded as QUEUED for
    # the transmission layer. TRANSMITTED is only ever claimed by the rail
    # adapter that actually sends the MT199.
    dispatch_queue_db[nudge_id] = {
        "dispatchId": nudge_id,
        "koreId": request.koreId,
        "uetr": request.uetr,
        "trn": request.trn,
        "messageType": "MT199",
        "beneficiaryBank": request.beneficiaryBank,
        "beneficiarySwift": request.beneficiarySwift,
        "field79": request.field79,
        "status": "QUEUED_FOR_TRANSMISSION",
        "transmitted": False,
        "createdAt": now.isoformat(),
    }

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
        "status": "QUEUED_FOR_TRANSMISSION",
        "transmitted": False,
        "acknowledgmentExpected": True,
        "timestamp": now.isoformat(),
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

    # Assemble the report from REAL in-process evidence only. A section is
    # INCLUDED solely when matching records exist in the live stores.
    matched_instructions = [
        i for i in payment_instructions_db.values() if i.get("uetr") == request.uetr
    ]
    matched_dispatches = [
        d for d in dispatch_queue_db.values() if d.get("uetr") == request.uetr
    ]
    matched_monitoring = [
        m for m in monitoring_db.values() if m.get("uetr") == request.uetr
    ]
    matched_bridge = [
        b
        for b in (_tx.bridge_operations_db.values() if _tx else [])
        if str(b.get("uetr") or "") == request.uetr
    ]
    matched_escrows = [
        e
        for e in escrow_contracts_db.values()
        if request.koreId and e.get("koreId") == request.koreId
    ]
    matched_releases = [
        r
        for r in escrow_releases_db.values()
        if request.koreId and r.get("koreId") == request.koreId
    ]
    matched_screenings = [
        s
        for s in (
            _compliance_screening.list_screenings()
            if _compliance_screening is not None
            else []
        )
        if request.koreId and getattr(s, "kore_id", None) == request.koreId
    ]

    sections = {
        "mt103_confirmation": (
            "INCLUDED" if matched_instructions else "NO_RECORDS"
        ),
        "pacs008_message": "INCLUDED" if matched_dispatches else "NO_RECORDS",
        "compliance_certificates": (
            ("INCLUDED" if matched_screenings else "NO_RECORDS")
            if request.includeCompliance
            else "EXCLUDED"
        ),
        "vault_operations": "INCLUDED" if matched_escrows else "NO_RECORDS",
        "ledger_traces": (
            ("INCLUDED" if matched_bridge else "NO_RECORDS")
            if request.includeTraces
            else "EXCLUDED"
        ),
        "settlement_confirmation": (
            "INCLUDED"
            if any(b.get("confirmationReceived") for b in matched_bridge)
            or any(r.get("fundsMoved") for r in matched_releases)
            else "NO_RECORDS"
        ),
        "release_notes": "INCLUDED" if matched_releases else "NO_RECORDS",
        "monitoring": "INCLUDED" if matched_monitoring else "NO_RECORDS",
    }

    return {
        "success": True,
        "reportId": report_id,
        "uetr": request.uetr,
        "pid": request.pid,
        "koreId": request.koreId,
        "sections": sections,
        # The assembled evidence pack (JSON) - real records, never a fake PDF URL.
        "format": "JSON",
        "documentUrl": None,
        "documentAvailable": False,
        "evidence": {
            "instructions": matched_instructions,
            "dispatches": matched_dispatches,
            "monitoring": matched_monitoring,
            "bridgeOperations": matched_bridge,
            "escrowContracts": matched_escrows,
            "releases": matched_releases,
        },
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
