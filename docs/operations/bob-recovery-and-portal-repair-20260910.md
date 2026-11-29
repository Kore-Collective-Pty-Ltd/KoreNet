# Bob Recovery and Portal Repair - 2026-09-10

## Delivery State

Local implementation and focused validation are complete for the slices below.
No image was published and no production deployment, controller suspension,
payment submission, or authentication removal was performed in this work.
This is not a fleet-wide readiness or OmegaFinal completion attestation.

## Implemented

- Bob internal version 1.1.0 exposes `bob_getArgoStatus`,
  `bob_prepareArgoChange`, `bob_prepareFleetPromotion`,
  `bob_getOperationsReadiness`, `bob_executeOperations`,
  `bob_auditRepository`, and `bob_auditIngress`.
- `RB-ARGO-RECONCILIATION-CONTROL-001` has a real async handler, catalog entry,
  dispatch branch, specification, scoped RBAC and bootstrap registration check.
  It changes only the replica counts of the two named Argo reconciliation
  controllers in `akskoreneet/argocd`.
- Suspension saves original replica counts under the executor's shared durable
  evidence directory before mutation. Partial failure retains the active record.
  Restore requires its suspension ID, a fresh snapshot hash and a separate
  approval. There is no automatic restart against potentially stale Git state.
- Bob forwards signed requests to the fixed executor endpoint using mTLS and a
  bearer token loaded from mounted files. It checks live registration first.
  Ambiguous execution is `UNKNOWN`, never automatically retried.
- Promotion resolves KoreNet `main` to an explicit SHA and produces the existing
  `RB-ARGO-APPSET-MULTICLUSTER-RELEASE-001` handoff. It inventories other observed
  workloads and reports unsupported owners. It does NOT claim to promote all
  clusters, all KIP apps, or every image independently.
- Shared portal UX now registers the real top Benjii bar, avoids asset/route
  collisions, and preserves the command palette. The bar uses the maintained
  `/api/v1/agent/chat` contract and existing authentication forwarding.
- Palette fixes cover stale responses, stale selectable results, duplicate
  initialization, bounded requests and Ctrl+K ownership. Backend failures are
  reported instead of being silently represented as empty successful searches.
- NCD registry and edit-dialog repair controls reach the existing authenticated
  locked-record repair endpoint with its existing reason, confirmation and
  evidence protections. No record was repaired during development.
- Canonical ingress source maps Admin, Superadmin and Unify roots to the existing
  AdminPortal SPA, preserving explicit authentication and service API paths.
  Live duplicate root owners have NOT been removed.

## Verification

- Bob: 17 Node tests, including an actual MCP catalog/tenant smoke test; build
  and lint pass.
- Argo handler: 7 Jest tests; executor typecheck passes.
- Combined Python checks: 29 pass across shared search, NCD repair/rendering,
  canonical portal ownership and runbook wiring.
- Local browser fixture: top-bar answer, Ctrl+K palette focus and mobile-width
  overflow check passed. Its answer was deliberately mocked; this is not an AI
  backend availability test. A missing fixture favicon was the only console error.
- Repository and ingress counts below were independently recomputed in Python.

## Audit Evidence

Repository report:
[repository-a936a3c6-5c59-4656-a0f4-75ac532df3a8.json](../../artifacts/engineering-audit/repository-a936a3c6-5c59-4656-a0f4-75ac532df3a8.json).
Scanned 27,369 tracked source files; 983 marker-based review candidates, one
missing tracked project reference, five unreadable files and nine skipped cases.
Generated/output directories and untracked files are excluded. This is a
working-tree scan, not a clean build or proof that all imports resolve.

The missing reference belongs to the archived OmegaPortal project. Reviewed
BlockchainMonitor code also contains unconditional empty collection returns in
`GetTokenTransfersAsync` and `GetTokenHoldersAsync`; those merit implementation
review. Other `NotSupportedException` matches legitimately restrict chain types.
Do not classify all marker matches as broken production modules.

Ingress report:
[ingress-5d80d2e7-e2dc-4e9a-94fb-c9293bc313f0.json](../../artifacts/engineering-audit/ingress-5d80d2e7-e2dc-4e9a-94fb-c9293bc313f0.json).
It covers 1,497 route entries and 409 overlapping route groups: 1,267 entries
have matching Services/ports and explicitly ready endpoints; 192 have no ready
endpoints; six ExternalName backends remain unverified; seven have port
mismatches; 25 reference missing Services. These are route entries, not unique
public-site outage counts. No 401/403 response was treated as grounds to remove
authentication.

## Deployment Prerequisites

1. Isolate and publish reviewed task changes. The shared executor entrypoint and
   bootstrap workflow contain unrelated concurrent edits; do not publish their
   whole working-tree diff without review.
2. Build Bob and executor images from that reviewed source and obtain immutable
   digests. Bob's build workflow now derives tags from package version and runs
   tests. Existing deployment manifests still reference the old deployed image.
