#!/usr/bin/env python3
import os
import logging
from fastapi import FastAPI
from uvicorn import run

log_level = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=getattr(logging, log_level, logging.INFO))
logger = logging.getLogger(__name__)

app = FastAPI(title="KoreChain API Service")


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "korechain-api",
        "version": "7.7.7",
        "realtime": os.getenv("REALTIME", "true"),
    }


@app.get("/")
async def root():
    return {"message": "KoreChain API Service", "version": "7.7.7"}


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    logger.info(f"Starting KoreChain API Service on port {port}")
    run(app, host="0.0.0.0", port=port)
