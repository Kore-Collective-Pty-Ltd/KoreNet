# KoreNet Top-100 Platform Enhancements — Implementation Blueprint

This directory contains implementation-ready blueprints for the **Top 100 highest-value
enhancements** to KoreNet's AI orchestrators, multi-agent platform, control plane,
governance pipelines, financial deal pipelines, approval/authority workflows,
compliance automation, and event-driven architecture.

## How to read this

1. **[`00-ranking.md`](00-ranking.md)** — all 100 enhancements ranked by strategic
   impact, governance, security, compliance, operational value, cost, and delivery
   acceleration, with the scoring rubric.
2. **[`01-reference-substrate.md`](01-reference-substrate.md)** — the shared KoreNet
   architectural substrate every enhancement plugs into (event envelope, LICK audit
   anchor, Postgres audit index, CI/CD governance gate, cross-cutting invariants).
   **Read this first** — individual blueprints reference it instead of repeating it.
3. **`NN-<name>.md`** — one file per enhancement, in ranked order, each following the
   full A–O + 4-phase (MVP / Production / Scale / Enterprise) template.
4. **[`SUMMARY.md`](SUMMARY.md)** — one-line value statement per enhancement (exec view).
5. **[`dependency-graph.md`](dependency-graph.md)** — Mermaid dependency graphs + validated build waves + critical path.
6. **[`traceability-matrix.md`](traceability-matrix.md)** — each enhancement → KoreNet services / agents / stores / error topics / Sovereign Intelligence MCP mapping.

## Per-enhancement template (A–O)

| Key | Section |
|---|---|
| A | Business Value |
| B | Technical Purpose |
| C | Architecture Design (control/data/governance/security/compliance/observability impact + C4/sequence) |
| D | Components |
| E | APIs |
| F | Event Contracts |
| G | Data Models |
| H | Security Controls |
| I | Governance Controls |
| J | Audit Controls |
| K | Implementation Steps (Phase 1–4, with Terraform/Bicep/Actions/K8s where relevant) |
| L | Test Strategy |
| M | Rollout Strategy |
| N | Risk Analysis |
| O | Safer Alternative |

## Doctrine alignment (non-negotiable)

Every blueprint conforms to KoreNet MACHINE LAW and repo doctrine:

- **Fail-closed** on money/settlement/arming paths; degrade-open **with alert** only on
  read-only observability paths.
- **State-change gate**: `CONFIRM RUNBOOK EXECUTION: <runbookId>` + PNR preflight
  (Armed && !killSwitch) for any create/modify/delete.
- **Error routing**: every caught error → structured JSON log → mapped Service Bus topic
  (`korenet-{payment,settlement,compliance,infrastructure,vault}-errors`). No silent failures.
- **Identity/signing**: Workload Identity, unified JWT (RS256), per-agent LICK-HMAC.
- **Secrets**: Azure Key Vault only. Never inline.
- **IaC**: Bicep parameterized with `@description`; OIDC-only GitHub Actions.
- **K8s**: non-root, read-only rootfs, resource limits, no privileged/hostNetwork.

## Build waves

| Wave | Tier | Contents | Rationale |
|---|---|---|---|
| Wave 0 | T0 | Ranks 1–10 | Foundational primitives the rest depend on |
| Wave 1 | T1 | Ranks 11–28 | High-value governance/security/compliance |
| Wave 2 | T2 | Ranks 29–80 | Strong operational + domain capabilities |
| Wave 3 | T3 | Ranks 81–100 | Later waves; #100 supervised-only |

## Status — COMPLETE

- [x] Ranking (`00-ranking.md`)
- [x] Reference substrate (`01-reference-substrate.md`)
- [x] Wave 0 — Ranks 1–10 (foundational)
- [x] Wave 1 — Ranks 11–28
- [x] Wave 2 — Ranks 29–80
- [x] Wave 3 — Ranks 81–100

All 100 enhancement blueprints delivered as files `02-*.md` … `101-*.md` (file `NN` = rank `NN-1`),
each with the full A–O template + 4 implementation phases (MVP / Production / Scale / Enterprise)
and KoreNet-grounded IaC/event/API/data/RBAC/policy detail.