3. Provision `mcp-bob-executor-client` through the approved Key Vault/identity
   mechanism, with `tls.crt`, `tls.key`, `ca.crt` and `token` file bindings.
   No credentials were created, read from Key Vault, or embedded here. The mount
   is optional so read tools remain usable; missing files block execution and
   are reported by `bob_getOperationsReadiness`.
4. Deploy the executor with the new handler and RBAC via the established gated
   bootstrap path. Verify the live registry reports the new execution path.
5. Review/update the Bob rollout's old fixed digest before rollout. A deployment
   of that old digest cannot expose the new tools. Check actual MCP tools/list
   and operations readiness after rollout.
6. For portal releases, ensure each image consumes the changed shared assets.
   Service-local copies and non-Flask sites require packaging/adapters; the
   shared Flask fix alone does not establish all-site coverage.
7. Reconcile duplicate ingress ownership and promote corrected Git desired state
   before restoring Argo. Preserve TLS, authentication, tenant boundaries and
   API routing. Do not delete whole ingress/application resources indiscriminately.

Each live execution still needs its exact confirmation and a fresh bound RS256
approval plus passing PNR preflight. Do not mint short-lived approvals before
images, registration, permissions and deployment parameters are ready.

## Executor Binding Check - 2026-09-13

Read-only inspection of `akskoreneet`, namespace `korenet-copilot`, found:

- Deployment `mcp-bob`, UID `d1a98389-cf04-4c72-a240-9ead4e0580b8`,
  generation 2, has two desired, updated, ready and available replicas. Its
  pod template contains only the `receipts` and `tmp` volumes; the repository's
  `executor-client` volume and mount are absent.
- ConfigMap `mcp-bob-config`, UID `7ac3c13e-b615-43a8-bbcd-47aea8b98b43`,
  resourceVersion `1067258502`, has none of the four `BOB_EXECUTOR_*_FILE`
  settings declared in the repository manifest.
- A name-only Secret listing filtered to `mcp-bob-executor-client` returned no
  match. No secret data, certificate contents, private keys or tokens were read.

These observations distinguish deployment availability from executor readiness.
Adding file-path settings alone cannot restore the absent credential bundle.
The existing `RB-MCP-BOB-ROLLOUT-001` contract is image-only and explicitly forbids
configuration or credential changes; it is not a provisioning repair. The
first-deployment contract is not verified as a repair path for this existing
deployment.

Required handoff: identify the approved Key Vault credential object references,
issuing identity, and governed provisioning operation for `tls.crt`, `tls.key`,
`ca.crt` and `token`. Then prepare an exact-target binding repair preserving the
current image, replica policy, service account and unrelated settings. Review
the proposal before obtaining a fresh parameter-bound approval and confirmation.
Re-read live resource identities and state before executing; this snapshot must
not be used as a stale mutation precondition. No live state was changed.

### Existing Bob Identity and LICK Reporting

Reuse Bob's existing application identity
`8c8a3bd1-bb93-45a6-a495-380783e62b49` (`bob-the-builder`); do not create a
duplicate user or rotate credentials as a substitute for discovering bindings.
The declared logical LICK reference is `agents/bob-the-builder/lick-hmac-key`.
That reference is not evidence of a mounted executor credential or a resolved
Key Vault object.

The posture controller uses the shared `ILickSigner`, not an agent-key resolver.
Its signature response now explicitly reports `signingScope=shared-service-key`,
`agentKeyBindingVerified=false`, `lickHmacKeyRef=null`, and
`posture=agent-key-binding-unverified`. The logical reference remains available
as `declaredLickHmacKeyRef`, not signing provenance. A present but invalid
signature reports `invalid-signature`, never `healthy`. These are local reporting
repairs covered by `AgentPostureReportingTests`, not live credential rebinding.

The shared signing endpoint remains authenticated but does not establish
caller ownership of the requested agent. Do not treat its output as agent
authentication or an executor token. Per-agent authorization and a verified
agent-key resolver remain required before making such claims.

## Parallel Remediation Wave - 2026-09-14

Scope: 50 named checks assigned across five parallel workers, not 50 agents.
Three workers edited disjoint code/test pairs; two performed source-only reviews.
All verification below is local. No deployment, account creation, key rotation,
credential rebinding, grant modification, commit or live execution occurred.

### Implemented Checks

P checks reference [posture controller](../../KoreNet.API/Controllers/AgentPostureController.cs)
and [posture tests](../../KoreNet.API.Tests/AgentPostureReportingTests.cs).
B checks reference [Bob client](../../Tools/mcp-bob-server/src/executorClient.ts)
and [Bob tests](../../Tools/mcp-bob-server/test/executorClient.test.cjs).
C checks reference [control-plane transport](../../Tools/mcp-control-plane-server/src/index.ts)
and [control-plane tests](../../Tools/mcp-control-plane-server/src/readiness.test.ts).
PASS means local regression evidence, not live credential or authentication proof.

