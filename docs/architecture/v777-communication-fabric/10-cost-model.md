# 10 — Cost Model

Cost drivers, allocation, and control levers for the V777 fabric. Figures are **relative
cost bands and drivers**, not billed amounts — actual spend is reported by the cost
metrics pipeline into the Fabric + Grafana dashboards.

## Cost drivers by layer

| Layer | Primary driver | Band | Lever |
|---|---|---|---|
| Eventing — Service Bus | Namespace tier + operations + brokered connections | Med–High | Right-size tier; batch; dedup |
| Eventing — Event Hub | Throughput units + capture | Med | Auto-inflate cap; retention tuning |
| Eventing — Event Grid | Operations (per Mevent) | Low–Med | Filter at source; avoid chatty events |
| Kafka interop | Cluster/broker hours | Med | Mirror only what interop needs |
| SignalR | Concurrent connections + messages | Med | Scale units to presence load |
| Cache — Redis | Instance tier + memory | Med | TTLs; dedup window sizing |
| Durable — Postgres | vCores + storage + PITR | Med–High | Right-size; read replicas only if needed |
| Durable — Cosmos | RU/s + multi-region | High | Autoscale RU/s; region count discipline |
| Compute — AKS | Node pool vCPU/RAM + autoscale | High | HPA/KEDA; spot for stateless; bin-pack |
| Registry — ACR | Storage + build minutes | Low | Retention policy; cache rules |
| Observability | Log Analytics ingestion + retention | Med–High | Sampling; DCR filtering; retention tiers |
| Graph/M365 | Included in tenant licensing | N/A | Subscription renewal hygiene |

## Allocation model

Each message envelope carries `source` (entity key) and `correlationId`. Cost metrics are
attributed per entity/domain via the OpenTelemetry cost dimension and the Log Analytics
`source` tag, enabling per-agent and per-corridor chargeback in the Fabric dashboard.

## Control levers (ranked by impact)

1. **Autoscale everything stateless** — HPA + KEDA on MCP servers, bridges, portals; spot
   node pool for stateless comms components.
2. **Event discipline** — filter Event Grid at source, batch Service Bus, mirror to Event
   Hub/Kafka only where interop requires it (avoid fan-out amplification).
3. **Observability sampling** — adaptive sampling + DCR filtering; hot/warm/cold retention
   tiers for logs; cost metrics themselves are low-cardinality.
4. **Durable right-sizing** — Cosmos autoscale RU/s with a ceiling; Postgres burstable
   where load permits; region count only as DR requires.
5. **Dedup window tuning** — a correctly sized dedup window prevents reprocessing cost
   during replay storms without over-retaining.

## Redundancy cost trade-off

The four-tier ladder adds standing cost (Event Hub + Event Grid capacity) for zero-loss
delivery. Tertiary/quaternary tiers run at **minimum capacity** in steady state and
auto-inflate only during failover — the cost of redundancy is paid mostly at incident
time, not continuously.

## Reporting

Cost, performance, and security metrics are mandatory observability outputs
(`communication-fabric.v777.yaml#observability`). Dashboards render in Teams, Copilot,
Foundry, Grafana, and Fabric. Anomalous cost spikes route to the Infrastructure & SRE
channel with the attributed `source` for rapid root-cause.
