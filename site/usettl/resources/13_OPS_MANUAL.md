# the Member Bank — Node Desk Operations Manual

## Daily
- Desk health: `kubectl get pods -n korenet | grep <bankNodeId>-agent-node`
- Sovereign link: `POST /tools/nodedesk.sovereign_status`
- Open crossings: `nodedesk.crossings_list {"status":"OPEN"}`

## Incident path
1. Desk crash/restart churn → check logs for `forward failed`, upstream
   timeouts, Service Bus link detaches.
2. Stale crossing > 24h OPEN → crossing_status, then counterparty desk.
3. Link UNAVAILABLE → honest state; never fabricate upstream status.
4. Escalation: Teams ops channel via `nodedesk.teams_notify`; HardKore
   bridge for major incidents.

## Known SA-desk pattern
SA desks may restart on upstream reset (clean exit, auto-recovery).
Monitor restart counts; sustained churn = investigate upstream channel.

## Contacts
Operator desk: Kore Collective ops · Gateway: mcp-sovereign.korenet.cloud
