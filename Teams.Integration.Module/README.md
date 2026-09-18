# Durable Teams Approvals

Approval requests, decisions, cases, Teams thread references and audit records
are persisted in PostgreSQL. Card nonce claims also use PostgreSQL; there is no
production in-memory fallback. This implements decision persistence, not financial
execution authority or automatic R1 activation.

## Configuration And Migration

Use the service's tenant-scoped Fabric database and authorized database identity.
Configure `ConnectionStrings:FabricDb` (environment form
`ConnectionStrings__FabricDb`), `FABRIC_DB_CONNECTION_STRING`, or the existing
`AZURE_POSTGRESQL_CONNECTION_STRING` fallback through the approved secret
projection. Never commit connection strings. Production requires TLS and the
existing least-privilege credential or workload-identity setup.
Set `Teams:ApprovalPersistence:ExpectedDatabase` explicitly. Configuration rejects
a different database name or a connection without `SSL Mode=VerifyFull`.
The read-only production schema probe identified `korenet_fabric` as the database
containing the base Teams tables; matching the application's protected connection
and approved host remains a deployment prerequisite.

Apply the schema in order through the governed database migration path:

1. [Existing Teams schema](../Fabric.Data/Migrations/20260115_AddTeamsIntegrationSchema.sql).
2. [Approval durability migration](../Fabric.Data/Migrations/20260914_TeamsApprovalDurability.sql).

The application never runs migrations or creates tables at startup. The migration
adds request/actor/group uniqueness guards, a card nonce table and a notification
outbox. Existing duplicates cause migration failure; they are not silently removed.
Lock acquisition is bounded to five seconds and each statement to 120 seconds;
a timeout aborts the transaction without a partial schema commit.
Review conflicting records before migration. No production database was changed
as part of this implementation.

For notifications configure:

- `Teams:ApprovalNotifications:ServiceBusNamespace` or `SERVICE_BUS_NAMESPACE_FQDN`.
- `Teams:ApprovalNotifications:WebhookUrl` or `TEAMS_WEBHOOK_URL`, an approved HTTPS
  Teams webhook from protected configuration.
- `Teams:CardSecurity:HmacSecret` via protected configuration. Missing signing
  configuration now fails closed; no default signing key is used.

The outbox uses `DefaultAzureCredential` to send normal events to
`korenet-infrastructure-events` and failed audit events to
`korenet-infrastructure-errors`. Its database identity needs access to the existing
Teams tables and outbox/nonce tables; its managed identity needs topic send access.
No new identity grants are applied by this code.

`/health/ready` checks actual schema access and fails if undelivered outbox records
are older than five minutes. `/health/live` remains independent of database health.
Missing database configuration, missing tables and database failures never return
an empty in-memory approval store as a substitute.

## Transaction Semantics

- Request creation retries use the existing case/action/correlation hash and return
  the same persisted approval ID. A different requester on that key is rejected.
- Each decision locks the approval row in PostgreSQL. Vote insertion, aggregate
  status, audit record and notification intent commit together.
- Identical actor/decision/group/reason retries return the original decision ID.
  Conflicting retries, duplicate groups, invalid decisions and requester self-votes
  are refused. Actor UUIDs are normalized; actor uniqueness is case-insensitive.
- Rejection is terminal. Cancellation and expiry cannot rewrite another terminal
  outcome. Expiry before its deadline is refused; overdue pending approvals are
  represented as expired and persisted as expired on the next decision/expiry operation.
- Cases and thread updates survive new service instances. Creation retries with the
  same correlation and different financial or identity fields are rejected. Legacy
  case rows with no update time expose their creation time as `UpdatedAt`; missing
  correlation remains `Guid.Empty` in the legacy DTO, not a newly invented identifier.
