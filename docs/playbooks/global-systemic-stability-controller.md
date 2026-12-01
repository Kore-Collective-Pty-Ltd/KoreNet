# Global Systemic Stability Controller (GSSC) Playbook

## Architecture

The GSSC is a **meta-orchestrator** that continuously maintains ecosystem stability across KoreNet + KoreNation. It does not replace existing engines — it coordinates them.

### System Architecture

```
                    ┌─────────────────────────────────────────────┐
                    │        Global Systemic Stability Controller  │
                    │                   (GSSC)                     │
                    │                                             │
                    │  ┌─────────┐  ┌──────────┐  ┌───────────┐  │
                    │  │ Signal  │  │   SRI    │  │  Decision  │  │
                    │  │Ingestion│──│Computation│──│  Engine   │  │
                    │  └─────────┘  └──────────┘  └───────────┘  │
                    │       │            │              │         │
                    │  ┌─────────┐  ┌──────────┐  ┌───────────┐  │
                    │  │Evidence │  │   Mode   │  │ Directive  │  │
                    │  │ Packets │  │Transition│  │ Dispatcher │  │
                    │  └─────────┘  └──────────┘  └───────────┘  │
                    └──────┬──────────────┬──────────────┬────────┘
                           │              │              │
            ┌──────────────┼──────────────┼──────────────┼──────────────┐
            │              │              │              │              │
        ┌───▼───┐    ┌─────▼─────┐  ┌─────▼─────┐  ┌───▼────┐  ┌─────▼────┐
        │ ALIE  │    │  Rails    │  │  Asset    │  │  IAM/  │  │Onboarding│
        │       │    │  Router   │  │  Engine   │  │ Policy │  │  Orch    │
        └───────┘    └───────────┘  └───────────┘  └────────┘  └──────────┘
```

### Core Components

| Component | Purpose |
|-----------|---------|
| Signal Ingestion | Normalizes, timestamps, signs, and deduplicates all incoming telemetry |
| SRI Computation | Computes the Systemic Risk Index (0–100) from weighted signal categories |
| Mode Transition | Manages stability mode state machine (NORMAL → ELEVATED → HIGH → CRITICAL) |
| Decision Engine | Evaluates 6 control loops and produces policy-constrained recommendations |
| Directive Dispatcher | Issues idempotent directives to subsystems with rollback support |
| Evidence Packets | Generates audit-grade evidence for every action, transition, and incident |
| Incident Manager | Tracks systemic incidents with full lifecycle management |
| Dashboard Service | Real-time stability views: SRI timeline, heatmaps, congestion maps |
| Reporting Service | Daily/weekly stability reports with subscription support |
| Simulation Service | 7 mandatory simulation scenarios for deployment validation |

### Data Model

All tables are **append-only**, **immutable**, and retained for **≥ 7 years (2555 days)**.

| Table | Purpose |
|-------|---------|
| `gssc.systemic_signals` | Raw ingested signals (normalized, signed, deduplicated) |
| `gssc.systemic_indices` | SRI computation snapshots |
| `gssc.systemic_modes` | Mode transition history (signed) |
| `gssc.systemic_decisions` | Decision records with reasoning and policy checks |
| `gssc.systemic_directives` | Commands issued to subsystems (idempotent) |
| `gssc.systemic_incidents` | Incident lifecycle records |
| `gssc.systemic_evidence_packets` | Audit/compliance evidence artifacts |

---

## Stability Modes and Triggers

### Mode State Machine

```
NORMAL (SRI 0–30)  ──►  ELEVATED (SRI 31–55)  ──►  HIGH (SRI 56–75)  ──►  CRITICAL (SRI 76–100)
     ◄──                      ◄──                       ◄──
```

### Mode Behaviors

| Mode | SRI Range | Behavior |
|------|-----------|----------|
| **NORMAL** | 0–30 | Default operations, standard monitoring |
| **ELEVATED** | 31–55 | Enhanced monitoring, stricter routing recommendations |
| **HIGH** | 56–75 | Active throttling, constrained onboarding, stricter approvals |
| **CRITICAL** | 76–100 | Emergency stabilization: freeze/stop gates (governed) |

### Transition Requirements

Every mode change must:
1. Be cryptographically signed *(mandatory: signed directive — the signature IS
   the gate; role: authorized director; resume automation: never)*
