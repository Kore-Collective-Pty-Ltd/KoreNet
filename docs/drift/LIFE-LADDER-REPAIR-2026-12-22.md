# LIFE Ladder Repair — 2026-12-22

## Outcome: 12/12 OMEGA 7.7.7 gates PASS (evidence: deployments/sovereign_evidence/omega777-golive-gates-20261222T080843Z.json)

Fleet liveness: **56/56 agents agent-reported** (was 18/56). LIFE ladder all rungs GREEN.

## Root causes found and repaired

### 1. Missing bot credentials (38 personas)
The durable in-cluster emitter (`default/msteams-notification`) is the honest
designed mechanism: the multi-bot Teams host IS the runtime for the fleet
personas, emitting per-agent LICK-signed heartbeats only for personas it
genuinely hosts (registry membership + runtime registration + resolvable key).
But the `teams-bot-agents` cluster secret held only 18 of 56 bot passwords —
38 personas could never register. Repair: provisioned genuine client secrets
on the existing Entra app registrations (no fabricated identities; verified
each app exists in Entra first), merged into the cluster secret, rolled the
deployment. Emission jumped 17→53 eligible in one cycle.

### 2. Phantom omegafinal registry IDs (3 personas)
omegafinal-certification-authority/librarian/training-director registry botIds
(96817616/c3dbfbe7/c6e7beab...) do not exist in Entra at all — they could never
emit, and governance correctly fail-closed on them as unroutable. Operational
truth: the appIds the host authenticates as (b3b69f02/28e6001e/8e2d2b41,
verified live in Entra). Corrected at source in infra/agent-registry/agents.yaml,
regenerated FleetRegistry.cs + fleet-registry.json + manifests via
Scripts/generate_agent_registry.py, rebuilt and rolled both images.
Result: 56/56 agent-reported.

### 3. Roster-sweep regression in this branch
The branch carried the pre-restore roster-sweep copy of
FleetHeartbeatReporterService — the #9296 snapshot regression the owner corrected
in eca8d101c00 (main-wins restore, Dec 20). First rebuild flipped 53 agents to
roster-swept (caught immediately, rolled back). Ported the owner's emission
reporter verbatim; local dotnet build clean; rebuilt and rolled.

### 4. Measurement-chain defects (spurious REDs, all fixed)
- Windows os.environ uppercases keys: dict(os.environ) lookups for mixed-case
  Fleet__GovernanceProbeKey silently missed → probe key collapsed to the
  non-matching default → HTTP 403. Fixed case-insensitive resolution in
  life_ladder_probe.
- Stale 32-char machine-wide LICK_HMAC_KEY on the operator box → spurious
  401/0.00 liveness readings. Verifier now self-extracts the server-authoritative
  UNIVERSAL_LICK_HMAC_KEY from the cluster secret, env override as fallback.
- PNR bearer lived in pnr-ops-auth/SENTINEL_BEARER (ns korenet), not the stale
  korenet-secrets sentinel-bearer-token. Verifier self-extracts.

## Deployment-layer split-brain convergence (partial M02)
Both .NET API deployments (korenet-api, korenet-korenet-api) now run the
IDENTICAL digest-pinned build korenet-api@sha256:739f8481c57f... (G03 PASS).
imagePullPolicy normalized to IfNotPresent. Ingress fanout deduplication and
the fastapi/sovgw path families remain the open M02 design work.

## Durable properties
- Emission is in-cluster, survives sessions — no session-bound bridges.
- All credentials are genuine Entra/Key Vault secrets, never fabricated.
- Governance remains fail-closed; nothing was waived. LIFE_ALLOW_AMBER not used.
