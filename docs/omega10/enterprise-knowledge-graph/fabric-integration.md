# EKG — Microsoft Fabric integration

EKG reads KoreNet observability and stores its graph projection in PostgreSQL
(`ekg` schema). For enterprise-wide analytics and natural-language querying it
mirrors the graph into Microsoft Fabric via the Fabric gateway
(`fabric-proxy-mcp`) — never direct DDL against shared tables.

```mermaid
flowchart LR
  EKG[Enterprise Knowledge Graph] -->|read-only| API[KoreNet Observability API]
  EKG -->|owned schema writes| PG[(PostgreSQL ekg.*)]
  EKG -->|routed write| FP[fabric-proxy-mcp]
  FP -->|governed| FAB[(Microsoft Fabric Lakehouse)]
  FAB --> PBI[Power BI / FabricIQ]
  EKG -->|sentinel-events| ES[Eventstream] --> FAB
```

## Fabric lakehouse tables (bronze → gold)

| Layer  | Table                     | Source                                    |
|--------|---------------------------|-------------------------------------------|
| Bronze | `ekg_node_raw`            | `ekg.node` CDC / batch                    |
| Bronze | `ekg_edge_raw`            | `ekg.edge` CDC / batch                    |
| Silver | `ekg_node`                | typed, de-duplicated nodes                |
| Silver | `ekg_edge`                | typed relationships                       |
| Gold   | `ekg_node_degree`         | connectivity/centrality (hubs)            |
| Gold   | `ekg_incident_blast`      | incident → affected corridors/services    |
| Gold   | `ekg_corridor_topology`   | corridor ↔ currency ↔ bank ↔ service map  |

## Graph-in-Fabric queries

The gold tables support Fabric graph/SQL queries such as:
- *"Which services depend on ledger-db (transitively)?"* — edge-closure over `DEPENDS_ON`.
- *"What is the blast radius of incident INC-1?"* — traverse `AFFECTED_BY` + `ROUTES_THROUGH`.
- *"Which banks settle in USD and are reachable from the ZA-US corridor?"* — path over `DENOMINATED_IN` / `SETTLES_IN`.

## Eventstream wiring

`sentinel-events` → Eventstream source → Filter
`eventType == 'ekg.graph.ingested'` → Lakehouse Delta destination
`ekg_node_raw` / `ekg_edge_raw` refresh trigger.

## FabricIQ

The gold graph feeds a `KoreNet Knowledge Graph` semantic model so operators
can ask natural-language questions ("show me everything connected to the ZA-US
corridor") answered from the unified graph projection.
