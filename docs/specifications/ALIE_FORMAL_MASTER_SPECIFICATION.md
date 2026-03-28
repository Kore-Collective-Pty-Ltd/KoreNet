# ALIE FORMAL MASTER SPECIFICATION

**Autonomous Liquidity Intelligence Engine**

Version: 1.0.0  
Classification: INSTITUTIONAL-GRADE  
Status: FORMAL SPECIFICATION  
Date: 2026-02-14  
Document ID: ALIE-SPEC-2026-001  

---

## 1. SYSTEM PURPOSE

### 1.1 Purpose Statement

ALIE (Autonomous Liquidity Intelligence Engine) provides deterministic, policy-governed liquidity intelligence, routing, and execution authorization across fiat and digital asset rails including SWIFT, Fedwire, SEPA, TARGET2, ACH, RTGS, and Blockchain (EVM and non-EVM networks). ALIE consumes events, evaluates policies, issues decisions, and coordinates execution with explicit risk controls, traceability, and formal safety properties.

### 1.2 Objectives

- Optimize liquidity routing subject to hard guardrails and regulatory constraints
- Enforce model-risk-governed decisions with formally specified invariants
- Provide auditable, replayable, and deterministic decision and execution flows
- Integrate with KoreNet services (Fabric.Data, KoreSettlement, KoreGuard, Sentinel) and external infrastructures

### 1.3 Non-functional Requirements

- Determinism
- Auditability
- Verifiability
- Safety
- Liveness under bounded faults
- Minimal attack surface
- Strong cryptographic assurances
- SOC2/ISO-aligned controls

---

## 2. FORMAL DEFINITIONS

### 2.1 Universe

| Symbol | Definition |
|--------|------------|
| E | Set of events |
| S | Set of system states |
| D | Set of decisions |
| P | Set of policies |
| M | Messages |
| T | Time domain (UTC seconds) |
| K | Cryptographic keys |
| U | Actors (services/humans) |
| R | Rails ∈ {SWIFT, FEDWIRE, SEPA, TARGET2, ACH, RTGS, BLOCKCHAIN} |
| V | Vaults |
| X | Executions |
| G | Guardrails |
| L | Limits |
| I | Idempotency keys (UUIDv4 128-bit) |
| Cfg | Configuration states |

### 2.2 State Machine Tuple

⟨S, s₀, Σ, δ, F⟩

Where:
- s₀ ∈ S is the initial state
- Σ is the input alphabet
- δ: S × Σ → S is the transition function
- F ⊂ S is the set of terminal states

### 2.3 Determinism

```
∀ s ∈ S, e ∈ Σ: δ(s, e) is a singleton
```

No internal randomness permitted. Any stochastic model input must be canonical, timestamped, versioned, and (if randomness is used) seeded by a derivation from immutable context.

### 2.4 Event Envelope

```
e = ⟨eid, ts, type, partitionKey, payloadHash, payload, idemKey, sig⟩
```

### 2.5 Decision

```
d = ⟨did, ts, inputRef, action, obligations, expiry, version⟩
```

Where action ∈ {ALLOW, ALLOW_WITH_OBLIGATIONS, DENY, PAUSE, ROUTE, CANCEL}

### 2.6 Execution Command

```
x = ⟨xid, ts, dRef, rail, params, constraints⟩
```

### 2.7 Policy

p ∈ P is a function p: S × E → {true, false} with associated effect:

```
eff(p) ∈ {BLOCK, REQUIRE_OBLIGATION(o), LIMIT(l), ROUTE(r)}
```

### 2.8 Obligation

o is a deterministic, enforceable post-condition on system components.

### 2.9 Limit

```
L = ⟨scope, metric, bound, window, comparator⟩
```

With hard-stop enforcement.

### 2.10 Hash Function

```
H = SHA-256
H(payload) = 32-byte digest, hex-encoded lowercase
```

### 2.11 Signature

LICK HMAC-SHA256 over canonical JSON + timestamp.

Header fields:
- `x-lick-sig`
- `x-lick-ts`
- `x-lick-variant`

### 2.12 Idempotency

idemKey uniquely identifies semantic repeats; idempotency store TTL ≥ 24h.

### 2.13 Partition

By koreId or vaultId; consistent hashing maps to shards.

---

## 3. NOTATION

| Symbol | Meaning |
|--------|---------|
| ∀ | Universal quantifier |
| ∃ | Existential quantifier |
| ⇒ | Implication |
| ∧ | Conjunction |
| ∨ | Disjunction |
| ¬ | Negation |
| state_t | System state at time t |
| log(e) | Appends event e to immutable audit log |
| ack(m) | Acknowledges message m receipt |
| ⟦•⟧ | Canonicalization operator |
| ver(sig, k, m) | Returns true if signature valid under key k for message m |

---

## 4. TRUST MODEL

### 4.1 Trusted Components

- ALIE core binaries with verified checksums
- Keys in Azure Key Vault/HSM-backed or equivalent FIPS 140-3 module
- Time sources via NTP with monotonic clock
- Fabric.Data for persistence consistency

### 4.2 Partially Trusted Components

- External rails gateways (SWIFT, Fedwire, etc.) with TLS/mTLS
- Message bus (Azure Service Bus) under organizational control

### 4.3 Untrusted Components

- External clients
- Partner systems
- Public networks

---

## 5. ADVERSARY MODEL

### 5.1 Adversary Capabilities

- Network MITM (cannot break TLS1.3-AEAD)
- Replay of messages without secrets
- Message reordering/delay/drop in transit
- Insider with read-only access to logs
- Compromised client injecting malformed payloads

### 5.2 Adversary Non-Capabilities

- Breaking AES-256, SHA-256, HMAC-SHA256, TLS1.3 with modern ciphers
- Extracting secrets from HSM

---

## 6. SECURITY ASSUMPTIONS

- TLS1.3 enforced; HSTS enabled; no legacy ciphers
- HMAC keys never leave HSM/Key Vault in plaintext
- Strict allowlist egress to rails endpoints
- Verified dependency chain (SBOM, signature verification)

---

## 7. NON-ASSUMPTIONS

- No assumption of reliable network delivery
- No assumption of FIFO across partitions
- No assumption that external rails provide immediate finality/ACK

---

## 8. SYSTEM BOUNDARIES

### 8.1 In-Scope

- Decisioning
- Policy evaluation
- Risk/limit enforcement
- Execution command issuance
- Event ingestion/production
- Audit logging
- Idempotency
- Deduplication
- Replay
- Observability

### 8.2 Out-of-Scope

- Core banking ledger updates
- Settlement rails execution (delegated)
- Identity KYC data custody (delegated)
- Payment UI

---

## 9. ARCHITECTURAL MODEL

### 9.1 Components

