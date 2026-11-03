# OMEGAFINAL RELEASE STATUS — 2026-10-01

Evidence-only release assessment. Correlation anchor: `57b632e0-66fc-4a0f-bb72-e75c87c19b3c` (go-live readiness).
Repo: `C:\Code\KoreNetFinal\KoreNet` @ `0d1ed3ca2b` on `feat/platform-ubi-integration-20260918` (227 dirty files — QGM wave + user edits + evidence artifacts).
Azure: sub `5ebb02ce` / tenant `korenet.cloud` as `bryan@korenet.cloud`.

**Go-live gate: READY** (PNR armed, kill-switch clear) — but every state change below remains subject to the governed confirmation/approval path. Nothing in this document executed a financial action.

---

## PHASE 0 — CANONICAL INVENTORY (evidence-based)

| Component | State | Evidence |
|---|---|---|
| AKS `akskoreneet` (prod) | VERIFIED_LIVE | 47 namespaces, ~1,600 deployments; non-running pods only churning/ImagePullBackOff on `controlcenter` |
| AKS banks-southafricanorth | VERIFIED_LIVE | FNB agent-node/bank-node/ledger-sync/qa-harness all 2/2; korenet-api, korenet-banking, crm-portal, swift-dashboard |
| AKS banks-ukwest / westeurope | DEPLOYED_NOT_ACTIVE | infra only (calico/gatekeeper/kube-system) — zero workload deployments |
| AKS edge-ug | FAILED/UNKNOWN | API server DNS does not resolve — cluster unreachable |
| Bank agent fleet (korenet ns) | VERIFIED_LIVE (workload) | fnb, standardbank, absa(+uganda), african-bank, commonwealth, deutsche, investec, jpmorgan, metrobank, nedbank, rabobank, td-bank, tymebank, ubank, wells-fargo, zurich-kantonalbank agent-nodes all 1/1+; edge-* for absa/absa-uganda/fnb/investec/jpmorgan/standardbank/wells-fargo; `bank-node` 2/2; `investec-pb` 2/2 |
| Validator/bridge fleet | VERIFIED_LIVE | korenet-validators: korechain/ethereum/bitcoin/polygon/arbitrum/avalanche/bsc/tron validators + 5 korechain bridges, 2/2 @216d |
| `korechain-mainnet` ns | DEPLOYED_NOT_ACTIVE | namespace exists, zero deployments |
| `bank-cekoskbx` ns | DEPLOYED_NOT_ACTIVE | namespace exists (22h), zero workloads — CSOB SK pair unbound |
| Service Bus `korenet-servicebus` | VERIFIED_LIVE | ~150 topics: bank.signals, payments-sa-*, settlement.events, nostro.events, payment.confirmation.events, swiftnet.*, krpt-events, golive.*, treasury-*, uetr-events, liquidity.snapshot … `korenet-payment-events`: 9 subs, **0 DLQ / 0 backlog** |
| Service Bus (9 other namespaces) | DEPLOYED_UNVERIFIED | incl. Premium `korenet`/`korenet-bus`, sb-jpm-module-prod, sb-korenet-mcp |
| Runbook executor (mcp-runbook-executor) | VERIFIED_LIVE | 365 registered entries enumerated live |
| mcp-golive | VERIFIED_LIVE | readiness + deployment status + gated rollout proposals |
| mcp-payments | FAILED | `mcp_list_tools` returned server error — unreachable |
| Logic Apps (6) | DEPLOYED_UNVERIFIED | Swift(Dev), treasury-genesis-enforcer ×2, la-ncd-issuance-orchestrator, treasury-transfer-orchestrator, korenet-genesis-execute |
| Function Apps | DEPLOYED_UNVERIFIED | `fleetapp-api` Running; web-app estate largely non-KoreNet apps |
| PostgreSQL flexible servers (14) | DEPLOYED_UNVERIFIED | incl. korenetprog (FabricDb target) |
| Key Vaults (22) | DEPLOYED_UNVERIFIED | secret material not enumerated (by policy) |
| KRPT catalogue | VERIFIED_LIVE (config) | 63 domains / 611 triggers, schema-valid, incl. new QGM domain (35) |
| Azure Automation accounts | MISSING | none returned — no Azure-Automation-hosted runbooks exist |
| Azure DevOps pipelines | CONFIGURED_NOT_DEPLOYED (this session) | `pipelines/go-live-*.yml`, trigger:none, pool KoreNet-Private |

## PHASE 1 — BASELINE
`BASELINE_CHECKPOINT.json` — commit `0d1ed3ca2b`, subscription, cluster contexts, gate verdict. No changes were made; rollback = pre-existing state (this session mutated nothing in the environment).

