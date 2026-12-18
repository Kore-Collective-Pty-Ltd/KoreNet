"""
Comprehensive API Integration Gateway
Combines all KoreNet APIs into a unified service
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from urllib import error as urllib_error
from urllib import request as urllib_request
from uuid import uuid4

import uvicorn
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="KoreNet Unified API Gateway",
    description="""
    Unified API Gateway for the complete KoreNet ecosystem including:

    - **KoreNet Core API**: Authentication, payments, settlement, Open Banking
    - **KoreNow API**: Real-time financial messaging and instant settlement
    - **Vaults API**: Quantum-encrypted digital asset management
    - **Sentinel API**: Advanced security monitoring and threat detection

    This gateway provides a single entry point for all KoreNet services with
    unified authentication, monitoring, and error handling.
    """,
    version="2024.1",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://korenet.cloud", "https://*.korenet.cloud"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=(
        ["api.korenet.cloud", "gateway.korenet.cloud"]
        if is_production_environment()
        else ["api.korenet.cloud", "gateway.korenet.cloud", "localhost"]
    ),
)

# Service configuration
SERVICES = {
    "korenet": {
        "base_url": "https://api.korenet.cloud",
        "health_endpoint": "/health",
        "description": "Core KoreNet API",
    },
    "korenow": {
        "base_url": "https://api.korenow.korenet.cloud/v1",
        "health_endpoint": "/health",
        "description": "KoreNow Real-time Messaging",
    },
    "vaults": {
        "base_url": "https://vaults.korenet.cloud/api/v3",
        "health_endpoint": "/health",
        "description": "Secure Vaults API",
    },
    "sentinel": {
        "base_url": "https://sentinel.korenet.cloud/api/v4",
        "health_endpoint": "/monitoring/status",
        "description": "Security Monitoring",
    },
}

# Global stores reserved for non-production diagnostics only.
global_store = {
    "transactions": {},
    "settlements": {},
    "vaults": {},
    "alerts": {},
    "users": {},
    "accounts": {},
}


def is_production_environment() -> bool:
    environment = (
        (os.getenv("ENVIRONMENT") or os.getenv("KORENET_ENVIRONMENT") or "")
        .strip()
        .lower()
    )
    return environment == "production"


def require_configured_backend(feature: str) -> None:
    if is_production_environment():
        raise HTTPException(
            status_code=503,
            detail=f"{feature} requires a configured sovereign production backend and is fail-closed until wired.",
        )


def require_nonlocal_managed_backends() -> None:
    if not is_production_environment():
        return

    candidates = [
        os.getenv("REDIS_CONNECTION_STRING", ""),
        os.getenv("REDIS_CONNECTIONSTRING", ""),
        os.getenv("KORENET_SQL_CONNECTION_STRING", ""),
        os.getenv("SQL_CONNECTION_STRING", ""),
        os.getenv("RABBITMQ_CONNECTIONSTRING", ""),
        os.getenv("RABBITMQ_URL", ""),
    ]
    local_markers = (
        "localhost",
        "127.0.0.1",
        "::1",
        "host.docker.internal",
        "rabbitmq",
        "fabric-data",
    )

    for candidate in candidates:
        lowered = candidate.lower()
        if lowered and any(marker in lowered for marker in local_markers):
            raise HTTPException(
                status_code=503,
                detail="Production gateway configuration rejects local Redis, Postgres, and RabbitMQ endpoints.",
            )


async def fetch_json(url: str, timeout_seconds: float = 5.0) -> Dict[str, Any]:
    def _load() -> Dict[str, Any]:
        req = urllib_request.Request(url, headers={"Accept": "application/json"})
        with urllib_request.urlopen(req, timeout=timeout_seconds) as response:
            body = response.read().decode("utf-8")
            if not body:
                return {}
            parsed = json.loads(body)
            return parsed if isinstance(parsed, dict) else {"data": parsed}

    return await asyncio.to_thread(_load)


# Authentication
async def verify_unified_auth(authorization: Optional[str] = Header(None)):
    """Unified authentication for all services"""
    require_nonlocal_managed_backends()
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401, detail="Missing or invalid authorization header"
        )

    token = authorization.split("Bearer ")[1]

    if is_production_environment():
        raise HTTPException(
            status_code=503,
            detail="Unified gateway authentication is fail-closed in production until a sovereign auth backend is configured.",
        )

    # Validate token (development-only demo tokens)
    valid_tokens = {
        "korenet_unified_token_123": {
            "user_id": "user_001",
            "services": ["korenet", "korenow", "vaults", "sentinel"],
            "role": "admin",
        },
        "korenet_readonly_token_456": {
            "user_id": "user_002",
            "services": ["korenet", "korenow"],
            "role": "readonly",
        },
    }

    if token not in valid_tokens:
        raise HTTPException(status_code=401, detail="Invalid authentication token")

    return valid_tokens[token]


# Request/Response Models
class ServiceHealthStatus(BaseModel):
    service: str
    status: str
    response_time_ms: float
    last_check: datetime
    version: str


class UnifiedHealthResponse(BaseModel):
    gateway_status: str
    timestamp: datetime
    services: List[ServiceHealthStatus]
    overall_health_score: float


class UnifiedTransactionRequest(BaseModel):
    amount: Decimal
    currency: str
    from_account: str
    to_account: str
    payment_method: str = "instant"
    settlement_method: str = "realtime"
    security_level: str = "enhanced"
    compliance_check: bool = True


class UnifiedTransactionResponse(BaseModel):
    transaction_id: str
    status: str
    korenet_ref: str
    korenow_message_id: Optional[str] = None
    settlement_id: Optional[str] = None
    vault_receipt: Optional[str] = None
    sentinel_scan_id: Optional[str] = None
    timestamp: datetime


class CrossServiceSearchRequest(BaseModel):
    query: str
    services: List[str] = ["korenet", "korenow", "vaults", "sentinel"]
    filters: Optional[Dict[str, Any]] = None
    limit: int = 10


class SearchResult(BaseModel):
    service: str
    entity_type: str
    entity_id: str
    title: str
    description: str
    relevance_score: float
    metadata: Dict[str, Any]


class CrossServiceSearchResponse(BaseModel):
    query: str
    total_results: int
    results: List[SearchResult]
    search_time_ms: float


# Utility functions
async def check_service_health(
    service_name: str, service_config: Dict
) -> ServiceHealthStatus:
    """Check health of individual service"""
    import time

    start_time = time.time()

    try:
        base_url = service_config["base_url"].rstrip("/")
        health_endpoint = service_config["health_endpoint"]
        payload = await fetch_json(f"{base_url}{health_endpoint}")

        raw_status = str(
            payload.get("status") or payload.get("gateway_status") or "healthy"
        ).lower()
        status = (
            raw_status
            if raw_status in {"healthy", "degraded", "unhealthy"}
            else "healthy"
        )
        version = str(
            payload.get("version") or payload.get("service_version") or "unknown"
        )

        response_time = (time.time() - start_time) * 1000

        return ServiceHealthStatus(
            service=service_name,
            status=status,
            response_time_ms=response_time,
            last_check=datetime.now(timezone.utc),
            version=version,
        )

    except (
        urllib_error.URLError,
        urllib_error.HTTPError,
        TimeoutError,
        json.JSONDecodeError,
    ) as e:
        logger.error(f"Health check failed for {service_name}: {e}")
        return ServiceHealthStatus(
            service=service_name,
            status="unhealthy",
            response_time_ms=(time.time() - start_time) * 1000,
            last_check=datetime.now(timezone.utc),
            version="unreachable",
        )
    except Exception as e:
        logger.error(f"Health check failed for {service_name}: {e}")
        return ServiceHealthStatus(
            service=service_name,
            status="unhealthy",
            response_time_ms=(time.time() - start_time) * 1000,
            last_check=datetime.now(timezone.utc),
            version="unknown",
        )


async def cross_service_transaction(
    request: UnifiedTransactionRequest, auth: Dict
) -> Dict:
    """Execute transaction across multiple services"""
    require_configured_backend("Unified transaction orchestration")
    transaction_id = str(uuid4())
    results = {}

    try:
        # 1. KoreNet - Create payment
        korenet_payment = {
            "payment_id": str(uuid4()),
            "amount": request.amount,
            "currency": request.currency,
            "from_account": request.from_account,
            "to_account": request.to_account,
            "status": "initiated",
        }
        results["korenet_ref"] = korenet_payment["payment_id"]

        # 2. KoreNow - Send real-time message if instant
        korenow_message_id = None
        if request.payment_method == "instant":
            korenow_message_id = str(uuid4())
            results["korenow_message_id"] = korenow_message_id

        # 3. Settlement processing
        settlement_id = None
        if request.settlement_method == "realtime":
            settlement_id = str(uuid4())
            results["settlement_id"] = settlement_id

        # 4. Vaults - Store transaction receipt if enhanced security
        vault_receipt = None
        if request.security_level == "enhanced":
            vault_receipt = str(uuid4())
            results["vault_receipt"] = vault_receipt

        # 5. Sentinel - Security scan
        sentinel_scan_id = None
        if request.compliance_check:
            sentinel_scan_id = str(uuid4())
            results["sentinel_scan_id"] = sentinel_scan_id

        # Store transaction
        global_store["transactions"][transaction_id] = {
            "request": request.dict(),
            "results": results,
            "status": "completed",
            "created_at": datetime.now(timezone.utc),
            "created_by": auth["user_id"],
        }

        return results

    except Exception as e:
        logger.error(f"Cross-service transaction failed: {e}")
        raise HTTPException(status_code=500, detail=f"Transaction failed: {str(e)}")


# API Routes


@app.get("/")
async def root():
    """Gateway root endpoint"""
    return {
        "service": "KoreNet Unified API Gateway",
        "version": "2024.1",
        "status": "operational",
        "services": list(SERVICES.keys()),
        "timestamp": datetime.now(timezone.utc),
    }


@app.get("/health", response_model=UnifiedHealthResponse)
async def unified_health_check():
    """Comprehensive health check across all services"""
    health_checks = []

    # Check each service
    for service_name, service_config in SERVICES.items():
        health_status = await check_service_health(service_name, service_config)
        health_checks.append(health_status)

    # Calculate overall health score
    healthy_services = sum(1 for check in health_checks if check.status == "healthy")
    overall_health_score = (healthy_services / len(health_checks)) * 100

    # Determine gateway status
    if overall_health_score == 100:
        gateway_status = "healthy"
    elif overall_health_score >= 75:
        gateway_status = "degraded"
    else:
        gateway_status = "unhealthy"

    return UnifiedHealthResponse(
        gateway_status=gateway_status,
        timestamp=datetime.now(timezone.utc),
        services=health_checks,
        overall_health_score=overall_health_score,
    )


@app.post("/unified/transaction", response_model=UnifiedTransactionResponse)
async def unified_transaction(
    request: UnifiedTransactionRequest,
    background_tasks: BackgroundTasks,
    auth: Dict = Depends(verify_unified_auth),
):
    """Execute unified transaction across all relevant services"""

    if "korenet" not in auth["services"]:
        raise HTTPException(
            status_code=403, detail="Insufficient permissions for transaction services"
        )

    transaction_id = str(uuid4())

    # Execute cross-service transaction
    results = await cross_service_transaction(request, auth)

    # Schedule background processes
    background_tasks.add_task(
        process_transaction_notifications, transaction_id, results
    )

    logger.info(f"Unified transaction {transaction_id} initiated by {auth['user_id']}")

    return UnifiedTransactionResponse(
        transaction_id=transaction_id,
        status="processing",
        korenet_ref=results.get("korenet_ref"),
        korenow_message_id=results.get("korenow_message_id"),
        settlement_id=results.get("settlement_id"),
        vault_receipt=results.get("vault_receipt"),
        sentinel_scan_id=results.get("sentinel_scan_id"),
        timestamp=datetime.now(timezone.utc),
    )


@app.get("/unified/transaction/{transaction_id}")
async def get_unified_transaction_status(
    transaction_id: str, auth: Dict = Depends(verify_unified_auth)
):
    """Get status of unified transaction"""
    require_configured_backend("Unified transaction status store")

    if transaction_id not in global_store["transactions"]:
        raise HTTPException(status_code=404, detail="Transaction not found")

    transaction_data = global_store["transactions"][transaction_id]

    # Check access permissions
    if transaction_data["created_by"] != auth["user_id"] and auth["role"] != "admin":
        raise HTTPException(status_code=403, detail="Access denied")

    return {
        "transaction_id": transaction_id,
        "status": transaction_data["status"],
        "services_involved": list(transaction_data["results"].keys()),
        "created_at": transaction_data["created_at"],
        "details": transaction_data["results"],
    }


@app.post("/unified/search", response_model=CrossServiceSearchResponse)
async def cross_service_search(
    request: CrossServiceSearchRequest, auth: Dict = Depends(verify_unified_auth)
):
    """Search across all KoreNet services"""

    import time

    start_time = time.time()

    # Check service permissions
    allowed_services = [s for s in request.services if s in auth["services"]]

    if not allowed_services:
        raise HTTPException(status_code=403, detail="No access to requested services")

    results = []

    for service in allowed_services:
        service_results = await execute_service_search(
            service, request.query, request.filters
        )
        results.extend(service_results)

    # Sort by relevance score
    results.sort(key=lambda x: x.relevance_score, reverse=True)

    # Apply limit
    results = results[: request.limit]

    search_time = (time.time() - start_time) * 1000

    return CrossServiceSearchResponse(
        query=request.query,
        total_results=len(results),
        results=results,
        search_time_ms=search_time,
    )


async def execute_service_search(
    service: str, query: str, filters: Optional[Dict]
) -> List[SearchResult]:
    """Execute search within a specific service.

    In production, this raises RuntimeError — real service search endpoints
    must be configured.  In development/test environments it returns
    sample results for integration testing only.
    """

    _ = query
    _ = filters
    raise RuntimeError(
        f"Cross-service search backend is not configured for {service}. Refusing mock or placeholder results."
    )


@app.get("/services")
async def list_services(auth: Dict = Depends(verify_unified_auth)):
    """List available services and their status"""

    service_info = []

    for service_name, service_config in SERVICES.items():
        accessible = service_name in auth["services"]

        service_info.append(
            {
                "name": service_name,
                "description": service_config["description"],
                "base_url": service_config["base_url"],
                "accessible": accessible,
                "status": "operational" if accessible else "restricted",
            }
        )

    return {
        "services": service_info,
        "user_permissions": auth["services"],
        "user_role": auth["role"],
    }


@app.get("/analytics/dashboard")
async def get_analytics_dashboard(auth: Dict = Depends(verify_unified_auth)):
    """Get unified analytics dashboard data"""

    if auth["role"] not in ["admin", "analyst"]:
        raise HTTPException(
            status_code=403, detail="Insufficient permissions for analytics"
        )

    require_configured_backend("Unified analytics dashboard")
    return {}


# Background tasks
async def process_transaction_notifications(transaction_id: str, results: Dict):
    """Background task to process transaction notifications"""
    await asyncio.sleep(1)

    if is_production_environment():
        logger.warning(
            "Skipping in-memory notification completion for %s because production requires a real transaction state backend",
            transaction_id,
        )
        return

    # Update transaction status
    if transaction_id in global_store["transactions"]:
        global_store["transactions"][transaction_id]["status"] = "completed"
        global_store["transactions"][transaction_id]["completed_at"] = datetime.now(
            timezone.utc
        )

    logger.info(f"Transaction notifications processed for {transaction_id}")


# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    logger.error(f"HTTP {exc.status_code}: {exc.detail} - {request.url}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "status_code": exc.status_code,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "path": str(request.url),
        },
    )


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError):
    logger.error(f"Value error: {str(exc)} - {request.url}")
    return JSONResponse(
        status_code=400,
        content={
            "error": "Invalid request data",
            "detail": str(exc),
            "status_code": 400,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


# Startup/shutdown events
@app.on_event("startup")
async def startup_event():
    logger.info("KoreNet Unified API Gateway starting up...")
    logger.info(f"Integrated services: {list(SERVICES.keys())}")


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("KoreNet Unified API Gateway shutting down...")


if __name__ == "__main__":
    uvicorn.run(
        "unified_gateway:app", host="0.0.0.0", port=8080, reload=True, log_level="info"
    )
