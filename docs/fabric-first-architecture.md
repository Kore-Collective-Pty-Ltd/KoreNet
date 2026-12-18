# KoreNet Fabric-First Microservice Architecture

## 🚀 **Architecture Overview**

The KoreNet platform implements a **Fabric-First Architecture** where **all microservice communication is routed through Hyperledger Fabric channels**. Traditional APIs serve only as external interfaces and fallback mechanisms when Fabric is unavailable.

## 📐 **Design Principles**

### **1. Fabric as Primary Communication Layer**
```
┌─────────────────┐    ┌──────────────────────┐    ┌─────────────────┐
│   Microservice  │    │  Hyperledger Fabric  │    │   Microservice  │
│       A         │◄──►│     Channels         │◄──►│       B         │
└─────────────────┘    └──────────────────────┘    └─────────────────┘
         │                        │                         │
         │                        │                         │
    ┌─────────┐              ┌──────────┐              ┌─────────┐
    │   API   │              │  Events  │              │   API   │
    │(External│              │ & Audit  │              │(External│
    │  Only)  │              │  Trail   │              │  Only)  │
    └─────────┘              └──────────┘              └─────────┘
```

### **2. Communication Flow**
1. **Primary Path**: Microservice A → Fabric Channel → Microservice B
2. **Fallback Path**: External Client → API → Direct Database (when Fabric unavailable)
3. **Audit Trail**: All communication logged immutably in Fabric ledger

### **3. Channel Architecture**
- **`microservice-comm`**: Primary inter-service communication
- **`transaction-channel`**: Transaction processing services
- **`settlement-channel`**: Settlement processing services  
- **`compliance-channel`**: Compliance and audit services
- **`notification-channel`**: Service events and notifications
- **`krpt-channel`**: KRPT automation and triggers

## 🔧 **Implementation Details**

### **Service Registration**
Every microservice registers itself with the Fabric network:
```python
# Microservice startup
await fabric_channel_manager.invoke_microservice_function(
    'service-registry',
    'register_service',
    [json.dumps({
        'service_name': 'database-service',
        'version': '1.0.0',
        'capabilities': ['transactions', 'settlements', 'compliance'],
        'endpoints': ['CreateTransaction', 'ProcessSettlement']
    })]
)
```

### **Inter-Service Communication**
Services communicate through Fabric events and transactions:
```python
# Service A calling Service B
result = await fabric_channel_manager.invoke_microservice_function(
    target_service='payment-service',
    function='process_payment',
    args=[payment_data],
    channel='transaction-channel'
)
```

### **Event-Driven Architecture**
Services publish and subscribe to Fabric events:
```python
# Publishing service event
await fabric_channel_manager.publish_service_event(
    'transaction_completed',
    {
        'transaction_id': 'tx-123',
        'amount': '1000.00',
        'status': 'completed'
    },
    channel='notification-channel'
)
```

## 🏗 **Microservice Structure**

### **Fabric-First Database Service**
```python
class KoreNetFabricDatabaseService:
    def __init__(self):
        # Fabric components (primary)
        self.fabric_gateway = None
        self.fabric_channel_manager = None
        
        # Traditional components (fallback)
        self.redis_pool = None
        self.pg_pool = None
        
    async def CreateTransaction(self, request, context):
        """External API - routes through Fabric if available"""
        if self.fabric_gateway:
            # Route through Fabric (primary path)
            return await self._fabric_create_transaction(request)
        else:
            # Fallback to direct processing
            return await self._fallback_create_transaction(request)
```

### **Channel Manager**
```python
class FabricChannelManager:
    """Manages all Fabric channels for microservice communication"""
    
    async def invoke_microservice_function(self, target_service, function, args):
        """Route function calls through Fabric channels"""
        contract = self.contracts['microservice-comm']
        
        payload = {
            'target_service': target_service,
            'function': function,
            'args': args,
            'request_id': str(uuid.uuid4())
        }
        
        result = await contract.submit_transaction('InvokeMicroservice', json.dumps(payload))
        return json.loads(result.decode('utf-8'))
```

## 🔐 **Security & Audit**

### **Immutable Audit Trail**
All microservice communications are recorded in Fabric ledger:
```javascript
// Chaincode records every interaction
{
  "request_id": "req-12345",
  "source_service": "api-gateway",
  "target_service": "database-service", 
  "function": "create_transaction",
  "timestamp": "2025-09-24T10:30:00Z",
  "status": "completed"
}
```

### **Identity & Access Control**
- Services authenticate using Fabric certificates
- MSP (Membership Service Provider) controls access
- Channel-based isolation for different service types

### **Non-Repudiation**
- All service calls are cryptographically signed
- Immutable record of who called what, when
- Compliance-ready audit trails

## ⚡ **Performance Benefits**

### **Service Discovery**
- Fabric provides built-in service registry
- Dynamic discovery of available services
- Load balancing based on service health

### **Event-Driven Scalability**
- Asynchronous event processing
- Services scale independently
- No tight coupling between services

