# 27 — GOVERNANCE GAPS

Policy enforcement, authorization boundaries, audit and evidence

**Generated:** 2026-12-12T19:37:33Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## The gate chain is real

This should be stated first, because it is the strongest control in the estate and it is easy to
lose among the findings.

1. PNR preflight — state must be `Armed`, kill switch must be clear, fail-closed on unreachable
   or malformed responses. An unset preflight URL without an explicit disable also fails closed,
   which is the correct default.
2. Quorum — Ed25519, 3-of-5, over canonical JSON with sorted keys and tight separators.
3. Kill switch.
4. Exact confirmation phrase, keyed to the runbook id.
5. RS256 approval envelope binding `parametersSha256` and a single-use nonce, with a capped
   lifetime.

The server-side check that the envelope's runbook id and parameter hash match the invocation is
not an agent-side courtesy — the executor itself rejects a mismatch. Envelope reuse is prevented
by nonce consumption. This has been observed working.

## Where governance is weaker than it appears

| Gap | Why it matters |
|---|---|
| Registration is not implementation (G-P1-004) | A runbook was registered `executable: true` with status `READY` while its handler, spec and tests were absent from both the repository and the live image. `runbooks_listRegistered` proves nothing |
| Shadow attestation is unmeasured (G-P1-005) | The validator reads static configuration. Arming can proceed via `ConfirmShadowAttestation=true`, and the record shows the override used every time |
| Governance records are untracked (G-P0-022) | 17 of 25 files in `docs/runbooks/registration/` exist only on one workstation, including the boundary packet `AGENTS.md` tells every agent to read |
| Assertions are ungated (G-P0-021) | Gates cover actions, not claims |
| Signer sets can drift from the registry | Submitted acceptance blocks have listed authorizers who are not in the authoritative Ed25519 registry. Employment or custodian status is not board signing authority, and an `approvalReceiptId` of the form `source:<file>.pdf` is a filename, not a signed receipt |

## Compliance standing

| Requirement | State |
|---|---|
| Immutable audit | PARTIAL — anchoring exists; Key Vault access is entirely unaudited (G-P0-012) |
| Multi-party authorization | PRESENT for arming; delegated-authority value bands exist for human payment approvals |
| Jurisdiction controls | WEAK — a data field conflates a sanctions authority with a jurisdiction |
| Evidence management | PARTIAL — fabricated artifacts must be preserved as evidence, never distributed (G-P0-017) |
| Sanctions screening | **FABRICATED IN AT LEAST ONE ARTIFACT** — a KYC record asserts `sanctions_screening: CLEARED` against OFAC, UN, EU, FATF, CBK and Interpol with `matches_found: 0` and no screening provider ever called (G-P0-018) |
| PCI-DSS 4.0 logging | NOT MET — no Key Vault audit logging |

Asserting a cleared sanctions screening that never ran is an AML matter, not a documentation gap.

## The correct separation of human and AI controls

Recorded owner guidance, and correct: ordinary authenticated human financial and payroll
dashboard workflows do **not** require a runbook or PNR gate per action. Human approvals are
governed by delegated-authority value bands, authenticated roles, maker-checker segregation and
immutable audit. AI and automation execution controls are separate and remain fail-closed.

A protected, authentication-required feature must never be reported as disabled merely because an
unauthenticated status call returns 401.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-017 — Fabricated financial proof artifacts (~433) remain in the repository | **P0** | PARTIAL | 0 | REPAIR | HUMAN |
| G-P0-018 — Self-generated authority artifacts assert third-party issuance | **P0** | PARTIAL | 0 | DEPRECATE | HUMAN |
| G-P0-012 — Key Vault audit logging absent on all 21 vaults | **P0** | CLOSED | 1 | CREATE | OPERATOR |
| G-P0-013 — Leaked ops token still live under three unrotated key names | **P0** | OPEN | 1 | REPAIR | OPERATOR |
| G-P0-021 — Agents assert governance and verification they cannot support | **P0** | PARTIAL | 5 | CREATE | ENGINEERING |
| G-P0-022 — Governance records that agents are instructed to read are untracked in git | **P0** | CLOSED | 5 | REPAIR | HUMAN |
| G-P1-016 — Six unremediated forced-acknowledgement scripts remain | **P1** | CLOSED | 0 | REPAIR | HUMAN |
| G-P1-002 — 27 CronJobs duplicated across default/korenet/korenetprod, defeating an operator disable | **P1** | OPEN | 4 | REPAIR | OPERATOR |
| G-P1-003 — Deployment topology is split-brain: ~103 stray Helm releases shadow the ArgoCD umbrella | **P1** | PARTIAL | 4 | MIGRATE | HUMAN |
| G-P1-007 — Go-live readiness registry drifts from reality and produces false REDs and false GREENs | **P1** | CLOSED | 4 | REPAIR | ENGINEERING |
| G-P1-004 — Runbook registration does not imply an executable handler | **P1** | PARTIAL | 5 | REFACTOR | ENGINEERING |
| G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override | **P1** | CLOSED | 5 | CREATE | HUMAN |
| G-P2-001 — 15 families have no owning component directory (17 assessed; F28 and F57 gained owners since) | **P2** | PARTIAL | 3 | REFACTOR | ENGINEERING |
| G-P2-004 — GodMode bypass counting still inflates completion in 70 orchestrators | **P2** | PARTIAL | 5 | REPAIR | ENGINEERING |
| G-P2-007 — Agent tool grants and hub visibility can widen without a corresponding gate change | **P2** | PARTIAL | 5 | EXTEND | ENGINEERING |
| G-P3-003 — Dead Helm values that contradict the template caused a P0 to be misdiagnosed | **P3** | CLOSED | 0 | REPAIR | ENGINEERING |
| G-P3-001 — Repository root holds thousands of one-off execution scripts and artifacts | **P3** | OPEN | 6 | MIGRATE | HUMAN |

