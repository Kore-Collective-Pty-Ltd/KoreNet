"""Bank connector API - FNB/open-banking document retrieval (replaces missing /api/bankconnector)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from korenet_infrastructure.api.bank_documentation_router import (
    DocumentRequest,
    Mt103Request,
    _auth_deps,
)
from korenet_infrastructure.services.bank_documentation_service import (
    get_bank_documentation_service,
)

bank_connector_router = APIRouter(
    prefix="/api/bankconnector",
    tags=["Bank Connector"],
)

swift_compat_router = APIRouter(
    prefix="/api/swift/v1/messages",
    tags=["SWIFT Documentation Compat"],
)

accounts_compat_router = APIRouter(
    prefix="/api/accounts/v1",
    tags=["Account Documentation Compat"],
)

# Known instruction -> full document context (extend via env/config in production)
INSTRUCTION_REGISTRY: Dict[str, Dict[str, Any]] = {
    "INSTR-FNB-FNB-20260601-299M": {
        "bankBrand": "FNB",
        "transactionId": "LBT-20260601-29900000",
        "amount": 29_900_000.0,
        "currency": "ZAR",
        "uetr": "0787cb5b-bd68-5964-a0cd-22959beeb41c",
        "koreId": "KORE-TXN-C017DBE2-E64C",
        "transactionReference": "OD5Z3XWTW4P",
        "sourceName": "KORE COLLECTIVE PTY LTD",
        "sourceAccount": "62792142095",
        "sourceSwift": "FIRNZAJJ",
        "beneficiaryName": "ENLOPROX (PTY) LTD",
        "beneficiaryAccount": "62791811998",
        "beneficiarySwift": "FIRNZAJJXXX",
        "beneficiaryCountry": "ZA",
        "purpose": "Fuel Investment",
    },
}

_DOC_TYPE_MAP: Dict[str, str] = {
    "proof-of-payment": "pop",
    "pop": "pop",
    "ProofOfPayment": "pop",
    "deposit-slip": "deposit-slip",
    "PaymentSlip": "deposit-slip",
    "mt103-confirmation": "mt103-confirmation",
    "MT103Confirmation": "mt103-confirmation",
    "wire-confirmation": "wire-confirmation",
    "swift-screen": "blackscreen",
    "mt910": "wire-confirmation",
    "statement-extract": "release-notes",
    "compliance-certificate": "compliance-certificate",
    "SettlementConfirmation": "wire-confirmation",
    "BankReply": "compliance-certificate",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _resolve_params(
    reference: str,
    *,
    bank_brand: Optional[str] = None,
    transaction_id: Optional[str] = None,
    amount: Optional[float] = None,
    currency: Optional[str] = None,
    uetr: Optional[str] = None,
) -> Dict[str, Any]:
    params: Dict[str, Any] = {}
    ref_upper = reference.upper()
    for _key, entry in INSTRUCTION_REGISTRY.items():
        if reference == _key or ref_upper in {
            str(entry.get("transactionId", "")).upper(),
            str(entry.get("uetr", "")).upper(),
            str(entry.get("koreId", "")).upper(),
        }:
            params = dict(entry)
            break
    if not params:
        params = dict(INSTRUCTION_REGISTRY.get(reference, {}))
    if bank_brand:
        params["bankBrand"] = bank_brand
    if transaction_id:
        params["transactionId"] = transaction_id
    if amount is not None:
        params["amount"] = amount
    if currency:
        params["currency"] = currency
    if uetr:
        params["uetr"] = uetr
    if reference and reference not in params.get("transactionId", ""):
        params.setdefault("instructionId", reference)
        params.setdefault("transactionReference", reference[:16])
    if not params.get("transactionId") and not params.get("amount"):
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unknown instruction/reference '{reference}'. "
                "Provide query params transactionId, amount, currency, uetr or use POST."
            ),
        )
    return params


def _generate(operation: str, params: Dict[str, Any]) -> Dict[str, Any]:
    svc = get_bank_documentation_service()
    try:
        result = svc.execute(operation, params)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    result.setdefault("success", True)
    result["retrievalSource"] = "BANK_CONNECTOR"
    result["retrievedAt"] = _now_iso()
    return result


class ConnectorDocumentRequest(BaseModel):
    bankBrand: Optional[str] = "FNB"
    transactionId: str = ""
    instructionId: Optional[str] = None
    amount: float = 0
    currency: str = "ZAR"
    uetr: Optional[str] = None
    koreId: Optional[str] = None
    beneficiaryName: str = ""
    beneficiaryAccount: str = ""
    sourceName: Optional[str] = None
    sourceAccount: Optional[str] = None
    sourceSwift: Optional[str] = None
    beneficiarySwift: Optional[str] = None
    purpose: Optional[str] = None
    parameters: Dict[str, Any] = Field(default_factory=dict)

    def to_params(self) -> Dict[str, Any]:
        base = self.model_dump(exclude={"parameters"}, exclude_none=True)
        base.update(self.parameters)
        return base


@bank_connector_router.get("/health")
async def bank_connector_health() -> Dict[str, Any]:
    doc = get_bank_documentation_service().get_health()
    return {
        "success": doc.get("success", True),
        "service": "bankconnector",
        "status": "OPERATIONAL" if doc.get("success") else "DEGRADED",
        "bankDocumentation": doc,
        "timestamp": _now_iso(),
    }


@bank_connector_router.get("/readiness")
async def bank_connector_readiness() -> Dict[str, Any]:
    body = await bank_connector_health()
    if not body.get("success"):
        raise HTTPException(status_code=503, detail=body)
    return {"ready": True, **body}


@bank_connector_router.post("/{bank_code}/documents/{doc_type}/raw", dependencies=_auth_deps())
async def connector_document_raw(
    bank_code: str,
    doc_type: str,
    request: ConnectorDocumentRequest,
) -> Dict[str, Any]:
    op = _DOC_TYPE_MAP.get(doc_type) or _DOC_TYPE_MAP.get(doc_type.lower().replace("_", "-"))
    if not op:
        raise HTTPException(status_code=400, detail=f"Unsupported document type: {doc_type}")
    params = request.to_params()
    params["bankBrand"] = params.get("bankBrand") or bank_code
    return _generate(op, params)


@bank_connector_router.post("/{bank_code}/documents/{doc_type}/branded-pdf", dependencies=_auth_deps())
async def connector_document_branded_pdf(
    bank_code: str,
    doc_type: str,
    request: ConnectorDocumentRequest,
) -> Dict[str, Any]:
    return await connector_document_raw(bank_code, doc_type, request)


async def _get_document_by_reference(
    reference: str,
    operation: str,
    request: Request,
) -> Dict[str, Any]:
    qp = request.query_params
    params = _resolve_params(
        reference,
        bank_brand=qp.get("bankBrand"),
        transaction_id=qp.get("transactionId"),
        amount=float(qp["amount"]) if qp.get("amount") else None,
        currency=qp.get("currency"),
        uetr=qp.get("uetr"),
    )
    return _generate(operation, params)


@bank_connector_router.get("/swift/v1/messages/{reference}/mt103-confirmation")
async def connector_get_mt103(reference: str, request: Request) -> Dict[str, Any]:
    return await _get_document_by_reference(reference, "mt103-confirmation", request)


@bank_connector_router.get("/swift/v1/messages/{reference}/swift-screen")
async def connector_get_swift_screen(reference: str, request: Request) -> Dict[str, Any]:
    return await _get_document_by_reference(reference, "blackscreen", request)


@bank_connector_router.get("/swift/v1/messages/{reference}/mt910")
async def connector_get_mt910(reference: str, request: Request) -> Dict[str, Any]:
    return await _get_document_by_reference(reference, "wire-confirmation", request)


@bank_connector_router.get("/payments/v1/{reference}/proof-of-payment")
async def connector_get_pop(reference: str, request: Request) -> Dict[str, Any]:
    return await _get_document_by_reference(reference, "pop", request)


@bank_connector_router.get("/payments/v1/{reference}/deposit-slip")
async def connector_get_deposit(reference: str, request: Request) -> Dict[str, Any]:
    return await _get_document_by_reference(reference, "deposit-slip", request)


@bank_connector_router.get("/accounts/v1/{reference}/statement-extract")
async def connector_get_statement(reference: str, request: Request) -> Dict[str, Any]:
    return await _get_document_by_reference(reference, "release-notes", request)


@swift_compat_router.get("/{reference}/mt103-confirmation")
async def swift_get_mt103(reference: str, request: Request) -> Dict[str, Any]:
    return await _get_document_by_reference(reference, "mt103-confirmation", request)


@swift_compat_router.get("/{reference}/swift-screen")
async def swift_get_screen(reference: str, request: Request) -> Dict[str, Any]:
    return await _get_document_by_reference(reference, "blackscreen", request)


@swift_compat_router.get("/{reference}/mt910")
async def swift_get_mt910(reference: str, request: Request) -> Dict[str, Any]:
    return await _get_document_by_reference(reference, "wire-confirmation", request)


@accounts_compat_router.get("/{reference}/statement-extract")
async def accounts_get_statement(reference: str, request: Request) -> Dict[str, Any]:
    return await _get_document_by_reference(reference, "release-notes", request)


@accounts_compat_router.post("/{reference}/statement-extract", dependencies=_auth_deps())
async def accounts_post_statement(reference: str, request: DocumentRequest) -> Dict[str, Any]:
    params = request.to_params()
    params.setdefault("instructionId", reference)
    return _generate("release-notes", params)
