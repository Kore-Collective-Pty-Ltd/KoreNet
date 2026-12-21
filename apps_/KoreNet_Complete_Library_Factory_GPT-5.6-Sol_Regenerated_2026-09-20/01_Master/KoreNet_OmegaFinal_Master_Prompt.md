# REGENERATED AUTHORITATIVE EDITION — 2026-09-20

**Generation model:** GPT-5.6 Sol  
**Status:** Integrated OmegaFinal / Bryan Fury / phased Devin implementation edition.

This header records actual model provenance. It does not claim GPT-6 Astra generation.

---

# KoreNet OmegaFinal — Master Implementation Prompt
Inspect the existing repository first. Implement the complete KoreNet ecosystem as a production-grade, evidence-driven, policy-controlled platform while preserving authoritative working components and eliminating duplicates.

TARGET:
GLOBAL → SOVEREIGN CONTROL → GLOBAL FABRIC → REGIONAL FABRIC → BANK WORKLOAD → EDGE → AGENT/NODE → GATEWAYS → APPLICATION SERVICES → LEDGER/PAYMENT/SETTLEMENT → EXTERNAL INSTITUTIONS → EVIDENCE/ATTESTATION/CERTIFICATION.

PLANES:
Sovereign Control; Global; Regional; Bank; Edge; KoreNet Application; Financial/Ledger; Blockchain/Proof; Data/Analytics; Event; Security; Evidence/Observability.

CORE MODULES:
KoreID, KoreIdentity, KoreValues, KoreVault, KorePay/KorePayX, KoreRouter, Kore Oracle, KoreOrchestrator, KoreChain, KoreChain EVM, Hyperledger integration, KoreEntanglementRegistry, KoreNext, KoreInternal, KoreUP, KoreTradex, KoreOne, KoreHQ, KRPT, Sentinel, OmniVision.

PLATFORM:
Azure AKS, ACR, Azure SQL, Cosmos DB where justified, Service Bus, Event Grid, Event Hubs, Key Vault, Managed Identity, private networking, Monitor, Log Analytics, Application Insights, Storage, Logic Apps, Microsoft Fabric/OneLake.

MANDATORY BOUNDARIES:
- Azure SQL is primary operational relational persistence.
- Cosmos DB is for projections/distributed read models where justified.
- Microsoft Fabric/OneLake is analytics; KoreNet Fabric is the application/service fabric.
- KoreID is the identity/correlation spine.
- External bank ledgers are authoritative for actual bank posting.
- Internal ledgers, shadow ledgers, Universal Settlement, Hyperledger and blockchain state are not substitutes for bank evidence.
- No secrets in source control.
- Never fabricate credentials, balances, confirmations, approvals, certifications or endpoints.
- No direct cross-module database access.
- Financial actions are idempotent, auditable and policy-controlled.
- UNKNOWN never silently becomes PASS.
- Rollback considers external transaction state.

LIFECYCLE:
DISCOVER → CLASSIFY → PLAN → VALIDATE → APPROVE → PROVISION → CONFIGURE → CONNECT → TEST → ATTEST → CERTIFY → CUTOVER → OPERATE → RECONCILE → CONTINUOUSLY EVALUATE.

BANK WORKLOAD:
Every bank is independently governed and certified. Parallel preparation is permitted, but provider authorization, credentials, security, rail certification, KYC/KYB/AML, jurisdiction and human approval gates cannot be bypassed.

AGENTS:
Integrate Universal Agent Training. Training, certification, authorization and enablement are separate states.

COMPLETION:
Do not report completion until implementation, tests, infrastructure, security, documentation, evidence, certification, deployment and operational handover artifacts are verified.


---
# BINDING OMEGAFINAL AMENDMENT — 2026-09-20

This amendment is authoritative over any conflicting sequencing or completion language elsewhere in this package. It integrates the 2026-09-19 Bryan Fury architecture review and the phased Devin implementation plan.

## Execution order
0. Preconditions: trustworthy readiness checks, duplicate-fleet reconciliation, synthetic-data quarantine, security remediation, build restoration, participation/licence discovery.
1. Accounting and data foundation: authoritative persistence, immutable double-entry journal, money-as-a-type, safeguarding segregation, provenance-at-write, one DDL author, fail-closed persistence.
2. One bank end-to-end: MX-native ISO 20022, genuine bank-feed ingestion, sanctions screening, settlement gated on external acknowledgement, written reconciliation rules, persistence-boundary idempotency, transactional outbox, KoreEntanglementRegistry.
3. Event/integration and control over real evidence: event fabric, Sovereign Registry, topology reconciliation, attestation, evidence-derived certification and four independent go-live dimensions.
4. Scale-out: second bank by configuration/evidence, explicit sponsor dependencies, honest logical-vs-failure-domain isolation, resilience and tested RTO/RPO.
5. Analytics/DLT/documentation: OneLake only from authoritative operational sources; DLT only for an approved purpose and genuine multi-party endorsement; topology-generated diagrams/docs.

## Truth and evidence rules
- Direct SELECT count(*) is authoritative for table population in the measured estate; do not infer population from unreliable pg_stat counters.
- UNKNOWN never becomes PASS, READY, CERTIFIED or LAUNCH_AUTHORISED.
- IaC existence is CODE_DEFINED, not RESOURCE_PROVISIONED.
- Internal ledger, shadow ledger, Universal Settlement, blockchain/DLT state, generated messages or certificates do not prove external bank posting.
- No external bank posting is asserted without external bank evidence.
- Uncorroborated records retain provenance and cannot contribute to balances, totals, settlement proof or certification.
- External dependencies remain BLOCKED_BY_EXTERNAL_DEPENDENCY until their evidence exists.

## Accounting foundation
The authoritative financial foundation is an append-only double-entry journal. Every posted transaction balances per currency; posted entries are not updated/deleted; corrections use reversals; balances are derived from journal lines. Amount and ISO 4217 currency are inseparable and use integer minor units. Cross-currency arithmetic requires an explicit conversion record.

## First-real-payment gate
Do not generalise bank deployment until one bank can demonstrate a genuine path through INITIATED -> SCREENED -> RELEASED -> ACK_RECEIVED -> RECONCILED -> SETTLED under the rail's actual finality rules. SETTLED must be unreachable without the required external acknowledgement/reconciliation evidence. Synthetic bank acknowledgements cannot satisfy this gate.

## DLT authority boundary
Hyperledger Fabric is not an accounting balance authority. If deployed, it may record agreed facts/attestations and requires a genuine independent counterparty endorsement. The journal remains authoritative for internal accounting balances; the external bank ledger remains authoritative for external posting. Existing Besu block production is not settlement evidence.

## Reporting contract
Every material item is reported as exactly one of: CODE_DEFINED, RESOURCE_DISCOVERED, RESOURCE_PROVISIONED, RESOURCE_HEALTHY, RESOURCE_CERTIFIED, BLOCKED_BY_EXTERNAL_DEPENDENCY. Every implementation session records demonstrated commands/output/evidence, undemonstrated items, and named blockers.

## Critical path
Participation/licence decision -> direct/sponsored model -> addressing/settlement/safeguarding schema -> ISO 20022 canonical model -> genuine bank feed -> external acknowledgement -> reconciliation -> defensible journal -> evidence-derived certification -> LAUNCH_AUTHORISED.

All other topology, edge, agent, analytics, gateway, diagram and DLT work is parallel or downstream and must not be used to imply completion of this critical path.
