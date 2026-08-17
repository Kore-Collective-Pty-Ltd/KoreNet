import asyncio
import json
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .korenet_v13_global_bank_integration import KoreNetV13GlobalBankRegistry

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


@app.get("/")
async def root():
    return {"message": "KoreNet v13.0 API Integration Service"}


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "version": "13.0.0",
        "global_banks": len(bank_registry.banks),
        "settlement_authority": False,
    }


@app.get("/api/v13/banks")
async def get_global_banks():
    banks_data = []
    for swift_code, bank in bank_registry.banks.items():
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
        "total_banks": len(banks_data),
    }


@app.post("/api/v13/route-transaction")
async def route_transaction(transaction_data: dict):
    """Route and screen a transaction. This endpoint never settles funds."""
    result = await bank_registry.route_global_transaction(transaction_data)
    return result