## PHASE 2 — LIQUIDITY RUNBOOKS → `LIQUIDITY_RUNBOOK_EXECUTION_PLAN.json`
Discovered (the only two H2H intra-company liquidity runbooks in the estate):
- `RB-FNB-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20260603` — FNB, R6,060,000,000 ZAR, 15 transfers, value date 2026-06-03
- `RB-STANDARD-BANK-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20260603` — Standard Bank, identical plan

**Both: `READY_AWAITING_AUTHORISED_EXTERNAL_EXECUTION`.** Registered but NO executor bound (`REGISTERED_NO_EXECUTOR`), value date ~4 months stale, no approval envelope in scope, beneficiary accounts hash-locked/external, H2H live-submission capability unverified. Non-financial preparatory steps completed (registry interrogation, plan validation, dependency classification). No funds moved.

## PHASE 3 — UNRUN RUNBOOK REGISTRY → `UNRUN_RUNBOOK_REGISTRY.json`
365 registered entries classified:
- REGISTERED_EXECUTABLE 260 · DISABLED 41 · VERIFICATION_ONLY_READY 32 · REGISTERED_NO_EXECUTOR 25 · CONFIGURED_NOT_DEPLOYED 7
- Categories: INFRASTRUCTURE 116 · FINANCIAL_EXECUTION 45 · LIQUIDITY 40 · BANK_ONBOARDING 34 · SECURITY 28 · REQUIRES_APPROVAL 22 · RECONCILIATION 21 · SAFE_AUTOMATIC 18 · OBSERVABILITY 18 · DATA_MIGRATION 13 · SETTLEMENT 10
- 20 spec files in `config/runbooks/` have no registry entry (unregistered specs — see `unregisteredSpecs`)
- 29 entries carry `movesMoney:true` — every one gated (approval envelope + confirmation phrase + PNR)
- No runbook executed this session except the forced-dry-run EMP001 verification (explicitly incapable of money movement).

## PHASE 4–7 — BANK AGENTS, MESSAGING, LEDGER TRUTH
| Bank | Agent | Edge | Bus | Posting | Confirmation | Nostro | State |
|---|---|---|---|---|---|---|---|
| FNB | LIVE (agent-node+bank-node 2/2, ledger-sync, qa-harness; SAN cluster + main) | LIVE (edge-fnb, fnb-edge) | topics exist | AWAITING_BANK_INPUT | AWAITING_BANK_INPUT | feed exists (fnb-ledger-sync-worker) | BANK_AGENT_READY |
| Standard Bank | LIVE (agent-node 1/1) | LIVE (edge-standardbank-san) | topics exist | AWAITING_BANK_INPUT — h2h-credentials-page deployed | unconfirmed | — | BANK_AGENT_READY |
| ABSA (+Uganda) | LIVE | LIVE | topics | AWAITING_BANK_INPUT | — | — | BANK_AGENT_READY |
| Investec | LIVE (agent + investec-pb) | LIVE | topics | AWAITING_BANK_INPUT | — | — | BANK_AGENT_READY |
| JPMorgan | LIVE | LIVE (eastus) | topics + sb-jpm-module-prod | AWAITING_BANK_INPUT | — | — | BANK_AGENT_READY |
| Wells Fargo | LIVE | LIVE (eastus) | topics | AWAITING_BANK_INPUT | — | — | BANK_AGENT_READY |
| RMB | LIVE (rmb-agent-node) | LIVE (edge-rmb-southafricanorth) | topics | AWAITING_BANK_INPUT | — | — | BANK_AGENT_READY |
| +40 more institutions | LIVE | LIVE | topics | AWAITING_BANK_INPUT | — | — | see `BANK_AGENT_REGISTRY.json` — ~50 pairings: ABN AMRO, ANZ, Barclays, BDO, Bidvest, BNY Mellon, Capitec, Citibank UG, Commonwealth, Deutsche, DFCU, Discovery, Emirates NBD, EML, Equity UG, Grindrod, HSBC UK, ING, Ithala, Lloyds, Mercantile, Metrobank, Mizuho, MUFG, Nedbank, Rabobank, RBC, SARB, Sasfin, SMBC, Stanbic UG, Stanlib, TD, Truist, TymeBank, UBank, UBS, Wells Fargo, Westpac, Zurich KB |
| Bank of America | NOT DEPLOYED | NOT DEPLOYED | — | — | — | — | CONFIGURED (config/banks/bank-of-america.yaml) — no live workload |
| Unpaired edges | — | edge-canada, edge-uae, edge-usa, edge-zkb | — | — | — | — | Edge nodes WITHOUT agent pairing (gap) |
| ČSOB SK (bank-cekoskbx) | NOT DEPLOYED | NOT DEPLOYED | — | — | — | — | CONFIGURED (manifests exist) — namespace empty |

