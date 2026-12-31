# Agent Authority Tiers — Governance Policy

> **Status:** DRAFT — requires human governance-owner ratification (see
> `config/governance/agent-authority-tiers.yaml` → `ratifiedBy`).
> This document + its companion YAML **define** authority; they do not grant it
> at runtime. Enforcement stays in the runbook-executor (Tier 2, unchanged) and
> the low-risk autonomous path (Tier 1).

## Principle

Agents do **all** the preparation and may **autonomously action** low-risk,
reversible, non-financial operations. Every operation that moves money, changes
settlement/ledger state, arms GO-LIVE, touches the kill-switch or secrets, or
rolls out a production **payment** service is **human-gated** — the agent stages
the entire package so the human's only remaining act is approval. **No agent can
approve, lift, or self-supply a Tier-2 gate.**

This delivers "the human shouldn't have to prep all the work" without creating a
self-approval loophole over money movement.

## Tiers

| Tier | What | Autonomous? | Human approval |
|---|---|---|---|
| **0 — Read** | status, readiness, health, diagnostics, proposal-building | ✅ yes | none |
| **1 — Low-risk reversible** | restart non-payment crashloop pod; scale stray/duplicate deploy to 0; DLQ peek/replay on non-financial topics; health-gated rollout + auto-rollback of **non-payment** services | ✅ yes | none (fully audited, auto-revertible) |
| **2 — Human-gated** | money / settlement / ledger / vault / **arming** / kill-switch / secrets / production-payment rollout | ❌ never autonomous | **required** — `CONFIRM RUNBOOK EXECUTION: <runbookId>` (+ PNR preflight + kill-switch), arming via KORS.GoLive sovereign signer |

The Tier-1 allowlist is data in `config/governance/agent-authority-tiers.yaml`
and is the only set of actions an agent may take unattended beyond reads. Any
action not on the Tier-0/1 lists falls through to Tier 2 (fail-closed).

## Agent posture

| Agent | Max autonomous tier | Tier-2 posture |
|---|---|---|
| **Benjii Prime** | Tier 1 | propose-only (prepares full package; human approves) |
| **Autonomous Operator** | Tier 1 | propose-only |
| **Bryan Fury** | Tier 1 autonomous; ceiling Tier 2 | execute-via-runbook-executor — owner directive 2026-11-30 (CORR-2026-11-30-OWNER-INTERNAL-WRITES): tier-1 cap lifted for the owner's internal-write path; every Tier-2 action still requires the human confirmation phrase + PNR preflight + kill-switch |

> Governance correction 2026-11-30: no G13-derived READ_ONLY/BLOCK condition is
> a prerequisite for the owner's otherwise-permitted internal writes. The
> controlling model is 12 gates (G01-G12); all retained controls above are
> unchanged.

## Invariants (non-negotiable)

1. No agent may approve, lift, bypass, or self-supply a Tier-2 gate.
2. The runbook-executor confirmation-phrase + PNR preflight remain **unmodified**
   by this policy. Tier-1 runs through a separate low-risk path with its own
   allowlist; it never reaches Tier-2 domains.
3. Every autonomous (Tier 0/1) action is auditable: `correlationId` + LICK
   signature + publish to `korenet-infrastructure-errors` / audit.
4. GO-LIVE arming stays "arm, never launch", sovereign-signer only, behind
   attested shadow-mode rehearsal.

## How the golive tools map to tiers

- `golive.getGoLiveReadiness`, `golive.getDeploymentStatus`,
  `golive.getRolloutHealth` → **Tier 0** (read).
- `golive.proposeRolloutRunbook` → **Tier 0** (it only *builds* a proposal +
  returns the confirmation phrase). The rollout it proposes is **Tier 2** for
  production payment services (human-gated) and **Tier 1** for non-payment
  services (autonomous health-gated + auto-rollback), per the allowlist.

## Change control

This policy is ratified and amended only by a human governance owner via PR
review. Set `ratifiedBy` / `ratifiedAt` in the YAML on approval. Agents may
propose amendments (Tier 0) but never self-ratify.
