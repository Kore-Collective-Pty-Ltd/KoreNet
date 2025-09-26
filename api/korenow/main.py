"""
KoreNow Real-time Financial Messaging API
FastAPI Implementation
"""

from datetime import datetime, timezone
from decimal import Decimal
from typing import Dict, List, Optional, Any
from uuid import uuid4
import logging
import asyncio
from enum import Enum

from fastapi import FastAPI, HTTPException, Header, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field, validator
import uvicorn

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="KoreNow API",
    description="Real-time Financial Messaging and Settlement API",
    version="2024.1",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://korenow.com", "https://*.korenow.com"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["api.korenow.com", "staging.korenow.com", "localhost"]
)

# Enums
class MessageType(str, Enum):
    PACS_008 = "pacs.008"
    PACS_009 = "pacs.009" 
    PAIN_001 = "pain.001"
    CAMT_054 = "camt.054"

class Priority(str, Enum):
    HIGH = "HIGH"
    NORMAL = "NORMAL"
    LOW = "LOW"

class MessageStatus(str, Enum):
    SENT = "SENT"
    DELIVERED = "DELIVERED"
    PROCESSED = "PROCESSED"
    FAILED = "FAILED"
    ACKNOWLEDGED = "ACKNOWLEDGED"

class SettlementMethod(str, Enum):
    RTGS = "RTGS"
    ACH = "ACH"
    BLOCKCHAIN = "BLOCKCHAIN"

class SettlementStatus(str, Enum):
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    PENDING = "PENDING"

class RateType(str, Enum):
    SPOT = "SPOT"
    MID = "MID"
    BID = "BID"
    ASK = "ASK"

class PaymentNetwork(str, Enum):
    SWIFT = "SWIFT"
    RTGS = "RTGS"
    ACH = "ACH"
    BLOCKCHAIN = "BLOCKCHAIN"

class AlertType(str, Enum):
    FRAUD = "FRAUD"
    SYSTEM = "SYSTEM"
    PERFORMANCE = "PERFORMANCE"
    SECURITY = "SECURITY"

class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"

class AlertStatus(str, Enum):
    ACTIVE = "ACTIVE"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"

# Request/Response Models
class MessageRequest(BaseModel):
    message_type: MessageType
    sender: str
    receiver: str
    content: Dict[str, Any]
    priority: Priority = Priority.NORMAL
    encryption: bool = True

class MessageResponse(BaseModel):
    message_id: str
    status: MessageStatus
    timestamp: datetime
    delivery_time: float = Field(description="Delivery time in milliseconds")

class MessageStatusResponse(BaseModel):
    message_id: str
    status: MessageStatus
    timestamps: Dict[str, Optional[datetime]]
    error: Optional[str] = None

class InstantSettlementRequest(BaseModel):
    transaction_id: str
    amount: Decimal
    currency: str
    sender_account: str
    receiver_account: str
    settlement_method: SettlementMethod = SettlementMethod.RTGS

class InstantSettlementResponse(BaseModel):
    settlement_id: str
    transaction_id: str
    status: SettlementStatus
    settlement_time: float = Field(description="Settlement time in milliseconds")
    confirmation_number: str
    blockchain_hash: Optional[str] = None
    timestamp: datetime

class FXRatesResponse(BaseModel):
    from_currency: str
    to_currency: str
    rate: Decimal
    bid: Decimal
    ask: Decimal
    timestamp: datetime
    source: str

class CurrencyConversionRequest(BaseModel):
    amount: Decimal
    from_currency: str
    to_currency: str
    rate_type: RateType = RateType.MID

class CurrencyConversionResponse(BaseModel):
    original_amount: Decimal
    original_currency: str
    converted_amount: Decimal
    converted_currency: str
    exchange_rate: Decimal
    timestamp: datetime

class RoutingRequest(BaseModel):
    amount: Decimal
    currency: str
    destination_country: str
    sender_bank: str
    receiver_bank: str
    priority: str = "STANDARD"

class PaymentRoute(BaseModel):
    route_id: str
    network: PaymentNetwork
    intermediary_banks: List[str]
    estimated_time: str
    cost: Decimal
    reliability_score: Decimal

class RoutingResponse(BaseModel):
    routing_id: str
    recommended_route: PaymentRoute
    alternative_routes: List[PaymentRoute]
    estimated_time: str
    estimated_cost: Decimal

class Alert(BaseModel):
    alert_id: str
    type: AlertType
    severity: Severity
    message: str
    timestamp: datetime
    status: AlertStatus

