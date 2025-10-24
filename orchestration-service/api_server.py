"""
FastAPI server for KoreNet Universal Orchestration Service
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, Any, Optional
from datetime import datetime
import uvicorn
import asyncio

from orchestrator import KoreNetOrchestrator, OrchestrationContext

app = FastAPI(
    title="KoreNet Universal Orchestration API",
    description="Coordinates cross-module integration across the entire KoreNet ecosystem",
    version="7.7.7"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class TransferRequest(BaseModel):
    transaction_id: str
    uetr: str
    itt_id: str
    amount: float
    currency: str
    status: str = "INITIATED"
    metadata: Dict[str, Any] = {}

class HealthResponse(BaseModel):
    status: str
    timestamp: str
    version: str

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint"""
    return HealthResponse(
        status="healthy",
        timestamp=datetime.utcnow().isoformat(),
        version="7.7.7"
    )

@app.post("/orchestrate")
async def orchestrate_transfer(request: TransferRequest) -> Dict[str, Any]:
    """
    Orchestrate a complete transfer across all integrated modules
    """
    try:
        context = OrchestrationContext(
            transaction_id=request.transaction_id,
            uetr=request.uetr,
            itt_id=request.itt_id,
            amount=request.amount,
            currency=request.currency,
            status=request.status,
            timestamp=datetime.utcnow(),
            metadata=request.metadata
        )
        
        async with KoreNetOrchestrator() as orchestrator:
            result = await orchestrator.orchestrate_transfer(context)
            return result
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/modules")
async def list_modules() -> Dict[str, Any]:
    """List all integrated modules"""
    orchestrator = KoreNetOrchestrator()
    return {
        "modules": {
            name: {
                "name": module.name,
                "url": module.url,
                "grpc_port": module.grpc_port,
                "enabled": module.enabled
            }
            for name, module in orchestrator.modules.items()
        }
    }

@app.get("/status/{transaction_id}")
async def get_status(transaction_id: str) -> Dict[str, Any]:
    """Get orchestration status for a transaction"""
    return {
        "transaction_id": transaction_id,
        "status": "IN_PROGRESS",
        "message": "Status tracking not yet implemented"
    }

if __name__ == "__main__":
    uvicorn.run(
        "api_server:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )
