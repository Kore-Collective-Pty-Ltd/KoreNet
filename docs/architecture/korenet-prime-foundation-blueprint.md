# KoreNet Foundation Blueprint — The 10 Transformational Capabilities

> **Status:** Draft v1 · **Owner:** Principal Architecture · **Date:** 2026-07-17
> **Doctrine:** Governed by `.github/copilot-instructions.md`, `AGENTS.md`, and the
> `shadow-mode-governance` skill. Everything here is **shadow-mode-first, fail-closed,
> event-emitting, and money-movement-gated**. No component in this blueprint executes,
> approves, or reverses a payment/settlement — state changes route through the
> runbook-executor confirmation gate + PNR preflight only.

---

## 0. Vision

An **AI-native Sovereign Enterprise Operating System** with four apex roles:

| Role | Identity | Responsibility |
|---|---|---|
| Orchestration brain | **KoreNet Prime** (Agent OS) | Plans, routes, and supervises multi-agent work; owns the memory fabric and decision engine |
| User-facing intelligence | **Benjii Prime** | Conversational + strategic layer; already deployed as a single-authority control plane |
| Operational control centre | **Inspector Gadget** (`gadget.korenet.cloud`) | Mission control, fleet health, threat/compliance/risk centres |
| Trusted execution environment | **Sovereign Cloud** | Multi-region, data-residency-enforced, air-gap-capable runtime |

The **10 foundational capabilities** below are the substrate; the remaining 140
enhancements plug into them rather than being built as disconnected features.

---

## 1. Capability Map → Existing Repo Reality

| # | Foundation capability | Grounded in / extends | New surface |
|---|---|---|---|
| 1 | **KoreNet Prime Agent OS** | KoreNet Prime agent (display name "KoreNet Prime"), Benjii Prime control plane pattern | `services/korenet-prime/` (new) |
| 2 | **Unified Agent Memory Fabric** | `shared/vectormesh*.py`, `shared/vectorzulu.py`, PostgreSQL MCP, Redis | Memory API on Agent OS |
| 3 | **Sovereign Identity & Trust Layer** | `shared/koreid.py`, KoreID minting/verify, LICK-HMAC, JWT `korenet-fleet` | Verifiable-credential + passkey adapters |
| 4 | **Inspector Gadget Command Centre** | `inspectorgadget` ingress/service, `services/*-dashboard/` | Unified control-plane UI shell |
| 5 | **gadget.korenet.cloud Mission Control** | existing `gadget.korenet.cloud` ingress | React/TS mission-control front end |
| 6 | **Enterprise Knowledge Graph** | VectorMesh, Fabric bind (`shared/fabric_bind.py`) | Graph service + ingestion pipelines |
| 7 | **Real-Time Event Fabric** | Service Bus topics (`sentinel-events`, `korenet-*-errors`), EventBus MCP | Event Hub + Event Grid tier |
| 8 | **Autonomous Workflow Engine** | runbook-executor (gated), `benjii_loop.py`, BPM wiring | Workflow designer + simulation |
| 9 | **Universal Mobile/Desktop Companion** | Android APK, MAUI, portal HTML shells | MAUI + React Native/Swift clients |
| 10 | **Sovereign Cloud Platform** | AKS, Helm umbrella, Terraform/Bicep, Workload Identity | Multi-region tenancy control plane |

---

## 2. Reference Architecture (logical)

```mermaid
flowchart TB
  subgraph Clients
    W[Windows / MAUI] ; A[Android APK] ; I[iOS] ; WEB[Web / React]
  end
  subgraph MissionControl["Inspector Gadget · gadget.korenet.cloud"]
    MC[Mission Control UI] ; CMD[Command Console]
  end
  subgraph Brain["KoreNet Prime Agent OS"]
    ORCH[Orchestrator] ; DEC[Decision Engine] ; MEM[(Memory Fabric)]
  end
  BENJII[Benjii Prime — UX intelligence]
  subgraph Trust["Sovereign Identity & Trust"]
    KID[KoreID] ; VC[Verifiable Credentials] ; PK[Passkeys/Attestation]
  end
  subgraph Fabric["Real-Time Event Fabric"]
    SB[(Service Bus)] ; EH[(Event Hub)] ; EG[(Event Grid)]
  end
  KG[(Knowledge Graph)]
  WF[Autonomous Workflow Engine]
  RB{{runbook-executor · GATED}}
  PNR{{PNR preflight}}

  Clients --> MissionControl --> Brain
  Brain <--> BENJII
  Brain --> MEM ; Brain --> KG ; Brain --> Fabric
  Brain --> Trust
  WF --> RB
  RB --> PNR
  Brain -. propose only .-> WF
  Fabric --> KG
```

