# 14 — KRPT GAPS

Trigger registry, policy engine and escalation state machine

**Generated:** 2026-12-05T09:29:20Z  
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
| G-P0-020 — KRPT trigger registry is empty in production — the repository config is correct, the live deployment drifted | **P0** | CLOSED | 1 | REPAIR | ENGINEERING |
| G-P3-003 — Dead Helm values that contradict the template caused a P0 to be misdiagnosed | **P3** | CLOSED | 0 | REPAIR | ENGINEERING |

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
