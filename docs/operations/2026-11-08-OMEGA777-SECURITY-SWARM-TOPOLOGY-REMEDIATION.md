# Omega777 certification closure — security, swarm, topology, ledgers, vaults and Vale
**Date:** 2026-11-08 · **Status:** SOURCE REMEDIATION IN DRAFT PR — **NOT CERTIFIED / NOT DEPLOYED**  
**Control programme:** WO-KRPT-OMEGA777-PROD-20261108  
**Read-only machine preflight:** `Scripts/certification/omega777_security_preflight.py`; CI `.github/workflows/omega777-security-preflight.yml`.

## 1. Who does what (review assignments, NOT live-execution claims)

| Participant | Authorized certification responsibility | Forbidden shortcut |
|---|---|---|
| **Benjii Prime** | Governed single-authority orchestration of dependency graph, fleet rollout proposals, inventory, canaries, rollback and independent acceptance packets; verify actual Prime identity/federation, never assume it | No unsupervised deployment, financial execution, permission escalation or self-certified approvals |
| **MASS (Benjii Mass)** | Observe only: independent heartbeat/exception/event and node-topology correlation; publish anomalies as advisory observations | No decision, authorization, execution, state mutation, or reflecting Prime's conclusions back as independent evidence; the current MASS code must be reconciled with this charter |
| **Inspector Gadget** | Defensive code/infrastructure security, bank and legal authority provenance, SAST, secrets, SBOM/CVE, identity, HSM, separation-of-duties, sanctions provider, audit hash chain, independent evidence packs | Never sign its own MQSGA certificate or declare a bank confirmed an event |
| **Frontliners** | Read-only operational acceptance: support readiness, customer account ownership/consent/visibility, bank-channel escalation, incident/SLA and customer-impact canaries | No customer balances, bank receipts or participation invented from internal records |
| **Sniff Sniff** | Durable transaction tracing, anomaly, risk, authenticated event lineage, replay/duplicate detection, tamper/clock checks, DLQ investigation and trace coverage | No synthetic clean-risk result, no static sanctions clearance, no in-memory-only final audit |
| **Hummingbird** | L1-L6 UETR/pacs/MT and provenance tracing through gateways, banks, ledger mesh and settlement; classify missing/partial hops separately from real bank finality | Internal hops cannot be promoted to beneficiary credit or settlement |
| **Sovereign Cloud** | Region-bound AKS, workload identities, Azure SQL, Service Bus, Event Grid, Event Hubs, SignalR, policy, Key Vault/HSM, network, replication, monitoring and backed-up restore | IaC presence ≠ live deployment; no unreviewed cloud cutover |
| **Independent MQSGA assessor** | Verify artifacts against deployed hashes and external authority, sign findings and issue an explicit decision | An agent, repo PR, synthetic signature or internal seal cannot self-certify |

The repository contains agent manifests and services for the named participants; no authenticated live agent-task invocation, Prime/MASS orchestration or Sovereign Cloud deployment was available from the GitHub-only connector in this session. They are **assigned review owners pending verified launch**, not reported as audit signatories. MASS governance source: `AFRA_GLOBAL/28_AI/BENJII_MASS.md`. Prime runbook: `docs/runbooks/benjii-prime.md`.

## 2. Findings with concrete source remediation

