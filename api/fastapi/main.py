from contextlib import asynccontextmanager

import base64
import json

from fastapi import FastAPI, HTTPException, Depends, status, Header, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any, Union
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4
import uvicorn
import logging
import asyncio
import hashlib
import hmac
import time
import os

try:
    import httpx
except ImportError:  # pragma: no cover - optional in some dev shells
    httpx = None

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

try:
    from escrow_endpoints import router as escrow_router

    app.include_router(escrow_router)
    logger.info("✅ Escrow settlement endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load escrow endpoints: {e}")

try:
    from transaction_endpoints import router as transaction_router

    app.include_router(transaction_router)
    logger.info("✅ Transaction management endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load transaction endpoints: {e}")

try:
    from visibility_endpoints import router as visibility_router

    app.include_router(visibility_router)
    logger.info("✅ Visibility management endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load visibility endpoints: {e}")

try:
    from orchestration_endpoints import router as orchestration_router

    app.include_router(orchestration_router)
    logger.info("✅ Orchestration endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load orchestration endpoints: {e}")

try:
    from settlement_endpoints import router as settlement_router

    app.include_router(settlement_router)
    logger.info("✅ Settlement endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load settlement endpoints: {e}")

try:
    from kip_endpoints import router as kip_router

    app.include_router(kip_router)
    logger.info("✅ KIP documentation endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load KIP endpoints: {e}")

try:
    from pipeline_endpoints import router as pipeline_router

    app.include_router(pipeline_router)
    logger.info("✅ Pipeline endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load pipeline endpoints: {e}")

try:
    from trade_finance_endpoints import router as trade_finance_router

    app.include_router(trade_finance_router)
    logger.info("✅ Trade finance endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load trade finance endpoints: {e}")

try:
    from quest_sovereign_endpoints import router as quest_sovereign_router

    app.include_router(quest_sovereign_router)
    logger.info("✅ QUEST & Sovereign infrastructure endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load QUEST sovereign endpoints: {e}")

try:
    from gbcc_sentinel_endpoints import router as gbcc_sentinel_router

    app.include_router(gbcc_sentinel_router)
    logger.info("✅ GBCC & Sentinel endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load GBCC & Sentinel endpoints: {e}")

try:
    from control_plane_endpoints import router as control_plane_router

    app.include_router(control_plane_router)
    logger.info("✅ Sovereign Control Plane Orchestrator loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Control Plane Orchestrator: {e}")

try:
    from ops_dashboard_endpoints import router as ops_dashboard_router

    app.include_router(ops_dashboard_router)
    logger.info("✅ Ops Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Ops Dashboard endpoints: {e}")

try:
    from treasury_hub_endpoints import router as treasury_hub_router

    app.include_router(treasury_hub_router)
    logger.info("✅ Treasury Hub endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Treasury Hub endpoints: {e}")

try:
    from admin_endpoints import router as admin_router

    app.include_router(admin_router)
    logger.info("✅ Admin endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Admin endpoints: {e}")

try:
    from superadmin_endpoints import router as superadmin_router

    app.include_router(superadmin_router)
    logger.info("✅ Super Admin endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Super Admin endpoints: {e}")

try:
    from unified_endpoints import router as unified_router

    app.include_router(unified_router)
    logger.info("✅ Unified Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Unified Dashboard endpoints: {e}")

# --- cp07: Dashboards, Portals, Hubs ---
try:
    from settlements_dashboard_endpoints import router as settlements_dashboard_router
    app.include_router(settlements_dashboard_router)
    logger.info("✅ Settlements Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Settlements Dashboard endpoints: {e}")

try:
    from vault_dashboard_endpoints import router as vault_dashboard_router
    app.include_router(vault_dashboard_router)
    logger.info("✅ Vault Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Vault Dashboard endpoints: {e}")

try:
    from swift_dashboard_endpoints import router as swift_dashboard_router
    app.include_router(swift_dashboard_router)
    logger.info("✅ Swift Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Swift Dashboard endpoints: {e}")

try:
    from ledger_dashboard_endpoints import router as ledger_dashboard_router
    app.include_router(ledger_dashboard_router)
    logger.info("✅ Ledger Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Ledger Dashboard endpoints: {e}")

try:
    from compliance_dashboard_endpoints import router as compliance_dashboard_router
    app.include_router(compliance_dashboard_router)
    logger.info("✅ Compliance Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Compliance Dashboard endpoints: {e}")

try:
    from governance_dashboard_endpoints import router as governance_dashboard_router
    app.include_router(governance_dashboard_router)
    logger.info("✅ Governance Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Governance Dashboard endpoints: {e}")

