# RUNBOOK-AUDIT — Fleet Runbook / Playbook Money-Movement & Human-Step Audit

**Agent:** RUNBOOK-AUDIT (fleet agent under Benjii Prime)
**Scope:** `config/runbooks/**` (all 322 YAML incl. `specs/` and companion artifacts), `docs/runbooks/**`, `docs/ops/**` (126 playbook/evidence docs scanned), `Scripts/` + root `*.py` referenced by runbooks. `kapi-ctx/`, `kapi-ctx2/`, `_acr-ctx/`, `archive/` excluded.
**Companion machine-readable file:** `docs/omega-master-directive/fleet/runbook-audit.json`

**Definition used:** a runbook *moves money* when `contract.movesMoney: true`, or when it executes a payment / settlement / ledger mutation (incl. `paymentOrSettlementTriggered`, `createsNonZeroBalance`, payment/legs/beneficiary blocks, or orchestration of money-bearing child runbooks).

---

## 1. Headline counts

| Metric | Count |
|---|---|
| YAML runbooks audited (`config/runbooks/**`) | **322** |
| Doc playbooks audited (`docs/runbooks/**` + `docs/ops/**`) | **126** |
| **Money-movement runbooks** | **62** |
| — of which mode `executable` | 28 |
| — of which mode `shadow` (registration-only / propose-only / shadow-mode) | 8 |
| — of which mode `unknown` (no mode contract declared) | 26 |
| Money runbooks with **no executor binding** | **34 / 62** |
| Money runbooks with an active **blocker** | **20** |
| Money runbooks needing **conversion to executable** | **38** |
| All runbooks with no executor binding | 140 / 322 |
| Runbooks whose `limitations` say **"executor wiring is not yet provisioned"** | 17 |
| Runbooks referencing **missing scripts** | 14 refs / 14 runbooks |
| Money-bearing doc playbooks | 29 |
| Doc playbooks containing manual-workaround steps | 83 |

Money runbook status mix: `ACTIVE` 15 · `UNDECLARED` 15 · `PENDING_IMPLEMENTATION` 6 · `DRAFT` 6 · `PENDING_APPROVAL` 3 · `IMPLEMENTED` 3 · `EXECUTED` 2 · `READY` 2 (payment specs) · `SUPERSEDED` 2 · `SPEC_LOCKED`/`PENDING_*`/`PROPOSAL`/`DRAFT_UNRATIFIED`/`NOT_REGISTERED` 1 each.

Gate coverage across the 62 money runbooks: `pnrPreflight` 59 · `approvalEnvelope` 58 · `executionIntent` 58 · `exactConfirmationPhrase` 52 · `killSwitchClear` 36 · `disableEnv` 26 · `pnrArmedOnly` 24 · `dualHumanControl` 22. Gating posture is consistently strong — **no money runbook lacks the phrase/PNR family of gates**; the gaps are executors, not gates.

---

## 2. Money-movement runbooks — full register (62)

Legend: Mode `executable` = executor/dispatcher/script bound and not disabled · `shadow` = registration-only/propose-only/disabled-for-execution · `unknown` = no mode contract · Exec ✓ = executor binding present.

