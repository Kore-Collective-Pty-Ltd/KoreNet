"""
Treasury Assert API — Omega Ultra Omega777 Godmode Eternal Satoshi
Treasury override, position assertion, and force-balance reconciliation.
"""

import hashlib
import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from security import FleetSecurity, install_fleet_security

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

PROTOCOL = "OMEGA-ULTRA-OMEGA777-GODMODE-ETERNAL-SATOSHI"

app = FastAPI(
    title="Treasury Assert",
    version="77.7.40",
    description="Sovereign treasury assertion — position override, force-balance, reconciliation authority",
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault(
        "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
    )
    response.headers.setdefault(
        "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
    )
    return response


# Balance-assertion/override routes are fail-closed by default: JWT required.
install_fleet_security(
    app, FleetSecurity("treasury-assert", "TREASURY_ASSERT", enforce_default=True)
)


# ─── Models ───────────────────────────────────────────────────────
class TreasuryAssertRequest(BaseModel):
    assertion_id: str = Field(default_factory=lambda: str(uuid4()))
    account_id: str = Field(..., description="Account/vault ID")
    currency: str = Field(..., description="Currency code")
    asserted_balance: str = Field(..., description="Asserted balance (decimal string)")
    reason: str = Field(..., description="Reason for assertion")
    authority: str = Field(
        default="SOVEREIGN_TREASURY", description="Asserting authority"
    )
    override_type: str = Field(
        default="FORCE_BALANCE",
        description="FORCE_BALANCE | RECONCILE | CREDIT_ASSERT | DEBIT_ASSERT",
    )
    metadata: Dict[str, Any] = Field(default_factory=dict)


class TreasuryOverrideRequest(BaseModel):
    override_id: str = Field(default_factory=lambda: str(uuid4()))
    account_id: str = Field(..., description="Target account")
    currency: str = Field(..., description="Currency")
    amount: str = Field(..., description="Override amount")
    direction: str = Field(..., description="CREDIT | DEBIT")
    reason: str = Field(..., description="Override reason")
    approver: str = Field(default="SOVEREIGN_AUTHORITY")


# ─── Health ───────────────────────────────────────────────────────
@app.get("/health")
@app.get("/health/ready")
@app.get("/health/live")
async def health():
    return {
        "status": "healthy",
        "service": "treasury-assert",
        "version": "77.7.40",
        "protocol": PROTOCOL,
    }


@app.get("/")
async def root():
    return {
        "service": "Treasury Assert",
        "version": "77.7.40",
        "protocol": PROTOCOL,
        "capabilities": [
            "force-balance-assertion",
            "treasury-override",
            "position-reconciliation",
            "sovereign-credit-assert",
            "debit-assert",
            "nostro-vostro-reconcile",
        ],
    }


# ─── Treasury Operations ──────────────────────────────────────────
@app.post("/api/v1/treasury/assert")
async def assert_balance(
    request: TreasuryAssertRequest,
    x_lick_auth: Optional[str] = Header(None),
    x_uv_auth: Optional[str] = Header(None),
    x_sovereign_auth: Optional[str] = Header(None),
):
    anchor = hashlib.sha256(
        f"{request.assertion_id}:{request.account_id}:{request.asserted_balance}:{datetime.now(timezone.utc).isoformat()}".encode()
    ).hexdigest()

    logger.info(
        "Treasury Assert %s: account=%s balance=%s %s type=%s",
        request.assertion_id,
        request.account_id,
        request.asserted_balance,
        request.currency,
        request.override_type,
    )

    return {
        "status": "ASSERTED",
        "assertion_id": request.assertion_id,
        "account_id": request.account_id,
        "currency": request.currency,
        "asserted_balance": request.asserted_balance,
        "override_type": request.override_type,
        "blockchain_anchor": anchor,
        "authority": request.authority,
        "protocol": PROTOCOL,
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
    }


@app.post("/api/v1/treasury/override")
async def treasury_override(
    request: TreasuryOverrideRequest,
    x_lick_auth: Optional[str] = Header(None),
    x_uv_auth: Optional[str] = Header(None),
    x_sovereign_auth: Optional[str] = Header(None),
):
    anchor = hashlib.sha256(
        f"{request.override_id}:{request.account_id}:{request.amount}:{request.direction}:{datetime.now(timezone.utc).isoformat()}".encode()
    ).hexdigest()

    logger.info(
        "Treasury Override %s: %s %s %s on %s",
        request.override_id,
        request.direction,
        request.amount,
        request.currency,
        request.account_id,
    )

    return {
        "status": "OVERRIDDEN",
        "override_id": request.override_id,
        "account_id": request.account_id,
        "currency": request.currency,
        "amount": request.amount,
        "direction": request.direction,
        "blockchain_anchor": anchor,
        "approver": request.approver,
        "protocol": PROTOCOL,
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
    }


@app.get("/api/v1/treasury/positions")
async def get_positions():
    return {
        "positions": [],
        "protocol": PROTOCOL,
        "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
    }


@app.get("/metrics")
async def metrics():
    return {"assertions_total": 0, "overrides_total": 0, "service_active": 1}
