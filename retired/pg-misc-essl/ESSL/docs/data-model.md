# ESSL Data Model

## Relational Schema (PostgreSQL)

```mermaid
erDiagram
    tenants ||--o{ users : has
    tenants ||--o{ projects : owns
    projects ||--o{ entities : contains
    projects ||--o{ dependencies : contains
    projects ||--o{ signals : receives
    projects ||--o{ scenarios : defines
    projects ||--o{ alerts : generates
    scenarios ||--o{ runs : executes
    entities ||--o{ dependencies : source
    entities ||--o{ dependencies : target
    entities ||--o{ signals : monitors

    tenants {
        uuid id PK
        string name
        timestamp created_at
    }

    users {
        uuid id PK
        uuid tenant_id FK
        string username
        string email
        string hashed_password
        boolean is_active
        timestamp created_at
    }

    projects {
        uuid id PK
        uuid tenant_id FK
        string name
        text description
        uuid created_by FK
        timestamp created_at
    }

    entities {
        uuid id PK
        uuid project_id FK
        enum type
        string name
        string region
        float buffer_capacity
        float failure_threshold
        jsonb criticality_params
        jsonb metadata
        timestamp created_at
        timestamp updated_at
    }

    dependencies {
        uuid id PK
        uuid project_id FK
        uuid source_entity_id FK
        uuid target_entity_id FK
        string dependency_type
        float strength
        integer lag_time
        float substitutability
        jsonb metadata
        timestamp created_at
    }

    signals {
        uuid id PK
        uuid project_id FK
        uuid entity_id FK
        enum signal_type
        timestamp timestamp
        float value
        string unit
        string source
        float confidence
        jsonb metadata
        timestamp created_at
    }

    scenarios {
        uuid id PK
        uuid project_id FK
        string name
        text description
        jsonb params
        uuid created_by FK
        timestamp created_at
        timestamp updated_at
    }

    runs {
        uuid id PK
        uuid scenario_id FK
        enum status
        timestamp started_at
        timestamp ended_at
        string outputs_location
        jsonb metrics
        text errors
        timestamp created_at
    }

    alerts {
        uuid id PK
        uuid project_id FK
        enum severity
        string title
        text body
        timestamp created_at
        timestamp resolved_at
        jsonb metadata
    }
```

## Entity Types

| Type | Domain | Impact Weight | Description |
|------|--------|--------------|-------------|
| bank | Financial | 1.5 | Banking institution |
| exchange | Financial | 1.3 | Stock/crypto exchange |
| insurer | Financial | 1.2 | Insurance company |
| corporation | Enterprise | 1.0 | General corporation |
| supplier | Enterprise | 1.1 | Supply chain entity |
| datacenter | Enterprise | 1.2 | Data center |
| hospital | Enterprise | 1.3 | Healthcare facility |
| grid | Environmental | 1.4 | Power grid |
| utility | Environmental | 1.1 | Utility provider |
| reservoir | Environmental | 1.2 | Water reservoir |
| pipeline | Environmental | 1.1 | Pipeline infrastructure |
| port | Enterprise | 1.0 | Port/logistics hub |
| farm | Environmental | 0.9 | Agricultural entity |
| government | Financial | 1.0 | Government body |

## Graph Model (Neo4j)

### Nodes: Entity
```cypher
(:Entity {
  id: string,       // UUID matching PostgreSQL
  type: string,     // Entity type enum
  name: string,
  region: string,
  buffer_capacity: float,
  failure_threshold: float,
  resilience_score: float,
  metadata: string   // JSON string
})
```

### Relationships: DEPENDS_ON
```cypher
-[:DEPENDS_ON {
  dependency_type: string,
  strength: float,        // 0.0 - 1.0
  lag_time: integer,      // Time steps for propagation
  substitutability: float, // 0.0 - 1.0 (0=irreplaceable)
  metadata: string
}]->
```

## Signal Types

| Type | Domain | Examples |
|------|--------|---------|
| market | Financial | Stock prices, FX rates, bond yields |
| climate | Environmental | Temperature, rainfall, drought index |
| operational | Enterprise | System uptime, capacity, throughput |

## Run Statuses

| Status | Description |
|--------|-------------|
| pending | Run created, waiting to start |
| running | Simulation in progress |
| completed | Simulation finished successfully |
| failed | Simulation encountered an error |
| cancelled | Run was cancelled by user |

## Alert Severities

| Severity | Description |
|----------|-------------|
| critical | Immediate action required |
| high | Action required soon |
| medium | Monitor closely |
| low | Informational |