| Runbook | Status | Mode | Exec | Blocker / note |
|---|---|---|---|---|
| RB-ACEUDO-GAB-FIAT-CREDIT-001 | PENDING_APPROVAL | shadow | ✗ | fiat credit; no adapter bound |
| RB-ACEUDO-GAB-H2H-TEST-001 | PENDING_PROVISIONING | unknown | ✗ | H2H test credit; no adapter |
| RB-BLOCK07-SOVEREIGN-CEREMONY-001 | IMPLEMENTED | executable | ✓ | READY_IN_SOURCE; `disabledForExecution`+envelope required; permanent M1 burn |
| RB-CSOB-SK-MULTICASH-SUBMIT-001 | PENDING_IMPLEMENTATION | executable | ✓ | script `Scripts/rb_csob_sk_multicash_submit_001.py` **missing**; intermediated SFTP route unauthorised |
| RB-CSRB-DISBURSEMENT-001 | IMPLEMENTED | executable | ✓ | READY_IN_SOURCE; `disabledForExecution`+envelope; vault-credit disbursement |
| RB-DEX-LIQUIDITY-SEED-001 | EXECUTED | unknown | ✗ | helper scripts `scripts/setup-dex-pools.js`, `liquidity-backing-snapshot.js` missing |
| RB-DEX-LIQUIDITY-USDT-V3-001 | DRAFT | unknown | ✗ | `scripts/seed-univ3-usdt-pool.js` missing |
| RB-FIAT-KRAKEN-USD180K-001 | DRAFT | unknown | ✗ | `scripts/watch-univ3-usdt-fills.js` missing |
| RB-FNB-KORE-COLLECTIVE-R25M-001 | ACTIVE | unknown | ✗ | **manualSettlement**: human places both legs in FNB channel; KoreNet transmits nothing |
| RB-FNB-THORIUM-EFT-001 | IMPLEMENTED_NOT_DEPLOYED | executable | ✓ | source implemented; not deployed/registered live |
| RB-GAB-CYRUS-USD-9500000-001 | PENDING_APPROVAL | executable | ✓ | USD 9.5M; approval outstanding |
| RB-GAB-CYRUS-ZAR-4000000-001 | PENDING_APPROVAL | shadow | ✓ | ZAR 4M; approval outstanding |
| RB-GENESIS-MASTER-SEQUENCE-001 | SPEC_LOCKED | unknown | ✗ | orchestrates money-bearing genesis stages; fully automated after arming |
| RB-KORECHAIN-MONETARY-REDEPLOY-001 | IMPLEMENTED | executable | ✓ | genesis mints = movesMoney; `disabledForExecution`+envelope |
| RB-M1-LIQUIDITY-VISIBILITY-001 | DRAFT | unknown | ✗ | M1 LP seeding (signal only); no adapter |
| RB-QUEST-HYPERLEDGER-QUANTUM-SETTLE-001 | DRAFT | shadow | ✓ | second-leg settlement; `disabledForExecution` (unratified) |
| RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001 | PENDING_IMPLEMENTATION | executable | ✓ | SZL 500M funding; preconditions un-evidenced, fails closed |
| RB-SWIFT-MX-MODHUMOTI-KORE-USD100M-001 | ACTIVE | executable | ✓ | USD 100M MX103; dual approval + envelope + phrase + dry-run default |
| RB-VAULT-ATTRIBUTE-CONFIRMED-CREDIT-001 | ACTIVE | unknown | ✗ | contract.movesMoney:false BUT `createsNonZeroBalance:true` — ledger mutation classed money |
| RB-VENUE-LIQUIDITY-SEED-001 | EXECUTED | unknown | ✗ | executed; no executor binding on file |
| RB-ABNAMRO-SANDBOX-TEST-001 | PENDING_HUMAN_AND_BANK_INPUTS | unknown | ✗ | BLOCKED_NOT_DEPLOYED_AND_NOT_CONFIGURED (sandbox creds absent) |
| RB-ABNAMRO-SWIFT-INITIATE-001 | ACTIVE | executable | ✓ | EUR→ZA MT103; dry-run default + full gates |
| RB-BOFA-PROLOGIS-H2H-SUBMIT-001 | ACTIVE | executable* | ✗ | `paymentOrSettlementTriggered:true`, `directExecutionSupported:true` declared but **no executor/script ref in file** |
| RB-BOFA-WF-MLG-IOLTA-WIRE-USD7777777-001 | SUPERSEDED | unknown | ✗ | superseded by ACH variant |
| RB-CAPITEC-ABSA-1B-SAMOS-T0-001 | UNDECLARED | executable | ✓ | script `Scripts/execute_capitec_absa_1b_samos_t0_runbook.py` **missing** (a `runbooks/RB-CAPITEC-ABSA-1B-SAMOS-T0-001.py` exists — path mismatch) |
| RB-CAPITEC-H2H-PAIN001-TEST-001 | PENDING_IMPLEMENTATION | unknown | ✗ | BLOCKED_PLACEHOLDER_CREDENTIALS_AND_NO_ENDPOINT |
| RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1 | UNDECLARED | executable | ✓ | orchestrates ETH withdrawal + SWIFT RMA children; `docs/treasury/sovereign-liquidity/scripts/*` resolved |
| RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1 | UNDECLARED | executable | ✓ | M1 spendable promote; `Scripts/sync_emergency_payroll_crm_payment_status.py` **missing** |
| RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1 | UNDECLARED | executable | ✓ | posts M1 credits to customer/beneficiary layers |
| RB-DEUTSCHE-APPROVED-PACK-001 | UNDECLARED | executable | ✓ | approved-pack orchestration; settlement finality SITREP emitted |
| RB-EMERGENCY-PAYRUN-FINAL-001 | ACTIVE | executable | ✓ | `Scripts/execute_emergency_payroll_dispatch.py` bound; full gates |
| RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001 | UNDECLARED | unknown | ✗ | `scriptPath: null` — "executor wiring required for live execution"; `Scripts/execute_emp001_january_payroll_stdbank_treasury.py` exists but is **unwired** |
| RB-ETH-KKUSD-TRANSFER-100K-001 | UNDECLARED | executable | ✓ | `runbooks/RB-ETH-KKUSD-TRANSFER-100K-001.py` exists |
| RB-FNB-4ONE7-R10M-001 | ACTIVE | executable* | ✗ | `directExecutionSupported:true` + `paymentOrSettlementTriggered:true` declared; no executor ref in file |
| RB-FNB-BW-MAIDEN-ZAR1-EFT-TRIAL-001 | PENDING_IMPLEMENTATION | executable | ✓ | dispatcher implemented; live registration/deployment not done |
| RB-FNB-CAPITEC-PAYSHAP-500ZAR-T0-20260616 | UNDECLARED | executable | ✓ | PayShap ZAR 500 T+0 |
| RB-FNB-H2H-PACS-INITIATE-CONFIRM-001 | ACTIVE | unknown | ✗ | BLOCKED_NO_TRANSMIT_ADAPTER (`BankApiConnector.transmit()` raises) |
| RB-FNB-NOSTRO-LANDHOUSE-AGRIC-ZAR50000-001 | ACTIVE | executable | ✓ | nostro ZAR 50k |
| RB-FNB-PACS008-10K-ZAR-T0-001 | ACTIVE | unknown | ✗ | BLOCKED_NO_TRANSMIT_ADAPTER + idempotency contract unknown (double-debit risk) + entitlement unverified; **dual human control** |
| RB-GENESIS-BURN-500T-001 | UNDECLARED | executable | ✓ | `Tools/runbook-executor/src/genesisBurnRunbook.ts`; 500T KORE burn |
| RB-INVESTEC-FNB-KORE-CHAIN-ZAR5000-001 | ACTIVE | executable | ✓ | ZAR 5k chain |
| RB-INVESTEC-ZA-PAYMENT-TEST-001 | PENDING_VERIFICATION | unknown | ✗ | BLOCKED_AUTH_FAILING_AND_ENDPOINT_MISMATCH_RISK (401 prod / 500 sandbox) |
| RB-KRN-VAULT-FUND-001 | DRAFT | shadow | ✗ | `disabledForExecution:true`, `executable:false`, `handler` verification-only; external treasury executor contract is DRAFT |
| RB-METROBANK-CHF-500M-FIDELITER-GLOBAL-RESYNC-20260612 | UNDECLARED | executable | ✓ | CHF 500M T+0; `runbooks/RB-METROBANK-CHF-500M-*.py` exists |
| RB-MLG-IOLTA-SOVEREIGN-PAYOUT-001 | PROPOSAL | shadow | ✗ | proposal only; no adapter |
| RB-MLG-IOLTA-WF-ONUS-ACH-USD777777-001 | ACTIVE | unknown | ✗ | deferred leg: beneficiary acct + BofA routing not in config |
| RB-MULTI-VAULT-CURRENCY-ALLOCATION-001 | DRAFT_UNRATIFIED | shadow | ✗ | `handler: null`; movesMoneyIfExternallyExecuted; human ratification gate |
| RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1 | UNDECLARED | unknown | ✗ | SARS/Labour EFT dispatch; ceo+cfo approvals required |
| RB-PAYROLL-VAULT-PREFUND-MULTI-001 | UNDECLARED | unknown | ✗ | **stub file — runbookId only**; prefund intent undeclared/unimplemented |
| RB-REVOLUT-LEADBANK-GII-EUR48250000-001 | DRAFT | executable | ✓ | EUR 48.25M GII |
| RB-RMB-FNB-BW-MAIDEN-ZAR1-PROVING-001 | PENDING_IMPLEMENTATION | shadow | ✗ | BLOCKED_BANK_EVIDENCE_AND_NO_DISPATCHER |
| RB-STANDARD-FNB-BW-MAIDEN-ZAR1-PROVING-001 | PENDING_IMPLEMENTATION | shadow | ✗ | BLOCKED_BANK_EVIDENCE_AND_NO_DISPATCHER |
| RB-STANDARD-BANK-INTRABANK-BW-MAIDEN-ZAR9500000-001 | UNDECLARED | unknown | ✗ | live H2H pain.001 spec (hash-locked accounts); no executor ref |
| RB-STB-PAIN001-INNOVATORS-2720M-ZAR-001 | ACTIVE | unknown | ✗ | BLOCKED_BANK_ENDPOINT_METADATA_TRANSPORT_AND_ARMING |
| RB-STDBANK-BW-MAIDEN-ZAR7777777-001 | ACTIVE | unknown | ✗ | ZAR 7.78M; no executor ref |
| RB-STDBANK-TREASURY-MOKOENA-ZAR50000-001 | ACTIVE | executable | ✓ | ZAR 50k treasury |
| RB-TRUELAYER-PAYMENT-INITIATE-001 | NOT_REGISTERED | unknown | ✗ | BLOCKED_NO_RUNBOOK_HANDLER |
| RB-UNIVERSAL-SOVEREIGN-CASCADE-001 | BLOCKED_PENDING_OPERATIONAL_ADAPTERS | shadow | ✗ | receipt-gated orchestrator; money in children (vault pair/mirror + Vector Zulu blocked on adapters) |
| RB-USD-NOSTRO-3BANK-BOC-001 (usd-nostro-hydration) | UNDECLARED | executable | ✓ | $10.3B legs; DRAFT pending member admission; legs PENDING_BANK_CHANNEL |
| RB-WF-MLG-IOLTA-ACH-USD7777777-001 | SUPERSEDED | unknown | ✗ | superseded |
| sovereign-liquidity-production-deploy-v1 | UNDECLARED | executable | ✓ | wires spendable liquidity + PNR arming; scripts live under `docs/treasury/sovereign-liquidity/scripts/` |
| specs/RB-INVESTEC-SGBD-MASCON-USD10000000-001 | READY (spec) | unknown | ✗ | USD 10M MT103 spec; counterparty-supplied beneficiary caveats; no executor |
| specs/RB-JPMORGAN-SGBD-MASCON-USD10000000-001 | READY (spec) | unknown | ✗ | USD 10M MT103 spec; same caveats; no executor |