class AlertsResponse(BaseModel):
    alerts: List[Alert]
    total_count: int

class RealtimeMetricsResponse(BaseModel):
    timestamp: datetime
    transactions_per_second: float
    average_response_time: float
    success_rate: Decimal
    active_connections: int
    queue_depth: int
    system_load: float

# In-memory storage for demo purposes
messages_store: Dict[str, Dict] = {}
settlements_store: Dict[str, Dict] = {}
fx_rates_cache: Dict[str, FXRatesResponse] = {}
alerts_store: List[Alert] = []

# Authentication
async def verify_api_key(x_api_key: str = Header(...)):
    """Verify API key authentication"""
    valid_keys = {
        "korenow_test_key_123": "test",
        "korenow_prod_key_456": "production"
    }
    
    if x_api_key not in valid_keys:
        raise HTTPException(
            status_code=401,
            detail="Invalid API key"
        )
    
    return {"api_key": x_api_key, "environment": valid_keys[x_api_key]}

# Background tasks
async def process_message_async(message_id: str, message_data: Dict):
    """Background task to process message"""
    await asyncio.sleep(0.1)  # Simulate processing time
    
    # Update message status
    if message_id in messages_store:
        messages_store[message_id]["status"] = MessageStatus.PROCESSED
        messages_store[message_id]["timestamps"]["processed"] = datetime.now(timezone.utc)
        
    logger.info(f"Message {message_id} processed successfully")

async def settle_transaction_async(settlement_id: str, settlement_data: Dict):
    """Background task to settle transaction"""
    await asyncio.sleep(0.05)  # Simulate instant settlement
    
    # Update settlement status
    if settlement_id in settlements_store:
        settlements_store[settlement_id]["status"] = SettlementStatus.COMPLETED
        settlements_store[settlement_id]["completion_time"] = datetime.now(timezone.utc)
        
    logger.info(f"Settlement {settlement_id} completed")

# API Routes

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "service": "KoreNow API",
        "version": "2024.1",
        "status": "operational",
        "timestamp": datetime.now(timezone.utc)
    }

@app.get("/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc),
        "services": {
            "messaging": "operational",
            "settlement": "operational",
            "fx": "operational",
            "routing": "operational",
            "monitoring": "operational"
        }
    }

# Messaging Endpoints
@app.post("/v1/messages/send", response_model=MessageResponse)
async def send_message(
    request: MessageRequest,
    background_tasks: BackgroundTasks,
    auth: Dict = Depends(verify_api_key)
):
    """Send financial message"""
    message_id = str(uuid4())
    timestamp = datetime.now(timezone.utc)
    
    # Store message
    message_data = {
        "message_id": message_id,
        "message_type": request.message_type,
        "sender": request.sender,
        "receiver": request.receiver,
        "content": request.content,
        "priority": request.priority,
        "encryption": request.encryption,
        "status": MessageStatus.SENT,
        "timestamps": {
            "sent": timestamp,
            "delivered": None,
            "processed": None
        },
        "created_by": auth["environment"]
    }
    
    messages_store[message_id] = message_data
    
    # Schedule background processing
    background_tasks.add_task(process_message_async, message_id, message_data)
    
    # Simulate delivery time based on priority
    delivery_time = 50.0 if request.priority == Priority.HIGH else 100.0
    
    logger.info(f"Message {message_id} sent from {request.sender} to {request.receiver}")
    
    return MessageResponse(
        message_id=message_id,
        status=MessageStatus.SENT,
        timestamp=timestamp,
        delivery_time=delivery_time
    )

@app.get("/v1/messages/{message_id}/status", response_model=MessageStatusResponse)
async def get_message_status(
    message_id: str,
    auth: Dict = Depends(verify_api_key)
):
    """Get message status"""
    if message_id not in messages_store:
        raise HTTPException(
            status_code=404,
            detail="Message not found"
        )
    
    message_data = messages_store[message_id]
    
    return MessageStatusResponse(
        message_id=message_id,
        status=message_data["status"],
        timestamps=message_data["timestamps"],
        error=message_data.get("error")
    )

