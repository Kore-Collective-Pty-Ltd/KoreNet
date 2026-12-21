# KoreNet Agent Registry

Single source of truth for the sovereign agent fleet.

## Counts

| Class | Count | Description |
|-------|-------|-------------|
| **Production fleet** | 43 | Full Teams/Agents 365 packages; drives `FleetRegistry.cs` |
| **Stub manifests** | 0 | Promoted 2026-05-24 |
| **GitHub Copilot** | 43 | `.github/agents/*.agent.md` |

## Stub folders (historical)

The former stub folders (`anna`, `bunny`, `hummingbird`, `korehq`, `krypto`, `livinci`, `sniff-sniff`) were promoted to production on 2026-05-24 with Entra app registrations under **bryan@korenet.cloud**. Bot secrets are in Key Vault `koreconfigsa` as `bot-secret-<slug>`.

## Placeholder bot registrations

Completed 2026-05-24: `sovereign-cloud` and `korenet-fleet` received dedicated Entra apps. Re-run `Build-AgentManifests.ps1` after any `agents.yaml` botId change.

## Regenerate FleetRegistry.cs

```bash
python Scripts/generate_agent_registry.py
```

Also invoked by `MSTeamsNotification.Module/Build-AgentManifests.ps1` when building manifests.

## Phase 1 - SAIB provisioning (parallel)

Provision LICK + JWT + mTLS identity bundles for the full production fleet (20 parallel workers):

```powershell
.\Scripts\Start-FleetSaibParallel.ps1 -Workers 20
```

Or Python only:

```bash
python Scripts/provision_fleet_saib_parallel.py --workers 20
```

Bundles land in `infra/agent-identity/bundles/{slug}/` (secrets gitignored). Status: `infra/agent-identity/provision-report.json`.

Optional Key Vault push (requires `az login`):

```bash
python Scripts/push_fleet_saib_keyvault.py --workers 20 --vault-name koreconfigsa
```

Key Vault secret names per agent: `fleet-{slug}-lick-hmac-key`, `fleet-{slug}-jwt-superadmin`, `fleet-{slug}-mtls-cert`, `fleet-{slug}-mtls-key`.

## Helm (teams-integration)

`botAgents.fleetSaib.enabled` mounts CSI secrets at `/etc/korenet/fleet-agents`. Regenerate full agent list:

```bash
python Scripts/generate_teams_botagents_from_registry.py
```

Merge `values-botagents-fleet.generated.yaml` into umbrella deploy or `-f` the fragment on upgrade.

## Files

- `agents.yaml` - canonical registry (edit this, not `FleetRegistry.cs`)
- `../mcp-watchdog/agent-mcp-integration.json` - MCP profile bindings (no direct Postgres credentials)

## Phases 2-6 parallel rollout

| Phase | Script | Purpose |
|-------|--------|---------|
| 2 | `Scripts/provision_agent_identity.ps1` | LICK + JWT + mTLS per agent |
| 2 | `Scripts/issue_agent_mtls_cert.ps1` | Parameterized mTLS issuance |
| 4 | `infra/mcp-watchdog/start-mcp-servers.ps1` | Local MCP fleet ports 9091-9112 |
| 4 | `k8s/new-services/inject-mcp-sidecar.ps1` | MCP bundle env on K8s deployments |
| 5 | `Scripts/Register-AzureBotFleetChannels.ps1` | Azure Bot + Teams channel |
| 5 | `Scripts/Deploy-TeamsFleetToTenant.ps1` | Graph Agents 365 catalog publish |
| 6 | `Scripts/Run-FleetTrainingQuorum.ps1` | Training attestation + quorum |
| All | `Scripts/Assess-FleetReadiness.ps1` | Fleet readiness assessment |