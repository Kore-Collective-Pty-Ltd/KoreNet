# KoreNet Ops Superstack Architecture

```mermaid
graph TB
    subgraph Clients
        C1[Bank Channels]
        C2[Correspondent Banks]
        C3[Internal Systems]
    end

    subgraph API Layer
        API[Ops Dashboard API<br/>ASP.NET Core 9<br/>ops.korenet.cloud]
    end

    subgraph Orchestrator
        ORCH[Kore Orchestrator<br/>orchestrator.korenet.cloud]
        ORCH_DB[(Workflow State)]
    end

    subgraph Workers
        W1[Instruction Processor]
        W2[UV Reconciler]
        W3[Escalation Dispatcher]
    end

    subgraph Service Bus
        Q1[korenet-instructions]
        Q2[korenet-uv-reconciliation]
        Q3[korenet-escalations]
        DLQ[Dead Letter Queues]
    end

    subgraph Connector Governance
        CG[Certification Gate]
        CS[Scorecard Engine]
        SLA[Rolling SLA Engine]
        GOV[Governance Service]
    end

    subgraph Evidence
        PEP[Posting Evidence Protocol]
        UV[UV Visibility State Machine]
        EV[(Evidence Store)]
    end

    subgraph Connectors
        CON1[Connector A<br/>EXECUTION_ENABLED]
        CON2[Connector B<br/>MONITOR_ONLY]
        CON3[Connector C<br/>DISABLED]
    end

    subgraph Sentinel
        SEN[Sentinel Service<br/>sentinel.korenet.cloud]
    end

    subgraph Security
        KV[Azure Key Vault<br/>koreconfigsa]
        MI[Managed Identity]
    end

    subgraph Telemetry
        AI[App Insights<br/>korenetai]
    end

    C1 --> API
    C2 --> API
    C3 --> API

    API --> ORCH
    API --> GOV
    API --> PEP
    API --> UV

    ORCH --> ORCH_DB
    ORCH --> W1
    ORCH --> W2
    ORCH --> W3

    W1 --> Q1
    W2 --> Q2
    W3 --> Q3

    Q1 --> W1
    Q2 --> W2
    Q3 --> W3
    Q1 --> DLQ
    Q2 --> DLQ
    Q3 --> DLQ

    GOV --> CG
    GOV --> CS
    GOV --> SLA
    GOV --> ORCH

    CG --> CON1
    CG --> CON2
    CG --> CON3

    CS --> SLA

    W1 --> PEP
    W2 --> UV
    PEP --> EV
    UV --> EV

    CON1 --> PEP
    CON2 --> PEP

    SEN --> GOV
    SEN --> SLA

    API --> KV
    W1 --> KV
    W2 --> KV
    W3 --> KV
    KV --> MI

    API --> AI
    W1 --> AI
    W2 --> AI
    W3 --> AI
    GOV --> AI
```

## Component Summary

| Component | Description | Deployment |
|-----------|-------------|------------|
| Ops Dashboard API | REST API for KPIs, queue health, connector governance | korenet-ops chart |
| Kore Orchestrator | Workflow control plane, step tokens, health checks | kore-orchestrator chart |
| Instruction Processor | Consumes instructions, evaluates evidence | korenet-ops workers |
| UV Reconciler | Advances UV visibility states | korenet-ops workers |
| Escalation Dispatcher | Tier-based escalation routing | korenet-ops workers |
| Certification Gate | 6-check connector validation | Domain service |
| Scorecard Engine | Weighted 0-100 connector scoring | Domain service |
| Rolling SLA Engine | Sliding window SLA with auto-demotion | Domain service |
| Governance Service | Orchestrates certification + scorecard + SLA | Domain service |
| Sentinel | Escalation enforcement, SLA monitoring | korenet-sentinel chart |
| Posting Evidence Protocol | Evidence-based transaction validation | Domain model |
| UV Visibility State Machine | 6-state fund visibility progression | Domain model |

## Data Flow

1. **Instruction Ingestion**: Bank channels submit transactions → API → Service Bus `korenet-instructions` queue
2. **Evidence Evaluation**: Instruction Processor consumes message → evaluates evidence via PEP → POSTED/PENDING/HELD/FAILED
3. **UV Reconciliation**: UV Reconciler consumes `korenet-uv-reconciliation` → advances visibility state machine
4. **Escalation**: Failed or held transactions → Escalation Dispatcher consumes `korenet-escalations` → tier-based routing
5. **Connector Governance**: Before any connector executes → certification gate → scorecard → rolling SLA → orchestrator step token
6. **Fail-Closed**: Orchestrator unreachable → execution blocked. Missing evidence → FAILED. Uncertified connector → DISABLED.

## Security Model

- All secrets retrieved from Azure Key Vault (`koreconfigsa`) via Managed Identity
- No secrets in code, configuration files, or environment variables
- TLS termination via Azure Key Vault certificates (`wildcardcloudcert`, `wildcardvipcert`)
- Service-to-service communication within AKS cluster network
