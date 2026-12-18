import asyncio
import base64
import hashlib
import hmac
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Union
from uuid import UUID, uuid4

import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from korenet_api_proxy import (
    UpstreamConfigurationError,
    proxy_to_korenet_api,
    report_proxy_configuration_failure,
    validate_proxy_configuration,
)
from pydantic import BaseModel, Field, field_validator

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _generate_operation_id(route: APIRoute) -> str:
    methods = "_".join(sorted(method.lower() for method in (route.methods or [])))
    normalized_path = (
        route.path_format.strip("/")
        .replace("/", "_")
        .replace("{", "")
        .replace("}", "")
        .replace("-", "_")
    )
    tag = (route.tags[0] if route.tags else "default").lower().replace(" ", "_")
    return f"{tag}_{methods}_{normalized_path or 'root'}"


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("KoreNet API Gateway starting up...")
    try:
        validate_proxy_configuration()
        app.state.proxy_configuration_error = None
        app.state.proxy_configuration_correlation_id = None
    except UpstreamConfigurationError as exc:
        app.state.proxy_configuration_error = exc
        app.state.proxy_configuration_correlation_id = (
            report_proxy_configuration_failure(exc)
        )
        logger.critical("KoreNet.API proxy is not ready: %s", exc)
    try:
        yield
    finally:
        logger.info("KoreNet API Gateway shutting down...")


# Initialize FastAPI app
app = FastAPI(
    title="KoreNet API Gateway",
    description="KoreNet PASSPORT Financial Settlement System - Main API Gateway",
    version="7.7.16",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    generate_unique_id_function=_generate_operation_id,
    lifespan=lifespan,
)

from router_bootstrap import register_routers
from vector_zulu_proxy_router import router as vector_zulu_proxy_router

# Security
security = HTTPBearer(auto_error=False)

# Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://korenet.cloud", "https://*.korenet.cloud"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=[
        "api.korenet.cloud",
        "*.korenet.cloud",
        "localhost",
        "127.0.0.1",
        "*",
    ],
)


# Pydantic Models
class LoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8, max_length=128)
    mfa_token: Optional[str] = None


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=32)


class AuthResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int = 3600
    user_id: UUID
    permissions: List[str]


class PaymentRequest(BaseModel):
    amount: float = Field(..., gt=0, description="Payment amount")
    currency: str = Field(
        ..., pattern="^[A-Z]{3}$", description="ISO 4217 currency code"
    )
    from_account: str = Field(..., min_length=1, max_length=50)
    to_account: str = Field(..., min_length=1, max_length=50)
    reference: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = Field(None, max_length=500)
    metadata: Optional[Dict[str, Any]] = None

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, v: str) -> str:
        allowed_currencies = ["USD", "EUR", "GBP", "ZAR", "UGX", "KES", "NGN"]
        if v not in allowed_currencies:
            raise ValueError(
                f'Currency must be one of: {", ".join(allowed_currencies)}'
            )
        return v


class PaymentResponse(BaseModel):
    payment_id: UUID
    status: str
    created_at: datetime
    estimated_completion: Optional[datetime] = None


class Payment(BaseModel):
    payment_id: UUID
    amount: float
    currency: str
    from_account: str
    to_account: str
    reference: Optional[str]
    description: Optional[str]
    status: str
    created_at: datetime
    updated_at: Optional[datetime]
    completed_at: Optional[datetime]
    metadata: Optional[Dict[str, Any]]
    fees: Optional[float]
    exchange_rate: Optional[float]


class VaultCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    currency: str = Field(..., pattern="^[A-Z]{3}$")
    vault_type: str = Field(..., pattern="^(OPERATIONAL|SETTLEMENT|RESERVE)$")
    metadata: Optional[Dict[str, Any]] = None


class VaultBalance(BaseModel):
    vault_id: UUID
    available_balance: float
    reserved_balance: float
    total_balance: float
    currency: str
    last_updated: datetime


class HealthResponse(BaseModel):
    status: str
    version: str
    timestamp: datetime
    services: Dict[str, str]


class ErrorResponse(BaseModel):
    error: str
    message: str
    code: int
    timestamp: str
    request_id: str


# Global variables for demo purposes
auth_tokens = {}


def _get_lick_key_bytes() -> bytes:
    secret = (
        os.environ.get("KORE_LICK_HMAC_KEY")
        or os.environ.get("LICK_HMAC_SECRET")
        or os.environ.get("LICK__HmacKey")
        or os.environ.get("SENTINEL_LICK_MASTER_SECRET")
    )
    if not secret:
        return b""
    try:
        return base64.b64decode(secret, validate=True)
    except Exception:
        return secret.encode("utf-8")


