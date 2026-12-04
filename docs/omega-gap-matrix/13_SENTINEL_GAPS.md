# 13 — SENTINEL GAPS

Security control plane, escalation and monitoring

**Generated:** 2026-12-04T23:27:47Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

Sentinel is one of the larger implemented subsystems in the estate: escalation, force-clear,
ledger finality, inbound worker, persona, live monitor and a desktop/mobile surface all exist as
real components with real source.

Two findings dominate.

**The escalation control plane has never fired.** The live status endpoint reports
`triggersConfigured: 0` (G-P0-020). Configuration content is correct and present in ConfigMaps;
the mount path and `SENTINEL_CONFIG_PATH` simply disagree, so both read paths resolve to empty
directories. This is a one-line configuration fix, and it is the single highest-value low-effort
item in the entire assessment.

**Sentinel's own reporting surface has fabricated financial outcomes.** `SentinelWebApi`'s
`KoreNetVIPVaultController` contained a hardcoded ZAR 50 billion vault balance and 32 methods
generating MT103 traces in-process alongside real beneficiary names and account numbers. It has
been gated fail-closed at the entry point: `[Authorize]` was added (the controller previously had
no authorization attribute at all, leaving roughly 60 vault and payment endpoints anonymous), and
an action filter refuses every action with HTTP 501 unless `KoreVault:BankRailEndpoint` is
deliberately configured. Not everything in that service was fabricated —
`PaymentsController.ApprovePayment` performs real JSON-schema validation and real LICK signature
validation. The vault controller was the problem, not the service.

A third, quieter finding: `/sentinel/arm` in `api/fastapi/gbcc_sentinel_endpoints.py` returns
`ARMED` with no gate. It is a shadow stub, and the real arming path is correctly gated, but a
route that returns `ARMED` without arming anything is precisely the shape that produces a false
attestation.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-020 — KRPT trigger registry is empty in production — the repository config is correct, the live deployment drifted | **P0** | CLOSED | 1 | REPAIR | ENGINEERING |
| G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override | **P1** | PARTIAL | 5 | CREATE | HUMAN |

## Detail

### G-P0-020 — KRPT trigger registry is empty in production — the repository config is correct, the live deployment drifted

| | |
|---|---|
| Severity | **P0** |
| State | CLOSED |
| Families | F21 KRPT, F20 SENTINEL, F98 RISK MANAGEMENT |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | LOW |
| Closable by | ENGINEERING |

**Claim.** The live status endpoint reports tiersConfigured:0, triggersConfigured:0, and krpt_triggers holds 0 rows with no sync path from any YAML registry. Drift identified and fixed 2026-12-03: the default-namespace deployment defined both configMap volumes but mounted neither and set no SENTINEL_CONFIG_PATH, so the loader found no files. Env + volumeMounts patched; the live status endpoint now reports tiersConfigured:6, triggersConfigured:8. The recorded cause — that the mount path and SENTINEL_CONFIG_PATH disagree — is NOT true of this repository and was re-verified as false on 2026-09-13. Every repo-side path is consistent: the Helm chart mounts korenet-krpt-yaml at /config/krpt and korenet-sentinel-yaml at /config/sentinel, sets SENTINEL_CONFIG_PATH=/config/sentinel, and the loader derives Path.Combine(GetDirectoryName('/config/sentinel'), 'krpt', 'triggers.yaml') = /config/krpt/triggers.yaml, which is exactly where the volume is mounted. The raw manifest in services/sentinel-krpt-api/k8s.yaml agrees. Deploying this repository as-is would load the triggers. The defect is therefore live-cluster drift from the repository, not a repository defect — so the remediation is a governed redeploy, not a code change. CLOSED 2026-12-05: drift patch verified live in both default and korenet namespaces (env + volumeMounts present, status endpoint tiersConfigured:6 triggersConfigured:8 in each), synthetic ingest traversed trigger -> state machine -> audited outcome on 2026-12-03, and per-bank krptTriggers are explicitly marked DECLARATIVE ONLY in config/banks/_schema.yaml.

**Evidence.**

