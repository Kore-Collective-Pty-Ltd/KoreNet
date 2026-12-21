"""KoreChain anchoring client - HTTP anchor with deterministic local fallback."""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from korenet_infrastructure.uetr import canonical_uetr

logger = logging.getLogger("KoreNet.KoreChainAnchorClient")

_DEFAULT_ENDPOINTS = (
    "https://api.korenet.cloud/api/korechain/v1/anchor",
    "http://korechain-api.korenet.svc:80/api/korechain/v1/anchor",
    "http://localhost:8000/api/korechain/v1/anchor",
)

_ESCROW_VAULT = os.environ.get(
    "KORECHAIN_ESCROW_VAULT",
    "0x655354c01E6e1BC2EC2fdD8930d23611a57F2d85",
)
_LOCK_MINT_BRIDGE = os.environ.get(
    "KORECHAIN_LOCK_MINT_BRIDGE",
    "0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _local_anchor(payload: Dict[str, Any]) -> Dict[str, Any]:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode()).hexdigest()
    return {
        "anchorHash": f"0x{digest}",
        "txId": f"LOCAL-{digest[:32].upper()}",
        "network": "korechain-local-fallback",
        "mode": "LOCAL_HASH",
        "timestamp": _utc_now(),
    }


def _http_post(url: str, body: Dict[str, Any], timeout: float = 8.0) -> Optional[Dict[str, Any]]:
    try:
        import httpx

        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, json=body)
            if resp.status_code >= 400:
                logger.debug("KoreChain anchor HTTP %s from %s", resp.status_code, url)
                return None
            data = resp.json()
            data["mode"] = "KORECHAIN_HTTP"
            data.setdefault("network", "korechain-mainnet")
            return data
    except ImportError:
        pass
    except Exception as exc:
        logger.debug("KoreChain anchor httpx failed for %s: %s", url, exc)

    try:
        import urllib.error
        import urllib.request

        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode())
            data["mode"] = "KORECHAIN_HTTP"
            data.setdefault("network", "korechain-mainnet")
            return data
    except Exception as exc:
        logger.debug("KoreChain anchor urllib failed for %s: %s", url, exc)
        return None


def anchor_payload(
    *,
    kore_id: str = "",
    uetr: str = "",
    pid: str = "",
    artifacts: Optional[Dict[str, Any]] = None,
    vault_id: str = "",
    operation: str = "",
) -> Dict[str, Any]:
    """Submit anchor to KoreChain API; fall back to local hash when unreachable."""
    body: Dict[str, Any] = {
        "koreId": kore_id or f"KORE-{uuid.uuid4().hex[:12].upper()}",
        "uetr": canonical_uetr(uetr),
        "pid": pid or vault_id or operation,
        "artifacts": artifacts or {},
    }
    if vault_id:
        body["artifacts"]["vaultId"] = vault_id
    if operation:
        body["artifacts"]["operation"] = operation

    endpoints = [os.environ.get("KORECHAIN_ENDPOINT", "").rstrip("/")]
    if endpoints[0]:
        endpoints[0] = f"{endpoints[0]}/api/korechain/v1/anchor"
    endpoints.extend(_DEFAULT_ENDPOINTS)

    for url in endpoints:
        if not url:
            continue
        result = _http_post(url, body)
        if result:
            result.setdefault("koreId", body["koreId"])
            result.setdefault("uetr", body["uetr"])
            return result

    fallback = _local_anchor(body)
    fallback["koreId"] = body["koreId"]
    fallback["uetr"] = body["uetr"]
    return fallback


def anchor_operation(
    *,
    vault_id: str,
    kore_id: str,
    uetr: str = "",
    operation: str = "",
    amount: float = 0.0,
    currency: str = "",
    extra: Optional[Dict[str, Any]] = None,
) -> str:
    """Return anchor reference string for vault operation audit trails."""
    artifacts: Dict[str, Any] = {
        "amount": amount,
        "currency": currency,
        "escrowVault": _ESCROW_VAULT,
        "lockMintBridge": _LOCK_MINT_BRIDGE,
    }
    if extra:
        artifacts.update(extra)

    result = anchor_payload(
        kore_id=kore_id,
        uetr=uetr,
        vault_id=vault_id,
        operation=operation,
        artifacts=artifacts,
    )
    tx_id = str(result.get("txId") or result.get("anchorHash") or "")
    if result.get("mode") == "LOCAL_HASH":
        return tx_id[:16] if len(tx_id) > 16 else tx_id
    return tx_id


def bridge_contracts() -> Dict[str, str]:
    """Expose KoreChain bridge contract addresses for vault cross-integration."""
    return {
        "escrowVault": _ESCROW_VAULT,
        "lockMintBridge": _LOCK_MINT_BRIDGE,
        "chainId": os.environ.get("KORECHAIN_CHAIN_ID", "7777"),
        "rpcUrl": os.environ.get(
            "KORECHAIN_RPC_URL",
            os.environ.get("KORECHAIN_NODE_URL", "https://rpc.korenet.cloud"),
        ),
    }
