# RB-MANUAL-CENSUS — Remaining Human/Manual Steps Across `config/runbooks/**/*.yaml`

**Scope:** all 322 runbook YAML files under `config/runbooks/` (recursive, including `specs/` and `*.execution-checklist.yaml` / `*.contract.yaml` artifacts).
**Method:** re-used `runbook-audit.json` / `RUNBOOK-AUDIT.md`, re-scanned every YAML for gate fields (`confirmationPhrase`, `pnrPreflightRequired`, `approvalEnvelopeRequired`, `exact_phrase`, `CONFIRM RUNBOOK EXECUTION`), `manualSettlement`, `operatorHandover`, `missingScriptRefs`, `blockers`, `implementationStatus`/`registrationStatus`, `disabledForExecution`, `handler`, credentials `provisioned:` flags, and the `limitations: executor wiring required for live execution` marker; then adjudicated each residual human action against `AGENTS.md` gate rules and `docs/governance/agent-authority-tiers.md`.
**Read-only audit:** this file is the only artifact written.

## Headline counts

| Class | Meaning | Runbooks exhibiting it |
|---|---|---|
| (a) MANDATORY-GATE | Exact phrase `CONFIRM RUNBOOK EXECUTION: <runbookId>` + PNR preflight + signed approval envelope / quorum signature, required by governance for any state-changing execution | Gate exposures below; ~207 runbooks have **only** this residual human touch |
| (b) REQUIRED-BY-RULE | Human action mandated by an identifiable rule outside the generic gate set (ratification, quorum, KYC/AML, statutory channel, independent bank evidence, OAuth/biometric consent, protected-data handling) | **40** (9 of which are also BLOCKED — counted in both) |
| (c) UNNECESSARY | Manual workaround where automation exists/could exist and no rule requires a human | **0** runbooks / **0** manual actions |
| (d) BLOCKED | Cannot automate — named missing dependency (executor wiring, script, adapter, credential, bank evidence, deployment, registration) | **84** (41 money-moving, 43 non-money/contract) |

Class sets overlap where a runbook has both a rule-required action and a missing dependency; (b)∩(d) = 9 runbooks, |(b)∪(d)| = 115 runbooks carry a residual non-gate human action. The remaining ~207 runbooks' only remaining human touch is the mandatory gate set itself.

### (a) MANDATORY-GATE exposures (non-exclusive)

| Gate element | Runbooks carrying it |
|---|---|
| Exact confirmation phrase (top-level `confirmationPhrase`, `gate.requires exact_phrase`, `confirmationPhraseRequired`, or literal `CONFIRM RUNBOOK EXECUTION`) | 284 |
| PNR preflight (`pnrPreflightRequired`, `pnr_preflight`, PNR armed/kill-switch checks) | 304 |
| Approval envelope / signature / quorum / signatories | 287 |
| Full phrase + PNR + envelope/signature triple | 255 |

These are governance-mandated and are **not** counted as removable manual work.

### Money-moving dimension (reconciliation)

- `movesMoney: true` literal declarations: **62 files** — 61 runbooks (top-level/`contract.movesMoney`) + `treasury-funding-executor.contract.yaml` (`operations[2].movesMoney`). Prior audit counted 62 money-moving runbooks; the extra file is the executor contract artifact.
- `contract.executablePosture: live-production`: **191** files (204 including 13 top-level `executablePosture` declarations).
- `status: EXECUTABLE`/`SUPERSEDED` + live-production posture: **64 runbooks** — the "converted to executable live posture" cohort; **61 of them declare `movesMoney: true`** (plus `RB-FABRICDB-AMOUNT-MIGRATE-001`, `RB-KORECHAIN-GENESIS-RESET-001`, `RB-VAULT-ATTRIBUTE-CONFIRMED-CREDIT-001` which are non-money).
- Of the 64 live-executable runbooks, **41 money-moving ones are also BLOCKED** (class d) — i.e. "EXECUTABLE" status does not mean wired; the residual dependency is named per row below.