2. Be fully auditable
3. Produce an evidence packet
4. Notify: ops, treasury, compliance, security *(automated: the controller emits
   the notification as part of the signed transition evidence packet — no
   separate manual notification step required)*

---

## Systemic Risk Index (SRI)

### Weighted Components

| Factor | Weight | Source |
|--------|--------|--------|
| Asset Risk (volatility + redemption + drift) | 20% | AssetRisk, ReconciliationDrift |
| Liquidity Health (concentration + scarcity) | 20% | LiquidityHealth, RedemptionPressure |
| Rail Reliability (latency/backlog/failures) | 15% | RailReliability, SettlementCongestion |
| Cross-Integration Dependency Fragility | 15% | CrossIntegrationDependency |
| Identity Anomaly Pressure | 15% | IdentityAnomaly |
| Sovereign Constraint Pressure | 15% | SovereignConstraint |

### Computation

- Signals within a 1-hour sliding window
- Severity-weighted (INFO=0.1, LOW=0.25, MEDIUM=0.5, HIGH=0.75, CRITICAL=1.0)
- Clamped to [0, 100]
- Computed every 60 seconds by the StabilityLoopWorker

---

## Control Loops (Intervention Catalog)

### 1. Liquidity Stability Loop

**Goal**: Prevent liquidity crises

**Detects**: Low depth, liquidity fragmentation, concentration risk, cross-asset contagion

**Actions**:
- Recommend injection routes (→ ALIE)
- Reroute flows to stable rails (→ ALIE)
- Throttle high-risk drains (→ ALIE)
- Trigger treasury review (→ ALIE)

### 2. Settlement Congestion Loop

**Goal**: Prevent settlement gridlock

**Detects**: Backlog growth, latency spikes, failure clustering, rail outages

**Actions**:
- Shift routes (→ Rails Router)
- Enable fallback rails (→ Rails Router)
- Throttle non-critical flows (→ Rails Router)
- Activate congestion playbook

### 3. Asset Integrity Loop

**Goal**: Maintain supply correctness and ledger integrity

**Detects**: Supply drift, reconciliation variance, invalid signature spikes, redemption failure

**Actions**:
- Pause transfers (→ Asset Engine)
- Freeze high-risk asset operations, policy-gated (→ Asset Engine)
- Demand issuer attestation (→ Asset Engine)
- Trigger audit review (→ Asset Engine)

### 4. Identity & Privilege Loop

**Goal**: Prevent access-driven systemic failures

**Detects**: Privilege escalation attempts, anomalous admin actions, compromised patterns

**Actions**:
- Step-up auth (→ IAM/Policy Engine)
- Temporary privilege downgrade (→ IAM/Policy Engine)
- Lock critical operations pending review (→ IAM/Policy Engine)

### 5. Onboarding Risk Loop

**Goal**: Prevent risky entities/assets entering during stress

**Detects**: High systemic risk, unstable rails, elevated fraud attempts, resource saturation

**Actions**:
- Pause go-live (→ Onboarding Orchestrator)
- Require additional approvals (→ Onboarding Orchestrator)
- Reduce capability grants (→ Onboarding Orchestrator)

### 6. Sovereign Constraint Loop (KoreNation)

**Goal**: Enforce national/royal constraints without exception

**Detects**: Attempted cross-border violations, policy conflicts, unauthorized routing paths

**Actions**:
- Block via policy engine (→ IAM/Policy Engine)
- Alert sovereign governance (→ Monitoring/Alerting)
- Generate evidence report (→ Monitoring/Alerting)

---

## Intervention Policy Matrix

| Condition | Mode | Allowed Actions |
|-----------|------|----------------|
| Moderate congestion | ELEVATED | reroute, warn, recommend |
| Multi-rail outage | HIGH | throttle, failover, pause go-live |
| Supply drift + redemption spike | CRITICAL | freeze transfers (policy-gated), force audit |
| Identity compromise | HIGH/CRITICAL | lock privileged ops, step-up auth |
| Sovereign conflict | ANY | deny, report, escalate |
| Liquidity crisis | HIGH | recommend injection, reroute flows, throttle drains |
| Liquidity crisis (critical) | CRITICAL | + trigger treasury review |
| Settlement gridlock | HIGH | shift routes, enable fallback, throttle non-critical |
| Asset integrity breach | HIGH | pause transfers, demand attestation |
| Asset integrity (critical) | CRITICAL | freeze operations, trigger audit review |
| Onboarding stress | HIGH | pause go-live, require additional approvals |
| Cross-border violation | ANY | block via policy, alert sovereign governance |