def _signature_matches(
    candidate_sig: str, expected_hex: str, expected_raw: bytes
) -> bool:
    sig = (candidate_sig or "").strip()
    if not sig:
        return False

    if hmac.compare_digest(sig.lower(), expected_hex.lower()):
        return True

    try:
        decoded = base64.b64decode(sig, validate=True)
        return hmac.compare_digest(decoded, expected_raw)
    except Exception:
        return False


def _validate_lick_signature(
    body_bytes: bytes, sig: str, timestamp: str, key_bytes: bytes
) -> bool:
    if not key_bytes or not sig or not timestamp:
        return False

    try:
        ts_int = int(timestamp)
        now = int(time.time())
        if abs(now - ts_int) > 300:
            return False
    except (ValueError, TypeError):
        return False

    canonical = "{}"
    try:
        body_dict = json.loads(body_bytes) if body_bytes else {}
        canonical = json.dumps(body_dict, separators=(",", ":"), sort_keys=True)
    except (json.JSONDecodeError, TypeError):
        canonical = "{}"

    body_text = body_bytes.decode("utf-8") if body_bytes else ""
    messages = [
        f"{canonical}\n{timestamp}",
        f"{body_text}\n{timestamp}",
        f"{canonical}:{timestamp}",
        f"{body_text}:{timestamp}",
    ]

    for message in messages:
        expected_raw = hmac.new(
            key_bytes, message.encode("utf-8"), hashlib.sha256
        ).digest()
        expected_hex = expected_raw.hex()
        if _signature_matches(sig, expected_hex, expected_raw):
            return True

    return False


def _extract_lick_auth(request: Request) -> tuple[str, str]:
    sig = (
        request.headers.get("x-lick-sig")
        or request.headers.get("x-lick-signature")
        or request.query_params.get("lick_sig")
        or request.query_params.get("x_lick_sig")
        or ""
    )
    ts = (
        request.headers.get("x-lick-ts")
        or request.headers.get("x-lick-timestamp")
        or request.query_params.get("lick_ts")
        or request.query_params.get("x_lick_ts")
        or ""
    )
    return sig, ts


# Utility Functions
def generate_token() -> str:
    """Generate a simple JWT-like token"""
    return hashlib.sha256(f"{time.time()}:{uuid4()}".encode()).hexdigest()


def _resolve_sentinel_bearer() -> str:
    for env_name in ("SENTINEL_BEARER", "SENTINEL-BEARER"):
        value = (os.environ.get(env_name) or "").strip()
        if not value or value.startswith("${") or value.lower() == "placeholder":
            continue
        return value
    return ""


async def verify_token(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> dict:
    """Verify JWT token, SENTINEL_BEARER ops token, or LICK HMAC signature."""
    expected_sentinel = _resolve_sentinel_bearer()
    api_key = request.headers.get("X-API-Key", "")
    bearer_token = credentials.credentials if credentials else ""
    if expected_sentinel and (
        (bearer_token and hmac.compare_digest(expected_sentinel, bearer_token.strip()))
        or (api_key and hmac.compare_digest(expected_sentinel, api_key.strip()))
    ):
        return {
            "user_id": "pnr-ops",
            "username": "pnr-ops",
            "role": "admin",
            "permissions": [
                "payments:write",
                "payments:read",
                "settlement:execute",
                "settlement:read",
                "user:manage",
                "monitor:read",
                "audit:read",
                "sentinel.admin",
            ],
            "auth_method": "sentinel_bearer",
        }

    lick_sig, lick_ts = _extract_lick_auth(request)
    if lick_sig and lick_ts:
        lick_key = _get_lick_key_bytes()
        if lick_key and _validate_lick_signature(
            body_bytes=await request.body(),
            sig=lick_sig,
            timestamp=lick_ts,
            key_bytes=lick_key,
        ):
            return {
                "user_id": "lick-service-account",
                "username": "lick-hmac",
                "role": "admin",
                "permissions": [
                    "payments:write",
                    "payments:read",
                    "settlement:execute",
                    "settlement:read",
                    "user:manage",
                    "monitor:read",
                    "audit:read",
                ],
                "auth_method": "lick",
            }
        logger.warning(
            "LICK auth rejected: path=%s key_present=%s sig_len=%s ts_present=%s",
            request.url.path,
            bool(lick_key),
            len(lick_sig or ""),
            bool(lick_ts),
        )
    else:
        logger.warning(
            "LICK auth headers/query missing: path=%s has_sig=%s has_ts=%s",
            request.url.path,
            bool(lick_sig),
            bool(lick_ts),
        )

    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authenticated",
        )

    token = credentials.credentials

    if token not in auth_tokens:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token"
        )

    return auth_tokens[token]


try:
    from rails_gateway_endpoints import register_rails_gateway

    register_rails_gateway(app, verify_token)
except Exception as exc:
    logger.warning("Could not load rails gateway endpoints: %s", exc)

app.include_router(vector_zulu_proxy_router)
register_routers(app)

