#!/usr/bin/env python3
import logging
import os

from fastapi import FastAPI
from security import FleetSecurity, install_fleet_security
from uvicorn import run

log_level = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=getattr(logging, log_level, logging.INFO))
logger = logging.getLogger(__name__)

app = FastAPI(title="KoreVault Ledger Service")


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


install_fleet_security(app, FleetSecurity("korevault-ledger", "KOREVAULT_LEDGER"))


@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "korevault-ledger", "version": "7.7.7"}


@app.get("/")
async def root():
    return {"message": "KoreVault Ledger Service", "version": "7.7.7"}


if __name__ == "__main__":
    port = int(os.getenv("PORT", "80"))
    logger.info(f"Starting KoreVault Ledger Service on port {port}")
    run(app, host="0.0.0.0", port=port)