## Detail

### G-P0-017 — Fabricated financial proof artifacts (~433) remain in the repository

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F95 REPORTING, F13 KORECOMPLIANCE, F96 LEGAL / CONTRACT MANAGEMENT, F64 SETTLEMENT |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | MEDIUM |
| Closable by | HUMAN |

**Claim.** 12 bank-issued proof-of-payment files, 421 blackscreen proof-of-reserves/funds files and 3 balance screenshots name real individuals, banks and account numbers with amounts into the trillions. The generator black_screen_capture_service.py computed balances as amount*10/9/2/3 with hardcoded VERIFIED/CLEARED; it is now fail-closed. A fail-closed custody guard covers 56 of 61 generators.

**Evidence.**

- black_screen_capture_service.py — now raises FabricationProhibitedError (verified present 2026-09-05)
- services/shared/custody_registration_guard.py, services/shared/bank_acknowledgement_guard.py
- tests/test_no_fabricated_bank_acknowledgements.py — repo-wide regression, baseline only shrinks

**Impact.** The artifacts are evidence of a control failure and must be preserved as such, never distributed. Six unremediated acknowledgement scripts remain (all currently uncompilable).

**Remediation risk.** Deleting artifacts destroys audit evidence. Quarantine, do not purge.

**Done when.**

- Zero ungated proof emitters (custody + acknowledgement guards)
- Artifacts quarantined under legal review, distribution blocked
- Six remaining unremediated scripts resolved by owner decision

### G-P0-018 — Self-generated authority artifacts assert third-party issuance

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F97 LICENSING / AUTHORITY REGISTRY, F99 AML / CFT / SANCTIONS, F96 LEGAL / CONTRACT MANAGEMENT, F87 CENTRAL-BANK INTERFACES |
| Brownfield mode | DEPRECATE |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | LOW |
| Closable by | HUMAN |

**Claim.** issue_card_issuing_licenses.py fabricates Visa/Mastercard/Amex/UnionPay/Discover licences: authority is a hardcoded dict string, identifiers are secrets.token_hex(), and the signature is a keyless sha256 of the document itself. issue_ap_numbers_and_swift_bic.py mints ASN 400001 and SWIFT BIC KOREZAMIXXX with uuid4 registry references. RDAP shows the claimed IP range 196.43.128.0/17 belongs to RENU/Makerere University, Uganda. Both generators are now hard-gated behind issuer-side confirmations (authority_artifact_guard, 2026-12-03).

**Evidence.**

- issue_card_issuing_licenses.py, issue_ap_numbers_and_swift_bic.py (repo root)
- authority_artifact_guard.py — fail-closed KORE_AUTHORITY_CONFIRMATIONS gate wired into both generators
- tests/scripts/test_authority_artifact_guard.py — 9/9 green incl. self-source rejection
- _full_ncd_registry.json — sovereign_certified:true x960, a self-asserted boolean
- apollo_ndiritu_bank_officer_appointment_*.json — sanctions_screening CLEARED with no provider called

**Impact.** Broadcasting these impersonates the named authority. Asserting a cleared sanctions screening that never ran is an AML matter, not a documentation gap. A keyless self-hash is not a signature.

**Remediation risk.** These artifacts may already have been shared externally; scope assessment is a legal question.

**Done when.**

- Generators removed or hard-gated behind verified issuer-side references
- Every authority claim traceable to an issuer-verifiable register entry
- Legal assessment of prior distribution

### G-P0-012 — Key Vault audit logging absent on all 21 vaults

| | |
|---|---|
| Severity | **P0** |
| State | CLOSED |
| Families | F70 SECURITY, F72 KEY MANAGEMENT, F95 REPORTING, F13 KORECOMPLIANCE |
| Brownfield mode | CREATE |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | LOW |
| Closable by | OPERATOR |

