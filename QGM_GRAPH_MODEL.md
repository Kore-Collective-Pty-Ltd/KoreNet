# QGM GRAPH MODEL

**Spec §17–§23, §39, §58–§59.**

## Planes (`src/KoreNet.Qgm/Topology/TopologyGraphs.cs`)

| Plane | `TopologyGraph` impl | Nodes | Edges |
|---|---|---|---|
| Physical (§17) | `PhysicalTopologyGraph` | Country, Region, Datacenter, Cloud, Tenant, Subscription, Cluster, VNet, PrivateEndpoint, SuperNode, EdgeNode, BankNode, LedgerHost, SettlementHost | HOSTS, LOCATED_IN, CONNECTS |
| Logical (§18) | `LogicalTopologyGraph` | Api, gRPC, ServiceBus, EventGrid, EventHub, SignalR, Graph, ServiceMesh, IsoGateway, Webhook, LogicApp, Function, Ledger/Payment/Settlement adapters | ROUTES_TO, CALLS, SUBSCRIBES |
| Trust (§19) | `TrustTopologyGraph` | TrustAnchor, KSSCP, Mandate, Delegation, Certificate, Tenant/Node/Institution trust, whitelist relations | TRUSTS, ISSUED_TO, DELEGATES |
| Monetary (§20) | `MonetaryTopologyGraph` | source/beneficiary/settlement accounts, nostro, vostro, vaults, subledgers, bank GL, clearing, RTGS, CSD, custody, DLT, Universal Settlement, Payment Hub | DEBITS, CREDITS, SETTLES_THROUGH, NOSTRO_FOR |

All nodes/edges carry `TemporalValidity` (§21): validFrom/validUntil/observedAt/
effectiveAt/recordedAt/revokedAt — bitemporal where practical. Precise personal
location data is not collected (§17).

## Graph-of-graphs — `QgmEntanglementMap` (§22, §58)

Overlays the four planes + the KoreID entanglement graph by correlating entanglement
`PhysicalPath`/`LogicalPath`/`TrustPath`/`MonetaryPath` node references — a
graph-of-graphs, not a flattened database. `PathMatches(plane, intended, observed)`
implements §39 topology verification; divergent observed paths raise anomalies.

## Storage (§59)

Reference implementation is in-memory event-sourced projections — consistent with
federation (§23). Durable options for a host wave: Postgres projections (the
`PostgresKsscpRegistry`/`PostgresKoreIdEntanglementStore` pattern) or Cosmos Gremlin
where graph traversal justifies it. No new database was introduced (§59 honoured).

## Partitioning (§82)

KoreID-domain, institution, jurisdiction and time-window partitioning are natural
boundaries: stores are keyed by KoreID and planes are independent — cross-partition
relationships flow only through entanglement records.
