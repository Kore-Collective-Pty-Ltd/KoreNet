import asyncio
import json
import os
from decimal import Decimal
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from .korenet_v13_global_bank_integration import (
    KoreNetV13GlobalBankRegistry,
    V13Settings,
)

app = FastAPI(title="KoreNet v13.0 API", description="Global Bank Integration API")

# Starlette reflects the caller's Origin when allow_origins is "*" AND credentials are
# allowed, which lets any site issue credentialed cross-origin calls. Credentials are
# therefore only enabled against an explicit origin list.
_cors_origins = [
    origin.strip()
    for origin in os.environ.get("KORENET_V13_CORS_ORIGINS", "").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins or ["*"],
    allow_credentials=bool(_cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)

bank_registry = KoreNetV13GlobalBankRegistry()


class RouteTransactionRequest(BaseModel):
    sender_swift: str = Field(..., min_length=8, max_length=11)
    receiver_swift: str = Field(..., min_length=8, max_length=11)
    amount: Decimal = Field(..., gt=0, max_digits=28, decimal_places=8)
    currency: str = Field(..., min_length=3, max_length=3)
    transaction_type: str = Field(default="cross_border_payment", max_length=80)
    initiated_by: str = Field(..., min_length=2, max_length=160)
    idempotency_key: str = Field(..., min_length=8, max_length=200)
    correlation_id: Optional[str] = Field(default=None, max_length=200)

    @field_validator("sender_swift", "receiver_swift")
    @classmethod
    def validate_swift(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not normalized.isalnum() or len(normalized) not in {8, 11}:
            raise ValueError("SWIFT/BIC must be 8 or 11 alphanumeric characters")
        return normalized

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not normalized.isalpha():
            raise ValueError("currency must be a three-letter ISO code")
        return normalized


def _capability_status() -> dict:
    settings = bank_registry.settings
    capabilities = {
        "bank_registry": bool(bank_registry.banks),
        "routing": bool(settings.routing_endpoint),
        "sanctions": bool(settings.sanctions_endpoint),
        "regulatory": bool(settings.regulatory_endpoint),
        "connector_catalog": bool(settings.connector_catalog_endpoint),
        "bpm": bool(
            settings.workflow_endpoint and settings.workflow_definition_id
        ),
    }
    return {
        "ready": all(capabilities.values()),
        "capabilities": capabilities,
        "missing": [name for name, ready in capabilities.items() if not ready],
    }


@app.get("/")
async def root():
    return {"message": "KoreNet v13.0 API Integration Service"}


@app.get("/health")
async def health():
    capability = _capability_status()
    return {
        "status": "healthy" if capability["ready"] else "degraded",
        "version": "13.0.0",
        "global_banks": len(bank_registry.banks),
        "settlement_authority": False,
        **capability,
    }


@app.get("/readyz")
async def readyz():
    capability = _capability_status()
    body = {
        "status": "ready" if capability["ready"] else "not-ready",
        "version": "13.0.0",
        "banks": len(bank_registry.banks),
        "settlement_authority": False,
        **capability,
    }
    return JSONResponse(body, status_code=200 if capability["ready"] else 503)


@app.get("/api/v13/capabilities")
async def capabilities():
    return {**_capability_status(), "settlement_authority": False}


@app.get("/api/v13/connectors")
async def connectors(x_correlation_id: Optional[str] = Header(default=None)):
    result = await bank_registry.connectors.list_connectors(
        x_correlation_id or "v13-connector-catalog"
    )
    return JSONResponse(result, status_code=200 if result.get("performed") else 503)


@app.get("/api/v13/banks")
async def get_global_banks(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    country: Optional[str] = Query(default=None, min_length=2, max_length=2),
    region: Optional[str] = Query(default=None, max_length=80),
):
    banks = list(bank_registry.banks.values())
    if country:
        banks = [bank for bank in banks if bank.country == country.upper()]
    if region:
        banks = [bank for bank in banks if bank.region == region.upper()]
    page = banks[offset : offset + limit]
    banks_data = []
    for bank in page:
        banks_data.append(
            {
                "name": bank.name,
                "swift_code": bank.swift_code,
                "country": bank.country,
                "region": bank.region,
                "kore_vault_id": bank.kore_vault_id,
                "quantum_enabled": bank.quantum_enabled,
            }
        )

    return {
        "banks": banks_data,
        "total_banks": len(banks),
        "offset": offset,
        "limit": limit,
    }


@app.get("/api/v13/banks/{swift_code}")
async def get_bank(swift_code: str):
    bank = bank_registry.banks.get(swift_code.upper())
    if bank is None:
        raise HTTPException(status_code=404, detail="bank not found")
    return {
        "name": bank.name,
        "swift_code": bank.swift_code,
        "country": bank.country,
        "region": bank.region,
        "currency": bank.currency,
        "registry_source": bank.registry_source,
    }


@app.post("/api/v13/route-transaction")
async def route_transaction(
    request: RouteTransactionRequest,
    x_correlation_id: Optional[str] = Header(default=None),
    x_idempotency_key: Optional[str] = Header(default=None),
):
    """Route, screen, and start a BPM workflow. Never settles funds directly."""
    payload = request.model_dump(mode="json")
    payload["correlation_id"] = x_correlation_id or request.correlation_id
    payload["idempotency_key"] = x_idempotency_key or request.idempotency_key
    result = await bank_registry.route_global_transaction(payload)
    if result.get("status") == "REJECTED":
        return JSONResponse(result, status_code=422)
    if result.get("status") == "BLOCKED":
        return JSONResponse(result, status_code=503)
    return JSONResponse(result, status_code=202)
