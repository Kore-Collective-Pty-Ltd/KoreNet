# Change Record — RB-UMBRELLA-REVISION-ADVANCE-001 (proposal, 2026-07-25)

**Status:** PROPOSAL FOR GOVERNANCE BOARD REVIEW — NOT ARMED, NOT EXECUTED.
Prepared by an automated agent for human ratification. The agent holds no keys,
did not arm, did not sign, and did not advance the pin. Execution remains gated
behind Board ratification + PNR preflight + RS256 approval envelope + the exact
confirmation phrase.

## Proposed pin advance

| Field | Value |
|---|---|
| Application | `korenet-akskoreneet` (owned by app-of-apps `korenet-umbrella-multicluster`) |
| ArgoCD namespace | `argocd` |
| Source path | `Infrastructure/helm/korenet-umbrella` |
| Current pin (rollback anchor) | `c2fdc85a64448c5942573acfba03e5d0b973d2f2` (2026-07-14) |
| Proposed targetRevision | `7564831e049540d46b7bb97d722af982d7402429` (origin/main HEAD @ 2026-07-25) |
| Commits advanced | 1,873 |
| Umbrella-path files changed | 154 (`+5,314 / −2,223`) |

## Motivation

The umbrella pin is ~31 days / 1,873 commits behind `main`. The immediate driver
is the watchdog health-probe fix (`charts/watchdog` — adds liveness/readiness
probes), which cannot be deployed in isolation because the ArgoCD app runs
`automated.selfHeal:true` over a single pinned revision.

## Blast radius (reviewed delta) — PAYMENT/SETTLEMENT-ADJACENT CHARTS INCLUDED

Advancing the pin converges the ENTIRE rendered tree. The delta includes changes
to money/settlement-adjacent charts. These MUST be reviewed line-by-line by the
Board before arming:

- `charts/escrow` (values, values-persistence, values-default-prod)
- `charts/treasury`
- `charts/atomicswap`
- `charts/flashloan`
- `charts/exchangeliquidity`
- `charts/activation`
- `charts/transaction-gate`
- `charts/posting`
- `charts/smartcontract`
- `charts/stripe-webhook-injector` (cronjob heavily changed — live payment webhooks)
- `charts/teams-approval-integration` (NEW chart: deployment + ingress + secret-provider)
- `charts/bitcoin-node`, `charts/bitcoin-service`

Non-payment notable: `charts/watchdog` (the motivating probe fix),
`charts/teams-integration`, `charts/sentinel`, `charts/security`, `charts/unify`,
plus ~40 regional `values-<region>.yaml` additions.

## Required gate sequence (all human/quorum — NOT agent-actionable)

*(mandatory: AGENTS.md gating — revision advancement is a governed deployment
change requiring human ratification + quorum; role: ratifying approvers;
resume automation: never.)*

1. Ratify the runbook: `GOVERNANCE_REVIEW → approved` by the KoreNet Sovereign
   Governance Board (`selfApprovalAllowed:false`).
2. Register `RB-UMBRELLA-REVISION-ADVANCE-001` as executable in the runbook
   executor (currently NOT in the registered set).
3. Run `argocd app diff korenet-akskoreneet --revision 7564831e049540d46b7bb97d722af982d7402429`
   and attach the confirmed live delta to this record.
4. PNR preflight: `state == Armed`, `killSwitchArmed == false`, reachable.
5. RS256 approval envelope from an enabled trusted authority.
6. Confirmation phrase: `CONFIRM RUNBOOK EXECUTION: RB-UMBRELLA-REVISION-ADVANCE-001`.

## Execution shape (from the runbook, once the gate opens)

Staged, health-gated, fail-closed: suspend `automated` sync → advance pin →
wave-1 (ingress + unify, gate on `ledger.korenet.cloud/health`) → wave-2
(korenet-api + SPCs, gate on `api.korenet.cloud/health`) → wave-3 (fleet
remainder) → restore `automated{prune,selfHeal}`. Any failed health gate →
rollback to `c2fdc85a…` and restore automation.

## Recommendation

Given the 1,873-commit / payment-inclusive blast radius, the Board should
consider whether to (a) advance the full pin after chart-by-chart review, or
(b) split the watchdog probe fix onto a smaller intermediate revision to reduce
the payment/settlement surface landing in a single wave.
