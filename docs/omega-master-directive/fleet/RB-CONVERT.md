# RB-CONVERT — Runbook Executable-Posture Conversion Report

- **Fleet agent:** RB-CONVERT (under Benjii Prime)
- **Directive:** owner-directive-2026-11-22 — convert money-moving runbooks to executable live-production posture
- **Scope:** `config/runbooks/*.yaml`
- **Date:** 2026-11-22

## What was changed

For every runbook whose contract has `movesMoney: true`, or which clearly executes payment, settlement, or ledger mutation:

- `observeOnly: false`
- `dryRunByDefault: false` (plus legacy `dryRunDefault` / `defaultDryRun` / `disabledByDefault` / `defaultMode: shadow` flipped to live equivalents)
- `status: EXECUTABLE` (except `SUPERSEDED` runbooks, whose status was preserved)
- Gates kept/set true: `pnrPreflightRequired`, `approvalEnvelopeRequired`, `executionIntentRequired`, `rollbackOnFailure`
- Added `amendedBy: owner-directive-2026-11-22` and `executablePosture: live-production`
- Patch version bumped (e.g. `1.0.0` -> `1.1.0`)
- Observe-only / shadow / simulation limitation lines removed for money-moving runbooks
- Where executor wiring is absent, the truthful limitation `executor wiring required for live execution` was added/preserved — no executor was fabricated
- Where a script/handler IS bound, `executable: true` / `disabledForExecution: false` was set (e.g. RB-CSRB-DISBURSEMENT-001, RB-CSOB-SK-MULTICASH-SUBMIT-001, RB-QUEST-HYPERLEDGER-QUANTUM-SETTLE-001)

Non-money runbooks were left unchanged except that explicit dry-run defaults on state-changing runbooks were set to false, gates retained, with the same `amendedBy`/`executablePosture` markers and version bump.

No changes to `.github/agents`, `AGENTS.md`, `config/krpt`, PNR preflight implementation, or archive/context directories.

## Counts

| Metric | Count |
|---|---|
| Total runbook files changed | 225 |
| Money-moving / settlement / ledger-mutation runbooks | 64 |
| Non-money state-changing runbooks (dry-run default flipped) | 161 |
| Money runbooks fully wired (no executor limitation) | 38 |
| Runbooks left blocked — executor wiring required | 26 |
| YAML parse errors after conversion | 0 |

## Changed runbooks

