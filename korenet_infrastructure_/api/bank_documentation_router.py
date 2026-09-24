"""Bank documentation API routes with Omega777 eternal godmode artifact generation."""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from korenet_infrastructure.services.bank_documentation_service import (
    get_bank_documentation_service,
)

bank_documentation_router = APIRouter(
    prefix="/api/bank-documentation",
    tags=["Bank Documentation"],
)

payment_documentation_router = APIRouter(
    prefix="/api/payments/v1",
    tags=["Payment Documentation"],
)

bank_docs_internal_router = APIRouter(
    prefix="/api/bank-docs",
    tags=["Bank Documentation Internal"],
)

_require_auth: Optional[Callable[..., Any]] = None
_bearer_scheme = HTTPBearer(auto_error=False)


def bind_bank_documentation_auth(require_auth: Callable[..., Any]) -> None:
    global _require_auth
    _require_auth = require_auth


async def _require_bound_auth(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Security(_bearer_scheme),
) -> Any:
    if _require_auth is None:
        raise HTTPException(status_code=503, detail="Bank documentation auth is not configured")
    return await _require_auth(request, credentials)


def _auth_deps() -> list:
    return [Depends(_require_bound_auth)]


class DocumentRequest(BaseModel):
    bankBrand: Optional[str] = None
    transactionId: str = ""
    amount: float = 0
    currency: str = "ZAR"
    beneficiaryName: str = ""
    beneficiaryAccount: str = ""
    koreId: Optional[str] = None
    uetr: Optional[str] = None
    transactionReference: Optional[str] = None
    sourceName: Optional[str] = None
    sourceAccount: Optional[str] = None
    sourceSwift: Optional[str] = None
    beneficiarySwift: Optional[str] = None
    beneficiaryCountry: str = "ZA"
    purpose: Optional[str] = None
    settlementType: Optional[str] = None

    def to_params(self) -> Dict[str, Any]:
        return self.model_dump(exclude_none=True)


class Mt103Request(DocumentRequest):
    orderingCustomer: str = ""
    orderingInstitution: str = ""
    beneficiaryInstitution: str = ""


class ValidateBankRequest(BaseModel):
    accountNumber: str
    bankCode: str


class BankDocsExecuteRequest(BaseModel):
    operation: str
    parameters: Dict[str, Any] = Field(default_factory=dict)


def _handle(operation: str, request: DocumentRequest) -> Dict[str, Any]:
    svc = get_bank_documentation_service()
    try:
        return svc.execute(operation, request.to_params())
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@bank_documentation_router.get("/health")
async def bank_documentation_health() -> dict[str, Any]:
    return get_bank_documentation_service().get_health()


@bank_documentation_router.get("/readiness")
async def bank_documentation_readiness() -> dict[str, Any]:
    health = get_bank_documentation_service().get_health()
    if not health.get("success", True):
        raise HTTPException(status_code=503, detail=health)
    return {"ready": True, **health}


@bank_documentation_router.get("/banks")
async def list_supported_banks() -> dict[str, Any]:
    return get_bank_documentation_service().list_supported_banks()


@bank_documentation_router.post("/pop", dependencies=_auth_deps())
async def generate_proof_of_payment(request: DocumentRequest) -> dict[str, Any]:
    return _handle("pop", request)


@bank_documentation_router.post("/deposit-slip", dependencies=_auth_deps())
async def generate_deposit_slip(request: DocumentRequest) -> dict[str, Any]:
    return _handle("deposit-slip", request)


@bank_documentation_router.post("/wire-confirmation", dependencies=_auth_deps())
async def generate_wire_confirmation(request: DocumentRequest) -> dict[str, Any]:
    return _handle("wire-confirmation", request)