---

## Workflows and Approval Chains

### Standard Decision Flow

```
Signal Ingested → SRI Computed → Mode Evaluated → Control Loop Evaluated
    → Decision Created → Policy Check → [Approved/Rejected]
    → Directives Dispatched → Subsystems Execute → Evidence Generated
```

### Policy-Gated Actions

Actions containing `freeze`, `lock`, or `pause` require:
1. Policy engine evaluation
2. Approval (automatic for non-restrictive actions)
3. Sovereign constraints validation
4. Rollback feasibility check
5. Audit logging

### Sovereign Actions

All sovereign constraint violations:
1. Automatically blocked
2. Evidence report generated
3. Sovereign governance alerted
4. No bypass permitted

---

## Emergency Actions

### Emergency Override

Requires **multi-approval** (minimum 2 approvers):

```json
{
    "reason": "Description of emergency",
    "authorizedBy": "primary-authority@korenet.cloud",
    "approverOne": "approver-1-id",
    "approverTwo": "approver-2-id",
    "expiryMinutes": 60
}
```

**Override behavior**:
- Transitions system to NORMAL mode
- Time-boxed (auto-expires)
- Full audit evidence packet generated
- Cannot bypass sovereign constraints

---

## Rollback Guidance

### Reversible Directives

The following directive types support rollback:
- Route changes (reroute, shift_routes)
- Throttling (throttle, throttle_drains, throttle_non_critical)
- Authentication escalation (step_up_auth, temporary_downgrade)
- Onboarding gates (pause_go_live, reduce_capability_grants)
- Notifications (warn, recommend)

### Non-Reversible Directives

- freeze_operations
- freeze_transfers (requires new decision to unfreeze)
- lock_privileged_ops (requires explicit unlock)
- block_via_policy (requires policy change)

### Rollback Process

1. Call `POST /api/gssc/directives/{directiveId}/rollback?reason=...`
2. System validates directive is reversible
3. Rollback payload dispatched to target subsystem
4. Evidence packet generated for rollback action
5. Directive status updated to `ROLLED_BACK`

---

## Evidence Packet Specification

### Packet Types

| Type | Trigger |
|------|---------|
| `MODE_TRANSITION` | Any stability mode change |
| `DIRECTIVE_EXECUTION` | Directives dispatched to subsystems |
| `DIRECTIVE_ROLLBACK` | Directive rolled back |
| `INCIDENT_OPENED` | New systemic incident created |
| `INCIDENT_RESOLVED` | Incident resolved |
| `EMERGENCY_OVERRIDE` | Emergency override activated |

### Packet Structure

```json
{
    "packetId": "GSSC-EVD-...",
    "packetType": "MODE_TRANSITION",
    "triggerEvent": "Mode change: NORMAL -> ELEVATED",
    "contentJson": { ... },
    "contentHash": "sha256:...",
    "signature": "sha256:...",
    "modeAtGeneration": "ELEVATED",
    "sriAtGeneration": 42.5,
    "generatedAt": "2026-01-15T10:30:00Z",
    "retainUntil": "2033-01-15T10:30:00Z"
}
```

### Retention

- All evidence packets retained for **2555 days (≈7 years)**
- Content hash computed via SHA-256
- Signature computed over packetId + contentHash + timestamp

---

## Mandatory Simulation Scenarios

All scenarios must pass before deployment:

| # | Scenario | Expected Mode | Key Actions |
|---|----------|--------------|-------------|
| 1 | Liquidity shock in major asset | HIGH | recommend_injection, reroute_flows, throttle_drains |
| 2 | Rail outage + congestion cascade | HIGH | throttle, failover |
| 3 | Redemption surge event | HIGH | pause_transfers, demand_attestation |
| 4 | Identity compromise attempt | HIGH | lock_privileged_ops, step_up_auth |
| 5 | Cross-integration contagion (clearing house failure) | HIGH | throttle, failover |
| 6 | Sovereign policy violation attempt | ELEVATED | block_via_policy, alert_sovereign_governance, generate_evidence |
| 7 | Onboarding surge during high risk | HIGH | pause_go_live, require_additional_approvals |

