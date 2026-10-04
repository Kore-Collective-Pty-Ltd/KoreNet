# E15–E21 Remediation Matrix — 2026-10-02

Remediation of the OmegaFinal E15–E21 gap register plus the mandatory
production data convergence amendment (A1–A42). Statuses are honest:
code-complete does not imply deployed.

| Gap | Requirement | Implementation | Tested | Deployed | Remaining dependency | Status |
|-----|-------------|----------------|--------|----------|----------------------|--------|
| E15 | Durable inbox/outbox — dedupe, replay, DLQ, FinancialEffectId correlation | `pcf/messaging.py` — SQLite-backed `DurableInbox`/`DurableOutbox`, effect-id dedupe, retry→DLQ→replay | `test_lifecycle_ops.py` (5 tests) | No — in-process/SQLite; durable transport wiring pending deployment | Service Bus binding + persistent volume/DB path at deploy | IMPLEMENTED |
| E16 | ClockIntegrityMonitor | `lifecycle_ops.ClockIntegrityMonitor` — source/observed/ingested times, WARNING(5s)/CRITICAL(30s), KRPT_CLOCK_INTEGRITY_* triggers in catalog | 1 test | No — heartbeats not wired to live agents | Scheduled heartbeat feed from Bank Agents/consumers | IMPLEMENTED |
| E17 | BankCapabilityAttestationScheduler | `lifecycle_ops.BankCapabilityAttestationScheduler` — interval-gated revalidation; probe unwired → attestation records `NOT_WIRED` | 1 test | No | Real auth/scope/cert probe per bank + scheduler runner | IMPLEMENTED |
| E18 | DeploymentChangeCorrelationEngine + DeploymentEvent | `lifecycle_ops` — deployment events, change records, "DID_A_DEPLOYMENT_OR_CONFIGURATION_CHANGE_PRECEDE_THIS?" | 1 test | No | Deploy pipeline must emit DeploymentEvent | IMPLEMENTED |
| E19 | EvidenceRetentionExecutor | `lifecycle_ops.EvidenceRetentionExecutor` + `config/omegafinal/evidence-retention.v1.yaml` — ACTIVE/ARCHIVE/LEGAL_HOLD/EXPIRED/ELIGIBLE_FOR_DELETION, audited, dry-run | 1 test (legal hold, dry-run, no invented periods) | No | Compliance-set retention days per jurisdiction | IMPLEMENTED |
| E20 | Contract framework | `authority.BankIntegrationContract` + `compatibility_check` (already existed); per-bank builder `lifecycle_ops.build_integration_contract` populates ONLY from real profile data; `onboarding_gap_package` groups missing fields by function | 1 test | Yes (code) | Per-bank onboarding data | IMPLEMENTED (framework) |
| E21 | Per-bank contract data | `/banks/{b}/integration-contract` + `/onboarding-gaps` — all 46 banks return partial contracts; unknowns = `NOT_PROVIDED`/`UNKNOWN` | 1 test | n/a | BANK INPUT REQUIRED — credentials, SLAs, schemas from bank onboarding | PARTIAL / BANK INPUT REQUIRED |

## Amendment A1–A42 status

| Block | Delivered | Deferred/gated |
|-------|-----------|----------------|
| A1 order | Runbook spec v1.1.0 amended — 16 DATA_CONVERGENCE phases (DC0–DC15) inserted before Genesis; phaseCount 126→142 | — |
| A2–A5 | `pcf/dataestate.py` — DataStoreRecord, `data_estate_inventory`, `data_dependency_graph`, `ProductionDataAuthorityRegistry` + `config/omegafinal/data-authority.v1.yaml` (11 domains, honest current/target) | Live datastore discovery crawl of Azure estate |
| A6 | SQL target declared for PAYMENT_LIFECYCLE / LEDGER_ENTRIES / SETTLEMENT_STATE / TRANSACTION_TWIN / RECONCILIATION_STATE / CASE_STATE / KSSCP_REGISTRY; evidence/event/audit kept on specialist stores | — |
| A7 | `detect_dual_authority` → `DATA_AUTHORITY_VIOLATION` | — |
| A11/A18/A19 | `pre_migration_proof` (POSTGRES_PRE_MIGRATION_PROOF), `migration_reconciliation` (PASS/FAIL gates cutover) | Actual migration execution — governed runbook |
| A16–A24 | `CutoverStateMachine` (10 states, proof-gated), `PostgresDependencyWatcher` (POSTGRES_DEPENDENCY_REMAINS / POSTGRES_WRITE_AFTER_CUTOVER), A28 decommission gate | — |
| A34/A36 | `genesis_gate`, `production_data_authority_gate` → `PRODUCTION_DATA_AUTHORITY_VERIFIED` / NO_GO at `/data/authority/gate` | — |
| A37 | `productionDataAuthorityReady` added to BankReadinessVector; gates `omegafinalReady` | — |
| A38/A39 | Observer detection kinds via watcher/dual-authority; 9 DATA + CLOCK KRPT triggers added to catalog | Live assurance scan wiring |
| A40 | productionReport section added to runbook spec | — |
| A41/A42 | `goLiveGate`, `genesisGate`, `postgresDecommissionGate`, `absoluteDataMigrationRules` in spec v1.1.0 | — |

**Runbook executor:** `omegaFinalProductionLiveRunbookHandler.ts` updated —
142 phases, 15 terminal flags (adds PRODUCTION_DATA_AUTHORITY_VERIFIED),
DATA_CONVERGENCE class, registration test updated (6/6 jest pass).

**Honest state:** zero migrations executed; all PG domains remain
`POSTGRES_AUTHORITATIVE`; the A36 gate correctly returns NO_GO; Genesis
finalisation is blocked pending data authority. No bank is ready.