@bank_documentation_router.post("/mt103-confirmation", dependencies=_auth_deps())
async def generate_mt103_confirmation(request: Mt103Request) -> dict[str, Any]:
    params = request.to_params()
    params.setdefault("orderingCustomer", request.orderingCustomer)
    params.setdefault("orderingInstitution", request.orderingInstitution)
    params.setdefault("beneficiaryInstitution", request.beneficiaryInstitution)
    try:
        return get_bank_documentation_service().execute("mt103-confirmation", params)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@bank_documentation_router.post("/release-notes", dependencies=_auth_deps())
async def generate_release_notes(request: DocumentRequest) -> dict[str, Any]:
    return _handle("release-notes", request)


@bank_documentation_router.post("/compliance-certificate", dependencies=_auth_deps())
async def generate_compliance_certificate(request: DocumentRequest) -> dict[str, Any]:
    return _handle("compliance-certificate", request)


@bank_documentation_router.post("/blackscreen", dependencies=_auth_deps())
async def generate_blackscreen(request: DocumentRequest) -> dict[str, Any]:
    return _handle("blackscreen", request)


@bank_documentation_router.post("/package", dependencies=_auth_deps())
async def generate_full_package(request: DocumentRequest) -> dict[str, Any]:
    try:
        return get_bank_documentation_service().generate_package(request.to_params())
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@bank_documentation_router.post("/pay-pack", dependencies=_auth_deps())
async def generate_pay_pack(request: DocumentRequest) -> dict[str, Any]:
    return get_bank_documentation_service().generate_pay_pack(request.to_params())


@bank_documentation_router.post("/final-pack", dependencies=_auth_deps())
async def generate_final_pack(request: DocumentRequest) -> dict[str, Any]:
    return get_bank_documentation_service().generate_final_pack(request.to_params())


@bank_documentation_router.post("/omega777/eternal-package", dependencies=_auth_deps())
async def generate_omega777_eternal_package(request: DocumentRequest) -> dict[str, Any]:
    try:
        return get_bank_documentation_service().generate_eternal(request.to_params())
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@bank_documentation_router.post("/gfo/execute", dependencies=_auth_deps())
async def gfo_execute() -> dict[str, Any]:
    return get_bank_documentation_service().gfo_execute()


@bank_documentation_router.post("/lick/authenticate", dependencies=_auth_deps())
async def lick_authenticate(request: Dict[str, Any]) -> dict[str, Any]:
    return get_bank_documentation_service().lick_authenticate(request)


@bank_documentation_router.post("/uv/visibility", dependencies=_auth_deps())
async def uv_visibility() -> dict[str, Any]:
    return get_bank_documentation_service().uv_visibility()


@bank_documentation_router.post("/validate-global", dependencies=_auth_deps())
async def validate_global_account(request: ValidateBankRequest) -> dict[str, Any]:
    if not request.accountNumber or not request.bankCode:
        raise HTTPException(status_code=400, detail="accountNumber and bankCode are required")
    return get_bank_documentation_service().validate_bank(request.bankCode, request.accountNumber)


class OrchestrateRequest(DocumentRequest):
    operations: list[str] = Field(
        default_factory=lambda: [
            "proof-of-payment",
            "deposit-slip",
            "wire-confirmation",
            "mt103-confirmation",
            "package",
        ]
    )


class ValidateDocRequest(BaseModel):
    paymentId: str
    uetr: str
    documentType: str
    lickSeal: Optional[str] = None


@bank_documentation_router.get("/sovereign-stack/health")
async def sovereign_stack_health() -> dict[str, Any]:
    from korenet_infrastructure.services.sovereign_stack_orchestrator import stack_health

    return stack_health()