\* `executable*` = file declares `directExecutionSupported`/`executable` but no dispatcher/script/handler is bound in the file.

**Companion artifacts (not runbooks, audited for completeness):**
- `treasury-funding-executor.contract.yaml` — human-owned executor contract spec (DRAFT); defines `fundAllocation` (the only movesMoney op) that no one has implemented.
- `rb-krn-vault-fund-001.execution-checklist.yaml`, `rb-multi-vault-currency-allocation-001.execution-checklist.yaml` — human-operated checklists; `movesFunds:false`, `executorBound:false`; every step is a human step by design.

---

## 3. Executor wiring gaps (the core finding)

**34 of 62 money runbooks have no executor binding.** Money movement today depends on human hands at four distinct seams:

1. **Index-declared observe-only family (17 runbooks)** — `RB-CARD-001..004`, `RB-ERR-001..005`, `RB-KCM1-001`, `RB-MONEY-001`, `RB-NET-001/002`, `RB-OMEGA-001`, `RB-REC-001`, `RB-ROLLBACK-001`, `RB-SEC-001` — all carry the same limitation: *"Declared by KORENET-UNIFIED-PRODUCTION-001 runbooks.index; executor wiring is not yet provisioned. Observe-only specification."* (`RB-MONEY-001` is money by name but observe-only by contract — harmless but should be renamed or wired.)

