# Gate 9 — observability

> Requirement: ServiceMonitor, chain-specific alerts, quorum/finality metrics, logs, and traces.

**Status: PARTIAL** (monitors + alert rules rendered; scrape verification + alert firing test pending)

## Evidence produced

### Metrics surfaces that exist

| Component | Metrics | Source |
|---|---|---|
| `korechain-besu` | `:9545/metrics`, `serviceMonitor.enabled: true` in chart values | chart |
| `ethereum-node` (geth) | `--metrics --metrics.addr 0.0.0.0 --metrics.port 6060` in chart args | chart |
| universal-validator | `SUPERSONIC_*` env set; runtime profile `ATTESTATION` | config |
| tiered core StatefulSets | `RPC_FINALITY` profile | rendered manifests |

### Remediated 2026-10-13

- `native-chain-node` chart gained a `serviceMonitor` template (enabled in the
  7 overlays that expose a `metrics` port)
- Tiered renderer now emits per-chain **PodMonitors** for all 109 validators
  (no Service exists — PodMonitor is the correct selector) and
  **ServiceMonitors** for all 109 core headless services, per region
- `tier1-chain-alerts` **PrometheusRule** rendered per region with the 6-rule
  set below (incl. `ChainMetricsAbsent` self-observing check)

## Alert specification (required, not yet implemented)

Per Tier-1 chain, minimum alert set:

| Alert | Signal | Severity |
|---|---|---|
| `ChainHeadStalled` | `chain_head_height` delta < threshold over 10m | critical |
| `QuorumParticipationDrop` | participation % below 2/3+1 of quorum | critical |
| `FinalityLag` | finalized epoch lagging head > N epochs | high |
| `PeerCountLow` | peers < min for chain | high |
| `DiskUsagePredicted` | PVC > 80% or fill-rate ETA < 7d | medium |
| `SignerUnreachable` (future) | remote signer healthcheck fail | critical |
| `SlashingDBFailover` (future) | fencing event fired | critical |

Delivery path: Prometheus → Alertmanager → Teams (fleet's existing
`graph-agent` alert surface), all events correlationId-tagged.

## Log/trace requirements

- Structured JSON logs from every node container → existing cluster log pipeline
- Finality/quorum events emitted as structured fields (not free-text) so
  `QuestDiagnostics` silence/missing-event checks can consume them
- Trace: optional; at minimum, RPC request latency histograms per chain

## Acceptance criteria

- [ ] `ServiceMonitor` template added to `native-chain-node` + tiered renderer; rendered for all T1 chains
- [ ] Scrape verified live: `prometheus` targets page / `up{job=...}` per T1 chain
- [ ] All 7 alert rules per T1 chain deployed as `PrometheusRule` and tested by firing a synthetic alert once
- [ ] Quorum/finality dashboards exist per T1 chain
- [ ] Silence-detection wired: no metrics for T minutes = alert (observability observing itself)

## Note

This gate is the *least* blocked on others — ServiceMonitor + alert work can
proceed in parallel with Gates 1–8 and should, since every other gate's
verification drills will need the telemetry to prove themselves.
