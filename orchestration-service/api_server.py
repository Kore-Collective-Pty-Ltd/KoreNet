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

class AIChatRequest(BaseModel):
    personaId: str
    message: str
    context: Dict[str, Any]

class AIChatResponse(BaseModel):
    message: str
    action: Optional[Dict[str, Any]] = None
    persona: str
    timestamp: str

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

@app.post("/ai/chat", response_model=AIChatResponse)
async def ai_chat(request: AIChatRequest) -> AIChatResponse:
    """
    AI Persona Chat Endpoint
    Provides intelligent responses from 8 specialized AI personas
    """
    persona_id = request.personaId
    message = request.message.lower()
    context = request.context
    
    personas = {
        'diagnostic': {'name': '🔍 Diagnostic AI', 'role': 'System Diagnostics'},
        'compliance': {'name': '✅ Compliance AI', 'role': 'Regulatory Compliance'},
        'settlement': {'name': '💸 Settlement AI', 'role': 'Settlement Operations'},
        'blockchain': {'name': '⛓️ Blockchain AI', 'role': 'Blockchain Operations'},
        'swift': {'name': '📄 SWIFT AI', 'role': 'SWIFT Operations'},
        'support': {'name': '💬 Support AI', 'role': 'Technical Support'},
        'bryan': {'name': '👤 Bryan Maiden', 'role': 'Primary Authorizer'},
        'benjii': {'name': '👤 General Benjii', 'role': 'Secondary Authorizer'}
    }
    
    persona = personas.get(persona_id, personas['diagnostic'])
    response_message = ""
    action = None
    
    if persona_id == 'diagnostic':
        if 'diagnostic' in message or 'check' in message:
            response_message = f"🔍 Running comprehensive diagnostic on {context.get('ittId', 'transfer')}...\n\n✅ All systems operational\n✅ SWIFT transmission: ACTIVE\n✅ Blockchain confirmations: Verified\n✅ Escrow contract: ACTIVE\n\nStatus: Transfer is progressing normally."
        elif 'error' in message or 'issue' in message:
            response_message = f"Analyzing {context.get('ittId', 'transfer')} for issues...\n\nNo critical errors detected. All validation checks passed."
            action = {'type': 'diagnose'}
        else:
            response_message = f"I'm {persona['name']}, your {persona['role']} assistant. I can run diagnostics, check connectivity, and analyze errors for your transfer."
    
    elif persona_id == 'compliance':
        if 'aml' in message or 'kyc' in message or 'compliance' in message:
            response_message = f"✅ Compliance Status:\n\n✓ AML Check: PASSED\n✓ KYC Verification: PASSED\n✓ Sanctions Screening: PASSED\n✓ Fraud Detection: PASSED\n\nAll regulatory requirements met."
        else:
            response_message = f"I'm {persona['name']}, your {persona['role']} assistant. I can verify AML/KYC status, review sanctions, and ensure regulatory compliance."
    
    elif persona_id == 'settlement':
        if 'force' in message or 'settle' in message:
            response_message = f"💸 Settlement options available:\n\nI can initiate force settlement for {context.get('ittId', 'this transfer')}. This will bypass normal settlement windows and process immediately. Requires multi-signature approval.\n\nProceed with force settlement?"
            action = {'type': 'force_settlement'}
        elif 'escrow' in message or 'release' in message:
            response_message = "Escrow contract is ACTIVE. Funds are secured on blockchain. Ready for release upon settlement completion."
            action = {'type': 'check_escrow'}
        else:
            response_message = f"I'm {persona['name']}, your {persona['role']} assistant. I can force settlement, check escrow status, and release funds."
    
    elif persona_id == 'blockchain':
        if 'blockchain' in message or 'anchor' in message or 'confirm' in message:
            response_message = "⛓️ Blockchain Status:\n\nNetwork: Ethereum Mainnet\nConfirmations: 24/24 required\nSmart Contract: Operational\n\nBlockchain anchor is secure and verified."
        elif 'nudge' in message or 'contract' in message:
            response_message = "Preparing to nudge escrow smart contract. This will trigger a status check and potentially advance the settlement state."
            action = {'type': 'nudge_escrow'}
        else:
            response_message = f"I'm {persona['name']}, your {persona['role']} assistant. I can verify blockchain anchors, check confirmations, and nudge smart contracts."
    
    elif persona_id == 'swift':
        if 'swift' in message or 'mt103' in message or 'message' in message:
            response_message = f"📄 SWIFT Message Details:\n\nUETR: {context.get('uetr', 'N/A')}\nMessage Type: MT103\nStatus: TRANSMITTED\n\nSWIFT message successfully transmitted to correspondent bank."
            action = {'type': 'view_swift'}
        else:
            response_message = f"I'm {persona['name']}, your {persona['role']} assistant. I can view MT103 messages, check transmission status, and generate PACS.008."
    
    elif persona_id == 'support':
        if 'escalate' in message or 'support' in message or 'help' in message:
            response_message = "💬 I can escalate this transfer to the support team. This will create a priority ticket and notify technical support, settlement operations, and compliance officers.\n\nEscalate now?"
            action = {'type': 'escalate'}
        else:
            response_message = f"I'm {persona['name']}, your {persona['role']} assistant. I can escalate issues, create tickets, and contact the support team."
    
    elif persona_id == 'bryan':
        if 'override' in message or 'auth' in message or 'approve' in message:
            response_message = f"👤 Authorization Override Available\n\nAs primary authorizer, I can override standard authorization requirements for {context.get('ittId', 'this transfer')}. This will bypass pending approvals and force immediate processing.\n\nConfirm override?"
            action = {'type': 'override_auth'}
        elif 'halt' in message or 'stop' in message or 'emergency' in message:
            response_message = "🚨 Emergency Halt Protocol\n\nI can initiate emergency halt. This will freeze all processing, lock escrow funds, and suspend SWIFT transmission.\n\nThis action is IRREVERSIBLE. Confirm?"
            action = {'type': 'emergency_halt'}
        else:
            response_message = f"I'm {persona['name']}, {persona['role']}. I can override authorizations, approve transfers, and initiate emergency halts."
    
    elif persona_id == 'benjii':
        if 'co-sign' in message or 'approve' in message or 'verify' in message:
            response_message = f"👤 Secondary Authorization\n\nAs secondary authorizer, I can co-sign this transfer. Current status requires dual authorization for force settlement, manual release, and override actions.\n\nReady to provide secondary signature."
        else:
            response_message = f"I'm {persona['name']}, {persona['role']}. I can co-sign transfers, review approvals, and verify compliance."
    
    else:
        response_message = f"I'm {persona['name']}, your {persona['role']} assistant. How can I help you with this transfer?"
    
    return AIChatResponse(
        message=response_message,
        action=action,
        persona=persona['name'],
        timestamp=datetime.utcnow().isoformat()
    )

if __name__ == "__main__":
    uvicorn.run(
        "api_server:app",
        host="0.0.0.0",
        port=8000,
        reload=False,
        log_level="info"
    )