| Component | Description |
|-----------|-------------|
| Ingestor | Validates and normalizes events |
| Policy Engine | Evaluates policies P on S × E |
| Authorization Logic (PEP/PDP) | Enforces limits/guardrails G and emits D |
| Decision Engine | Deterministic decision synthesis and conflict resolution |
| Execution Engine Adapter | Emits execution commands X to rails orchestrators |
| Event Bus Adapter | Azure Service Bus topic clients |
| Persistence | Fabric.Data EF-backed stores; idempotency store; audit log; state store |
| Telemetry | Metrics, traces, logs |
| Admin API | Configuration, versioning, governance interfaces |

### 9.2 Interactions

```
Ingestor → Policy Engine → Authorization → Decision Engine → Execution Adapter
```

All steps append audit entries and metrics.

---

## 10. COMPONENT TOPOLOGY

- Stateless services behind load balancers
- State in Fabric.Data and Key Vault
- Minimum 3 replicas for critical components (HA)
- Message Bus topics:
  - `alie.events.in`
  - `alie.decisions`
  - `alie.executions`
  - `alie.audit`

---

## 11. DATA FLOW GRAPH

```
External
    ↓
Ingestor (validate, dedupe)
    ↓
Policy Engine (evaluate)
    ↓
Authorization (enforce)
    ↓
Decision Engine (resolve)
    ↓
Execution Adapter
    ↓
Rails Orchestrators

Parallel flows:
├── Audit logs
├── Metrics
└── Notifications
```

---

## 12. STATE VARIABLES

| Variable | Description |
|----------|-------------|
| S.idem | Set of idempotency keys with TTL |
| S.policies | Active policy set with versions |
| S.limits | Active limit set with scopes |
| S.decisions[d.id] | Decision records |
| S.exec[x.id] | Execution records and statuses |
| S.offsets | Per-partition offsets for replay |
| S.config | Configuration snapshot (versioned) |
| S.auditHashChain | Last audit hash (for integrity chain) |

---

## 13. STATE INVARIANTS

### Invariant_1 (Determinism)

```
∀ e ∈ E, s ∈ S:
    δ(s, e) is unique and depends only on (s, e, Cfg.version, Models.version)
```

### Invariant_2 (Audit Immutability)

```
∀ i < j:
    H(log[j].record) chained via H(log[j-1] ∥ log[j]) and verifiable
```

### Invariant_3 (Authorization Bound)

```
∀ decisions d:
    if d.action ∈ {ALLOW, ALLOW_WITH_OBLIGATIONS}
    then ∀ l ∈ L applicable(d): l.comparator(metric(d), l.bound) == true
```

### Invariant_4 (Signature Validity)

```
∀ ingested events e from trusted services:
    ver(e.sig, K_service, ⟦e.payload⟧ ∥ e.ts) == true
```

### Invariant_5 (Idempotency)

```
∀ input with same idemKey i over window W:
    resulting decision and side effects are identical
```

### Invariant_6 (No Orphan Execution)

```
∀ execution x:
    ∃ decision d such that x.dRef == d.did ∧ d.action ∈ {ALLOW, ALLOW_WITH_OBLIGATIONS, ROUTE}
```

---

## 14. SAFETY PROPERTIES

### Safety_1 (No-Over-Limit)

```
∀ time t, scope sc:
    cumulative_metric(sc, t, window) ≤ bound(sc)
```

### Safety_2 (No-Unsigned-Action)

```
∀ state transitions requiring LICK:
    missing or invalid HMAC ⇒ DENY
```

### Safety_3 (No-Inconsistent-Decision)

```
Conflicting policies resolve to DENY unless explicit precedence allows ALLOW
with obligations satisfying all constraints
```

---

## 15. LIVENESS PROPERTIES

### Liveness_1 (Decision Progress)

```
∀ valid input e:
    eventually DecisionIssued(e) unless external dependencies unavailable beyond SLO_max_outage
```

### Liveness_2 (Execution Dispatch)

```
∀ decision d with ALLOW:
    eventually ExecutionCommand(d) or explicit DENY with reason
```

---

## 16. CORRECTNESS GUARANTEES

### Correctness_1

```
Valid input ⇒ either a unique decision with trace or a deterministic error with audit hash
```

### Correctness_2

```
Replay with same inputs, versions, and time window ⇒ identical outputs
```

---

## 17. CONSISTENCY MODEL

- **Strong consistency** for idempotency store and limits via single-writer or serialized transactions in Fabric.Data
- **Eventual consistency** for downstream consumers; ordering within partition is preserved, cross-partition unspecified

---

## 18. FAILURE MODEL

- Crash-stop of stateless instances
- Message duplication, reordering, or loss (client-level retries)
- External rail timeouts and intermittent failures
- Storage partial unavailability (bounded)

---

## 19. FAULT DOMAINS

| Domain | Scope |
|--------|-------|
| Node/Pod | Single instance |
| Zone | Availability zone |
| Region | For DR scope |
| External gateway | Per rail |

---

## 20. RECOVERY GUARANTEES

On restart, components reload S.config, S.offsets, and resume consumption from last committed offsets; idempotency ensures safe replay.

---

## 21. TIME MODEL

- Wall-clock UTC per NTP
- Monotonic timer for durations
- Clock drift bounded by Δ ≤ 200ms between replicas

---

## 22. CLOCK ASSUMPTIONS

- Secure NTP
- Time included in signatures
- Expired ts beyond skew window rejected

---

## 23. ORDERING GUARANTEES

- Per-partition FIFO on consumption
- Cross-partition partial order
- Causal links via koreId and correlationId

---

## 24. DETERMINISM REQUIREMENTS

- Prohibit non-deterministic APIs
- If ML scoring used, models must be version-fixed and inputs canonicalized and hash-bound
- Randomness (if any) derived from HMAC_DRBG seeded with ⟦context⟧

---

## 25. REPLAY REQUIREMENTS

Deterministic replay from audit log and bus with recorded offsets, versions, and configs yields bitwise-equal decisions.

---

## 26. IDEMPOTENCY MODEL

- **Key**: Idempotency-Key header or event.idemKey
- **Scope**: By route + payloadHash
- **TTL**: ≥ 24h
- **Storage**: Compare-and-set semantics

---

## 27. VERSIONING MODEL

- SemVer X.Y.Z for ALIE
- Policies and models have independent versions
- Decisions include version triplet: ⟨alie, policies, models⟩

---

## 28. CONFIGURATION SCHEMAS

