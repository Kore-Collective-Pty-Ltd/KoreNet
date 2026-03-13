"""
KoreNet REST API Application
FastAPI-based REST API exposing all KoreNet infrastructure services.

Endpoints:
- POST /api/v1/payments              - Process a payment
- GET  /api/v1/payments               - List processed payments
- GET  /api/v1/payments/{kore_id}     - Get payment by Kore ID
- POST /api/v1/bic/validate           - Validate a single BIC
- POST /api/v1/bic/validate-batch     - Validate multiple BICs
- GET  /api/v1/rails/health           - Rail dispatcher health
- GET  /api/v1/rails/connectors       - List connectors
- GET  /api/v1/rails/history          - Dispatch history
- GET  /api/v1/transactions/{kore_id} - Transaction details
- GET  /api/v1/health                 - System health
- GET  /api/v1/docs/generate          - Generate documentation suite
- GET  /api/v1/docs/generate-pdf      - Generate PDF documentation
- GET  /api/v1/diagrams/{name}        - Get architecture diagram
- GET  /dashboard                     - Kore Now monitoring dashboard
"""

import logging
import os
import tempfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from ..banking_rails import BankingRailType, RailDispatcher
from ..services.bic_validator import BICValidator
from ..services.interceptor import KorePaymentInterceptor

logger = logging.getLogger("KoreNet.API")

# ── Pydantic request/response models ─────────────────────────────────

class PaymentRequest(BaseModel):
    """Payment processing request."""
    amount: float = Field(..., gt=0, description="Payment amount")
    currency: str = Field(default="ZAR", description="ISO 4217 currency code")
    sender_name: str = Field(..., description="Sender name")
    sender_bic: str = Field(..., description="Sender BIC (ISO 9362)")
    sender_account: str = Field(..., description="Sender account number")
    sender_branch: str = Field(default="", description="Sender branch code")
    beneficiary_name: str = Field(..., description="Beneficiary name")
    beneficiary_account: str = Field(..., description="Beneficiary account number")
    beneficiary_country: str = Field(default="ZA", description="Beneficiary country (ISO 3166)")
    receiver_bic: str = Field(default="", description="Receiver BIC")
    beneficiary_branch: str = Field(default="", description="Beneficiary branch code")
    beneficiary_bank: str = Field(default="", description="Beneficiary bank name")
    beneficiary_account_type: str = Field(default="Current Account", description="Account type")
    payment_type: str = Field(default="EFT", description="Payment type (EFT, RTGS, SWIFT)")
    urgency: str = Field(default="normal", description="Urgency level (normal, urgent, critical)")
    banking_rail: Optional[str] = Field(default=None, description="Banking rail override")


class BICValidateRequest(BaseModel):
    """BIC validation request."""
    bic: str = Field(..., description="BIC code to validate")


class BICBatchRequest(BaseModel):
    """Batch BIC validation request."""
    bics: List[str] = Field(..., description="List of BIC codes to validate")


class PaymentResponse(BaseModel):
    """Payment processing response."""
    kore_id: str
    uetr: str
    state: str
    amount: float
    currency: str
    sender_name: str
    beneficiary_name: str
    is_settled: bool
    state_transitions: int
    bank_slip: Optional[Dict[str, Any]] = None
    escrow: Optional[Dict[str, Any]] = None
    rail_dispatch: Optional[Dict[str, Any]] = None
    paypack_path: Optional[str] = None


class HealthResponse(BaseModel):
    """System health response."""
    status: str
    version: str
    timestamp: str
    components: Dict[str, Any]


# ── Application factory ──────────────────────────────────────────────

