# OMEGAFINAL_UNIVERSAL_SETTLEMENT_GAP_REGISTER — 2026-10-02

Extends `CANONICAL-INVENTORY-2026-10-01.md` and the `omegafinal-20261001`
release status. Classification legend inherited from the inventory.

This pass delivered the **PAYMENT_DELIVERY_CONVERGENCE_GATE** (delivery
finality vector, per-bank finality profiles, PaymentDeliveryProof,
convergence SLA, false-convergence violations, observational evidence-request
vocabulary) inside the existing Payment Confirmation Fabric — no new service
was created (converge-don't-duplicate).

## A. Gaps closed this pass

| # | Gap | Resolution | Evidence |
|---|-----|-----------|----------|
| C1 | No delivery convergence gate — SETTLED/POSTED/VISIBLE/SPENDABLE could collapse into one boolean | `pcf/convergence.py` — PAYMENT_DELIVERY_CONVERGENCE_GATE with 7-leg vector, DELIVERY_FINAL only on full required convergence | `services/payment-confirmation-fabric/pcf/convergence.py` |
| C2 | No per-bank finality contract | `pcf/profiles.py` — BankDeliveryFinalityProfile registry (FNB, Standard Bank, ABSA, Investec, JPMorgan, Wells Fargo, BofA + default); unavailable evidence declared honestly | `services/payment-confirmation-fabric/pcf/profiles.py` |
| C3 | No immutable delivery proof | PaymentDeliveryProof — canonical-JSON SHA-256, minted only at DELIVERY_FINAL | `convergence.py::_delivery_proof` |
| C4 | No false-convergence detection | Violation rules: SPENDABLE_WITHOUT_CUSTOMER_LEDGER, VISIBLE_WITHOUT_BANK_GL, RECONCILED_WITH_OPEN_BREAK, AVAILABLE_UNDER_HOLD, CREDIT_WITHOUT_SETTLEMENT → CONVERGENCE_EXCEPTION | `convergence.py::_violations` |
| C5 | Post-GL legs unobservable in the fabric | New evidence collectors: `settlement.posting_visibility`, `settlement.payment_status_view`, `payment_visibility_state`, `finality.payment_finality`, `settlement.payment` | `pcf/pg_source.py` EVIDENCE_SQL + DEPENDENT_SQL |
| C6 | No convergence SLA measurement | Per-segment latencies + headline `settlementFinal->deliveryFinal` KPI vs KORENET_INTERNAL_SLO targets | `convergence.py::_sla_segments` |
| C7 | No KRPT events for delivery/convergence | `KRPT.PAYMENT.DELIVERY_FINAL` + `KRPT.PAYMENT.CONVERGENCE_VIOLATION` registered in canonical catalog; `krpt.convergence.*` transitions emitted by watch loop | `config/krpt/canonical-trigger-catalog.json`, `pcf/events.py`, `pcf/watch.py` |
| C8 | No evidence-request vocabulary for stalled payments | Observational verbs only (GET_BANK_STATUS/GET_TRANSACTION/GET_LEDGER_ENTRY/GET_ACCOUNT_REPORT/GET_AVAILABLE_BALANCE/RUN_RECONCILIATION/GET_SETTLEMENT_STATUS) emitted as `missingEvidenceRequests` — never instruction-carrying | `convergence.py::_LEG_REQUEST` |
| C9 | CLOSED could masquerade as SETTLED | Explicit `closedOutcome`: CLOSED_DELIVERED / _RETURNED / _REVERSED / _REJECTED / _EXCEPTION / OPEN | `convergence.py::_closed_outcome` |

## B. Open gaps (carried + new)

| # | Component | Lifecycle stage | Problem | Impact | Severity | Dependency | Recommended remediation | Owner | Status |
|---|-----------|-----------------|---------|--------|----------|-----------|------------------------|-------|--------|
| G1 | All banks | BANK_ACCEPTED → SETTLEMENT_FINAL | `settlement.bank_ack` = 0 rows; no external bank ack evidence for any payment | No payment can progress past internal states with external proof | **Critical** | Bank-side ack feeds (H2H/API/SWIFT) | Bind at least one live bank ack channel (StdBank H2H is closest) | Bank integration | BLOCKED_EXTERNAL |
| G2 | Statement feeds | CUSTOMER_LEDGER_POSTED | `inward_statement_entries` has no live bank feed | Beneficiary credit can never be PROVEN | **Critical** | Bank statement API/SFTP/camt | Onboard one statement feed (CSOB SK MultiCash collector exists, suspended pending routing) | Bank integration | BLOCKED_EXTERNAL |
| G3 | Balance/availability | AVAILABLE, SPENDABLE | No bank AIS/available-balance feed bound to any bank profile | available/spendable legs stay UNOBSERVED even after posting | High | Bank AIS grants | Profile `unavailable_evidence` already declares this; bind balance feed per bank | Bank integration | BLOCKED_EXTERNAL |
| G4 | settlement.payment state machine | full lifecycle | 0 rows — state machine never exercised end-to-end | Canonical lifecycle unproven in production | High | Payment executor wiring | Exercise via governed dry-run payment through koresettle + rail sync | Platform | OPEN |
| G5 | BANK.* canonical topics | messaging | 9-topic canonical topology absent; functional equivalents exist | Correlation surface fragmented | Medium | Infra provisioning | Provision canonical topics or formalise the existing equivalents in config | Platform | OPEN |
| G6 | LedgerEntries | ledger truth | 0 rows — LedgerEntries pipeline inactive | KoreNet-side ledger leg absent | High | Ledger service activation | Activate LedgerEntries writer or retire the schema | Platform | OPEN |
| G7 | KoreDisbursementOrchestrator | instruction dispatch | Component not found in repo/cluster | EMP001-class dispatch path absent | High | Implementation | Implement or rebind to `RB-PAYROLL-SETTLEMENT-DISPATCH-001` | Platform | OPEN |
| G8 | EscrowSettlements hygiene | reconciliation | 443 DUPLICATE_PENDING_VOID + 17 ACE_OVERLAP + 1 ERRONEOUS rows | Reconciliation noise; dup-protection correctly trapped them | Medium | Recon sweep runbook | Governed cleanup runbook (void finalisation) | Ops | OPEN |
| G9 | Event Grid topics | messaging | All 3 topics have zero subscriptions (orphaned) | Dead endpoints | Low | az eventgrid | Subscribe or decommission | Platform | OPEN |
| G10 | `payment_visibility_state` writers | VISIBLE/AVAILABLE | Table exists (sentinel worker) — writer coverage per bank unverified | Visibility legs depend on ingestor + ops evidence only | Medium | Sentinel visibility worker | Verify which producers write the table per bank | Platform | OPEN |
| G11 | Bank agent last-mile verbs | observation | Agents accept push events + SB pull; `GET_*` observational verbs defined but no agent endpoint dispatches them yet | Universal Settlement cannot actively re-request missing evidence | High | bank-agent-node endpoint work | Add read-only observation endpoints to bank-agent-node per verb set | Platform | OPEN |
| G12 | PCF deployment | delivery | convergence gate ships with PCF 1.1.0 — needs governed rollout | New gate not yet serving in cluster | Medium | Governed rollout (golive.proposeRolloutRunbook → runbook-executor) | Rollout under health-gated proposal + confirmation phrase | Ops | OPEN |
| G13 | mcp-payments MCP binding | tooling | Local MCP client binding issue (session affinity), cluster workload healthy | Tooling gap only | Low | Devin MCP re-registration | Re-register server in client config | Platform | OPEN |
| G14 | Suspense monitoring | delivery | suspense evidence source (`received_not_credited`) declared in authority matrix; no dedicated suspense feed bound | SUSPENSE_EXCEPTION can't fire without evidence | Medium | Bank suspense-ledger visibility | Bind suspense/unallocated feed where bank exposes it | Bank integration | BLOCKED_EXTERNAL |
| G15 | edge-ug cluster | infrastructure | API server DNS unresolvable (RG deleted — confirmed stale context) | One edge cluster dead | Low | Azure | Already removed from contexts; confirm manifests don't target it | Platform | CLOSED 10-01 |

## B.2 Master Addendum assurance layer (PCF 1.2.0, this pass)

| # | Capability | Implementation | Status |
|---|-----------|----------------|--------|
| A1 | DeliveryFinalityVector 11 legs | `pcf/convergence.py` — settlementFinal, bankReceived, bankAccepted, bankGlPosted, customerLedgerPosted, visible, available, spendable, sourceReconciled, destinationReconciled, endToEndReconciled; per-leg status+timestamp+source+classification+evidenceRef+confidence+traceId | IMPLEMENTED |
| A2 | PaymentFlightRecorder | `pcf/flightrecorder.py` — append-only hash-chained, correction-append model, JSONL sink (`PCF_FLIGHT_RECORDER_DIR`), `verify_chain()` | IMPLEMENTED |
| A3 | ProtectedTransactionAssuranceProfile | `config/omegafinal/protected-transaction-assurance.v1.yaml` + `pcf/protected.py` — 13 entities, exact configured-identifier matching only (EMP-*/BEN-*/KORE-ENT-*); 11 BOUND, 2 DECLARED (KoreNation, KoreChain — no configured IDs yet) | IMPLEMENTED |
| A4 | Hold/blocking model + reason provenance | `pcf/assurance.py` — §10 states, §11 provenance, §34 age buckets, UNKNOWN_HOLD preserved | IMPLEMENTED |
| A5 | Blocking localisation | `localise_blocking` — LAST_AUTHORITATIVE_SUCCESSFUL / FIRST_FAILED boundaries | IMPLEMENTED |
| A6 | Route integrity + failover gate | `detect_route_mutation` (KRPT.PTA.ROUTE_MUTATION), `evaluate_failover` — permit only NOT_ACCEPTED+NOT_SETTLED+NO_VALUE_MOVEMENT; control holds → BLOCKED; ambiguous → MANUAL_REVIEW | IMPLEMENTED |
| A7 | Balance corroboration | `balance_deltas` from inward_statements open/close — corroborating only, never sole proof | IMPLEMENTED |
| A8 | Peer baseline + selective-treatment | `peer_baseline` (P50/P95/P99, min n=5), `cohort_comparison` (ANOMALY_DETECTED / POTENTIAL_SELECTIVE_BLOCK — no intent inferred), `explanation_checklist` (§29) | IMPLEMENTED |
| A9 | Cases + evidence packs | `CaseRegister` forward-only lifecycle, `sla_evidence_pack`, `investigation_package` | IMPLEMENTED |
| A10 | Endpoints | `/payments/{id}/assurance`, `/flight-recorder`, `/investigation-package`, `/sla-evidence-pack`, `/protected/cohort` (masked), `/cases` | IMPLEMENTED |
| A11 | KRPT.PTA triggers | 19 triggers in new PTA domain (catalog now 64 domains / 632 triggers) | IMPLEMENTED |
| A12 | Agent observation channel | `settlement.agent_observations` evidence kind (OBSERVED) — bank-agent API/bank-node channel rows feed bankReceived/bankAccepted | IMPLEMENTED (table binding pending — G2-class) |
| A13 | Bank Agent `GET_*` dispatch | Observational verbs defined; bank-agent-node endpoints not yet implemented | OPEN (G11) |
| A14 | Config tamper monitor loop | config hashes computed at load; continuous drift watcher not yet scheduled | OPEN |
| A15 | §64 tests | Recorder tamper/correction, exact-match-only, hold ageing, localisation, failover incl. test-18 rejection, false DELIVERY_FINAL rejection, cohort stats, cases — 54/54 pass | IMPLEMENTED |

## B.3 Evidence & Ops Fabric (PCF 1.2.0, Master Addendum §1-§111)

| # | Capability | Implementation | Status |
|---|-----------|----------------|--------|
| E1 | BankEvidenceAccessProfile | `pcf/evidence_access.py` + `config/omegafinal/bank-evidence-access.v1.yaml` — 46 banks auto-discovered from KSSCP feed catalog; per-capability classification (§4); §5 readiness chain never shortcuts authorisation | IMPLEMENTED |
| E2 | Access-request workflow | `AccessRequestRegister` + §12 lifecycle (DECLINED terminal — no bypass); §11 destination routing per evidence type | IMPLEMENTED |
| E3 | BankEvidenceGateway | `pcf/gateway.py` — 25 canonical verbs (§17), §34/§35 envelopes, §36 classification (BANK_REPORTED never advances legs), adapter dispatch — no fabricated endpoints | IMPLEMENTED |
| E4 | EvidenceVault | append-only hash-chained records, field-level masking (§91), unhealthy → OBSERVABILITY_FAILURE alert | IMPLEMENTED |
| E5 | MissingEvidenceResolver | leg→verb recovery map (§43); exposed per-payment on assurance block | IMPLEMENTED |
| E6 | Ops messaging | `pcf/opsmessaging.py` — §30 vocabulary (no instruction verbs — §55 verified), §32 replies, §31 case dedupe, §51 routing, §52 reported-resolved ≠ closed | IMPLEMENTED |
| E7 | TransactionTwin + replay | `pcf/twin.py` — §67 twin, §81 replay w/ STATE_RECONSTRUCTION_MISMATCH, §73 identifier graph, §74-75 hop graph, §76 repair states, §77 return/reversal lifecycle, §78 GlobalDuplicateValueGuard | IMPLEMENTED |
| E8 | Observer/Supervisor/Certificate | `pcf/supervisor.py` — §95 disagreement detection, §96 sweep + safe actions only (§97), §98-99 certificate mint+verify, §61/§83/§84 revocation/capability/schema-drift detection, §100 SLA root cause, §108 daily report | IMPLEMENTED |
| E9 | KRPT.BEV domain | 22 triggers — evidence missing/conflict/access-required/auth-failure/credential-expiry, ops ack/response, case lifecycle, revocation, schema drift, reconstruction mismatch | IMPLEMENTED |
| E10 | Endpoints | `/banks/evidence-access`, `/banks/{b}/evidence-access`, `/evidence/access-requests`, `/evidence/audit`, `POST /payments/{id}/evidence-request/{verb}`, `/payments/{id}/twin`, `/payments/{id}/certificate`, `/ops/cases`, `/assurance/daily-report` | IMPLEMENTED |
| E11 | Live bank adapters | Gateway adapter hooks exist; no bank API adapter is wired because zero channels are credentialed (all 46 = AVAILABLE_CREDENTIAL_MISSING for feed capabilities) | BLOCKED_EXTERNAL — G1/G2/G3 stand |
| E12 | Ops sender transport | `BankOperationsMessagingGateway(sender=...)` pluggable; SB sender wiring pending deployment | OPEN |
| E13 | §105 chaos tests + §103 DR RPO/RTO | Circuit-breaker/staleness/conflict covered in unit tests; full infra chaos + DR drills are deployment-time | OPEN |
| E14 | Daily report fleet scan | `/assurance/daily-report` currently reports registry/case/recorder state; fleet-wide bank_reports scan needs DB conn wiring | OPEN |

### §112-§152 authority/readiness/controls layer (addendum round 3)

| # | Gap | Note | Status |
|---|-----|------|--------|
| E15 | Durable inbox/outbox (§125) | `FinancialEffectId` + `FinancialEffectLock` implemented in-process; durable at-least-once transport is a deployment concern | OPEN |
| E16 | Clock-drift monitors not scheduled (§118) | `check_clock_drift` exists; agent/consumer heartbeat feeds not wired | OPEN |
| E17 | Production change correlation (§133) | Config hashes captured in `incident_snapshot`; deploy/credential/route change-feed correlation needs deployment signals | OPEN |
| E18 | Access attestation scheduler (§134) | `attest_access` + `expiry_forecast` implemented; periodic run is deployment scheduling | OPEN |
| E19 | Retention/deletion engine (§148) | Category/jurisdiction retention is declared policy; purge executor not built | OPEN |
| E20 | Governed helm rollout | KSSCP images published (`:77.7.7`); `helm upgrade` is a governed deployment action — not performed | OPEN |
| E21 | Bank integration contracts (§122) | `build_integration_contract` + `/banks/{b}/integration-contract` + `/onboarding-gaps` now emit partial contracts from real config (unknowns stay NOT_PROVIDED); full data needs bank onboarding | PARTIAL |

### Data-convergence amendment gaps (A-series)

| # | Gap | Note | Status |
|---|-----|------|--------|
| D1 | Live datastore crawl | `data-authority.v1.yaml` declares 11 domains from repo discovery (Npgsql estate + `korenetprog.postgres…` + AzureSql host); full Azure-side enumeration pending | OPEN |
| D2 | PG→SQL migration execution | `CutoverStateMachine` + proofs implemented; actual migration is a gated runbook + SQL target provisioning (`KoreNet.AzureSql` exists) | BLOCKED_EXTERNAL |
| D3 | Attestation/clock probes | Schedulers implemented; live agent heartbeat + auth probes unwired (honest `NOT_WIRED`) | OPEN |
| D4 | Retention values | Executor + policy file ready; `retentionDays` unset pending Compliance-set periods (never invented) | BLOCKED_EXTERNAL |
| D5 | cert-manager CRD missing | RESOLVED ANALYSIS: combined model proven — GoDaddy/KV sync for single-label + cert-manager ACME (`azure-sp-issuer`/`letsencrypt-prod`, DNS-01) for two-label hosts; `B1_REQUIRED_ACTION = INSTALL_CERT_MANAGER` + ClusterIssuer provisioning, gated. See `CERTIFICATE-CONTROL-PLANE-INVENTORY.md` | BLOCKED_EXTERNAL (authorised install pending) |
| D6 | Orphaned ConfigMap collisions | RESOLVED ANALYSIS: all 5 orphans = same chart under deleted `korenet-akskoreneet` release; 4/5 byte-identical to canonical, jpm-config differs only in `AUTHORIZED_SIGNERS` (Benjii Prime merge). Classification: SAFE_TO_ADOPT ×5 (jpm signer flagged for review). Adoption plan prepared. See `ORPHAN-RECONCILIATION-PLAN-2026-10-02.md` | BLOCKED_EXTERNAL (authorised mutation pending) |

## C. Honest verdicts (anti-overclaim)

- `BANK_GL_POSTED` and `CUSTOMER_LEDGER_POSTED` are **provable only via
  bank-originated evidence** — the gate returns UNOBSERVED for every payment
  in the estate today, which is the correct honest state, not a defect.
- `finality.payment_finality` flags satisfy a leg ONLY when the corresponding
  `*_ref`/`evidence_pack` fields are populated — bare internal flags classify
  DERIVED and are stripped by the authority gate.
- Nothing in this pass moved value, originated an instruction, or declared a
  bank externally connected. All financial execution remains behind the
  existing gates (confirmation phrase + PNR + approval envelope).