try:
    from korenet_infrastructure.api.project_office_router import (
        router as project_office_router,
    )

    app.include_router(project_office_router, dependencies=[Depends(verify_token)])
    logger.info("✅ PMO & Project Management endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load PMO & Project Management endpoints: {e}")


def create_error_response(error: str, message: str, code: int) -> JSONResponse:
    """Create standardized error response"""
    return JSONResponse(
        status_code=code,
        content=ErrorResponse(
            error=error,
            message=message,
            code=code,
            timestamp=datetime.now(timezone.utc).isoformat(),
            request_id=str(uuid4()),
        ).dict(),
    )


# Authentication Endpoints
@app.post("/auth/login", tags=["Authentication"])
async def login_user(request: LoginRequest, http_request: Request):
    """Authenticate user and return JWT token"""
    return await proxy_to_korenet_api(
        "POST",
        "/api/auth/login",
        http_request,
        json_body=request.model_dump(),
    )


@app.post("/auth/refresh", tags=["Authentication"])
async def refresh_token(request: RefreshRequest, http_request: Request):
    """Refresh JWT token using refresh token"""
    return await proxy_to_korenet_api(
        "POST",
        "/api/auth/superadmin/token",
        http_request,
        json_body={"refreshToken": request.refresh_token},
    )


# Payment Endpoints
@app.post("/payments", tags=["Payments"])
async def initiate_payment(
    request: PaymentRequest,
    http_request: Request,
    user: dict = Depends(verify_token),
):
    """Initiate a new payment transaction via KoreNet.API."""
    if "payments:write" not in user.get("permissions", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )

    return await proxy_to_korenet_api(
        "POST",
        "/api/v1/payment/execute",
        http_request,
        json_body={
            "sourceVaultId": request.from_account,
            "beneficiaryAccount": request.to_account,
            "beneficiaryName": request.reference or "Beneficiary",
            "amount": request.amount,
            "currency": request.currency,
            "reference": request.reference,
            "paymentType": "RTGS",
        },
    )


@app.get("/payments", tags=["Payments"])
async def list_payments(
    http_request: Request,
    limit: int = 20,
    offset: int = 0,
    status: Optional[str] = None,
    user: dict = Depends(verify_token),
):
    """Retrieve list of payments for authenticated user via KoreNet.API."""
    if "payments:read" not in user.get("permissions", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )
    return await proxy_to_korenet_api(
        "GET",
        "/api/v1/payments/history",
        http_request,
    )


@app.get("/payments/{payment_id}", tags=["Payments"])
async def get_payment(
    payment_id: UUID,
    http_request: Request,
    user: dict = Depends(verify_token),
):
    """Retrieve details of a specific payment via KoreNet.API."""
    if "payments:read" not in user.get("permissions", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )
    return await proxy_to_korenet_api(
        "GET",
        f"/api/v1/payment/{payment_id}",
        http_request,
    )


@app.post("/payments/{payment_id}/cancel", tags=["Payments"])
async def cancel_payment(
    payment_id: UUID,
    http_request: Request,
    user: dict = Depends(verify_token),
):
    """Cancel a pending payment via KoreNet.API."""
    if "payments:write" not in user.get("permissions", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )
    body = None
    try:
        body = await http_request.json()
    except Exception:
        body = {}
    return await proxy_to_korenet_api(
        "POST",
        f"/api/v1/payment/{payment_id}/cancel",
        http_request,
        json_body=body,
    )


@app.get("/api/v1/payments/history", tags=["Payments"])
async def get_payments_history(http_request: Request):
    """Payment history for retroactive ops reconciliation (live KoreNet.API)."""
    return await proxy_to_korenet_api(
        "GET",
        "/api/v1/payments/history",
        http_request,
    )


# Settlement Endpoints
@app.post("/settlement/calculate", tags=["Settlement"])
async def calculate_settlement(
    request: dict,
    http_request: Request,
    user: dict = Depends(verify_token),
):
    """Calculate net settlement for a batch of transactions"""
    return await proxy_to_korenet_api(
        "POST",
        "/api/settlement/calculate",
        http_request,
        json_body=request,
    )


@app.post("/settlement/execute", tags=["Settlement"])
async def execute_settlement(
    request: dict,
    http_request: Request,
    user: dict = Depends(verify_token),
):
    """Execute settlement on blockchain"""
    return await proxy_to_korenet_api(
        "POST",
        "/api/settlement/execute",
        http_request,
        json_body=request,
    )


# Vault Endpoints
@app.get("/vaults", tags=["Vaults"])
async def list_vaults(http_request: Request, user: dict = Depends(verify_token)):
    """List all vaults accessible to the user via KoreNet.API."""
    if "vaults:read" not in user.get("permissions", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )
    return await proxy_to_korenet_api("GET", "/api/v1/vaults", http_request)


