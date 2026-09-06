# 13 — SENTINEL GAPS

Security control plane, escalation and monitoring

**Generated:** 2026-09-06T15:52:15Z  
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
| G-P0-020 — KRPT trigger registry is empty in production — zero triggers active | **P0** | OPEN | 1 | REPAIR | ENGINEERING |
| G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override | **P1** | OPEN | 5 | CREATE | HUMAN |

## Detail

### G-P0-020 — KRPT trigger registry is empty in production — zero triggers active

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F21 KRPT, F20 SENTINEL, F98 RISK MANAGEMENT |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | LOW |
| Closable by | ENGINEERING |

**Claim.** The live status endpoint reports tiersConfigured:0, triggersConfigured:0. The krpt_triggers table exists with 0 rows and no sync path from any YAML registry. ConfigMaps are correct and present; the mount path and SENTINEL_CONFIG_PATH disagree, so both read paths are empty.

**Evidence.**

- Recorded finding: krpt-triggers-inventory-and-activation-defect (verified live 2026-09-05)
- config/krpt/triggers.yaml — 8 escalation triggers, flat format (verified present 2026-09-05)
- services/sentinel-krpt-api/src/Sentinel.Krpt.Api/Config/SentinelConfigLoader.cs — derives the KRPT path from the sentinel config path's parent
- Sentinel.Escalation.Module/Config/SentinelConfigLoader.cs — second copy of the same loader
- config/banks/*.yaml — 13 distinct krptTriggers across 39 files with no runtime consumer

**Impact.** The risk and escalation control plane is declaratively configured but has never fired. Per-bank AML/velocity/sanctions triggers are documentation, not controls.

**Remediation risk.** Registering Omega-family triggers would match and then fail in the state machine, which accepts only ENTER_TIER, CLOSE_CASE, PREP_TIER5_REGULATORY_PACK and MARK_READY_FOR_SUBMISSION.

**Done when.**

- triggersConfigured > 0 on the live status endpoint
- A synthetic event traverses trigger -> state machine -> audited outcome
- Per-bank krptTriggers either wired to a consumer or explicitly marked declarative

### G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F100 PROGRAMME GOVERNANCE, F12 KOREGOVERNANCE, F20 SENTINEL |
| Brownfield mode | CREATE |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | HIGH |
| Closable by | HUMAN |

**Claim.** PnrShadowAttestationValidator reads static configuration only; it does not measure a real rehearsal. Arming can proceed via ConfirmShadowAttestation=true, and history shows the override used every time. No SHADOW_RUN_EVIDENCE artifact exists for RB-MASTER-SOVEREIGN-ARMED-V1.

**Evidence.**

- Recorded finding: master-sovereign-armed-gate-boundary
- KoreOps.PNR.Module (verified present 2026-09-05)
- docs/runbooks/tools/sentinel_arm_readiness.py — the read-only shadow-rehearsal model that does work

**Impact.** The key unmet safety gate before live-fire is unmeasured. Arming is revocable; the irreversible risk is downstream real payments once corridors open.

**Remediation risk.** Hand-writing a SHADOW_COMPLETE artifact is a forbidden fabricated proof. The artifact must come from a real side-effect-free rehearsal harness.

**Done when.**

- Rehearsal harness executes the corridor with writes suppressed and emits signed evidence
- Validator reads measured evidence, not configuration
- Override path removed or itself quorum-gated
