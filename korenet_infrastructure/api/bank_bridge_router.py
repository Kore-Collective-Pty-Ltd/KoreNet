"""BankBridge API compatibility routes mapping .NET BankBridgeController to bank documentation."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from korenet_infrastructure.api.bank_documentation_router import (
    DocumentRequest,
    Mt103Request,
    _auth_deps,
)
from korenet_infrastructure.services.bank_documentation_service import (
    get_bank_documentation_service,
)

bank_bridge_router = APIRouter(
    prefix="/api/v1/BankBridge",
    tags=["BankBridge"],
)


class BankBridgeDocumentRequest(DocumentRequest):
    transactionRef: Optional[str] = None
    senderName: Optional[str] = None
    senderAccount: Optional[str] = None
    senderBic: Optional[str] = None
    receiverBic: Optional[str] = None
    bankOfficer: Optional[str] = None
    reference: Optional[str] = None
    balanceBefore: Optional[str] = None
    balanceAfter: Optional[str] = None
    amountInWords: Optional[str] = None
    bankSide: Optional[str] = None

    def to_bridge_params(self) -> Dict[str, Any]:
        params = self.to_params()
        if self.transactionRef:
            params.setdefault("transactionReference", self.transactionRef)
        if self.senderName:
            params.setdefault("sourceName", self.senderName)
        if self.senderAccount:
            params.setdefault("sourceAccount", self.senderAccount)
        if self.senderBic:
            params.setdefault("sourceSwift", self.senderBic)
        if self.receiverBic:
            params.setdefault("beneficiarySwift", self.receiverBic)
        if self.reference:
            params.setdefault("purpose", self.reference)
        if self.bankOfficer:
            params["bankOfficer"] = self.bankOfficer
        if self.amountInWords:
            params["amountInWords"] = self.amountInWords
        if self.bankSide:
            params["bankSide"] = self.bankSide
        return params


class GlobalAccountValidationRequest(BaseModel):
    accountNumber: str
    bankCode: str


_RETRIEVE_OPERATION_MAP: Dict[str, str] = {
    "pop": "pop",
    "mt103": "mt103-confirmation",
    "deposit-slip": "deposit-slip",
    "transfer-slip": "deposit-slip",
    "bank-slip": "deposit-slip",
    "settlement-confirmation": "wire-confirmation",
    "swift-screen": "blackscreen",
    "statement-extract": "release-notes",
    "ack-reply": "compliance-certificate",
    "mt910": "wire-confirmation",
    "mt900": "wire-confirmation",
    "mt950": "release-notes",
    "wire-confirmation": "wire-confirmation",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _bridge_health_body() -> Dict[str, Any]:
    doc_health = get_bank_documentation_service().get_health()
    healthy = doc_health.get("success", True)
    return {
        "success": healthy,
        "service": "BankBridge",
        "status": "healthy" if healthy else "degraded",
        "checks": {
            "bankDocumentation": doc_health.get("status", "UNKNOWN"),
            "sovereignMode": doc_health.get("sovereignMode"),
        },
        "timestamp": _utc_now(),
    }


def _retrieve(operation_key: str, request: BankBridgeDocumentRequest) -> Dict[str, Any]:
    svc_op = _RETRIEVE_OPERATION_MAP.get(operation_key)
    if not svc_op:
        raise HTTPException(status_code=400, detail=f"Unsupported BankBridge retrieve route: {operation_key}")

    params = request.to_bridge_params()
    try:
        result = get_bank_documentation_service().execute(svc_op, params)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    result.setdefault("success", True)
    result["service"] = "BankBridge"
    result["retrievalSource"] = "BANKBRIDGE_RETRIEVE"
    result["issuedAt"] = result.get("generatedAt") or _utc_now()
    return result


@bank_bridge_router.get("/health")
async def bank_bridge_health() -> Dict[str, Any]:
    body = _bridge_health_body()
    if not body["success"]:
        raise HTTPException(status_code=503, detail=body)
    return body


@bank_bridge_router.get("/readiness")
async def bank_bridge_readiness() -> Dict[str, Any]:
    body = _bridge_health_body()
    ready = body["success"]
    payload = {
        "success": ready,
        "service": "BankBridge",
        "ready": ready,
        "checks": body["checks"],
        "timestamp": body["timestamp"],
    }
    if not ready:
        raise HTTPException(status_code=503, detail=payload)
    return payload


@bank_bridge_router.get("/metrics")
async def bank_bridge_metrics() -> Dict[str, Any]:
    return {
        "service": "BankBridge",
        "version": "7.7.7",
        "uptime": 0,
        "requests": 0,
        "errors": 0,
        "timestamp": _utc_now(),
    }


@bank_bridge_router.get("/banks")
async def bank_bridge_banks() -> Dict[str, Any]:
    return get_bank_documentation_service().list_supported_banks()


@bank_bridge_router.post("/validate-global", dependencies=_auth_deps())
async def bank_bridge_validate_global(request: GlobalAccountValidationRequest) -> Dict[str, Any]:
    if not request.accountNumber or not request.bankCode:
        raise HTTPException(status_code=400, detail="accountNumber and bankCode are required")
    return get_bank_documentation_service().validate_bank(request.bankCode, request.accountNumber)


@bank_bridge_router.post("/pop/retrieve", dependencies=_auth_deps())
async def retrieve_pop(request: BankBridgeDocumentRequest) -> Dict[str, Any]:
    return _retrieve("pop", request)


@bank_bridge_router.post("/mt103/retrieve", dependencies=_auth_deps())
async def retrieve_mt103(request: Mt103Request) -> Dict[str, Any]:
    bridge = BankBridgeDocumentRequest(**request.model_dump())
    return _retrieve("mt103", bridge)


@bank_bridge_router.post("/deposit-slip/retrieve", dependencies=_auth_deps())
async def retrieve_deposit_slip(request: BankBridgeDocumentRequest) -> Dict[str, Any]:
    return _retrieve("deposit-slip", request)


@bank_bridge_router.post("/swift-screen/retrieve", dependencies=_auth_deps())
async def retrieve_swift_screen(request: BankBridgeDocumentRequest) -> Dict[str, Any]:
    return _retrieve("swift-screen", request)


@bank_bridge_router.post("/mt910/retrieve", dependencies=_auth_deps())
async def retrieve_mt910(request: BankBridgeDocumentRequest) -> Dict[str, Any]:
    return _retrieve("mt910", request)


@bank_bridge_router.post("/mt900/retrieve", dependencies=_auth_deps())
async def retrieve_mt900(request: BankBridgeDocumentRequest) -> Dict[str, Any]:
    return _retrieve("mt900", request)


@bank_bridge_router.post("/mt950/retrieve", dependencies=_auth_deps())
async def retrieve_mt950(request: BankBridgeDocumentRequest) -> Dict[str, Any]:
    return _retrieve("mt950", request)


@bank_bridge_router.post("/statement-extract/retrieve", dependencies=_auth_deps())
async def retrieve_statement_extract(request: BankBridgeDocumentRequest) -> Dict[str, Any]:
    return _retrieve("statement-extract", request)


@bank_bridge_router.post("/ack-reply/retrieve", dependencies=_auth_deps())
async def retrieve_ack_reply(request: BankBridgeDocumentRequest) -> Dict[str, Any]:
    return _retrieve("ack-reply", request)


@bank_bridge_router.post("/settlement-confirmation/retrieve", dependencies=_auth_deps())
async def retrieve_settlement_confirmation(request: BankBridgeDocumentRequest) -> Dict[str, Any]:
    return _retrieve("settlement-confirmation", request)


@bank_bridge_router.post("/transfer-slip/retrieve", dependencies=_auth_deps())
async def retrieve_transfer_slip(request: BankBridgeDocumentRequest) -> Dict[str, Any]:
    return _retrieve("transfer-slip", request)


@bank_bridge_router.post("/bank-slip/retrieve", dependencies=_auth_deps())
async def retrieve_bank_slip(request: BankBridgeDocumentRequest) -> Dict[str, Any]:
    return _retrieve("bank-slip", request)