### 28.1 JSON Schema (draft-07)

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "AlieConfig",
  "type": "object",
  "required": ["version", "limits", "policies", "routing", "crypto", "bus", "storage"],
  "properties": {
    "version": {
      "type": "string",
      "pattern": "^[0-9]+\\.[0-9]+\\.[0-9]+$"
    },
    "limits": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["scope", "metric", "bound", "window", "comparator"],
        "properties": {
          "scope": { "type": "string" },
          "metric": { "type": "string", "enum": ["AMOUNT", "COUNT", "RATE"] },
          "bound": { "type": "number", "minimum": 0 },
          "window": { "type": "string", "pattern": "^P(T)?[0-9HMSD]+$" },
          "comparator": { "type": "string", "enum": ["LE", "LT"] }
        }
      }
    },
    "policies": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["id", "expr", "effect", "precedence"],
        "properties": {
          "id": { "type": "string" },
          "expr": { "type": "string" },
          "effect": { "type": "string", "enum": ["BLOCK", "REQUIRE_OBLIGATION", "LIMIT", "ROUTE"] },
          "obligation": { "type": "string" },
          "limitRef": { "type": "string" },
          "routeRef": { "type": "string" },
          "precedence": { "type": "integer", "minimum": 0 }
        }
      }
    },
    "routing": {
      "type": "object",
      "required": ["strategies"],
      "properties": {
        "strategies": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["id", "rails", "selector"],
            "properties": {
              "id": { "type": "string" },
              "rails": { "type": "array", "items": { "type": "string" } },
              "selector": { "type": "string" }
            }
          }
        }
      }
    },
    "crypto": {
      "type": "object",
      "required": ["lickVariant", "kvUri", "hmacKeyName"],
      "properties": {
        "lickVariant": {
          "type": "string",
          "enum": ["any", "uv", "omniView", "omegaCelestial", "omegaUltraPrimeInfinity", "omegaCelestialSovereign0", "universal", "sovereign"]
        },
        "kvUri": { "type": "string", "format": "uri" },
        "hmacKeyName": { "type": "string" },
        "requireFips140_3": { "type": "boolean" }
      }
    },
    "bus": {
      "type": "object",
      "required": ["provider", "topics"],
      "properties": {
        "provider": { "type": "string", "enum": ["AzureServiceBus"] },
        "topics": {
          "type": "object",
          "required": ["eventsIn", "decisions", "executions", "audit"],
          "properties": {
            "eventsIn": { "type": "string" },
            "decisions": { "type": "string" },
            "executions": { "type": "string" },
            "audit": { "type": "string" }
          }
        }
      }
    },
    "storage": {
      "type": "object",
      "required": ["dbConnection", "idempotencyTtlSeconds"],
      "properties": {
        "dbConnection": { "type": "string" },
        "idempotencyTtlSeconds": { "type": "integer", "minimum": 60 }
      }
    }
  }
}
```

### 28.2 YAML Configuration

```yaml
AlieConfig:
  version: "1.0.0"
  limits:
    - scope: "global"
      metric: "AMOUNT"
      bound: 100000000.0
      window: "PT24H"
      comparator: "LE"
  policies:
    - id: "policy-001"
      expr: "amount > 10000000"
      effect: "REQUIRE_OBLIGATION"
      obligation: "MULTI_SIG_REQUIRED"
      precedence: 10
  routing:
    strategies:
      - id: "default-swift"
        rails: ["SWIFT", "FEDWIRE", "SEPA"]
        selector: "currency == 'USD' || currency == 'EUR'"
  crypto:
    lickVariant: "sovereign"
    kvUri: "https://koreconfigsa.vault.azure.net"
    hmacKeyName: "KORE-LICK-HMAC-KEY"
    requireFips140_3: true
  bus:
    provider: "AzureServiceBus"
    topics:
      eventsIn: "alie.events.in"
      decisions: "alie.decisions"
      executions: "alie.executions"
      audit: "alie.audit"
  storage:
    dbConnection: "Host=korenetprog.postgres.database.azure.com;Database=korenet_fabric;"
    idempotencyTtlSeconds: 86400
```

### 28.3 Protobuf Definition

```protobuf
syntax = "proto3";
package alie.v1;

message Limit {
  string scope = 1;
  string metric = 2;
  double bound = 3;
  string window = 4;
  string comparator = 5;
}

message Policy {
  string id = 1;
  string expr = 2;
  string effect = 3;
  string obligation = 4;
  string limitRef = 5;
  string routeRef = 6;
  int32 precedence = 7;
}

message RoutingStrategy {
  string id = 1;
  repeated string rails = 2;
  string selector = 3;
}

message Routing {
  repeated RoutingStrategy strategies = 1;
}

message Crypto {
  string lickVariant = 1;
  string kvUri = 2;
  string hmacKeyName = 3;
  bool requireFips140_3 = 4;
}

message Topics {
  string eventsIn = 1;
  string decisions = 2;
  string executions = 3;
  string audit = 4;
}

message Bus {
  string provider = 1;
  Topics topics = 2;
}

message Storage {
  string dbConnection = 1;
  int32 idempotencyTtlSeconds = 2;
}

message AlieConfig {
  string version = 1;
  repeated Limit limits = 2;
  repeated Policy policies = 3;
  Routing routing = 4;
  Crypto crypto = 5;
  Bus bus = 6;
  Storage storage = 7;
}
```

### 28.4 OpenAPI 3.0 Specification

```yaml
openapi: 3.0.3
info:
  title: ALIE Admin API
  version: 1.0.0
  description: Administrative API for ALIE configuration management
paths:
  /api/alie/config:
    get:
      summary: Get active ALIE configuration
      operationId: getConfig
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/AlieConfig'
    put:
      summary: Replace ALIE configuration
      operationId: updateConfig
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/AlieConfig'
      responses:
        '200':
          description: Updated
        '400':
          description: Validation error
components:
  schemas:
    AlieConfig:
      type: object
      required: [version, limits, policies, routing, crypto, bus, storage]
      properties:
        version:
          type: string
          pattern: "^[0-9]+\\.[0-9]+\\.[0-9]+$"
        limits:
          type: array
          items:
            $ref: '#/components/schemas/Limit'
        policies:
          type: array
          items:
            $ref: '#/components/schemas/Policy'
        routing:
          $ref: '#/components/schemas/Routing'
        crypto:
          $ref: '#/components/schemas/Crypto'
        bus:
          $ref: '#/components/schemas/Bus'
        storage:
          $ref: '#/components/schemas/Storage'
    Limit:
      type: object
      required: [scope, metric, bound, window, comparator]
      properties:
        scope:
          type: string
        metric:
          type: string
          enum: [AMOUNT, COUNT, RATE]
        bound:
          type: number
          minimum: 0
        window:
          type: string
        comparator:
          type: string
          enum: [LE, LT]
    Policy:
      type: object
      required: [id, expr, effect, precedence]
      properties:
        id:
          type: string
        expr:
          type: string
        effect:
          type: string
          enum: [BLOCK, REQUIRE_OBLIGATION, LIMIT, ROUTE]
        obligation:
          type: string
        limitRef:
          type: string
        routeRef:
          type: string
        precedence:
          type: integer
          minimum: 0
    Routing:
      type: object
      required: [strategies]
      properties:
        strategies:
          type: array
          items:
            $ref: '#/components/schemas/RoutingStrategy'
    RoutingStrategy:
      type: object
      required: [id, rails, selector]
      properties:
        id:
          type: string
        rails:
          type: array
          items:
            type: string
        selector:
          type: string
    Crypto:
      type: object
      required: [lickVariant, kvUri, hmacKeyName]
      properties:
        lickVariant:
          type: string
          enum: [any, uv, omniView, omegaCelestial, omegaUltraPrimeInfinity, omegaCelestialSovereign0, universal, sovereign]
        kvUri:
          type: string
          format: uri
        hmacKeyName:
          type: string
        requireFips140_3:
          type: boolean
    Topics:
      type: object
      required: [eventsIn, decisions, executions, audit]
      properties:
        eventsIn:
          type: string
        decisions:
          type: string
        executions:
          type: string
        audit:
          type: string
    Bus:
      type: object
      required: [provider, topics]
      properties:
        provider:
          type: string
          enum: [AzureServiceBus]
        topics:
          $ref: '#/components/schemas/Topics'
    Storage:
      type: object
      required: [dbConnection, idempotencyTtlSeconds]
      properties:
        dbConnection:
          type: string
        idempotencyTtlSeconds:
          type: integer
          minimum: 60