## (b) REQUIRED-BY-RULE — 40 runbooks

Partitioned by the rule that requires the human action (a runbook may satisfy more than one category; counts below are per category, files may repeat across categories only where noted — the 40-file union is authoritative):

| Rule category | Count | Runbooks |
|---|---|---|
| Governance ratification / human PR / owner-chosen decision | 13 | `rb-krn-cont-migration-001`, `rb-krn-domain-migration-001`, `rb-krn-vault-fund-001`, `rb-krn-vault-fund-001.execution-checklist`, `rb-krn-split-brain-converge-001` (human-chosen good digest per repo — agent must not guess), `rb-multi-vault-currency-allocation-001`, `rb-multi-vault-currency-allocation-001.execution-checklist` (G01 human ratification), `rb-card-sync-evidence-001` (quorum_ed25519_2of_n + human PR ratification), `RB-CARD-NONACTIVE-ARCHIVE-001`, `rb-dc10-authority-cutover-001`, `RB-QUEST-HYPERLEDGER-QUANTUM-SETTLE-001` (DRAFT/UNRATIFIED), `RB-KRN-JWT-SECRET-ROTATION-001`, `RB-KRN-FLEET-SECRET-ROTATION-002` (shared HS256 signing-key rotation via reviewed PR/ceremony) |
| Quorum / multi-signatory / maker-checker / OAuth consent / biometric issuance | 11 | `RB-STUBFIX-ROLLOUT-001`, `RB-PIPELINE-ROLLOUT-001` (quorumApproval ≥1, agent may not sign), `sovereign-liquidity-production-deploy-v1` (Commander/Treasurer/Operator signatories), `RB-BLOCK07-SOVEREIGN-CEREMONY-001`, `RB-CSRB-DISBURSEMENT-001` (sealed Block07 anchor), `RB-ONE-KORE-GOLIVE-100-1-1` (graphAdminAuth + biometricUv for KoreID/passport/biometric issuance), `RB-TEAMS-APPROVALS-PREREQUISITES-001` (humanOAuthConsentRequired + requiredHumanConnections + board quorum), `RB-ACEUDO-GAB-FIAT-CREDIT-001`, `RB-ACEUDO-GAB-H2H-TEST-001` (GAB pilot agreement + maker≠checker + GAB audit match), `RB-GAB-CYRUS-USD-9500000-001`, `RB-GAB-CYRUS-ZAR-4000000-001` (Legal_Signer sign-off + owner override + beneficiary credit verification) |
| KYC / AML / sanctions / compliance clearance | 5 | `RB-VAULT-OWNERSHIP-BACKFILL-001` (KYC_PENDING joint holders fail-close submissions; VZ custody agreement absent; Investec cert conflict), `RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001` (kyc/aml PENDING → reviewed config change), `rb-ibutho-defence-stdbank-trusted-link-v1` (aml/sanctions PENDING), `rb-revolut-leadbank-gii-eur48250000-001` (P2 account-title verification with bank, P4 compliance pack/EDD), `RB-FNB-R1-ACTIVATION-001` (protected bank-account data handling + separate R1 approval) |
| Statutory / regulatory remittance channels | 3 | `rb-payroll-statutory-remittance-sars-labour-v1` (EMP201 PRN via SARS eFiling; UIF/SDL via uFiling; ceo/cfo approval), `rb-emp001-january-payroll-stdbank-treasury-001` (PAYE/SARS + KYC/sanctions verified), `rb-emergency-payrun-final-001` (emp201Prn + passport/biometrics/eSIM/KoreID issuance gates) |
| Independent bank/third-party evidence or operator review before approval | 8 | `RB-EXECUTOR-EVIDENCE-STORAGE-MIGRATE-001` + `RB-EXECUTOR-PNR-DNS-REPAIR-001` (independently verified durable recovery copy outside cluster), `RB-ZERO-REPLICA-PIN-SCALE-001` (operator review of underlying checks before approving artifact hash), `RB-MCP-VERIFICATION-ROLLOUT-001` (mandatory operator review of provenance/sourceCommit/scan/smoke evidence), `RB-PCF-PRESERVATION-STORAGE-PROVISION-001` (operator review of capacity/cost), `RB-KORS-PASA-RTGS-ROUTES-001` (operator must arrange durable desired-state reconciliation), `RB-FIAT-KRAKEN-USD180K-001` (Kraken-mandated wireReference), `rb-usd-nostro-hydration-3bank-boc-corridor-001` (USETTL admissions + manifest signatures) |

