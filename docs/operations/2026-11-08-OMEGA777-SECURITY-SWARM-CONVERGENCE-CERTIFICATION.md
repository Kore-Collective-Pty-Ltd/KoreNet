# Omega777 certification remediation: security swarm, convergence and settlement evidence
Date: 2026-11-08
State: OPEN / NOT CERTIFIED
Parent: docs/operations/2026-11-08-KRPT-SENTINEL-OMEGA777-PRODUCTION-CONVERGENCE.md
PR: #8271

## Non-negotiable separation
This work order authorizes source review, diagnostic reads, non-financial fixes, tests, evidence capture and governed release preparation only. It does **not** activate Benjii's swarm, seed assets, pair real customer accounts, alter live ledgers, release liquidity, initiate payments, attest external bank authority, or declare production certification. Any actual production deployment, security-policy change, key rotation, customer-data disclosure, asset movement or bank operation requires the relevant approved release/mandate and authenticated execution. A synthetic or internal ACK is not a bank ACK. A UETR in a local ledger is not confirmation of SWIFT delivery or beneficiary credit.

## Command structure and responsibilities
- **Benjii Prime:** orchestrator of *proposals*, dependency graph, remediation jobs, rollbacks, correlation IDs and approval requests. No autonomous financial execution or bypass of owner kill-switch, PNR, RBAC or maker-checker. Swarm fan-out is permitted only for read-only diagnosis and approved code/test changes until runtime authority is attested.
- **MASS:** read-only fleet situational awareness, heartbeat/silence/anomaly correlation and escalation. No arming, directing agents, modifying bank state, or presenting internal observations as independent evidence. Do not feed Prime's decisions back to MASS as independent corroboration.
- **Sovereign Cloud:** verify IaC and deployed Azure inventory separately, compare drift, enforce workload identity, data residency, Key Vault and SQL Server-only target architecture, validate DR, network policy, event routing and rollback. IaC is not proof of deployment.
- **Inspector Gadget:** lead security assessment, source/dependency/secret/IaC scanning, identity and privilege review, threat model, evidence integrity and critical vulnerability triage.
- **Frontliners:** incident/customer-visible state review, bank-side evidence escalation, SLA ownership, incident communication and traceable ticket handoffs; no fabricated bank contact or ACK.
- **Sniff Sniff:** trace UETR/TRN/correlation/causation/tenant identifiers through ingress, Service Bus, Event Grid/Hubs, Fabric, RTN, bank adapters, vault/ledger events and beneficiary proof; detect missing spans, duplicates, replay, mismatched provenance and unsupported finality.
- **Hummingbird:** L1-L6 forensic tracing, anomalous transitions, message and approval replay, security telemetry integrity, suspicious vault/rail interactions and bank acknowledgment origin validation.
- **Sentinel/Watchdog:** consolidate alarms and health, fail-closed execution and enforce rollback on missing controls; verify monitored agents really run in approved environments.

## Required production topology verification and hydration
1. Enumerate **observed** AKS workloads, namespaces, nodes/supernodes/observers, service identities, endpoints, image digests, release SHA, health probes and active configuration; compare with the canonical topology and report drift.
2. Verify Service Bus namespaces, queues, topics, subscriptions, dead-letter/retry behavior, Event Grid subscriptions, Event Hubs consumer groups, SignalR, Azure Functions, Logic Apps, Dynamics 365, analytics Fabric, Common.Fabric and Hyperledger Fabric (distinct), Besu, SQL Server, gateways and master control planes. A manifest alone is NOT live evidence.
3. Verify every agent's heartbeat, tool grants, approved mTLS/Entra authentication, topic subscriptions, provenance, owner kill-switch and governance. Quarantine unknown/unapproved nodes; do not auto-enroll into bank infrastructure.
4. Hydrate topology/configuration from canonical signed manifests and verified registry observations only. Record source SHA, deployment digest, timestamp, operator, drift and rollback. Never hydrate a synthetic customer balance or fabricated bank participant.
5. Verify customer visibility only against authorized, consented customer account APIs and genuine bank-originated data; enforce tenant isolation, privacy, role-based access and redacted audit views. Mark inaccessible/unverified customers as UNKNOWN, not active.
6. **OmegaUnification + OmegaConvergence:** define single authoritative identity, routing, evidence, ledger-truth, finality and configuration contracts across all Omega tiers. Reconcile divergent registries and stale replicas, preserve independent systems of record and immutable event history. No forced reconciliation by overwriting authoritative bank records.
7. **Rails and ledgers:** verify ISO 20022, SWIFT/gpi, RTGS/SAMOS, ACH/SEPA and approved bank rails individually; end-to-end idempotency, durable outbox/inbox, GL double-entry, liquidity/holds, escrow releases, external bank acceptance, return/reject/recall and reconciliation. Mark rail readiness per bank and per authorization, not globally.
8. **UETRs:** canonical 36-character UUID format, immutable linkage to source instruction, sender/receiver bank identifiers, message IDs and tracking provenance. Verify gpi or bank-authorized query results; sender-only visibility is not beneficiary credit. Escalate missing ACK/camt.054/MT910 and false-positive settlement status.
9. **Universal Visibility / OmniVision:** merge read models and evidence *references* by immutable identifiers, with provenance, version, consent, tenant and confidence; do not merge distinct legal ledger balances or fabricate spendable funds. Expose UNKNOWN, PENDING, DISPUTED, REJECTED, FINAL and VERIFIED_BANK_CREDIT as separate states.
10. **Vaults:** inventory and reconcile vault identifiers, ledger ownership, pairing entitlements, token-chain proofs, custody attestations, account bindings, liquidity holds, reserve requirements and balances. 'Seed' means safe registry/configuration initialization unless independently verified real assets and separately approved funding exist. Never create ledger coins, synthetic assets, bank funds or liquidity claims to satisfy a dashboard.
11. **Vale liquidity bridge:** verify real bridge service, contracts, chain IDs, whitelisted assets, custody authority, price/oracle feeds, settlement legs, FX, limits, sanctions/AML, transaction fees, liquidity availability, replay protection, smart-contract audits, approvals and bank/crypto integration. Use read-only simulation until independently evidenced; do not bridge or release value automatically.
12. **Bank reservation trigger:** KRPT.BANK.RESERVATION.CREATE stays disabled and NOT EXECUTABLE until bank-accepted contract, approved adapter, dual approval, external ACK, expiry/release/reconcile saga and regression tests exist.

