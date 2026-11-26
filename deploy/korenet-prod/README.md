# KoreNet Production Umbrella Rollout Scaffold

This additive scaffold introduces:
- a retrieval-driven production deployment orchestrator
- a production umbrella values baseline
- inventory files for repo/ACR/secret/infra hydration
- a Copilot prompt to finish repo-native extraction and wiring

## Intent
This is deliberately additive and non-destructive. It should be merged, then used to normalize the existing Helm/deployment assets already in the repo.

## Deployment flow
1. clear current pods
2. hydrate values from inventories
3. KorePrompt only the residual unknowns
4. deploy in cluster priority order

## Important
The scaffold assumes:
- AKS only
- Azure managed services only
- no in-cluster Redis, RabbitMQ, PostgreSQL, or SQL Server
- Azure Database for PostgreSQL Flexible Server
- Azure Service Bus for EventBus
- Microsoft Graph wired across agents, bots, teams, and relevant services