| Check | Outcome |
|---|---|
| P01 | PASS: exact superadmin role instead of substring match |
| P02 | PASS: only authenticated identities contribute claims |
| P03 | PASS: purpose and scope do not establish a role |
| P04 | PASS: scopes reflect principal claims, not fixed grants |
| P05 | PASS: space-delimited scopes combined and deduplicated |
| P06 | PASS: role, roles and ClaimTypes.Role aliases |
| P07 | PASS: ordinal role matching and scope case preservation |
| P08 | PASS: absent claims do not invent identity or authority |
| P09 | PASS: authorization attributes preserved; middleware enforcement not exercised |
| P10 | PASS: prior LICK reporting and malformed-timestamp regression |
| B01 | PASS: unset and blank file bindings rejected |
| B02 | PASS: empty credential files rejected |
| B03 | PASS: directories rejected before transport |
| B04 | PASS: synthetic read/access failures sanitized |
| B05 | PASS: blank and header-invalid bearer text rejected |
| B06 | PASS: strict mTLS options and mocked TLS failure |
| B07 | PASS: redirect rejection options |
| B08 | PASS: cleanup failures cannot report ready |
| B09 | PASS: SDK timeout budgets; elapsed live deadlines not measured |
| B10 | PASS: unknown execution outcome retained without resubmission |
| C01 | PASS: URL validation before token acquisition |
| C02 | PASS: HTTPS required |
| C03 | PASS: userinfo, including empty userinfo, rejected |
| C04 | PASS: redirect rejection and status failures |
| C05 | PASS: base prefixes and trailing slashes |
| C06 | PASS: entire ordinary read bounded, including token and body |
| C07 | PASS: abort propagated; late token/fetch work prevented |
| C08 | PASS: errors and causes excluded from responses and audit payloads |
| C09 | PASS: logger/publisher failures contained; audit attempted despite logger failure |
| C10 | PASS: readiness contract corrected against actual Watchdog source |

JWT posture now reports claim presence, `authorizationEvaluated=false`, and
explicit audience/principal sources. It does not grant or evaluate permissions.
Bob readiness now uses the same file/content validation as connection creation;
syntactically acceptable bearer text is not proof of a valid issuer or audience.
Control-plane errors are redacted and ordinary reads abort at their deadline.
Audit delivery remains unproven when sinks fail, and uncooperative dependencies
cannot be forcibly stopped by cancellation.

C10 integration correction: the initial worker fixture assumed `isRunning`.
The actual [WatchdogStatus record](../../Watchdog.Module/Services/IWatchdogService.cs)
and [service implementation](../../Watchdog.Module/Services/WatchdogService.cs)
return `status`, inventory counts, `lastCheck` and `version`. Readiness now checks
that contract with positive inventory and accepts healthy/degraded/unhealthy
monitoring reports. Monitoring another service's failure must not itself remove
the reporting service from readiness. The API and upstream status endpoints
allow anonymous access: using a credentialed GET is not proof that they validate
the supplied credential. No live readiness or HTTP middleware test was performed.

### Source-Only Findings

S checks reference [shared signer](../../Common.Fabric/Security/LickSigner.cs),
[canonicalization](../../Common.Fabric/Security/LickHmac.cs),
[middleware](../../Common.Fabric/Middleware/LickAuthenticationMiddleware.cs),
[interceptor](../../Common.Fabric/Security/LickSigningInterceptor.cs), and
[DI](../../Common.Fabric/DependencyInjection.cs). They were not runtime-tested
or changed in this wave; exposure in production is not established.

| Check | Outcome |
|---|---|
| S01 | OPEN: absent configuration permits an empty HMAC key |
| S02 | OPEN: malformed base64 silently falls back to raw UTF-8 |
| S03 | OPEN: timestamp subtraction/Math.Abs can overflow |
| S04 | OPEN: parsed timestamp skew lacks range validation |
| S05 | REVIEWED: constant-time comparison exists; hex format/length contract needs tests |
| S06 | OPEN: canonicalization preserves property order and trims non-JSON |
| S07 | OPEN: signer has no authenticated per-agent key selection |
| S08 | OPEN: signed body/timestamp lacks nonce replay protection |
| S09 | OPEN: discarded audit task has no guaranteed correlated delivery |
| S10 | OPEN: incomplete headers can continue downstream; concrete signer DI and timestamp units need consumer review |

R checks reference [Bob registry](../../MSTeamsNotification.Module/fleet-registry.json),
[Teams deployment](../../Infrastructure/helm/korenet-umbrella/charts/korenet-msteams/templates/deployment.yaml),
[Bob config](../../deploy/k8s/mcp-bob/configmap.yaml),
[Bob deployment](../../deploy/k8s/mcp-bob/deployment.yaml),
[executor ingress](../../deploy/k8s/mcp-ingresses.yaml),
[receiver](../../Tools/runbook-executor/src/index.ts), and
[rollout contract](../../config/runbooks/RB-MCP-BOB-ROLLOUT-001.yaml).

