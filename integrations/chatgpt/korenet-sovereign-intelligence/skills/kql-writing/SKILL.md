---
name: kql-writing
description: Write and review Kusto Query Language for Azure Monitor, Log Analytics, Application Insights and Sentinel diagnostics.
---

# KQL writing
Identify the authorized workspace, exact table schema, timestamp and correlation columns before generating executable queries. These examples are templates for workspace-based Application Insights, not verified KoreNet telemetry.

```kusto
AppRequests
| where TimeGenerated > ago(1h)
| summarize Requests=count(), Failed=countif(Success == false),
    P95Ms=percentile(DurationMs, 95) by bin(TimeGenerated, 5m), AppRoleName
| order by TimeGenerated desc
```

```kusto
AppTraces
| where TimeGenerated > ago(1h)
| where isnotempty(OperationId)
| summarize TraceCount=count(), FirstSeen=min(TimeGenerated),
    LastSeen=max(TimeGenerated) by OperationId, AppRoleName
| order by LastSeen desc
| take 100
```

Use projected, redacted fields; avoid raw message bodies, keys, tokens, account numbers and customer identifiers. Push time and resource filters before joins, bound result size, use summarize for aggregate reports, compare ingestion and event timestamps only when both columns are verified. Explain query assumptions, cost and expected shape. Never claim a query was executed unless a scoped tool returned actual results. KQL is a read-oriented authoring skill; no arbitrary workspace execution is granted.