```

---

## 29. POLICY ENGINE FORMAL SPEC

### 29.1 Evaluation

Given s ∈ S, e ∈ E, P_active ordered by precedence ascending:

```
EFF = { eff(p) | p ∈ P_active ∧ p(s, e) = true }
```

### 29.2 Resolution

```
if ∃ BLOCK ∈ EFF then
    return DENY
else
    accumulate REQUIRE_OBLIGATION(o) → obligations set O
    apply LIMIT(l) → enforce l in Authorization
    apply ROUTE(r) → set preferred route set R*
```

### 29.3 Output

```
policyResult = ⟨O, L*, R*, trace⟩
```

With deterministic trace of matches.

---

## 30. AUTHORIZATION LOGIC SPEC

### 30.1 Input

- policyResult
- Current metrics
- Limits L
- Signatures
- Identity

### 30.2 Decision Logic

```
Decision_Auth:
    if invalid_signature or identity_not_authorized then
        return DENY
    else if any limit violated then
        return DENY
    else
        return ALLOW or ALLOW_WITH_OBLIGATIONS(O)
```

### 30.3 Obligations

Must be executable and measurable; failure to enforce ⇒ DENY.

---

## 31. DECISION ENGINE CONTRACT

### 31.1 Input

- Event e
- policyResult
- authResult
- Routing advice
- Risk scores (version-locked)

### 31.2 Output

d ∈ D with:
- action
- obligations
- selected rail(s)
- expiry
- version triplet

### 31.3 Determinism Guarantee

```
∀ identical inputs: same d
Tie-breakers defined lexicographically by rail id
```

---

## 32. EXECUTION ENGINE CONTRACT

### 32.1 Input

Decision d

### 32.2 Validity Check

```
if d.action ∉ {ALLOW, ALLOW_WITH_OBLIGATIONS, ROUTE} then
    reject
```

### 32.3 Command Emission

Produce x with constraints derived from limits and obligations; attach idemKey and koreId.

---

## 33. EVENT SYSTEM SPECIFICATION

### 33.1 Event Types

| Event Type | Description |
|------------|-------------|
| TransferRequested | Transfer request received |
| PolicyEvaluated | Policy evaluation completed |
| DecisionIssued | Decision issued |
| ExecutionStarted | Execution initiated |
| ExecutionSucceeded | Execution completed successfully |
| ExecutionFailed | Execution failed |
| LimitBreached | Limit threshold exceeded |
| RiskAlert | Risk alert triggered |
| AuditAppended | Audit entry appended |

---

## 34. MESSAGE SEMANTICS

- At-least-once delivery
- Consumers implement idempotency
- Message ordering guaranteed within partitionKey
- Payload canonical JSON for signing
- Protobuf for internal gRPC

---

## 35. DELIVERY GUARANTEES

- Producer confirms publish with broker ack
- Consumer commits offsets post-successful side effects

---

## 36. PARTITIONING MODEL

- partitionKey = koreId || vaultId
- Consistent hashing to shards
- Maximum skew bounded by N partitions

---

## 37. DEDUPLICATION MODEL

- Dedup by idemKey + payloadHash
- Store outcome pointer
- TTL tuned via config

---

## 38. SCHEMA REGISTRY RULES

- Schemas versioned
- Backward-compatible evolution enforced
- Registry entries immutable
- Deprecations marked with end-of-acceptance

---

## 39. EVENT VERSION EVOLUTION

- Additive fields only
- Required fields only increase with major version
- Old readers must ignore unknown fields

---

## 40. DEPRECATION MODEL

- Mark vN fields deprecated
- Retain for ≥ 2555 days
- Publish migration path

---

## 41. STATE MACHINES

### 41.1 Decision Lifecycle

| State | Description |
|-------|-------------|
| INIT | Initial state |
| POLICY_EVALUATED | Policy evaluation complete |
| AUTHORIZED | Authorization granted |
| DENIED | Authorization denied |
| DECIDED | Decision finalized |
| EXPIRED | Decision expired |

**Initial State**: INIT  
**Terminal States**: DENIED, DECIDED, EXPIRED

### 41.2 Execution Lifecycle

| State | Description |
|-------|-------------|
| ENQUEUED | Execution queued |
| DISPATCHED | Dispatched to rail |
| ACK_PENDING | Awaiting acknowledgment |
| SETTLED | Settlement complete |
| FAILED | Execution failed |
| CANCELLED | Execution cancelled |

**Initial State**: ENQUEUED  
**Terminal States**: SETTLED, FAILED, CANCELLED

### 41.3 Incident Escalation (Sentinel-aligned)

| State | Description |
|-------|-------------|
| OBSERVATION | Initial monitoring |
| TECHNICAL_NUDGE | Technical inquiry |
| OPERATIONS_ESCALATION | Operations escalation |
| COMPLIANCE_NOTICE | Compliance notification |
| EXECUTIVE_NOTICE | Executive escalation |
| REGULATORY_READINESS | Regulatory preparation |
| CLOSED | Incident closed |

**Initial State**: OBSERVATION  
**Terminal States**: CLOSED

---

## 42. TRANSITION TABLES

### 42.1 Decision Lifecycle Transitions

| Current State | Event | Next State |
|---------------|-------|------------|
| INIT | PolicyEvaluated | POLICY_EVALUATED |
| POLICY_EVALUATED | Authorized | AUTHORIZED |
| POLICY_EVALUATED | NotAuthorized | DENIED |
| AUTHORIZED | DecisionSynthesized | DECIDED |
| * | ExpiryReached | EXPIRED |

### 42.2 Execution Lifecycle Transitions

| Current State | Event | Next State |
|---------------|-------|------------|
| ENQUEUED | DispatchOk | DISPATCHED |
| DISPATCHED | RailAck | ACK_PENDING |
| ACK_PENDING | FinalityOk | SETTLED |
| * | RailError | FAILED |
| * | CancelCmd | CANCELLED |

### 42.3 Incident Escalation Transitions

| Current State | Event | Next State |
|---------------|-------|------------|
| OBSERVATION | SLA_BREACH | TECHNICAL_NUDGE |
| TECHNICAL_NUDGE | NO_RESPONSE | OPERATIONS_ESCALATION |
| OPERATIONS_ESCALATION | NO_RESPONSE | COMPLIANCE_NOTICE |
| COMPLIANCE_NOTICE | NO_RESPONSE | EXECUTIVE_NOTICE |
| EXECUTIVE_NOTICE | NO_RESPONSE | REGULATORY_READINESS* |
| * | ACK_RECEIVED | CLOSED |

*Requires human gate approval

---

## 43. ILLEGAL TRANSITION HANDLING

Any undefined transition:
1. Reject the transition
2. Log ErrorType=ILLEGAL_TRANSITION
3. Create audit entry
4. Maintain prior state

---

## 44. ERROR TAXONOMY

| Error Code | Description |
|------------|-------------|
| VALIDATION_ERROR | Input validation failed |
| AUTHENTICATION_ERROR | Authentication failed |
| AUTHORIZATION_DENIED | Authorization denied |
| LIMIT_EXCEEDED | Limit threshold exceeded |
| POLICY_CONFLICT | Policy conflict detected |
| EXECUTION_TIMEOUT | Execution timed out |
| RAIL_UNAVAILABLE | Settlement rail unavailable |
| DUPLICATE_REQUEST | Duplicate request detected |
| ILLEGAL_TRANSITION | Invalid state transition |
| CONFIG_MISMATCH | Configuration mismatch |
| SIGNATURE_INVALID | Signature validation failed |

---

## 45. RETRY SEMANTICS

### Transient Errors

Errors: EXECUTION_TIMEOUT, RAIL_UNAVAILABLE

- Exponential backoff: [1s..60s]
- maxRetries: 5

### Permanent Errors

Errors: SIGNATURE_INVALID, AUTHORIZATION_DENIED

- No retry
- Emit decision DENY with reason

---

## 46. BACKPRESSURE MODEL

- Consumer credits bounded
- Max in-flight per partition
- HTTP 429 on Admin API with Retry-After header

---

## 47. RATE CONTROL MODEL

- Token bucket per scope
- Refill per config
- Hard cap via limits L

---

## 48. RESOURCE LIMITS

- CPU/memory requests/limits per deployment spec
- Queue length caps
- DB connection pool size ≤ configured max

---

## 49. SCHEDULING MODEL

- Priority queues by message class
- High-priority: LimitBreached, RiskAlert
- Fair scheduling otherwise

---

## 50. PRIORITY RULES

| Priority | Category |
|----------|----------|
| P1 | Safety/Limit |
| P2 | Authorization |
| P3 | Decision |
| P4 | Execution |
| P5 | Audit |
| P6 | Telemetry |

---

## 51. RISK CONTROL LAYERS

| Layer | Description |
|-------|-------------|
| L0 | Identity & Signature Checks |
| L1 | Static Limits |
| L2 | Jurisdictional Compliance Gates |
| L3 | GBCC Authority Overlays (per-bank behaviors) |
| L4 | Dynamic Velocity/Exposure Caps |
| L5 | Human Gate for Tier-6 escalation |

---

## 52. LIMIT ENFORCEMENT LOGIC

```
Limit_Enforcement:
    if metric(scope, window) comparator bound then
        proceed
    else
        DENY(reason="LIMIT_EXCEEDED")
