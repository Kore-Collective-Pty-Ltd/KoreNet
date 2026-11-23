"""FastAPI app exposing the federation signer.

Endpoints:
  GET  /health  -> liveness
  GET  /ready   -> readiness (keys loaded / nodes configured)
  POST /sign    -> {"digest": "0x..32 bytes.."} returns
                   {"signatures": ["0x..", ...], "signers": ["0x..", ...],
                    "threshold": M}

The "signatures" array is the exact shape the relayer's RemoteFederationSigner
consumes. Auth: when enabled, callers must send Authorization: Bearer <token>.
"""
from __future__ import annotations

import logging

import requests
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from .config import ConfigError, SignerConfig
from . import signer as signing

logger = logging.getLogger("korebridge.federation.signer")


class SignRequest(BaseModel):
    digest: str = Field(..., description="0x-prefixed 32-byte bridge digest")


def _check_auth(cfg: SignerConfig, authorization: str | None) -> None:
    if not cfg.require_auth:
        return
    expected = f"Bearer {cfg.auth_token}"
    if not authorization or authorization != expected:
        raise HTTPException(status_code=401, detail="unauthorized")


def _aggregate_from_nodes(cfg: SignerConfig, digest: bytes) -> list[dict]:
    """Fan out the digest to signer nodes and collect distinct-signer sigs."""
    collected: list[str] = []
    errors: list[str] = []
    headers = {"Content-Type": "application/json"}
    if cfg.node_token:
        headers["Authorization"] = f"Bearer {cfg.node_token}"
    body = {"digest": "0x" + digest.hex()}
    for url in cfg.node_urls:
        endpoint = url.rstrip("/") + "/sign"
        try:
            resp = requests.post(endpoint, json=body, headers=headers, timeout=cfg.node_timeout_s)
            resp.raise_for_status()
            payload = resp.json()
            collected.extend(payload.get("signatures", []))
        except Exception as exc:  # noqa: BLE001 - aggregate best-effort across nodes
            errors.append(f"{endpoint}: {exc}")
            logger.warning("signer node %s failed: %s", endpoint, exc)
        # Stop early once we can satisfy the quorum.
        if len(signing.dedup_by_signer(digest, collected)) >= cfg.threshold:
            break
    distinct = signing.dedup_by_signer(digest, collected)
    if len(distinct) < cfg.threshold:
        raise HTTPException(
            status_code=502,
            detail={
                "error": "QUORUM_NOT_REACHED",
                "have": len(distinct),
                "need": cfg.threshold,
                "node_errors": errors,
            },
        )
    return distinct


def create_app(cfg: SignerConfig | None = None) -> FastAPI:
    cfg = cfg or SignerConfig.from_env()
    app = FastAPI(title="KoreBridge Federation Signer", version="1.0.0")

    # Validate keys mode can actually reach threshold at startup (fail-closed).
    if cfg.mode == "keys":
        distinct = signing.load_distinct_keys(cfg.signer_keys)
        if len(distinct) < cfg.threshold:
            raise ConfigError(
                f"keys mode has {len(distinct)} distinct signers but threshold is {cfg.threshold}"
            )
        local_signers = [addr for addr, _ in distinct]
    else:
        local_signers = []

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "mode": cfg.mode, "threshold": cfg.threshold}

    @app.get("/ready")
    def ready() -> dict:
        if cfg.mode == "keys":
            return {
                "status": "ready",
                "mode": "keys",
                "distinct_signers": len(local_signers),
                "threshold": cfg.threshold,
            }
        return {
            "status": "ready",
            "mode": "quorum",
            "nodes": len(cfg.node_urls),
            "threshold": cfg.threshold,
        }

    @app.post("/sign")
    def sign(req: SignRequest, authorization: str | None = Header(default=None)) -> dict:
        _check_auth(cfg, authorization)
        try:
            digest = signing.parse_digest(req.digest)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        if cfg.mode == "keys":
            signed = signing.sign_with_keys(digest, cfg.signer_keys)
        else:
            signed = _aggregate_from_nodes(cfg, digest)

        if len(signed) < cfg.threshold:
            raise HTTPException(
                status_code=500,
                detail={"error": "INSUFFICIENT_SIGNATURES", "have": len(signed), "need": cfg.threshold},
            )

        return {
            "signatures": [s["signature"] for s in signed],
            "signers": [s["signer"] for s in signed],
            "threshold": cfg.threshold,
        }

    return app