Nine of these are simultaneously BLOCKED (primary class d): `RB-FIAT-KRAKEN-USD180K-001`, `RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001`, `rb-emergency-payrun-final-001`, `rb-emp001-january-payroll-stdbank-treasury-001`, `rb-krn-vault-fund-001`, `rb-multi-vault-currency-allocation-001`, `rb-multi-vault-currency-allocation-001.execution-checklist`, `rb-payroll-statutory-remittance-sars-labour-v1`, `rb-usd-nostro-hydration-3bank-boc-corridor-001`.

## (c) UNNECESSARY — 0 runbooks / 0 manual actions

After re-adjudication, **no runbook** retains a discretionary manual step that automation already covers or could trivially cover without a governing rule. The audit JSON's 155 `manual-workaround` humanStep tags were inspected and are regex noise — image digests (`korenetsacr.azurecr.io/...@sha256:...`), resource names (`admin-portal:8080`, `crm-portal`), port strings, parameter names (`operatorEmail`, `globalpipelinesImageDigest`), and rule-required evidence prose — not human actions. Genuine manual-looking steps found (`kubectl`/`az` lines, `operatorLoader` env script, Argo-sync exclusion check, recovery-copy verification) are either executor-run commands inside gated `command:`/`shadow:` blocks, or rule-required operational prerequisites — classified (a)/(b), not (c). (The prior audit flagged 23 *doc playbooks* with unnecessary manual steps; those are outside this runbook-YAML scope.)

## (d) BLOCKED — 84 runbooks

Each row names the missing dependency that keeps the step manual. `executor wiring required` = the file's own `limitations:` marker (runbook-executor binding/allowlist not yet live); several rows carry additional named blockers.