## Certification gate matrix
| Gate | Required evidence | Owner | Current assessment |
|---|---|---|---|
| CI compilation/tests | passing fresh GitHub check run on PR HEAD | engineering | BLOCKED: verify-units, deny-postgres, fail-closed failed on prior HEAD |
| SQL Server-only runtime | no production PostgreSQL dependencies/config/health checks; tested SQL migrations | engineering/cloud | BLOCKED: API Program.cs still uses PostgresManagedServicePolicy and AddNpgSql; Sovereign Cloud IaC still provisions PostgreSQL |
| Escrow integrity | EscrowDbContext mappings, migration, compile/test and authentic external anchor handling | engineering/security | BLOCKED: EscrowService references missing FabricDbContext.Escrows/conditions/signatures/disputes/anchors |
| Treasury script | Python compile, fail-closed LICK key path and signing tests | engineering | PATCHED in branch; CI recheck pending |
| Security posture | signed Inspector Gadget, Hummingbird, Sniff Sniff findings; independent human review, no criticals | security | NOT VERIFIED |
| Operational incidents | Frontliners ticket/SLA/evidence pack | ops | NOT VERIFIED |
| Benjii/MASS governance | verified identities, grants, read-only boundaries, signed run results | AI governance | NOT VERIFIED |
| Sovereign Cloud | observed cloud inventory, signed policy compliance, DR test, deployment evidence | cloud/security | NOT VERIFIED |
| Topology and customer visibility | observed node/agent health and bank/customer-authorized source evidence | ops/bank | NOT VERIFIED |
| Ledger/rails/UETR/UV | external bank confirmations, reconciled event lineage and genuine finality | bank/treasury | NOT VERIFIED |
| Vault/Vale bridge | genuine asset/custody proof, chain confirmations, approved contracts and bridge test | treasury/security | NOT VERIFIED |
| MQSGA independent certification | independent signed audit pack, issue closure, residual risk approval | independent auditor | NOT CERTIFIED |
| Omega777 go-live | human change approval, rollback plan and gated release | owner/change board | NOT AUTHORIZED |

## Immediate corrective backlog
- Repair CI errors rather than bypassing tests. For Escrow, add required EF Core DbSets and complete SQL model/migration only after reconciling all referenced entity mappings and persistence semantics; ensure external chain transaction IDs cannot be generated as fictitious hashes.
- Replace PostgreSQL dependencies and health checks only with tested SQL Server-compatible code, and reconcile all sovereign cloud IaC modules and drift. Do not remove health checks merely to make CI green.
- Add automated tests that a disabled, unimplemented bank reservation trigger always refuses dispatch, even with a nominal grant; add proof that internal ledger states never elevate to bank-confirmed without bank-origin evidence.
- Add SBOM, secret scanning, CodeQL/SAST, dependency and IaC scanning, DAST against authorized staging, least-privilege review, container provenance and admission-policy verification. Capture hashes and findings with remediation owners and due dates.
- Build a per-bank/per-customer/per-vault/per-rail evidence ledger with immutable source pointers, signed attestations and unresolved-blocker queue; report UNKNOWN explicitly.
- Re-run all checks on the exact PR head SHA, resolve failures, independently verify live Azure and bank integration, then seek human certification and controlled release approval.

**No system, agent, bank, liquidity bridge or external endpoint was activated by creating this work order.**