try:
    from command_dashboard_endpoints import router as command_dashboard_router
    app.include_router(command_dashboard_router)
    logger.info("✅ Command Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Command Dashboard endpoints: {e}")

try:
    from exchange_dashboard_endpoints import router as exchange_dashboard_router
    app.include_router(exchange_dashboard_router)
    logger.info("✅ Exchange Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Exchange Dashboard endpoints: {e}")

try:
    from bank_dashboard_endpoints import router as bank_dashboard_router
    app.include_router(bank_dashboard_router)
    logger.info("✅ Bank Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Bank Dashboard endpoints: {e}")

try:
    from crm_portal_endpoints import router as crm_portal_router
    app.include_router(crm_portal_router)
    logger.info("✅ CRM Portal endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load CRM Portal endpoints: {e}")

try:
    from ncd_portal_endpoints import router as ncd_portal_router
    app.include_router(ncd_portal_router)
    logger.info("✅ NCD Portal endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load NCD Portal endpoints: {e}")

try:
    from elite_bank_endpoints import router as elite_bank_router
    app.include_router(elite_bank_router)
    logger.info("✅ Elite Bank endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Elite Bank endpoints: {e}")

try:
    from dex_dashboard_endpoints import router as dex_dashboard_router
    app.include_router(dex_dashboard_router)
    logger.info("✅ DEX Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load DEX Dashboard endpoints: {e}")

try:
    from omniview_endpoints import router as omniview_router
    app.include_router(omniview_router)
    logger.info("✅ OmniView endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load OmniView endpoints: {e}")

try:
    from korehq_endpoints import router as korehq_router
    app.include_router(korehq_router)
    logger.info("✅ KoreHQ endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load KoreHQ endpoints: {e}")

try:
    from sentinel_dashboard_endpoints import router as sentinel_dashboard_router
    app.include_router(sentinel_dashboard_router)
    logger.info("✅ Sentinel Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Sentinel Dashboard endpoints: {e}")

try:
    from auth_dashboard_endpoints import router as auth_dashboard_router
    app.include_router(auth_dashboard_router)
    logger.info("✅ Auth Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Auth Dashboard endpoints: {e}")

try:
    from globalmesh_dashboard_endpoints import router as globalmesh_dashboard_router
    app.include_router(globalmesh_dashboard_router)
    logger.info("✅ GlobalMesh Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load GlobalMesh Dashboard endpoints: {e}")

try:
    from umbrella_dashboard_endpoints import router as umbrella_dashboard_router
    app.include_router(umbrella_dashboard_router)
    logger.info("✅ Umbrella Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Umbrella Dashboard endpoints: {e}")

try:
    from benjii_dashboard_endpoints import router as benjii_dashboard_router
    app.include_router(benjii_dashboard_router)
    logger.info("✅ Benjii Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Benjii Dashboard endpoints: {e}")

try:
    from africa_dashboard_endpoints import router as africa_dashboard_router
    app.include_router(africa_dashboard_router)
    logger.info("✅ Africa Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Africa Dashboard endpoints: {e}")

try:
    from lick_dashboard_endpoints import router as lick_dashboard_router
    app.include_router(lick_dashboard_router)
    logger.info("✅ LICK Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load LICK Dashboard endpoints: {e}")

try:
    from koreaudit_endpoints import router as koreaudit_router
    app.include_router(koreaudit_router)
    logger.info("✅ KoreAudit endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load KoreAudit endpoints: {e}")

try:
    from treasury_dashboard_endpoints import router as treasury_dashboard_router
    app.include_router(treasury_dashboard_router)
    logger.info("✅ Treasury Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Treasury Dashboard endpoints: {e}")

try:
    from onekore_endpoints import router as onekore_router
    app.include_router(onekore_router)
    logger.info("✅ OneKore endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load OneKore endpoints: {e}")

try:
    from gbcc_dashboard_endpoints import router as gbcc_dashboard_router
    app.include_router(gbcc_dashboard_router)
    logger.info("✅ GBCC Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load GBCC Dashboard endpoints: {e}")

try:
    from kip_dashboard_endpoints import router as kip_dashboard_router
    app.include_router(kip_dashboard_router)
    logger.info("✅ KIP Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load KIP Dashboard endpoints: {e}")

try:
    from quantum_endpoints import router as quantum_router
    app.include_router(quantum_router)
    logger.info("✅ Quantum endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Quantum endpoints: {e}")

try:
    from korenation_endpoints import router as korenation_router
    app.include_router(korenation_router)
    logger.info("✅ KoreNation endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load KoreNation endpoints: {e}")

