# KoreNet Final State

## Target End State
A production-accurate, self-hydrating, multi-cluster deployment system for KoreNet that:
- deploys through a single master umbrella
- includes every current charted service and all remaining ACR images
- wires Azure Service Bus EventBus across all services
- wires Microsoft Graph across all agents, bots, teams, and applicable APIs
- uses Azure managed services only
- begins each deployment wave by clearing current pods
- retrieves repo/ACR/infra/secret truth before rollout
- only prompts for residual unknowns after automated extraction

## Mandatory Completion Work

### 1. Repo truth extraction
- enumerate all Chart.yaml files
- enumerate all Dockerfiles and image names
- enumerate all deployment manifests and ports
- enumerate all env var and secret references
- write outputs to:
  - inventories/repo_inventory.json
  - charts/korenet-umbrella/values.hydrated.yaml

### 2. ACR truth extraction
- list all repositories in the target ACR
- map service names to repositories
- resolve immutable deploy tags
- ensure no image remains on placeholder or `:latest`
- write outputs to:
  - inventories/acr_inventory.json

### 3. Secret truth extraction
- derive required secret names from repo manifests and env references
- map all secrets to Azure Key Vault names
- ensure every service secret reference exists in `secretsCatalog`
- write outputs to:
  - inventories/secret_inventory.json

### 4. Infra truth extraction
- resolve subscription, tenant, resource group, ACR login server, Key Vault URI, PostgreSQL host, Service Bus namespace, Graph tenant/client IDs
- write outputs to:
  - inventories/infra_inventory.json

### 5. Helm normalization
- create or align subcharts by logical grouping
- ensure shared labels, annotations, ingress, tls, route maps, and load balancing are handled centrally
- ensure EventBus + Graph are globally modeled and service-overridable only when required

### 6. Deployment enforcement
The orchestrator must:
1. clear pods
2. hydrate values from repo/ACR/secret/infra inventories
3. validate no placeholders remain
4. KorePrompt only residual unknowns
5. deploy by cluster priority

## Blockers That Must Fail Deployment
- placeholder `<acr>` values
- `:latest` tags
- unresolved secret refs
- missing EventBus namespace
- missing Graph tenant or client id where graph-enabled services exist
- missing PostgreSQL host for services requiring data access

## Definition of Done
- `charts/korenet-umbrella/values.hydrated.yaml` contains real deployment values
- all charted services have resolved images and secret references
- all ACR images not otherwise charted are represented in `acr-misc-images`
- all agents, bots, and teams have Graph + EventBus wiring
- all services publish/subscribe definitions are explicit
- dry-run succeeds for the orchestrator across inventory clusters
- production rollout can proceed without manual YAML surgery