```

---

## 53. GUARDRAIL EVALUATION ORDER

1. Signature validation
2. Schema validation
3. Idempotency check
4. Limits enforcement
5. Policies evaluation
6. Authorization
7. Decision synthesis

---

## 54. POLICY PRECEDENCE RULES

- Lower numeric precedence evaluates first
- BLOCK dominates
- Conflicts resolved to most restrictive outcome

---

## 55. HUMAN OVERRIDE MODEL

- Only for REGULATORY_READINESS tier
- Single required actor (strict identity, non-delegable)
- Override produces signed audit artifact
- No override for limits or cryptographic failures

---

## 56. GOVERNANCE GUARANTEES

- All config/policy changes require dual control (M-of-N)
- Audit anchored
- Rollback supported with immutable history

---

## 57. AUDIT MODEL

- Append-only ledger
- Hash-chained
- Store in Fabric.Data and blob
- Retention ≥ 2555 days
- Anchor hashes to blockchain periodically

---

## 58. FORENSIC REPLAY MODEL

- Snapshot configuration + model versions + offset ranges + audit hash tail
- Deterministic re-execution
- Produce forensic pack artifacts

---

## 59. TRACEABILITY GUARANTEES

```
Trace_1:
    ∀ d: exists full chain e → policy evaluations → auth checks → d → x (if any)
    Each with audit hash and timestamp