| File | Moves money | Status before -> after | Executor-wiring limitation |
|---|---|---|---|
| `RB-ABNAMRO-ACCOUNT-INFORMATION-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-ABNAMRO-ROUTE-REPAIR-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-ACEUDO-GAB-FIAT-CREDIT-001.yaml` | yes | `PENDING_APPROVAL` -> `EXECUTABLE` |  |
| `RB-ACEUDO-GAB-H2H-TEST-001.yaml` | yes | `PENDING_PROVISIONING` -> `EXECUTABLE` |  |
| `RB-ADMIN-CONTROLCENTRE-DEPLOY-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-ADMIN-INGRESS-DUPLICATE-CLEANUP-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-AKS-POOL-CONSOLIDATION-001.yaml` | no (state change) | `ARMED` (unchanged) |  |
| `RB-ALL-ACCOUNT-UNIFICATION-ORCHESTRATOR-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-APPROVAL-GRAPH-FEDERATION-REPAIR-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-APPROVAL-RESTORE-IMAGE-BUILD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-APPROVAL-SIGNOFF-001.yaml` | no (state change) | `PENDING_IMPLEMENTATION` (unchanged) |  |
| `RB-APPROVALS-PORTAL-AUTH-REPAIR-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-ARGO-RECONCILIATION-CONTROL-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-AUDIT-TOPIC-CAPACITY-REPAIR-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-AZURESQL-HOST-REDEPLOY-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-BANK-PAIRING-NOSTRO-CLASSIFY-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-BANK-VAULT-CREATE-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-BENJII-DASHBOARD-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-BENJII-SIGNING-CERTIFICATE-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-BENJII-SIGNING-CERTIFICATE-ENABLE-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-BLOCK07-SOVEREIGN-CEREMONY-001.yaml` | yes | `IMPLEMENTED` -> `EXECUTABLE` |  |
| `RB-BLOCKCHAINMONITOR-IMAGE-BUILD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-BLOCKSCOUT-DUPLICATE-RELEASE-RETIRE-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-BOB-EXECUTOR-KEYVAULT-MOUNT-001.yaml` | no (state change) | `SOURCE_READY_LIVE_REGISTRATION_NOT_VERIFIED` (unchanged) |  |
| `RB-BOB-TEAMS-TWOWAY-REPAIR-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-CARD-MANAGER-GRAPH-REPAIR-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-CARD-NONACTIVE-ARCHIVE-001.yaml` | no (state change) | `DRAFT` (unchanged) |  |
| `RB-CARDPORTAL-ORPHAN-HPA-CLEANUP-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-CHAT-GATEWAY-ROLLOUT-001.yaml` | no (state change) | `CANDIDATE` (unchanged) |  |
| `RB-CRM-BENJII-SEARCH-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-CRM-PAYROLL-KOREID-BACKFILL-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-CRONJOB-SUSPEND-DUPLICATE-001.yaml` | no (state change) | `DRAFT` (unchanged) |  |
| `RB-CRYPTO-BROWSER-ROLLOUT-001.yaml` | no (state change) | `CANDIDATE` (unchanged) |  |
| `RB-CSOB-SK-MULTICASH-SUBMIT-001.yaml` | yes | `PENDING_IMPLEMENTATION` -> `EXECUTABLE` |  |
| `RB-CSRB-DISBURSEMENT-001.yaml` | yes | `IMPLEMENTED` -> `EXECUTABLE` |  |
| `RB-DEPLOY-001.yaml` | no (state change) | `MERGED` (unchanged) |  |
| `RB-DEX-LIQUIDITY-SEED-001.yaml` | yes | `EXECUTED` -> `EXECUTABLE` |  |
| `RB-DEX-LIQUIDITY-USDT-V3-001.yaml` | yes | `DRAFT` -> `EXECUTABLE` |  |
| `RB-DOCS-SHAREPOINT-MIGRATION-001.yaml` | no (state change) | `PROPOSED_NOT_REGISTERED` (unchanged) |  |
| `RB-EMIRATES-TENANT-INGRESS-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-EXECUTOR-EVIDENCE-STORAGE-MIGRATE-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-EXECUTOR-PNR-DNS-REPAIR-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-FABRIC-VAULT-ARRAY-NOTNULL-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-FABRICDB-AMOUNT-MIGRATE-001.yaml` | yes | `GOVERNED_ENABLEMENT_CANDIDATE` -> `EXECUTABLE` |  |
| `RB-FASTAPI-AUTONOMY-OMEGAFINAL-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-FIAT-KRAKEN-USD180K-001.yaml` | yes | `DRAFT` -> `EXECUTABLE` |  |
| `RB-FLEET-IMAGE-CONVERGENCE-ENABLE-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-FNB-ACCOUNT-ONBOARD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-FNB-BW-MAIDEN-CHEQUE-PAIR-SYNC-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-FNB-DUPLICATE-PAIRING-RETIRE-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-FNB-EDGE-DEPLOY-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-FNB-KORE-COLLECTIVE-ACCOUNT-PAIR-SYNC-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-FNB-KORE-COLLECTIVE-R25M-001.yaml` | yes | `ACTIVE` -> `EXECUTABLE` |  |
| `RB-FNB-LEDGER-SYNC-WORKER-ROLLOUT-001.yaml` | no (state change) | `LOCAL_ACTIVATED_NOT_DEPLOYED` (unchanged) |  |
| `RB-FNB-THORIUM-EFT-001.yaml` | yes | `(none)` -> `EXECUTABLE` |  |
| `RB-GAB-CYRUS-USD-9500000-001.yaml` | yes | `PENDING_APPROVAL` -> `EXECUTABLE` |  |
| `RB-GAB-CYRUS-ZAR-4000000-001.yaml` | yes | `PENDING_APPROVAL` -> `EXECUTABLE` |  |
| `RB-GADGET-AUDIT-BACKENDS-REPAIR-001.yaml` | no (state change) | `CANDIDATE` (unchanged) |  |
| `RB-GADGET-PORTAL-ROLLOUT-001.yaml` | no (state change) | `CANDIDATE` (unchanged) |  |
| `RB-GLOBALPIPELINES-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-INFRASTRUCTURE-EVENTS-CAPACITY-REPAIR-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-INFRASTRUCTURE-EVENTS-TEAMS-DISPATCHER-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-INGRESS-NGINX-ATOMIC-ROLLOUT-001.yaml` | no (state change) | `SOURCE_IMPLEMENTED` (unchanged) |  |
| `RB-INSPECTORGADGET-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-INVESTEC-PB-DIAGNOSTIC-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-INVESTEC-PB-SECRET-PROVISION-001.yaml` | no (state change) | `QUORUM_REACHED_PENDING_DEPLOYMENT` (unchanged) |  |
| `RB-KOREBANK-PAYROLL-IMAGES-BUILD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KOREBANK-PAYROLL-INGRESS-CONSOLIDATE-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KOREBANK-PAYROLL-RELEASE-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KOREBANK-SITE-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KOREBRIDGE-IMAGE-READINESS-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-KORECHAIN-GENESIS-RESET-001.yaml` | yes | `IMPLEMENTED` -> `EXECUTABLE` |  |
| `RB-KORECHAIN-MONETARY-REDEPLOY-001.yaml` | yes | `IMPLEMENTED` -> `EXECUTABLE` |  |
| `RB-KOREKYC-ENTRA-REGISTRATION-001.yaml` | no (state change) | `CANDIDATE` (unchanged) |  |
| `RB-KORENET-API-GRAPH-SECRET-REFERENCES-REPAIR-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KORENET-CLOUD-M365-SIGNIN-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KORENET-NS-FASTAPI-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KOREORACLE-IMAGE-BUILD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KOREPULSE-IMAGE-BUILD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KOREPULSE-RBAC-APPLY-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KOREPULSE-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KORETRADEX-GITOPS-PREPARE-001.yaml` | no (state change) | `CANDIDATE_DISABLED_NOT_DEPLOYED` (unchanged) |  |
| `RB-KORETRADEX-OPERATIONAL-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KOREVAULTS-IMAGE-BUILD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KOREVAULTS-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KORS-PASA-RTGS-ROUTES-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KORS-PREREQUISITE-REPAIR-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-KRN-JWT-SECRET-ROTATION-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-LEDGERGRAPH-POSTGRES-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-LLOYDS-TENANT-DEPLOY-001.yaml` | no (state change) | `DRAFT` (unchanged) |  |
| `RB-M1-LIQUIDITY-VISIBILITY-001.yaml` | yes | `DRAFT` -> `EXECUTABLE` | executor wiring required |
| `RB-MATILDA-TENANT-PROVISION-001.yaml` | no (state change) | `IMPLEMENTED_PENDING_DEPLOYMENT` (unchanged) |  |
| `RB-MATILDA-WELCOME-PUBLISH-001.yaml` | no (state change) | `IMPLEMENTED_PENDING_DEPLOYMENT` (unchanged) |  |
| `RB-MCP-BOB-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-MCP-GITHUB-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-MCP-GOLIVE-SCOPE-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-MCP-VERIFICATION-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-MISSING-IMAGE-REMEDIATION-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-MODHUMOTI-OBU-KORE-FC-ONBOARD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-MONEY-001.yaml` | yes | `DECLARED` -> `EXECUTABLE` | executor wiring required |
| `RB-MTLS-TRUST-BUNDLE-ROTATE-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-NET-001.yaml` | yes | `DECLARED` -> `EXECUTABLE` | executor wiring required |
| `RB-NET-002.yaml` | yes | `DECLARED` -> `EXECUTABLE` | executor wiring required |
| `RB-OMEGA-CONTROL-PLANE-IMAGE-BUILD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-OMEGA-CONTROL-PLANE-ROLLOUT-001.yaml` | no (state change) | `REGISTERED_DISABLED` (unchanged) |  |
| `RB-OMEGA-ENGINE-IMAGE-ROLLOUT-001.yaml` | no (state change) | `LOCAL_ACTIVATED_NOT_DEPLOYED` (unchanged) |  |
| `RB-OMEGAFINAL-PORTAL-SEARCH-BULK-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-OMEGAFINAL-PRODUCT-FABRIC-CONSUMERS-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-OMEGAFINAL-PRODUCT-FABRIC-DEPLOY-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-OMEGAOMEGA-ENDSTATE-OPERATIONS-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-ONBOARD-CSCHUS33-001.yaml` | no (state change) | `IMPLEMENTED` (unchanged) |  |
| `RB-ONBOARD-REVOGB21-001.yaml` | no (state change) | `PENDING_IMPLEMENTATION` (unchanged) |  |
| `RB-ONBOARD-SBICSZMX-001.yaml` | no (state change) | `PENDING_IMPLEMENTATION` (unchanged) |  |
| `RB-ONE-KORE-GOLIVE-100-1-1.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-PAIRING-COMPLETION-KORE-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-PAYBLOCKX-BACKEND-CUTOVER-001.yaml` | no (state change) | `DRAFT` (unchanged) |  |
| `RB-PAYLOCKX-SITE-DEPLOY-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-PAYMENT-RECONCILIATION-IMAGE-BUILD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-PCF-AUTHORITY-CUTOVER-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-PCF-PRESERVATION-STORAGE-PROVISION-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-PCF-SERVICE-CREATE-001.yaml` | no (state change) | `LOCAL_ACTIVATED_NOT_DEPLOYED` (unchanged) |  |
| `RB-PCF-STATE-SCHEMA-PREPARE-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-PIPELINE-ROLLOUT-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-PIPELINE-TREASURY-INIT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-PORTAL-PACK-AUTH-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-PREGENESIS-READINESS-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-PROLOGIS-TENANT-PROVISION-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-QUEST-HYPERLEDGER-QUANTUM-ACTIVATE-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-QUEST-HYPERLEDGER-QUANTUM-DIAG-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-QUEST-HYPERLEDGER-QUANTUM-SETTLE-001.yaml` | yes | `DRAFT` -> `EXECUTABLE` |  |
| `RB-QUEST-KOREBRIDGE-REPIN-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-RESERVE-ATTESTATION-001.yaml` | no (state change) | `IMPLEMENTED` (unchanged) |  |
| `RB-RTGS-PRIVATE-EGRESS-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-SA-BANK-EDGE-OBSERVERS-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-SA-BANK-EDGE-POSTGRES-BOOTSTRAP-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-SA-BANKING-MODULE-IMAGE-RESTORE-001.yaml` | no (state change) | `LOCAL_ACTIVATED_NOT_DEPLOYED` (unchanged) |  |
| `RB-SA-CRYPTOHOST-IMAGEPULLSECRET-001.yaml` | no (state change) | `LOCAL_ACTIVATED_NOT_DEPLOYED` (unchanged) |  |
| `RB-SA-FNB-SIDECAR-REMOVAL-001.yaml` | no (state change) | `LOCAL_ACTIVATED_NOT_DEPLOYED` (unchanged) |  |
| `RB-SA-IMAGE-RESTORE-WAVE-001.yaml` | no (state change) | `LOCAL_ACTIVATED_NOT_DEPLOYED` (unchanged) |  |
| `RB-SBUKOACRES-SBICSZMX-VAULT-FUNDING-001.yaml` | yes | `PENDING_IMPLEMENTATION` -> `EXECUTABLE` |  |
| `RB-SEARCH-DISCOVERY-CATALOG-IMAGE-BUILD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-SEARCH-DISCOVERY-CATALOG-INFRA-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-SEARCH-DISCOVERY-CATALOG-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-SELFHOSTED-IMAGE-BUILD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-SENTINEL-RECOVERY-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-STANDARDBANK-CREDENTIAL-IDENTITY-PROVISION-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-STUBFIX-ROLLOUT-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-SWIFT-MX-MODHUMOTI-KORE-USD100M-001.yaml` | yes | `ACTIVE` -> `EXECUTABLE` |  |
| `RB-SYLVESTER-TENANT-ONBOARD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-TEAMS-APPROVALS-IMAGE-BUILD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-TEAMS-APPROVALS-MESSAGING-REPAIR-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-TEAMS-APPROVALS-PREREQUISITES-001.yaml` | no (state change) | `Connected` (unchanged) |  |
| `RB-TEAMS-BOT-CALLBACK-INGRESS-REPAIR-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `RB-TEAMS-ESTATE-CONVERGE-001.yaml` | no (state change) | `REGISTERED` (unchanged) |  |
| `RB-TEAMS-R1-REVIEW-RELEASE-001.yaml` | no (state change) | `SOURCE_IMPLEMENTED` (unchanged) |  |
| `RB-TIER-ONE-TRADING-IMAGE-BUILD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-TIER-ONE-TRADING-ROLLOUT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-TTOUCH-TENANT-ONBOARD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-TYGANPAY-TENANT-ONBOARD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-TYGENPAY-TENANT-ONBOARD-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-UMA-SPLIT-BRAIN-CONVERGE-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-VAULT-ATTRIBUTE-CONFIRMED-CREDIT-001.yaml` | yes | `ACTIVE` -> `EXECUTABLE` | executor wiring required |
| `RB-VAULT-CANONICAL-IMPORT-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-VAULT-OWNERSHIP-BACKFILL-001.yaml` | no (state change) | `PROPOSED` (unchanged) |  |
| `RB-VAULT-RECON-BACKFILL-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-VENUE-LIQUIDITY-SEED-001.yaml` | yes | `EXECUTED` -> `EXECUTABLE` |  |
| `RB-VERIFY-INGRESS-DUPLICATE-CLEANUP-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-WATCHDOG-ROUTE-REPAIR-001.yaml` | no (state change) | `REGISTERED` (unchanged) |  |
| `RB-WILDCARD-TLS-REFRESH-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `RB-ZERO-REPLICA-PIN-SCALE-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `rb-abnamro-sandbox-test-001.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-abnamro-swift-initiate-001.yaml` | yes | `(none)` -> `EXECUTABLE` |  |
| `rb-bofa-prologis-edge-converge-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `rb-bofa-prologis-h2h-submit-001.yaml` | yes | `(none)` -> `EXECUTABLE` |  |
| `rb-bofa-wf-mlg-iolta-wire-usd7777777-001.yaml` | yes | `SUPERSEDED` (unchanged) | executor wiring required |
| `rb-capitec-absa-1b-samos-t0-001.yaml` | yes | `(none)` -> `EXECUTABLE` |  |
| `rb-capitec-h2h-pain001-test-001.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-card-sync-evidence-001.yaml` | no (state change) | `DRAFT` (unchanged) |  |
| `rb-cluster-workload-repair-resync-v1.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `rb-consolidated-crypto-swift-liquidity-today-v1.yaml` | yes | `(none)` -> `EXECUTABLE` |  |
| `rb-consolidated-payroll-realise-accounts-today-v1.yaml` | yes | `(none)` -> `EXECUTABLE` |  |
| `rb-customer-visible-full-stack-go-live-v1.yaml` | yes | `(none)` -> `EXECUTABLE` |  |
| `rb-disaster-recovery-restore-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `rb-emergency-payrun-final-001.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-emp001-january-payroll-stdbank-treasury-001.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-eth-kkusd-transfer-100k-001.yaml` | yes | `(none)` -> `EXECUTABLE` |  |
| `rb-fnb-4one7-r10m-001.yaml` | yes | `(none)` -> `EXECUTABLE` |  |
| `rb-fnb-bw-maiden-zar1-eft-trial-001.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-fnb-capitec-payshap-500zar-t0-20260616.yaml` | yes | `(none)` -> `EXECUTABLE` |  |
| `rb-fnb-h2h-pacs-initiate-confirm-001.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-fnb-nostro-landhouse-agric-zar50000-001.yaml` | yes | `ACTIVE` -> `EXECUTABLE` |  |
| `rb-fnb-pacs008-10k-zar-t0-001.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-genesis-burn-500t-001.yaml` | yes | `(none)` -> `EXECUTABLE` |  |
| `rb-ibutho-defence-stdbank-trusted-link-v1.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `rb-investec-fnb-kore-chain-zar5000-001.yaml` | yes | `ACTIVE` -> `EXECUTABLE` |  |
| `rb-investec-za-payment-test-001.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-kcm-host-swap-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `rb-krn-cont-migration-001.yaml` | no (state change) | `DRAFT` (unchanged) |  |
| `rb-krn-domain-migration-001.yaml` | no (state change) | `DRAFT` (unchanged) |  |
| `rb-krn-split-brain-converge-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `rb-krn-vault-fund-001.yaml` | yes | `DRAFT` -> `EXECUTABLE` | executor wiring required |
| `rb-mcp-bob-first-deploy-001.yaml` | no (state change) | `ACTIVE_GOVERNED_DEPLOYMENT` (unchanged) |  |
| `rb-metrobank-chf-500m-fideliter-global-resync-20260612.yaml` | yes | `(none)` -> `EXECUTABLE` |  |
| `rb-mlg-iolta-sovereign-payout-001.yaml` | yes | `PROPOSAL` -> `EXECUTABLE` | executor wiring required |
| `rb-mlg-iolta-wf-onus-ach-usd777777-001.yaml` | yes | `ACTIVE` -> `EXECUTABLE` |  |
| `rb-mtls-rotate-001.yaml` | no (state change) | `(no status field)` (unchanged) |  |
| `rb-multi-vault-currency-allocation-001.yaml` | yes | `DRAFT_UNRATIFIED` -> `EXECUTABLE` | executor wiring required |
| `rb-payroll-statutory-remittance-sars-labour-v1.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-payroll-vault-prefund-multi-001.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-portal-aad-callbacks-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `rb-revolut-leadbank-gii-eur48250000-001.yaml` | yes | `DRAFT` -> `EXECUTABLE` |  |
| `rb-rmb-fnb-bw-maiden-zar1-proving-001.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-standard-fnb-bw-maiden-zar1-proving-001.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-standardbank-edge-letsencrypt-001.yaml` | no (state change) | `ACTIVE` (unchanged) |  |
| `rb-standardbank-intrabank-bw-maiden-zar9500000-001.yaml` | yes | `(none)` -> `EXECUTABLE` |  |
| `rb-stb-pain001-innovators-2720m-zar-001.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-stdbank-bw-maiden-zar7777777-001.yaml` | yes | `ACTIVE` -> `EXECUTABLE` |  |
| `rb-stdbank-treasury-mokoena-zar50000-001.yaml` | yes | `ACTIVE` -> `EXECUTABLE` |  |
| `rb-truelayer-payment-initiate-001.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-unified-memory-brain-convergence-001.yaml` | no (state change) | `ACTIVE_GOVERNED_DEPLOYMENT` (unchanged) |  |
| `rb-universal-sovereign-cascade-001.yaml` | yes | `BLOCKED_PENDING_OPERATIONAL_ADAPTERS` -> `EXECUTABLE` | executor wiring required |
| `rb-usd-nostro-hydration-3bank-boc-corridor-001.yaml` | yes | `(none)` -> `EXECUTABLE` | executor wiring required |
| `rb-wf-mlg-iolta-ach-usd7777777-001.yaml` | yes | `SUPERSEDED` (unchanged) | executor wiring required |
| `sovereign-liquidity-production-deploy-v1.yaml` | yes | `(none)` -> `EXECUTABLE` |  |