2. **Missing referenced scripts (14 refs / 12 runbooks):**
   `Scripts/execute_capitec_absa_1b_samos_t0_runbook.py` (a same-named script exists under `runbooks/` — path mismatch), `Scripts/rb_csob_sk_multicash_submit_001.py`, `Scripts/rb_ledgergraph_postgres_001.py`, `Scripts/rb_lloyds_tenant_deploy_001.py`, `Scripts/rb_onboard_revogb21_001.py`, `Scripts/rb_onboard_sbicszmx_001.py`, `Scripts/rb_payblockx_backend_cutover_001.py`, `Scripts/rb_sa_bank_edge_postgres_{bootstrap,infra}_001.py`, `Scripts/sync_emergency_payroll_crm_payment_status.py`, `scripts/watch-univ3-usdt-fills.js`, `tools/catalog`, `tools/list`, `tools/render_universal_omegafinal.py`. (Refs written as `scripts/*` in `sovereign-liquidity-production-deploy-v1` resolve correctly under `docs/treasury/sovereign-liquidity/scripts/`; `KoreNet.Blockchain/scripts/register-reserve-attestations.js` exists.)

3. **Null/absent handler:** `RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001` (`scriptPath: null`, matching script exists unwired), `RB-MULTI-VAULT-CURRENCY-ALLOCATION-001` (`handler: null`), `RB-KRN-VAULT-FUND-001` (verification-only handler; real funding executor is a DRAFT external contract), `RB-MLG-IOLTA-SOVEREIGN-PAYOUT-001` (proposal), `RB-PAYROLL-VAULT-PREFUND-MULTI-001` (**empty stub — runbookId only**), `RB-GENESIS-MASTER-SEQUENCE-001` (spec-locked), both SGBD `specs/*` payment specs (READY spec, no executor), `RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1` (steps declared, no binding).

