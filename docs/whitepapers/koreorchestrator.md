# KoreOrchestrator — Multi-Level Orchestration

**Module:** `KoreOrchestrator.Module/` (with `KoreOrch.Module/`, `Enterprise.Orchestration.Module/`)
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

KoreOrchestrator is the coordination layer that composes KoreNet modules
into end-to-end operational flows. Where KorePulse's Universal Orchestrator
handles short-lived synchronous loops, KoreOrchestrator handles richer,
multi-module, multi-tier operations — transfers, treasury moves, card
issuance, bridge draws, AI-assisted decisioning — with entitlement-aware
access control and automatic cross-level escalation.

## 2. Scope & Positioning

KoreOrchestrator **is**:

- The front controller for high-level operational requests ("execute
  orchestration").
- The entitlement gatekeeper for multi-level operations (Basic →
  Omniversal).
- The composition engine for AI persona integration (KoreDoctor,
  KoreOracle, KorePulse, KoreRouter, KoreValues, KoreGuard,
  KoreSettlement, KoreBridge, KoreMesh, KoreTunnel, KoreVaultDAO,
  Morrison).
- The surface for escrow and blockchain operations exposed to external
  callers.

KoreOrchestrator **is not**:

- A ledger. Balances live in KoreVault.
- A signer. Signing is LICK.
- A policy engine. Policy lives in Common.Fabric.Compliance.

## 3. Architecture

```
  caller ─▶ ┌────────────────────────────┐
            │   KoreOrchestrator.Module  │
            │                            │
            │  OrchestrationController   │
            │  OrchestrationService      │
            │  PersonaRouter              │
            │  EscrowOrchestrator         │
            │  BlockchainOrchestrator     │
            │  AIEnhancementService       │
            │  ValidationFramework        │
            └──────────┬─────────────────┘
                       │
           ┌───────────┼───────────────┬──────────────┐
           ▼           ▼               ▼              ▼
        KoreID     KoreVault    KoreSettlement   KoreBridge
           │           │               │              │
           └───────────┴───────────────┴──────────────┘
                               │
                               ▼
                           KorePulse (observations)
```

## 4. Key Concepts

**Access Level.** `Basic`, `Professional`, `Enterprise`, `WorldExpert`,
`Military`, `Omniversal` — hierarchically ordered. Every orchestration
request is bound to a level; required personas and integrations are
gated on level.

**Persona.** A first-class callable unit keyed by name: `KoreDoctor`,
`KoreOracle`, `KorePulse`, `KoreRouter`, `KoreValues`, `KoreGuard`,
`KoreSettlement`, `KoreBridge`, `Morrison`, `KoreMesh`, `KoreTunnel`,
`KoreVaultDAO`. Each persona has a typed request/response contract.

**Cross-Level Integration.** A flag allowing an orchestration to escalate
capability across levels where entitlement permits. Sentinel observes
every escalation.

**Escrow Smart Contract.** KoreOrchestrator's escrow sub-engine creates,
monitors, and releases multi-party escrow contracts on the configured
chains via `Escrow.Module` and `KoreBridge.Module`.

**AI Enhancement.** Azure OpenAI and NVIDIA AI Foundry integrations used
for risk scoring and compliance recommendations. Enhancements never
change the decision; they annotate it for review.

## 5. Public Interfaces

### 5.1 REST

- `POST /api/orchestrator/execute` — execute a request.
- `GET /api/orchestrator/runs/{id}` — read run state.
- `POST /api/orchestrator/escrow` — create an escrow.
- `POST /api/orchestrator/chain/execute` — blockchain op.

Request shape (abridged):

```json
{
  "requestId": "unique-id",
  "userId": "user-123",
  "vaultId": "vault-456",
  "level": "Enterprise",
  "requiredPersonas": ["KoreDoctor", "KoreOracle", "KorePulse"],
  "parameters": { "operation": "transfer", "amount": 1000000 },
  "enableCrossLevelIntegration": true,
  "enableBlockchainIntegration": true,
  "enableAIEnhancements": true,
  "enableNVIDIAAcceleration": false
}
```

### 5.2 gRPC

- `Execute`, `GetRun`, `CreateEscrow`, `ReleaseEscrow`, `ExecuteChainOp`.

## 6. Security & Compliance

- Every request is validated by `ValidationFramework` (schema + security
  checks) before dispatch.
- Every dispatched persona call carries a LICK-signed, UETR-bound JWT.
- Cross-level escalations are logged and anchored; Sentinel observes
  them.
- Multi-chain operations are subject to KoreGuard pre-checks.

## 7. Data & Persistence

Run state in PostgreSQL; hot-path correlation in Redis. Escrow contract
addresses and terms archived on KoreChain with external anchors.

## 8. Operations

- **Deployment.** AKS workload.
- **Observability.** Run success ratio, per-persona call latency,
  escalation rate, escrow release latency.

## 9. Integration Points

- **Upstream.** AdminPortal, LICKCLI, KoreNet.API.
- **Downstream.** Every module referenced by a persona. KoreChain for
  anchoring; Sentinel for state.

## 10. References

- `KoreOrchestrator.Module/README.md`
- `KoreOrchestrator.Module/Services/`
- `KoreOrchestrator.Module/Controllers/`
- `Enterprise.Orchestration.Module/`
- `Escrow.Module/`