# Settlement Endpoints
@app.post("/v1/settlement/instant", response_model=InstantSettlementResponse)
async def instant_settlement(
    request: InstantSettlementRequest,
    background_tasks: BackgroundTasks,
    auth: Dict = Depends(verify_api_key)
):
    """Process instant settlement"""
    settlement_id = str(uuid4())
    timestamp = datetime.now(timezone.utc)
    
    # Generate confirmation number and blockchain hash
    confirmation_number = f"KN{timestamp.strftime('%Y%m%d')}{settlement_id[:8].upper()}"
    blockchain_hash = f"0x{uuid4().hex}" if request.settlement_method == SettlementMethod.BLOCKCHAIN else None
    
    # Store settlement
    settlement_data = {
        "settlement_id": settlement_id,
        "transaction_id": request.transaction_id,
        "amount": request.amount,
        "currency": request.currency,
        "sender_account": request.sender_account,
        "receiver_account": request.receiver_account,
        "settlement_method": request.settlement_method,
        "status": SettlementStatus.PENDING,
        "confirmation_number": confirmation_number,
        "blockchain_hash": blockchain_hash,
        "timestamp": timestamp,
        "created_by": auth["environment"]
    }
    
    settlements_store[settlement_id] = settlement_data
    
    # Schedule background settlement
    background_tasks.add_task(settle_transaction_async, settlement_id, settlement_data)
    
    # Settlement time varies by method
    settlement_time = {
        SettlementMethod.BLOCKCHAIN: 25.0,
        SettlementMethod.RTGS: 100.0,
        SettlementMethod.ACH: 500.0
    }.get(request.settlement_method, 100.0)
    
    logger.info(f"Instant settlement {settlement_id} initiated for transaction {request.transaction_id}")
    
    return InstantSettlementResponse(
        settlement_id=settlement_id,
        transaction_id=request.transaction_id,
        status=SettlementStatus.PENDING,
        settlement_time=settlement_time,
        confirmation_number=confirmation_number,
        blockchain_hash=blockchain_hash,
        timestamp=timestamp
    )

# FX Endpoints
@app.get("/v1/fx/rates", response_model=FXRatesResponse)
async def get_fx_rates(
    from_currency: str,
    to_currency: str,
    auth: Dict = Depends(verify_api_key)
):
    """Get real-time FX rates"""
    cache_key = f"{from_currency}_{to_currency}"
    
    # Check cache first
    if cache_key in fx_rates_cache:
        cached_rate = fx_rates_cache[cache_key]
        # Use cached if less than 5 seconds old
        if (datetime.now(timezone.utc) - cached_rate.timestamp).total_seconds() < 5:
            return cached_rate
    
    # Simulate real-time FX rates
    base_rate = {
        "USD_EUR": Decimal("0.85"),
        "EUR_USD": Decimal("1.18"),
        "USD_GBP": Decimal("0.73"),
        "GBP_USD": Decimal("1.37"),
        "USD_JPY": Decimal("110.25"),
        "JPY_USD": Decimal("0.009")
    }.get(f"{from_currency}_{to_currency}", Decimal("1.0"))
    
    # Add small random variation
    import random
    variation = Decimal(str(random.uniform(-0.001, 0.001)))
    rate = base_rate + variation
    
    fx_response = FXRatesResponse(
        from_currency=from_currency,
        to_currency=to_currency,
        rate=rate,
        bid=rate - Decimal("0.0005"),
        ask=rate + Decimal("0.0005"),
        timestamp=datetime.now(timezone.utc),
        source="KoreNow FX Engine"
    )
    
    # Cache the rate
    fx_rates_cache[cache_key] = fx_response
    
    logger.info(f"FX rate retrieved: {from_currency}/{to_currency} = {rate}")
    
    return fx_response

@app.post("/v1/fx/convert", response_model=CurrencyConversionResponse)
async def convert_currency(
    request: CurrencyConversionRequest,
    auth: Dict = Depends(verify_api_key)
):
    """Convert currency"""
    # Get current FX rate
    fx_rate_response = await get_fx_rates(
        request.from_currency,
        request.to_currency,
        auth
    )
    
    # Select rate based on rate_type
    exchange_rate = {
        RateType.SPOT: fx_rate_response.rate,
        RateType.MID: fx_rate_response.rate,
        RateType.BID: fx_rate_response.bid,
        RateType.ASK: fx_rate_response.ask
    }.get(request.rate_type, fx_rate_response.rate)
    
    # Calculate converted amount
    converted_amount = request.amount * exchange_rate
    
    logger.info(f"Currency conversion: {request.amount} {request.from_currency} = {converted_amount} {request.to_currency}")
    
    return CurrencyConversionResponse(
        original_amount=request.amount,
        original_currency=request.from_currency,
        converted_amount=converted_amount,
        converted_currency=request.to_currency,
        exchange_rate=exchange_rate,
        timestamp=datetime.now(timezone.utc)
    )