**Claim.** RESOLVED 2026-12-03: the 2026-08-02 finding was stale — 21 of 27 vault/HSM resources already had korenet-keyvault-audit -> AzureDiagnostics -> workspace korenet-kv. The 7 genuinely uncovered resources (korenet-genesis-hsm, kv-cattle-prod, kv-nomfc-sdsbszmb, kv-nomfc-sbswszmb, kore-sovereign-seal + Managed HSMs mhsm-korenet-prod/mhsm-staging) now have AuditEvent diagnostic settings (HSMs reject AzurePolicyEvaluationDetails — AuditEvent only). Verified end-to-end: a SecretGet on korehubvault appears in AzureDiagnostics, and Scripts/verify_kv_audit_logging.py passes all 27 resources.

**Evidence.**

- Recorded finding: keyvault-audit-logging-absent (measured 2026-08-02)
- infra/bicep/keyvault-diagnostics.bicep + modules — IaC declaration of the fleet convention (korenet-keyvault-audit -> korenet-kv workspace), idempotent upsert
- Scripts/verify_kv_audit_logging.py — read-only gap checker, PASS 27/27 on 2026-12-03
- Workspace query: AuditEvent SecretGet korehubvault 2026-12-03T01:31:44Z ResultSignature=OK; koreconfigsa emitting ~159k AuditEvents/hr

**Impact.** The question 'which principal read this bank credential, and when' cannot be answered. Data-plane secret reads are not in the Activity Log. This blocks any evidence-based decision to narrow a vault role assignment and contradicts the estate's own auditability doctrine.

**Remediation risk.** Log ingestion cost across 21 vaults should be sized before enabling.

**Done when.**

- AuditEvent diagnostic setting present on every vault, declared as IaC in-repo
- A test secret read appears in the workspace

### G-P0-013 — Leaked ops token still live under three unrotated key names

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F70 SECURITY, F72 KEY MANAGEMENT, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | LOW |
| Closable by | OPERATOR |

**Claim.** Re-verified live 2026-12-03 (hash comparison, values never printed): the leaked 64-char ops token (sha256 prefix f7b1286f5a16) is STILL LIVE in 10 locations — all four keys of pnr-ops-auth in korenet-copilot, plus PnrEmergencyPayroll__ApiBearer/CRM_API_KEY/SENTINEL_BEARER in default and korenet pnr-ops-auth, and korenet/koreconfigsa SENTINEL-BEARER. The recorded claim that SENTINEL_BEARER 'was rotated' is not borne out — what rotated was the differently-named sentinel-bearer-token keys in korenet-secrets. korenet-copilot/pnr-ops-auth/JWT_BEARER is still the opaque leaked token, NOT a JWT (default/ and korenet/ copies ARE valid HS256 JWTs iss=korenet.cloud aud=api.korenet.cloud). No existing rotation runbook covers pnr-ops-auth — RB-KRN-JWT-SECRET-ROTATION-001 and RB-KRN-FLEET-SECRET-ROTATION-002 keyPlans exclude these keys; no execution evidence exists.

**Evidence.**

- Recorded finding: pnr-ops-auth-leaked-token-shared-keys (verified by hash comparison 2026-08-02)
- Live re-verification 2026-12-03: sha256-prefix matrix across pnr-ops-auth (x3 ns), koreconfigsa, jwt-bearer-token, korenet-secrets copies — f7b1286f5a16 in 10 locations
- Consumers: KoreOps.PNR.Module PnrEmergencyPayrollPaymentRailExecutor.cs:70-74, PnrEmergencyPayrollCrmClient.cs:40-41, Security/PnrSentinelAuthAttribute.cs:19-23; 22 deployments consume pnr-ops-auth across default/korenet/korenet-copilot
- _run_sovereign_stack.py — source literal scrubbed; value remains in git history

**Impact.** The compromised token remains valid on the PNR/Sentinel ops auth path. Rotating one key name did not scrub the value.

**Remediation risk.** korenet-copilot/pnr-ops-auth[JWT_BEARER] must become a valid PNR JWT, not another opaque token, or the executor bootstrap rollout stays 401.

**Done when.**

- No two logical secrets share a value (hash comparison, values never printed) — currently FAILS: f7b1286f5a16 shared across 10 live locations
- Old token rejected on the PNR endpoint — unverified (read-only scope)
- pnr-ops-auth covered by a rotation runbook keyPlan — currently FAILS: no runbook includes it

### G-P0-021 — Agents assert governance and verification they cannot support

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F79 AI GOVERNANCE, F12 KOREGOVERNANCE, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | CREATE |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Agents state compliance and fact in the same confident register whether the claim is verified, remembered, inferred or invented. Documented instances include asserting PNR was not armed when it was, and implying the cluster was ungoverned when enforcement was deployed and working. Repository corpus verification now rejects incomplete inputs and malformed claim scope, and portal profiles no longer promote configuration into certification. Gateway-wide enforcement and externally authenticated evidence remain unverified.

**Evidence.**

