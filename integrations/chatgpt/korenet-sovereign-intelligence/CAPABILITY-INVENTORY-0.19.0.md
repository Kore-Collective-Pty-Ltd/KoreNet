# Capability inventory

| Area | Packaged workflow | Existing server/transport | Runtime verification |
|---|---|---|---|
| Execution | production-executor, sovereign-execution-engine | runbook MCP; gateway Bob mTLS readiness | Not authenticated in this session |
| GO LIVE | go-live-operations | golive MCP; existing executor handoff | Not authenticated in this session |
| Kubernetes | kubernetes-azure-engineering, kubernetes-sovereign-engineering | Resource-scoped tools must be discovered; no invented endpoint | Not verified |
| Azure | azure-sovereign-engineering, Azure Functions, Logic Apps | Resource-scoped ARM/engineering tools must be discovered | Not verified |
| Entra | entra-identity-engineering | Gateway OAuth; secretless server candidate | Federation/deployment pending |
| Azure SQL | azure-sql-engineering | Registered sql MCP through hub; Fabric.Data boundary | Not authenticated |
| Key Vault | key-vault-engineering | Approved Azure/Key Vault resource interfaces | Not authenticated |
| Tool hub | tool-hub-discovery | Gateway discovery/dispatch; new optional session palette | Local code tested; deployment/host refresh pending |
| Devin | devin-engineering | Registered devin MCP through hub | Not authenticated |
| Finality / ledger truth | Existing master/executor/enterprise workflows | Gateway finality and ledger reads | No live finality evidence obtained |

All existing 13 MCP declarations and App binding are preserved. SQL and Devin are referenced through the source-registered hub, not falsely declared authenticated direct connections. No separate Azure, Kubernetes or Key Vault MCP URL was verified. The new six workflows supplement the existing 21 skills. Auth migration and native hot swapping are pending live deployment and host acceptance; no new execution authority is granted.
