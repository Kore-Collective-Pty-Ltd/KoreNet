#!/usr/bin/env python3
"""
KoreOps API Service
Provides REST API endpoints for KoreOps operations
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
import asyncio
import logging
from datetime import datetime, timezone

from orchestration_engine import OrchestrationEngine
from validation_monitor import ValidationMonitor
from cross_module_integration import CrossModuleIntegration
from advanced_deployment import AdvancedDeployment

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="KoreOps Control Center API",
    version="2.4.0",
    description="Unified API for KoreOps infrastructure management",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestration = OrchestrationEngine()
validation = ValidationMonitor()
integration = CrossModuleIntegration()
deployment = AdvancedDeployment()


class WorkflowRequest(BaseModel):
    workflow_id: str
    steps: List[Dict[str, Any]]


class IntegrationRequest(BaseModel):
    flow_id: str
    source_module: str
    target_module: str
    data: Dict[str, Any]


class DeploymentRequest(BaseModel):
    module_name: str
    version: str
    strategy: str = "direct"
    config: Optional[Dict[str, Any]] = {}


@app.get("/")
async def root():
    """Root endpoint with service status"""
    return {
        "service": "KoreOps Control Center",
        "version": "2.4.0",
        "status": "operational",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "capabilities": ["orchestration", "validation", "integration", "deployment"],
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        system_health = await validation.run_all_health_checks()
        return {
            "status": (
                "healthy"
                if system_health["overall_status"] == "HEALTHY"
                else "degraded"
            ),
            "checks": system_health,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail=f"Health check failed: {str(e)}")


@app.get("/api/v1/status")
async def get_system_status():
    """Get comprehensive system status"""
    try:
        health = await validation.run_all_health_checks()
        metrics = validation.get_system_metrics()

        return {
            "health": health,
            "metrics": metrics,
            "modules": {
                "orchestration": orchestration.get_status(),
                "integration": integration.get_status(),
                "deployment": deployment.get_status(),
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        logger.error(f"Status check failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/orchestration/workflows")
async def list_workflows():
    """List all registered workflows"""
    try:
        workflows = orchestration.list_workflows()
        return {
            "workflows": workflows,
            "count": len(workflows),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        logger.error(f"Failed to list workflows: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/orchestration/workflow")
async def create_workflow(request: WorkflowRequest, background_tasks: BackgroundTasks):
    """Create and execute a workflow"""
    try:
        workflow_id = orchestration.register_workflow(
            workflow_id=request.workflow_id, steps=request.steps
        )

        background_tasks.add_task(orchestration.execute_workflow, workflow_id)

        return {
            "workflow_id": workflow_id,
            "status": "initiated",
            "message": "Workflow execution started",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        logger.error(f"Failed to create workflow: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/orchestration/workflow/{workflow_id}")
async def get_workflow_status(workflow_id: str):
    """Get workflow execution status"""
    try:
        status = orchestration.get_workflow_status(workflow_id)
        if not status:
            raise HTTPException(status_code=404, detail="Workflow not found")
        return status
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get workflow status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/validation/report")
async def get_validation_report():
    """Get comprehensive validation report"""
    try:
        health = await validation.run_all_health_checks()
        metrics = validation.get_system_metrics()

        return {
            "health_checks": health,
            "system_metrics": metrics,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        logger.error(f"Failed to generate validation report: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/integration/execute")
async def execute_integration(
    request: IntegrationRequest, background_tasks: BackgroundTasks
):
    """Execute cross-module integration"""
    try:
        result = await integration.execute_integration(
            flow_id=request.flow_id,
            source_module=request.source_module,
            target_module=request.target_module,
            data=request.data,
        )

        return {
            "integration_id": result.get("integration_id"),
            "status": "completed",
            "result": result,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        logger.error(f"Integration failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/integration/flows")
async def list_integration_flows():
    """List all available integration flows"""
    try:
        flows = integration.list_flows()
        return {
            "flows": flows,
            "count": len(flows),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        logger.error(f"Failed to list flows: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/deployment/deploy")
async def deploy_module(request: DeploymentRequest, background_tasks: BackgroundTasks):
    """Deploy a module using specified strategy"""
    try:
        deployment_id = await deployment.deploy(
            module_name=request.module_name,
            version=request.version,
            strategy=request.strategy,
            config=request.config,
        )

        return {
            "deployment_id": deployment_id,
            "module": request.module_name,
            "version": request.version,
            "strategy": request.strategy,
            "status": "in_progress",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        logger.error(f"Deployment failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/deployment/{deployment_id}")
async def get_deployment_status(deployment_id: str):
    """Get deployment status"""
    try:
        status = deployment.get_deployment_status(deployment_id)
        if not status:
            raise HTTPException(status_code=404, detail="Deployment not found")
        return status
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get deployment status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/deployment/history")
async def get_deployment_history(limit: int = 10):
    """Get deployment history"""
    try:
        history = deployment.get_history(limit=limit)
        return {
            "deployments": history,
            "count": len(history),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        logger.error(f"Failed to get deployment history: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/deployment/rollback/{deployment_id}")
async def rollback_deployment(deployment_id: str):
    """Rollback a deployment"""
    try:
        result = await deployment.rollback(deployment_id)
        return {
            "deployment_id": deployment_id,
            "status": "rolled_back",
            "result": result,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        logger.error(f"Rollback failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8080)