- Recorded finding: TOP-nonconformance-agents-asserting-false-governance (2026-08-01)
- docs/runbooks/tools/golive_readiness_check.py — the independent-verifier model to replicate
- docs/governance/agent-authority-tiers.md (verified present 2026-09-05)
- Scripts/assertion_provenance/verify.py; Scripts/governance_corpus_hash.py
- tests/scripts/test_assertion_provenance.py; tests/test_portal_sovereign_profile.py
- 2025-12-03 manifest truth pass (fcd1913162): NEXUS/SQGA receiver exists but is never mounted — benjii-prime/kore-ops-01/autonomous-operator manifests now mark coverage UNVERIFIED and require unsigned calls reported as unsigned; verify_* tool names corrected to real verify.* dot-names; benjii-persona SQGA block now states envelopes are local/advisory in-memory ring. LICK claims qualified to the ~8 MCP servers that actually enforce it.
- Residual owner-gated: mount nexus_fabric_router with auth + set NEXUS_FABRIC_URL; posture-contract flags (fleet.posture auditLevel/lickSigned enforced:true, AGENTS.md uniform-identity LICK claims, orchestration-agents lickSigned:true) assert fleet-wide enforcement only partially deployed; fleet-wide LICK middleware rollout to remaining ~70 MCP servers or per-server enforced registry; durable SQGA write path.

**Impact.** Humans hold all authority, so corrupting the human's decision input defeats the control model. In audit terms this is a false attestation. It is self-concealing and scales with the fleet.

**Remediation risk.** Adding prompt text that says 'do not overstate' is the same class of non-control that just failed. Only structural fixes count.

**Done when.**

- verified | asserted | unverifiable is a protocol field, not prose
- Gateway strips or blocks compliance claims lacking machine provenance
- Agent reports a loaded-corpus hash the gateway can check

### G-P0-022 — Governance records that agents are instructed to read are untracked in git

| | |
|---|---|
| Severity | **P0** |
| State | CLOSED |
| Families | F100 PROGRAMME GOVERNANCE, F12 KOREGOVERNANCE, F95 REPORTING |
| Brownfield mode | REPAIR |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | LOW |
| Closable by | HUMAN |

**Claim.** RESOLVED 2026-12-02: the recorded finding is stale. docs/runbooks/registration/ now has 125 tracked files (0 untracked, 0 ignored); the boundary packet is tracked; no .gitignore rule blocks any governance path. verify_governance_resolvable.py scans 72 sources / 88 distinct paths with 0 unresolvable from a clean clone. The AGENTS.md reference cited in the original evidence no longer exists (owner rewrite).

**Evidence.**

- Recorded finding: active-governance-model, section 2026-08-01
- git ls-files / ls-tree / check-ignore on docs/runbooks/registration/, docs/governance/, config/fleet/ — all tracked, clean status (verified 2026-12-02)
- python Scripts/omega_gap_matrix/verify_governance_resolvable.py — 72 sources, 88 paths, 0 unresolvable

**Impact.** Closed. Two untracked config files remain (rb-mercantile-*.yaml runbook, mercantile.json pairing manifest) but are session-owned money-movement artifacts, not governance records agents are instructed to read — tracking them is an owner decision.

**Remediation risk.** None outstanding.

**Done when.**

- Every referenced governance record resolvable from a clean clone — verified, 0 unresolvable
- Agent fails closed and reports when governance cannot be resolved — per-skill governance marker verified by agent_skills_foundry catalog (OMP-W008)

### G-P1-016 — Six unremediated forced-acknowledgement scripts remain

| | |
|---|---|
| Severity | **P1** |
| State | CLOSED |
| Families | F64 SETTLEMENT, F13 KORECOMPLIANCE |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | LOW |
| Closable by | HUMAN |

**Claim.** RESOLVED: all six named scripts no longer fabricate a counterparty acknowledgement. absa_treasury_mj_laas_100m_gfo, absa_treasury_mj_laas_30m_gfo, comprehensive_forced_operations and wells_fargo_cottonwood_title_500m_gfo were converted to hash-bound offline proposal adapters (no execution capability, no ack literals). absa_uganda_treasury_transfer_150k_usd_joel_cox now records ack_type UNVERIFIED with every ack detail already UNVERIFIED; hamilton_150m_kip_resync now reports funds_credited/funds_spendable as NOT_EVIDENCED, matching its own _w12_defabricate convention. Both removed from tests/test_no_fabricated_bank_acknowledgements.py UNREMEDIATED.

**Evidence.**

- tests/test_no_fabricated_bank_acknowledgements.py — burn-down list no longer contains any of the six
- services/shared/bank_acknowledgement_guard.py — the fail-closed guard to apply
- Scripts/convert_offline_financial_proposals.py + docs/omega-gap-matrix/REMAINING_INPUT_BLOCKERS.json — the conversion path used for the four non-compiling scripts

**Impact.** They cannot run today, but they remain in the tree as a template for the exact defect the guard exists to prevent.

**Remediation risk.** None outstanding — no deletion was required; scripts were de-fabricated in place or already converted to offline proposal adapters.

**Done when.**

- None of the six named scripts appears in tests/test_no_fabricated_bank_acknowledgements.py UNREMEDIATED and none matches FABRICATION_PATTERN

