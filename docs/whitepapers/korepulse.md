# KorePulse — Real-Time Monitoring and Universal Orchestration

**Module:** `KorePulse.Module/`
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

KorePulse is the real-time nervous system of KoreNet. It ingests
high-frequency signals from every module — transfer state transitions,
vault movements, validator heartbeats, rail connector health, external
bank acknowledgements — and publishes a normalised "pulse" stream that
operator portals, dashboards, and the KoreDoctor diagnostic engine all
consume. KorePulse additionally hosts the Universal Orchestrator Service,
which coordinates cross-module operations that require low-latency
observation feedback.

## 2. Scope & Positioning

KorePulse **is**:

- A real-time signal bus normaliser.
- The authoritative "is the platform healthy right now?" surface.
- The host of the Universal Orchestrator — a short-lived orchestration
  loop for operations that need synchronous cross-module coordination.
- The integration point for KoreDoctor diagnostic routines.

KorePulse **is not**:

- A long-term audit store. Anchoring is KoreChain; structured audit is
  Fabric.Data.
- A policy engine. Policy lives in `Common.Fabric.Compliance`.
- An alerting product. Alerts are emitted to Sentinel/MonitoringModule
  consumers.

## 3. Architecture

```
  Modules ──▶ gRPC ──▶ ┌──────────────────────────┐ ─ SignalR ─▶ Portals
                       │      KorePulse.Module    │
  Rails   ──▶ webhooks │                          │ ─ gRPC ────▶ KoreDoctor
                       │  PulseService             │
                       │  KorePulseService         │
                       │  UniversalOrchestrator    │
                       │  BankSideGrpcService      │
                       │  KoreDoctorDiagnostic     │
                       └──────────┬──────────────┬─┘
                                  │              │
                                  ▼              ▼
                             Redis stream     Service Bus
```

Key services:

- **PulseService** — normaliser and publisher.
- **BankSideGrpcService** — inbound channel for bank-side pulses (ACKs,
  rejections, statement deltas).
- **UniversalOrchestratorService / Controller** — synchronous cross-module
  orchestration loops.
- **KoreDoctorDiagnosticService** — health-check routines.

KorePulse exposes gRPC on port 5004 (HTTP/2) and REST on the standard port.

## 4. Key Concepts

**Pulse.** A normalised event: `{ source, uetr?, kind, ts, payload, sig }`.
Kinds include `state`, `health`, `bank_ack`, `bank_reject`, `rail_health`,
`vault_move`, `validator_heartbeat`.

**Pulse Stream.** A Redis stream (and Service Bus mirror) of pulses,
indexed by UETR for per-transfer feeds and by source for per-module
feeds.

**Universal Orchestrator.** A bounded-time orchestration primitive. It
opens a UETR-scoped pulse subscription, dispatches a sequence of calls
across modules, and completes only when the requisite pulses have been
observed or a timeout fires.

**KoreDoctor.** The diagnostic library that runs canned health and
consistency probes across the platform. KorePulse hosts KoreDoctor
invocation endpoints so that operators can run diagnostics through the
same surface they observe.

## 5. Public Interfaces

### 5.1 gRPC (`korepulse.proto`)

- `Publish(Pulse)` — module-to-KorePulse event submission.
- `Subscribe(Filter)` — server-streaming subscription.
- `Orchestrate(Request)` — kick off a Universal Orchestrator run.
- `RunDiagnostic(Target)` — KoreDoctor probe.

### 5.2 REST

- `POST /api/pulse/publish`
- `GET /api/pulse/stream?uetr=...` (SSE)
- `POST /api/orchestrator/execute` (see KoreOrchestrator paper for the
  higher-level variant)
- `POST /api/diagnostics/{target}`

### 5.3 SignalR

- `/hubs/pulse` — per-subscriber pulse feed for portals.

## 6. Security & Compliance

- mTLS plus LICK-signed JWT on every gRPC call.
- Each published pulse carries a signer identity and is rejected if its
  source does not match the authenticated identity.
- Subscription filters are authorisation-checked: a principal can only
  subscribe to UETRs and sources they are entitled to see.

## 7. Data & Persistence

KorePulse is an event bus; it stores 7 days of pulses in Redis (stream
cap) and archives to Fabric.Data for long-term queries. Redis is the hot
path; PostgreSQL the query path.

## 8. Operations

- **Deployment.** AKS workload with HPA based on pulse throughput.
- **Observability.** Pulse lag (ingest-to-subscriber), orchestration
  success ratio, diagnostic run duration.
- **SLOs.** p99 publish-to-subscriber < 250 ms, > 99.9% availability.

## 9. Integration Points

- **Upstream.** All KoreNet modules (publishers); rail connectors; bank
  webhooks relayed by KoreNet.API.
- **Downstream.** Portals, KoreDoctor.Module, MonitoringModule, SentinelLiveMonitor.

## 10. References

- `KorePulse.Module/Services/`
- `KorePulse.Module/Controllers/UniversalOrchestratorController.cs`
- `KorePulse.Module/Protos/korepulse.proto`
- `KoreDoctor.Module/`
- `SentinelLiveMonitor.Module/`