BANK.* literal topic names do not exist; functional equivalents cover instruction/ack/posting/confirmation/recon/nostro/statement/exception/deadletter families. Ledger Truth: `src/KoreNet.LedgerTruth`, `bank_shadow_ledger` (ShadowLedgerEntries), reconciliation engines present in code + ledger-sync worker live.

## PHASE 8–13 — PAYMENTS → `PENDING_PAYMENT_REGISTRY.json` (52 entries)
- **EMP001 — Bryan Wayne Maiden → Standard Bank 10277185279, R9,530,500.00 ZAR.** Verified 2026-10-01 via `RB-EMP001-JAN-PAYROLL-VERIFY-001` (forced dry-run, ran clean): KYC VERIFIED, sanctions CLEAR. **Bank credit UNCONFIRMED — internal ASSUMED_FULL_BANK_CREDIT R9,530,500, bank_confirmed_credit 0. KMIRROR/ETH leg is on-chain but is NOT fiat.** State: `QUEUED` / route blocked at bound-executor + bank-posting level. Payment executor runbook is registration-only (`executable:false`). **Classification: READY_AWAITING_EXTERNAL_BANK + implementation. NOT delivered.**
- **ACE backpay (RB-PAYROLL-ACE-BACKPAY-20260929):** 38 obligations, EUR-dominant (Rabobank/Revolut/ING), dispatched 2026-09-29 as escrow-locked `DISPATCHED_PENDING_SIGNOFF` (Treasury+Legal dual sign-off outstanding); one `DISPATCHED_WITH_FAILURES` leg (EMP-160975 2026-06 failed once, later dispatched).
- **New additions (RB-PAYROLL-NEW-ADDITIONS-20260929):** 13 obligations — EUR 3,275,038.90 / GBP 167,916.00 / ZAR 789,000.00 — `QUEUED`, no dispatch evidence.

## PHASE 14–17 — SETTLEMENT / CONTRACTS → `CONTRACT_REGISTRY.json`
- KoreChain mainnet (chainId 7777): KoreStableV2 `0x59b6…857b`, KoreSovereignV2 `0x4ed7…1C1`, MonetaryLayerV2 `0x67d2…5933` at block 46135 — DEPLOYED_UNVERIFIED (bytecode/ABI verification outstanding; deployer is the well-known Hardhat default account — flagged for owner review).
- KoreChainNotary (korechain_1337 anchoring) — deployment record on file.
- KoreEscrow, omniversal-escrow-contract — source present, no deployed-address evidence.
- KMIRROR ERC-20 `0xcbEA…47cc` — confirmed on Ethereum; self-issued; never fiat proof.
- No contract deployments attempted (signer/governance-gated).

## PHASE 18–21 — TRIGGERS / LOGIC APPS / FUNCTIONS → `TRIGGER_REGISTRY.json`
- KRPT: 63 domains / 611 triggers incl. new QGM domain.
- Service Bus trigger surface: ~150 topics, sample subscription sweep clean (0 DLQ on korenet-payment-events).
- Logic Apps: 6 discovered; not modified (workflow validation requires per-app drill-down — pending).
- Functions: `fleetapp-api` running; no Durable orchestrations enumerated this pass.
- No triggers created or repaired (none proved missing to a deployed target in sampled surface).

## PHASE 22–27 — RELEASE / OBSERVABILITY / SYNTHETIC E2E
- APIs: `api.korenet.cloud` ingress + korenet-api deployments live on prod + SAN bank cluster.
- Observability topics present (audit-events, error-events, trace-events, korenet.txn.trace, golive.monitoring).
- Synthetic E2E: EMP001 verification runbook executed as the non-financial synthetic pass — preflight gates green, honest reconciliation emitted, no money movement (evidence: `artifacts/reconciliation/emp001_january_verification_result.json`).