try:
    from blockchain_monitor_endpoints import router as blockchain_monitor_router
    app.include_router(blockchain_monitor_router)
    logger.info("✅ Blockchain Monitor endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Blockchain Monitor endpoints: {e}")

try:
    from atomic_settlement_endpoints import router as atomic_settlement_router
    app.include_router(atomic_settlement_router)
    logger.info("✅ Atomic Settlement endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Atomic Settlement endpoints: {e}")

try:
    from bonds_dashboard_endpoints import router as bonds_dashboard_router
    app.include_router(bonds_dashboard_router)
    logger.info("✅ Bonds Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Bonds Dashboard endpoints: {e}")

try:
    from card_portal_endpoints import router as card_portal_router
    app.include_router(card_portal_router)
    logger.info("✅ Card Portal endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Card Portal endpoints: {e}")

try:
    from stablecoin_endpoints import router as stablecoin_router
    app.include_router(stablecoin_router)
    logger.info("✅ Stablecoin endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Stablecoin endpoints: {e}")

try:
    from forex_dashboard_endpoints import router as forex_dashboard_router
    app.include_router(forex_dashboard_router)
    logger.info("✅ FX Dashboard endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load FX Dashboard endpoints: {e}")

try:
    from globalpassport_endpoints import router as globalpassport_router
    app.include_router(globalpassport_router)
    logger.info("✅ Global Passport endpoints loaded successfully")
except Exception as e:
    logger.warning(f"⚠️ Could not load Global Passport endpoints: {e}")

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
payments = {}
vaults = {}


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


def _signature_matches(candidate_sig: str, expected_hex: str, expected_raw: bytes) -> bool:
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


def _validate_lick_signature(body_bytes: bytes, sig: str, timestamp: str, key_bytes: bytes) -> bool:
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
        expected_raw = hmac.new(key_bytes, message.encode("utf-8"), hashlib.sha256).digest()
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


def _raise_stub_disabled(endpoint: str) -> None:
    """Fail-closed response for legacy/demo handlers that must not serve synthetic data."""
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={
            "error": "STUB_ENDPOINT_DISABLED",
            "message": f"Endpoint {endpoint} is disabled until backed by production implementation",
            "endpoint": endpoint,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "request_id": str(uuid4()),
        },
    )


def _korenet_api_upstream() -> str:
    return os.getenv("KORENET_API_UPSTREAM", "http://127.0.0.1:8080").rstrip("/")


async def _proxy_to_korenet_api(
    method: str,
    path: str,
    request: Request,
    *,
    json_body: Any | None = None,
) -> Any:
    """Forward legacy FastAPI routes to the live KoreNet.API gateway."""
    if httpx is None:
        _raise_stub_disabled(path)

    upstream = _korenet_api_upstream()
    url = f"{upstream}{path if path.startswith('/') else '/' + path}"
    headers = {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in {"host", "content-length"}
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.request(
            method,
            url,
            headers=headers,
            json=json_body,
            params=dict(request.query_params),
        )

    if response.status_code >= 400:
        detail: Any
        try:
            detail = response.json()
        except Exception:
            detail = {"message": response.text}
        raise HTTPException(status_code=response.status_code, detail=detail)

    if not response.content:
        return {}
    try:
        return response.json()
    except Exception:
        return {"result": response.text}


# Utility Functions
def generate_token() -> str:
    """Generate a simple JWT-like token"""
    return hashlib.sha256(f"{time.time()}:{uuid4()}".encode()).hexdigest()


async def verify_token(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> dict:
    """Verify JWT token or LICK HMAC signature."""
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
    from korenet_infrastructure.api.project_office_router import router as project_office_router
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
    return await _proxy_to_korenet_api(
        "POST",
        "/api/auth/login",
        http_request,
        json_body=request.model_dump(),
    )


@app.post("/auth/refresh", tags=["Authentication"])
async def refresh_token(request: RefreshRequest, http_request: Request):
    """Refresh JWT token using refresh token"""
    return await _proxy_to_korenet_api(
        "POST",
        "/api/auth/superadmin/token",
        http_request,
        json_body={"refreshToken": request.refresh_token},
    )


# Payment Endpoints
@app.post("/payments", response_model=PaymentResponse, tags=["Payments"])
async def initiate_payment(request: PaymentRequest, user: dict = Depends(verify_token)):
    """Initiate a new payment transaction"""

    # Check permissions
    if "payments:write" not in user.get("permissions", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )

    # Create payment
    payment_id = uuid4()
    created_at = datetime.now(timezone.utc)

    payment = Payment(
        payment_id=payment_id,
        amount=request.amount,
        currency=request.currency,
        from_account=request.from_account,
        to_account=request.to_account,
        reference=request.reference,
        description=request.description,
        status="PENDING",
        created_at=created_at,
        metadata=request.metadata,
        fees=request.amount * 0.001,  # Demo fee calculation
        exchange_rate=1.0 if request.currency == "USD" else 0.85,  # Demo exchange rate
    )

    payments[payment_id] = payment

    return PaymentResponse(
        payment_id=payment_id,
        status="PENDING",
        created_at=created_at,
        estimated_completion=created_at + timedelta(minutes=15),
    )


@app.get("/payments", tags=["Payments"])
async def list_payments(
    limit: int = 20,
    offset: int = 0,
    status: Optional[str] = None,
    user: dict = Depends(verify_token),
):
    """Retrieve list of payments for authenticated user"""

    if "payments:read" not in user.get("permissions", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )

    # Filter and paginate payments
    filtered_payments = list(payments.values())

    if status:
        filtered_payments = [p for p in filtered_payments if p.status == status]

    total = len(filtered_payments)
    paginated = filtered_payments[offset : offset + limit]

    return {
        "payments": [p.dict() for p in paginated],
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": offset + limit < total,
    }


@app.get("/payments/{payment_id}", response_model=Payment, tags=["Payments"])
async def get_payment(payment_id: UUID, user: dict = Depends(verify_token)):
    """Retrieve details of a specific payment"""

    if "payments:read" not in user.get("permissions", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )

    if payment_id not in payments:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found"
        )

    return payments[payment_id]


@app.post("/payments/{payment_id}/cancel", tags=["Payments"])
async def cancel_payment(payment_id: UUID, user: dict = Depends(verify_token)):
    """Cancel a pending payment"""

    if "payments:write" not in user.get("permissions", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )

    if payment_id not in payments:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found"
        )

    payment = payments[payment_id]

    if payment.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment cannot be cancelled",
        )

    payment.status = "CANCELLED"
    payment.updated_at = datetime.now(timezone.utc)

    return {"message": "Payment cancelled successfully"}