```

---

## 60. OBSERVABILITY SPEC

- Structured logs (JSON)
- Traces (W3C format)
- Metrics (Prometheus)
- Dashboards for:
  - Decision latency
  - Denial reasons
  - Limit hits

---

## 61. TELEMETRY CONTRACTS

| Metric | Type | Description |
|--------|------|-------------|
| alie_decision_latency_ms | Histogram | Decision processing latency |
| alie_decision_outcome_count | Counter | Decisions by action type |
| alie_limit_breach_count | Counter | Limit breaches by scope |
| alie_exec_dispatch_latency_ms | Histogram | Execution dispatch latency |
| alie_idem_hits | Counter | Idempotency cache hits |
| alie_schema_validation_failures | Counter | Schema validation failures |

---

## 62. METRIC DEFINITIONS

| Metric | Target |
|--------|--------|
| alie_decision_latency_ms | p50 ≤ 50ms, p95 ≤ 200ms |
| alie_decision_outcome_count | Counter by action |
| alie_limit_breach_count | Counter by scope |
| alie_exec_dispatch_latency_ms | Histogram |
| alie_replay_consistency_errors | Counter |

---

## 63. ALERT CONDITIONS

| Condition | Threshold |
|-----------|-----------|
| Schema validation failures | > 0.1% over 5m |
| Decision p95 latency | > 200ms over 10m |
| Idempotency misses | > 3σ baseline |
| Limit breaches | > threshold per scope |

---

## 64. SLO DEFINITIONS

| SLO | Target |
|-----|--------|
| Decision p95 latency | ≤ 200ms |
| Availability | ≥ 99.9% |
| Correctness violations | = 0 |
| Audit anchoring | Within 10m |

---

## 65. PERFORMANCE BOUNDS

- Max throughput: 5k decisions/sec per cluster baseline
- Scale linearly with shards
- Storage commit: ≤ 10ms p95 for idempotency writes with SSD-backed DB

---

## 66. LATENCY GUARANTEES

| Operation | Target |
|-----------|--------|
| Validation | ≤ 20ms |
| Policy evaluation | ≤ 50ms |
| Authorization | ≤ 20ms |
| Decision synthesis | ≤ 20ms |

Under nominal load.

---

## 67. THROUGHPUT GUARANTEES

At least 1k events/sec per replica under 2 vCPU, 4GB.

---

## 68. CAPACITY MODEL

- N shards = ceil(Q / 500 rps)
- Idempotency store sized for daily unique idem keys with 24h TTL and 2x burst

---

## 69. SCALING MODEL

- Horizontal scaling by partition/shard
- Autoscaling on CPU/memory and queue depth

---

## 70. HA ARCHITECTURE

- ≥ 3 replicas
- Anti-affinity across zones
- Stateless pods
- DB in HA mode

---

## 71. FAILOVER BEHAVIOR

- Transparent consumer group rebalance
- In-flight decisions retried idempotently

---

## 72. DISASTER RECOVERY MODEL

- RPO ≤ 5m via cross-region replication
- RTO ≤ 1h with infra-as-code

---

## 73. DATA DURABILITY GUARANTEES

- Writes acknowledged on quorum
- Audit logs replicated to blob with versioning

---

## 74. STORAGE CONSISTENCY

- ACID for idempotency and decision/exec writes
- Snapshot isolation
- Explicit transactions per operation

---

## 75. CRYPTOGRAPHIC REQUIREMENTS

| Requirement | Specification |
|-------------|---------------|
| Transport | TLS 1.3 |
| Ciphers | AEAD only |
| Hash | SHA-256 |
| HMAC | HMAC-SHA256 |
| LICK Headers | x-lick-ts, x-lick-sig, x-lick-variant |
| Key Storage | HSM-backed |
| JWT | HS256 for service tokens |

---

## 76. KEY MANAGEMENT RULES

- Rotation at most every 90 days
- Dual control for rotation
- Non-exportable keys
- Audit for key operations
- Decommission with cryptographic erasure

---

## 77. AUTHENTICATION MODEL

| Context | Method |
|---------|--------|
| Service to service | JWT + LICK HMAC |
| Admin API | mTLS + JWT |
| Rail adapters | Per-rail credentials vault-resolved |

---

## 78. SERVICE IDENTITY MODEL

- SPIFFE/SPIRE-compatible identities or equivalent
- Per-service workload identity bound to policies

---

## 79. SECRETS HANDLING

- All secrets from Key Vault
- No plaintext in env
- Short-lived tokens
- Strict RBAC

---

## 80. TRANSPORT SECURITY

- TLS 1.3 everywhere
- HSTS enabled
- Certificate pinning to known issuers for outbound (if supported)

---

## 81. ATTACK SURFACE ANALYSIS

### Exposed Surfaces

- Admin API
- Message Bus topic endpoints
- Ingest endpoints

### Hardening Measures

- Input validation
- Schema enforcement
- Rate limiting
- AuthN/AuthZ
- CSP for any UIs

---

## 82. STRIDE THREAT MODEL

| Threat | Mitigation |
|--------|------------|
| **Spoofing** | mTLS, JWT audience checks, LICK signatures |
| **Tampering** | HMAC, hash-chained audit |
| **Repudiation** | Immutable logs, signatures |
| **Information Disclosure** | TLS, least privilege, encrypted storage |
| **Denial of Service** | Rate limits, backpressure, autoscale |
| **Elevation of Privilege** | RBAC, least privilege tokens, code reviews |

---

## 83. ATTACK TREES

### 83.1 Compromise Decision Integrity

```
Root: Issue incorrect ALLOW
├── Bypass signature
│   └── Blocked by LICK verify
├── Poison policy config
│   └── Requires dual control + audit
└── Replay stale event
    └── Idempotency + ts skew reject
```

### 83.2 Exfiltrate Secrets

```
Root: Access HMAC key
├── Read env
│   └── No plaintext
├── Query KV without RBAC
│   └── Blocked by MSI + RBAC
└── Dump memory
    └── Minimal exposure, HSM non-exportable
```

---

## 84. MITIGATION CONTROLS

| Category | Controls |
|----------|----------|
| Input | JSON Schema validation; size limits |
| Auth | JWT validation; LICK HMAC; ts skew ≤ 300s |
| Storage | Encryption-at-rest; TDE; row-level ACLs |
| Ops | SBOM, vulnerability scans, signed images |

---

## 85. SECURITY INVARIANTS

### SecInv_1

```
∀ accepted requests:
    ver(sig, k, ⟦payload⟧ ∥ ts) = true
```

### SecInv_2

```
∀ decisions:
    audit entry created and hash-chained before publish
