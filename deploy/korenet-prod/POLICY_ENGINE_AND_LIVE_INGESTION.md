# Policy Engine and Live Ingestion

## Objective
Move from static scaffolding to enforced, self-populating deployment control.

## Live ingestion sources
- ACR: repositories, tags, digest-pinned deploy candidates
- Key Vault: secret names and required mappings
- AKS: cluster names, node counts, labels, and practical size class hints
- Azure infra: subscription, tenant, resource group, Service Bus namespace, Graph app identifiers, PostgreSQL endpoint

## Live ingestion outputs
Write these artifacts before deployment:
- `inventories/acr_inventory.json`
- `inventories/secret_inventory.json`
- `inventories/infra_inventory.json`
- `inventories/cluster_inventory.live.json`

## Required ingestion behavior
- no placeholder image references remain after hydration
- no `latest` tags remain after hydration
- clusters receive `clusterClass` from live capacity hints when absent
- missing secrets are surfaced before any rollout wave begins

## Policy engine
Introduce admission and preflight policy that blocks:
- heavy workloads on `xs` clusters without explicit override
- services with unresolved secret refs
- graph-enabled services missing Graph tenant/client identifiers
- eventbus-enabled services missing Service Bus namespace or secret reference
- images using placeholders or mutable tags
- replica counts exceeding class caps

## Recommended implementation
- preflight validation in the orchestrator
- Kubernetes admission policy using Gatekeeper or equivalent
- CI enforcement on pull requests affecting deployment assets

## Rollout governance
- canary by class
- wave promotion only when health gates pass
- automatic stop on policy violation, readiness regression, or secret sync failure
