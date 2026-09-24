# South African Edge Observers and Bank Servers

KoreNet runs seven shadow-only bank estates in the shared
`aks-korenet-banks-southafricanorth` cluster. They observe, validate, reconcile,
log, and alert. Each estate contains a PostgreSQL-backed EdgeNode observer and a
BIC-scoped read-only MCP bank server. Neither can submit bank instructions or move value.

## Banks

| Profile | Namespace | BIC | PostgreSQL database |
|---|---|---|---|
| ABSA | `bank-absazajj` | `ABSAZAJJ` | `edge_ledger_absa` |
| Standard Bank | `bank-sbzazajj` | `SBZAZAJJ` | `edge_ledger_standard_bank` |
| FNB | `bank-firnzajj` | `FIRNZAJJ` | `edge_ledger_fnb` |
| Capitec | `bank-cablzajj` | `CABLZAJJ` | `edge_ledger_capitec` |
| Investec | `bank-iveszajj` | `IVESZAJJ` | `edge_ledger_investec` |
| Nedbank | `bank-nedszajj` | `NEDSZAJJ` | `edge_ledger_nedbank` |
| Bidvest | `bank-bidbzajj` | `BIDBZAJJ` | `edge_ledger_bidvest` |

## Persistence

The observers use one private, KoreNet-owned Azure Database for PostgreSQL
Flexible Server with one isolated database and one Entra role per bank.

- Password authentication is disabled.
- Each pod authenticates with its dedicated AKS Workload Identity.
- EdgeNode and bank MCP workloads use separate managed identities and ServiceAccounts.
- TLS uses `verify-full` on port `5432`.
- Public PostgreSQL network access is disabled.
- PostgreSQL roles are mapped to exact Entra object IDs.
- Each database has an administrator-owned `observer.observation_events` table.
- Bank roles receive only schema `USAGE` plus table `SELECT` and `INSERT`.
- Deterministic event IDs make retries idempotent; a trigger rejects updates/deletes.

The Terraform module in `terraform/` defines the private server, networking,
databases, identities, federated credentials, audit settings, and non-secret
runbook outputs. It requires the approved Entra PostgreSQL administrator identity
and globally unique server name at plan/apply time.

## External Inputs

These values must come from authoritative systems and are never generated:

- verified SARB reference per bank;
- bank/client CA and ingress TLS certificate material;
- approved Entra PostgreSQL administrator identity;
- globally unique PostgreSQL server name;
- immutable `korenet-edge` ACR image digest;
- immutable `mcp/bank` ACR image digest;
- per-bank backend API token Secret;
- Service Bus namespace FQDN for mandatory error routing;
- signed runbook approval envelope and human confirmation.

`THISISATESTVALUE` is accepted only in local render checks. The governed runbooks
reject it for verified SARB, PostgreSQL administrator, and PostgreSQL role inputs.

## Governed Sequence

1. Execute `RB-SA-BANK-EDGE-POSTGRES-INFRA-001` to plan, review, and apply the
   passwordless private PostgreSQL infrastructure.
2. Execute `RB-SA-BANK-EDGE-POSTGRES-BOOTSTRAP-001` to map the seven identities and
   create/verify their append-only `observer.observation_events` tables.
3. Project the bank-issued TLS, client-CA, and backend API-token Secrets into the seven namespaces.
4. Execute `RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001` with the Terraform outputs,
   verified SARB references, Secret names, and immutable image digest.
5. Require at least two Ready replicas and EndpointSlice addresses for both
   workloads, `/health/ready` on every edge, and authenticated `/readyz` on every
   scoped bank server. Any partial rollout is rolled back.

All three runbooks are dry-run/plan-only by default and require an approval envelope, exact
confirmation phrase, PNR preflight, and an explicit execution-intent object.

The canonical services `edge-absa-southafricanorth`,
`edge-investec-southafricanorth`, and `edge-nedbank-southafricanorth` replace
the live single-replica `nginx:1.27-alpine` shells after governed cutover. Their
paired bank services are `bank-absa-southafricanorth`,
`bank-investec-southafricanorth`, and `bank-nedbank-southafricanorth`.

## Local Validation

```bash
./deploy-all-banks.sh \
  korenetsacr.azurecr.io/korenet-edge@sha256:<digest> \
   korenetsacr.azurecr.io/mcp/bank@sha256:<digest> \
   <namespace>.servicebus.windows.net \
  ./bindings.json
```

This command renders and validates all seven edge/bank-server profiles. It never changes Kubernetes
state. Live execution is available only through `runbook-executor`.
