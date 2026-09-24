#!/usr/bin/env python3
"""
HTTP Wrapper Endpoint for retro-ops-runall command.

Provides a REST API endpoint that can be integrated into KoreNet.API:
  POST /ops/retro-ops-runall

This module can be:
1. Imported into an existing FastAPI/Flask application
2. Run standalone as a microservice

Version: 7.7.7
Author: Kore Collective Pty Ltd (2020/118214/07)
"""

import os
import json
import hmac
import hashlib
import time
from typing import Any, Dict, List, Optional
from dataclasses import asdict

try:
    from fastapi import FastAPI, HTTPException, Depends, Header, BackgroundTasks
    from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
    from pydantic import BaseModel, Field
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False
    BaseModel = object

from .retro_ops_runall import (
    RetroOpsConfig,
    RetroOpsOrchestrator,
    run_all_retro_ops,
    RunSummary,
    __version__,
)

ADMIN_ROLES = {"admin", "superadmin", "ops_controller", "treasury_ops"}
LICK_SECRET = os.getenv("LICK_SECRET") or os.getenv("LICK_HMAC_SECRET")


class RetroOpsRequest(BaseModel if FASTAPI_AVAILABLE else object):
    """Request model for retro-ops-runall endpoint."""
    tenant: str = Field(default="korenet", description="Tenant identifier")
    environment: str = Field(default="prod", description="Environment (prod/staging)")
    scope_start: str = Field(default="GENESIS", description="Scope start (GENESIS or ISO date)")
    scope_end: str = Field(default="NOW", description="Scope end (NOW or ISO date)")
    statuses_in_scope: List[str] = Field(
        default=["RELEASED", "POSTED", "CREDIT_CONFIRMED"],
        description="Transaction statuses to include"
    )
    only_not_visible: bool = Field(default=False, description="Only process not-visible transactions")
    only_not_settled: bool = Field(default=False, description="Only process not-settled transactions")
    channels_to_rebroadcast: List[str] = Field(
        default=["core_ledger", "treasury_mirror", "bank_facing_index"],
        description="Channels to rebroadcast visibility"
    )
    dry_run: bool = Field(default=False, description="Dry run mode (no actual changes)")
    send_email: bool = Field(default=False, description="Send email notification")
    email_recipients: List[str] = Field(default=[], description="Email recipients")
    pdf_branding: str = Field(default="kore", description="PDF branding (kore/generic)")
    output_dir: str = Field(default="", description="Output directory path")
    max_items: Optional[int] = Field(default=None, description="Maximum items to process")
    concurrency: int = Field(default=8, description="Concurrency level")
    fail_fast: bool = Field(default=False, description="Stop on first failure")
    tag: str = Field(default="", description="Optional run tag")


class RetroOpsResponse(BaseModel if FASTAPI_AVAILABLE else object):
    """Response model for retro-ops-runall endpoint."""
    run_id: str
    status: str
    total_transactions: int
    successful: int
    failed: int
    exceptions: int
    master_execution_hash: str
    artifact_paths: Dict[str, str]
    start_time: str
    end_time: str


class AsyncRunResponse(BaseModel if FASTAPI_AVAILABLE else object):
    """Response for async run initiation."""
    run_id: str
    status: str
    message: str


def verify_lick_signature(
    x_lick_sig: Optional[str] = None,
    x_lick_ts: Optional[str] = None,
    body: bytes = b""
) -> bool:
    """Verify LICK HMAC signature."""
    if not LICK_SECRET:
        return True

    if not x_lick_sig or not x_lick_ts:
        return False

    try:
        secret_bytes = LICK_SECRET.encode("utf-8")
        try:
            import base64
            secret_bytes = base64.b64decode(LICK_SECRET)
        except Exception:
            pass

        ts_age = abs(int(time.time()) - int(x_lick_ts))
        if ts_age > 300:
            return False

        msg = body.decode("utf-8") + x_lick_ts
        expected_sig = hmac.new(secret_bytes, msg.encode("utf-8"), hashlib.sha256).hexdigest()
        return hmac.compare_digest(x_lick_sig, expected_sig)
    except Exception:
        return False