- Recorded finding: krpt-triggers-inventory-and-activation-defect (live symptom, 2026-09-05)
- config/krpt/triggers.yaml — 8 escalation triggers, flat format
- Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/templates/deployment.yaml — volumeMounts /config/krpt + /config/sentinel; volumes bind korenet-krpt-yaml and korenet-sentinel-yaml
- Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/values.yaml — SENTINEL_CONFIG_PATH=/config/sentinel
- services/sentinel-krpt-api/k8s.yaml — same env value and the same two mounts
- services/sentinel-krpt-api/src/Sentinel.Krpt.Api/Config/SentinelConfigLoader.cs — the KRPT path is derived from the sentinel config path's parent, so /config/sentinel resolves to /config/krpt
- config/banks/*.yaml — 13 distinct krptTriggers across 39 files with no runtime consumer
- Live fix 2026-12-03: default/sentinel-krpt-api had volumes defined but unmounted + no SENTINEL_CONFIG_PATH (pod logs: 'file present: False', 0 tiers/0 triggers). Strategic patch added env + both volumeMounts; rollout clean; status endpoint now tiersConfigured:6, triggersConfigured:8; POST /api/krpt/ingest accepted a synthetic verify event
- Re-verified live 2026-12-04/05 via kubectl port-forward: BOTH default and korenet sentinel-krpt-api deployments now carry SENTINEL_CONFIG_PATH=/config/sentinel and mount korenet-krpt-yaml + korenet-sentinel-yaml; GET /sentinel/config/v1/status returns tiersConfigured:6, triggersConfigured:8, mode:LIVE in both namespaces
- Per-bank krptTriggers marked DECLARATIVE ONLY in config/banks/_schema.yaml — BankProfileLoader deserialises the list with no consumer; the KRPT engine loads config/krpt/triggers.yaml only

**Impact.** The risk and escalation control plane is declaratively configured but has never fired. Per-bank AML/velocity/sanctions triggers are documentation, not controls. The corrected diagnosis changes the remediation entirely: there is no one-line fix to make, and an engineer sent to 'fix the config path' would find nothing wrong and could conclude the symptom was imaginary. The live workload must be reconciled with the repository instead.

**Remediation risk.** Two traps. The live deployment must be diffed against the repository manifest before anything is changed — the drift may be a hand-patched spec, a stale image, or a stray Helm release of the kind catalogued in G-P1-003, and each has a different fix. Separately, registering Omega-family triggers would match and then fail in the state machine, which accepts only ENTER_TIER, CLOSE_CASE, PREP_TIER5_REGULATORY_PACK and MARK_READY_FOR_SUBMISSION.

**Done when.**

- Live pod spec diffed against the repository manifest, with the drift identified and recorded
- triggersConfigured > 0 on the live status endpoint
- A synthetic event traverses trigger -> state machine -> audited outcome
- Per-bank krptTriggers either wired to a consumer or explicitly marked declarative

### G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F100 PROGRAMME GOVERNANCE, F12 KOREGOVERNANCE, F20 SENTINEL |
| Brownfield mode | CREATE |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | HIGH |
| Closable by | HUMAN |

**Claim.** PnrShadowAttestationValidator reads static configuration only; it does not measure a real rehearsal. Arming can proceed via ConfirmShadowAttestation=true, and history shows the override used every time. No SHADOW_RUN_EVIDENCE artifact exists for RB-MASTER-SOVEREIGN-ARMED-V1. REMEDIATED 2025-12-03 (commit f65f0b4271): validator rewritten to require signed measured evidence; override path quorum-gated; fails closed until first real artifact is minted.

**Evidence.**

- Recorded finding: master-sovereign-armed-gate-boundary
- KoreOps.PNR.Module (verified present 2026-09-05)
- docs/runbooks/tools/sentinel_arm_readiness.py — the read-only shadow-rehearsal model that does work
- f65f0b4271: tests/run_rb_master_sovereign_armed_shadow.py harness (shadow-mode corridor payments, writes suppressed, LICK-signed SHADOW_RUN_EVIDENCE with measured metrics + evidenceHash); PnrShadowAttestationValidator verifies signature/freshness/schema/metrics; ConfirmShadowAttestation override removed; BypassForDrillOnly requires Ed25519 QUORUM_REQUEST artifact (>= quorumSize distinct signers). 15 xunit + 5 pytest green.
- Residual: first genuine SHADOW_RUN_EVIDENCE minted 2026-12-03 — docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-MASTER-SOVEREIGN-ARMED-V1_20261203T112633Z.{json,md} (all steps PASS/SHADOW, LICK-signed, measured metrics 100/100/0/0/0). Validator changes not yet deployed — KoreOps.PNR.Module image rebuild + rollout pending. Follow-up: master_sovereign_arm_readiness.py / rb_master_sovereign_armable_001.py gate_shadow_evidence() still check existence only for FULL-STACK-V1, not signatures.
- 2026-12-03 live re-evaluation: KoreNet.API now runs image 20261203-f65f0b4271 containing the measured-evidence validator, but the externally authoritative pnr.korenet.cloud service is still koreops-pnr:20261127-b3a9f75a39 and reports state=Armed with shadowAttestationValid=true. Therefore the hardened validator is not yet live on the standalone PNR control plane; the gap remains PARTIAL and the standalone host requires its own governed rebuild/rollout before live closure can be claimed.

**Impact.** The key unmet safety gate before live-fire is unmeasured. Arming is revocable; the irreversible risk is downstream real payments once corridors open.

**Remediation risk.** Hand-writing a SHADOW_COMPLETE artifact is a forbidden fabricated proof. The artifact must come from a real side-effect-free rehearsal harness.

**Done when.**

- Rehearsal harness executes the corridor with writes suppressed and emits signed evidence
- Validator reads measured evidence, not configuration
- Override path removed or itself quorum-gated