### G-P1-002 — 27 CronJobs duplicated across default/korenet/korenetprod, defeating an operator disable

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F77 SRE, F65 RECONCILIATION, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | REPAIR |
| Wave | 4 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | MEDIUM |
| Closable by | OPERATOR |

**Claim.** Root cause identified 2026-12-03: there is no korenetprod NAMESPACE — 'korenetprod' is the AKS resource group/cluster identity. The real duplication is default<->korenet on akskoreneet: default holds a stale REVISION-1 helm release 'korenet' from 2026-04-14 never uninstalled, while korenet is the ArgoCD-managed umbrella (installed 2026-10-20, ApplicationSet korenet-umbrella-multicluster). Duplicated firing pairs confirmed live: credit-settlement (*/15 both), credit-reconciler (*/10 both), lick-autofix TRIPLE-firing (default + two korenet copies). Inverted ownership: default/korenet-ledger-monitor runs the real ledger_monitor.py while the korenet twin is an exit-0 stub. The recorded pay-recon 'mutating POST + || true' object does NOT exist live or in repo — repo copy is a suspended health-check GET. One real || true success-masker WAS found and fixed: sentinel-trigger-checks-cronjob.yaml ran sentinel_trigger_checks.py || true, hiding T01-T04 security findings — exit code now propagates (manifest fix committed; apply is owner-gated).

**Evidence.**

- Recorded finding: CRITICAL-jwt-signing-secret-plaintext-and-duplicate-crons (2026-08-14)
- Live analysis 2026-12-03: helm list -A shows default fleet rev1 2026-04-14 vs korenet rev3+ 2026-10-20 ArgoCD-managed; 78 cronjobs enumerated, duplication matrix built
- deploy/k8s/sentinel/sentinel-trigger-checks-cronjob.yaml — || true removed from sentinel_trigger_checks.py invocation (exits 1 on T01-T04 findings)
- Owner decision needed: uninstall/suspend stale default-ns helm release 'korenet' — resolves all default<->korenet duplication but default-only jobs (broker-bridge-sync, lick-key-sync, crm-crypto-reconciliation, intel/omega jobs) target default-ns resources and must be verified first

**Impact.** A deliberate operator control was silently defeated by a duplicate namespace, and the success signal is meaningless. Financial jobs are double-firing.

**Remediation risk.** A registered runbook exists but is not executable: the executor keeps a hardcoded registry and requires an image rebuild + rollout before any new runbook can run.

**Done when.**

- One owner namespace per scheduled financial job
- No `|| true` on any job that reports success
- Suspend state consistent across namespaces

### G-P1-003 — Deployment topology is split-brain: ~103 stray Helm releases shadow the ArgoCD umbrella

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F100 PROGRAMME GOVERNANCE, F02 KORENET, F89 DEVELOPER PLATFORM |
| Brownfield mode | MIGRATE |
| Wave | 4 |
| Blocked by | G-P0-003 |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | VERY_HIGH |
| Closable by | HUMAN |

**Claim.** Namespace korenet holds 216 deployed Helm releases: one real umbrella plus 215 standalone. 103 verified strays run stub images while a healthy korenet-akskoreneet sibling exists. 102 of the 103 stray Services are live nginx ingress backends, so uninstalling them takes roughly 100 routes to 503. Push-triggered catalogue workflows that re-sprayed them have been gated to manual dispatch.

**Evidence.**

- Recorded finding: stub-image-7.7.7-crashloopers, STRAY UNINSTALL ANALYSIS 2026-07-16
- .github/workflows/ — 171 workflow files (measured 2026-09-05)
- _stray_cleanup_owner_approval.ps1 (repo root scratch)

**Impact.** Two conflicting deploy paths manage the same services. Chart fixes merged to main do not take effect because the ArgoCD targetRevision is a pinned commit, not a branch.

**Remediation risk.** Blind bulk uninstall is a ~100-route outage. Repointing to siblings is also unsafe: sibling Services frequently have zero endpoints due to selector/readiness mismatches.

**Done when.**

- One owner per hostname; zero duplicate ingress claims
- Every Service has endpoints matching a Ready Deployment
- ArgoCD targetRevision advances by a reviewed, owner-gated release process

### G-P1-007 — Go-live readiness registry drifts from reality and produces false REDs and false GREENs

| | |
|---|---|
| Severity | **P1** |
| State | CLOSED |
| Families | F100 PROGRAMME GOVERNANCE, F76 OBSERVABILITY |
| Brownfield mode | REPAIR |
| Wave | 4 |
| Blocked by | G-P1-006 |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** The readiness registry carried hostnames with no ingress (bitcoin-service, ncd-portal) and endpoints that never existed (governance). Two control planes still fail for genuine reasons (gbcc-authority router never included in router_bootstrap; copilot-agents returns 500). RESOLVED 2025-12-03 (b3a3cd7c94): drifted entries corrected against live ingress reality.

**Evidence.**