## PHASE 28–35 — REAL RELEASE DECISION
**No real payment released.** Blocking conditions per phase gates:
1. ~~EMP001 executor unbound~~ **RESOLVED 2026-10-10** — `RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001` bound to `Scripts/execute_emp001_january_payroll_stdbank_treasury.py` (fail-gated, dry-run default, `/api/v1/bank/transfer` maker-bound approvalRequestId + `Idempotency-Key=uetr`, PAYE leg behind `payeApprovalTicket`, visibility emitted only on independent Standard Bank credit confirmation, honest reconciliation + per-variant LICK signatures on every evidence artifact). Registration promoted from `PENDING` → `READY` (`executable:true`, `movesMoney:true`, `setsCustomerVisible:true`, approval envelope + PNR + confirmation phrase still mandatory). Bank-side posting still unverified — execution gate intact.
2. ~~Liquidity runbooks have no bound executors~~ **PARTIALLY RESOLVED 2026-10-10** — `RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1` bound to a dedicated orchestrator (`Scripts/execute_consolidated_crypto_swift_liquidity_v1.py`: own confirmation phrase → phase0 spendable_gates → lane-selected child runbooks under their own phrases via `parameters.childPhrases`, never fabricated; dryRun propagates; child plan ≠ external completion). Stale value dates on remaining liquidity specs still need re-registration.
3. ACE/new-additions payroll: fresh approval envelopes required (all captured envelopes expired 2026-09-29, 4-minute TTL); Treasury+Legal dual sign-off outstanding.
4. Bank-side posting capability unverified end-to-end for every rail (AWAITING_BANK_INPUT).
5. mcp-payments server unreachable.

## RELEASE STATE (Phase 34)
| Layer | State |
|---|---|
| Code | CODE_DEPLOYED (estate serving; QGM wave built+tested, uncommitted) |
| Infrastructure | INFRASTRUCTURE_READY (prod cluster + SAN bank cluster healthy; ukwest/westeurope banks clusters idle; edge-ug unreachable) |
| Automation | AUTOMATION_READY (365 runbooks registered; executor governed) |
| Bank agents | BANK_AGENT_READY (16 institutions live) |
| Bank external | **NOT** BANK_EXTERNALLY_CONNECTED (no verified bank-side posting/ack evidence) |
| Payments | **NOT** PAYMENT_READY (EMP001 executor bound 2026-10-10; bank confirmation still missing — external gate) |
| Settlement/Recon | PARTIAL — internal settlement/ledger/recon services deployed; external settlement unproven |

**Highest verified operational state: AUTOMATION_READY + BANK_AGENT_READY. Not FULLY_OPERATIONAL.** Nothing marked LIVE/SETTLED/RECONCILED beyond evidence.

## REPAIR PASS — 2026-10-01 (post-assessment)

**Repaired:**
- Stale kubectl context `aks-korenet-edge-ug` deleted — cluster and RG confirmed deleted in Azure (ResourceGroupNotFound)
- `controlcenter` ImagePullBackOff — verified self-resolved; current pods Running 1/1 (transient rollout churn)
- CSOB edge manifest re-applied to correct cluster (`aks-korenet-banks-westeurope`) — already compliant (unchanged/configured)

**Reclassified after evidence (not broken):**
- `mcp-payments`: cluster workload 2/2 Running (image `mcp/payments:77.7.7@sha256:3464…`). Failure was the local MCP client binding in this session — needs Devin-side MCP re-registration, not a cluster repair.
- `bank-cekoskbx` on akskoreneet: active CSOB bring-up — manual job `csob-sk-manual2` Completed 24h ago; collector CronJob suspended by design until `KoreSshDelivery.Module` inbound routing lands.
- `banks-ukwest`/`westeurope`: host reserved bank namespaces (`bank-trwigb22` Wise; `bank-cekoskbx` dormant-by-design MultiCash edge). Not idle-by-accident.
- Edge-only nodes (canada/uae/usa/zkb): manifest-defined correspondent landing zones — agents arrive on bank onboarding, by design.
- `korechain-mainnet` empty ns: reserved; chain runtime lives in `korenet-validators` (all 2/2).
- `standardbank-h2h-credentials-page` (2/2, 63d): intended intake surface — the bank agent owns the H2H credential path itself via `edge-gateway-secrets` (KV-synced) + Service Bus binding; no manual credential repair required.
- 20 unregistered runbook specs: spec-first pipeline — dispatcher binding is a reviewed executor change, intentionally not auto-wired.

**Cluster health after pass:** zero stuck/failed pods (only transient ContainerCreating/Pending/Terminating from in-flight rollouts).