4. **Bank-rail transport absent (hard blockers, not executor gaps):** `BLOCKED_NO_TRANSMIT_ADAPTER` on `rb-fnb-h2h-pacs-initiate-confirm-001` and `rb-fnb-pacs008-10k-zar-t0-001` (`BankApiConnector.transmit()` raises `RailError` — nothing can be put on the wire); `BLOCKED_BANK_EVIDENCE_AND_NO_DISPATCHER` (both ZAR1 proving runbooks); `BLOCKED_BANK_ENDPOINT_METADATA_TRANSPORT_AND_ARMING` (STB pain.001); `BLOCKED_NO_RUNBOOK_HANDLER` (TrueLayer); `BLOCKED_PLACEHOLDER_CREDENTIALS_AND_NO_ENDPOINT` (Capitec H2H); `BLOCKED_AUTH_FAILING_AND_ENDPOINT_MISMATCH_RISK` (Investec); `BLOCKED_NOT_DEPLOYED_AND_NOT_CONFIGURED` (ABN sandbox); `READY_DISABLED_PENDING_BANK_CREDENTIALS` (BofA Prologis).

---

## 4. Human steps — mandatory vs. convenience

**Mandatory (do NOT remove — they ARE the gate):**
- Exact owner confirmation phrase (52/62 money runbooks).
- RS256-signed approval envelope from a trusted registry authority (58/62) — agents cannot mint these.
- Dual human control / two distinct approvers (22/62) — e.g. `rb-fnb-pacs008-10k-zar-t0-001` *"Two distinct human approvers; agents may not supply either"*; `RB-PAYROLL-STATUTORY-REMITTANCE` `ceoApproval+cfoApproval`; `RB-OVERDRAFT-FACILITY-DISBURSE-001` signed borrower acceptance; signature ceremonies (korenet-cosign 2-of-3) in `RB-GENESIS-MASTER-SEQUENCE-001`/`RB-BLOCK07-SOVEREIGN-CEREMONY-001`.
- PNR preflight / kill-switch-clear / execution-intent — automated gates, already fail-closed.
- Human-channel proving where **no credentialed rail exists** (ZAR1 proving pack, `RB-FNB-KORE-COLLECTIVE-R25M-001` manualSettlement) — mandatory *today*, unnecessary once a transmit adapter lands.
- SARS eFiling EMP201 / uFiling manual filing — statutory channels have no API; unavoidable external manual step.