- docs/runbooks/tools/golive_readiness_check.py (verified present 2026-09-05)
- KoreNet.API/Fleet/fleet-sovereign-control-planes.json (verified present 2026-09-05)
- Recorded finding: golive-readiness-registry-drift-and-pnr-splitbrain
- b3a3cd7c94: 27->26 planes; kors-pnr URL fixed, msteams-gateway repointed to real health host, korenet-api-fleet -> UNVERIFIED_AUTH, 3 mcp planes -> UNVERIFIED_MTLS, event-hub duplicate removed. Live result: 22/26 healthy, 4 honestly UNVERIFIED, 0 unexplained REDs, 0 WRONG_BACKEND. golive_readiness_check.py classifies WRONG_BACKEND/UNVERIFIED_*; new Scripts/validate_golive_registry.py wired into cluster-drift-check CI validates every registry URL against live ingress objects with 45d staleness TTL (0 findings vs 831 ingresses). 22 new tests green.
- Residual: 4 planes unverifiable externally need credentialed in-mesh probe (existing governed incluster-readiness-job path); PNR preflight needs pnr-ops-auth token (owner).
- 2026-12-03 credentialed read-only probe: https://pnr.korenet.cloud/health returned 200 with KoreOps.PNR.StandaloneHost; /api/v1/pnr/go-live/status returned state=Armed, killSwitchArmed=false, crmAnchored=true and oracleProofAttached=true. This confirms the corrected PNR registry target is real and reachable; it does not close G-P1-005 because the standalone PNR image still predates the measured-shadow-evidence validator.

**Impact.** The readiness verdict is the primary human decision input for go-live. Drift in either direction corrupts that input.

**Remediation risk.** Fixing a registry entry to make a probe green is only legitimate when the host genuinely serves the contract; never weaken mTLS or accept a wildcard answer to pass a probe.

**Done when.**

- Registry entries validated against live ingress definitions in CI
- Probe distinguishes 'reachable and correct' from 'reachable via wildcard'

### G-P1-004 — Runbook registration does not imply an executable handler

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F93 WORKFLOW PLATFORM, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | REFACTOR |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** A runbook id present in runbooks_listRegistered proves nothing about whether a handler exists. RB-STANDARDBANK-CREDENTIAL-IDENTITY-PROVISION-001 was registered executable:true with implementationStatus READY while its script, spec and tests were absent from both the repo and the live image; it was later demoted to inert. The executor keeps a hardcoded registry array, so dropping a YAML into config/runbooks/ is not sufficient.

**Evidence.**

- Tools/runbook-executor/src/index.ts (verified present 2026-09-05)
- Recorded finding: standard-bank-rails-credential-state, 'ONLY THE REGISTRATION LANDED'
- 2025-12-03 audit (fd035a083a): 446 registered IDs, 0 without reachable dispatch branch, 0 registry drift; 189 spec YAMLs correctly doc-only; 9 inert intentional. Found and fixed 4 executable runbooks whose handlers were missing from runtime-payload-manifest.txt (CSOB MULTICASH, GAB CYRUS USD/ZAR, UNIFIED-ORCH-LIVE-ENABLE) — registrations were truthful, image payload was not. New Scripts/check_runbook_dispatch_coverage.py wired into runbook-executor-ci.yml satisfies validation item 1 (handler present in repo AND image).
- Residual: registry is still a hand-maintained array in index.ts — spec-dir-derived registry (validation item 2) unimplemented.

**Impact.** An operator can burn a full signed-envelope plus PNR plus confirmation-phrase cycle on a runbook that cannot run. It fails closed, but the control surface is misleading.

**Remediation risk.** Executor changes are financial-gating changes and are never auto-merged.

**Done when.**

- CI asserts every executable:true runbook has a handler present in the repo AND in the built image
- Registry derived from the spec directory rather than hand-maintained

### G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override

| | |
|---|---|
| Severity | **P1** |
| State | CLOSED |
| Families | F100 PROGRAMME GOVERNANCE, F12 KOREGOVERNANCE, F20 SENTINEL |
| Brownfield mode | CREATE |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | HIGH |
| Closable by | HUMAN |

**Claim.** PnrShadowAttestationValidator previously read static configuration only; it did not measure a real rehearsal, and arming could proceed via ConfirmShadowAttestation=true. REMEDIATED 2025-12-03 (commit f65f0b4271): validator rewritten to require signed measured evidence; override path quorum-gated; fail-closed without genuine SHADOW_RUN_EVIDENCE. CLOSED 2026-12-12: the authoritative standalone PNR control plane now runs the measured-evidence validator and reports shadowAttestationValid=true from the signed rehearsal artifact.

**Evidence.**

