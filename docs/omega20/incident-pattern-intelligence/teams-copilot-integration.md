# Teams & Copilot Integration — Incident Pattern Intelligence (IPI)

> IPI surfaces recurring-incident intelligence into Microsoft Teams as Adaptive
> Cards and into Copilot as read-only / propose-only tools. It reports and
> proposes; it never opens incidents, edits runbooks, tunes alerts or executes
> anything.

## 1. Teams Adaptive Cards

### 1.1 Report Summary Card

Built from the real `PatternReport` shape:

- **Generated:** `{generatedAt}` · CorrelationId `{correlationId}`
- **Incidents analyzed:** `{incidentCount}`
- **Clusters:** `{clusterCount}` · **Chronic:** `{chronicCount}` · **Failing:** `{failingCount}`
- **All clusters healthy:** `{allClustersHealthy}` (green ✓ / red ✗)

### 1.2 Cluster Card (per cluster)

- **Cluster:** `{clusterKey}` (service::category)
- **Occurrences:** `{occurrenceCount}` · Recurrence `{recurrenceRate}`
- **Mean MTTR:** `{meanMttrMinutes}` min · Driver score `{mttrDriverScore}`
- **Trend:** `{trend}` (IMPROVING / STABLE / WORSENING)
- **Runbook linked:** `{hasRunbook}` · **Status:** `{status}` (HEALTHY / WATCH / CHRONIC / FAILING)

### 1.3 Pattern + Proposal Card

For each detected pattern, show `target`, `patternType`, `severity`, `detail`,
and the mapped propose-only runbook with a copy-ready confirmation phrase:

| Pattern | Proposed runbook | Copy phrase |
|---|---|---|
| chronic_recurrence | RB-IPI-ADD-AUTOMATION-001 | `CONFIRM RUNBOOK EXECUTION: RB-IPI-ADD-AUTOMATION-001` |
| no_runbook | RB-IPI-ADD-RUNBOOK-001 | `CONFIRM RUNBOOK EXECUTION: RB-IPI-ADD-RUNBOOK-001` |
| alert_noise | RB-IPI-TUNE-ALERT-001 | `CONFIRM RUNBOOK EXECUTION: RB-IPI-TUNE-ALERT-001` |
| mttr_regression / single_point_failure | RB-IPI-ESCALATE-CHRONIC-001 | `CONFIRM RUNBOOK EXECUTION: RB-IPI-ESCALATE-CHRONIC-001` |

Cards are informational; the phrase is executed out of band via the gated runbook
executor (confirmation phrase + PNR preflight). Cards never execute a runbook.

## 2. Copilot Prompts

- "Which incident clusters are recurring the most this window?"
- "What's driving our MTTR — show the top driver-score clusters."
- "Which chronic clusters have no linked runbook?"
- "Show clusters with a worsening MTTR trend."
- "What remediation does IPI propose for our failing clusters?"

Copilot answers strictly from the latest signed `PatternReport`; it never
fabricates cluster or MTTR values.

## 3. MCP Tools (read-only / propose-only)

| Tool | Purpose | Posture |
|---|---|---|
| `ipi.getReport` | Latest signed PatternReport | READ |
| `ipi.analyze` | Analyze a supplied incident history | READ |
| `ipi.clusters` | Cluster-only view | READ |
| `ipi.patterns` | Pattern + proposal view | READ / PROPOSE |

None of these tools can open an incident, edit a runbook, tune an alert, or
execute remediation.

## 4. Authorized Agents

Consumption is restricted to operational-intelligence agents (e.g. Sovereign
Cloud, Copilot Prime, The Commander, KoreNet Fleet Intel, Inspector Gadget, The
Scribe, Autonomous Operator). Any other agent must add the IPI tools to its own
`.agent.md` in a separate PR with reviewer sign-off.

## 5. Correlation

Every card, prompt answer and MCP response carries the report `correlationId` so
Teams/Copilot output reconciles to the originating signed report and its audit row
in `incidentpattern.pattern_report`.