**Golden rule:** the brain, UX, and mission control may *propose* and *observe*.
Only `runbook-executor` mutates state, and only after `CONFIRM RUNBOOK EXECUTION: <id>`
+ a passing PNR preflight (armed, kill-switch clear).

---

## 3. Technology Standard

- **Backend services:** .NET 9 / ASP.NET Core (C#) for typed domain services; Python
  FastAPI for AI/agent control planes (matches existing Benjii Prime pattern).
- **UX:** Blazor (internal ops), React + TypeScript (`gadget.korenet.cloud`), MAUI
  (Windows/desktop + Android + iOS companion).
- **Data:** PostgreSQL (system of record), Redis (cache/short-term memory), Microsoft
  Fabric (analytics/lakehouse), vector store (VectorMesh) for embeddings.
- **Messaging:** Service Bus (commands/errors), Event Hub (high-volume streams),
  Event Grid (fan-out notifications).
- **AI:** Azure OpenAI (chat/embeddings/tools), Foundry agents.
- **Platform:** Kubernetes (AKS), Helm umbrella, Terraform + Bicep, GitHub Actions
  with OIDC federated credentials.
- **Security:** Zero Trust — Workload Identity, Key Vault, mTLS v1.3, LICK-HMAC per
  call, unified JWT (`issuer=https://auth.korenet.cloud`, `aud=korenet-fleet`).

---

## 4. Per-Capability Design

> Each capability lists: **Business value · Architecture · Key APIs · Data · Security ·
> Testing · Deployment**. Phases are in §5.

### 4.1 KoreNet Prime Agent OS *(PRIMARY PRIORITY)*
- **Business value:** One orchestration brain replaces ad-hoc agent wiring; every
  multi-step action is planned, auditable, and gated.
- **Architecture:** FastAPI control plane (`services/korenet-prime/`), single logical
  authority, registers fleet agents, owns memory fabric + decision engine, proposes
  workflows/runbooks (never executes money ops).
- **APIs:** `GET /health`, `POST /api/v1/agents/register`, `GET /api/v1/agents`,
  `POST /api/v1/orchestrate` (returns a shadow plan), `POST /api/v1/decisions`,
  memory + runbook-propose endpoints (see §4.2, §4.8).
- **Data:** agent registry (Postgres), plans/decisions (Postgres, hash-chained via
  KoreChain), correlationId on every record.
- **Security:** JWT + LICK-HMAC inbound; fail-closed; no undeclared tool calls.
- **Testing:** contract tests per endpoint, fail-closed gate tests, event-emission
  assertions (NO_EVENT_NO_ACTION).
- **Deployment:** `Recreate` single-replica Deployment (like Benjii Prime),
  ClusterIP internal, RWX PVC for KoreChain memory.

### 4.2 Unified Agent Memory Fabric
- **Business value:** Agents share short/long-term memory → continuity, less rework.
- **Architecture:** Redis (short-term, native TTL), Postgres (durable), Azure
  OpenAI embeddings for semantic recall (cosine ranking), with an in-memory
  fallback. Scoped: `session`, `agent`, `org`.
- **APIs:** `POST /api/v1/memory`, `GET /api/v1/memory/{scope}/{key}`,
  `POST /api/v1/memory/search` (semantic when embeddings configured, else lexical).
- **Security:** memory is tenant- and scope-partitioned; no PII in logs; encrypted at rest.
- **Testing:** TTL expiry, scope isolation, vector recall precision.

### 4.3 Sovereign Identity & Trust Layer
- **Business value:** One trust root for humans, agents, devices.
- **Architecture:** KoreID (`shared/koreid.py`) minting/verify; verifiable credentials
  (W3C VC), passkeys (WebAuthn/FIDO2), device attestation, adaptive/risk-based MFA,
  behavioral biometrics as risk signals.
- **APIs:** `POST /kid/mint`, `POST /kid/verify`, `POST /vc/issue`, `POST /vc/verify`,
  `POST /auth/passkey/{begin|finish}`, `POST /auth/risk-score`.
- **Security:** hardware-backed (Secure Enclave / TPM), Key Vault issuing CA, JWT RS256.
- **Status:** IMPLEMENTED as `services/korenet-prime/trust.py` — KoreID mint/verify,
  verifiable-credential issue/verify, LICK request signing (`X-Kore-LICK-*`,
  anti-replay), and an adaptive risk engine (allow/step-up/deny). Exposed at
  `/api/v1/identity/*`, `/api/v1/credentials/*`, `/api/v1/access/risk-score`;
  tested in `test_trust.py`. Passkey/hardware attestation are consumed as risk
  signals (client-side WebAuthn ceremony is a documented follow-on).

### 4.4 Inspector Gadget Command Centre
- **Business value:** Single pane for fleet health, threats, compliance, risk.
- **Architecture:** aggregates control-plane MCP (`controlPlane_*`), fleet topology +
  heartbeats, event fabric; read-only observability, propose-only actions.
- **APIs:** health/topology/heartbeat reads; alert feed (SSE/WebSocket).
- **Status:** IMPLEMENTED as `services/korenet-prime/commandcentre.py` — ingests
  observability signals and rolls them into fleet/threat/compliance/risk centres +
  an overall GREEN/AMBER/RED posture with heartbeat staleness detection. Read-only
  (never mutates financial state). Exposed at `/api/v1/gadget/*`; tested in
  `test_commandcentre.py`. Feeds the `gadget.korenet.cloud` UI (#5).

### 4.5 gadget.korenet.cloud Mission Control
- **Architecture:** React + TS SPA on the existing `gadget.korenet.cloud` ingress;
  global search, agent console, live event feed, digital-twin visualizer, executive portal.
- **Security:** passkey login, per-view RBAC, correlationId propagation to backend.
- **Status:** IMPLEMENTED as `services/gadget-portal/` — Vite React/TS SPA rendering
  the Agent OS posture + fleet/threat/compliance/risk rollups (`/api/v1/gadget/*`,
  `/health`) and global knowledge search (`/api/v1/graph/search`), auto-refreshing.
  nginx serves the bundle and reverse-proxies to the internal `korenet-prime`.
  Typechecks + builds clean; vitest-tested (`src/api.test.ts`). Ingress provided
  but not auto-applied (would switch the host from `inspectorgadget`).

### 4.6 Enterprise Knowledge Graph
- **Architecture:** ingestion (docs/email/Teams/calendar via Graph API + OCR/PDF/doc
  intelligence) → entities/relations → graph store + VectorMesh embeddings → semantic search.
- **APIs:** `POST /kg/ingest`, `POST /kg/query`, `POST /kg/search`.
- **Status:** IMPLEMENTED as `services/korenet-prime/knowledgegraph.py` — entities +
  relations, recursive neighbors + shortest-path traversal, type/property querying,
  and semantic search (embeddings, lexical fallback). Soft-delete only; fail-closed
  on relating missing nodes. Exposed at `/api/v1/graph/*`; tested in
  `test_knowledgegraph.py`.

### 4.7 Real-Time Event Fabric
- **Architecture:** Service Bus (existing `korenet-*-errors`, `sentinel-events`) +
  Event Hub (streams) + Event Grid (fan-out). Canonical envelope with `correlationId`,
  `severity`, `source`, `timestamp`. Error routing per doctrine table.
- **Status:** IMPLEMENTED as `services/korenet-prime/eventfabric.py` — canonical
  envelope builder + validator, `route_topic()` doctrine routing, and a multi-sink
  `EventPublisher` (stdout always; Service Bus / Event Hub / Event Grid env-activated,
  best-effort). KoreNet Prime emits through it; tested in `test_eventfabric.py`.

### 4.8 Autonomous Workflow Engine
- **Architecture:** visual designer (no/low-code) → versioned workflow definitions →
  simulation → propose runbook. Execution ONLY via `runbook-executor` (gated + PNR).
- **APIs:** `POST /wf/define`, `POST /wf/simulate`, `POST /wf/propose-runbook`.

### 4.9 Universal Mobile/Desktop Companion
- **Architecture:** MAUI (Windows desktop + Android + iOS shell), offline-first with
  edge sync + encrypted local store, push (FCM/APNs), biometric unlock, native
  notifications/widgets, on-device copilots.
- **Status:** IMPLEMENTED as `clients/korenet-companion/` — .NET MAUI app +
  `KoreNet.Companion.Core` (typed Agent OS client, posture map, offline
  last-known-good cache, offline-first `CompanionService`) with a DI-wired
  mission-control page. Core builds on net10.0 and passes 10 xUnit tests; the
  MAUI heads (Windows/Android/iOS) build on a provisioned SDK host.

### 4.10 Sovereign Cloud Platform
- **Architecture:** multi-region AKS, data-residency enforcement, geo-replication,
  DR automation, air-gapped/private/hybrid deployment profiles, multi-tenant provisioning.
- **IaC:** Terraform (cloud) + Bicep (Azure-native), Helm umbrella for workloads.
- **Status:** IMPLEMENTED as `infra/sovereign-cloud/` — Bicep (validated with
  `az bicep build`, zero warnings) + equivalent Terraform. Provisions AKS
  (Workload Identity, Azure RBAC, local accounts disabled), geo-replicated ACR,
  Key Vault (RBAC + purge protection), Service Bus + doctrine topics, Event Hub +
  Event Grid, Redis (TLS-only), PostgreSQL (Entra-only/passwordless, geo-redundant),
  Azure OpenAI (local auth disabled), observability, and a data-residency policy
  assignment. Zero-Trust: no passwords, no local auth, no API keys.

---

## 5. Delivery Phases

| Phase | Theme | Ships |
|---|---|---|
| **1 — Core Platform** | Event fabric envelope, identity/trust baseline, memory fabric MVP | Service Bus/Event Grid contracts, KoreID+JWT+LICK, Redis/Postgres memory API |
| **2 — KoreNet Prime** | Agent OS control plane | `services/korenet-prime/` orchestrator + registry + memory + propose-only gate |
| **3 — Benjii Prime** | UX intelligence upgrades | voice, transcription, personalities on existing control plane |
| **4 — Inspector Gadget** | Command centre | fleet/threat/compliance/risk read-only cockpit |
| **5 — Sovereign Cloud** | Trusted runtime | multi-region tenancy, DR, residency enforcement |
| **6 — gadget.korenet.cloud** | Mission control | React/TS SPA on existing ingress |
| **7 — Global Autonomous Enterprise** | Roll up remaining 140 | marketplace, digital twin, corridor/treasury observability |

---

## 6. Cross-Cutting Requirements (apply to every capability)

- **Fail-closed:** unknown/ambiguous → refuse + emit `korenet-infrastructure-errors`.
- **No silent failures:** every caught error logged as structured JSON + published to the
  mapped Service Bus topic with `correlationId` + `severity`.
- **State-change gate:** `CONFIRM RUNBOOK EXECUTION: <runbookId>` + PNR preflight; agents
  are propose-only for Tier-2 (money/settlement/arming).
- **Zero Trust:** Workload Identity, Key Vault refs (never inline secrets), mTLS v1.3,
  LICK-HMAC + unified JWT on every call.
- **Observability:** structured logs, OpenTelemetry traces, heartbeats on `sentinel-events`.
- **Testing:** unit + contract + fail-closed + event-emission tests; CI gates on lint.

---

## 7. First Concrete Step (this change)

- This blueprint (`docs/architecture/korenet-prime-foundation-blueprint.md`).
- **KoreNet Prime Agent OS** at `services/korenet-prime/` — a runnable,
  doctrine-compliant FastAPI control plane implementing capability #1, the
  memory-fabric (#2) with **real Redis + Postgres backends and Azure OpenAI
  embedding-based semantic recall** (in-memory + lexical fallback), a persisted
  agent registry, and the propose-only workflow/runbook gate (#8). Includes a
  passing test suite (`test_app.py`). See that service's `README.md` for
  run/build/deploy/test.
</content>
</invoke>
