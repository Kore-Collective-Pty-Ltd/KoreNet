# Regulatory Reporting Intelligence ↔ Teams & Copilot Integration

Regulatory Reporting Intelligence surfaces reporting-completeness posture,
timeliness breaches, coverage gaps, and PROPOSE-ONLY runbooks to human operators
through Microsoft Teams and GitHub Copilot / M365 Copilot. **Nothing is filed,
submitted, or executed** by these surfaces — the service recommends; humans + the
gated runbook executor act.

## Teams

The service posts operational cards to the KoreNet compliance / reporting channel
via `msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Obligation ALERT | Adaptive Card: obligation, score, matched findings, and the `RB-REG-PROPOSE-FILING-001` confirmation phrase. |
| Obligation MONITOR | Card: obligation, score, completeness ratio, and the `RB-REG-COMPLETENESS-REVIEW-001` proposal. |
| Late-submission breach | Card: obligation, late ratio, filing count, and `RB-REG-LATE-SUBMISSION-001`. |
| Coverage / submission gap | Card: obligation, missing jurisdictions / declared gaps, and `RB-REG-COVERAGE-GAP-001`. |

Every card includes the `correlationId`, and ratios / reported totals as decimal
strings.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-REG-PROPOSE-FILING-001
```

The card never contains an "execute" (or "file") button — execution is out of
band via `runbooks_execute`, which additionally enforces the PNR preflight gate.
Nothing that files or submits a regulatory report is agent-liftable; a human
reporting officer confirms.

## Copilot / M365

The `mcp-regreporting-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `reg_getReport` | Live regulatory-reporting report from the upstream snapshot. |
| `reg_analyze` | Analyze a supplied reporting snapshot. |
| `reg_obligations` | Per-obligation completeness / timeliness assessment. |
| `reg_calendar` | Flattened filing calendar (due / filed / late / missing). |
| `reg_coverage` | Jurisdiction-coverage gap report. |
| `reg_propose` | PROPOSE-ONLY runbook proposals (files / submits nothing). |

Authorized operational-intelligence + compliance agents (Sovereign Cloud, Copilot
Prime, Bob The Builder, The Commander, The Oracle, MASS, Inspector Gadget, The
Scribe, KoreNet Fleet Intel, Autonomous Operator, Hachiko) may consume these
tools for regulatory-reporting SITREP and completeness decision-support. Any
agent adding these tools must declare them in its `.agent.md` in a separate PR
with reviewer sign-off.