- Card nonce claims are atomic inserts under a database primary key. Only hashes
  are stored. Approval tokens bind the stored case, approval ID, correlation ID
  and action hash before consumption. Approval nonce keys include the authenticated
  actor ID: distinct approvers can use the same card, but each actor's replay is
  rejected across replicas and restarts. Other token purposes remain globally
  single-use. Database failure rejects verification. Cleanup removes only expired
  nonce records.

## Approval Card Contract

The factory and proactive publisher retain the persisted approval correlation ID.
Approval cards use Adaptive Card 1.5 `Action.Execute` with `approve` and `reject`
verbs. The webhook reads `value.action.data`, verifies the verb matches the data,
and returns the Teams adaptive-card invoke response envelope.

Decisions require an authenticated principal with a valid object-ID claim. Actor
identity and groups come from that principal, not the activity's `from` object or
card fields. The direct actions API also rejects a mismatched submitted actor.
Anonymous invokes fail closed, including when their body claims an approver's ID.
Both bot implementations now route approval invokes through
[TeamsApprovalInvokeHandler](../MSTeamsNotification.Module/Services/TeamsApprovalInvokeHandler.cs).
It requires Bot Framework authentication and matching activity tenant, obtains a
delegated user token from `UserTokenClient`, and forwards only to the configured
HTTPS bridge endpoint with redirects disabled. Missing user tokens return a
sign-in response. The receiving Entra policy verifies issuer, audience, RS256
signature, lifetime, tenant, object ID and delegated scope. App-only tokens are
rejected; no human identity is synthesized from activity data.

Production must provision and configure these settings through the reviewed
identity and deployment path; code changes do not create Entra grants:

- Both hosts: `Teams:ApprovalBridge:TenantId`.
- Integration service: `Teams:ApprovalBridge:Audience` and `Teams:ApprovalBridge:Scope`.
- Bot: `Teams:ApprovalBridge:OAuthConnectionName` and `Teams:ApprovalBridge:Endpoint`.
- The endpoint path must be `/api/teams/approval-bridge/invoke`; its route must
  reach this service, not the existing dashboard or separate approvals host.
- The OAuth connection must obtain a v2 delegated token for this API and scope,
  not a Graph or app-only token. The approver's configured group claims must be
  available; missing groups fail RBAC rather than being inferred.

Old approval tokens lack the signed approval ID/action hash and must be reissued.
Nonce consumption and the decision transaction are separate commits. If failure
occurs between them, inspect persisted decision status before reissuing a card;
do not remove nonce records to retry. An identical direct service-level decision
is idempotent, but an already-used card token is rejected at the HTTP boundary.
Generic action hashes retain the case/action/correlation contract. R1 activation
reviews additionally bind the executor-compatible canonical SHA-256 of the exact
parameter object. The schema requires explicit `execute` and `bootstrapMissing`,
the immutable executor image, deployment UID/resource version, protected binding
hash, credential-projection hash and non-payment execution intent. Duplicate or
unknown fields fail validation. This implementation accepts ASCII parameter strings;
it rejects unsupported text rather than silently changing canonical bytes.
Optional `preparedBindingJson` is checked against its checksum and included in the
parameter hash, but never stored in review context or rendered on the card.

`POST /api/teams/r1-approvals` accepts case ID, correlation ID and parameters under
the delegated policy and reviewer RBAC. It persists a redacted review and does not
send a card. Explicit `/{approvalId}/publish` publishes the pending review;
reconcile uncertain delivery before retrying. `/{approvalId}/handoff` accepts the
exact parameter object and requires an unexpired, fully approved matching review.
It returns the parameter hash and required confirmation phrase, never a signature
or execution. A changed image, version, hash or dry-run/live mode requires a new
correlation and review. Recording a decision never executes a runbook.

## Delivery And Limits

The worker claims outbox rows with `FOR UPDATE SKIP LOCKED`, allowing multiple
replicas. EventBus and Teams completion flags are persisted independently: a
Teams failure does not require resending a successfully acknowledged bus event.
Failures retain the row, sanitized error type, attempt count and bounded backoff.
Both destinations receive event and correlation identifiers, not account data,
card tokens or signatures. No approval click or notification invokes a runbook.