- Recorded finding: master-sovereign-armed-gate-boundary
- KoreOps.PNR.Module (verified present 2026-09-05)
- docs/runbooks/tools/sentinel_arm_readiness.py — the read-only shadow-rehearsal model that does work
- f65f0b4271: tests/run_rb_master_sovereign_armed_shadow.py harness (shadow-mode corridor payments, writes suppressed, LICK-signed SHADOW_RUN_EVIDENCE with measured metrics + evidenceHash); PnrShadowAttestationValidator verifies signature/freshness/schema/metrics; ConfirmShadowAttestation override removed; BypassForDrillOnly requires Ed25519 QUORUM_REQUEST artifact (>= quorumSize distinct signers). 15 xunit + 5 pytest green.
- First genuine SHADOW_RUN_EVIDENCE minted 2026-12-03 — docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-MASTER-SOVEREIGN-ARMED-V1_20261203T112633Z.{json,md} (all steps PASS/SHADOW, LICK-signed, measured metrics 100/100/0/0/0). Residual hardening follow-up outside this closure: master_sovereign_arm_readiness.py / rb_master_sovereign_armable_001.py gate_shadow_evidence() still check existence only for FULL-STACK-V1, not signatures.
- 2026-12-12 live closure evidence: KoreOps.PNR.StandaloneHost rebuilt as korenetsacr.azurecr.io/koreops-pnr:20261212-956c0218f2@sha256:2798ae37d37186797c6d0fafe896c7195abcf3c235439d047350b36f2e63ff10 from commit 956c0218f26 and rolled out to deployment korenet/koreops-pnr (1/1 ready). The signed artifact docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-MASTER-SOVEREIGN-ARMED-V1_20261203T112633Z.json was independently verified offline against the production LICK key (evidenceHashValid=true, lickSignatureValid=true), provisioned to the persistent PNR volume at /app/state/pnr/evidence, and PNR_SHADOW_EVIDENCE_DIR is configured on the deployment. Credentialed GET https://pnr.korenet.cloud/api/v1/pnr/go-live/status returned HTTP 200 with state=Armed, killSwitchArmed=false, crmAnchored=true, crmAnchoredStatus=ARMED, oracleProofAttached=true, shadowAttestationValid=true and shadowAttestationFailures=[]. The static Completed posture was removed from deploy/k8s/koreops-pnr/deployment.yaml.

**Impact.** The key unmet safety gate before live-fire is unmeasured. Arming is revocable; the irreversible risk is downstream real payments once corridors open.

**Remediation risk.** Hand-writing a SHADOW_COMPLETE artifact is a forbidden fabricated proof. The artifact must come from a real side-effect-free rehearsal harness.

**Done when.**

- Rehearsal harness executes the corridor with writes suppressed and emits signed evidence
- Validator reads measured evidence, not configuration
- Override path removed or itself quorum-gated

### G-P2-001 — 15 families have no owning component directory (17 assessed; F28 and F57 gained owners since)

| | |
|---|---|
| Severity | **P2** |
| State | PARTIAL |
| Families | F16 KOREREPOSITORY, F17 KOREDEPOSITORY, F22 DQS, F28 KOREUP, F29 GETBACK, F30 KORE TAXI, F40 LEGACY-MONETARY TRANSITION, F43 BURN / RETIREMENT, F45 PRIVATE MARKETS, F49 ARBITRAGE, F53 LEDGER HYDRATION, F54 LEDGER MERGE, F57 UETR, F68 ASSET REGISTRY, F73 HSM, F75 ZERO TRUST, F97 LICENSING / AUTHORITY REGISTRY |
| Brownfield mode | REFACTOR |
| Wave | 3 |
| Blocked by | G-P0-009 |
| Tier cap while open | TIER 6 OMEGA |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Of the 17 families originally assessed, F28 KOREUP (services/koreup) and F57 UETR (services/uetr-event-reader) now have owning component directories, leaving 15 with componentCount=0. Every one of the 17 now carries a recorded ownership decision in gap_catalog.FAMILY_OWNERSHIP, surfaced through discovery.json (families.*.ownershipDecision) and the family register: 4 ASSIGN_OWNER (F17, F49, F68, F73 — de-facto implementing component named), 11 STAYS_EMBEDDED (capability intentionally distributed; hosts named), 2 OWNED (F28, F57). UETR (4,047 mentions), LICENSING (2,511), LEDGER HYDRATION (1,625) and ASSET REGISTRY (1,471) remain the largest un-owned capabilities; note services/uetr-event-reader is a delivery observer only and does NOT resolve the six-divergent-stores consolidation.

**Evidence.**

- Scripts/omega_gap_matrix/capability_probe.json (generated 2026-09-05, 21,729 source files scanned)
- Scripts/omega_gap_matrix/discovery.json — componentCount=0 for 15 families; ownershipDecision recorded for all 17
- Scripts/omega_gap_matrix/gap_catalog.py FAMILY_OWNERSHIP — curated per-family ownership matrix (decision, implementing components, rationale, evidence paths)
- services/koreup (F28 owner), services/uetr-event-reader (F57 nominal owner, observer only)

**Impact.** Un-owned capability cannot be versioned, tested, deployed or held to an SLA independently. This is why UETR handling is spread across six divergent stores.

**Remediation risk.** Extracting a component from embedded code can create the duplicate it was meant to remove.

**Done when.**

- Each of the 17 has either an owning component or a recorded decision that it stays embedded

### G-P2-004 — GodMode bypass counting still inflates completion in 70 orchestrators

