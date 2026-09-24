# KoreNet Sovereign Stack Validation Report

Generated (UTC): 2026-06-29T20:10:03.9013375Z
Profile: **omega777-quantum-godmode-eternal**
Sovereign Tags: **omega777, godmode, eternal, quantum, korenation, life=korenet**
Overall: **WARN**

| Status | Count |
|---|---:|
| PASS | 18 |
| WARN | 3 |
| FAIL | 0 |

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
| mcp | config-parse | PASS | Servers=30 HttpServers=19 |
| mcp | http-endpoint-reachability | WARN | Reachable=18 Unreachable=1 |
| teams | agent-manifests | PASS | Found=494 |
| agents | fleet-definitions | PASS | Agents=44 |
| kubernetes | cli-availability | PASS | kubectl available |
| kubernetes | context | PASS | Context=akskoreneet Namespaces=42 |
| kubernetes | workload-health | WARN | Pods=5668 NonRunning=7 CronJobs=84 |
| data-plane | fabric-redis-postgres-artifacts | PASS | Targets=5 Missing=0 |
| eventing | servicebus-eventhub-eventgrid-signalr-artifacts | PASS | Targets=4 Missing=0 |