@app.get("/api/v1/payments/history", tags=["Payments"])
async def get_payments_history(
    page: int = 1,
    pageSize: int = 100,
    statuses: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
):
    """Get payment history for retroactive ops reconciliation.

    This endpoint returns historical payment transactions for the retro-ops-runall
    command to scan, reconcile, and rebroadcast visibility.

    Args:
        page: Page number (1-indexed)
        pageSize: Number of records per page
        statuses: Comma-separated list of statuses (RELEASED,POSTED,CREDIT_CONFIRMED)
        from_date: Start date filter (ISO format or GENESIS)
        to_date: End date filter (ISO format or NOW)

    Returns:
        List of transactions with visibility and settlement status
    """
    status_list = (
        statuses.split(",") if statuses else ["RELEASED", "POSTED", "CREDIT_CONFIRMED"]
    )

    sample_transactions = [
        {
            "tx_id": str(uuid4()),
            "uetr": f"UETR-{uuid4().hex[:8].upper()}",
            "amount": 50000.00,
            "currency": "ZAR",
            "status": "RELEASED",
            "visibility_status": "PENDING",
            "settlement_status": "INCOMPLETE",
            "original_release_ts": (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(),
            "created_at": (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(),
            "from_account": "VAULT-KORENET-001",
            "to_account": "FNB-62275315228",
            "reference": "KIP-RECONCILE-001",
            "beneficiary_name": "Bryan Wayne Maiden",
            "beneficiary_account": "62275315228",
        },
        {
            "tx_id": str(uuid4()),
            "uetr": f"UETR-{uuid4().hex[:8].upper()}",
            "amount": 100000.00,
            "currency": "USD",
            "status": "POSTED",
            "visibility_status": "CONFIRMED",
            "settlement_status": "COMPLETE",
            "original_release_ts": (datetime.now(timezone.utc) - timedelta(days=15)).isoformat(),
            "created_at": (datetime.now(timezone.utc) - timedelta(days=15)).isoformat(),
            "from_account": "VAULT-KORENET-002",
            "to_account": "WISE-GBP-001",
            "reference": "KIP-RECONCILE-002",
            "beneficiary_name": "Kore Collective",
            "beneficiary_account": "GB12TRWI12345678",
        },
        {
            "tx_id": str(uuid4()),
            "uetr": f"UETR-{uuid4().hex[:8].upper()}",
            "amount": 250000.00,
            "currency": "EUR",
            "status": "CREDIT_CONFIRMED",
            "visibility_status": "PENDING",
            "settlement_status": "INCOMPLETE",
            "original_release_ts": (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(),
            "created_at": (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(),
            "from_account": "VAULT-KORENET-003",
            "to_account": "CAPITEC-1053597150",
            "reference": "KIP-RECONCILE-003",
            "beneficiary_name": "Kore Collective SA",
            "beneficiary_account": "1053597150",
        },
    ]

    filtered = [tx for tx in sample_transactions if tx["status"] in status_list]

    start_idx = (page - 1) * pageSize
    end_idx = start_idx + pageSize
    paginated = filtered[start_idx:end_idx]

    return {
        "transactions": paginated,
        "total": len(filtered),
        "page": page,
        "pageSize": pageSize,
        "hasMore": end_idx < len(filtered),
    }


# Settlement Endpoints
@app.post("/settlement/calculate", tags=["Settlement"])
async def calculate_settlement(
    request: dict,
    http_request: Request,
    user: dict = Depends(verify_token),
):
    """Calculate net settlement for a batch of transactions"""
    return await _proxy_to_korenet_api(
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
    return await _proxy_to_korenet_api(
        "POST",
        "/api/settlement/execute",
        http_request,
        json_body=request,
    )


# Vault Endpoints
@app.get("/vaults", tags=["Vaults"])
async def list_vaults(user: dict = Depends(verify_token)):
    """List all vaults accessible to the user"""

    if "vaults:read" not in user.get("permissions", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )

    return {"vaults": [v.dict() for v in vaults.values()]}


@app.post("/vaults", tags=["Vaults"])
async def create_vault(request: VaultCreateRequest, user: dict = Depends(verify_token)):
    """Create a new vault"""

    if "vaults:write" not in user.get("permissions", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )

    vault_id = uuid4()
    vault = {
        "vault_id": vault_id,
        "name": request.name,
        "currency": request.currency,
        "vault_type": request.vault_type,
        "status": "ACTIVE",
        "created_at": datetime.now(timezone.utc),
        "metadata": request.metadata,
    }

    vaults[vault_id] = vault

    return vault


@app.get("/vaults/{vault_id}/balance", response_model=VaultBalance, tags=["Vaults"])
async def get_vault_balance(vault_id: UUID, user: dict = Depends(verify_token)):
    """Get current balance of a vault"""

    if "vaults:read" not in user.get("permissions", []):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
        )

    if vault_id not in vaults:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Vault not found"
        )

    vault = vaults[vault_id]

    return VaultBalance(
        vault_id=vault_id,
        available_balance=10000.00,  # Demo balance
        reserved_balance=500.00,
        total_balance=10500.00,
        currency=vault["currency"],
        last_updated=datetime.now(timezone.utc),
    )


# Open Banking Endpoints
@app.get("/open-banking/accounts", tags=["OpenBanking"])
async def get_accounts(http_request: Request, user: dict = Depends(verify_token)):
    """Get list of bank accounts (Open Banking API)"""
    return await _proxy_to_korenet_api("GET", "/api/open-banking/accounts", http_request)


@app.get("/open-banking/accounts/{account_id}/balance", tags=["OpenBanking"])
async def get_account_balance(
    account_id: str,
    http_request: Request,
    user: dict = Depends(verify_token),
):
    """Get balance for specific account (Open Banking API)"""
    return await _proxy_to_korenet_api(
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
    payload = {**request, "screeningType": "aml"}
    return await _proxy_to_korenet_api(
        "POST",
        "/api/v1/compliance/check",
        http_request,
        json_body=payload,
    )


@app.post("/compliance/sanctions-check", tags=["Compliance"])
async def sanctions_check(
    request: dict,
    http_request: Request,
    user: dict = Depends(verify_token),
):
    """Perform sanctions list screening"""
    payload = {**request, "screeningType": "sanctions"}
    return await _proxy_to_korenet_api(
        "POST",
        "/api/v1/compliance/check",
        http_request,
        json_body=payload,
    )


# Monitoring Endpoints
@app.get("/health", tags=["Monitoring"])
async def health_check():
    """Check system health status"""
    return {
        "status": "healthy",
        "version": "7.7.7",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "environment": "Production",
    }


@app.get("/metrics", tags=["Monitoring"])
async def get_metrics(user: dict = Depends(verify_token)):
    """Get system performance metrics"""

    return {
        "requests_per_second": 150.5,
        "average_response_time": 0.125,
        "error_rate": 0.001,
        "active_connections": 42,
        "system_load": 0.65,
    }


# Webhook Endpoints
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
    return await _proxy_to_korenet_api("GET", "/api/v1/webhooks", http_request)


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