@bank_documentation_router.post("/payroll-audit-pack/generate", dependencies=_auth_deps())
async def bank_doc_payroll_audit_pack(body: Dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    from korenet_infrastructure.services.evidence_pack_service import execute_payroll_audit_pack

    result = execute_payroll_audit_pack(
        period=body.get("period"),
        roster_source=str(body.get("rosterSource") or body.get("roster_source") or "merge"),
        limit=int(body.get("limit") or 0),
        output_dir=body.get("outputDir") or body.get("output_dir"),
        skip_paypack=bool(body.get("skipPaypack") or body.get("skip_paypack")),
        correlation_id=body.get("correlationId") or body.get("correlation_id"),
    )
    if not result.get("success"):
        raise HTTPException(status_code=503, detail=result)
    return result


@bank_documentation_router.post("/deal-finality-pack/generate", dependencies=_auth_deps())
async def bank_doc_deal_finality_pack(body: Dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    from korenet_infrastructure.services.evidence_pack_service import execute_deal_finality_pack

    result = execute_deal_finality_pack(
        limit=int(body.get("limit") or 0),
        output_dir=body.get("outputDir") or body.get("output_dir"),
        since=body.get("since"),
        until=body.get("until"),
        skip_history=bool(body.get("skipHistory") or body.get("skip_history")),
        skip_crm=bool(body.get("skipCrm") or body.get("skip_crm")),
        correlation_id=body.get("correlationId") or body.get("correlation_id"),
    )
    if not result.get("success"):
        raise HTTPException(status_code=503, detail=result)
    return result


@bank_documentation_router.post("/employment-contracts/generate", dependencies=_auth_deps())
async def bank_doc_employment_contracts(body: Dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    from korenet_infrastructure.services.evidence_pack_service import execute_employment_contracts

    result = execute_employment_contracts(
        execute=bool(body.get("execute", True)),
        output_dir=body.get("outputDir") or body.get("output_dir"),
        correlation_id=body.get("correlationId") or body.get("correlation_id"),
    )
    if not result.get("success"):
        raise HTTPException(status_code=503, detail=result)
    return result


@bank_documentation_router.post("/orchestrate", dependencies=_auth_deps())
async def orchestrate_documents(request: OrchestrateRequest) -> dict[str, Any]:
    params = request.to_params()
    params["operations"] = request.operations
    return get_bank_documentation_service().orchestrate(params)


@bank_documentation_router.post("/validate", dependencies=_auth_deps())
async def validate_document_seals(request: ValidateDocRequest) -> dict[str, Any]:
    return get_bank_documentation_service().validate_doc(
        payment_id=request.paymentId,
        uetr=request.uetr,
        document_type=request.documentType,
        lick_seal=request.lickSeal,
    )


@bank_documentation_router.get("/monitor", dependencies=_auth_deps())
async def monitor_documentation_stack(paymentId: Optional[str] = None) -> dict[str, Any]:
    return get_bank_documentation_service().monitor(paymentId)


# Legacy path aliases (forensic scripts / older clients)
@bank_documentation_router.post("/health")
async def bank_documentation_health_post() -> dict[str, Any]:
    return get_bank_documentation_service().get_health()


@bank_documentation_router.post("/omega777-eternal", dependencies=_auth_deps())
async def generate_omega777_eternal_alias(request: DocumentRequest) -> dict[str, Any]:
    try:
        return get_bank_documentation_service().generate_eternal(request.to_params())
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@bank_documentation_router.post("/sovereign-stack-health")
async def sovereign_stack_health_post_alias() -> dict[str, Any]:
    return await sovereign_stack_health()


@bank_documentation_router.get("/sovereign-stack-health")
async def sovereign_stack_health_get_alias() -> dict[str, Any]:
    return await sovereign_stack_health()


@bank_documentation_router.post("/validate-pop", dependencies=_auth_deps())
async def validate_pop_alias(request: ValidateDocRequest) -> dict[str, Any]:
    return await validate_document_seals(request)


@bank_documentation_router.post("/monitor", dependencies=_auth_deps())
async def monitor_post_alias(paymentId: Optional[str] = None) -> dict[str, Any]:
    return await monitor_documentation_stack(paymentId)


@payment_documentation_router.post("/{uetr}/proof-of-payment", dependencies=_auth_deps())
async def payments_v1_pop(uetr: str, request: DocumentRequest) -> dict[str, Any]:
    params = request.to_params()
    params["uetr"] = uetr
    return get_bank_documentation_service().execute("proof-of-payment", params)


@payment_documentation_router.post("/{uetr}/deposit-slip", dependencies=_auth_deps())
async def payments_v1_deposit_slip(uetr: str, request: DocumentRequest) -> dict[str, Any]:
    params = request.to_params()
    params["uetr"] = uetr
    return get_bank_documentation_service().execute("deposit-slip", params)


@payment_documentation_router.post("/{uetr}/wire-confirmation", dependencies=_auth_deps())
async def payments_v1_wire_confirmation(uetr: str, request: DocumentRequest) -> dict[str, Any]:
    params = request.to_params()
    params["uetr"] = uetr
    return get_bank_documentation_service().execute("wire-confirmation", params)


@payment_documentation_router.get("/health")
async def payment_documentation_health() -> dict[str, Any]:
    # Public: liveness/readiness probes and CI/CD hit this without credentials.
    # The router is included WITHOUT a blanket auth dependency, so protection is
    # applied per-route (below) instead of gating this health endpoint.
    return get_bank_documentation_service().get_health()


@payment_documentation_router.get("/{reference}/proof-of-payment", dependencies=_auth_deps())
async def payments_v1_get_pop(reference: str, request: Request) -> dict[str, Any]:
    from korenet_infrastructure.api.bank_connector_router import _get_document_by_reference

    return await _get_document_by_reference(reference, "pop", request)


@payment_documentation_router.get("/{reference}/deposit-slip", dependencies=_auth_deps())
async def payments_v1_get_deposit(reference: str, request: Request) -> dict[str, Any]:
    from korenet_infrastructure.api.bank_connector_router import _get_document_by_reference

    return await _get_document_by_reference(reference, "deposit-slip", request)


@payment_documentation_router.get("/{reference}/wire-confirmation", dependencies=_auth_deps())
async def payments_v1_get_wire(reference: str, request: Request) -> dict[str, Any]:
    from korenet_infrastructure.api.bank_connector_router import _get_document_by_reference

    return await _get_document_by_reference(reference, "wire-confirmation", request)


@bank_docs_internal_router.post("/execute")
async def bank_docs_execute(request: BankDocsExecuteRequest) -> dict[str, Any]:
    svc = get_bank_documentation_service()
    try:
        if request.operation in {"package", "full-package", "zip"}:
            return svc.generate_package(request.parameters)
        if request.operation in {"eternal-package", "omega777-eternal", "omega777/eternal-package"}:
            return svc.generate_eternal(request.parameters)
        return svc.execute(request.operation, request.parameters)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@bank_docs_internal_router.get("/health")
async def bank_docs_internal_health() -> dict[str, Any]:
    return get_bank_documentation_service().get_health()


@bank_docs_internal_router.get("/status/{doc_id}")
async def bank_docs_status(doc_id: str) -> dict[str, Any]:
    health = get_bank_documentation_service().get_health()
    return {
        "id": doc_id,
        "status": health.get("status", "OPERATIONAL"),
        "service": "bank-docs",
        "sovereignMode": health.get("sovereignMode", "ETERNAL_GODMODE"),
        "gfoCode": health.get("gfoCode"),
    }


@bank_docs_internal_router.get("/validate/{doc_id}")
async def bank_docs_validate(doc_id: str, paymentId: Optional[str] = None, uetr: Optional[str] = None) -> dict[str, Any]:
    if not paymentId or not uetr:
        return {
            "id": doc_id,
            "valid": False,
            "error": "paymentId and uetr query parameters required for seal validation",
            "service": "bank-docs",
        }
    result = get_bank_documentation_service().validate_doc(
        payment_id=paymentId,
        uetr=uetr,
        document_type=doc_id,
    )
    result["id"] = doc_id
    result["service"] = "bank-docs"
    return result