def create_app(
    paypack_output_dir: str = "paypack_output",
    docs_output_dir: str = "docs_output",
    enable_rail_dispatcher: bool = True,
) -> FastAPI:
    """
    Create and configure the KoreNet FastAPI application.

    Args:
        paypack_output_dir: Directory for PayPack output files
        docs_output_dir: Directory for documentation output
        enable_rail_dispatcher: Whether to initialize the rail dispatcher
    """
    app = FastAPI(
        title="KoreNet API",
        description=(
            "KoreNet Financial Operations Platform API v7.7.7\n\n"
            "Production-grade payment processing, BIC validation, "
            "banking rail dispatch, and real-time monitoring."
        ),
        version="7.7.7",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
    )

    # CORS — origins configurable via KORENET_CORS_ORIGINS env var
    cors_origins = os.environ.get(
        "KORENET_CORS_ORIGINS", "http://localhost:3000,http://localhost:8000"
    ).split(",")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Shared services ──────────────────────────────────────────
    bic_validator = BICValidator()
    rail_dispatcher: Optional[RailDispatcher] = None

    if enable_rail_dispatcher:
        rail_dispatcher = RailDispatcher()
        rail_dispatcher.initialize(
            credentials={
                "client_id": os.environ.get("KORENET_CLIENT_ID", "korenet-api"),
                "client_secret": os.environ.get("KORENET_CLIENT_SECRET", ""),
            },
            lick_variants=["LICK-OMNIVISION", "LICK-SOVEREIGN"],
            uv_variants=["UV-CORE", "UV-UNIVERSAL"],
        )

    interceptor = KorePaymentInterceptor(
        paypack_output_dir=paypack_output_dir,
        rail_dispatcher=rail_dispatcher,
    )

    os.makedirs(paypack_output_dir, exist_ok=True)
    os.makedirs(docs_output_dir, exist_ok=True)

    # ── Payment endpoints ────────────────────────────────────────

    @app.post("/api/v1/payments", response_model=PaymentResponse, tags=["Payments"])
    async def process_payment(request: PaymentRequest) -> PaymentResponse:
        """
        Process a payment through the full KoreNet pipeline.

        The payment passes through all 15 interceptor responsibilities:
        Kore ID, UETR, compliance, routing, orchestration, oracle,
        Infinity, Omega, escrow, settlement, ledger, slip, PayPack,
        visibility, monitoring.
        """
        # Resolve banking rail enum
        rail_enum = None
        if request.banking_rail:
            try:
                rail_enum = BankingRailType(request.banking_rail)
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid banking_rail: {request.banking_rail}. "
                    f"Valid options: {[r.value for r in BankingRailType]}",
                )

        txn = interceptor.process_payment(
            amount=request.amount,
            currency=request.currency,
            sender_name=request.sender_name,
            sender_bic=request.sender_bic,
            sender_account=request.sender_account,
            sender_branch=request.sender_branch,
            beneficiary_name=request.beneficiary_name,
            beneficiary_account=request.beneficiary_account,
            beneficiary_country=request.beneficiary_country,
            receiver_bic=request.receiver_bic,
            beneficiary_branch=request.beneficiary_branch,
            beneficiary_bank=request.beneficiary_bank,
            beneficiary_account_type=request.beneficiary_account_type,
            payment_type=request.payment_type,
            urgency=request.urgency,
            banking_rail=rail_enum,
        )

        return PaymentResponse(
            kore_id=txn.kore_id,
            uetr=txn.uetr,
            state=txn.state.value,
            amount=txn.amount,
            currency=txn.currency,
            sender_name=txn.sender_name,
            beneficiary_name=txn.beneficiary_name,
            is_settled=txn.is_settled,
            state_transitions=len(txn.state_machine.history),
            bank_slip=txn.bank_slip.to_dict() if txn.bank_slip else None,
            escrow=txn.escrow,
            rail_dispatch=txn.metadata.get("rail_dispatch"),
            paypack_path=txn.paypack_path,
        )

    @app.get("/api/v1/payments", tags=["Payments"])
    async def list_payments(
        limit: int = Query(default=50, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
    ) -> Dict[str, Any]:
        """List all processed payments."""
        all_txns = interceptor.processed_transactions
        total = len(all_txns)
        txns = all_txns[offset : offset + limit]
        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "payments": [
                {
                    "kore_id": t.kore_id,
                    "uetr": t.uetr,
                    "state": t.state.value,
                    "amount": t.amount,
                    "currency": t.currency,
                    "sender_name": t.sender_name,
                    "beneficiary_name": t.beneficiary_name,
                    "is_settled": t.is_settled,
                    "created_at": t.created_at,
                }
                for t in txns
            ],
        }

    @app.get("/api/v1/payments/{kore_id}", tags=["Payments"])
    async def get_payment(kore_id: str) -> Dict[str, Any]:
        """Get full payment details by Kore ID."""
        for txn in interceptor.processed_transactions:
            if txn.kore_id == kore_id:
                return txn.to_dict()
        raise HTTPException(status_code=404, detail=f"Payment {kore_id} not found")

    # ── BIC validation endpoints ─────────────────────────────────

    @app.post("/api/v1/bic/validate", tags=["BIC Validation"])
    async def validate_bic(request: BICValidateRequest) -> Dict[str, Any]:
        """
        Validate a BIC code against ISO 9362 standard.

        Checks:
        - ISO 9362 format (8 or 11 alphanumeric characters)
        - ABOR pattern detection (INVALID_BIC_PATTERN)
        - Bank/country/location/branch code parsing
        """
        result = bic_validator.validate(request.bic)
        return result.to_dict()

    @app.post("/api/v1/bic/validate-batch", tags=["BIC Validation"])
    async def validate_bic_batch(request: BICBatchRequest) -> Dict[str, Any]:
        """Validate multiple BIC codes in a single request."""
        results = bic_validator.validate_batch(request.bics)
        return {
            "total": len(results),
            "valid_count": sum(1 for r in results if r.valid),
            "invalid_count": sum(1 for r in results if not r.valid),
            "results": [r.to_dict() for r in results],
        }

    @app.get("/api/v1/bic/history", tags=["BIC Validation"])
    async def bic_validation_history() -> Dict[str, Any]:
        """Get BIC validation history."""
        return {
            "stats": bic_validator.to_dict(),
            "history": [r.to_dict() for r in bic_validator.validation_history],
        }

    # ── Rail dispatcher endpoints ────────────────────────────────

    @app.get("/api/v1/rails/health", tags=["Banking Rails"])
    async def rails_health() -> Dict[str, Any]:
        """Get health status of all banking rail connectors."""
        if not rail_dispatcher:
            return {"status": "DISABLED", "message": "Rail dispatcher not enabled"}
        return rail_dispatcher.health_check()

    @app.get("/api/v1/rails/connectors", tags=["Banking Rails"])
    async def rails_connectors() -> Dict[str, Any]:
        """List all registered banking rail connectors."""
        if not rail_dispatcher:
            return {"connectors": {}}
        return {"connectors": rail_dispatcher.list_connectors()}

    @app.get("/api/v1/rails/history", tags=["Banking Rails"])
    async def rails_dispatch_history() -> Dict[str, Any]:
        """Get payment dispatch history."""
        if not rail_dispatcher:
            return {"history": []}
        history = rail_dispatcher.get_dispatch_history()
        return {"total": len(history), "history": history}

    # ── System health ────────────────────────────────────────────

    @app.get("/api/v1/health", response_model=HealthResponse, tags=["System"])
    async def system_health() -> HealthResponse:
        """Get overall system health status."""
        components: Dict[str, Any] = {
            "payment_interceptor": {
                "status": "OPERATIONAL",
                "total_processed": interceptor.total_processed,
            },
            "bic_validator": bic_validator.to_dict(),
            "rail_dispatcher": (
                rail_dispatcher.health_check() if rail_dispatcher else {"status": "DISABLED"}
            ),
        }
        return HealthResponse(
            status="OPERATIONAL",
            version="7.7.7",
            timestamp=datetime.now(timezone.utc).isoformat(),
            components=components,
        )

    # ── Documentation endpoints ──────────────────────────────────

    @app.get("/api/v1/docs/generate", tags=["Documentation"])
    async def generate_docs() -> Dict[str, Any]:
        """Generate the complete KoreNet documentation suite (JSON/Markdown)."""
        from ..docs.doc_generator import DocumentationSuiteGenerator
        generator = DocumentationSuiteGenerator(output_dir=docs_output_dir)
        manifest = generator.generate_all()
        return manifest

    @app.get("/api/v1/docs/generate-pdf", tags=["Documentation"])
    async def generate_docs_pdf() -> Dict[str, Any]:
        """Generate the complete KoreNet documentation suite as PDFs."""
        from ..docs.pdf_renderer import PDFDocumentRenderer
        renderer = PDFDocumentRenderer(output_dir=docs_output_dir)
        result = renderer.render_all()
        return result

    # ── Architecture diagram endpoints ───────────────────────────

    @app.get("/api/v1/diagrams", tags=["Architecture"])
    async def list_diagrams() -> Dict[str, Any]:
        """List all available architecture diagrams."""
        from ..docs.architecture_diagrams import ArchitectureDiagramGenerator
        gen = ArchitectureDiagramGenerator(output_dir=docs_output_dir)
        return {
            "diagrams": [
                {"name": "system_topology", "description": "KoreNet System Topology Map"},
                {"name": "payment_lifecycle", "description": "Payment State Machine Lifecycle"},
                {"name": "banking_rails", "description": "South Africa Banking Rail Architecture"},
                {"name": "interceptor_pipeline", "description": "KorePaymentInterceptor Pipeline"},
                {"name": "ledger_fabric", "description": "Five-Layer Ledger Fabric"},
                {"name": "compliance_pipeline", "description": "Compliance Pipeline Flow"},
            ]
        }

    @app.get("/api/v1/diagrams/{name}", tags=["Architecture"])
    async def get_diagram(name: str, format: str = Query(default="svg")) -> Any:
        """
        Get a specific architecture diagram.

        Available diagrams:
        - system_topology: KoreNet System Topology Map
        - payment_lifecycle: Payment State Machine Lifecycle
        - banking_rails: South Africa Banking Rail Architecture
        - interceptor_pipeline: KorePaymentInterceptor Pipeline
        - ledger_fabric: Five-Layer Ledger Fabric
        - compliance_pipeline: Compliance Pipeline Flow

        Formats: svg (default), json (raw data)
        """
        from ..docs.architecture_diagrams import ArchitectureDiagramGenerator
        gen = ArchitectureDiagramGenerator(output_dir=docs_output_dir)

        diagram_methods = {
            "system_topology": gen.generate_system_topology,
            "payment_lifecycle": gen.generate_payment_lifecycle,
            "banking_rails": gen.generate_banking_rails,
            "interceptor_pipeline": gen.generate_interceptor_pipeline,
            "ledger_fabric": gen.generate_ledger_fabric,
            "compliance_pipeline": gen.generate_compliance_pipeline,
        }

        if name not in diagram_methods:
            raise HTTPException(
                status_code=404,
                detail=f"Diagram '{name}' not found. Available: {list(diagram_methods.keys())}",
            )

        result = diagram_methods[name]()
        if format == "svg":
            return HTMLResponse(content=result["svg"], media_type="image/svg+xml")
        return result

    @app.get("/api/v1/diagrams/all/generate", tags=["Architecture"])
    async def generate_all_diagrams() -> Dict[str, Any]:
        """Generate all architecture diagrams."""
        from ..docs.architecture_diagrams import ArchitectureDiagramGenerator
        gen = ArchitectureDiagramGenerator(output_dir=docs_output_dir)
        return gen.generate_all()

    # ── Dashboard ────────────────────────────────────────────────

    @app.get("/dashboard", response_class=HTMLResponse, tags=["Dashboard"])
    async def dashboard() -> HTMLResponse:
        """Kore Now real-time monitoring dashboard."""
        from ..dashboard.kore_now_dashboard import generate_dashboard_html
        html = generate_dashboard_html()
        return HTMLResponse(content=html)

    @app.get("/dashboard/data", tags=["Dashboard"])
    async def dashboard_data() -> Dict[str, Any]:
        """Get real-time dashboard data (JSON endpoint for AJAX polling)."""
        txns = interceptor.processed_transactions
        recent = txns[-20:] if len(txns) > 20 else txns

        # State distribution
        state_dist: Dict[str, int] = {}
        for t in txns:
            state_dist[t.state.value] = state_dist.get(t.state.value, 0) + 1

        # Rail distribution
        rail_dist: Dict[str, int] = {}
        for t in txns:
            rd = t.metadata.get("rail_dispatch", {})
            rail_type = rd.get("rail_type", "NONE")
            rail_dist[rail_type] = rail_dist.get(rail_type, 0) + 1

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total_transactions": len(txns),
            "settled_count": sum(1 for t in txns if t.is_settled),
            "failed_count": sum(1 for t in txns if t.state.value == "FAILED"),
            "state_distribution": state_dist,
            "rail_distribution": rail_dist,
            "recent_transactions": [
                {
                    "kore_id": t.kore_id,
                    "uetr": t.uetr,
                    "state": t.state.value,
                    "amount": t.amount,
                    "currency": t.currency,
                    "sender_name": t.sender_name,
                    "beneficiary_name": t.beneficiary_name,
                    "is_settled": t.is_settled,
                    "created_at": t.created_at,
                    "payment_type": t.payment_type,
                }
                for t in reversed(recent)
            ],
            "rail_health": (
                rail_dispatcher.health_check() if rail_dispatcher else {"status": "DISABLED"}
            ),
            "system_status": "OPERATIONAL",
        }

    return app


# Default application instance
app = create_app()
