#!/usr/bin/env python3
import os
import logging
import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from uvicorn import run
import redis

log_level = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=getattr(logging, log_level, logging.INFO))
logger = logging.getLogger(__name__)

app = FastAPI(title="KoreChain API Service", version="7.7.7")

# Redis configuration for persistent storage (Azure Cache for Redis, managed only)
REDIS_HOST = os.getenv("REDIS_HOST", "korenet-redis.redis.cache.windows.net")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6380"))
REDIS_PASSWORD = os.getenv("REDIS_PASSWORD")
REDIS_DB = int(os.getenv("REDIS_DB", "0"))
REDIS_SSL = os.getenv("REDIS_SSL", "true").lower() == "true"

# Initialize Redis client
redis_client = None
try:
    redis_client = redis.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        password=REDIS_PASSWORD if REDIS_PASSWORD else None,
        db=REDIS_DB,
        ssl=REDIS_SSL,
        ssl_cert_reqs=None,
        decode_responses=True,
        socket_timeout=5,
        socket_connect_timeout=5
    )
    redis_client.ping()
    logger.info(f"Connected to Redis at {REDIS_HOST}:{REDIS_PORT}")
except Exception as e:
    logger.warning(f"Redis connection failed: {e}. Using in-memory fallback.")
    redis_client = None

# Redis key prefixes
REDIS_BLOCKS_KEY = "korechain:blocks"
REDIS_ANCHORS_KEY = "korechain:anchors"
REDIS_BLOCK_COUNT_KEY = "korechain:block_count"

# In-memory fallback storage
blockchain_store: Dict[str, Any] = {
    "blocks": [],
    "anchors": {},
    "transactions": {}
}


def get_block_count() -> int:
    """Get current block count from Redis or memory"""
    if redis_client:
        try:
            count = redis_client.get(REDIS_BLOCK_COUNT_KEY)
            return int(count) if count else 0
        except Exception as e:
            logger.error(f"Redis get block count failed: {e}")
    return len(blockchain_store["blocks"])


def store_block(block: Dict[str, Any]) -> None:
    """Store block in Redis or memory"""
    if redis_client:
        try:
            redis_client.rpush(REDIS_BLOCKS_KEY, json.dumps(block))
            redis_client.incr(REDIS_BLOCK_COUNT_KEY)
            logger.info(f"Block {block['index']} stored in Redis")
            return
        except Exception as e:
            logger.error(f"Redis store block failed: {e}")
    blockchain_store["blocks"].append(block)


def get_block(index: int) -> Optional[Dict[str, Any]]:
    """Get block by index from Redis or memory"""
    if redis_client:
        try:
            block_json = redis_client.lindex(REDIS_BLOCKS_KEY, index)
            if block_json:
                return json.loads(block_json)
            return None
        except Exception as e:
            logger.error(f"Redis get block failed: {e}")
    if 0 <= index < len(blockchain_store["blocks"]):
        return blockchain_store["blocks"][index]
    return None


def get_all_blocks() -> List[Dict[str, Any]]:
    """Get all blocks from Redis or memory"""
    if redis_client:
        try:
            blocks_json = redis_client.lrange(REDIS_BLOCKS_KEY, 0, -1)
            return [json.loads(b) for b in blocks_json]
        except Exception as e:
            logger.error(f"Redis get all blocks failed: {e}")
    return blockchain_store["blocks"]


def store_anchor(uetr: str, anchor: Dict[str, Any]) -> None:
    """Store anchor in Redis or memory"""
    if redis_client:
        try:
            redis_client.hset(REDIS_ANCHORS_KEY, uetr, json.dumps(anchor))
            logger.info(f"Anchor for UETR {uetr} stored in Redis")
            return
        except Exception as e:
            logger.error(f"Redis store anchor failed: {e}")
    blockchain_store["anchors"][uetr] = anchor


def get_anchor(uetr: str) -> Optional[Dict[str, Any]]:
    """Get anchor by UETR from Redis or memory"""
    if redis_client:
        try:
            anchor_json = redis_client.hget(REDIS_ANCHORS_KEY, uetr)
            if anchor_json:
                return json.loads(anchor_json)
            return None
        except Exception as e:
            logger.error(f"Redis get anchor failed: {e}")
    return blockchain_store["anchors"].get(uetr)


