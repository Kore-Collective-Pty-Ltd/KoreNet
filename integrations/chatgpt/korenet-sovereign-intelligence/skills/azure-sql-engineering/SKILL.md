---
name: azure-sql-engineering
description: Diagnose Azure SQL connectivity, Entra database authentication, performance and read-only SQL/Fabric access.
---

# Azure SQL engineering

Use the Azure engineering baseline. Resolve the actual server, database, resource ID and network route; avoid collecting connection strings or customer data. Discover the existing sql MCP or Fabric data tools through the hub. The registered public SQL MCP URL is https://mcp-sql.korenet.cloud/mcp; declaration does not prove connectivity.

Inspect firewall/private endpoints/DNS/TLS, Entra administrator configuration, managed-identity mapping and database permissions through supported read interfaces. Separate a successful Entra token acquisition from permission to connect to a database. Record SQL error code and client connection ID without credentials.

For fleet data, preserve Azure SQL/Fabric as the system of record and Fabric.Data as the sanctioned accessor. Use parameterized, bounded, read-only SELECT and metadata/DMV queries via approved tools. Do not connect directly to the production database, run DDL/DML or create principals as a diagnostic shortcut. Never replace it with PostgreSQL.

Inspect query plans, waits, throttling, deadlocks, indexes, capacity, backup/restore readiness and retention through authorized metadata. Treat tuning, identity grants and failover as separate reviewed changes with rollback. For the documented fleet TLS incident, compare actual TDS/TLS behavior before proposing Encrypt=Strict; do not rewrite connection strings across the estate blindly.

Suggested request: Check SQL/Fabric reachability and Entra identity mapping, then produce a bounded diagnostic query and explain the evidence gaps.

## Evidence and execution
Discover authenticated tool names and schemas before calling. A packaged skill or MCP declaration is not a connected service or permission grant. Preserve tenant/resource scope, existing PNR/MQSGA/runbook gates and signed approval requirements; never infer execution, financial finality or deployment from health. Never print credentials, bearer tokens or secret values. Record source, timestamp, correlation, request ID and authenticated readback; reconcile uncertain operations before retrying.