| Check | Outcome |
|---|---|
| R01 | DECLARED: canonical Bob application identity, unchanged |
| R02 | DECLARED ONLY: logical LICK reference, not resolved key provenance |
| R03 | DECLARED ONLY: bot-secret-bob-the-builder reference, not a verified vault object mapping |
| R04 | OPEN: existing Bob client-certificate identity and issuer binding |
| R05 | OPEN: executor bearer issuance and verifier issuer/audience contract |
| R06 | DECLARED: TLS 1.3, strict server verification and separate client trust direction |
| R07 | DECLARED: four ConfigMap paths agree with client filenames |
| R08 | DECLARED: optional Secret projection; provisioning source unestablished |
| R09 | DECLARED: shared mcp-korenet-sa binding, distinct from Bob bot AppID |
| R10 | OPEN: no applicable executable credential-rebinding path established in inspected source |

Live rebinding still requires metadata-only approved references for the existing
certificate/key, server trust bundle and bearer, receiver acceptance requirements,
an exact source-to-Secret-key mapping, and the applicable governed operation.
Do not substitute bot passwords, HMAC keys, bearer tokens or mTLS keys for one
another. Shared authentication/replay changes require owner review of the
proposed contract before implementation; none were silently introduced here.

### Verification

- Posture: 32 tests passed with full project references and `--no-restore`.
  Earlier temporary source failure and cancelled build were superseded by this
  successful retry; unrelated files were not repaired by this wave.
- Bob: 35 package tests passed; npm build and lint passed (worker execution).
- Control-plane: corrected readiness suite 93 tests passed; full package 99
  tests passed. Build, typecheck and lint passed. Lint warns that TypeScript
  5.9.3 is outside the installed parser's advertised support range.
- Independent record validation: exactly 50 unique check IDs, with P/B/C/S/R
  each covering 01 through 10; all source links in this section resolve.
- Editor diagnostics: no errors in the six changed code/test files at review.
- Mocked TLS, SDK and HTTP behavior does not certify production integrations.

## Thirty-Agent Continuation - 2026-09-14

Thirty separate subagent invocations were submitted together through the parallel
tool and all returned. This is 30 actual assignments, not five workers handling
30 checks. Scheduler-level simultaneous execution was not measured. Only agents
02 and 03 made edits in this batch; agent 01 found its proposed fix already in
the working tree. Other agents reviewed source without changing it.

Earlier wave totals above are historical snapshots, not results for subsequently
added tests. In particular S03 is superseded locally: the current signer widens
timestamp subtraction to decimal before Math.Abs. This batch did not author that
existing fix or deploy it.

### Assignment Outcomes

| Agent | Scope | Outcome |
|---|---|---|
| A01 | Timestamp arithmetic | Existing fix verified by parent: 16 focused tests passed after two cancelled worker builds |
| A02 | Bob certificate/key | Repaired parse and private-key matching before connection and readiness; 48 package tests passed |
| A03 | Readiness consistency | Repaired activeAlerts/unhealthyServices mismatch; 178 package tests passed |
| A04 | Devin probes | OPEN: credential forwarding, fallback health mistaken for authenticated access, configured URL disclosure |
| A05 | Key configuration | OPEN: empty selected key and ambiguous base64/raw compatibility |
| A06 | Replay boundary | OPEN: incomplete headers, replay and missing method/path binding |
| A07 | Signer DI | OPEN: concrete interceptor dependency vs interface registration; runtime activation exposure unproven |
| A08 | Canonicalization | OPEN: independent Unicode/order/duplicate-key wire vectors needed |
| A09 | Signing audit | OPEN: correlated canonical error delivery and unowned asynchronous completion |
| A10 | Consumer timestamps | OPEN: rerun orchestrator signs ticks; shared verification uses Unix seconds |
| A11 | Caller identity | OPEN: shared AgentApiKey principal supplies no per-agent binding |
| A12 | JWT attribution | OPEN: merged authenticated identities can attribute combined claims to one displayed principal |
| A13 | Bob certificate source | DECLARED ONLY: optional Secret mount; no Bob-specific issuer mapping established |
| A14 | Executor token | OPEN: inspected receiver has no bearer issuer/audience verifier; upstream enforcement unproven |
| A15 | Token projection | DECLARED ONLY: Secret-backed token, no renewal contract established |
| A16 | Workload identity | CONSISTENT SOURCE: account namespace/name; no live UID or permission proof |
| A17 | Ingress trust | OPEN: duplicate executor mTLS annotation keys; local duplicate assertion confirmed repeats |
| A18 | Rollout contract | VERIFIED SOURCE: image-only path is not credential rebinding |
| A19 | First deployment | OPEN: existing-deployment branch does not reconcile configuration |
| A20 | Teams identity | CONSISTENT SOURCE: Bob AppID and slot 13 agree; reference validity unverified |
| A21 | Unknown outcome | OPEN: cleanup failure nests outcome status; consumer compatibility and destruction-failure tests needed |
| A22 | Registry semantics | REVIEW REQUIRED: duplicate enabled registrations and optional disabled flag acceptance |
| A23 | Client deadlines | OPEN: SDK timeouts do not bound whole connection/cleanup lifecycle |
| A24 | Watchdog proxy | OPEN: error detail relay; anonymous status success does not prove bearer validation |
| A25 | Inventory semantics | LIMITED: aggregate timestamp is report time, not proof of fresh complete probe coverage |
| A26 | Backend auth scope | OPEN: raw URL-derived scope and unused helper tests do not prove runtime token selection |
| A27 | Audit race | OPEN: timeout bounds waiting, not termination of stalled publisher resources |
| A28 | HTTP budgets | OPEN: successful bodies unbounded; MCP caller cancellation not forwarded |
| A29 | Restart proposal | OPEN: expiry/nonexecution metadata and local-support-vs-live-registration wording |
| A30 | Evidence review | Corrected historical/current distinction and superseded local S03 finding here |