### Running Simulations

```bash
# Via API
curl -X POST https://gssc.korenet.cloud/api/gssc/simulations/run

# Via gRPC
grpcurl gssc.korenet.cloud:50051 gssc.GSSCGrpc/RunSimulations
```

---

## API Reference

### REST Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/gssc/health` | System health and current status |
| GET | `/api/gssc/dashboard` | Full stability dashboard |
| POST | `/api/gssc/signals` | Ingest a single signal |
| POST | `/api/gssc/signals/batch` | Ingest batch of signals |
| GET | `/api/gssc/sri` | Compute and return current SRI |
| GET | `/api/gssc/sri/latest` | Get latest computed SRI |
| GET | `/api/gssc/sri/timeline` | SRI history timeline |
| GET | `/api/gssc/mode` | Current stability mode |
| POST | `/api/gssc/mode/transition` | Manual mode transition |
| POST | `/api/gssc/loop/run` | Trigger stability loop manually |
| GET | `/api/gssc/decisions` | Pending decisions |
| POST | `/api/gssc/decisions/{id}/approve` | Approve a decision |
| POST | `/api/gssc/decisions/{id}/execute` | Execute an approved decision |
| GET | `/api/gssc/directives` | Active directives |
| POST | `/api/gssc/directives/{id}/rollback` | Rollback a directive |
| GET | `/api/gssc/incidents` | Open incidents |
| POST | `/api/gssc/override` | Emergency override (multi-approval) |
| POST | `/api/gssc/reports` | Generate stability report |
| POST | `/api/gssc/simulations/run` | Run all mandatory simulations |

### gRPC Service

```protobuf
service GSSCGrpc {
  rpc GetHealth (GSSCHealthRequest) returns (GSSCHealthReply);
  rpc GetSRI (SRIRequest) returns (SRIReply);
  rpc GetMode (ModeRequest) returns (ModeReply);
  rpc IngestSignal (GSSCIngestSignalRequest) returns (GSSCIngestSignalReply);
  rpc RunStabilityLoop (StabilityLoopRequest) returns (StabilityLoopReply);
  rpc GetDashboard (GSSCDashboardRequest) returns (GSSCDashboardReply);
  rpc EvaluateControlLoops (ControlLoopRequest) returns (ControlLoopReply);
  rpc ExecuteDecision (ExecuteDecisionRequest) returns (ExecuteDecisionReply);
  rpc GetPolicyMatrix (PolicyMatrixRequest) returns (PolicyMatrixReply);
  rpc RunSimulations (SimulationRequest) returns (SimulationReply);
}
```

### SignalR Hub

Connect to `/hubs/gssc` for real-time updates:

| Group | Events |
|-------|--------|
| `sri-updates` | SRI computation results |
| `mode-changes` | Mode transition notifications |
| `decisions` | New decisions created |
| `directives` | Directives dispatched |
| `incidents` | Incident lifecycle events |
| `alerts` | Critical alerts |
| `all-updates` | All events |

---

## Guardrails

### GSSC Must NEVER

- Mint, burn, or dissolve assets directly
- Bypass approvals or policies
- Alter sovereign constraints
- Execute actions without evidence generation
- Skip policy evaluation for restricted actions

### GSSC Can Only

- Request actions via governed workflows
- Issue policy-constrained directives
- Recommend (not enforce) for non-critical situations
- Operate within the intervention policy matrix

---

## Deployment

### Kubernetes

```yaml
# Helm values
gssc:
  enabled: true
  replicaCount: 2
  image:
    repository: korenetsacr.azurecr.io/gssc
    tag: "7.7.7"
  ports:
    http: 8080
    grpc: 50051
  env:
    GSSC_DB_CONNECTION_STRING: <azure-postgresql-connection>
  resources:
    requests:
      memory: "512Mi"
      cpu: "500m"
    limits:
      memory: "1Gi"
      cpu: "1000m"
```

### Health Checks

- **Liveness**: `GET /health/live`
- **Readiness**: `GET /health/ready`
- **Full health**: `GET /health`