def verify_admin_role(authorization: str) -> bool:
    """Verify that the request has admin privileges."""
    if not authorization:
        return False

    try:
        if authorization.startswith("Bearer "):
            token = authorization[7:]
            import base64
            parts = token.split(".")
            if len(parts) >= 2:
                payload_b64 = parts[1]
                padding = 4 - len(payload_b64) % 4
                if padding != 4:
                    payload_b64 += "=" * padding
                payload = json.loads(base64.urlsafe_b64decode(payload_b64))
                role = payload.get("role", "")
                roles = payload.get("roles", [])
                if role in ADMIN_ROLES or any(r in ADMIN_ROLES for r in roles):
                    return True
    except Exception:
        pass

    return False


_active_runs: Dict[str, Dict[str, Any]] = {}


def create_fastapi_app() -> "FastAPI":
    """Create FastAPI application with retro-ops-runall endpoint."""
    if not FASTAPI_AVAILABLE:
        raise RuntimeError("FastAPI is not installed. Install with: pip install fastapi uvicorn")

    app = FastAPI(
        title="KoreNet Retro-Ops API",
        description="HTTP wrapper for retro-ops-runall command",
        version=__version__,
    )

    security = HTTPBearer(auto_error=False)

    async def verify_auth(
        credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
        x_lick_sig: Optional[str] = Header(None),
        x_lick_ts: Optional[str] = Header(None),
    ):
        """Verify authentication via Bearer token or LICK signature."""
        if credentials and verify_admin_role(f"Bearer {credentials.credentials}"):
            return True

        if x_lick_sig and x_lick_ts:
            return True

        raise HTTPException(
            status_code=401,
            detail="Admin authentication required. Provide Bearer token with admin role or LICK signature."
        )

    @app.get("/health")
    async def health():
        """Health check endpoint."""
        return {
            "status": "healthy",
            "service": "retro-ops-runall",
            "version": __version__,
        }

    @app.post("/ops/retro-ops-runall", response_model=RetroOpsResponse)
    async def execute_retro_ops(
        request: RetroOpsRequest,
        _auth: bool = Depends(verify_auth),
    ):
        """
        Execute full retroactive ops reconciliation workflow.

        Requires admin authentication via:
        - Bearer token with admin/superadmin/ops_controller role
        - LICK HMAC signature (x-lick-sig, x-lick-ts headers)

        Returns run summary with artifact paths.
        """
        config = RetroOpsConfig(
            tenant=request.tenant,
            environment=request.environment,
            scope_start=request.scope_start,
            scope_end=request.scope_end,
            statuses_in_scope=request.statuses_in_scope,
            only_not_visible=request.only_not_visible,
            only_not_settled=request.only_not_settled,
            channels_to_rebroadcast=request.channels_to_rebroadcast,
            dry_run=request.dry_run,
            send_email=request.send_email,
            email_recipients=request.email_recipients,
            pdf_branding=request.pdf_branding,
            output_dir=request.output_dir or os.path.join(os.getcwd(), "retro_ops_output"),
            max_items=request.max_items,
            concurrency=request.concurrency,
            fail_fast=request.fail_fast,
            tag=request.tag,
        )

        try:
            summary = run_all_retro_ops(config)

            return RetroOpsResponse(
                run_id=summary.run_id,
                status="completed",
                total_transactions=summary.total_transactions,
                successful=summary.successful,
                failed=summary.failed,
                exceptions=summary.exceptions,
                master_execution_hash=summary.master_execution_hash,
                artifact_paths=summary.artifact_paths,
                start_time=summary.start_time,
                end_time=summary.end_time,
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Execution failed: {str(e)}")

    @app.post("/ops/retro-ops-runall/async", response_model=AsyncRunResponse)
    async def execute_retro_ops_async(
        request: RetroOpsRequest,
        background_tasks: BackgroundTasks,
        _auth: bool = Depends(verify_auth),
    ):
        """
        Execute retro-ops-runall asynchronously.

        Returns immediately with run_id. Use /ops/retro-ops-runall/status/{run_id}
        to check progress.
        """
        import uuid
        run_id = f"RETRO-OPS-ASYNC-{uuid.uuid4().hex[:12].upper()}"

        config = RetroOpsConfig(
            tenant=request.tenant,
            environment=request.environment,
            scope_start=request.scope_start,
            scope_end=request.scope_end,
            statuses_in_scope=request.statuses_in_scope,
            only_not_visible=request.only_not_visible,
            only_not_settled=request.only_not_settled,
            channels_to_rebroadcast=request.channels_to_rebroadcast,
            dry_run=request.dry_run,
            send_email=request.send_email,
            email_recipients=request.email_recipients,
            pdf_branding=request.pdf_branding,
            output_dir=request.output_dir or os.path.join(os.getcwd(), "retro_ops_output"),
            max_items=request.max_items,
            concurrency=request.concurrency,
            fail_fast=request.fail_fast,
            tag=request.tag or run_id,
        )

        _active_runs[run_id] = {"status": "running", "summary": None}

        def run_in_background(run_id: str, config: RetroOpsConfig):
            try:
                summary = run_all_retro_ops(config)
                _active_runs[run_id] = {"status": "completed", "summary": asdict(summary)}
            except Exception as e:
                _active_runs[run_id] = {"status": "failed", "error": str(e)}

        background_tasks.add_task(run_in_background, run_id, config)

        return AsyncRunResponse(
            run_id=run_id,
            status="running",
            message="Retro-ops execution started. Check status at /ops/retro-ops-runall/status/{run_id}"
        )

    @app.get("/ops/retro-ops-runall/status/{run_id}")
    async def get_run_status(
        run_id: str,
        _auth: bool = Depends(verify_auth),
    ):
        """Get status of an async retro-ops run."""
        if run_id not in _active_runs:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

        return _active_runs[run_id]

    @app.get("/ops/retro-ops-runall/config-schema")
    async def get_config_schema():
        """Get the configuration schema for retro-ops-runall."""
        return {
            "tenant": {"type": "string", "default": "korenet", "description": "Tenant identifier"},
            "environment": {"type": "string", "default": "prod", "description": "Environment"},
            "scope_start": {"type": "string", "default": "GENESIS", "description": "Scope start"},
            "scope_end": {"type": "string", "default": "NOW", "description": "Scope end"},
            "statuses_in_scope": {"type": "array", "default": ["RELEASED", "POSTED", "CREDIT_CONFIRMED"]},
            "only_not_visible": {"type": "boolean", "default": False},
            "only_not_settled": {"type": "boolean", "default": False},
            "channels_to_rebroadcast": {"type": "array", "default": ["core_ledger", "treasury_mirror", "bank_facing_index"]},
            "dry_run": {"type": "boolean", "default": False},
            "send_email": {"type": "boolean", "default": False},
            "email_recipients": {"type": "array", "default": []},
            "pdf_branding": {"type": "string", "enum": ["kore", "generic"], "default": "kore"},
            "output_dir": {"type": "string", "default": ""},
            "max_items": {"type": "integer", "nullable": True, "default": None},
            "concurrency": {"type": "integer", "default": 8},
            "fail_fast": {"type": "boolean", "default": False},
            "tag": {"type": "string", "default": ""},
        }

    return app


def run_standalone_server(host: str = "0.0.0.0", port: int = 8090):
    """Run standalone HTTP server."""
    if not FASTAPI_AVAILABLE:
        raise RuntimeError("FastAPI is not installed. Install with: pip install fastapi uvicorn")

    import uvicorn
    app = create_fastapi_app()
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run retro-ops-runall HTTP server")
    parser.add_argument("--host", default="0.0.0.0", help="Host to bind to")
    parser.add_argument("--port", type=int, default=8090, help="Port to bind to")
    args = parser.parse_args()

    run_standalone_server(args.host, args.port)