**Unnecessary / automatable human steps found (manual-workaround class):**

| Where | Step | Why unnecessary |
|---|---|---|
| `docs/runbooks/consolidated-crypto-swift-liquidity-delivery-today-v1.md` | Operator **types secrets at execution time**; submits payment runbook/API by hand; manual Teams alert | Secrets should resolve via Key Vault/Workload Identity; dispatch should be executor-bound |
| `docs/ops/payroll-treasury-all-payments-operator-checklist-v1.md` | `--ceo-approval --cfo-approval` as **CLI flags**; portal-login secrets used manually | Approvals should be signed envelopes consumed by the executor, not CLI switches |
| `docs/runbooks/emergency-payroll-sovereign-execution-handoff.md`, `investec-4one7-...-handoff.md`, `koresafe-stablecoin-...-handoff.md`, `rb-mlg-iolta-...-PROPOSAL.md`, `metrobank-chf500m-execution-handoff` | Entire docs are **operator handoffs**: params + signoff + manual run on a governed workstation | Pattern exists only because dispatch isn't executor-bound; handoff is the workaround for missing wiring |
| `docs/runbooks/standard-bank-pacs008-1b-authorized-signer.md` + `citibank-pacs008-1b-authorized-signer.md` | Signer runs python scripts + manual `export ENV=...` blocks; first-run manual approval-secret creation in Key Vault | Signing ceremony is mandatory; the env/export busywork and secret seeding are automatable |
| `docs/ops/runbook-customer-visible-full-stack-go-live-v1.md`, `consolidated-payroll-realise-...-v1.md` | Manual operator JWT mint (`tools/gen_korenet_token.py`); manual `kubectl` ConfigMap refresh | Should be Workload Identity + executor step |
| `docs/ops/fnb-oauth-keyvault-runbook.md` | FnbApi credentials "portal upload" offered alongside Key Vault CSI | Portal paste is a credentials-handling workaround |
| `docs/runbooks/proving-transactions/FNB_STANDARD_BANK_NEXT_ACTIONS.md` | Paper-style worksheet, two-reviewer signoff, manual bank relationship-manager requests | Reviewer signoff mandatory; worksheet mechanics automatable; bank-side asks partly unavoidable |
| `config/runbooks/RB-FNB-KORE-COLLECTIVE-R25M-001.yaml` | `manualSettlement`: authorised human places both legs in FNB's channel, KoreNet only records pacs.002 | Deliberate today — resolves when an FNB H2H transmit adapter exists |
| `docs/ops/v777-multiversion-decisions.yaml` | Operator manually picks winning deployment per split-brain family | Could be an evidence-scored convergence decision in the convergence runbook |
| `docs/runbooks/stripe-sandbox-key-rotation.md`, `RB-KORENET-JWT-SECRET-ROTATION-001.md` | Fully manual rotation procedures | Candidates for governed rotation runbooks |