### Sources and Verification

Implemented paths and tests:
[Bob client](../../Tools/mcp-bob-server/src/executorClient.ts),
[Bob tests](../../Tools/mcp-bob-server/test/executorClient.test.cjs),
[control-plane transport](../../Tools/mcp-control-plane-server/src/index.ts),
[control-plane tests](../../Tools/mcp-control-plane-server/src/readiness.test.ts),
[shared signer](../../Common.Fabric/Security/LickSigner.cs), and
[signer tests](../../Common.Fabric.Tests/Security/LickHmacTests.cs).

Bob certificate parsing and matching use Node X509Certificate/createPrivateKey
with synthetic test pairs. They do not prove expiry, trust, certificate identity,
receiver acceptance, or possession of valid live credentials. Worker validation:
seven focused cases passed, then 48 package cases; npm build and lint passed.

Readiness alert consistency follows the explicit ActiveAlerts assignment in
[WatchdogService](../../Watchdog.Module/Services/WatchdogService.cs). Unknown
inventory gaps remain allowed; degraded and unhealthy reports remain usable.
Worker validation: 178 package tests, typecheck, build and lint passed. No
unsupported freshness policy was added. Four edited code/test files had no
editor diagnostics at parent review.

The parent independently ran the current LickHmacTests with full project
references and --no-restore: 16 passed, zero failed. This supersedes the two
cancelled worker test attempts, which had not reached test execution.

Review anchors:
[posture controller](../../KoreNet.API/Controllers/AgentPostureController.cs),
[AgentApiKey handler](../../KoreNet.API/Auth/AgentApiKeyAuthenticationHandler.cs),
[LICK middleware](../../Common.Fabric/Middleware/LickAuthenticationMiddleware.cs),
[signing interceptor](../../Common.Fabric/Security/LickSigningInterceptor.cs),
[DI](../../Common.Fabric/DependencyInjection.cs),
[canonicalization](../../Common.Fabric/Security/LickHmac.cs),
[rerun consumer](../../Common.Fabric/Services/ComprehensiveGenesisRerunOrchestrator.cs),
[Bob deployment](../../deploy/k8s/mcp-bob/deployment.yaml),
[executor receiver](../../Tools/runbook-executor/src/index.ts),
[executor ingress](../../deploy/k8s/mcp-ingresses.yaml),
[first-deploy workflow](../../.github/workflows/mcp-bob-first-deploy.yml),
[Watchdog proxy](../../KoreNet.API/Controllers/WatchdogController.cs),
[monitoring engine](../../Watchdog.Module/MonitoringService.cs),
[auth helper](../../Tools/mcp-control-plane-server/src/korenetApiAuth.ts), and
[restart proposal](../../Tools/mcp-control-plane-server/src/restartRunbookProposal.ts).

No live credential reads, account creation, rotation, rebinding, deployments,
commits or grant changes were performed by these assignments. Shared signing
authority/replay changes remain subject to an explicit reviewed contract; this
batch did not silently implement those proposals. Source findings are not proof
of exploitation, deployed configuration, external protection, or overall readiness.

## Thirty-Agent Repair Continuation - 2026-09-14

This is a separate continuation of the preceding 30-agent batch. Thirty distinct
assignments were submitted together; 12 returned work initially and 18 were
rate-limited before working. All 18 were retried in smaller groups and returned.
One off-scope workflow review was corrected against the requested Bob workflow.
No claim is made that the scheduler ran all agents simultaneously. Five agents
edited disjoint source/test areas; the parent repaired one integration gap.

### Assignment Record

