# Hummingbird — AI Behavioural Monitoring and Sniff-Trace

**Modules:** `Hummingbird.Module/` with `SniffSniff.Module/`, `MLG.AnomalyHunt.Module/`
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

Hummingbird is the AI behavioural monitoring and anomaly-hunting layer of
KoreNet. It performs sniff-trace analysis — a high-cardinality, per-UETR
behavioural trace — against every transfer that passes through the
platform, and publishes a signed confidence and anomaly score that gates
several downstream operations (force-clear, large-value vault debits,
cross-chain bridge steps). Hummingbird does not make business decisions;
it produces attested evidence of normality or anomaly that business
decisions can depend on.

## 2. Scope & Positioning

Hummingbird **is**:

- The sniff-trace engine (behavioural trace per UETR).
- The anomaly-hunt engine (`MLG.AnomalyHunt.Module`).
- The signer of per-transfer confidence scores.
- The "HB777" tracing service (Hummingbird Data Logic Engine with GPU
  acceleration metrics).

Hummingbird **is not**:

- A compliance engine. It supplies evidence; Compliance decides.
- An executor. It never halts a transfer on its own; it gates others.

## 3. Architecture

```
   Sentinel observations ─▶ ┌────────────────────────────┐
                            │     Hummingbird.Module     │
   KorePulse stream ──────▶│                              │
                            │  TracingService (HB777)     │
                            │  SniffSniff engine          │
                            │  AnomalyHunt (ML scorers)    │
                            └──────────┬─────────────────┘
                                       │
                                       ▼
                                  score + signature
                                       │
                ┌──────────────────────┼────────────────────┐
                ▼                      ▼                    ▼
          Sentinel.ForceClear    KoreVault (large)    KoreBridge (step)
```

## 4. Key Concepts

**Sniff-Trace.** A high-fidelity structured trace of a transfer: steps,
rails, signers, latencies, counterparties, and derived behavioural
features.

**Confidence Score.** A bounded `[0, 1]` score with companion anomaly
flags (PEP exposure, velocity, geography, counterparty novelty). Signed
before publication.

**HB777.** The Hummingbird Data Logic Engine instance used for GPU-backed
inference; emits per-inference metrics (latency, accelerator utilisation,
batch size).

**Persona Integration.** Hummingbird consumes KoreID principal metadata
and KoreOrchestrator persona context to weight behavioural features.

**Anomaly-Hunt.** A background scanner that looks across recent traces
for co-occurring anomalies that would be invisible to single-trace
scoring.

## 5. Public Interfaces

### 5.1 gRPC

- `TraceTransfer(Uetr)` → `TraceReport` (structured + signed score).
- `ScoreFeatures(FeatureBag)` → `Score`.
- `HuntAnomalies(Window)` → stream of `AnomalyReport`.

### 5.2 REST

- `GET /api/hummingbird/trace/{uetr}`
- `POST /api/hummingbird/score`
- `GET /api/hummingbird/anomalies?since=...`

## 6. Security & Compliance

- Scores and traces are LICK-signed.
- Hummingbird reads observations and features; it never reads PAN or
  other PCI data directly.
- Scores older than their TTL are refused by consumers; Hummingbird
  must re-score on demand.

## 7. Data & Persistence

- Traces archived to Fabric.Data, summarised in Redis for hot-path reads.
- Anomaly reports stored append-only and surfaced in
  SentinelLiveMonitor.

## 8. Operations

- **Deployment.** AKS workload; GPU node-pool for HB777 inference.
- **Observability.** p99 inference latency, score calibration (PSI),
  anomaly hit rate.

## 9. Integration Points

- **Upstream.** Sentinel.Module, KorePulse.Module.
- **Downstream.** Sentinel.ForceClear, KoreVault.Module,
  KoreBridge.Module, Compliance/.

## 10. References

- `Hummingbird.Module/Services/`
- `Hummingbird.Module/TracingService.cs`
- `SniffSniff.Module/`
- `MLG.AnomalyHunt.Module/`