@app.post("/vaults", tags=["Vaults"])
async def create_vault(
    request: VaultCreateRequest,
    http_request: Request,
    user: dict = Depends(verify_token),
):
    """Create a new vault via KoreNet.API."""
    if "vaults:write" not in user.get("permissions", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )
    return await proxy_to_korenet_api(
        "POST",
        "/api/Vault",
        http_request,
        json_body=request.model_dump(),
    )


@app.get("/vaults/{vault_id}/balance", tags=["Vaults"])
async def get_vault_balance(
    vault_id: UUID,
    http_request: Request,
    user: dict = Depends(verify_token),
):
    """Get current balance of a vault via KoreNet.API."""
    if "vaults:read" not in user.get("permissions", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )
    return await proxy_to_korenet_api(
        "GET",
        f"/api/Vault/{vault_id}/balance",
        http_request,
    )


# Open Banking Endpoints
@app.get("/open-banking/accounts", tags=["OpenBanking"])
async def get_accounts(http_request: Request, user: dict = Depends(verify_token)):
    """Get list of bank accounts (Open Banking API)"""
    return await proxy_to_korenet_api("GET", "/api/open-banking/accounts", http_request)


@app.get("/open-banking/accounts/{account_id}/balance", tags=["OpenBanking"])
async def get_account_balance(
    account_id: str,
    http_request: Request,
    user: dict = Depends(verify_token),
):
    """Get balance for specific account (Open Banking API)"""
    return await proxy_to_korenet_api(
        "GET",
        f"/api/open-banking/accounts/{account_id}/balance",
        http_request,
    )


# Compliance Endpoints
@app.post("/compliance/aml-check", tags=["Compliance"])
async def aml_check(
    request: dict,
    http_request: Request,
    user: dict = Depends(verify_token),
):
    """Perform Anti-Money Laundering screening"""
    return await proxy_to_korenet_api(
        "POST",
        "/api/v1/compliance/check",
        http_request,
        json_body={**request, "screeningType": "aml"},
    )


@app.post("/compliance/sanctions-check", tags=["Compliance"])
async def sanctions_check(
    request: dict,
    http_request: Request,
    user: dict = Depends(verify_token),
):
    """Perform sanctions list screening"""
    return await proxy_to_korenet_api(
        "POST",
        "/api/v1/compliance/check",
        http_request,
        json_body={**request, "screeningType": "sanctions"},
    )


# Monitoring Endpoints
# Monitoring Endpoints
@app.get("/api/v1/health", tags=["Monitoring"])
async def api_v1_health_check():
    """Kubernetes probe target served locally.

    Probes must never depend on upstream proxy health; a failure in the
    upstream chain previously cascaded into readiness failure.
    """
    return {
        "status": "healthy",
        "version": "7.7.7",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "environment": "Production",
    }


@app.get("/health", tags=["Monitoring"])
async def health_check():
    """Check system health status"""
    return {
        "status": "healthy",
        "version": "7.7.7",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "environment": "Production",
    }


@app.get("/readyz", tags=["Monitoring"])
async def readiness_check(request: Request):
    """Report whether mandatory KoreNet.API proxy configuration is usable."""
    try:
        validate_proxy_configuration()
    except UpstreamConfigurationError as exc:
        correlation_id = report_proxy_configuration_failure(exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "status": "not_ready",
                "error": exc.code,
                "message": str(exc),
                "correlationId": correlation_id,
            },
        )
    return {
        "status": "ready",
        "upstream": "configured",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/metrics", tags=["Monitoring"])
async def get_metrics(http_request: Request, user: dict = Depends(verify_token)):
    """Get system performance metrics from KoreNet.API."""
    return await proxy_to_korenet_api("GET", "/api/v1/metrics", http_request)


@app.post("/webhooks", tags=["Webhooks"])
async def create_webhook(request: dict, user: dict = Depends(verify_token)):
    """Create a new webhook subscription"""

    webhook_id = uuid4()

    webhook = {
        "webhook_id": webhook_id,
        "url": request.get("url"),
        "events": request.get("events", []),
        "status": "ACTIVE",
        "created_at": datetime.now(timezone.utc),
    }

    return webhook


@app.get("/webhooks", tags=["Webhooks"])
async def list_webhooks(http_request: Request, user: dict = Depends(verify_token)):
    """List all webhook subscriptions"""
    return await proxy_to_korenet_api("GET", "/api/v1/webhooks", http_request)


# Error Handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    if isinstance(exc.detail, dict):
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    return create_error_response(
        error="HTTP_ERROR", message=exc.detail, code=exc.status_code
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    logger.error(f"Unhandled exception: {exc}")
    return create_error_response(
        error="INTERNAL_ERROR", message="An internal error occurred", code=500
    )


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True, log_level="info")