| Agent | Result for this continuation |
|---|---|
| B01 | REPAIRED: Devin credential-free fallback, distinct health/access evidence, URL guards, no redirects/cookies |
| B02 | REPAIRED: bounded cleanup, preserved UNKNOWN/original response, no automatic execution retry |
| B03 | REPAIRED: streamed 1 MiB response cap and SDK caller cancellation across eleven read callbacks |
| B04 | ADDED: eleven canonicalization characterization vectors; no wire-protocol change |
| B05 | REPAIRED: proposal provenance and local-mapping wording, normalized/rejected blank reasons |
| B06 | REVIEWED: fallback receives no bearer and cannot establish authenticated access |
| B07 | OPEN TEST GAP: late response disposal when HTTP handler ignores cancellation |
| B08 | REVIEWED: URI rejection, authority-only reporting, disabled redirects |
| B09 | REVIEWED: caller retains executorResult and original cleanup outcome; nested MCP errors remain nested |
| B10 | OPEN: local SDK close does not explicitly terminate stateful server sessions |
| B11 | OPEN TEST GAPS: encrypted private-key and certificate-chain fixtures; cleanup error redaction now covered |
| B12 | CORRECTED FINDING: omitted disabled flag and duplicate AppSet records exist in producer source; do not reject by assumption |
| B13 | VERIFIED SOURCE: installed SDK provides extra.signal cancellation contract |
| B14 | REVIEWED: multibyte cap and reader cancellation; overstated-length/small-body case remains a test gap |
| B15 | REVIEWED: readiness matches status model, but aggregate LastCheck is not probe freshness proof |
| B16 | LIMIT: report collections may exceed cap; rejection is explicit, no truncation or invented pagination |
| B17 | LIMIT: audit waiting is bounded, delivery/resource termination not guaranteed; size/cancel bus-envelope assertions incomplete |
| B18 | REPAIRED BY PARENT: builder errors at MCP callback now return correlated sanitized failures and attempt audit |
| B19 | OPEN CONTRACT: .NET characterization is not Python parity for Unicode/duplicate keys |
| B20 | PROPOSAL ONLY: reject empty selected keys, preserve explicit legacy encoding pending owner review |
| B21 | PROPOSAL ONLY: authenticated caller-to-Bob mapping and verified per-agent resolver required |
| B22 | PROPOSAL ONLY: versioned route/body/nonce envelope and shared replay handling |
| B23 | PROPOSAL ONLY: supervised correlated audit ownership; sync signer lacks caller context |
| B24 | OPEN: metadata-only source-to-mounted-certificate/token mapping still required |
| B25 | CORRECTED REVIEW: Bob existing-deployment branch validates but does not apply configuration |
| B26 | REVIEWED: anonymous Watchdog status does not prove bearer verification |
| B27 | CHECKED: scoped whitespace validation, not semantic or live certification |
| B28 | LIMIT: synthetic TLS, credentials and principals do not prove live authentication or middleware enforcement |
| B29 | REVIEWED: previous totals are historical; existing arithmetic fix already qualified |
| B30 | REVIEWED: no binding registration or grant widening introduced; server-side PNR not reverified |

### Repairs and Evidence

[Devin controller](../../KoreNet.API/Controllers/AgentPostureController.cs),
[dedicated client registration](../../KoreNet.API/Program.cs), and
[controller tests](../../KoreNet.API.Tests/AgentPostureReportingTests.cs): primary
requests alone carry the Devin bearer. Fallback is a health-only request with no
bearer; neither health response claims authenticated API access or tool grants.
URLs require HTTPS without userinfo/query/fragment; responses show authority
only. Redirects/cookies are disabled. Probe waiting has a ten-second budget and
error-publication waiting has a two-second budget. Configured primary destination
remains an operator trust decision *(mandatory: destination trust is a security
posture decision, not a probe result; role: platform operator; resume
automation: none)*; this is not a new host allowlist policy.
Worker verification: 49 focused tests passed with full references/no restore;
four build warnings. Live endpoints were not queried.

[Bob client](../../Tools/mcp-bob-server/src/executorClient.ts) and
[tests](../../Tools/mcp-bob-server/test/executorClient.test.cjs): close and destroy
each have a 30-second waiting budget, with a 60-second outer cleanup ceiling.
Destroy is attempted after close stalls. Failure preserves top-level object
outcome fields and the original response under result; UNKNOWN is not hidden or
automatically retried. Deadlines bound waiting, not physical release of all
resources. Worker build/lint passed; parent npm test rebuilt source and passed
53 tests. Certificate trust, expiry and live executor authentication remain
unverified. Stateful remote session termination remains a separate finding.

[Control-plane transport](../../Tools/mcp-control-plane-server/src/index.ts) and
[tests](../../Tools/mcp-control-plane-server/src/readiness.test.ts): response
bodies are read as bytes with a 1,048,576-byte cap, including chunked responses
without Content-Length. Overflow rejects rather than truncates and requests
reader cancellation. SDK callback cancellation propagates through token/fetch/
body phases; the whole-read deadline remains. Cap compliance does not prove
semantic validity of arbitrary successful JSON, nor prevent all synchronous
parser/serializer cost. The existing scope-default and stalled-publisher
resource-lifecycle findings remain unresolved.

[Proposal builder](../../Tools/mcp-control-plane-server/src/restartRunbookProposal.ts)
and [builder tests](../../Tools/mcp-control-plane-server/src/restartRunbookProposal.test.ts)
now say unsupported local mapping rather than absent live registration, and
report registered:false/executed:false with provenance. The parent added MCP
callback tests and correlated, sanitized error routing for builder rejection.
No runbook was registered or executed; no approval or expiry policy was invented.
Parent full package: 220 tests passed across three suites; typecheck/build/lint
passed. Lint still warns about the installed parser's TypeScript support range.

[Canonicalization tests](../../Common.Fabric.Tests/Security/LickHmacTests.cs)
pin current .NET Unicode composition, order, duplicate-key and non-JSON behavior.
Parent full focused signer suite: 27 passed. These are characterization vectors,
not proof of Python interoperability: the Python middleware uses different
Unicode/duplicate-key serialization semantics. Changing those contracts requires
explicit compatibility review, not silently changing signature bytes.

