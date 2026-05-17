"""
KoreNet Workflow Orchestrator REST API Service
Production API for comprehensive release workflow management
Version: 7.7.7
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import asyncio
import logging
import os
import json
from datetime import datetime, timezone
import uuid

from .orchestrator import (
    WorkflowOrchestrator,
    TransferRequest,
    WorkflowResult,
    WorkflowStatus,
    WorkflowConfig,
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# FastAPI app initialization
app = FastAPI(
    title="KoreNet Workflow Orchestrator API",
    description="Production API for comprehensive release workflow management",
    version="7.7.7",
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security
security = HTTPBearer()

# Global orchestrator instance
orchestrator = WorkflowOrchestrator()


# Pydantic models for API
class TransferRequestModel(BaseModel):
    transfer_id: str = Field(..., description="Unique transfer identifier")
    amount: float = Field(..., gt=0, description="Transfer amount")
    currency: str = Field(
        ..., min_length=3, max_length=3, description="Currency code (ISO 4217)"
    )
    from_account: str = Field(..., description="Source account identifier")
    to_account: str = Field(..., description="Destination account identifier")
    beneficiary_name: str = Field(..., description="Beneficiary name")
    bank_details: Dict[str, Any] = Field(
        ..., description="Bank details including SWIFT codes"
    )
    purpose_code: str = Field(..., description="Transfer purpose code")
    reference: str = Field(..., description="Transfer reference")
    priority: str = Field("HIGH", description="Transfer priority")
    vault_release_required: bool = Field(
        True, description="Whether vault release is required"
    )
    swift_required: bool = Field(True, description="Whether SWIFT transfer is required")
    ull_broadcast_required: bool = Field(
        True, description="Whether ULL broadcast is required"
    )


class WorkflowExecutionRequest(BaseModel):
    transfers: List[TransferRequestModel] = Field(
        ..., description="List of transfers to process"
    )
    workflow_name: Optional[str] = Field(None, description="Optional workflow name")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")


class WorkflowStatusResponse(BaseModel):
    workflow_id: str
    status: str
    transfers_processed: int
    successful_transfers: int
    failed_transfers: int
    total_amount: float
    execution_time_seconds: float
    timestamp: str
    error_details: Optional[List[str]] = None


class HealthResponse(BaseModel):
    status: str
    version: str
    uptime_seconds: float
    active_workflows: int
    timestamp: str


# Service startup time for health checks
service_start_time = datetime.now(timezone.utc)


# Authentication dependency
async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Verify JWT token for API access"""
    token = credentials.credentials

    # In production, implement proper JWT verification
    # For now, we'll allow service tokens
    if token.startswith("PRODUCTION_") or token == "KORENET_SERVICE_TOKEN":
        return {"service": "authenticated", "token": token}
    else:
        raise HTTPException(status_code=401, detail="Invalid authentication token")


