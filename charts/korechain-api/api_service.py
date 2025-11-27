#!/usr/bin/env python3
import os
import logging
import hashlib
import json
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from uvicorn import run

log_level = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=getattr(logging, log_level, logging.INFO))
logger = logging.getLogger(__name__)

app = FastAPI(title="KoreChain API Service", version="7.7.7")

# In-memory blockchain storage (production would use persistent storage)
blockchain_store: Dict[str, Any] = {
    "blocks": [],
    "anchors": {},
    "transactions": {}
}


class AnchorRequest(BaseModel):
    uetr: str
    trn: Optional[str] = None
    pid: Optional[str] = None
    koreId: Optional[str] = None
    amount: Optional[float] = None
    currency: Optional[str] = None
    beneficiary: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    artifacts: Optional[List[Dict[str, Any]]] = None


class AnchorResponse(BaseModel):
    success: bool
    anchorHash: str
    txId: str
    blockHeight: int
    timestamp: str
    uetr: str
    trn: str
    network: Optional[str] = "korechain"
    certificateJson: Optional[str] = None


class BroadcastRequest(BaseModel):
    koreId: Optional[str] = None
    uetr: Optional[str] = None
    pid: Optional[str] = None
    txHash: Optional[str] = None
    anchorHash: Optional[str] = None
    targetNetworks: Optional[List[str]] = ["korechain", "ull"]


class AuditEventRequest(BaseModel):
    eventType: str
    module: str
    userId: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


def compute_hash(data: str) -> str:
    """Compute SHA-256 hash of data"""
    return hashlib.sha256(data.encode()).hexdigest()


def create_block(data: Dict[str, Any]) -> Dict[str, Any]:
    """Create a new block in the chain"""
    previous_hash = blockchain_store["blocks"][-1]["hash"] if blockchain_store["blocks"] else "0" * 64
    block_index = len(blockchain_store["blocks"])
    timestamp = datetime.utcnow().isoformat() + "Z"
    
    block_data = {
        "index": block_index,
        "timestamp": timestamp,
        "data": data,
        "previousHash": previous_hash
    }
    
    block_hash = compute_hash(json.dumps(block_data, sort_keys=True))
    block_data["hash"] = block_hash
    
    blockchain_store["blocks"].append(block_data)
    return block_data


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "korechain-api",
        "version": "7.7.7",
        "realtime": os.getenv("REALTIME", "true"),
        "blockHeight": len(blockchain_store["blocks"]),
        "mode": os.getenv("BLOCKCHAIN_MODE", "PRODUCTION")
    }


@app.get("/")
async def root():
    return {"message": "KoreChain API Service", "version": "7.7.7"}


# ULL Anchoring Endpoints
@app.post("/api/v1/anchor", response_model=AnchorResponse)
async def anchor_transaction(request: AnchorRequest):
    """Anchor a transaction to the KoreChain blockchain for ULL"""
    try:
        # Use koreId as fallback for trn if trn is not provided
        trn = request.trn or request.koreId or f"TRN-{request.uetr[:8]}"
        logger.info(f"Anchoring transaction UETR: {request.uetr}, TRN: {trn}")
        
        # Create anchor data
        anchor_data = {
            "type": "ULL_ANCHOR",
            "uetr": request.uetr,
            "trn": trn,
            "pid": request.pid,
            "koreId": request.koreId,
            "amount": request.amount,
            "currency": request.currency,
            "beneficiary": request.beneficiary,
            "metadata": request.metadata or {},
            "artifacts": request.artifacts or [],
            "anchoredAt": datetime.utcnow().isoformat() + "Z"
        }
        
        # Create block with anchor data
        block = create_block(anchor_data)
        
        # Store anchor reference
        blockchain_store["anchors"][request.uetr] = {
            "anchorHash": block["hash"],
            "blockHeight": block["index"],
            "trn": trn,
            "timestamp": block["timestamp"]
        }
        
        logger.info(f"Transaction anchored successfully: {block['hash']}")
        
        # Generate txId from block hash
        tx_id = f"korechain-{block['hash'][:16]}"
        
        # Return response with txId field that KoreChainHttpClient expects
        return AnchorResponse(
            success=True,
            anchorHash=block["hash"],
            txId=tx_id,
            blockHeight=block["index"],
            timestamp=block["timestamp"],
            uetr=request.uetr,
            trn=trn,
            network="korechain"
        )
    except Exception as e:
        logger.error(f"Failed to anchor transaction: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/broadcast")
