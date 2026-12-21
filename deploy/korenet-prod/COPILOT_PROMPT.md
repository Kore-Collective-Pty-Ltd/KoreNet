# Copilot Prompt — KoreNet Production Umbrella Completion

You are operating inside the KoreNet repository.

## Objective
Complete a production-grade Helm umbrella deployment that:
- includes ALL existing services, charts, and images
- wires EventBus (Azure Service Bus) across ALL services
- wires Microsoft Graph across ALL agents, bots, teams, and applicable services
- uses ONLY Azure managed services (no in-cluster data stores)
- produces a fully hydrated master values.yaml

## Tasks

### 1. Discover all deployable services
- Traverse repo for:
  - Helm charts (Chart.yaml)
  - Dockerfiles
  - Kubernetes manifests
  - CI/CD definitions
- Build a canonical service list

### 2. Map images to ACR
- Replace all placeholders with actual ACR repos and tags
- Ensure no `:latest` tags remain

### 3. Extract configuration contracts
For each service:
- ports
- health endpoints
- env vars
- required secrets

### 4. Normalize secrets
- Map all secrets to Azure Key Vault
- Ensure every service references secrets via External Secrets

### 5. Enforce EventBus
For EVERY service:
- add env/config:
  - EVENTBUS_ENABLED=true
  - provider=azure-servicebus
- ensure publish/subscribe roles defined

### 6. Enforce Graph
For agents, bots, teams, and APIs:
- inject Graph config
- ensure tenant/client wiring

### 7. Networking
- normalize ingress, TLS, annotations, route maps
- enforce cluster-wide patterns

### 8. Validate
- no missing secrets
- no placeholder images
- no unmanaged services

### 9. Output
- fully populated master values.yaml
- updated Helm charts if needed
- zero unresolved placeholders

## Constraint
Do NOT invent values. Only derive from:
- repo files
- existing configs
- Azure conventions if explicitly defined

## Final Goal
A deployable, production-accurate umbrella with zero manual intervention required.