| Runbook | Named missing dependency |
|---|---|
| `RB-BANK-API-VECTOR-ZULU-STABILIZE-001.yaml` | BLOCKED_NO_BANK_CLUSTER_RUNBOOK_EXECUTOR — no bank-cluster executor exists |
| `RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001.yaml` | SOURCE_READY_LIVE_REGISTRATION_NOT_VERIFIED — live registration not verified |
| `RB-BOB-TEAMS-TWOWAY-REPAIR-001.yaml` | BLOCKED_TARGET_MISMATCH — corrected target/manifest binding absent |
| `RB-CRM-PAYROLL-KOREID-BACKFILL-001.yaml` | implementation.registrationStatus=PENDING_OWNER_REGISTRATION |
| `RB-CSOB-SK-MULTICASH-SUBMIT-001.yaml` | missing `Scripts/rb_csob_sk_multicash_submit_001.py` + authorised MultiCash SFTP/EBICS route |
| `RB-DEPLOY-001.yaml` | prerequisites PENDING: durable asynchronous approval API implementation + runbook-executor image rollout |
| `RB-DEX-LIQUIDITY-SEED-001.yaml` | `KoreNet.Blockchain/scripts/setup-dex-pools.js` + `liquidity-backing-snapshot.js` absent; no agent-reachable funded signer / custody release |
| `RB-DEX-LIQUIDITY-USDT-V3-001.yaml` | `KoreNet.Blockchain/scripts/seed-univ3-usdt-pool.js` absent (+ 2-of-3 multisig owner confirmations) |
| `RB-DOCS-SHAREPOINT-MIGRATION-001.yaml` | PROPOSED_NOT_REGISTERED — no executor registration |
| `RB-FABRICDB-AMOUNT-MIGRATE-001.yaml` | LOCAL_GOVERNED_HANDLER_ENABLED but handler not published to the live executor |
| `RB-FABRICDB-ORCHESTRATION-001.yaml` | LOCAL_IMPLEMENTATION_NOT_DEPLOYED |
| `RB-FIAT-KRAKEN-USD180K-001.yaml` | `scripts/watch-univ3-usdt-fills.js` absent (+ bank-portal ceremony / evidenced rail module) |
| `RB-FNB-EDGE-DEPLOY-001.yaml` | FNB-TRANSPORT-CREDENTIAL-ABSENT — FNB client certificate / AP-ASN allowlist not issued (dormant is the expected terminal state) |
| `RB-FNB-KORE-COLLECTIVE-R25M-001.yaml` | manualSettlement permitted, transmitsBankInstruction=false — no automated FNB instruction-transmit / evidence feed |
| `RB-FNB-LEDGER-SYNC-WORKER-ROLLOUT-001.yaml` | LOCAL_ACTIVATED_NOT_DEPLOYED |
| `RB-FNB-SYNC-PREREQUISITES-001.yaml` | LOCAL_ACTIVATED_NOT_DEPLOYED |
| `RB-FNB-THORIUM-ACTIVATION-001.yaml` | IMPLEMENTED_NOT_DEPLOYED |
| `RB-FNB-THORIUM-EFT-001.yaml` | IMPLEMENTED_NOT_DEPLOYED |
| `RB-GENESIS-BRIDGE-ARENA-GAP-CLOSURE-001.yaml` | freezeDecision LOCAL_IMPLEMENTATION_NOT_DEPLOYED; crossStoreRecovery PROPOSED_NOT_IMPLEMENTED |
| `RB-INVESTEC-PB-SECRET-PROVISION-001.yaml` | QUORUM_REACHED_PENDING_DEPLOYMENT |
| `RB-KORETRADEX-GITOPS-PREPARE-001.yaml` | CANDIDATE_DISABLED_NOT_DEPLOYED (manual Argo-sync exclusion also an operational prerequisite) |
| `RB-KORETRADEX-INGRESS-RECONCILE-001.yaml` | BLOCKED_PENDING_GITOPS_RETIREMENT |
| `RB-LEDGER-FREEZE-ISSUER-KEY-PROVISION-001.yaml` | LOCAL_IMPLEMENTATION_PENDING_DEPLOYMENT |
| `RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001.yaml` | GOVERNED_ENABLEMENT_CANDIDATE — handler local only; verified issuer binding + signed prerequisite reports + role/lifecycle review missing |
| `RB-LEDGERGRAPH-POSTGRES-001.yaml` | missing `Scripts/rb_ledgergraph_postgres_001.py` |
| `RB-LLOYDS-TENANT-DEPLOY-001.yaml` | DRAFT + missing `Scripts/rb_lloyds_tenant_deploy_001.py` |
| `RB-M1-LIQUIDITY-VISIBILITY-001.yaml` | executor wiring required for live execution |
| `RB-MATILDA-TENANT-PROVISION-001.yaml` | IMPLEMENTED_PENDING_DEPLOYMENT |
| `RB-MATILDA-WELCOME-PUBLISH-001.yaml` | IMPLEMENTED_PENDING_DEPLOYMENT |
| `RB-MCP-CATALOG-SYNC-001.yaml` | missing `tools/catalog` reference |
| `RB-MCP-GENESIS-ROLLOUT-001.yaml` | IMPLEMENTED_PENDING_DEPLOYMENT + missing `tools/list` reference |
| `RB-MONEY-001.yaml` | observe-only DECLARED spec; executor wiring not provisioned ("when provisioned") |
| `RB-NET-001.yaml` | observe-only DECLARED spec; executor wiring not provisioned |
| `RB-NET-002.yaml` | observe-only DECLARED spec; executor wiring not provisioned |
| `RB-OMEGA-ENGINE-IMAGE-ROLLOUT-001.yaml` | LOCAL_ACTIVATED_NOT_DEPLOYED |
| `RB-ONBOARD-CSCHUS33-001.yaml` | CSCHUS6S-EDGE-CHANNEL-ABSENT — no CSCHUS6S bank-agent/edge/SWIFT/H2H rail; bank-side endpoints/credentials/allowlist PENDING |
| `RB-ONBOARD-REVOGB21-001.yaml` | missing `Scripts/rb_onboard_revogb21_001.py` + REVOGB21-CHANNEL-ABSENT (bank-side endpoints/credentials PENDING) |
| `RB-ONBOARD-SBICSZMX-001.yaml` | missing `Scripts/rb_onboard_sbicszmx_001.py` + SBICSZMX-CHANNEL-ABSENT (bank-side endpoints/credentials PENDING) |
| `RB-PAYBLOCKX-BACKEND-CUTOVER-001.yaml` | DRAFT + missing `Scripts/rb_payblockx_backend_cutover_001.py` |
| `RB-PCF-SERVICE-CREATE-001.yaml` | LOCAL_ACTIVATED_NOT_DEPLOYED |
| `RB-SA-BANK-EDGE-POSTGRES-BOOTSTRAP-001.yaml` | missing `Scripts/rb_sa_bank_edge_postgres_bootstrap_001.py` |
| `RB-SA-BANK-EDGE-POSTGRES-INFRA-001.yaml` | missing `Scripts/rb_sa_bank_edge_postgres_infra_001.py` |
| `RB-SA-BANKING-MODULE-IMAGE-RESTORE-001.yaml` | LOCAL_ACTIVATED_NOT_DEPLOYED |
| `RB-SA-CRYPTOHOST-IMAGEPULLSECRET-001.yaml` | LOCAL_ACTIVATED_NOT_DEPLOYED |
| `RB-SA-FNB-SIDECAR-REMOVAL-001.yaml` | LOCAL_ACTIVATED_NOT_DEPLOYED |
| `RB-SA-IMAGE-RESTORE-WAVE-001.yaml` | LOCAL_ACTIVATED_NOT_DEPLOYED |
| `RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001.yaml` | PENDING_IMPLEMENTATION — debtor statement evidence, beneficiary bank-issued confirmation, KYC/AML clearance via reviewed change, and SBICSZMX channel/RTN all absent (MANUAL_EVIDENCE_UPLOAD interim) |
| `RB-SWIFT-MX-MODHUMOTI-KORE-USD100M-001.yaml` | implementation.registrationStatus=PENDING (script exists under `runbooks/`) |
| `RB-TEAMS-R1-REVIEW-RELEASE-001.yaml` | disabledForExecution; oauthApiRegistrationExists=false — Entra OAuth app registration absent (+ separate human sign-in) |
| `RB-TRUSTED-AUTHORITY-REGISTRY-ROTATE-001.yaml` | REGISTERED_BOOTSTRAP_REQUIRED; BLOCKED_IMPLEMENTATION_NOT_BUILT — independent Phase-0 governance bootstrap required |
| `RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001.yaml` | BLOCKED_PENDING_PREREQUISITES_AND_REGISTRATION — runbook not registered; 27/38 clusters lack OIDC+Workload Identity; `tools/render_universal_omegafinal.py` absent |
| `RB-VAULT-ATTRIBUTE-CONFIRMED-CREDIT-001.yaml` | executor wiring required for live execution |
| `rb-abnamro-sandbox-test-001.yaml` | SANDBOX_CREDENTIALS_ABSENT (Key Vault client id / API key / mTLS cert) + corrected adapter not deployed + executor wiring required |
| `rb-abnamro-swift-initiate-001.yaml` | ABN-AMRO bank-issued outbound transport credential provisioned:false — handler bound but live leg cannot transmit |
| `rb-bofa-prologis-h2h-submit-001.yaml` | READY_DISABLED_PENDING_BANK_CREDENTIALS |
| `rb-bofa-wf-mlg-iolta-wire-usd7777777-001.yaml` | SUPERSEDED + implementationStatus NOT_IMPLEMENTED + manualSettlement with no transmit adapter |
| `rb-capitec-absa-1b-samos-t0-001.yaml` | missing `Scripts/execute_capitec_absa_1b_samos_t0_runbook.py` |
| `rb-capitec-h2h-pain001-test-001.yaml` | BLOCKED_PLACEHOLDER_CREDENTIALS_AND_NO_ENDPOINT — Capitec H2H credentials are placeholders (id==secret); CAPITEC-H2H-API-BASE-URL absent; allowlist/cert outstanding |
| `rb-consolidated-payroll-realise-accounts-today-v1.yaml` | missing `Scripts/sync_emergency_payroll_crm_payment_status.py` |
| `rb-emergency-payrun-final-001.yaml` | executor wiring required for live execution (identity-issuance gates — passport/biometrics/eSIM/KoreID — and EMP201 PRN also remain) |
| `rb-emp001-january-payroll-stdbank-treasury-001.yaml` | executor wiring required — script binding in runbook-executor allowlist is a separate reviewed change (KYC/sanctions/approvalTicket + independent SB credit confirmation also remain) |
| `rb-fnb-bw-maiden-zar1-eft-trial-001.yaml` | IMPLEMENTED_NOT_DEPLOYED + executionPreparation BLOCKED + executor wiring required |
| `rb-fnb-h2h-pacs-initiate-confirm-001.yaml` | BLOCKED_NO_TRANSMIT_ADAPTER — BankApiConnector.transmit() raises RailError; no HTTP client; entitlement unverified |
| `rb-fnb-nostro-landhouse-agric-zar50000-001.yaml` | manualSettlement permitted, transmitsBankInstruction=false — script records only; no automated FNB transmit/evidence feed |
| `rb-fnb-pacs008-10k-zar-t0-001.yaml` | BLOCKED_NO_TRANSMIT_ADAPTER — BankApiConnector.transmit() raises RailError; no HTTP client; idempotency contract unknown |
| `rb-global-vault-pair-mirror-001.yaml` | BLOCKED_PENDING_CREDENTIALED_ADAPTERS |
| `rb-investec-za-payment-test-001.yaml` | BLOCKED_AUTH_FAILING_AND_ENDPOINT_MISMATCH_RISK — Investec OAuth 401/500; paymultiple vs transfermultiple endpoint unresolved + executor wiring required |
| `rb-krn-vault-fund-001.yaml` | executor wiring required; no treasury funding adapter exists (handler is verification-only → VERIFIED_PENDING_TREASURY_ADAPTER); human PR ratification also required |
| `rb-mlg-iolta-sovereign-payout-001.yaml` | scriptPath intentionally omitted — execution wiring added only after approval; approvalTicket + railType required |
| `rb-multi-vault-currency-allocation-001.yaml` | handler:null + steps BLOCKED_PENDING_PRECONDITIONS; checklist G13 external executor NOT_IMPLEMENTED; currentVerdict BLOCKED |
| `rb-multi-vault-currency-allocation-001.execution-checklist.yaml` | handler:null + currentVerdict BLOCKED + G13 executor NOT_IMPLEMENTED + G09 quorum MISSING_ZERO_OF_THREE |
| `rb-payroll-statutory-remittance-sars-labour-v1.yaml` | executor wiring required for live execution (EMP201 PRN via SARS eFiling + UIF/SDL uFiling statutory channels also remain) |
| `rb-payroll-vault-prefund-multi-001.yaml` | executor wiring required for live execution |
| `rb-rmb-fnb-bw-maiden-zar1-proving-001.yaml` | BLOCKED_BANK_EVIDENCE_AND_NO_DISPATCHER + executor wiring required |
| `rb-standard-fnb-bw-maiden-zar1-proving-001.yaml` | BLOCKED_BANK_EVIDENCE_AND_NO_DISPATCHER + executor wiring required |
| `rb-standardbank-intrabank-bw-maiden-zar9500000-001.yaml` | StandardBankApi ISO20022 live rail not usable — H2H endpoint NXDOMAIN / rail disarmed; STANDARD_BANK_ISO20022_LIVE + Iso20022Live + credentials required_for_live_dispatch |
| `rb-stb-pain001-innovators-2720m-zar-001.yaml` | BLOCKED_BANK_ENDPOINT_METADATA_TRANSPORT_AND_ARMING — H2H base URL NXDOMAIN, auth URL absent, TrustedTopology/AP-number/reference unset, rail disarmed |
| `rb-stdbank-bw-maiden-zar7777777-001.yaml` | manualSettlement permitted, transmitsBankInstruction=false — no automated Standard Bank transmit/evidence feed |
| `rb-stdbank-treasury-mokoena-zar50000-001.yaml` | manualSettlement permitted, transmitsBankInstruction=false — script records only; no automated Standard Bank transmit/evidence feed |
| `rb-truelayer-payment-initiate-001.yaml` | BLOCKED_NO_RUNBOOK_HANDLER + NOT_REGISTERED + executor wiring required |
| `rb-universal-sovereign-cascade-001.yaml` | blockers: MISSING_CREDENTIALED_PAIR_AND_MTLS_MIRROR_ADAPTERS (vault pair mirror); VectorZulu SELECTED_SHADOW_VALIDATION_PENDING_AUTHORIZED_BANK_SUBMISSION; TrueLayer BLOCKED_INVALID_SCOPE_AND_MISSING_SIGNING_KEY_ID |
| `rb-usd-nostro-hydration-3bank-boc-corridor-001.yaml` | executor wiring required for live execution + legs PENDING_BANK_CHANNEL + USETTL admissions/manifest signatures outstanding |
| `rb-wf-mlg-iolta-ach-usd7777777-001.yaml` | SUPERSEDED + implementationStatus NOT_IMPLEMENTED + manualSettlement with no transmit adapter |
| `treasury-funding-executor.contract.yaml` | status DRAFT; fundingInstruction PROPOSED_PENDING_EXTERNAL_EXECUTOR |

