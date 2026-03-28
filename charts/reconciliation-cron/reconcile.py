#!/usr/bin/env python3
import os
import logging
import time
from fastapi import FastAPI
from uvicorn import run
import threading

log_level = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=getattr(logging, log_level, logging.INFO))
logger = logging.getLogger(__name__)

app = FastAPI(title="Reconciliation Service")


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
        "version": "7777.7.7",
        "interval": os.getenv("INTERVAL", "5"),
        "max_retries": os.getenv("MAX_RETRIES", "3"),
    }


@app.get("/")
async def root():
    return {"message": "Reconciliation Service", "version": "7777.7.7"}


if __name__ == "__main__":
    port = int(os.getenv("PORT", "80"))
    logger.info(f"Starting Reconciliation Service on port {port}")
    run(app, host="0.0.0.0", port=port)
