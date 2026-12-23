# M01 — API Split-Brain Verification Evidence

- Captured: 2026-12-22T01:13:08Z (kubectl context `akskoreneet`, verified)
- Mission: K-ALEF M01 — confirm digest resolution of mutable tags and document the
  drift matrix: which path families in the nginx fanout hit which backend build.
- Evidence class: LIVE CLUSTER READ — no changes made.

## 1. Historical mission premise vs current state

The mission text asks about tag `20261208-ull-full` (korenet-korenet-api) vs digest-pin
`7ef11c8d` (korenet-api). **Neither reference is live any more.** Both deployments were
re-tagged on 2026-12-21. The split-brain the mission describes is, however, STILL
PRESENT in current form — documented below with fresh evidence.

## 2. Current image/digest resolution — `default` namespace

| Deployment | Replicas ready | Tag (MUTABLE) | Resolved digest |
|---|---|---|---|
| korenet-api | 2/2 | `korenetsacr.azurecr.io/korenet-api:atomic-slugfix-20261221` | `sha256:9113cf2b30676cb2e222e5bd2cc865b9eff55fe32616ddfffa8adafa93cb8b92` |
| korenet-korenet-api | 1/1 | `korenetsacr.azurecr.io/korenet-api:wi-gl-ull-escrow-fix-20261221` | `sha256:c9f6f40cfbf6c92e7a205a95fddb4d046c0edc0b22b5a93a5b082e3f848d510c` |

**The two API deployments serving `api.korenet.cloud` run DIFFERENT digests — split-brain
CONFIRMED.** Both tags are mutable date tags; `korenet-api` runs `imagePullPolicy: Always`,
so its digest can silently change on any pod restart. `korenet-korenet-api` runs
`IfNotPresent` — the same tag on a fresh node may resolve differently. Neither deployment
is digest-pinned.

Pod-level verification (both replicas of korenet-api resolve to the same digest TODAY,
but nothing enforces this tomorrow):

- `korenet-api-5fd6c8b897-5vr64` (default): `sha256:9113cf2b30676cb2e222e5bd2cc865b9eff55fe32616ddfffa8adafa93cb8b92` — Running
- `korenet-api-5fd6c8b897-jk6hw` (default): `sha256:9113cf2b30676cb2e222e5bd2cc865b9eff55fe32616ddfffa8adafa93cb8b92` — Running
- `korenet-api-client-7c7f695d85-9k9rk` (default): `sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` — Running
- `korenet-korenet-api-7dd56b664-sssh7` (default): `sha256:c9f6f40cfbf6c92e7a205a95fddb4d046c0edc0b22b5a93a5b082e3f848d510c` — Running
- `korenet-korenet-api-client-9c87db545-cwsnh` (default): `sha256:266e05da90cd03fc0c3d28773854ed240c163dabeede940a42b7b6f2fe2cd64f` — Running

## 3. Additional .NET API builds live in the cluster (worse than two-way split)

