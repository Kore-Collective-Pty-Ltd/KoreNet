#!/usr/bin/env python3
import os
import logging
from fastapi import FastAPI
from uvicorn import run
from prometheus_client import make_asgi_app

log_level = os.getenv("LOG_LEVEL", "DEBUG").upper()
logging.basicConfig(level=getattr(logging, log_level, logging.DEBUG))
logger = logging.getLogger(__name__)

app = FastAPI(title="Monitoring Dashboard Service")

metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "monitoring",
        "version": "7777.7.7",
        "alert_admin": os.getenv("ALERT_ADMIN", "true"),
        "dashboard": os.getenv("DASHBOARD", "true"),
    }


@app.get("/")
async def root():
    return {"message": "Monitoring Dashboard Service", "version": "7777.7.7"}


if __name__ == "__main__":
    port = int(os.getenv("PORT", "3000"))
    logger.info(f"Starting Monitoring Dashboard Service on port {port}")
    run(app, host="0.0.0.0", port=port)
