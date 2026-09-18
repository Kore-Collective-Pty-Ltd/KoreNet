# 14 — KRPT GAPS

Trigger registry, policy engine and escalation state machine

**Generated:** 2026-09-07T01:58:39Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## What exists

Four distinct trigger populations are registered in this repository:

| Population | Count | Location | Consumer |
|---|---|---|---|
| Sentinel escalation | 8 | `config/krpt/triggers.yaml` | `KrptTriggerAdapter` -> `EscalationStateMachine` |
| Genesis reconcile | 5 | ConfigMap `default/genesis-krpt-triggers` | Genesis reconcile path |
| OmniView v2 | 1 | `services/omniview/docs/KRPT-OmniView-Triggers-v2.json` | OmniView |
| Per-bank `krptTriggers` | 13 distinct across 39 files | `config/banks/*.yaml` | **none** |

The per-bank population is the one to be careful about. Five triggers appear in all 39 bank
files — `AMOUNT_EXCEEDS_TIER4`, `VELOCITY_BREACH`, `NEW_BENEFICIARY_HIGH_VALUE`,
`CROSS_BORDER_HIGH_VALUE`, `SANCTIONS_NEAR_MATCH` — and selective ones include `PEP_TRANSACTION`,
`CTR_THRESHOLD`, `SAR_TRIGGER`, `GDPR_DATA_TRANSFER` and `WWFT_TRIGGER`. These read as an AML and
sanctions control set. **They have no runtime consumer.** The only things that read them are a
documentation generator and an unrelated enhanced-due-diligence enum. They are declarative, and
must not be described as controls.

## What does not exist

The Omega-family trigger registries do not exist. Three tracked files match omega plus trigger,
and none is a registry: a service that accepts a free-text `TriggerType` and never validates it,
a prose document, and a UI component. Omega Ultra's three types and Omega Ultra Prime Infinity's
twelve operations are derivable from interfaces; OmegaFinal, Omega777 and Prime Omega are not
derivable without owner input, and inventing them would be fabrication.

## Schema blocker

`KrptTriggerAdapter.FindMatchingTrigger` matches on `when.event` and `when.source`, then feeds
`then.input.action` into `EscalationStateMachine.ProcessAction`, which accepts only `ENTER_TIER`,
`CLOSE_CASE`, `PREP_TIER5_REGULATORY_PACK` and — via the human-acknowledgement branch —
`MARK_READY_FOR_SUBMISSION`. An Omega action such as `RUN_VISIBILITY_SWEEP` would match a trigger
and then fail in the state machine. Registering Omega triggers requires either a
workflow-dispatch branch in the adapter or a separate registry with its own consumer. That is an
owner decision, not an engineering one.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-020 — KRPT trigger registry is empty in production — zero triggers active | **P0** | OPEN | 1 | REPAIR | ENGINEERING |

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