# Routing Endpoints
@app.post("/v1/routing/route", response_model=RoutingResponse)
async def route_payment(
    request: RoutingRequest,
    auth: Dict = Depends(verify_api_key)
):
    """Route payment"""
    routing_id = str(uuid4())
    
    # Generate routing options based on destination
    routes = []
    
    # SWIFT route (standard)
    swift_route = PaymentRoute(
        route_id=str(uuid4()),
        network=PaymentNetwork.SWIFT,
        intermediary_banks=["SWIFT_HUB_NYC", "SWIFT_HUB_LON"],
        estimated_time="2-4 hours",
        cost=Decimal("25.00"),
        reliability_score=Decimal("0.98")
    )
    routes.append(swift_route)
    
    # RTGS route (faster)
    rtgs_route = PaymentRoute(
        route_id=str(uuid4()),
        network=PaymentNetwork.RTGS,
        intermediary_banks=["CENTRAL_BANK"],
        estimated_time="30 minutes",
        cost=Decimal("50.00"),
        reliability_score=Decimal("0.99")
    )
    routes.append(rtgs_route)
    
    # Blockchain route (fastest for large amounts)
    if request.amount >= 10000:
        blockchain_route = PaymentRoute(
            route_id=str(uuid4()),
            network=PaymentNetwork.BLOCKCHAIN,
            intermediary_banks=[],
            estimated_time="5 minutes",
            cost=Decimal("5.00"),
            reliability_score=Decimal("0.95")
        )
        routes.append(blockchain_route)
    
    # Select recommended route based on priority and amount
    if request.priority == "INSTANT":
        recommended = blockchain_route if request.amount >= 10000 else rtgs_route
    else:
        recommended = swift_route
    
    alternatives = [r for r in routes if r.route_id != recommended.route_id]
    
    logger.info(f"Payment routing calculated for {request.amount} {request.currency} to {request.destination_country}")
    
    return RoutingResponse(
        routing_id=routing_id,
        recommended_route=recommended,
        alternative_routes=alternatives,
        estimated_time=recommended.estimated_time,
        estimated_cost=recommended.cost
    )

# Monitoring Endpoints
@app.get("/v1/monitoring/alerts", response_model=AlertsResponse)
async def get_alerts(
    auth: Dict = Depends(verify_api_key)
):
    """Get real-time alerts"""
    # Generate some sample alerts
    sample_alerts = [
        Alert(
            alert_id=str(uuid4()),
            type=AlertType.PERFORMANCE,
            severity=Severity.MEDIUM,
            message="Response time above threshold on settlement service",
            timestamp=datetime.now(timezone.utc),
            status=AlertStatus.ACTIVE
        ),
        Alert(
            alert_id=str(uuid4()),
            type=AlertType.SECURITY,
            severity=Severity.HIGH,
            message="Multiple failed authentication attempts detected",
            timestamp=datetime.now(timezone.utc),
            status=AlertStatus.ACKNOWLEDGED
        )
    ]
    
    return AlertsResponse(
        alerts=sample_alerts,
        total_count=len(sample_alerts)
    )

@app.get("/v1/monitoring/metrics", response_model=RealtimeMetricsResponse)
async def get_realtime_metrics(
    auth: Dict = Depends(verify_api_key)
):
    """Get real-time metrics"""
    import random
    
    # Generate realistic metrics
    return RealtimeMetricsResponse(
        timestamp=datetime.now(timezone.utc),
        transactions_per_second=round(random.uniform(50, 200), 2),
        average_response_time=round(random.uniform(25, 100), 2),
        success_rate=Decimal(str(round(random.uniform(0.95, 0.999), 3))),
        active_connections=random.randint(100, 500),
        queue_depth=random.randint(0, 50),
        system_load=round(random.uniform(0.1, 0.8), 2)
    )

# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    logger.error(f"HTTP {exc.status_code}: {exc.detail}")
    return {"error": exc.detail, "status_code": exc.status_code}

@app.exception_handler(ValueError)
async def value_error_handler(request, exc):
    logger.error(f"Value error: {str(exc)}")
    return {"error": "Invalid request data", "status_code": 400}

# Startup event
@app.on_event("startup")
async def startup_event():
    logger.info("KoreNow API starting up...")
    logger.info("Real-time financial messaging system initialized")

# Shutdown event  
@app.on_event("shutdown")
async def shutdown_event():
    logger.info("KoreNow API shutting down...")

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )