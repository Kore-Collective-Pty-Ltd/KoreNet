#!/usr/bin/env python3
import logging
import os
import threading
import time

from fastapi import FastAPI
from security import FleetSecurity, install_fleet_security
from uvicorn import run

log_level = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=getattr(logging, log_level, logging.INFO))
logger = logging.getLogger(__name__)

app = FastAPI(title="Reconciliation Service")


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


install_fleet_security(app, FleetSecurity("reconciliation-cron", "RECONCILIATION_CRON"))


def reconciliation_worker():
    """Background worker for reconciliation"""
    interval = int(os.getenv("INTERVAL", "5"))
    max_retries = int(os.getenv("MAX_RETRIES", "3"))

    while True:
        logger.info(
            f"Running reconciliation cycle (interval: {interval}min, max_retries: {max_retries})"
        )
        time.sleep(interval * 60)


@app.on_event("startup")
async def startup_event():
    """Start reconciliation worker on startup"""
    worker = threading.Thread(target=reconciliation_worker, daemon=True)
    worker.start()
    logger.info("Reconciliation worker started")


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "reconciliation-cron",
        "version": "7.7.7",
        "interval": os.getenv("INTERVAL", "5"),
        "max_retries": os.getenv("MAX_RETRIES", "3"),
    }


@app.get("/")
async def root():
    return {"message": "Reconciliation Service", "version": "7.7.7"}


if __name__ == "__main__":
    port = int(os.getenv("PORT", "80"))
    logger.info(f"Starting Reconciliation Service on port {port}")
    run(app, host="0.0.0.0", port=port)
