"""KoreNet bank edge-gateway.

Replaces the nginx placeholder pods under ``edge-*``. Two jobs:

1. Corridor proxy — pass authorised traffic to the regional upstream with the
   same headers the nginx stub set (X-KoreNet-Edge-Node / -Region /
   -Corridor-BIC / -Bank-Slug), TLS verified.
2. Inbound evidence collection — when bank-issued ``<BANK_KEY>_SFTP_*``
   configuration is present, poll the bank's inbound directory on a pinned-host-key
   SFTP session and POST each captured file to the inward-confirmation-ingestor
   under the webhook HMAC contract.

Doctrine (mirrors fnb-edge): the edge is a conduit, never a simulator.
- No bank file, confirmation, or status is ever fabricated.
- Missing configuration reports ``degraded`` on /readyz — the pod serves as a
  corridor proxy regardless, but /api/v1/edge/status names the gap.
- Collection failures raise structured errors and keep the last-known state;
  they do not mint "connected" flags.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Set

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from edge_gateway import __version__  # noqa: E402
from edge_gateway.collect import collect_once  # noqa: E402
from edge_gateway.config import EdgeConfig, load_config  # noqa: E402
from edge_gateway.ingestor import post_to_ingestor  # noqa: E402
from edge_gateway.pairing import PairingGuard  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format='{"ts":"%(asctime)s","level":"%(levelname)s","logger":"%(name)s","msg":%(message)s}',
)
logger = logging.getLogger("edge-gateway")

SERVICE = "edge-gateway"
_config: Optional[EdgeConfig] = None
_pairing_guard: Optional[PairingGuard] = None


def _cfg() -> EdgeConfig:
    global _config
    if _config is None:
        _config = load_config()
    return _config


def _guard() -> PairingGuard:
    global _pairing_guard
    if _pairing_guard is None:
        _pairing_guard = PairingGuard.from_environment()
        if _pairing_guard.state == "invalid":
            _log("ERROR", "pairing manifest invalid", **_pairing_guard.describe())
    return _pairing_guard


def _log(severity: str, message: str, **data: Any) -> None:
    record = json.dumps(
        {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "service": SERVICE,
            "severity": severity,
            "message": message,
            "data": data or {},
        }
    )
    (sys.stdout if severity in ("INFO", "DEBUG") else sys.stderr).write(
        record + "\n"
    )


# ---------------------------------------------------------------------------
# Collector loop state — surfaced truthfully by /status and /readyz.
# ---------------------------------------------------------------------------

class _CollectorState:
    def __init__(self) -> None:
        self.last_run: Optional[str] = None
        self.last_ok: Optional[bool] = None
        self.last_error: Optional[str] = None
        self.files_posted: int = 0
        self.files_duplicate: int = 0
        self.files_unclassified: int = 0
        self.seen_hashes: Set[str] = set()
        self.cycles: int = 0


_state = _CollectorState()


async def _collector_loop(cfg: EdgeConfig) -> None:
    secret = os.environ.get("ICI_WEBHOOK_SECRET", "")
    while True:
        _state.cycles += 1
        try:
            outcome = await asyncio.to_thread(collect_once, cfg)
            files = list(outcome.statements) + list(outcome.statuses)
            for f in files:
                if f.sha256 in _state.seen_hashes:
                    continue
                try:
                    result = post_to_ingestor(
                        cfg.ingestor_url, secret, f
                    )
                    _state.seen_hashes.add(f.sha256)
                    if result["httpStatus"] in (200, 201):
                        if result.get("isNew") is False:
                            _state.files_duplicate += 1
                        else:
                            _state.files_posted += 1
                except ValueError:
                    _state.seen_hashes.add(f.sha256)
                    _state.files_unclassified += 1
                except Exception as exc:
                    _state.last_error = f"forward {f.name}: {exc}"
                    _log("ERROR", "ingestor forward failed", file=f.name, error=str(exc))
            _state.last_run = datetime.now(timezone.utc).isoformat()
            _state.last_ok = True
            _state.last_error = None
            _log(
                "INFO",
                "collection cycle complete",
                bank=cfg.bank_key,
                files=len(files),
            )
        except Exception as exc:
            _state.last_run = datetime.now(timezone.utc).isoformat()
            _state.last_ok = False
            _state.last_error = f"{type(exc).__name__}: {exc}"
            _log(
                "ERROR",
                "collection cycle failed",
                bank=cfg.bank_key,
                error=str(exc),
            )
        await asyncio.sleep(cfg.poll_seconds)


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title="KoreNet Edge Gateway", version=__version__)


@app.on_event("startup")
async def _startup() -> None:
    cfg = _cfg()
    _log(
        "INFO",
        "edge gateway starting",
        edgeId=cfg.edge_node_id,
        bank=cfg.bank_key,
        collectionEnabled=cfg.collection_enabled,
    )
    if cfg.collection_enabled and cfg.collection_configured:
        asyncio.create_task(_collector_loop(cfg))


@app.get("/health")
def health() -> Dict[str, Any]:
    """Liveness — identity only, same shape the nginx stub returned."""
    cfg = _cfg()
    return {
        "edgeId": cfg.edge_node_id,
        "region": cfg.region,
        "bank": cfg.bank_name or cfg.bank_slug,
        "bic": cfg.bank_bic,
        "bankSlug": cfg.bank_slug,
        "role": "corridor-ingress",
        "upstream": cfg.upstream_url.replace("https://", ""),
        "service": SERVICE,
        "version": __version__,
    }


@app.get("/readyz")
@app.get("/ready")
async def readyz() -> JSONResponse:
    """Readiness — 200 when the proxy path works; degraded flags the gap.

    Per owner directive 2026-09-30 (fnb-edge): a missing bank credential is a
    degraded function, not an unready module. The pod stays in service; the
    gap is reported, not hidden.
    """
    cfg = _cfg()
    upstream_ok = False
    if cfg.upstream_url:
        try:
            async with httpx.AsyncClient(
                verify=(
                    cfg.upstream_ca_bundle
                    if cfg.upstream_ca_bundle
                    else cfg.proxy_verify_tls
                ),
                timeout=cfg.proxy_timeout_seconds,
            ) as client:
                r = await client.get(f"{cfg.upstream_url}/health")
                upstream_ok = r.status_code == 200
        except Exception as exc:
            _log("WARN", "upstream health check failed", error=str(exc))
    gaps = cfg.unmet_requirements()
    degraded = bool(gaps) or (
        cfg.collection_enabled and _state.last_ok is False
    )
    # nginx semantics preserved: an unreachable upstream is NotReady (503);
    # a missing bank credential is degraded-but-serving (200).
    if cfg.upstream_url and not upstream_ok:
        return JSONResponse(
            status_code=503,
            content={"status": "not-ready", "upstreamReachable": False},
        )
    return JSONResponse(
        status_code=200,
        content={
            "status": "ready" if upstream_ok and not degraded else "degraded",
            "upstreamReachable": upstream_ok,
            "collectionEnabled": cfg.collection_enabled,
            "collectionConfigured": cfg.collection_configured,
            "unmetRequirements": gaps,
            "lastCollectionOk": _state.last_ok,
            "lastCollectionError": _state.last_error,
        },
    )


@app.get("/api/v1/edge/status")
def status() -> Dict[str, Any]:
    """Truthful operational view — redacted config, real collection counters."""
    cfg = _cfg()
    return {
        "service": SERVICE,
        "version": __version__,
        "edgeId": cfg.edge_node_id,
        "bank": {
            "slug": cfg.bank_slug,
            "key": cfg.bank_key,
            "name": cfg.bank_name,
            "bic": cfg.bank_bic,
        },
        "collection": {
            "enabled": cfg.collection_enabled,
            "configured": cfg.collection_configured,
            "sftp": cfg.sftp.redacted() if cfg.collection_enabled else None,
            "missingFields": cfg.sftp.missing_fields()
            if cfg.collection_enabled
            else [],
            "cycles": _state.cycles,
            "lastRun": _state.last_run,
            "lastOk": _state.last_ok,
            "lastError": _state.last_error,
            "filesPosted": _state.files_posted,
            "filesDuplicate": _state.files_duplicate,
            "filesUnclassified": _state.files_unclassified,
        },
        "pairing": _guard().describe(),
    }


@app.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"],
)
async def proxy(path: str, request: Request) -> Response:
    """Corridor proxy to the regional upstream — replaces the nginx catchall."""
    cfg = _cfg()
    # Treasury-class traffic is only proxied under an active trusted pairing
    # carrying the treasury communication scope (§21/§27). Ops traffic keeps
    # the corridor-proxy role regardless — it carries no delegated claims.
    decision = _guard().check(
        cfg.edge_node_id,
        claimed_pairing_id=request.headers.get("X-KoreNet-Pairing-Id"),
        message_class=request.headers.get("X-KoreNet-Message-Class"),
    )
    if not decision.allowed:
        return JSONResponse(
            status_code=403,
            content={
                "error": "PAIRING_DENIED",
                "reason": decision.reason,
                "edgeId": cfg.edge_node_id,
            },
        )
    if not cfg.upstream_url:
        return JSONResponse(
            status_code=503,
            content={
                "error": "EDGE_UPSTREAM_NOT_CONFIGURED",
                "edgeId": cfg.edge_node_id,
            },
        )
    body = await request.body()
    headers = {
        k: v
        for k, v in request.headers.items()
        if k.lower() not in ("host", "content-length", "connection")
    }
    headers.update(
        {
            "Host": cfg.upstream_url.split("://", 1)[-1],
            "X-KoreNet-Edge-Node": cfg.edge_node_id,
            "X-KoreNet-Edge-Region": cfg.region,
            "X-KoreNet-Corridor-BIC": cfg.bank_bic,
            "X-KoreNet-Bank-Slug": cfg.bank_slug,
        }
    )
    try:
        async with httpx.AsyncClient(
            verify=(
                cfg.upstream_ca_bundle
                if cfg.upstream_ca_bundle
                else cfg.proxy_verify_tls
            ),
            timeout=cfg.proxy_timeout_seconds,
            follow_redirects=False,
        ) as client:
            resp = await client.request(
                request.method,
                f"{cfg.upstream_url}/{path}",
                params=request.query_params,
                content=body or None,
                headers=headers,
            )
    except Exception as exc:
        _log("ERROR", "upstream proxy failure", path=path, error=str(exc))
        return JSONResponse(
            status_code=502,
            content={
                "error": "EDGE_UPSTREAM_FAILURE",
                "edgeId": cfg.edge_node_id,
                "correlationId": str(uuid.uuid4()),
            },
        )
    return Response(
        content=resp.content,
        status_code=resp.status_code,
        headers={
            k: v
            for k, v in resp.headers.items()
            if k.lower() not in ("content-length", "transfer-encoding", "connection")
        },
    )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)
