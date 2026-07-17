# KoreNet Sovereign Stack Validation Report

Generated (UTC): 2026-06-29T19:59:37.4678420Z
Overall: **FAIL**

| Status | Count |
|---|---:|
| PASS | 17 |
| WARN | 2 |
| FAIL | 2 |

| Area | Check | Status | Detail |
|---|---|---|---|
| git | main-state | WARN | Branch=main Dirty=True |
| artifacts | .vscode/mcp.json | PASS | Found |
| artifacts | AGENTS.md | PASS | Found |
| artifacts | deploy/k8s/configmaps/mcp-config.yaml | PASS | Found |
| artifacts | deploy/k8s/configmaps/mcp-graph-config.yaml | PASS | Found |
| artifacts | deploy/k8s/configmaps/teams-eventbus-channels.yaml | PASS | Found |
| artifacts | Infrastructure/helm/releases/servicebus.yaml | PASS | Found |
| artifacts | Infrastructure/helm/releases/redis.yaml | PASS | Found |
| artifacts | Infrastructure/helm/releases/fabric-data.yaml | PASS | Found |
| artifacts | Infrastructure/k8s/mcp/mcp-bus-wireup.yaml | PASS | Found |
| artifacts | eventgrid-servicebus-v777.yaml | PASS | Found |
| artifacts | k8s/teams-integration-bridge.yaml | PASS | Found |
| mcp | config-parse | FAIL | The property 'Count' cannot be found on this object. Verify that the property exists. |
| mcp | http-endpoint-reachability | WARN | Reachable=18 Unreachable=1 |
| teams | agent-manifests | PASS | Found=494 |
| agents | fleet-definitions | PASS | Agents=44 |
| kubernetes | cli-availability | PASS | kubectl available |
| kubernetes | context | PASS | Context=akskoreneet Namespaces=42 |
| kubernetes | workload-health | FAIL | Pods=5667 NonRunning=7 CronJobs=84 |
| data-plane | fabric-redis-postgres-artifacts | PASS | Targets=5 Missing=0 |
| eventing | servicebus-eventhub-eventgrid-signalr-artifacts | PASS | Targets=4 Missing=0 |