### Remaining Decisions

Review anchors for proposals remain
[shared signer](../../Common.Fabric/Security/LickSigner.cs),
[LICK middleware](../../Common.Fabric/Middleware/LickAuthenticationMiddleware.cs),
[AgentApiKey handler](../../KoreNet.API/Auth/AgentApiKeyAuthenticationHandler.cs),
[executor receiver](../../Tools/runbook-executor/src/index.ts),
[Bob deployment](../../deploy/k8s/mcp-bob/deployment.yaml), and
[Bob first-deploy workflow](../../.github/workflows/mcp-bob-first-deploy.yml).
The optional disabled flag is valid producer output; conflict rejection remains
in place. Duplicate records are not evidence that an arbitrary tighter client
predicate is compatible.

Reuse Bob's current identity. Live rebinding still requires approved existing
certificate/key and token references, versions, issuer/audience/identity mapping,
trust direction, renewal owner and a governed configuration repair operation.
No credential values were requested or read for these reviews. No accounts,
grants, secret rotation, live bindings, deployment, commits or payments changed.

## Unresolved-Finding Repair Pass - 2026-09-14

Owner request: fix unresolved findings in parallel and repeat validation. Five
bounded agents handled session cleanup, posture lifecycle, scope/audit lifecycle,
manifest duplicates, and contract triage. The parent repaired a failing
cancellation case and the interceptor DI mismatch. This pass is not a claim
that every historical finding or production requirement is cleared.

### Verified Locally

- [Bob client](../../Tools/mcp-bob-server/src/executorClient.ts) now calls the
  installed SDK's terminateSession before client close and agent destruction.
  Each phase has a 30-second waiting budget, with a 90-second outer cleanup
  ceiling. Offline SDK session-deletion, failure/timeout, encrypted synthetic
  key rejection, and leaf-first chain tests passed: 57 package tests, build and
  lint (worker). SDK HTTP 405 handling and live deletion are not proof of actual
  remote resource release. UNKNOWN/no-retry and registry predicates remain.
- [Posture controller](../../KoreNet.API/Controllers/AgentPostureController.cs)
  supervises late response disposal and reports principalAmbiguous=true with
  principal=null when several authenticated identities contribute claims.
  Initial tests exposed cancellation-wrapped transport faults. The parent fixed
  classification by root exception, preserving quiet ordinary cancellation and
  sanitized auditing of real late faults. Full focused suite: 60 passed.
- [Control-plane transport](../../Tools/mcp-control-plane-server/src/index.ts)
  removes trailing slashes from its legacy URL-derived default scope and rejects
  explicitly blank scope before token acquisition. Explicit audience values and
  resource paths are preserved; the deployed Entra audience remains unverified.
  Audit publication receives an abort signal at five seconds; sender cleanup is
  independently attempted with a one-second waiting budget. Unconfirmed publish
  and cleanup are reported without asserting nondelivery or completed closure.
  New size/cancellation audit-envelope and overstated Content-Length tests pass.
  Parent full package: 236 passed; worker typecheck/build/lint passed.
- [Ingress manifest](../../deploy/k8s/mcp-ingresses.yaml) no longer contains
  repeated identical annotation keys. Worker duplicate-aware parsing passed all
  19 documents, and [PKI tests](../../tests/test_pki_manifests.py) passed 19 tests.
  Effective values and retained ordering were preserved; no manifest deployed.
- [Signing interceptor](../../Common.Fabric/Security/LickSigningInterceptor.cs)
  now depends on the registered ILickSigner interface. Parent interface-only DI
  test plus signer regressions passed: 28 tests. This changes neither signing
  bytes nor authority. Source callers constructing it with LickSigner remain
  compatible; compiled consumers require rebuilding after constructor changes.

### Still Requires Decisions or Live Evidence

1. Key configuration: approve rejecting empty selected/decoded HMAC keys, without
   falling through to another key. Specify Base64/raw modes for existing key
   references and the legacy auto-detection migration policy. Current keys were
   neither read nor rotated.
2. Signing wire contract: approve canonicalization version, signed timestamp
   evidence, route/body/nonce binding, legacy acceptance, and replay-store failure
   behavior. [Genesis consumer](../../Common.Fabric/Services/ComprehensiveGenesisRerunOrchestrator.cs)
   still signs ticks and returns a separately sampled completion time. Its
   real-world orchestration was not invoked. Cross-language Unicode/duplicate-key
   parity is not established by .NET characterization tests.
3. Agent identity and audit: identify the authenticated caller-to-agent mapping
   and permitted key resolver, plus supervised correlated audit ownership for the
   synchronous signer. Shared hub identity is not proof of a specific agent.
4. Existing Bob bindings: provide metadata-only existing certificate/key/token
   object references and versions, issuer/audience/subject mapping, client/server
   trust directions and renewal owner. Select the reviewed configuration repair
   operation; first-deploy's existing branch does not reapply configuration.