Delivery is **at least once**, not exactly once: process loss after a remote
acknowledgement and before database commit can resend a message. Service Bus uses
the event ID as MessageId; downstream consumers must deduplicate. Teams duplicates
remain possible and carry that same event ID. Repeated failures remain durable and
make readiness unhealthy rather than being deleted. Database-wide outages can
prevent durable error recording; worker logs report that condition without
connection strings or credentials.

This outbox covers durable audit notifications, not an interactive Teams signing
card. Posting a case root message and saving its remote message ID are not one
distributed transaction; an uncertain root-message result needs reconciliation,
not blind reposting. Deploying and provisioning the R1-specific authenticated
approve/reject path and executing a governed rollout remain production work.
Exact activation-parameter review binding is implemented locally. Existing historical in-memory
records cannot be reconstructed by the new database code.

## Verification

[ApprovalPersistenceTests](../KoreNet.Teams.Tests/Services/ApprovalPersistenceTests.cs)
run against a disposable local PostgreSQL database named `teams_approval_test`.
Set `TEAMS_APPROVAL_TEST_CONNECTION` only to that loopback test database; tests
reject non-loopback hosts or other database names. Without this setting, database
tests are explicitly skipped, never represented as passing durability checks.

```powershell
dotnet test KoreNet.Teams.Tests/KoreNet.Teams.Tests.csproj
```

The [dedicated CI job](../.github/workflows/teams-approval-persistence-ci.yml) supplies
isolated PostgreSQL, runs all Teams tests and uploads results. It does not deploy.
Coverage includes independent service-instance reads, concurrent same/different
group votes, identical/conflicting callbacks, expiration, audit/outbox rollback,
partial notification failure/recovery, case creation/thread persistence, nonce
races/restart replay, and missing-database readiness.

## Production Release Blockers

### Verified on 2026-09-15

Read-only checks of the live tenant, cluster, registry and database server:

- **Rollback digests confirmed from running pods**, not just tags:
  `teams-integration` serves
  `sha256:e00b937bd19fda0dad6bffbf6532662cb37d90efa3ea4076528f1cbfbaa93db3`;
  `korenet-korenet-msteams` serves
  `sha256:0cab90b7cab4eea4e991bbfb1f320753cf836bf8ca1eed3a1bd645766fd3adf8`.
  Both match the current `7.7.7` and `90009.0.0` tags in `korenetsacr`.
- **Database target matches.** `korenet-secrets/ConnectionStrings__FabricDb`
  resolves to host `korenetprog.postgres.database.azure.com`, database
  `korenet_fabric`. Only host, database and TLS mode were read; no credential
  value was retrieved or recorded.
- **Backup capability exists but is not restore-verified.** `korenetprog`
  (PostgreSQL 18, Ready) has 7-day retention with `earliestRestoreDate`
  `2026-09-08T19:44:44Z`; geo-redundant backup is Disabled. This proves
  point-in-time restore is *available*, which is not the `restoreVerified: true`
  attestation the adapter requires.
- **No approval-bridge API registration exists.** Of 121 tenant applications, the
  fleet bots expose `api://teams-bot.korenet.cloud/{appId}` with `access_as_user`,
  and unrelated APIs expose `api://korenet-api` and `api://korenet-production`.
  Nothing serves the integration service's audience and delegated scope.

### Verified on 2026-09-16

The delegated approval identity now exists in the tenant:

- The bot's app registration `ec240c51-f030-4c33-8691-55d7a9dffb0b`
  ("KoreNet Teams Integration", behind bot `korenet-teams-bot`) exposed no API at
  all. It now exposes `api://teams-bot.korenet.cloud/ec240c51-f030-4c33-8691-55d7a9dffb0b`
  with delegated scope `ApprovalDecision.Execute` (admin consent), pre-authorized
  to itself so no tenant-wide consent grant is required.
  `requestedAccessTokenVersion` is `2`. The other fleet bot apps leave it `null`,
  which issues v1 tokens whose issuer is `sts.windows.net`, while
  `TeamsApprovalAuthentication` pins the `/v2.0` issuer; left at the fleet default
  every token would have failed validation.
