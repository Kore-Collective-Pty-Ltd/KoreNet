#!/usr/bin/env python3
import os
import logging
from fastapi import FastAPI
from uvicorn import run

log_level = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=getattr(logging, log_level, logging.INFO))
logger = logging.getLogger(__name__)

app = FastAPI(title="KoreChain Listener Service")


@app.get("/health")
@app.get("/healthz")
async def health_check():
    networks = os.getenv("NETWORKS", "ethereum,tron,bsc,solana")
    tokens = os.getenv("TOKENS", "USDT,ETH,SOUL,WOK")
    return {
        "status": "healthy",
        "service": "korechain-listener",
        "version": "7.7.7",
        "networks": networks,
        "tokens": tokens,
    }


@app.get("/")
async def root():
    return {"message": "KoreChain Listener Service", "version": "7.7.7"}


if __name__ == "__main__":
    port = int(os.getenv("PORT", "80"))
    logger.info(f"Starting KoreChain Listener Service on port {port}")
    run(app, host="0.0.0.0", port=port)
