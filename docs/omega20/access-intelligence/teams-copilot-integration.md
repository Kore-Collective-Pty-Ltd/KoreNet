# AEI ↔ Teams & Copilot Integration

Access & Entitlement Intelligence surfaces access posture, over-privilege /
dormancy / RBAC-drift / MFA findings, and PROPOSE-ONLY runbooks to human
operators through Microsoft Teams and GitHub Copilot / M365 Copilot. **Nothing
is revoked, disabled, enforced or edited** by these surfaces — AEI recommends;
humans + the gated runbook executor act.

## Teams

AEI posts operational cards to the KoreNet platform / security channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Over-privileged identity | Adaptive Card: identity, unused/granted permission count, unusedRatio, and the `RB-AEI-REVOKE-UNUSED-PERM-001` confirmation phrase. |
| Dormant identity | Card: identity, daysInactive, and the `RB-AEI-DISABLE-DORMANT-001` proposal. |
| Privileged identity without MFA | Card: identity, privileged flag, MFA state, and `RB-AEI-ENFORCE-MFA-001`. |
| RBAC drift | Card: identity, extraRoles beyond baseline, and `RB-AEI-RIGHTSIZE-ROLE-001`. |
| Report summary | Card: identityCount, failingCount, allIdentitiesHealthy, proposalCount. |

Every card includes the `correlationId` and renders the unusedRatio as a decimal
string. Card fields map directly to the real `AccessReport` / `IdentityRisk`
shape (`status`, `riskScore`, `unusedRatio`, `overPrivileged`, `dormant`,
`daysInactive`, `mfaGap`, `extraRoles`, `missingRoles`).

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-AEI-REVOKE-UNUSED-PERM-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Access
changes that touch privileged or payment-path identities remain gated; nothing
is agent-liftable.

## Copilot / M365

The `mcp-access-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `aei_getReport` | Live access report pulled from the IAM snapshot. |
| `aei_analyze` | Analyze a supplied access snapshot (identities). |
| `aei_identities` | Per-identity risk scoring (over-privilege, dormancy, MFA gap, RBAC drift). |
| `aei_drift` | RBAC drift per identity (extra / missing roles vs baseline). |

Authorized operational-intelligence + security agents (Sovereign Cloud, Copilot
Prime, Sentinel, The Commander, The Oracle, MASS, Inspector Gadget, The Scribe,
KoreNet Fleet Intel, Autonomous Operator, Hachiko) may consume these tools for
access SITREP and least-privilege decision-support. Any agent adding these tools
must declare them in its `.agent.md` in a separate PR with reviewer sign-off.

### Sample prompts

- "Which identities are over-privileged right now, and by what unused ratio?"
- "List dormant identities inactive ≥ 90 days and their disable proposals."
- "Which privileged identities are missing MFA?"
- "Show RBAC drift — roles beyond baseline — for service principals."
- "Give me the access SITREP: failing identities and proposed remediations."
