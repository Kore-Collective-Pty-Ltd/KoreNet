# KoreWorkflow.Fabric.Module

Durable workflow fabric for KoreNet CommandOS: Elsa Workflows 3.9 on SQL Server / Azure SQL, with a
governed action registry, approval and signing gates, idempotent starts, retries with durable
dead-letter, a hash-chained audit log and a transactional outbox to Azure Service Bus.
The operator console is `/workflow-fabric` in `services/command-dashboard`.

## Scope and safety

- Only non-financial actions are registered: `ops.service.probe`, `ops.notice.publish`,
  `governance.attestation.record`, plus the designer's `workflow.definition.publish`. The registry refuses any action with `HasFinancialEffect = true`
  at startup, so fund movement, settlement, ledger/vault state and bank instructions cannot be wired in.
- `ops.service.probe` only calls hosts in `Fabric:Probe:AllowedHosts` (exact host or `.suffix`).
- `ops.teams.channel.post` (one approval) posts to the webhook configured for the channel alias in `Fabric:Teams:Channels:<alias>`. Only https hosts ending in `.webhook.office.com`, `.logic.azure.com` or `.api.powerplatform.com` are accepted; 5xx/429 retry, other failures dead-letter.
- All state (runs, gates, decisions, attempts, dead letters, audit, outbox) lives in MSSQL schema `kwf`;
  Elsa's runtime and management tables live in the same database. Nothing is held in browser state.

## Run model

`kwf.governed-action` is one Elsa workflow: approval gate, then signing gate, then action execution.
A gate with quorum 0 passes straight through. Gates suspend on durable Elsa bookmarks and are resumed
only by `POST /gates/{id}/decision`, so they survive restarts (covered by
`Approval_gate_survives_restart_and_enforces_separation_of_duties`).

| Rule | Enforcement |
|---|---|
| Separation of duties | The initiator cannot approve or sign their own run (403). |
| Role + quorum | Each decision needs the gate's role; a gate closes when approvals reach quorum, one rejection rejects the run. |
| Signing | ECDSA P-256 over `kwf-sign-v1:{gateId}:{payloadDigest}`. The key must belong to the signer, be activated by a different `workflow.admin`, and not be revoked. |
| Idempotency | `Idempotency-Key` is required on `POST /runs`, scoped per tenant. Same key and same request returns the original run (`Idempotent-Replayed: true`); a different request returns 409. |
| Retries | Transient failures retry with exponential backoff up to `MaxAttempts`; permanent failures go straight to dead-letter. |
| Dead-letter | Persisted in `kwf.DeadLetters`; a `workflow.admin` can retry (re-runs the action) or discard (run becomes `Abandoned`). |
| Correlation | `X-Correlation-Id` is required on every mutating `/api` call and stamped on audit and outbox rows. |
| Tenancy | Every query filters on the caller's tenant; another tenant's gate returns 404. |

Role mapping (portal/Entra role to fabric role): `admin`/`superadmin` give all fabric roles;
`portal_admin`/`ops` give `workflow.operator`; `approver` and `signer` map to themselves. Unknown roles
grant nothing.

## Workflow designer

`/api/v1/workflow/designer` backs the `/workflow-designer` portal console
(`services/command-dashboard/consoles/workflow_designer.py`).

- `GET /templates` lists every registered, non-financial, composable action as a template, with a
  starting definition built from the action's own gate requirements.
- A definition is `{"steps":[gate..., action]}`: one or more `approval`/`signing` gates (`quorum` 1-5, roles
  always taken from the action descriptor), then exactly one registered action with optional parameter presets.
  Each gate kind the action requires must appear with at least its descriptor quorum, so a definition can add
  governance but never remove it. `POST /validate` returns errors, the normalised definition and its digest.
- `POST /definitions` and `POST /definitions/{id}/versions` (`workflow.operator`) save immutable `Draft`
  versions in `kwf.Definitions` / `kwf.DefinitionVersions` (migration `WorkflowDesigner`). New versions need
  `expectedLatestVersion` (409 on conflict). Drafts have no runtime effect; saves are audited.
- Publishing is only possible through a governed run of `workflow.definition.publish`
  (`definitionId`, `version`, `definitionDigest`; one approval by someone other than the initiator).
  The action re-validates the version against the live registry, checks the approved digest, marks it
  `Published` and supersedes the previous published version. `workflow.definition.publish` itself cannot be
  composed into a definition.
- Published definitions are a governed, versioned template library; governed runs still execute through
  `kwf.governed-action` with the registered action's own gates.

## Authentication

- **JWT** (`Fabric:Auth:Jwt:Authority`, audience `korenet-fleet`) for service callers.
- **LICK** for the portal proxy. Each request carries `X-Kore-LICK-Signature`, `-Timestamp`, `-Nonce` and
  `X-Kore-Actor` (base64url JSON of `sub`, `name`, `email`, `tenant`, `roles`). The signature is
  HMAC-SHA256 over `METHOD\npathAndQuery\ntimestamp\nnonce\nsha256(body)\nactor`. Nonces are stored in
  `kwf.Nonces`, so a replay is rejected on every replica. The key is the Key Vault secret
  `kwf-lick-hmac-key`, shared with the command dashboard.

## Configuration

| Setting | Source | Required |
|---|---|---|
| `ConnectionStrings__WorkflowFabric` | Key Vault `kwf-sql-connection` | yes; the process refuses to start without it |
| `Fabric__Auth__LickHmacKey` | Key Vault `kwf-lick-hmac-key` | for the portal console |
| `Fabric__Auth__Jwt__Authority` / `__Audience` | manifest | for service callers |
| `Fabric__Events__ServiceBusNamespace` | manifest (Workload Identity) | for event dispatch |
| `Fabric__Probe__AllowedHosts__N` | appsettings | defaults `.korenet.cloud`, `.svc.cluster.local` |
| `Fabric__Teams__Channels__<alias>` | Key Vault `kwf-teams-<alias>-webhook` (optional) | for `ops.teams.channel.post` |

`GET /readyz` reports each dependency as `ready`/`configured` or `activation-required: <setting>`.
While Service Bus is not configured, outbox rows stay in `kwf.Outbox` undispatched and are sent once it is.
Events go to `korenet-workflow-events`; failures and dead letters go to `korenet-errors`.

EF migrations for schema `kwf` run on startup. To add one:
`dotnet ef migrations add <Name> -p KoreWorkflow.Fabric.Module -o Data/Migrations`.

## Tests

```bash
dotnet test KoreWorkflow.Fabric.Module.Tests                      # unit tests only
KWF_TEST_SQL='Server=127.0.0.1,1433;User Id=sa;Password=...;TrustServerCertificate=True' \
  dotnet test KoreWorkflow.Fabric.Module.Tests                    # + MSSQL integration (throwaway kwf_it_* DB)
cd services/command-dashboard && python -m pytest -q test_workflow_fabric.py test_consoles_workflow_designer.py
```

CI: `.github/workflows/workflow-fabric-ci.yml` runs both against a SQL Server 2022 service container and
fails if the integration tests are skipped. Deployment: `pipelines/deploy-korewf-fabric.yml`.

## Operations

- **Stuck in AwaitingApproval / AwaitingSignature**: check `GET /gates`; the run waits for a human by design.
- **DeadLettered**: read `lastError` and attempts on the run, fix the cause, then retry or discard from the console.
- **Audit integrity**: `GET /audit/verify` recomputes the hash chain and returns the first broken sequence.
- **Undispatched events**: `summary.undispatchedEvents` above zero with Service Bus configured means dispatch is failing; see `LastError` in `kwf.Outbox`.