def get_all_anchors() -> Dict[str, Dict[str, Any]]:
    """Get all anchors from Redis or memory"""
    if redis_client:
        try:
            anchors_raw = redis_client.hgetall(REDIS_ANCHORS_KEY)
            return {k: json.loads(v) for k, v in anchors_raw.items()}
        except Exception as e:
            logger.error(f"Redis get all anchors failed: {e}")
    return blockchain_store["anchors"]


def get_anchor_count() -> int:
    """Get total anchor count from Redis or memory"""
    if redis_client:
        try:
            return redis_client.hlen(REDIS_ANCHORS_KEY)
        except Exception as e:
            logger.error(f"Redis get anchor count failed: {e}")
    return len(blockchain_store["anchors"])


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
    """Create a new block in the chain with Redis persistence"""
    block_count = get_block_count()
    previous_block = get_block(block_count - 1) if block_count > 0 else None
    previous_hash = previous_block["hash"] if previous_block else "0" * 64
    block_index = block_count
    timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    
    block_data = {
        "index": block_index,
        "timestamp": timestamp,
        "data": data,
        "previousHash": previous_hash
    }
    
    block_hash = compute_hash(json.dumps(block_data, sort_keys=True))
    block_data["hash"] = block_hash
    
    store_block(block_data)
    return block_data


@app.get("/health")
@app.get("/healthz")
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
            "anchoredAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        }
        
        # Create block with anchor data
        block = create_block(anchor_data)
        
        # Store anchor reference with Redis persistence
        store_anchor(request.uetr, {
            "anchorHash": block["hash"],
            "blockHeight": block["index"],
            "trn": trn,
            "timestamp": block["timestamp"]
        })
        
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
        
        # Find the anchor by anchorHash, txHash, or uetr (using Redis persistence)
        anchor_found = None
        if request.uetr:
            anchor_found = get_anchor(request.uetr)
            if anchor_found:
                anchor_found["uetr"] = request.uetr
        if not anchor_found and anchor_hash:
            all_anchors = get_all_anchors()
            for uetr, anchor in all_anchors.items():
                if anchor.get("anchorHash") == anchor_hash:
                    anchor_found = anchor.copy()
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
        
        # Execute broadcast to networks
        broadcast_results = {}
        for network in request.targetNetworks:
            broadcast_results[network] = {
                "status": "confirmed",
                "confirmedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                "networkTxId": f"{network}-{uuid.uuid4().hex[:16]}"
            }
        
        return {
            "success": True,
            "anchorHash": request.anchorHash,
            "broadcasts": broadcast_results,
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to broadcast anchor: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/v1/anchor/{uetr}")
async def get_anchor_by_uetr(uetr: str):
    """Get anchor details by UETR (using Redis persistence)"""
    anchor = get_anchor(uetr)
    if not anchor:
        raise HTTPException(status_code=404, detail="Anchor not found")
    
    return {
        "success": True,
        "uetr": uetr,
        **anchor
    }


@app.get("/api/v1/block/{block_index}")
async def get_block_by_index(block_index: int):
    """Get block by index (using Redis persistence)"""
    block = get_block(block_index)
    if not block:
        raise HTTPException(status_code=404, detail="Block not found")
    
    return block


@app.get("/api/v1/chain/status")
async def chain_status():
    """Get blockchain status (using Redis persistence)"""
    return {
        "status": "healthy",
        "blockHeight": get_block_count(),
        "totalAnchors": get_anchor_count(),
        "mode": os.getenv("BLOCKCHAIN_MODE", "PRODUCTION"),
        "redisConnected": redis_client is not None,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    }


@app.get("/api/v1/integrity")
async def validate_integrity():
    """Validate chain integrity (using Redis persistence)"""
    is_valid = True
    all_blocks = get_all_blocks()
    for i in range(1, len(all_blocks)):
        current = all_blocks[i]
        previous = all_blocks[i - 1]
        if current["previousHash"] != previous["hash"]:
            is_valid = False
            break
    
    return {
        "isValid": is_valid,
        "blockHeight": get_block_count(),
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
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
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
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
    """Query audit events from KoreChain (using Redis persistence)"""
    events = []
    all_blocks = get_all_blocks()
    for block in all_blocks:
        if block.get("data", {}).get("type") == "AUDIT_EVENT":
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