| ID | Severity | Evidence (repository path) | Source fix / disposition |
|---|---|---|---|
| F-001 | P0 | `KoreNet.Common/Krpt/KrptTriggerRegistry.cs`, `KrptDispatcher.cs` | **Fixed in PR:** catalog `enabled:false` is now enforced before any handler/grant; reservation remains disabled until bank-source acceptance |
| F-002 | P1 | `execute_royal_sikhomo_kingdom_sovereign_perpetual_treasury (1).py` | **Fixed in PR:** LICK signer scope and fail-closed missing key; Python/CI result required |
| F-003 | P1 | `KoreNet.API/Program.cs` | **Fixed in PR:** SQL Server/TLS connection path replaces invalid production Npgsql branch; migration and authentication must still be tested |
| F-004 | P1 | `Fabric.Data/Data/FabricDbContext.Escrow.cs`, `FabricDbContext.cs` | **Fixed in PR:** escrow sets and explicit schema mappings; database migration deployment remains unverified |
| F-005 | P0 | `KoreNet.API/Services/SniffSniffAiService.cs` | **Fixed to fail closed:** removed synthetic benign anomaly and hard-coded pseudo-sanctions acceptance; real sanctions and risk provider still missing |
| F-006 | P1 | `Hummingbird.Module/TracingService.cs` | **Fixed in PR:** trace with missing bank hops cannot report `COMPLETED`; independent bank receipt checks still missing |
| F-007 | P0 | `KoreNet.API/Services/ValeLiquidityBridgeAdapter.cs` | **Fixed in PR:** a reachable Vale service is NOT bank funding evidence; per-account authenticated provider proof still missing |
| F-008 | P0 | `Escrow.Module/Services/EscrowService.cs` | **OPEN:** caller-supplied funding may become `FULLY_FUNDED` without bank source; refund marks `REFUNDED` and synthesizes a hash without external refund; release conditions, role and settlement proofs require invariant verification |
| F-009 | P0 | `korenet_infrastructure/services/global_ledger_merge_sync_orchestrator.py` | **OPEN:** GODMODE fallback JWTs, 365-day self-issued privileges and override headers; must move to verified OIDC/mTLS short-lived scoped identity and signed execution grant before any ledger merge |
| F-010 | P1 | `KoreNet.API/Services/ValeLiquidityBridgeService.cs` | **OPEN:** successful HTTP receipt can lead to fabricated fallback `TX-` identifier; forbid false transaction references, distinguish accepted vs bank-completed |
| F-011 | P1 | `SniffSniff.Module/Services/SniffSniffService.cs` | **OPEN:** process-local `ConcurrentDictionary` traces are not a durable external evidence chain |
| F-012 | P1 | `infra/sovereign-cloud/bicep/main.bicep` and `modules/postgres.bicep` | **OPEN:** sovereign IaC still includes PostgreSQL while current platform policy requires Azure SQL; design and verified migrations needed |
| F-013 | P0 | `services/omniview/docs/VISIBILITY_REPAIR_ENGINE_V2.md` and UV repair runtime | **OPEN:** forced credit, GL repair, virtual visibility and bank officer PDFs must be proven NOT to generate synthetic beneficiary credit or imply bank finality; external-only attestations gate spendable |
| F-014 | P1 | `korenet_infrastructure/services/mass_orchestrator.py` versus `AFRA_GLOBAL/28_AI/BENJII_MASS.md` | **OPEN:** the implementation advertises mutating global orchestration while MASS's charter is read-only correlation; resolve authority split under Prime with tests |
| F-015 | P0 | AKS, bank adapters, SWIFT, rail contracts, bank Service Bus topics, live Entra identities | **OPEN:** live inventory, bank-side enrolment, UETR returns, MT910/camt.054 and beneficiary postings unavailable for independent verification |
| F-016 | P0 | `KoreNet.API/Services/ValeLiquidityBridgeAdapter.cs` and external Vale/partner mandates | **OPEN:** healthy endpoint, unsupported release contract and no per-account funding verification; cannot claim bridge fully funded, paired or production ready |

**Evidence rule:** Each finding closes only with a code/diff reference AND passed tests AND actual environment evidence if runtime-related; financial items also require authenticated institutional receipts and independent reviewer sign-off. Mark **BLOCKED** when any evidence is missing. SAST/source checks cannot alone issue MQSGA clearance.

## 3. Benjii Prime governed swarm release — mandatory dependency order

1. **DISCOVER:** inventory actually deployed image digests, namespaces, fleet members, tenant and service identities, bank-origin authorization, mTLS cert chains, router ACLs, Service Bus subscription filters and DLQs, SQL/AAD, Fabric gRPC, Event Grid, Event Hubs, SignalR, ledger sync and vault/rail integrations. Compare declared and live topology; distinguish KoreNet-hosted agents from bank-side deployments.
2. **ATTEST:** require signed workload identity, version, approved service ownership, minimally scoped RBAC and policy; verify external General Benjii federation identity explicitly. Unverified endpoints remain unavailable, with no fallback to an in-cluster impersonation.
3. **SHADOW:** canary-read-only execution of Inspector Gadget, Sniff Sniff, Hummingbird, Frontliners and MASS; collect secure heartbeat, trace IDs, failure/timeout budget, bus receipts, queues, offsets, drift, idempotency and non-repudiation. Instrument negative tests (lost ACK, duplicate UETR, stale balance, orphaned nodes).
4. **CANARY:** Prime may **propose** rolling out a small, selected and already approved set of agents; apply only through existing protected CI/CD with immutable images, Entra/OIDC, maker-checker, PNR, rollback plan and explicit authorized release gate. MASS reports independent observations; no self-arming or hidden execution.
5. **SCALE:** require a clean canary, verified rollback, no unaudited service rights, healthy DLQ/retry/retention and fleet liveness before batch rollout. Keep a signed inventory of agent versions and contact point.
6. **PROVE:** production readiness needs bank and business acceptance, no false visible/spendable, independent MQSGA audit and owner approval. A "swarm released" label without execution telemetry is a finding, not a success.