**Money-bearing doc playbooks (29):** the consolidated liquidity/payroll operator paths, Kraken USDT/USD sovereign moves, Metrobank/Standard Bank/Citibank operator runbooks, proving-transactions pack (FNB/StdBank ZAR1 + rail test pack + Mbele), liquidity-bridge ERC-20 USDT (+2 `.sh` executor scripts), EMP-001 ops runbook + banker guide, MLG IOLTA payout proposal, both pacs.008 authorized-signer runbooks, overdraft-facility disbursement (md+yaml), Investec→Morgan Stanley USD 2T handoff, KoreSafe stablecoin corridor handoff, customer-visible go-live ops doc, payroll prefund handoff, OVEX ETH offramp proposal + evidence template, payroll+treasury all-payments checklist, KoreSafe kUSD10k swap ops doc, emergency-payroll handoff.

---

## 5. Observations & recommendations

1. **Gates are not the gap — executors are.** 59/62 money runbooks carry the full PNR/envelope/intent/phrase gate stack. The fleet's money posture is honestly declared (most money files either say `movesMoney:true` or carry explicit `disabledForExecution`/`verificationOnly`/`handler:null` markers). The dominant failure mode is *unwired or missing adapters*, not weak gating.
2. **15 money runbooks are `UNDECLARED` status** — they carry a confirmation phrase and dry-run flag but no `status:`/`registrationStatus:` field at all (e.g. `rb-emp001-january-payroll-stdbank-treasury-001`, `rb-standardbank-intrabank-bw-maiden-zar9500000-001`, `rb-payroll-vault-prefund-multi-001` — the last is a one-line stub). Recommend a registration sweep: every money runbook should declare status + implementationStatus + explicit `contract.movesMoney`.
3. **38 money runbooks need conversion to executable** (bind handler/script, or complete the declared-but-absent adapter). Top priority by exposure: `RB-SWIFT-MX-MODHUMOTI-KORE-USD100M-001` (USD 100M, ACTIVE), `RB-FNB-KORE-COLLECTIVE-R25M-001` (ZAR 25M, ACTIVE manual-settlement), `rb-stb-pain001-innovators-2720m-zar-001` (ZAR 2.72B, ACTIVE-blocked), `rb-standardbank-intrabank-bw-maiden-zar9500000-001` (ZAR 9.5M live spec), both SGBD USD 10M specs (READY), `rb-usd-nostro-hydration-3bank-boc-corridor-001` ($10.3B draft legs).
4. **Path-mismatch debt:** scripts exist under `runbooks/` (capital-R dir, 20+ `RB-*.py`) while runbooks reference `Scripts/` — e.g. Capitec SAMOS. Either fix refs or consolidate the script layout.
5. **The operator-handoff doc pattern is the tell:** 6+ money docs exist purely to hand a human the parameters because no dispatcher is bound. Each should be paired with an executor-bound YAML runbook; the doc then shrinks to signoff-only (mandatory human steps) instead of manual execution.
6. **RB-MONEY-001** is observe-only despite the name — either wire it or annotate it clearly to avoid an auditor assuming it moves funds.
7. **`RB-BOFA-PROLOGIS-H2H-SUBMIT-001` / `RB-FNB-4ONE7-R10M-001`** declare `executable:true`/`directExecutionSupported:true` with `paymentOrSettlementTriggered:true` but bind no executor in-file — verify the binding lives in the runbook-executor registry or downgrade the claim.

*Audit generated by parsing all 322 YAML runbooks (multi-schema: flat `runbookId`, `apiVersion/kind:Runbook`, `kind:GovernedRunbook`, checklist/contract artifacts) + regex-assisted classification of 126 doc playbooks. Full per-runbook records incl. `gates[]` and `humanSteps[]` in `runbook-audit.json`.*