### **Resilience**
- Byzantine fault tolerance from Fabric
- Automatic failover between peers
- Service calls survive individual node failures

## 🔄 **Operational Workflows**

### **1. Transaction Processing Flow**
```
Client API Request
       ↓
Database Service (Fabric Check)
       ↓
Fabric Channel: microservice-comm
       ↓
Transaction Channel Processing
       ↓
Settlement Service (via Fabric)
       ↓
Compliance Service (via Fabric)
       ↓
Notification Events (via Fabric)
       ↓
Response to Client
```

### **2. KRPT Trigger Flow**
```
Settlement Created
       ↓
Fabric Event: settlement_ready
       ↓
KRPT Channel Processing
       ↓
Trigger Evaluation (via Fabric)
       ↓
Action Execution (via Fabric)
       ↓
Audit Record (in Fabric Ledger)
```

### **3. Compliance Workflow**
```
Transaction Request
       ↓
Compliance Check (via Fabric)
       ↓
Risk Assessment (via Fabric)
       ↓
Decision Recorded (in Fabric)
       ↓
Transaction Processing (if approved)
```

## 📊 **Monitoring & Observability**

### **Fabric-Specific Metrics**
- `korenet_fabric_operations_total`: Total Fabric operations
- `korenet_microservice_calls_total`: Inter-service calls via Fabric
- `korenet_fabric_events_total`: Service events published
- `korenet_api_fallbacks_total`: Fallback API usage

### **Service Health**
- Fabric network connectivity status
- Channel-specific health metrics
- Service registration status
- Event processing latency

## 🚀 **Deployment Architecture**

### **Kubernetes Integration**
```yaml
# Fabric-first database service
spec:
  containers:
  - name: database-service
    image: korenet/fabric-first-database-service:1.0.0
    env:
    - name: FABRIC_FIRST_MODE
      value: "true"
    - name: FABRIC_NETWORK_CONFIG
      value: "/etc/fabric/network-config.yaml"
    volumeMounts:
    - name: fabric-config
      mountPath: /etc/fabric
    - name: fabric-certs
      mountPath: /etc/fabric/certs
```

### **Fabric Network Components**
```
┌─────────────────────────────────────────────────────────┐
│                    Fabric Network                       │
│                                                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐      │
│  │   Orderer   │  │   Orderer   │  │   Orderer   │      │
│  │      0      │  │      1      │  │      2      │      │
│  └─────────────┘  └─────────────┘  └─────────────┘      │
│                                                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐      │
│  │    Peer     │  │    Peer     │  │    Peer     │      │
│  │      0      │  │      1      │  │      2      │      │
│  └─────────────┘  └─────────────┘  └─────────────┘      │
│                                                         │
│              ┌─────────────────┐                        │
│              │       CA        │                        │
│              │   Certificate   │                        │
│              │   Authority     │                        │
│              └─────────────────┘                        │
└─────────────────────────────────────────────────────────┘
```

## 🔧 **Configuration**

### **Network Configuration**
- **Channels**: 6 specialized channels for different service types
- **Peers**: 3 peers for fault tolerance and load distribution
- **Orderers**: 3 orderers for consensus and transaction ordering
- **CA**: Single certificate authority for identity management

### **Service Configuration**
```yaml
FABRIC_FIRST_MODE: "true"
FABRIC_PRIMARY_CHANNEL: "microservice-comm"
MICROSERVICE_REGISTRY_ENABLED: "true" 
API_FALLBACK_ENABLED: "true"
FABRIC_CONNECTION_TIMEOUT: "30"
```

## 🎯 **Benefits Summary**

### **Business Benefits**
✅ **Immutable Audit Trail**: Complete transaction history  
✅ **Regulatory Compliance**: Built-in compliance workflows  
✅ **Non-Repudiation**: Cryptographic proof of all actions  
✅ **Service Transparency**: Full visibility into inter-service calls  

### **Technical Benefits**
✅ **Decentralized Architecture**: No single point of failure  
✅ **Event-Driven Scalability**: Services scale independently  
✅ **Byzantine Fault Tolerance**: Survives malicious actors  
✅ **Service Discovery**: Built-in service registry and discovery  

### **Operational Benefits**
✅ **Simplified Debugging**: Complete call traces in ledger  
✅ **Performance Monitoring**: Rich metrics from Fabric events  
✅ **Zero-Trust Security**: Cryptographic verification of all calls  
✅ **Disaster Recovery**: Distributed ledger survives outages  

## 🔮 **Future Enhancements**

1. **Smart Contract Automation**: Automated business logic execution
2. **Cross-Chain Integration**: Connect multiple blockchain networks  
3. **Machine Learning Integration**: AI-driven service orchestration
4. **Real-Time Analytics**: Stream processing of Fabric events
5. **Multi-Tenant Isolation**: Channel-per-tenant architecture

---

This Fabric-first architecture transforms KoreNet from a traditional microservice platform into a **decentralized, auditable, and resilient financial services ecosystem** where every interaction is cryptographically verified and permanently recorded.