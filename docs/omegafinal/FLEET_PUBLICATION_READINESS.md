# Fleet Publication Readiness - 2026-10-12

**Redeployment status: BLOCKED. No full-fleet redeployment was performed.**

Requested scope: production fleet publication to Microsoft 365 Copilot, Microsoft
Foundry and Teams, availability/installation for everyone in the KoreNet tenant,
and all supported Teams scopes with existing approved capabilities. No new tool
grants, credentials or permission bypasses are authorized by these checks.

## Local Verification

| Check | Measured result |
| --- | --- |
| Canonical production registry | 53 agents |
| Source-version packages inspected | 53 distinct agent identities |
| Source-selected package version | `77777.7.8` |
| Local ZIP/action/plugin/OpenAPI binding checks | 53 passed; no reported binding issues |
| Recorded Foundry assistant mappings for production identities | 53 present |
| Agent-definition invariants | 67 definitions passed, including nonproduction support definitions |
| Installation/catalog verifier regression tests | 12 passed, offline mocks only |

Package checks covered matching registry/source/ZIP identity and version, ZIP
CRC integrity, referenced icons and declarative manifests, referenced plugin and
OpenAPI files, and function/runtime operation bindings. They are not vendor
schema certification, API credential validation, live plugin invocation, model
evaluation, Teams delivery or production deployment evidence.

The package identity/version and recorded Foundry coverage findings were
independently checked with both Python and PowerShell JSON/ZIP parsers.

Sources: [canonical registry](../../infra/agent-registry/agents.yaml),
[generated fleet registry](../../MSTeamsNotification.Module/fleet-registry.json),
[recorded Foundry mapping](../../MSTeamsNotification.Module/foundry-assistants.json),
the source manifests and selected production ZIPs under
`MSTeamsNotification.Module/TeamsAgentManifests`, and
[agent-definition validator](../../Scripts/validate_agent_manifests.py).

## Verification Repairs

[Enablement](../../Scripts/Enable-FleetAgentInTenant.ps1) no longer reports a
Graph BadRequest as successful installation. Personal install verification
requires a read-back of the exact catalog app ID and published version. Failed
read-back, stale versions and unrelated conflict responses remain failures.
Unsupported org-wide installation and incomplete personal installation now fail
explicitly instead of ending with a success-shaped summary.

[Catalog verification](../../Scripts/Verify-FleetAgentsPublished.ps1) now binds
every expected agent to the production registry, source manifest identity and
exact source version. Duplicate catalog identities, wrong tenant, wrong version,
unpublished definitions and non-organization distribution fail closed. Offline
snapshot results are labeled `SUPPLIED_SNAPSHOT_NOT_LIVE_PROOF`, and never claim
installation or Foundry verification.

[Regression tests](../../tests/test_fleet_agent_enablement.py) exercise these
paths with isolated mock responses. No test publishes or installs a tenant app.

## Live Evidence And Blockers

- Delegated Graph catalog authentication was attempted with read-only
  `AppCatalog.Read.All` in tenant `c44685be-fd01-4433-a3b6-c46d3e11b82c`.
  Both device authentication attempts expired. No authenticated catalog result
  or user/team installation proof was retrieved; expired codes must not be reused.
- Foundry IDs are recorded mappings, not proof that the assistants exist, run
  the intended model/version, carry the intended tools or pass evaluation.
- The Foundry skill prerequisite check stopped because azd was unavailable.
  No Foundry deployment workflow was executed in this verification.
- The inspected live publication runbooks were scoped to Bob or three named
  agents, not the full 53-agent fleet or all users/teams. They were not used as
  substitutes for a full-fleet operation.
- OMEGAFINAL and OMEGAPRIME were requested release postures. No separately
  reviewed artifact/version binding for those labels was established by this
  check. The measured source version is `77777.7.8`, not an invented new version.
- Existing direct publishers that create credentials, grant permissions or
  delete catalog entries were inspected but not executed.

## Release Requirements

1. Complete authorized tenant authentication and retrieve fresh catalog and
   installation evidence, including supported org-wide app-management posture.
2. Verify live Foundry identity, project/model/version/tool bindings and evaluation
   evidence against each production agent; preserve existing authority controls.
3. Select reviewed release artifacts by agent identity, version and hash. Refuse
   downgrades, stale duplicates, ambiguous catalog IDs and missing plugin bindings.
4. Use an approved registered operation covering the exact full-fleet targets,
   supported users/team scopes and recovery behavior, with exact operator
   confirmation, signed approval and passing PNR/kill-switch gates.
5. Read back publication and actual installation/version results. Verify Teams
   inbound/outbound correlation, VectorMesh memory/presence and plugin runtime
   calls separately; do not infer these from package contents.

**OMEGAFINAL: NOT VERIFIED. OMEGAPRIME: NOT VERIFIED. Production redeployed: NO.**