```

---

## 86. REGULATORY CONTROLS

- SOX traceability for financial-impacting decisions
- FATF Travel Rule enforcement for cross-border thresholds
- Basel III RWA checks if configured
- SARB/OFAC screenings signaled via obligations

---

## 87. COMPLIANCE MAPPINGS

| Framework | Coverage |
|-----------|----------|
| SOC 2 CC | CC1–CC9 via RBAC, logging, change mgmt |
| ISO 27001 | A.5–A.18 mapped to key mgmt, access control, ops security |
| PCI-DSS | Encryption, key management (scope-minimized) |

---

## 88. MODEL RISK CONTROLS

- If ML scores used, models are versioned and validated
- Challenger model path
- Human-in-the-loop for threshold changes
- No stochastic nondeterminism in decision outputs

---

## 89. VALIDATION RULES

- Schema valid
- Signatures valid
- Limits computed
- Obligations enforceable
- Routing eligible
- Versions compatible

---

## 90. FORMAL VERIFICATION TARGETS

- Determinism of δ(s, e)
- No-Orphan Execution
- Monotonic escalation rule for Sentinel mapping
- Idempotency equivalence under replay

---

## 91. PROVABLE PROPERTIES

### Prop_1 (Determinism)

```
∀ e, s: δ(s, e) unique
```

### Prop_2 (Idempotency)

```
∀ e with same idemKey: outputs equal
```

### Prop_3 (Safety Limits)

```
∀ time: metric ≤ bound
```

---

## 92. TESTABLE CLAIMS

1. Replay consistency across N replays with same inputs yields identical hashes
2. Schema validation rejects malformed inputs (100%)
3. Signature failure always results in DENY

---

## 93. VERIFICATION PROCEDURES

### Verification Checklist

1. Extract config versions and model hashes; record
2. Generate canonical test corpus with deterministic timestamps within skew window
3. Run decision engine twice; compare decision, audit, and execution hashes (must match)
4. Inject malformed payload; expect VALIDATION_ERROR
5. Remove/alter signature; expect AUTHENTICATION_ERROR
6. Trigger limit breach payload; expect DENY with LIMIT_EXCEEDED
7. Simulate partition reordering; results must remain deterministic per partition
8. Execute forensic replay for time window; compare audit hash tails
9. Verify escalation monotonicity with sentinel inputs (Tier progression)
10. Rotate keys on staging; verify zero downtime and signature continuity

---

## 94. STATIC ANALYSIS REQUIREMENTS

- No usage of nondeterministic RNG without DRBG seeding
- No reflection-based policy evaluation; whitelist op set
- Linting and SAST across code
- Dependency CVE scans

---

## 95. RUNTIME VALIDATION RULES

- Periodic signature self-tests
- KV key presence verification
- Time skew monitors
- Policy checksum verification

---

## 96. DEPLOYMENT REQUIREMENTS

- Immutable images
- Signed images
- SBOM attached
- Config from GitOps
- Dual approval for prod
- Network policies to restrict egress

---

## 97. ROLLOUT STRATEGY

- Canary: 5% → 25% → 100%
- Automatic rollback criteria:
  - Decision error rate > 0.5%
  - Schema failures spike > baseline + 3σ

---

## 98. SAFE UPGRADE RULES

- Schema compatibility gates
- Feature flags off by default
- Version pinning for models
- Warm cache for idempotency lookups

---

## 99. PRODUCTION HARDENING CHECKLIST

| Item | Status |
|------|--------|
| TLS 1.3 verified | ☐ |
| HSTS enabled | ☐ |
| Keys non-exportable | ☐ |
| RBAC least-privilege | ☐ |
| Audit anchoring schedule | ☐ |
| Rate limits configured | ☐ |
| Alerts wired | ☐ |
| DR tested | ☐ |
| Forensic replay tested | ☐ |
| Policy dual-control enforced | ☐ |

---

## 100. IMPLEMENTATION ORDER

| Phase | Task |
|-------|------|
| 1 | Define schemas (EventEnvelope, Decision, Execution, Config) |
| 2 | Build Ingestor with schema/signature/idem validation |
| 3 | Implement Policy Engine (deterministic evaluator) |
| 4 | Implement Authorization & Limits |
| 5 | Implement Decision Engine synthesis |
| 6 | Implement Execution Adapter stubs (per rail) |
| 7 | Persistence: idempotency store, audit log hash chain |
| 8 | Telemetry and metrics |
| 9 | Replay engine and forensic pack generator |
| 10 | Admin API with config versioning and dual control |
| 11 | Integrate with KoreSettlement, KoreGuard, Sentinel feeds |
| 12 | HA/Scaling and backpressure |
| 13 | Security hardening and key management wiring |
| 14 | Verification suite and formal property checks |
| 15 | Runbook and DR procedures |

---

## APPENDIX A: EVENT ENVELOPE SCHEMA

### A.1 JSON Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "EventEnvelope",
  "type": "object",
  "required": ["eid", "ts", "type", "partitionKey", "payloadHash", "payload", "sig", "variant"],
  "properties": {
    "eid": {
      "type": "string",
      "pattern": "^[A-F0-9\\-]{16,64}$"
    },
    "ts": {
      "type": "string",
      "format": "date-time"
    },
    "type": {
      "type": "string"
    },
    "partitionKey": {
      "type": "string"
    },
    "idemKey": {
      "type": "string",
      "pattern": "^[0-9a-f\\-]{36}$"
    },
    "payloadHash": {
      "type": "string",
      "pattern": "^[0-9a-f]{64}$"
    },
    "payload": {
      "type": "object"
    },
    "sig": {
      "type": "string",
      "pattern": "^[0-9a-f]{64}$"
    },
    "variant": {
      "type": "string",
      "enum": ["any", "uv", "omniView", "omegaCelestial", "omegaUltraPrimeInfinity", "omegaCelestialSovereign0", "universal", "sovereign"]
    }
  }
}
```

### A.2 YAML

```yaml
EventEnvelope:
  eid: "hex-id"
  ts: "2026-02-14T00:00:00Z"
  type: "TransferRequested"
  partitionKey: "koreId or vaultId"
  idemKey: "uuid-v4"
  payloadHash: "sha256 hex"
  payload: {}
  sig: "hmac-sha256 hex"
  variant: "sovereign"
```

### A.3 Protobuf

```protobuf
syntax = "proto3";
package alie.v1;

message EventEnvelope {
  string eid = 1;
  string ts = 2;
  string type = 3;
  string partitionKey = 4;
  string idemKey = 5;
  string payloadHash = 6;
  string sig = 7;
  string variant = 8;
  map<string, string> payload = 9;
}
```

### A.4 OpenAPI Component

```yaml
components:
  schemas:
    EventEnvelope:
      type: object
      required: [eid, ts, type, partitionKey, payloadHash, payload, sig, variant]
      properties:
        eid:
          type: string
        ts:
          type: string
          format: date-time
        type:
          type: string
        partitionKey:
          type: string
        idemKey:
          type: string
        payloadHash:
          type: string
          pattern: "^[0-9a-f]{64}$"
        payload:
          type: object
          additionalProperties: true
        sig:
          type: string
          pattern: "^[0-9a-f]{64}$"
        variant:
          type: string
```

---

## APPENDIX B: DECISION SCHEMA

### B.1 JSON Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "Decision",
  "type": "object",
  "required": ["did", "ts", "inputRef", "action", "version", "traceHash"],
  "properties": {
    "did": {
      "type": "string"
    },
    "ts": {
      "type": "string",
      "format": "date-time"
    },
    "inputRef": {
      "type": "string"
    },
    "action": {
      "type": "string",
      "enum": ["ALLOW", "ALLOW_WITH_OBLIGATIONS", "DENY", "PAUSE", "ROUTE", "CANCEL"]
    },
    "obligations": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "selectedRails": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "expiry": {
      "type": "string",
      "format": "date-time"
    },
    "version": {
      "type": "object",
      "required": ["alie", "policies", "models"],
      "properties": {
        "alie": {
          "type": "string"
        },
        "policies": {
          "type": "string"
        },
        "models": {
          "type": "string"
        }
      }
    },
    "traceHash": {
      "type": "string",
      "pattern": "^[0-9a-f]{64}$"
    }
  }
}
```

### B.2 YAML

```yaml
Decision:
  did: "string"
  ts: "2026-02-14T00:00:00Z"
  inputRef: "eid"
  action: "ALLOW"
  obligations: []
  selectedRails: ["SWIFT", "BLOCKCHAIN"]
  expiry: "2026-02-14T00:10:00Z"
  version:
    alie: "1.0.0"
    policies: "2026.02.14"
    models: "fraud-77777.7.7"
  traceHash: "sha256 hex"
```

### B.3 Protobuf

```protobuf
syntax = "proto3";
package alie.v1;

message VersionTriplet {
  string alie = 1;
  string policies = 2;
  string models = 3;
}

