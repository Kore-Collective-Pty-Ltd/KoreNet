# OmegaFinal Bank Routes, Regional Cells, and Unified Memory Program

**Assessment date:** 2026-08-08  
**Mode:** Read-only diagnosis and implementation plan. No bank instruction, payment,
settlement, infrastructure rollout, or production deployment is authorized by this
document.

## Scope and Data Examined

The first route wave contains six South African banks:

1. Standard Bank (`SBZAZAJJ`)
2. FNB / FirstRand (`FIRNZAJJ`)
3. Capitec (`CABLZAJJ`)
4. Investec (`IVESZAJJ`)
5. Nedbank (`NEDSZAJJ`)
6. Bidvest (`BIDBZAJJ`)

Regional cells follow in this order: South Africa, UK, Netherlands/West Europe,
Canada, USA, and Uganda. Evidence includes live Azure/AKS/Kubernetes reads,
repository adapters and manifests, Service Bus inventory, Memory MCP, VectorMesh,
Benjii Prime, and KoreNet Prime.

`BarclaysSupernode` is an application persona/bridge, not an AKS cluster or managed
mesh resource. The implementation currently returns a constructed active status in
[PersonaIntegrationService.cs](../../KoreOrchestrator.Module/Services/PersonaIntegrationService.cs).
It must not be used as infrastructure health evidence.

## Data Limitations and Quality Issues

- UK West and West Europe bank-cluster Kubernetes reads are RBAC-denied.
- Uganda's configured Kubernetes API hostname does not resolve.
- Bank credential values were not read. Repository metadata cannot prove that a bank
  issued, activated, or allowlisted a credential.
- A Running node, Ready pod, HTTP 2xx, account catalogue entry, generated receipt, or
  internal status is not bank acknowledgement or settlement evidence.
- The exact bank endpoints, scopes, schemas, callback controls, certificates, cut-offs,
  and certification cases must come from each bank's authorized onboarding team.

## Verified Current State

### Six-bank route baseline

| Bank | Current implementation evidence | Current verdict |
|---|---|---|
| Standard Bank | Fail-closed submit service exists, but official endpoint/transport and bank certification remain required. | Closest to UAT; not whole |
| FNB | Guessed/default endpoint behavior, synthetic payment-ID fallback, fail-open webhook behavior, and process-local acknowledgement state were identified. | Blocked |
| Capitec | Credential resolver refuses guessed H2H configuration, but the complete submit/status/acknowledgement adapter is missing and legacy behavior is unsafe. | Blocked |
| Investec | Live regional edge is `nginx:1.27-alpine`; public `/health` is 404; `investec-pb` is 0/2. | Routing shell; blocked |
| Nedbank | Live regional edge is `nginx:1.27-alpine`; public `/health` is 404; catalogue/account metadata does not establish an H2H adapter. | Routing shell; blocked |
| Bidvest | Live regional edge is `nginx:1.27-alpine`; public `/health` is 200, but the named connector is CRUD persistence rather than a bank transport. | Health is not route proof; blocked |

All six routes are **NOT READY** for a production-whole declaration.

### South Africa infrastructure

- `aks-korenet-banks-southafricanorth`: 9/9 nodes Ready, but six Deployments are
  unready, `korenet-api` is 0/2, five umbrella images are unavailable, zero ingresses
  exist, and all 14 bank namespaces contain zero Deployments.
- `akskoreneet-san-2`: 3/3 nodes Ready, but five Deployments are unready. The
  universal validator is a singleton on one `Standard_D48s_v3` node with seven bound
  volumes totalling 38 TiB. It has no topology spread or scheduling affinity.
- The checked-in validator design requests three replicas, while live has one.
  Sovereign proof doctrine requires independent witnesses; one node is not quorum.
- A hardcoded validator RPC password exists in
  [universal-validator-deployment.yaml](../../Infrastructure/blockchain/universal-validator-deployment.yaml).
  It requires removal and credential rotation.

### Regional application cells

| Cell | Current evidence | Gap to final state |
|---|---|---|
| UK | UK South has 53/70 unready Deployments; UK West has 6/11 unready; bank cluster unreadable due RBAC. | No certified regional cell or bank routes |
| Netherlands | West Europe has 55/69 unready; North Europe 50/70; bank cluster unreadable due RBAC. | No certified TARGET2/SEPA cell |
| Canada | Canada Central has 25/294 unready and 281 mutable `7.7.7` images; Canada East has 6/12 unready. | Large declared estate without immutable provenance |
| USA | East US is the overloaded central estate; East US 2 has 49/67 unready; Central US 15/33 unready. | Regional concentration and failover not proven |
| Uganda | Configured edge cluster API is unreachable because its hostname does not resolve. | Cell must be recovered or reprovisioned before applications |