## 4. Unification/convergence, customer visibility, UETRs, UV, ledgers and rails

Establish one correlatable source-of-truth tuple:
`tenantId, ownerAccountRef, authorizedBankParticipant, sourceSystem, rail, uetr, transactionId, correlationId, causationId, bankEvidenceRef, ledgerEntryId, vaultId, idempotencyKey, observedAtUtc, proofClass`.

- **MERGE:** combine *references and observations*, not money, bank accounts, claims, or balances. Do not merge distinct UETRs or invent identifiers. Preserve source lineage, consumer offsets and regulatory retention.
- **SYNC:** ledger truth + ledger finality + PCF + ULL + Satoshi Settlement + Universal Settlement + SWIFT/ISO/RTGS/STP; document actual adapters, checksums, retry contracts and 2-phase journal. Internal `POSTED` is not external bank `CREDITED`.
- **UV/HYDRATION:** customer-visible balances reflect authenticated account-holder entitlements and verified external or properly attested internal ledger state. Display `PENDING_BANK_EVIDENCE` / `RECONCILIATION_REQUIRED` rather than `SPENDABLE` when bank credit, holds, reversals or finality are unproven. Do not expose another tenant's account or assume bank online access.
- **TRACE:** Hummingbird L1–L6 and Sniff Sniff must preserve bank-sourced UETR receipts where available, missing hops, correlation breakpoints, duplicate/replay markers, timestamps and source hashes; unverifiable trails remain open exceptions.
- **TOPOLOGY:** prime/supernodes/nodes/observer nodes, agent gateways, control planes, financial rail gateways and fabric/mesh remain separate trust boundaries. Use mTLS/attested workloads and proven service discovery, not registry-only participation.
- **REPAIR:** permitted safe automated actions are read-only inventory, schema validation, index repair for internally owned data with approved scope, queue replays with idempotency, telemetry repair and rollback planning. External bank holds, bank status, GL posting, vault balance funding and payment settlement always require validated authorization and actual source proofs.

## 5. Vault seeding and Vale liquidity bridge — production acceptance

No vault can be "seeded" by adding a ledger entry without matching real assets. For each vault/pair require signed beneficial ownership, independent custodian/bank/exchange statement or on-chain proof as applicable, currency/asset decimals, holder rights, locked/available split, liabilities/encumbrances, custody freshness, pricing provenance, account mapping, idempotent initial-booking journal, two-person approval and reconciliation test. Verify reverse/removal compensation and no double recognition of mirrored collateral. A shadow vault is explicitly labelled unverified.

Vale phases: confirm provider reachability **separate** from banking entitlement; validate signed provider agreements and bank-account ownership; establish per-account statement/balance evidence and verified liquidity quote; reserve idempotently with actual provider reference; reconcile hold expiry/release; approve drawdown separately; execute only with explicit bank/treasury authority; compare bank acknowledgment and beneficiary credit; test rollback, no double drawdown and missing ACK handling. Contract gaps: provider-status is NOT funding evidence, and missing transaction reference is NOT a transaction.

## 6. Certification decision gates

| Gate | Required evidence | Current disposition |
|---|---|---|
| Static security / unit CI | All blocking checks pass and test artifacts/commits match | **RUNNING / PARTIAL** in PR #8271 |
| Security fleet | Named reviewers' **actual** attested task execution, coverage, findings and approvals | **NOT VERIFIED** |
| Benjii Prime / MASS / Sovereign Cloud | Authenticated runtime, charter separation, control plane canary, signed cloud topology inventory | **NOT VERIFIED** |
| Nodes, bank buses and bank authority | Independent institution acceptance, signed participation and error/ACK receipts | **NOT VERIFIED** |
| All vaults and Vale liquidity | Bank/exchange/on-chain custody evidence, real funds, accepted provider contracts | **NOT VERIFIED** |
| Ledger, UETR, UV and customer visibility | End-to-end independent receipts, SQL and bank reconciliation, RBAC, no synthetic finality | **NOT VERIFIED** |
| MQSGA Omega777 certificate | Independent audit, all critical gates closed, signer identity, separate owner authorization | **BLOCKED** |

**Non-negotiable:** no bank payment, live reservation, ledger credit, vault seed, forced visibility promotion, sovereign/fleet cutover, legal launch or production-go-live can be executed or represented as completed by this document or PR. The previously recorded four Stage 1 payments and separate Kore Collective Bangladesh Stage 2 transfer remain DRAFT/NOT AUTHORIZED.