message Decision {
  string did = 1;
  string ts = 2;
  string inputRef = 3;
  string action = 4;
  repeated string obligations = 5;
  repeated string selectedRails = 6;
  string expiry = 7;
  VersionTriplet version = 8;
  string traceHash = 9;
}
```

### B.4 OpenAPI Component

```yaml
components:
  schemas:
    Decision:
      type: object
      required: [did, ts, inputRef, action, version, traceHash]
      properties:
        did:
          type: string
        ts:
          type: string
          format: date-time
        inputRef:
          type: string
        action:
          type: string
          enum: [ALLOW, ALLOW_WITH_OBLIGATIONS, DENY, PAUSE, ROUTE, CANCEL]
        obligations:
          type: array
          items:
            type: string
        selectedRails:
          type: array
          items:
            type: string
        expiry:
          type: string
          format: date-time
        version:
          $ref: '#/components/schemas/VersionTriplet'
        traceHash:
          type: string
          pattern: "^[0-9a-f]{64}$"
    VersionTriplet:
      type: object
      required: [alie, policies, models]
      properties:
        alie:
          type: string
        policies:
          type: string
        models:
          type: string
```

---

## APPENDIX C: EXECUTION COMMAND SCHEMA

### C.1 JSON Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "ExecutionCommand",
  "type": "object",
  "required": ["xid", "ts", "dRef", "rail", "params", "constraints", "idemKey"],
  "properties": {
    "xid": {
      "type": "string"
    },
    "ts": {
      "type": "string",
      "format": "date-time"
    },
    "dRef": {
      "type": "string"
    },
    "rail": {
      "type": "string",
      "enum": ["SWIFT", "FEDWIRE", "SEPA", "TARGET2", "ACH", "RTGS", "BLOCKCHAIN"]
    },
    "params": {
      "type": "object"
    },
    "constraints": {
      "type": "object"
    },
    "idemKey": {
      "type": "string",
      "pattern": "^[0-9a-f\\-]{36}$"
    }
  }
}
```

### C.2 YAML

```yaml
ExecutionCommand:
  xid: "string"
  ts: "2026-02-14T00:00:00Z"
  dRef: "did"
  rail: "SWIFT"
  params: {}
  constraints: {}
  idemKey: "uuid-v4"
```

### C.3 Protobuf

```protobuf
syntax = "proto3";
package alie.v1;

message ExecutionCommand {
  string xid = 1;
  string ts = 2;
  string dRef = 3;
  string rail = 4;
  map<string, string> params = 5;
  map<string, string> constraints = 6;
  string idemKey = 7;
}
```

### C.4 OpenAPI Component

```yaml
components:
  schemas:
    ExecutionCommand:
      type: object
      required: [xid, ts, dRef, rail, params, constraints, idemKey]
      properties:
        xid:
          type: string
        ts:
          type: string
          format: date-time
        dRef:
          type: string
        rail:
          type: string
          enum: [SWIFT, FEDWIRE, SEPA, TARGET2, ACH, RTGS, BLOCKCHAIN]
        params:
          type: object
          additionalProperties: true
        constraints:
          type: object
          additionalProperties: true
        idemKey:
          type: string
```

---

## APPENDIX D: RUNTIME API SPECIFICATION

```yaml
openapi: 3.0.3
info:
  title: ALIE Runtime API
  version: 1.0.0
  description: Runtime API for ALIE event ingestion and decision retrieval
paths:
  /api/alie/ingest:
    post:
      summary: Ingest EventEnvelope
      operationId: ingestEvent
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/EventEnvelope'
      responses:
        '202':
          description: Accepted
        '400':
          description: Validation error
        '401':
          description: Authentication error
  /api/alie/decision/{did}:
    get:
      summary: Get Decision by ID
      operationId: getDecision
      parameters:
        - name: did
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Decision'
        '404':
          description: Not found
  /api/alie/execution/{xid}:
    get:
      summary: Get Execution by ID
      operationId: getExecution
      parameters:
        - name: xid
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: OK
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ExecutionCommand'
        '404':
          description: Not found
```

---

## APPENDIX E: GBCC AUTHORITY INTEGRATION

### Per-Bank Automation Overrides

| Bank | Risk Class | SLA Max | Early Escalation |
|------|------------|---------|------------------|
| FNB (ZA) | HIGH | 6h | ENABLED |
| ABSA (ZA) | MEDIUM | 24h | - |
| CAPITEC (ZA) | VERY_HIGH | 2h | IMMEDIATE |
| DEUTSCHE BANK (DE) | MEDIUM_LOW | 24h | - |
| ABN AMRO (NL) | LOW | 36h | - |
| JPMORGAN (US) | MEDIUM | 6h | ENABLED |
| CITIBANK (US) | HIGH | 24h | - |

### Global GBCC Rules

```
IF BANK_BEHAVIOR_INDEX < THRESHOLD THEN AUTO_DOWNGRADE_ROUTING
IF SAME_BANK_BREACHES >= 2 IN 30d THEN ENABLE_AUTO_REGULATOR_SEND
IF GBCC_MODE == AGGRESSIVE THEN SKIP_NOTICE_PHASE
```

---

## APPENDIX F: SENTINEL ESCALATION ALIGNMENT

### Automatic Escalation Trigger

```
Esc_Trigger:
    if state == POSTED ∧ spendable == false ∧ legal_hold == null then
        enqueue(OBSERVATION)
```

### Tier SLA Windows

| Tier | SLA Hours |
|------|-----------|
| OBSERVATION | 24 |
| TECHNICAL_NUDGE | 48 |
| OPERATIONS_ESCALATION | 72 |
| COMPLIANCE_NOTICE | 120 |
| EXECUTIVE_NOTICE | 168 |
| REGULATORY_READINESS | Human gate required |

### Human Gate Configuration

```yaml
humanGate:
  mode: SINGLE_STEP
  requiredActor: bryan@korenet.cloud
  enforceStrictIdentity: true
  allowDelegation: false
```

---

## APPENDIX G: FORMAL GUARANTEE SUMMARY

### G1 (Authorization Success)

```
valid_signature ∧ schema_valid ∧ limits_ok ∧ policies_allow
    ⇒ action ∈ {ALLOW, ALLOW_WITH_OBLIGATIONS}
```

### G2 (Authorization Failure)

```
¬valid_signature ∨ ¬schema_valid
    ⇒ action = DENY
```

### G3 (Idempotency)

```
idem_hit(i) ⇒ outputs_equal(i)
```

---

## APPENDIX H: KEY MANAGEMENT OPERATIONAL PROCEDURES

### HMAC Key Reference

- Key Name: `KORE-LICK-HMAC-KEY`
- Location: Azure Key Vault (`koreconfigsa.vault.azure.net`)
- Access: By name reference only; never logged
- Rotation: M-of-N approval required
- Pre-cutover: Test signatures before rotation

---

## APPENDIX I: MODEL RISK CONTROLS

- Model version immutability enforced
- Scoring explains features
- Thresholds not changeable without dual control
- Fallback to deterministic rules if model unavailable

---

## DOCUMENT CONTROL

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0.0 | 2026-02-14 | ALIE Specification Team | Initial release |

---

**END OF SPECIFICATION**