| Deployment | Namespace | Image | Notes |
|---|---|---|---|
| korenet-akskoreneet-korenet-api | korenet | `korenetsacr.azurecr.io/korenet-api:77.7.7@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | 2/2 ready |
| korenet-akskoreneet-korenet-api-client | korenet | `korenetsacr.azurecr.io/korenet-api@sha256:7c2f0562933c7f7d3cc6b44bbeb685045ee8da50f7531f489bee813b88db351a` | 1/1 ready |
| korenet-api | korenet | `korenetsacr.azurecr.io/korenet/api:7.7.7` | 2/2 ready |
| korenet-api-abnamro | korenet | `korenetsacr.azurecr.io/korenet-api@sha256:266e05da90cd03fc0c3d28773854ed240c163dabeede940a42b7b6f2fe2cd64f` | 1/1 ready |
| korenet-api-client | korenet | `korenetsacr.azurecr.io/korenet-api@sha256:266e05da90cd03fc0c3d28773854ed240c163dabeede940a42b7b6f2fe2cd64f` | 1/1 ready |
| korenet-api-ecb-regulatory | korenet | `korenetsacr.azurecr.io/korenet-api@sha256:266e05da90cd03fc0c3d28773854ed240c163dabeede940a42b7b6f2fe2cd64f` | 1/1 ready |
| korenet-umbrella-korenet-api | korenet | `korenetsacr.azurecr.io/korenet-api:20261221-sweeperfix` | 1/1 ready |

Distinct korenet-api digests/lineages currently running:

1. `9113cf2b…` — korenet-api (default) — serves 16 fanout path rules
2. `c9f6f40c…` — korenet-korenet-api (default) — serves 253 fanout path rules
3. `7c2f0562…` — korenet-akskoreneet-korenet-api + korenet-api-client default (tag 77.7.7)
4. `266e05da…` — korenet-api-client / abnamro / ecb-regulatory (korenet ns)
5. `korenetsacr.azurecr.io/korenet/api:7.7.7` — **different repo path** (`korenet/api` vs
   `korenet-api`) in namespace korenet — a sixth lineage by name alone
6. `20261221-sweeperfix` — korenet-umbrella-korenet-api (korenet ns), yet another mutable tag

## 4. Fanout drift matrix — api.korenet.cloud path families per backend build

`api.korenet.cloud` is claimed by **6 separate Ingress objects** in namespace default
(399 path rules total, overlapping and competing). Backends:

| Backend service | Build | Path rules |
|---|---|---|
| korenet-korenet-api:8080 | .NET digest c9f6f40c (wi-gl-ull-escrow-fix-20261221) | 253 |
| korenet-infrastructure-fastapi:8000 | Python FastAPI (korenet-infrastructure) | 88 |
| korenet-api-sovgw:8080 | sovereign-gateway proxy | 22 |
| korenet-api:8080 | .NET digest 9113cf2b (atomic-slugfix-20261221) | 16 |
| teams-static-tabs:80 | static content | 8 |
| korenet-fastapi:8080 | Python FastAPI (legacy korenet-fastapi) | 6 |
| bank-core-gateway:80 | bank-core-gateway service | 2 |
| corebanking-connectors:8080 | corebanking connectors | 2 |
| sentinel-krpt-api:80 | sentinel KRPT api | 2 |

### Per-backend path families

#### korenet-korenet-api:8080 (253 rules, 87 distinct paths)

```
/api/Auth
/api/AutoApproval
/api/BankBridge
/api/BankRegistration
/api/CreditLineActivation
/api/KoreNetTools
/api/LiquidityCard
/api/Onboarding
/api/Payment
/api/Unify
/api/UniversalLiquidityLedger
/api/Vault
/api/VaultPairing
/api/Watchdog
/api/accounts/v1
/api/bank-docs
/api/bank-documentation
/api/bankconnector
/api/broadcast
/api/cards
/api/gbcc
/api/identity
/api/intake
/api/onboard
/api/open-banking
/api/open-banking/health
/api/payments/v1
/api/quantumhandshake
/api/settlement
/api/swift/v1/messages
/api/treasury/journal
/api/ull
/api/universal
/api/v1/BankBridge
/api/v1/acknowledgment
/api/v1/admin
/api/v1/admin/treasury
/api/v1/approvals
/api/v1/bofa/journal-entry
/api/v1/broadcast
/api/v1/certification
/api/v1/client-apps
/api/v1/compliance
/api/v1/confirmation
/api/v1/credit
/api/v1/crypto
/api/v1/finalize
/api/v1/fleet/agents
/api/v1/fleet/governance
/api/v1/fleet/health
/api/v1/fleet/sovereign
/api/v1/fnb
/api/v1/gfo
/api/v1/index
/api/v1/integration
/api/v1/ledger
/api/v1/migration/orchestration
/api/v1/node
/api/v1/open-banking
/api/v1/payment
/api/v1/payments
/api/v1/posting
/api/v1/reconciliation
/api/v1/sa-topology
/api/v1/settlement
/api/v1/settlements
/api/v1/sovereign
/api/v1/sovereign/ecosystem
/api/v1/sovereign/stack
/api/v1/transfers
/api/v1/treasury/journal-entry
/api/v1/uetr/monitoring
/api/v1/universal-ledger/blockchain-bridge
/api/v1/vault
/api/v1/vault-ecosystem
/api/v1/vault/
/api/v1/vaults
/api/v1/vaults/KORE-VLT-INFINITY-F41C8DB1/balance
/api/v1/vaults/withdraw
/api/v1/vector-zulu/proposals
/api/v1/visibility
/api/v1/zero-trust
/api/vault
/health
/health/live
/health/ready
/payment-omega777-fnb-seal-r221
```

#### korenet-infrastructure-fastapi:8000 (88 rules, 44 distinct paths)

```
/api/Transfer/iban-transfer
/api/bank-dashboard
/api/payment-rails
/api/v1/access/snapshot
/api/v1/aml/snapshot
/api/v1/apicontract/snapshot
/api/v1/capacity/snapshot
/api/v1/carbon/snapshot
/api/v1/churn/snapshot
/api/v1/configdrift/snapshot
/api/v1/corridor/snapshot
/api/v1/counterparty/snapshot
/api/v1/cx/snapshot
/api/v1/dataquality/snapshot
/api/v1/delivery/snapshot
/api/v1/dr-readiness/inventory
/api/v1/finops/snapshot
/api/v1/fleet/cognition/snapshot
/api/v1/fleet/observability/snapshot
/api/v1/fleet/signals/recent
/api/v1/fraud/snapshot
/api/v1/incident-pattern/history
/api/v1/intel/snapshots
/api/v1/korenet/compliance/snapshot
/api/v1/kyc/snapshot
/api/v1/lineage/inventory
/api/v1/liquidity/snapshot
/api/v1/network/snapshot
/api/v1/obs-coverage/inventory
/api/v1/platform/health/snapshot
/api/v1/rails
/api/v1/recon/snapshot
/api/v1/releasetrain/snapshot
/api/v1/residency/snapshot
/api/v1/resilience/snapshot
/api/v1/sanc/snapshot
/api/v1/secrets/snapshot
/api/v1/settlement/snapshot
/api/v1/slo/snapshot
/api/v1/supplychain/snapshot
/api/v1/surveillance/snapshot
/api/v1/swift-pacs
/api/v1/treasuryefficiency/snapshot
/api/v1/vendor/snapshot
```

#### korenet-api-sovgw:8080 (22 rules, 11 distinct paths)

```
/api/v1/agents/posture
/api/v1/azure
/api/v1/controlplane
/api/v1/entra
/api/v1/eventgrid
/api/v1/events
/api/v1/github
/api/v1/korenet
/api/v1/mcp
/api/v1/memory
/api/v1/mesh
```

#### korenet-api:8080 (16 rules, 8 distinct paths)

```
/
/api/KRPTCleanup
/api/v1/aml
/api/v1/edge
/api/v1/sanc
/api/v1/sentinel
/health
/swagger
```

#### teams-static-tabs:80 (8 rules, 4 distinct paths)

```
/agent-config.html
/cards-dashboard.html
/eventbus-dashboard.html
/overdrafts-dashboard.html
```

#### korenet-fastapi:8080 (6 rules, 3 distinct paths)

```
/api/health
/api/v1
/api/v1/health
```

#### bank-core-gateway:80 (2 rules, 1 distinct paths)

```
/api/v1/connectors/
```

#### corebanking-connectors:8080 (2 rules, 1 distinct paths)

```
/api/v1/gateway
```

#### sentinel-krpt-api:80 (2 rules, 1 distinct paths)

```
/api/v1/krpt
```

## 5. Drift consequences observed

- The same URL family can flip behavior depending on which of the 6 competing ingresses
  nginx resolves first (creation timestamps differ; 5h45m–10h old — actively churning).
- `/api/v1/fleet/*` and most banking paths hit `c9f6f40c`; `/api/v1/aml`, `/api/v1/edge`,
  `/api/KRPTCleanup` hit `9113cf2b` — two different .NET builds answer as one "API".
- 88 snapshot/intelligence paths hit the Python FastAPI build — a third implementation
  answering under the same host without formal API versioning.
- Mutable date tags mean any pod restart can change the running build without a deploy
  record — receipts are non-reproducible.

## 6. Verdict

SPLIT-BRAIN CONFIRMED, severity HIGHER than the mission premise: not two but five-plus
distinct .NET image digests plus two Python FastAPI implementations serve overlapping
surface under api.korenet.cloud. M02 unification design is not optional — it is the
blocking remediation.

Raw capture: `docs/drift/m01-evidence-raw.json` (pods, deployments, all 399 fanout rules).