async def broadcast_anchor(request: BroadcastRequest):
    """Broadcast an anchor to target networks"""
    try:
        # Support both anchorHash and txHash (KoreChainHttpClient sends txHash)
        anchor_hash = request.anchorHash or request.txHash
        logger.info(f"Broadcasting anchor {anchor_hash} to networks: {request.targetNetworks}")
        
        # Find the anchor by anchorHash, txHash, or uetr
        anchor_found = None
        if request.uetr and request.uetr in blockchain_store["anchors"]:
            anchor_found = blockchain_store["anchors"][request.uetr]
            anchor_found["uetr"] = request.uetr
        elif anchor_hash:
            for uetr, anchor in blockchain_store["anchors"].items():
                if anchor["anchorHash"] == anchor_hash:
                    anchor_found = anchor
                    anchor_found["uetr"] = uetr
                    break
        
        # If no anchor found but we have uetr/koreId, create a broadcast record anyway
        if not anchor_found and (request.uetr or request.koreId):
            anchor_found = {
                "anchorHash": anchor_hash or f"broadcast-{uuid.uuid4().hex[:16]}",
                "uetr": request.uetr,
                "koreId": request.koreId,
                "pid": request.pid
            }
        
        # Simulate broadcast to networks
        broadcast_results = {}
        for network in request.targetNetworks:
            broadcast_results[network] = {
                "status": "confirmed",
                "confirmedAt": datetime.utcnow().isoformat() + "Z",
                "networkTxId": f"{network}-{uuid.uuid4().hex[:16]}"
            }
        
        return {
            "success": True,
            "anchorHash": request.anchorHash,
            "broadcasts": broadcast_results,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to broadcast anchor: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/anchor/{uetr}")
async def get_anchor(uetr: str):
    """Get anchor details by UETR"""
    anchor = blockchain_store["anchors"].get(uetr)
    if not anchor:
        raise HTTPException(status_code=404, detail="Anchor not found")
    
    return {
        "success": True,
        "uetr": uetr,
        **anchor
    }


@app.get("/api/v1/block/{block_index}")
async def get_block(block_index: int):
    """Get block by index"""
    if block_index < 0 or block_index >= len(blockchain_store["blocks"]):
        raise HTTPException(status_code=404, detail="Block not found")
    
    return blockchain_store["blocks"][block_index]


@app.get("/api/v1/chain/status")
async def chain_status():
    """Get blockchain status"""
    return {
        "status": "healthy",
        "blockHeight": len(blockchain_store["blocks"]),
        "totalAnchors": len(blockchain_store["anchors"]),
        "mode": os.getenv("BLOCKCHAIN_MODE", "PRODUCTION"),
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }


@app.get("/api/v1/integrity")
async def validate_integrity():
    """Validate chain integrity"""
    is_valid = True
    for i in range(1, len(blockchain_store["blocks"])):
        current = blockchain_store["blocks"][i]
        previous = blockchain_store["blocks"][i - 1]
        if current["previousHash"] != previous["hash"]:
            is_valid = False
            break
    
    return {
        "isValid": is_valid,
        "blockHeight": len(blockchain_store["blocks"]),
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }


# Audit Event Endpoints (matching KoreChainApi.cs)
@app.post("/api/v1/audit/events")
async def add_audit_event(request: AuditEventRequest):
    """Add a new audit event to KoreChain"""
    try:
        event_id = str(uuid.uuid4())
        audit_event = {
            "type": "AUDIT_EVENT",
            "eventId": event_id,
            "eventType": request.eventType,
            "module": request.module,
            "userId": request.userId,
            "description": request.description,
            "status": request.status,
            "metadata": request.metadata or {},
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }
        
        block = create_block(audit_event)
        
        return {
            "eventId": event_id,
            "blockHash": block["hash"],
            "blockHeight": block["index"],
            "timestamp": block["timestamp"]
        }
    except Exception as e:
        logger.error(f"Failed to add audit event: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/audit/events")
async def get_audit_events(
    fromDate: Optional[str] = None,
    toDate: Optional[str] = None,
    module: Optional[str] = None,
    eventType: Optional[str] = None
):
    """Query audit events from KoreChain"""
    events = []
    for block in blockchain_store["blocks"]:
        if block["data"].get("type") == "AUDIT_EVENT":
            event = block["data"]
            # Apply filters
            if module and event.get("module") != module:
                continue
            if eventType and event.get("eventType") != eventType:
                continue
            events.append({
                **event,
                "blockHash": block["hash"],
                "blockHeight": block["index"]
            })
    
    return {"events": events, "count": len(events)}


if __name__ == "__main__":
    port = int(os.getenv("PORT", "8080"))
    logger.info(f"Starting KoreChain API Service on port {port}")
    run(app, host="0.0.0.0", port=port)