These are blockers, not failing tests that can be cleared by repeated retries.
No live credentials, key rotation, grants, signing-policy changes, deployments,
payments or commits were performed. Historic snapshots and earlier test totals
above remain historical rather than current completion evidence.

## Cleanup and Body-Verification Continuation - 2026-09-14

Five parallel assignments refreshed signing/integration blockers and implemented
three independent cleanup fixes. The parent added the body-verification repair.
Prior counts above describe prior source snapshots, not the following results.

- [Posture cleanup](../../KoreNet.API/Controllers/AgentPostureController.cs)
  attempts audit even when structured logging throws, bounds audit waiting, and
  observes late publication faults. Sanitized stderr is the last logging fallback;
  if every sink fails, no delivery is claimed. Parent focused tests: 67 passed,
  superseding the worker's cancelled builds.
- [Bob initialization](../../Tools/mcp-bob-server/src/executorClient.ts) now
  attempts terminate/close/destroy on initialization failure, not only normal
  cleanup. Session DELETE uses a fresh bounded cancellation signal after SDK
  abort. Original sanitized errors, registry semantics and UNKNOWN/no-retry are
  preserved. Worker focused tests: 40; full package: 59; build and lint passed.
  Session cleanup is attempted, not proof that a live receiver released resources.
- [Control-plane reads](../../Tools/mcp-control-plane-server/src/index.ts)
  cancel rejected and late response streams without buffering or awaiting a
  possibly stalled cancellation. Failures route sanitized correlated audit events.
  Worker full tests: 269; build/typecheck/lint passed. Lint retains the installed
  TypeScript/parser compatibility warning. Actual live cleanup is unverified.
- [LICK body reading](../../Common.Fabric/Middleware/LickAuthenticationMiddleware.cs)
  rewinds a buffered stream before reading, so an earlier reader cannot cause
  signature verification over only a suffix. Existing GET behavior is unchanged.
  [Regressions](../../Common.Fabric.Tests/Security/LickHmacTests.cs) verify complete
  body acceptance from zero/nonzero offsets, suffix rejection, and full downstream
  body availability. Parent signer/middleware suite: 31 passed.

Checked changed files have no editor diagnostics. No live endpoint, credential,
grant, deployment, payment, signing-format migration or commit was performed.
The key-policy, replay/canonicalization, per-agent mapping, Genesis timestamp
contract, and existing Bob binding metadata decisions in the preceding section
remain unresolved. A buffered rewind cannot recover bytes already discarded by
an upstream reader of a nonbuffered stream; buffering must precede such readers.

## Remaining Scope

Full cross-cluster promotion, remediation of every ingress finding, complete
service-local asset propagation, production AI connectivity, live portal
template convergence, and production deployment remain unverified/incomplete.
Internal module versions must follow their actual compatible release lineage;
7.7.7 is neither a universal minimum nor a maximum. A 15-minute recovery goal
requires predeployed validated tools and measured rehearsal; this work does not
assert that operational SLA has been achieved.

## Rail Image Candidate - 2026-09-12

This dated update supersedes the opening no-image-published statement for the
KORS candidate only. It does not change Bob or production deployment status.

- Source: `42c21d2ce5f57b7c7cc89a202963409cf4d909f4`, exported with `git archive`
  into an isolated build context containing the committed KORS dependency set.
  Concurrent working-tree changes were not included.
- ACR run: `df67w`, status `Succeeded`, Linux/amd64; finished
  `2026-09-12T00:27:57.146029+00:00`.
- Candidate tag: `korenetsacr.azurecr.io/kors-golive:rail-read-42c21d2ce5-candidate`.
- Immutable image:
  `korenetsacr.azurecr.io/kors-golive@sha256:1c96ee6b6d2dc1eeff1a860dd831e20b931252ffb8247a99bb5a3e27a3f0d67f`.
  An independent ACR repository read confirmed this digest after the build.
- Isolated rail component suite: 69 passed, zero failed.
- Isolated full KORS suite: 27 passed, one failed. The failing
  `GlobalEvidenceVerificationTests.VerifyGlobalOrchestration_returns_503_when_totals_do_not_match`
  expects `Expected 38 orchestrations`; the controller returned
  `Expected 40 orchestrations but received 37.` The expected HTTP 503 and
  `IsVerified=false` assertions passed before that message assertion failed.
  Neither rail repair commit changed this controller or test. Do not change the
  expected count merely to make the release green; establish the intended
  orchestration contract separately.
- Promotion status: **BLOCKED** by the full-host test failure and the outstanding
  reviewed immutable release revision / bound rollout approval. No manifest pin,
  Argo revision, workload, payment or settlement state was changed.
- Container runtime smoke and authenticated bank connectivity are **NOT VERIFIED**.
  A successful image build is not production readiness.

Reproduce the tests from the committed snapshot:

```powershell
dotnet test MessagingRail.Adapters.Module.Tests/MessagingRail.Adapters.Module.Tests.csproj --configuration Release
dotnet test KORS.GoLive.Module.Tests/KORS.GoLive.Module.Tests.csproj --configuration Release
```