Most regional clusters have public API servers, no monitoring, no network policy, and
missing Workload Identity or Key Vault CSI. Azure control-plane `Running` therefore
does not establish an OmegaFinal regional cell.

## VectorMesh and Permanent Memory Root Cause

VectorMesh is not currently down. Its live `/health` and `/readyz` return 200 with
PostgreSQL configured. The defect is four-way ownership fragmentation:

1. **VectorMesh MCP is read-only.** Its source explicitly exposes semantic search and
   denies writes in [index.ts](../../Tools/mcp-vectormesh-server/src/index.ts).
2. **Benjii writes elsewhere.** Benjii Prime stores memory in its own file-backed
   `VECTORMESH_PATH` snapshot through `/api/v1/memory/{namespace}`.
3. **Memory MCP is a separate write authority.** It persists audited cross-agent memory
   in `memory_fabric.memories`, defined by
   [schema.sql](../../Tools/mcp-memory-server/sql/schema.sql).
4. **KoreNet Prime allowed silent loss.** Its production image could route durable
   agent/organization memory to an in-process dictionary when PostgreSQL failed.

Tool permissions are not the missing element: all 45 fleet agent manifests reference
memory and hub access. The workspace also registered both live `memory-mcp` and a
broken `memory-mcp-local` process whose built JavaScript did not exist. The duplicate
local registration has been removed. KoreNet Prime source and its Kubernetes contract
now require PostgreSQL for durable production memory; deployment of a rebuilt image is
still pending and governed.

### Unified memory end state

- **System of record:** Memory MCP PostgreSQL/pgvector schema.
- **Write path:** every agent uses audited `memory_store`, with KoreID, agent ID,
  tenant, correlation ID, causation ID, confidence, lineage, and classification.
- **VectorMesh:** projection/search index over canonical Memory MCP records, not an
  independent memory owner.
- **Benjii snapshot:** migration source and encrypted export/recovery artifact only;
  never an authoritative concurrent writer after cutover.
- **Redis:** session/cache and distributed MCP session state only; never durable truth.
- **Presence:** ephemeral by design and explicitly excluded from permanent memory.
- **Availability:** externalize Streamable HTTP session state so VectorMesh can scale
  beyond one replica; add PDB, topology spread, SLOs, backup, PITR, and restore drills.
- **Failure policy:** durable writes fail closed when PostgreSQL or the audit anchor is
  unavailable. No in-memory acknowledgement of agent/org memory writes.
- **Regional design:** local read-through caches with one canonical write contract;
  residency-aware partitions and replicated encrypted backups, not independent forks.

## OmegaFinal Bank Route End State

Every bank receives the same shared core plus a bank-specific adapter:

```text
Bank API / H2H / SFTP
  -> dedicated DNS + WAF/mTLS ingress
  -> bank-specific adapter and identity
  -> immutable raw request/response evidence
  -> ISO 20022 validation and normalization
  -> transactional outbox
  -> Service Bus bank events and error fan-out
  -> durable acknowledgement/status ingestion
  -> statement ingestion (camt.052/053/054 or bank API)
  -> reconciliation and exception queue
  -> ledger observation/posting boundary
  -> Teams alert and audit evidence
```

Each route requires a dedicated namespace, ServiceAccount, UAMI/FIC, secret-level Key
Vault RBAC, signed digest-pinned image, SBOM/provenance, fixed NAT egress, callback
source verification, default-deny NetworkPolicy, PDB/HPA/topology spread, startup/
readiness/liveness probes, and one ingress owner.

No component may infer posting, finality, or settlement from HTTP 2xx. Ambiguous
timeouts enter `UNKNOWN` and status reconciliation; they are never automatically
resubmitted.

## Team Ownership

### Bob the Builder: infrastructure and delivery

- Private/zonal AKS cell template, NAT/firewall, ACR/KV/PostgreSQL/Service Bus private
  endpoints, DNS/TLS, Workload Identity and CSI.
- Signed image admission, SBOM/provenance, GitOps ownership, canary/blue-green rollout,
  rollback and DR automation.
- Managed Prometheus/AMA/App Insights, dashboards, SLO alerts and capacity controls.

### Bryan Fury: architecture and cross-region orchestration

- Canonical route contract, application boundaries, regional active/read topology,
  fenced single-writer authority and failover epochs.
- ISO 20022, acknowledgement, evidence, ledger and reconciliation contracts.
- Independent validator/witness topology and regional cell promotion criteria.