- Bot Service OAuth connection `TeamsApprovalBridge` on `korenet-teams-bot`
  (provider `Aadv2`) carries that scope and tenant. The app's five pre-existing
  secrets, `requiredResourceAccess`, redirect URIs and `signInAudience` were
  re-read afterwards and are unchanged.
- `token.botframework.com` was missing from all 55 Teams manifests, so the
  OAuthCard sign-in popup could not complete. It is now in the stamper that owns
  `validDomains`.

Two independent faults still stop an approver from clicking Approve:

- **Card delivery identity.** `default/teams-integration` resolves
  `Teams__Graph__ClientId` from `korenet-secrets/MicrosoftGraph__ClientId`, which
  is `806affba...`, the **KoreNet Email Service** application. Cards are posted
  app-only through Microsoft Graph as channel messages, so they arrive from a
  non-bot identity and `Action.Execute` has no bot to dispatch to. The chart wires
  this key from `teams-secrets/client-id`, which in both `default` and `korenet`
  holds `ec240c51...`, the bot's own app. The live `default` deployment has
  drifted off that Secret; `korenet/korenet-akskoreneet-teams-teams-integration`
  still uses it.
- **Routing.** `teams.korenet.cloud` is won by the older
  `default/korenet-comms-teams` ingress, which targets the selectorless
  `teams-integration-bridge` whose hand-pinned endpoints are `10.224.20.148` (a
  `benjii-dashboard` pod) and `10.224.7.112` (no pod). The
  `default/teams-integration` pod, `10.224.22.112`, is not in that backend, and no
  ingress anywhere targets that Service. `Teams:ApprovalBridge:Endpoint` therefore
  stays unset, so the handler fails closed with 503 rather than posting approval
  decisions to the dashboard.

### Open blockers, with the reason each is not self-resolvable

1. **TLS policy mismatch.** The existing projection uses `SSL Mode=Require`, which
   does not verify the server certificate. `TeamsApprovalDatabaseTarget` requires
   `VerifyFull`, so the service would fail closed at startup on that key. Do not
   downgrade the check; supply the service a dedicated key using `VerifyFull`.
   The shared key is consumed by other workloads and should not be mutated blindly.