| | |
|---|---|
| Severity | **P2** |
| State | PARTIAL |
| Families | F18 KOREORCHESTRATOR, F12 KOREGOVERNANCE |
| Brownfield mode | REPAIR |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 6 OMEGA |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** 70 of 71 orchestrator files still run catch(Exception) when(godMode) { completedPhases++; }, so an all-failed run can report all phases complete. One file has been split into bypassedPhases. A related defect that mapped every non-2xx to NOT_FOUND was fixed across all 71.

**Evidence.**

- Recorded finding: genesis-chain-truthfulness-audit

**Impact.** Completion signals are inflated wherever GodMode is engaged.

**Remediation risk.** Not mechanically uniform — each file needs its own shape check; do not bulk-transform.

**Done when.**

- Bypassed and completed phases reported separately in all 71 orchestrators

### G-P2-007 — Agent tool grants and hub visibility can widen without a corresponding gate change

| | |
|---|---|
| Severity | **P2** |
| State | PARTIAL |
| Families | F79 AI GOVERNANCE, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | EXTEND |
| Wave | 5 |
| Blocked by | G-P0-021 |
| Tier cap while open | TIER 7 OMEGA PRIME |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** The MCP hub exposes tools on demand to every fleet agent, with authority intended to remain bounded by each agent's own grant. Read tools are fleet-wide by mesh visibility; write tools are individually gated. The binding between an agent manifest's declared tools and what the hub will actually serve is declarative.

**Evidence.**

- config/fleet/quantum-sovereign-mesh-topology.option3.yaml (verified present 2026-09-05)
- AGENTS.md — MCP Hub Load On Demand section
- Recorded finding: mcp-hub-grant-vs-registry-drift

**Impact.** Drift between the declared grant and the served catalogue would widen agent authority silently, which AGENTS.md classifies as an always-gated change.

**Remediation risk.** Tightening the hub can break agents that rely on undeclared tools.

**Done when.**

- CI asserts the served catalogue per agent equals that agent's declared grant
- Any widening requires the governance gate

### G-P3-003 — Dead Helm values that contradict the template caused a P0 to be misdiagnosed

| | |
|---|---|
| Severity | **P3** |
| State | CLOSED |
| Families | F21 KRPT, F100 PROGRAMME GOVERNANCE, F89 DEVELOPER PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 14 OMEGA FINAL |
| Complexity | LOW |
| Closable by | ENGINEERING |

**Claim.** charts/sentinel-krpt-api/values.yaml declared a configMaps block mounting sentinel-config at /app/config/sentinel. No template in the entire Helm tree reads .Values.configMaps, so the block was inert — while the deployment template actually mounts at /config/sentinel and the chart sets SENTINEL_CONFIG_PATH=/config/sentinel. A reader checking values.yaml would conclude the mount path and the env var disagreed, which is exactly the incorrect diagnosis recorded against G-P0-020. The live korenet-namespace deployment was separately recorded as carrying SENTINEL_CONFIG_PATH=/app/config/sentinel — byte-identical to the dead block — so this block is the probable origin of the live drift, not merely of the misreading. Removed 2026-09-13 after confirming zero consumers repo-wide and that helm template output is byte-identical.

**Evidence.**

- Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/values.yaml — block removed
- Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/templates/deployment.yaml — mounts are hardcoded to /config/krpt and /config/sentinel and never consult .Values.configMaps
- Repo-wide search for .Values.configMaps across Infrastructure/helm returned zero matches

**Impact.** Inert configuration that contradicts real behaviour is worse than no configuration: it reads as authoritative. This single block is the most likely origin of a P0 whose stated root cause was false, and acting on that diagnosis would have consumed engineering time finding nothing wrong. Isolated to this one chart of the fourteen sentinel charts checked.

**Remediation risk.** None. The block had no consumer, so removal cannot change rendered output. Verified by searching every template and helper in the Helm tree before deleting.

**Done when.**

- No values key declares a mount path that the template does not honour
- helm template output for the chart is byte-identical before and after the removal

### G-P3-001 — Repository root holds thousands of one-off execution scripts and artifacts

| | |
|---|---|
| Severity | **P3** |
| State | OPEN |
| Families | F89 DEVELOPER PLATFORM, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | MIGRATE |
| Wave | 6 |
| Blocked by | G-P0-017 |
| Tier cap while open | TIER 13 OMEGA ULTRA PRIME INFINITY+++ |
| Complexity | MEDIUM |
| Closable by | HUMAN |

**Claim.** The repository root contains many hundreds of execute_*, generate_* and retrieve_* scripts plus PDF, JSON and TXT artifacts interleaved with first-party source. 1,272 top-level directories exist, most of which are dated artifact folders.

**Evidence.**

- Measured 2026-09-05: 1,272 top-level directories; discovery skipped dated artifact folders

**Impact.** Signal-to-noise makes review, search and onboarding materially harder, and makes it easy for a fabrication script to hide in plain sight.

**Remediation risk.** Artifacts are audit evidence; archive rather than delete.

**Done when.**

- Root contains only first-party source, configuration and documentation
