# 08 — Operational Runbooks

Human-facing operating procedures for the V777 fabric. Every state-changing runbook is
gated (confirmation phrase + PNR preflight); read/verify runbooks are safe to run
anytime.

> Registered runbook IDs live in the runbook-executor registry
> (`runbooks_listRegistered`). The IDs below follow the `RB-V777-*` convention and must
> exist in that registry before execution.

## RB-V777-VERIFY-001 — Verify fabric integrity (read-only, ungated)

**When:** CI, pre-deploy, and on-call spot checks.
**Steps:**
1. `pwsh Scripts/v777/verify-fabric.ps1 -Mode Spec` — schema + no-silos + no-orphans.
2. `pwsh Scripts/v777/verify-fabric.ps1 -Mode Live` — live cluster/eventing read-only.
3. Confirm exit code 0; a non-zero code lists the failed invariant.

## RB-V777-BRIDGE-DEPLOY-001 — Deploy/upgrade the Teams↔Topic bridge (GATED)

**When:** channel/topic mapping changes.
**Preconditions:** verify RB-V777-VERIFY-001 green; PNR `Armed`, kill-switch off.
**Steps:**
1. `pwsh Scripts/v777/deploy-fabric.ps1 -Component bridge -WhatIf` — preview only.
2. Review diff. Obtain Tier-2 approval if the change touches payment/settlement channels.
3. Execute via runbook-executor with `CONFIRM RUNBOOK EXECUTION: RB-V777-BRIDGE-DEPLOY-001`.
4. `kubectl rollout status deploy/teams-integration-bridge` (verify).
5. Post confirmation to the Infrastructure & SRE channel.

## RB-V777-EVENTING-PROVISION-001 — Provision eventing redundancy tiers (GATED)

**When:** standing up secondary/tertiary/quaternary tiers in a new region/subscription.
**Steps:**
1. `az deployment group what-if -g korenetprod -f infra/v777/comms-fabric.bicep -p infra/v777/comms-fabric.bicepparam`.
2. Review the plan (Service Bus topics, Event Hub, Event Grid, Redis).
3. Execute the deployment via runbook-executor (gated).
4. Run RB-V777-VERIFY-001 `-Mode Live` to confirm topics/hubs exist and are reachable.

## RB-V777-AGENT-ONBOARD-001 — Onboard a new agent (partially gated)

1. Edit `infra/agent-registry/agents.yaml`; `python Scripts/generate_agent_registry.py`.
2. `python Scripts/issue_fleet_koreids.py` (idempotent identity issuance).
3. Publish manifests; run `verify-fabric.ps1 -Mode Spec`.
4. Any prod catalogue publish that touches Tier-2 authority requires approval.

## RB-V777-SELFHEAL-001 — Auto-heal a stateless comms component (autonomous, Tier-1)

The watchdog controller (`infra/mcp-watchdog`) restarts/redeploys unhealthy stateless
MCP servers and bridges automatically, logging each action to `korenet-infrastructure-errors`.
No confirmation is required for Tier-1 self-heal; escalation to a human occurs if
`autoHeal` fails twice within the window.

## RB-V777-INCIDENT-COMMS-001 — Communication outage response

1. Identify the failing tier from Grafana / App Insights (which transport is down).
2. Confirm traffic is degrading gracefully to the next tier (envelope `tier` field).
3. If dead-lettering, drain `korenet-infrastructure-errors` DLQ with a reason triage.
4. Engage HardKore Team if two tiers are simultaneously down.
5. Post SITREP to Infrastructure & SRE channel with correlationIds.

## On-call quick reference

| Symptom | First check | Runbook |
|---|---|---|
| Cards not reaching Teams | Graph subscription health | RB-V777-INCIDENT-COMMS-001 |
| Topic consumers idle | Service Bus DLQ depth | RB-V777-INCIDENT-COMMS-001 |
| New agent invisible | verify-fabric spec check | RB-V777-AGENT-ONBOARD-001 |
| Bridge crashloop | pod logs + rollout | RB-V777-BRIDGE-DEPLOY-001 |