2. **Credential quality.** That connection uses the `bryanadmin` server admin
   account, whose password is committed in-repo and still unrotated (issue #7198).
   It is over-privileged for this service and must not be copied into a new
   `teams-review-release-database` Secret. Provision a least-privilege role instead.
3. **Restore verification not performed.** A point-in-time restore would duplicate
   production financial data onto a new server while that admin credential remains
   exposed. That is an owner decision, so it was not performed autonomously.
4. **OAuth resources exist, but nothing can use them yet.** The delegated scope
   and Bot OAuth connection were provisioned on 2026-09-15 and are recorded above.
   They are exercised only when Teams dispatches an `Action.Execute` invoke to the
   bot, which cannot happen while the card is posted by a non-bot identity. See
   blocker 7.
5. **No published candidate images, and no route to one that does not also deploy.**
   The source is on `main` at `d4eefbee730cdb08dc5c4edcd2068c3fb086b958`, so a
   reviewed `sourceSha` exists, but nothing built from it has been published to
   `korenetsacr`: as of 2026-09-16 `korenet/teams-integration` still carries only
   `7.7.7` and `77.7.7`.

   An earlier revision of this section described the `korenet-ns-teams-integration`
   matrix entry in [ci.yml](../.github/workflows/ci.yml) as an available governed
   build path. It is not. That entry sits in `build-push-images`, which is gated
   `if: github.event_name == 'push'`, while `ci.yml` declares no `push` trigger. Its
   `on:` block is `pull_request` plus `workflow_dispatch`; `pull_request` was restored
   on 2026-09-17 after the org-level Actions billing block, but `push` was
   deliberately left out because `deploy` would then run on every merge. The job
   therefore cannot run, and merging to `main` produces no image. Do not try to force
   it: `deploy` is `push || workflow_dispatch` whereas
   `build-push-images` is `push`-only, so dispatching `CI` manually builds nothing
   and runs `kubectl set image` against production with whatever images already
   exist.

   That leaves [go-live-teams-apps.yml](../pipelines/go-live-teams-apps.yml) for
   `korenet-msteams` and `teams-approval-integration`. Until 2026-09-15
   that second pipeline searched three Dockerfile paths that exist for neither
   service, so it warned, skipped both builds, reported success and still ran its
   deploy stage against a tag that was never pushed; it also swallowed
   `az acr build` failures behind `|| echo`. Both now fail the stage, the built
   digest is read back from the registry, and the published digests are emitted as
   a build artifact. Running that pipeline performs a Helm rollout, so it remains a
   production deployment and stays owner-gated.
6. **No signed approval.** The rollout requires a fresh RS256 envelope bound to the
   exact parameter object plus the operator confirmation phrase. An agent must not
   self-supply either.
7. **The approval card is not delivered by a bot.**
   `ProactiveMessagingService.SendApprovalRequestAsync` posts through
   `GraphTeamsClient`, an app-only `GraphServiceClient`, while the card itself uses
   `Action.Execute` (`KoreNet.Teams/Services/AdaptiveCardFactory.cs`). Universal
   Actions are routed to the bot that owns the card, and the live `default`
   deployment posts as the KoreNet Email Service application, so there is no such
   bot. Pointing that deployment at `teams-secrets/client-id` restores the bot's
   own app id, but whether a Graph-posted message then routes `Action.Execute` to
   that bot has to be confirmed by an actual click in the tenant. Until it is,
   treat the interactive approve/reject path as unproven. Changing a live
   deployment's Secret reference is a rollout and was not performed here.

### Earlier 2026-09-14 observations

Read-only inspection of `akskoreneet` during the 2026-09-14 release preparation
found the following. These are observations, not permanent topology declarations;
re-read resource identities and routing before any execution proposal.

- `korenet/korenet-akskoreneet-teams-approval-integration` runs the separate
  `korenet/approvals-host` image. Its project does not reference this Teams library.
  The existing approvals image-build runbook therefore does not ship these changes.
- `default/teams-integration` had one ready replica, but its explicitly configured
  environment contained no FabricDb reference. It imports a shared Secret through
  `envFrom`; its actual database identity has not been verified. No secret values
  were retrieved.
- The default ingress for `teams.korenet.cloud` targets the selectorless
  `teams-integration-bridge`. Its EndpointSlices listed `10.224.20.148` and
  `10.224.7.112`, without target references. The first matched a `benjii-dashboard`
  pod; the second did not match the subsequent pod listing. A competing ingress
  exists in `korenet`. This does not establish which ingress currently wins.
- The retrieved live runbook catalogue contained no Teams durability migration
  entry and no `RB-FNB-R1-ACTIVATION-001` entry. The existing dedicated approvals
  build is explicitly build-only; its workflow's EF runner does not establish
  coverage of this standalone SQL migration.

The authenticated read-only database probe (correlation
`401297d2-85bc-4446-b27b-7c302ef7f921`) returned `current_database() = korenet_fabric`,
TLS active, the existing context column, and zero duplicate groups for case
correlations, approval hashes, decision actors and decision groups. New outbox
and nonce tables were absent. This establishes a schema candidate, not that the
live application's protected connection points to it. No production DDL ran.

Before production: match the application's connection and approved database host,
recheck schema and duplicate constraints, establish a recoverable backup,
publish and validate an immutable image for this project, and prepare a reviewed
release invocation bound to exact database and workload identities.
Resolve callback and ingress ownership without replacing the unrelated approval
host or dashboard. Live execution needs its own parameter-bound approval and
PNR checks; previous executor-image approvals cannot be reused.

The [release contract](../config/runbooks/RB-TEAMS-R1-REVIEW-RELEASE-001.yaml) now
matches the [implemented adapter](../Tools/runbook-executor/src/teamsR1ReviewReleaseRunbook.ts).
It is registered in source and dispatched through the shared executor's signed
approval, nonce, confirmation, PNR and audit path. It defaults to disabled through
`RUNBOOK_DISABLE_TEAMS_R1_REVIEW_RELEASE=true`; it has no change-freeze exemption.
Source registration is not proof of live registration or execution permission.
Do not enable or invoke it without reviewed permissions, projections, candidate
images and a fresh approval envelope for the exact parameter object.

The adapter accepts only `default/teams-integration` and
`default/korenet-korenet-msteams`, with cluster UID and each deployment's UID,
resource version and template hash. The baseline image is checked by digest: a
tag-pinned spec is accepted only when every running pod of that deployment reports
the approved rollback digest, and the pod count is at least the replica count. A
mid-rollout or repointed tag therefore fails closed before any write. It changes
only the two pod templates and the packaged, checksum-pinned durability migration.
It does not create the base Teams schema, Secrets, identity grants, routes or
OAuth registrations.

Runtime prerequisites, supplied through the approved executor deployment:

The [prerequisites patch](../deploy/k8s/mcp-runbook-executor/teams-review-prerequisites.patch.yaml)
and [scoped RBAC manifests](../deploy/k8s/mcp-runbook-executor/rbac-teams-r1-review-release.yaml)
are review-only source artifacts. They have not been applied. The patch is a
strategic-merge fragment, not a replacement Deployment: it preserves unrelated
settings and keeps the release disabled. It references proposed protected Secrets
`teams-review-release-database` and `teams-review-release-backup`; neither their
existence nor their contents have been verified. Provision them only through the
approved identity/secret path before considering the patch, since required missing
Secrets prevent executor pods from starting. Do not apply the canonical executor
Deployment wholesale to install these prerequisites.

- `TEAMS_RELEASE_MIGRATION_DATABASE_URL` and
  `TEAMS_RELEASE_APPLICATION_DATABASE_URL`: PostgreSQL URLs bound to the approved
  Azure PostgreSQL hostname and `korenet_fabric`, with no query options. The
  adapter always enables certificate/hostname-verified TLS. Keep values in
  protected projections, never in parameters, source, or chat.
- The application credential projection must identify the same database/user
  as `configuration.database`, the service's reviewed Secret reference. The
  adapter never reads Kubernetes Secret contents to establish this relationship;
  the operator must attest the projection mapping before enabling the release.
- `/mnt/teams-review-release/backup.json`: protected, SHA-256-pinned restore
  evidence with `database`, `host`, `restoreVerified`, `verifiedAtUtc`, `sourceSha`
  and `evidenceId`. It must match this release and be no older than 24 hours.
  This checks supplied evidence, not a newly performed backup or restore.
- Existing application-role schema access, SELECT/INSERT/UPDATE privileges on
  the six tables checked by the adapter, and DELETE on the nonce table. The
  adapter validates privileges; it does not grant them.
- Kubernetes permissions for reading `kube-system` namespace identity and
  getting/listing/watching/patching only the two named deployments in `default`.
  List/watch requests require a matching `metadata.name` field selector.
  Permissions and their service-account binding need separate review and provisioning.

Dry-run performs read-only database, backup and workload checks; it reports
application privileges and deployment/interactive acceptance as unverified.
Live execution retains the additive schema on failure and restores a pod template
only when its UID, resource version and template comparison still match. It refuses
to overwrite concurrent operator changes. Migration commit ambiguity requires
read-only reconciliation, not a blind retry. A successful rollout still returns
`interactiveAcceptanceVerified=false`, `r1Activated=false` and `paymentSubmitted=false`.
Human sign-in, notification delivery and R1 activation require separate evidence.

The [adapter tests](../Tools/runbook-executor/src/teamsR1ReviewReleaseRunbook.test.ts)
include an opt-in PostgreSQL test via `TEAMS_RELEASE_TEST_PORT` on localhost,
database `teams_approval_test`. Actual migration, column, index and privilege SQL
is executed; production identity/TLS responses and Kubernetes calls are test doubles.
The dedicated CI runs this test after the Teams and bot suites. Fifteen adapter
tests passed locally, including rollback concurrency and ambiguous-response cases.

## Isolated Image Builds

[stage-teams-review-context.ps1](../Scripts/deploy/stage-teams-review-context.ps1)
creates a unique temporary build context from an explicit project/source allowlist.
It excludes build outputs and general workspace configuration, checks required
JSON for populated credential fields, rejects private-key blocks and records
SHA-256 hashes in a generated source manifest. This is a local validation helper,
not a comprehensive secret scanner or a production provenance attestation.
The manifest explicitly marks its working-tree snapshot `productionEligible=false`.

Run image builds sequentially from that returned directory with the service and
bot Dockerfiles. Preserve the source manifest with local image IDs. A local build
does not verify live startup, OAuth consent, notification delivery, backup recovery,
or production configuration. A reviewed immutable source commit, candidate registry
digests and fresh approval evidence are still required for promotion.

The 2026-09-15 runtime metadata inspection found no explicit
`TEAMS_RELEASE_MIGRATION_DATABASE_URL` or `TEAMS_RELEASE_APPLICATION_DATABASE_URL`
bindings and no Teams-review backup-evidence volume on the executor.
`KORENET_CHANGE_FREEZE` was `false`; this is not runbook enablement or execution
approval. The owner was unavailable to supply backup evidence and OAuth metadata.
Those facts remain unverified, not inferred from the instruction to continue.

Local container validation on 2026-09-15 completed for both `linux/amd64` images:

| Image | Local Image ID |
| --- | --- |
| `teams-review-service:local-ee34` | `sha256:e6c41d6779e51f04737da07e927eaee38843eef321d2d9e9bf8fbcd48d5279f0` |
| `teams-review-bot:local-ee34` | `sha256:008b2ca2151211c9831f8d60662e51690e6e859e58bd11683899af7ac896534a` |

Both Linux builds completed with zero compiler warnings/errors. Network-disabled,
read-only containers under user `1654:1654` verified readable entrypoint assemblies,
required library/persona assets, and .NET/ASP.NET Core 10.0.12 runtimes. The application
entrypoints were not started. These are local image identities, not ACR release
references. No images were pushed and no production resources were changed.

The generated source manifest has SHA-256
`a67dbda241eaaab3a3b202a9e5a7851712562d650abddc01c5dc78cedee6e0b8`.
All 1,181 recorded input files matched both the isolated snapshot and working tree
at verification time. Snapshot directory name:
`teams-review-build-ac115c4bb0e94ecb850664519f726a08` under the operator's local temp
directory. Preserve that manifest for review; it is not an immutable Git commit.
The updated prerequisites/release suite passed 15 tests; its one opt-in PostgreSQL
test was skipped in this pass. The preceding database-backed run is recorded above.

The migration, authentication and R1 review changes passed the full Teams suite
against disposable PostgreSQL: 141 passed, zero failed, zero skipped. The bot
module suite passed nine tests with no failures or skips. Tests use mocked OAuth
and HTTP, not live Entra/Teams sign-in. Both local container candidates were later
built and inspected as recorded above, but were not published. The disposable
database was removed. This is local verification only; production migration, service rollout,
interactive R1 card delivery and R1 activation remain incomplete.