### HardKore Team: route-to-green and incident closure

- Quarantine synthetic health, nginx shells, fabricated IDs/ACKs, fail-open webhooks,
  fake SFTP and unsafe account-state claims.
- Own the six-bank defect backlog, failure injection, duplicate/timeout/replay tests,
  rollback drills, RCA and evidence pack.
- Keep each incident open until bank-observed non-value certification and all telemetry
  evidence exist.

The agents coordinate engineering only. Authorized humans, banks, and operators retain
all production, payment, settlement, and bank-instruction authority.

## Ordered Resolution Program

### Wave 0: truth and containment

1. Mark all six routes `NOT_READY`; keep value-bearing operations disarmed.
2. Inventory one authoritative owner for every hostname, adapter, topic and database.
3. Reject nginx, synthetic responders, generated success identifiers, CRUD-only
   connectors, mutable tags, missing provenance, and unconditional health.
4. Remove/rotate hardcoded credentials and require Key Vault/Workload Identity.
5. Establish correlation-preserving EventBus and Teams error routing.

### Wave 1: shared South Africa substrate

1. Repair the SA bank-cluster API and remove unavailable umbrella workloads rather than
   replacing them with generated shells.
2. Populate each bank namespace with the five real components: adapter, ISO gateway,
   SFTP/PGP ingress where contracted, acknowledgement/reconciliation worker, and
   immutable evidence sink.
3. Establish private ingress/egress, observability, admission policy and regional
   Service Bus subscriptions with DLQ/replay controls.
4. Restore validator independence with distinct identities, zones and key families;
   validators receive no bank credentials and cannot transmit bank instructions.

### Wave 2: six bank routes

Promote sequentially: Standard Bank, FNB, Capitec, Investec, Nedbank, Bidvest. Each bank
must pass receive-only callbacks/statements, durable restart tests, non-value auth and
schema tests, duplicate replay, rejection, delayed acknowledgement, unknown timeout,
DLQ replay, failover and rollback before the next bank starts.

### Wave 3: unified agent memory and tool mesh

1. Deploy the rebuilt fail-closed KoreNet Prime image.
2. Migrate Benjii snapshot records and legacy `korenet_prime_memory` rows into Memory
   MCP with deterministic IDs, source metadata, lineage, hashes and reconciliation.
3. Dual-read and compare; Memory MCP remains the only writer during validation.
4. Re-index canonical records into VectorMesh using the approved embedding deployment.
5. Switch Benjii, chat gateway and every fleet agent to Memory MCP writes plus
   VectorMesh reads; disable legacy writes.
6. Externalize MCP session state, scale VectorMesh across zones, run backup/restore and
   cross-agent recall tests, then retire duplicate storage.

### Wave 4: regional cells

Apply the proven cell, without copying bank credentials, in this order:

1. UK South/UK West
2. Netherlands West Europe/North Europe
3. Canada Central/Canada East
4. USA East US/East US 2/Central US
5. Uganda regulator-approved in-country or sovereign-edge model

No region is promoted from Terraform or pod readiness alone. It must pass the same
application, security, messaging, memory, DR and observability gates.

## Acceptance Gates

OmegaFinal is complete only when all checks pass with retained evidence:

- Zero nginx bank edges, stub images, placeholder values, generated bank IDs,
  fabricated ACKs/POPs, fake SFTP success, unconditional 200s, or mutable image tags.
- Six of six bank adapters use bank-issued contracts and independently scoped identity.
- Invalid/missing callback authentication is rejected; duplicate callbacks produce one
  durable observation.
- Accepted commands have transactional outbox evidence; ambiguous transport has zero
  automatic resends.
- Bank acknowledgement, statement entry, reconciliation result and immutable evidence
  share one correlation lineage.
- Service Bus delivery, DLQ handling, replay, Event Hub mirror and Teams delivery are
  continuously monitored; silence is a failure.
- Every permanent memory survives pod loss and regional failover, is discoverable by an
  authorized second agent, and carries an immutable audit anchor.
- VectorMesh search results reconcile to canonical Memory MCP IDs and versions.
- Regional failure drills meet approved RPO/RTO, and rollback restores the last verified
  digest without replaying uncertain bank instructions.
- Human operator and bank-side certification records are linked in the system of record.

## Concise Conclusion

The current estate contains substantial compute and routing scaffolding, but not a
complete OmegaFinal bank platform. The governing repair is to make six real South
African bank routes whole first, converge all agent memory on Memory MCP with
VectorMesh as its read projection, and then replicate the verified cell to each region.
No deployment should be described as final until every acceptance gate above passes.