# API Endpoints
@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    uptime = (datetime.now(timezone.utc) - service_start_time).total_seconds()
    return HealthResponse(
        status="healthy",
        version="7.7.7",
        uptime_seconds=uptime,
        active_workflows=len(orchestrator.active_workflows),
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@app.get("/ready")
async def readiness_check():
    """Readiness check endpoint for Kubernetes"""
    return {"status": "ready", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.post("/workflow/execute", response_model=Dict[str, str])
async def execute_workflow(
    request: WorkflowExecutionRequest,
    background_tasks: BackgroundTasks,
    auth_data: dict = Depends(verify_token),
):
    """Execute a comprehensive release workflow"""
    try:
        # Convert Pydantic models to dataclasses
        transfers = [
            TransferRequest(
                transfer_id=t.transfer_id,
                amount=t.amount,
                currency=t.currency,
                from_account=t.from_account,
                to_account=t.to_account,
                beneficiary_name=t.beneficiary_name,
                bank_details=t.bank_details,
                purpose_code=t.purpose_code,
                reference=t.reference,
                priority=t.priority,
                vault_release_required=t.vault_release_required,
                swift_required=t.swift_required,
                ull_broadcast_required=t.ull_broadcast_required,
            )
            for t in request.transfers
        ]

        # Start workflow execution in background
        workflow_id = str(uuid.uuid4())
        background_tasks.add_task(
            execute_workflow_background, workflow_id, transfers, request.metadata
        )

        logger.info(f"Started workflow {workflow_id} with {len(transfers)} transfers")

        return {
            "workflow_id": workflow_id,
            "status": "started",
            "message": f"Workflow started with {len(transfers)} transfers",
        }

    except Exception as e:
        logger.error(f"Failed to start workflow: {str(e)}")
        raise HTTPException(
            status_code=500, detail=f"Failed to start workflow: {str(e)}"
        )


async def execute_workflow_background(
    workflow_id: str, transfers: List[TransferRequest], metadata: Optional[Dict]
):
    """Background task for workflow execution"""
    try:
        result = await orchestrator.execute_comprehensive_workflow(transfers)
        result.workflow_id = workflow_id  # Override with our custom ID
        orchestrator.active_workflows[workflow_id] = result

        logger.info(f"Workflow {workflow_id} completed: {result.status.value}")

    except Exception as e:
        logger.error(f"Background workflow {workflow_id} failed: {str(e)}")


@app.get("/workflow/{workflow_id}/status", response_model=WorkflowStatusResponse)
async def get_workflow_status(
    workflow_id: str, auth_data: dict = Depends(verify_token)
):
    """Get status of a specific workflow"""
    workflow = orchestrator.get_workflow_status(workflow_id)

    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    return WorkflowStatusResponse(
        workflow_id=workflow.workflow_id,
        status=workflow.status.value,
        transfers_processed=workflow.transfers_processed,
        successful_transfers=workflow.successful_transfers,
        failed_transfers=workflow.failed_transfers,
        total_amount=workflow.total_amount,
        execution_time_seconds=workflow.execution_time_seconds,
        timestamp=workflow.timestamp,
        error_details=workflow.error_details,
    )


@app.get("/workflow/{workflow_id}/results")
async def get_workflow_results(
    workflow_id: str, auth_data: dict = Depends(verify_token)
):
    """Get detailed results of a specific workflow"""
    workflow = orchestrator.get_workflow_status(workflow_id)

    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    return {
        "workflow_id": workflow.workflow_id,
        "status": workflow.status.value,
        "summary": {
            "transfers_processed": workflow.transfers_processed,
            "successful_transfers": workflow.successful_transfers,
            "failed_transfers": workflow.failed_transfers,
            "total_amount": workflow.total_amount,
            "execution_time_seconds": workflow.execution_time_seconds,
        },
        "transfer_results": workflow.transfer_results,
        "error_details": workflow.error_details,
        "timestamp": workflow.timestamp,
    }


@app.get("/workflows", response_model=List[WorkflowStatusResponse])
async def list_workflows(
    status: Optional[str] = None, auth_data: dict = Depends(verify_token)
):
    """List all workflows, optionally filtered by status"""
    workflows = orchestrator.list_active_workflows()

    if status:
        workflows = [w for w in workflows if w.status.value == status]

    return [
        WorkflowStatusResponse(
            workflow_id=w.workflow_id,
            status=w.status.value,
            transfers_processed=w.transfers_processed,
            successful_transfers=w.successful_transfers,
            failed_transfers=w.failed_transfers,
            total_amount=w.total_amount,
            execution_time_seconds=w.execution_time_seconds,
            timestamp=w.timestamp,
            error_details=w.error_details,
        )
        for w in workflows
    ]


@app.delete("/workflow/{workflow_id}")
async def cancel_workflow(workflow_id: str, auth_data: dict = Depends(verify_token)):
    """Cancel a running workflow"""
    success = await orchestrator.cancel_workflow(workflow_id)

    if not success:
        raise HTTPException(
            status_code=404, detail="Workflow not found or cannot be cancelled"
        )

    return {"message": f"Workflow {workflow_id} cancelled successfully"}


@app.get("/config")
async def get_configuration(auth_data: dict = Depends(verify_token)):
    """Get current orchestrator configuration"""
    return {
        "api_base_url": orchestrator.config.api_base_url,
        "api_version": orchestrator.config.api_version,
        "max_concurrent_workflows": orchestrator.config.max_concurrent_workflows,
        "workflow_timeout": orchestrator.config.workflow_timeout,
        "vault_enabled": orchestrator.config.vault_enabled,
        "ull_enabled": orchestrator.config.ull_enabled,
        "swift_enabled": orchestrator.config.swift_enabled,
    }


@app.get("/metrics")
async def get_metrics(auth_data: dict = Depends(verify_token)):
    """Get orchestrator metrics"""
    workflows = orchestrator.list_active_workflows()

    total_workflows = len(workflows)
    completed_workflows = len(
        [w for w in workflows if w.status == WorkflowStatus.COMPLETED]
    )
    failed_workflows = len([w for w in workflows if w.status == WorkflowStatus.FAILED])
    running_workflows = len(
        [w for w in workflows if w.status == WorkflowStatus.RUNNING]
    )

    total_transfers = sum(w.transfers_processed for w in workflows)
    successful_transfers = sum(w.successful_transfers for w in workflows)
    failed_transfers = sum(w.failed_transfers for w in workflows)

    total_amount = sum(w.total_amount for w in workflows)

    return {
        "workflows": {
            "total": total_workflows,
            "completed": completed_workflows,
            "failed": failed_workflows,
            "running": running_workflows,
        },
        "transfers": {
            "total": total_transfers,
            "successful": successful_transfers,
            "failed": failed_transfers,
            "success_rate": (
                (successful_transfers / total_transfers * 100)
                if total_transfers > 0
                else 0
            ),
        },
        "amounts": {"total_processed": total_amount},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# Error handlers
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.error(f"Unhandled exception: {str(exc)}")
    return {
        "error": "Internal server error",
        "message": str(exc),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8080"))
    host = os.getenv("HOST", "0.0.0.0")

    logger.info(f"Starting KoreNet Workflow Orchestrator API on {host}:{port}")

    uvicorn.run("api:app", host=host, port=port, reload=False, log_level="info")