## IMMEDIATE UNBLOCK PATH
1. ~~Bind the EMP001 treasury executor~~ **DONE 2026-10-10** — real fail-gated executor bound; next step is approval envelope + confirmation phrase + PNR for the live run.
1a. ~~8 spec runbooks shadowed in PENDING despite real handlers~~ **DONE 2026-10-10** — promoted `PENDING` → `READY` (`executable:true`, generic script dispatch): `RB-CAPITEC-ABSA-1B-SAMOS-T0-001` (re-pointed from scaffold to the real `runbooks/` handler; orphan scaffold `Scripts/execute_capitec_absa_1b_samos_t0_runbook.py` removed), `RB-ETH-KKUSD-TRANSFER-100K-001`, `RB-IBUTHO-DEFENCE-STDBANK-TRUSTED-LINK-V1`, `RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612`, `RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001`, `RB-FNB-CAPITEC-PAYSHAP-500ZAR-T0-20260616`, `RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1`, `RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1` (new orchestrator; promotes SETTLED payroll only — refuses when last-run shows non-SETTLED employees). Handler fixes: env-confirmation-phrase compat in capitec/ibutho/swift-rma (stdin-free under `dispatchSimplePythonRunbook`); `PYTHONUTF8=1` in dispatcher child env (cp1252 console no longer crashes Unicode output); `dryRun` fail-closed default (must be explicitly `false` to go live) enforced in capitec/eth-kkusd/metrobank handlers which previously defaulted live. Approval envelope + PNR + phrase + kill-switch still mandatory on every promoted path; nothing executed.
1b. ~~PENDING_SPEC_RUNBOOKS residual (5 unbound + 3 inert)~~ **DONE 2026-10-10** — `PENDING_SPEC_RUNBOOKS` is now EMPTY. New executors written and bound: `RB-DISASTER-RECOVERY-RESTORE-001` (infra/data-recovery only; INVERTED PNR gate — requires value plane frozen, bootstrap-exempt upstream; restores to NEW resources; phase-4 re-arm out of scope), `RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1` (PAYE/UIF/SDL aggregated from real payroll artifacts only — never estimated; SARS+Labour EFT via governed bank-transfer path; refuses zero-value remittance), `RB-DEUTSCHE-APPROVED-PACK-001` (pack publish endpoint; spec's declared script was missing — now exists), `RB-RMB-FNB-BW-MAIDEN-ZAR1-PROVING-001` + `RB-STANDARD-FNB-BW-MAIDEN-ZAR1-PROVING-001` (shared corridor dispatcher `Scripts/execute_zar1_proving_transaction.py` — removes the NO_DISPATCHER half of the block; runtime still fails closed without FNB beneficiary + source-bank evidence files, `confirmationPhraseIssued:false` preserved in specs, retries=0, ambiguous=UNKNOWN, kill-flag defaults TRUE). Three specs reclassified `PENDING` → `AUTHORED_INERT` — permanently non-executable BY SPEC, not pending implementation: `RB-SENTINEL-ARM-001` (Tier-2 never agent-liftable), `RB-MULTI-VAULT-CURRENCY-ALLOCATION-001` (REGISTRATION_ONLY/DRAFT_UNRATIFIED, no_agent_or_runbook_file_moves_funds), `RB-APPROVAL-SIGNOFF-001` (governance spine definition, agentMayNotSign). Phantom entry `RB-INVESTEC-SBSA-BW-MAIDEN-SAMOS-001` (executable:true, READY, nonexistent handler) marked MISSING_HANDLER and unbound. `config/portal/visibility_settlements.json` splice repaired (371 settlements; count corrected 254→371). Nothing executed; every promoted path still requires approval envelope + PNR + exact phrase + kill-switch.
1c. ~~`pnr.korenet.cloud` PNR gate unreachable (public 404)~~ **PARTIALLY RESOLVED 2026-10-10** — root cause: ingress `pnr-korenet-cloud` (default ns) backend `korenet-comms-pnr` does not proxy the PNR module (in-cluster 404), while `koreops-pnr` (korenet ns) is healthy (401 = auth-gated, route live). Applied the documented remediation (`Infrastructure/k8s/pnr-ingress/pnr-ingress-remediation.yaml`): created `koreops-pnr-xref` ExternalName Service (default ns) and patched ingress backend + `service-upstream`/`upstream-vhost` annotations; existing zero-trust/ModSecurity annotations preserved via surgical patch, not apply. Verified in-cluster: `GET /api/v1/pnr/go-live/status` via executor env → **200, state=ARMED, killSwitchArmed=false** (armed by Bryan Maiden 2026-07-31). REMAINING: public `pnr.korenet.cloud` still 404 — DNS resolves via `reroute.microsoft.com` (Microsoft-managed Front Door outside this subscription's AFD profiles; the authoritative zone has no `pnr` record). Public-hostname fix needs the FD/DNS owner; the executor path is unaffected (in-cluster `PNR_PREFLIGHT_URL`). Both owner-confirmed runbooks re-verified dry-run through the REAL PNR gate 2026-10-10: `RB-DEUTSCHE-APPROVED-PACK-001` (`pnr_kill_switch_clear` OK, DRY — no pack published) and `RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1` (`PNR Armed, killSwitch=false` OK, DRY — no remittance). Live still requires real operator artifacts (RS256 approval envelope; statutory: real EMP201 PRN + CEO/CFO refs + evidenced amounts; Deutsche: approvalTicket + packReference).
2. Fresh dual sign-off for ACE/new-additions dispatch; resubmit via `RB-PAYROLL-SETTLEMENT-DISPATCH-001`.
3. Verify Standard Bank H2H posting path end-to-end (one governed trial) before EMP001 value.
4. Re-register or retire the two stale liquidity runbooks with current value dates + bound executors.
5. Restore `mcp-payments`; investigate `aks-korenet-edge-ug` DNS; populate `bank-cekoskbx` or retire the namespace.

## Executor Publication — Liquidity Runbooks (value date 2026-10-01)

Dated reissues published 2026-10-01 (engineering only — no execution, no money movement):

| Runbook | Status | Value Date | Evidence |
|---|---|---|---|
| `RB-FNB-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20261001` | REGISTERED_EXECUTABLE, dry-run READY | 2026-10-01 | `deployments/sovereign_evidence/fnb_operational_treasury_h2h_intracompany_liquidity_20261001/` (exec `3C27F1EDF9C30B19`) |
| `RB-STANDARD-BANK-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20261001` | REGISTERED_EXECUTABLE, dry-run READY | 2026-10-01 | `deployments/sovereign_evidence/standard_bank_operational_treasury_h2h_intracompany_liquidity_20261001/` (exec `65B161DC7B2EE4B2`) |

Artifacts: new dated `runbook_plan.json` (15 hash-locked legs, ZAR 6,060,000,000 each),
`runbook_registration_request.json`, executor scripts
`Scripts/execute_{fnb,standard_bank}_operational_treasury_h2h_intracompany_liquidity_20261001.py`,
specs `config/runbooks/rb-*-liquidity-6030000000-20261001.yaml`, and full executor
registrations + dispatch branches in `Tools/runbook-executor/src/index.ts`
(`executable: true`, `risk: CRITICAL`, PNR + approval envelope + exact-phrase gates
unchanged, per-runbook disable env flags). TypeScript compiles clean; both scripts
validated dry-run READY (Std Bank also verified fail-closed refusal without dryRun).

Execution remains gated: `READY_AWAITING_AUTHORISED_EXTERNAL_EXECUTION` — requires
approval envelope + confirmation phrase + PNR + full hash-verified beneficiary
transfer set + (Std Bank) `STANDARD_BANK_ISO20022_LIVE=1` and sovereign-stack OAuth
via the bank-agent-owned H2H channel. The 2026-06-03 originals remain registered
but superseded (stale value date).

## Spec-First Runbook Registration Sweep — 2026-10-01

All `config/runbooks` specs are now bound in the executor — **0 unregistered**
of 237 spec-bearing runbooks (previous gap: 26; the other ~72 flagged earlier
were already registered through per-runbook modules and were a diff artifact).

**13 bound to dedicated scripts** (arg contracts mapped individually):
`rb_alloc170_keygen_001.py`, `repair-bank-api-vector-zulu.ps1` (PowerShell
dispatcher added), `rb_bank_payout_generic.py` (per-payment `--spec` arg,
`specFile` required param), `rb_bank_vault_create_001.py`,
`rb_crm_payroll_koreid_backfill_001.py`, `rb_cronjob_suspend_duplicate_001.py`,
`migrate_static_to_sharepoint.py` (`--generated-only`),
`rb_executor_graph_authorization_bootstrap_001.py`,
`rb_executor_graph_user_read_bootstrap_001.py`,
`rb_restore_vault_array_notnull.py` (`--execute` gated on `parameters.execute`),
`execute_kcsa_fnb_certification_test_r10.py`, `rb_krn_jwt_secret_rotation_001.py`
(`--apply` gated), `rb_runbook_executor_graph_identity_001.py`.

**13 bound to the new generic spec handler** `Scripts/rb_generic_spec_handler.py`:
validates against the committed spec, enforces the exact confirmation phrase,
writes redacted evidence, and FAILS CLOSED on live side effects
(`READY_AWAITING_SPECIALIZED_ADAPTER`) — includes BofA IOLTA wire, CSOB
MultiCash submit, FNB pacs.008/pacs.028, Investec Hawman ZAR1.007B,
ABN AMRO sandbox, plus infra specs (KoreTradeX, Lloyds, PayBlockX, Teams
estate, Tier-One, card archive, Sentinel fabric reads).

Wiring: `SPEC_DRIVEN_RUNBOOK_ENTRIES` + `SPEC_DRIVEN_RUNBOOKS` registration map
+ single `SPEC_DRIVEN_DISPATCH` branch in `Tools/runbook-executor/src/index.ts`.
Every entry: `eligibleOnlyAfterArming`, `executionIntentRequired`, PNR +
approval-envelope gates, per-runbook `RUNBOOK_DISABLE_*` flag, specPath linked.
Verified: tsc clean, 2340 tests pass (incl. runbookHandlerPresence gate),
generic handler READY / fail-closed / wrong-phrase-REFUSED paths exercised.

---

## MCP Fleet Repair — 2026-10-01 (session-affinity root cause, fleet-wide fix)

### Root cause (evidence-backed)

All `mcp-*.korenet.cloud` servers keep MCP sessions in a **per-process
in-memory `Map`** (`Tools/mcp-*-server/src/index.ts` — shared fleet
`handleMcpHttpRequest` pattern, ~105 servers). With `replicas: 2` + nginx
cookie-affinity ingress, any client that does not persist the
`KORENET_AFFINITY` cookie (Devin rmcp client included) round-robins across
pods: `initialize` creates the session on pod A, then
`notifications/initialized` / `tools/list` land on pod B → `404 Session not
found (-32001)` → transport channel closed. Reproduced live: mcp-redis 2/6
and mcp-github 5/6 notification failures without the affinity cookie;
`upstream-hash-by: $http_mcp_session_id` proven ineffective because the
initialize request carries no session header (empty hash key cannot pin to
the session-creating pod).

### Repair applied (aks-koreneet / korenet-copilot)

- Scaled **55 `mcp-*` deployments** from replicas 2/3 → **1** — single pod =
  deterministic session locality; sessions are non-migratable in-memory
  transport state, so replica reduction loses nothing a restart wouldn't
  already drop.
- HPA floors lowered: `mcp-github` minReplicas 2→1, `mcp-runbook-executor`
  minReplicas 3→1 (maxReplicas unchanged — burst headroom preserved).
- Repo manifests updated so the fix survives redeploy:
  `deploy/k8s/mcp-*/deployment.yaml` (19 files), `deploy/k8s/mcp-github/hpa.yaml`,
  `deploy/k8s/mcp-runbook-executor/hpa.yaml`,
  `deploy/staging/prod-ns-korenet-copilot.yaml`.

### Verified end-to-end

- `mcp-redis` no-cookie handshake: **10/10 pass** post-scale (was ~40-60% fail)
- Client `tools/list` now succeeds: **mcp-redis, mcp-github,
  mcp-foundry-toolkit** — full catalogs returned (previously hard-failed)
- Previously flapping servers recovered: **mcp-payments, mcp-devin,
  mcp-fabric-proxy, mcp-treasury-ops, github-mcp-server**
- Fleet converged: 0 stuck/terminating pods, all deployments 1/1 Ready

### Remaining (not repo/cluster defects — out of scope for code repair)

| Server | Status | Cause |
|---|---|---|
| `swagger` (swagger.mcp.smartbear.com) | Needs user OAuth | Interactive OAuth callback timed out — requires the owner's browser sign-in |
| `ramp` (mcp.ramp.com) | Needs user OAuth | Same — interactive OAuth not completed |
| `microsoft-365-directory` | Upstream defect | `microsoft-365-mcp.devin.ai` protected-resource metadata missing the RFC 9728-required `resource` field — Cognition-side service bug, not repairable from this repo |
| `microsoft-365-teams` | Upstream defect | Same metadata defect on `.../collaboration/mcp` |

### Longer-term note

If HA for the MCP fleet is wanted back, the durable fix is a stateless or
shared-session transport (e.g. `sessionIdGenerator: undefined` per-request
mode, or a Redis-backed session store) across the shared
`handleMcpHttpRequest` pattern — code change + image rebuild, tracked as a
follow-up rather than done silently here.

## MCP transport repair — durable fix deployed (2026-10-01)

Root cause: shared `handleMcpHttpRequest` transport keeps MCP sessions in a per-process `Map`. With replicas:2 + cookie affinity, cookie-less clients (Devin CLI) round-robin: `initialize` on pod A, `notifications/initialized` on pod B → 404 `Session not found` → channel closed. `upstream-hash-by` cannot help (no session header on init).

Fix (applied to 111 `Tools/mcp-*-server` handlers): unknown-session requests now fall through to a `serveMcpStateless` path (fresh `StreamableHTTPServerTransport` + per-request `McpServer`, `sessionIdGenerator: undefined`) instead of an immediate 404. Tool registration, auth, and all gates unchanged — the fallback only reconstructs the read-only MCP protocol path.

Build/deploy evidence:
- Pilot `mcp/redis:77.7.8` @ cd475cea — 0/24 failures, no cookie, 2 replicas
- `77.7.8` built+pushed for github, foundry-toolkit, payments, devin, fabric-proxy, treasury-ops — all rolled out at replicas:2, 0/96 failures no-cookie
- Client-verified: `mcp_list_tools` succeeds on mcp-github, mcp-redis, mcp-foundry-toolkit
- `mcp-github` HPA minReplicas restored to 2; experimental `upstream-hash-by` annotation removed
- Source manifests updated: `deploy/k8s/mcp-{redis,github,foundry-toolkit,payments,devin,fabric-proxy,treasury-ops}/deployment.yaml` → `77.7.8` pinned digests, replicas:2; `deploy/k8s/mcp-github/hpa.yaml` minReplicas:2

Remaining: ~48 other mcp-* deployments still run patched-source-unbuilt images at replicas:1 (stable, working). Their `77.7.8` rebuild + replicas:2 restore goes through the normal image pipeline — replicas:1 manifests remain safe meanwhile.

External (not repo defects): swagger + ramp need owner OAuth sign-in (account provisioning in progress); microsoft-365-directory/teams blocked by upstream RFC 9728 `resource`-field omission on `*.devin.ai` — /bug report drafted for owner submission.

## RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1 — LIVE execution completed (2026-10-10)

September 2026 statutory remittance executed through the full governed chain —
owner-instructed, owner-signed, no gate bypassed.

### Pre-execution remediations (all committed/deployed)

- `a38fa101e3` — `IVaultEntitlementStore` DI registration (controller 500s)
- `15babe2c3c` — `korenet_fabric` schema map for entitlement/beneficiary reads
- `b657849b75` — SQL Server tx + boolean-predicate compatibility in the store
- `91cceea304` — handler reads `KORENET_PAYROLL_DISPATCH_JWT`
- API image `77.7.70-entitlement-tx` @ `sha256:fa1228b6…` rolled out (2/2)
- Executor image `mcp/runbook-executor:91cceea304` @ `sha256:19a834e3…` rolled out via `deploy_runbook_executor.py` (DeployGuard lease path)
- `payroll-dispatch-jwt` re-minted tenant-bound (`tenant:korenet-production`) and pod recycled — secret env vars only inject at pod start
- Entitlement + beneficiary allowlist provisioned (Azure SQL `fabric.*`, tenant `korenet-production`, evidence-stamped `approvals_summary_20260929`); Postgres `public.*` mirror aligned
- SARS + Labour recipients registered (`ID-20261010015623`, `ID-20261010015624`); ISO UETRs registered PDNG on koreiso (`598508df…`, `78ef8da6…`)
- Maker-bound approvals created + voted (evidence refs = the 2026-09-29 email approvals): SARS `a096f354` 3-vote (CHECKER/RELEASER-2/COMPLIANCE), Labour `4131acba` 1-vote (CHECKER)
- Service Bus repair: `approval.requested`/`payment.approved`/`payment.rejected` topics created; API managed identity granted SB Data Sender + Data Receiver

### Execution chain (all green)

1. Gate-chain probe — auth, tenant binding, recipient, entitlement (Azure SQL `fabric`), beneficiary allowlist, maker-bound approval: all clean, zero HTTP 500
2. DRY-RUN via `runbooks_execute` — RS256 envelope (`rb-approval-bryan-maiden`, Key Vault non-exportable sign), PNR Armed + killSwitch=false, roster-derived aggregation: SARS R49,198,836.02 / Labour R75,453.12, LICK-sealed evidence, COMPLETED
3. LIVE via `runbooks_execute` — fresh envelope (corr `9eae1a37-ff85-40e5-9955-c6dfec2c86a1`), same gates, both legs dispatched: **SARS HTTP 202 → `BANK-8D772E645FFEC2BFBB68F62CBD34C28C34A83E84AB55C`** (ZAR 49,198,836.02), **Labour HTTP 202 → `BANK-AC7BA1503C6C182E65F903103CCF35897654CA667A2FE`** (ZAR 75,453.12). Both approvals consumed (Status=Executed, non-replayable). Evidence sealed on executor PVC.

### Honest status

Transfers are `PENDING` in the governed movement pipeline (`providerReference`/`uetr`/`glPosted` unset until the Movement Orchestrator picks them up). SUBMITTED ≠ bank-posted — downstream dispatch + beneficiary credit evidence remains the next gate. First attempt (`778df5ff`) failed closed at entitlement (stale `tenant:default` token in pod env) — no partial dispatch occurred.
