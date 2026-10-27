"""Authenticated, PNR-gated KoreOracle read client."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import os
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import httpx
from azure.identity import DefaultAzureCredential
from fastapi import HTTPException, Request

from korenet_infrastructure.api._sovereign_gate import pnr_preflight


def configured_networks() -> tuple[str, ...]:
    raw = os.getenv("BLOCKCHAIN_MONITOR_NETWORKS", "bitcoin,ethereum,tron")
    networks = tuple(dict.fromkeys(item.strip().lower() for item in raw.split(",") if item.strip()))
    if not networks:
        raise HTTPException(
            status_code=503,
            detail={"error": "blockchain_monitor_networks_not_configured"},
        )
    return networks


def _required(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise HTTPException(
            status_code=503,
            detail={"error": "koreoracle_configuration_missing", "setting": name},
        )
    return value


def _bearer_token(scope: str) -> str:
    token = DefaultAzureCredential().get_token(scope)
    if not token.token:
        raise RuntimeError("Workload Identity returned an empty KoreOracle token")
    return token.token


async def koreoracle_get(
    request: Request,
    path: str,
    correlation_id: str | None = None,
) -> Any:
    correlation_id = correlation_id or request.headers.get("x-correlation-id") or str(uuid4())
    await asyncio.to_thread(pnr_preflight, correlation_id, "BlockchainMonitor")
    endpoint = _required("KORE_ORACLE_ENDPOINT").rstrip("/")
    key = _required("KORE_LICK_HMAC_KEY").encode("utf-8")
    api_base = _required("KORENET_API_BASE_URL").rstrip("/")
    scope = os.getenv("KORENET_API_SCOPE", f"{api_base}/.default")
    try:
        bearer = await asyncio.to_thread(_bearer_token, scope)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "error": "koreoracle_identity_unavailable",
                "message": str(exc),
                "correlationId": correlation_id,
            },
        ) from exc

    timestamp = datetime.now(timezone.utc).isoformat()
    nonce = str(uuid4())
    canonical = f"{timestamp}\n{nonce}\n{correlation_id}\n{path}"
    signature = hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).hexdigest()
    headers = {
        "Authorization": f"Bearer {bearer}",
        "x-correlation-id": correlation_id,
        "X-Kore-LICK-Signature": signature,
        "X-Kore-LICK-Timestamp": timestamp,
        "X-Kore-LICK-Nonce": nonce,
        "Accept": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(f"{endpoint}{path}", headers=headers)
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "error": "koreoracle_unreachable",
                "message": str(exc),
                "correlationId": correlation_id,
            },
        ) from exc
    if response.status_code >= 400:
        raise HTTPException(
            status_code=response.status_code,
            detail={
                "error": "koreoracle_read_failed",
                "path": path,
                "upstreamStatus": response.status_code,
                "correlationId": correlation_id,
            },
        )
    try:
        return response.json()
    except ValueError:
        return {"status": response.text.strip(), "source": f"{endpoint}{path}"}