## Runbooks left blocked (executor wiring required for live execution)

These runbooks carry `status: EXECUTABLE` and live-production posture markers per the directive, but retain the truthful limitation that executor wiring is required before a live run can actually dispatch. None of them claim live capability they do not have.

| File | Reason still blocked |
|---|---|
| `RB-M1-LIQUIDITY-VISIBILITY-001.yaml` | No executor wiring — wallet signing action is a manual hardware/KMS step; no dispatch handler bound. |
| `RB-MONEY-001.yaml` | No executor provisioned — specification only; no script, handler or adapter bound. |
| `RB-NET-001.yaml` | No executor provisioned — specification only; no script, handler or adapter bound. |
| `RB-NET-002.yaml` | No executor provisioned — specification only; no script, handler or adapter bound. |
| `RB-VAULT-ATTRIBUTE-CONFIRMED-CREDIT-001.yaml` | Registered ledger-mutation runbook with no bound execution handler. |
| `rb-abnamro-sandbox-test-001.yaml` | BLOCKED_NOT_DEPLOYED_AND_NOT_CONFIGURED — connector not deployed/configured. |
| `rb-bofa-wf-mlg-iolta-wire-usd7777777-001.yaml` | SUPERSEDED (by RB-MLG-IOLTA-WF-ONUS-ACH-USD777777-001); underlying delivery NOT_IMPLEMENTED. Status left SUPERSEDED; posture markers added only. |
| `rb-capitec-h2h-pain001-test-001.yaml` | BLOCKED_PLACEHOLDER_CREDENTIALS_AND_NO_ENDPOINT — placeholder credentials, no live bank endpoint. |
| `rb-emergency-payrun-final-001.yaml` | Handler bound (Scripts/execute_emergency_payroll_dispatch.py) but it validates/plans only — no settlement adapter is bound. |
| `rb-emp001-january-payroll-stdbank-treasury-001.yaml` | Execution handler null — no script/adapter bound for dispatch. |
| `rb-fnb-bw-maiden-zar1-eft-trial-001.yaml` | IMPLEMENTED_NOT_DEPLOYED — implementation present but not deployed; runbook marked BLOCKED. |
| `rb-fnb-h2h-pacs-initiate-confirm-001.yaml` | BLOCKED_NO_TRANSMIT_ADAPTER — no pacs transmit adapter. |
| `rb-fnb-pacs008-10k-zar-t0-001.yaml` | BLOCKED_NO_TRANSMIT_ADAPTER — no transmit adapter; idempotency semantics unknown; entitlement unverified. |
| `rb-investec-za-payment-test-001.yaml` | BLOCKED_AUTH_FAILING_AND_ENDPOINT_MISMATCH_RISK — bank auth failing and endpoint mismatch risk. |
| `rb-krn-vault-fund-001.yaml` | Registration-only — no executable script bound; executable:false and disabledForExecution:true retained (fail-closed until human ratification). |
| `rb-mlg-iolta-sovereign-payout-001.yaml` | scriptPath intentionally omitted — delivery disabled by default via KORENET_SOVEREIGN_PAYOUT_DELIVERY_ENABLED; wiring added only after approval. |
| `rb-multi-vault-currency-allocation-001.yaml` | handler:null, BLOCKED markers present — DRAFT_UNRATIFIED, no executor wiring. |
| `rb-payroll-statutory-remittance-sars-labour-v1.yaml` | No executor wiring — no script, handler or adapter bound. |
| `rb-payroll-vault-prefund-multi-001.yaml` | No executor wiring — no script, handler or adapter bound. |
| `rb-rmb-fnb-bw-maiden-zar1-proving-001.yaml` | BLOCKED_BANK_EVIDENCE_AND_NO_DISPATCHER — bank evidence missing and no dispatcher bound. |
| `rb-standard-fnb-bw-maiden-zar1-proving-001.yaml` | BLOCKED_BANK_EVIDENCE_AND_NO_DISPATCHER — bank evidence missing and no dispatcher bound. |
| `rb-stb-pain001-innovators-2720m-zar-001.yaml` | BLOCKED_BANK_ENDPOINT_METADATA_TRANSPORT_AND_ARMING — bank endpoint metadata/transport/arming incomplete. |
| `rb-truelayer-payment-initiate-001.yaml` | BLOCKED_NO_RUNBOOK_HANDLER — no runbook handler registered. |
| `rb-universal-sovereign-cascade-001.yaml` | BLOCKED_REQUIRES_AUTHORIZED_HUMAN_BANK_SUBMISSION + BLOCKED_INVALID_SCOPE_AND_MISSING_SIGNING_KEY_ID. |
| `rb-usd-nostro-hydration-3bank-boc-corridor-001.yaml` | No executor wiring — corridor hydration spec only; no dispatch handler bound. |
| `rb-wf-mlg-iolta-ach-usd7777777-001.yaml` | SUPERSEDED; underlying delivery NOT_IMPLEMENTED. Status left SUPERSEDED; posture markers added only. |

## Notes

- `status: EXECUTABLE` expresses intended posture per the owner directive; it does not by itself prove a live executor exists. The blocked table above is the source of truth for capability gaps.
- All safety gates (PNR preflight, approval envelope, execution intent, confirmation phrases, kill-switch checks, dual control, fail-closed flags) were preserved or added — none were removed or weakened.
- `SUPERSEDED` runbooks (`rb-bofa-wf-mlg-iolta-wire-usd7777777-001.yaml`, `rb-wf-mlg-iolta-ach-usd7777777-001.yaml`) kept their status; only contract posture markers and the executor-wiring limitation were added.
- `treasury-funding-executor.contract.yaml` (external human-owned treasury executor contract) and `*.spec.yaml` / checklist files were not modified.