## Notes / caveats

- "executor wiring required for live execution" is the dominant blocker class (26 files carry the literal `limitations:` marker; most also carry a second named blocker above). It means the runbook-executor binding/allowlist is not yet live — the runbook cannot execute even though its YAML status may read `EXECUTABLE`.
- `manualSettlement` blocks (`transmitsBankInstruction:false`) were classified BLOCKED only where no dispatch/script automation path exists (FNB/Standard Bank/BofA/Wells-Fargo manual-settlement legs and the two SUPERSEDED NOT_IMPLEMENTED files). `rb-revolut-leadbank-gii` and `rb-investec-fnb-kore-chain` retain real dispatch surfaces, so their residual manual work is gate/evidence (a)/(b), not (d). `rb-mlg-iolta-wf-onus-ach` transmits via the ACH API for the Wells leg; only its deferred BofA leg carries missing beneficiary/routing/account-title blockers (not counted as a separate runbook).
- `rb-krn-cont/domain-migration` and the DRAFT card/migration runbooks are class (b): their remaining human action is ratification/evidence, which is rule-required — the absent executor binding is secondary and noted in their guard text.
- Prior-audit noisy fields (`humanSteps[].kind` = approval/signature/manual-workaround/verify) were treated as extraction hints only; every classification above was verified against the YAML.
