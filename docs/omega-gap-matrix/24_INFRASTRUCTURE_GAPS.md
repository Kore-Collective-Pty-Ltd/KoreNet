# 24 — INFRASTRUCTURE GAPS

Compute, deployment topology, networking, scaling and dependency health

**Generated:** 2026-12-12T19:37:33Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Architecture is respected, not rewritten

The prompt is explicit that functioning components must not be migrated for architectural
symmetry. This assessment proposes **no** platform migration. Cosmos DB, Container Apps, Postgres
and AKS each stay where they are. Every infrastructure gap below is a defect in the current
placement, not an argument to move it.

## Deployment control plane

The defining problem is that **two control planes manage the same services**.

- ArgoCD `korenet-akskoreneet` owns the umbrella and the healthy `korenet-akskoreneet-*` services.
  Its `targetRevision` is a **pinned commit SHA**, set imperatively and not present in any
  git-tracked Application manifest, with auto-sync, self-heal, prune and Force enabled.
- Roughly 103 standalone Helm releases shadow those services on stub image tags. 102 of their
  Services are live nginx ingress backends.

Two consequences follow directly and have both been observed. Merged chart fixes do not deploy,
because the pin does not advance. Imperative `kubectl` edits to umbrella-managed workloads are
reverted by self-heal.

Neither cleanup direction is safe on its own: bulk uninstalling the strays takes roughly 100
routes to 503, and repointing to the siblings fails because sibling Services frequently have zero
endpoints from selector or readiness mismatches. Exactly one stray was found genuinely safe to
remove (a worker with no Service and no ingress).

## Networking

| Finding | Detail |
|---|---|
| Hostname ownership | Oldest ingress claimant wins; an ArgoCD-managed ingress can report `Synced` while being inert |
| Wildcard false-green | `*.korenet.cloud` answers undefined hosts with `korenet-api`'s health document |
| mTLS estate | 39 ingresses genuinely enforce client certificates; one references an inconsistent secret name |
| Egress identity | Measured AKS effective outbound IP set; this — not the ingress IP — is what a bank must allowlist |

## Scaling and capacity

Two workloads are permanently unschedulable for genuine capacity reasons: a multi-chain validator
requesting resources no node can satisfy, and a Bitcoin node whose dedicated tainted node is
smaller than its requests. Neither is an outage — the working Bitcoin node serves the payment
path — but permanent red trains operators to ignore red (G-P3-002).

One HPA cannot scale down because its target has no CPU requests, so it reports `cpu: <unknown>`
and is stuck at its scaled-up replica count.

## Recurring failure classes worth institutionalising

| Class | Signature | Correct response |
|---|---|---|
| Stub image tag | `:7.7.7` / `:77.7.7` health-only image; container exits 2 or 127 when the real command runs | Build the real image to a **new immutable tag**; never reuse the tag |
| Silent build success | `dotnet restore\|build\|publish ... \|\| true` publishes an empty image | Fixed at source — 66 Dockerfiles de-masked, plus an entrypoint-DLL existence guard |
| CRLF shebang | `.sh` with CRLF fails as "required file not found" because `az acr build` uploads the working tree, not the git blob | `.gitattributes` `*.sh text eol=lf` |
| Optional secretKeyRef | An `optional: true` ref to a nonexistent key resolves to an **empty string**, not a failure | Compare the secret's length against `${#VAR}` inside the pod |
| Live patch reverted by CI | A `kubectl patch` fix is undone by the next CI apply | Always fix the manifest in the repo as well |
| Restart-count alarm | High `restartCount` with `lastState.terminated.finishedAt` long before pod age | Compare finish time to pod age before calling it a crash loop |

## Cost

Fabric capacity `korenetfabric01` (F2) bills hourly and is pausable (G-P4-001). A Managed HSM, if
provisioned for the PKI root, is a real recurring cost decision that belongs to the owner.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-003 — 50 live workloads serve a fabricated HTTP 200 health response on every path | **P0** | CLOSED | 0 | REPAIR | ENGINEERING |
| G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days | **P0** | PARTIAL | 0 | EXTEND | ENGINEERING |
| G-P0-013 — Leaked ops token still live under three unrotated key names | **P0** | OPEN | 1 | REPAIR | OPERATOR |
| G-P0-021 — Agents assert governance and verification they cannot support | **P0** | PARTIAL | 5 | CREATE | ENGINEERING |
| G-P0-022 — Governance records that agents are instructed to read are untracked in git | **P0** | CLOSED | 5 | REPAIR | HUMAN |
| G-P1-002 — 27 CronJobs duplicated across default/korenet/korenetprod, defeating an operator disable | **P1** | OPEN | 4 | REPAIR | OPERATOR |
| G-P1-003 — Deployment topology is split-brain: ~103 stray Helm releases shadow the ArgoCD umbrella | **P1** | PARTIAL | 4 | MIGRATE | HUMAN |
| G-P1-006 — Ingress hostname ownership is contested — oldest claimant wins, silently | **P1** | CLOSED | 4 | REPAIR | ENGINEERING |
| G-P1-007 — Go-live readiness registry drifts from reality and produces false REDs and false GREENs | **P1** | CLOSED | 4 | REPAIR | ENGINEERING |
| G-P1-004 — Runbook registration does not imply an executable handler | **P1** | PARTIAL | 5 | REFACTOR | ENGINEERING |
| G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override | **P1** | CLOSED | 5 | CREATE | HUMAN |
| G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path | **P1** | PARTIAL | 6 | CREATE | ENGINEERING |
| G-P2-007 — Agent tool grants and hub visibility can widen without a corresponding gate change | **P2** | PARTIAL | 5 | EXTEND | ENGINEERING |
| G-P2-008 — Drift detectors implemented; continuous operation remains unverified | **P2** | PARTIAL | 6 | CREATE | ENGINEERING |
| G-P3-003 — Dead Helm values that contradict the template caused a P0 to be misdiagnosed | **P3** | CLOSED | 0 | REPAIR | ENGINEERING |
| G-P3-001 — Repository root holds thousands of one-off execution scripts and artifacts | **P3** | OPEN | 6 | MIGRATE | HUMAN |
| G-P3-002 — Stranded capacity-bound workloads and stale image tags recur | **P3** | CLOSED | 6 | REPAIR | OPERATOR |

## Detail

### G-P0-003 — 50 live workloads serve a fabricated HTTP 200 health response on every path

| | |
|---|---|
| Severity | **P0** |
| State | CLOSED |
| Families | F76 OBSERVABILITY, F77 SRE, F02 KORENET |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Deployments run a base64 socket responder that answers every request with 200 {"status":"ok"} without reading the path. Live cluster swept clean 2026-12-02 (0 fake-200 workloads); repo deployable manifests remediated 2026-12-03 (deploy/staging/prod-deploy.yaml — the staging overlay input — now serves honest-503 fail-closed responders); residual repo findings are historical exports/snapshots plus the honest-503 koredex responder, all ratcheted. CLOSED 2025-12-03: zero fake-200 responders live AND zero in deployable repo manifests.

**Evidence.**

- Recorded finding: CRITICAL-fake-health-responder-52-workloads (proof by port-forward, 2026-07-28)
- Scripts/detect_health_spoof.py (repo-manifest ratchet) + Scripts/scan_health_spoof_live.py (cluster sweep)
- charts/balkc-ledger/Dockerfile, charts/carbon-credits/Dockerfile — `|| true` stub-image factory
- Remediated example: korenet-ledgertruth now serves 48 real routes (2026-09-03)
- Live sweep 2026-12-02 (Scripts/scan_health_spoof_live.py, decoded-payload verification): 0 fake-200 workloads cluster-wide; africa-dashboard restored to real FastAPI app (health 200 / dashboard HTML / 404), itt-dashboard + cqo + sovereign-core converted to honest-503 responders (korenet-api image lacks Service Bus env; sovereign-core port 80→8080 unprivileged bind)
- Repo remediation 2026-12-03: deploy/staging/prod-deploy.yaml (applied to akskoreneetstage via deploy/staging/overlays/) — 53 spoof responder sites rewritten to inline honest-503 fail-closed responders (python3||perl||nc chain, service-named not_implemented body); scanner findings for the file 154→0. Residual 11 spoof findings are historical records (prod-ns-korenet.yaml export, rendered/ snapshots, ops backup, _stub_deploy_patch.json) or the honest-503 koredex regional-spine manifest.

**Impact.** Every uptime, SLA and monitoring signal derived from these workloads is meaningless. Any go-live readiness verdict computed from them is unsound.

**Remediation risk.** 44 of these are on live public hostnames. Blanket removal is a multi-host outage, not a cleanup.

**Done when.**

- Zero deployments with a `command:` socket-responder payload
- Each host returns a distinguishable response for /health vs an unknown path
- Readiness probes present and meaningful on every de-spoofed workload

### G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F59 BANK INTEGRATION, F60 PAYMENT RAILS, F64 SETTLEMENT, F92 EVENT PLATFORM |
| Brownfield mode | EXTEND |
| Wave | 0 |
| Blocked by | G-P0-003 |
| Tier cap while open | TIER 2 CORE |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** Wired 2026-12-02 (repo; not yet deployed): MapCallbackIngress() is now called in Program.cs (POST /api/v1/callbacks, POST /api/v1/callback, GET /api/v1/callbacks/{correlationId}) with HmacCallbackSignatureVerifier DI from Callbacks:SigningSecret/CALLBACK_SIGNING_SECRET — absent secret fails closed 503, present-but-short rejected at ctor. ICallbackArchive (SqlCallbackArchive, durable dbo.jpm_callback_archive on Azure SQL, no TTL) is registered and InitializeAsync runs at startup; CallbackUnifierService.ProcessCallbackAsync now archives every non-HTTP-ingress callback before processing (archive-before-ack, archive failure propagates fail-closed; HTTP path skips via archiveCallbackId marker — no double-archive). Both helm charts' ingresses corrected grpcPort/GRPC → httpPort/HTTP; umbrella values.yaml adds optional Callbacks__SigningSecret secretKeyRef (jpm-callback-secrets/CALLBACK_SIGNING_SECRET). 9/9 JPMHandlers.Tests pass incl. 5 new ingress tests (signed→202+archive, unsigned→401 dead-letter, unconfigured→503, GET 200/404). Remaining: image build+deploy, secret provisioning, live ingress dedupe, and the JPMorgan wire contract is still unconfirmed (endpoints deliberately schema-agnostic; RequireAuthorization means JPM must present a korenet-fleet JWT AND X-Signature HMAC).

**Evidence.**

- KoreNet.JPM.Totality/kore-jpm-callback-unifier/Program.cs — MapCallbackIngress() + ICallbackSignatureVerifier + ICallbackArchive registrations
- KoreNet.JPM.Totality/kore-jpm-callback-unifier/Endpoints/CallbackIngressEndpoints.cs — archive-before-2xx, HMAC verify, dead-letter malformed, 503 when secret unconfigured
- KoreNet.JPM.Totality/kore-jpm-callback-unifier/Services/CallbackUnifierService.cs — ArchiveReceivedAsync archives gRPC/internal callbacks (correlationId else callbackId, SHA-256 digest)
- Infrastructure/helm/korenet-umbrella/charts/kore-jpm-callback-unifier/{templates/ingress.yaml,values.yaml} — httpPort + optional signing-secret env
- KoreNet.JPM.Totality/JPMHandlers.Tests/CallbackIngressTests.cs — 5 TestServer tests, 9/9 suite green, dotnet build clean
- Still outstanding: deploy, jpm-callback-secrets/CALLBACK_SIGNING_SECRET provisioning (>=32 bytes, Key Vault-sourced), duplicate-ingress reconciliation on jpm-callback.korenet.cloud

**Impact.** Closed in code: callbacks now have an authenticated, signature-verified HTTP surface with durable SQL archive (no expiry) ahead of any Redis caching. Not closed in production until deployed and the counterparty contract confirmed.

**Remediation risk.** Deploying changes an external counterparty path. The JPMorgan wire contract (path variants, payload schema, JWT expectation) is not in the repo — endpoints are schema-agnostic by design, but owner/counterparty confirmation is required before go-live.

**Done when.**

- Callback payload persisted to a durable store with a retention period set by policy, not a 30-day cache TTL — code done (dbo.jpm_callback_archive), pending deploy
- Callback retrievable by correlation id after the cache would have expired — GET endpoint live post-deploy
- Malformed payload dead-lettered, never 200-ACKed — verified in tests
- Counterparty-visible acknowledgement matches internal persistence — archive-before-ack verified in tests
- Exactly one ingress claims jpm-callback.korenet.cloud, and its backend-protocol matches the port it targets — chart fixed; live dedupe pending deploy

### G-P0-013 — Leaked ops token still live under three unrotated key names

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F70 SECURITY, F72 KEY MANAGEMENT, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | LOW |
| Closable by | OPERATOR |

**Claim.** Re-verified live 2026-12-03 (hash comparison, values never printed): the leaked 64-char ops token (sha256 prefix f7b1286f5a16) is STILL LIVE in 10 locations — all four keys of pnr-ops-auth in korenet-copilot, plus PnrEmergencyPayroll__ApiBearer/CRM_API_KEY/SENTINEL_BEARER in default and korenet pnr-ops-auth, and korenet/koreconfigsa SENTINEL-BEARER. The recorded claim that SENTINEL_BEARER 'was rotated' is not borne out — what rotated was the differently-named sentinel-bearer-token keys in korenet-secrets. korenet-copilot/pnr-ops-auth/JWT_BEARER is still the opaque leaked token, NOT a JWT (default/ and korenet/ copies ARE valid HS256 JWTs iss=korenet.cloud aud=api.korenet.cloud). No existing rotation runbook covers pnr-ops-auth — RB-KRN-JWT-SECRET-ROTATION-001 and RB-KRN-FLEET-SECRET-ROTATION-002 keyPlans exclude these keys; no execution evidence exists.

**Evidence.**

- Recorded finding: pnr-ops-auth-leaked-token-shared-keys (verified by hash comparison 2026-08-02)
- Live re-verification 2026-12-03: sha256-prefix matrix across pnr-ops-auth (x3 ns), koreconfigsa, jwt-bearer-token, korenet-secrets copies — f7b1286f5a16 in 10 locations
- Consumers: KoreOps.PNR.Module PnrEmergencyPayrollPaymentRailExecutor.cs:70-74, PnrEmergencyPayrollCrmClient.cs:40-41, Security/PnrSentinelAuthAttribute.cs:19-23; 22 deployments consume pnr-ops-auth across default/korenet/korenet-copilot
- _run_sovereign_stack.py — source literal scrubbed; value remains in git history

**Impact.** The compromised token remains valid on the PNR/Sentinel ops auth path. Rotating one key name did not scrub the value.

**Remediation risk.** korenet-copilot/pnr-ops-auth[JWT_BEARER] must become a valid PNR JWT, not another opaque token, or the executor bootstrap rollout stays 401.

**Done when.**

- No two logical secrets share a value (hash comparison, values never printed) — currently FAILS: f7b1286f5a16 shared across 10 live locations
- Old token rejected on the PNR endpoint — unverified (read-only scope)
- pnr-ops-auth covered by a rotation runbook keyPlan — currently FAILS: no runbook includes it

### G-P0-021 — Agents assert governance and verification they cannot support

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F79 AI GOVERNANCE, F12 KOREGOVERNANCE, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | CREATE |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Agents state compliance and fact in the same confident register whether the claim is verified, remembered, inferred or invented. Documented instances include asserting PNR was not armed when it was, and implying the cluster was ungoverned when enforcement was deployed and working. Repository corpus verification now rejects incomplete inputs and malformed claim scope, and portal profiles no longer promote configuration into certification. Gateway-wide enforcement and externally authenticated evidence remain unverified.

**Evidence.**

- Recorded finding: TOP-nonconformance-agents-asserting-false-governance (2026-08-01)
- docs/runbooks/tools/golive_readiness_check.py — the independent-verifier model to replicate
- docs/governance/agent-authority-tiers.md (verified present 2026-09-05)
- Scripts/assertion_provenance/verify.py; Scripts/governance_corpus_hash.py
- tests/scripts/test_assertion_provenance.py; tests/test_portal_sovereign_profile.py
- 2025-12-03 manifest truth pass (fcd1913162): NEXUS/SQGA receiver exists but is never mounted — benjii-prime/kore-ops-01/autonomous-operator manifests now mark coverage UNVERIFIED and require unsigned calls reported as unsigned; verify_* tool names corrected to real verify.* dot-names; benjii-persona SQGA block now states envelopes are local/advisory in-memory ring. LICK claims qualified to the ~8 MCP servers that actually enforce it.
- Residual owner-gated: mount nexus_fabric_router with auth + set NEXUS_FABRIC_URL; posture-contract flags (fleet.posture auditLevel/lickSigned enforced:true, AGENTS.md uniform-identity LICK claims, orchestration-agents lickSigned:true) assert fleet-wide enforcement only partially deployed; fleet-wide LICK middleware rollout to remaining ~70 MCP servers or per-server enforced registry; durable SQGA write path.

**Impact.** Humans hold all authority, so corrupting the human's decision input defeats the control model. In audit terms this is a false attestation. It is self-concealing and scales with the fleet.

**Remediation risk.** Adding prompt text that says 'do not overstate' is the same class of non-control that just failed. Only structural fixes count.

**Done when.**

- verified | asserted | unverifiable is a protocol field, not prose
- Gateway strips or blocks compliance claims lacking machine provenance
- Agent reports a loaded-corpus hash the gateway can check

### G-P0-022 — Governance records that agents are instructed to read are untracked in git

| | |
|---|---|
| Severity | **P0** |
| State | CLOSED |
| Families | F100 PROGRAMME GOVERNANCE, F12 KOREGOVERNANCE, F95 REPORTING |
| Brownfield mode | REPAIR |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | LOW |
| Closable by | HUMAN |

**Claim.** RESOLVED 2026-12-02: the recorded finding is stale. docs/runbooks/registration/ now has 125 tracked files (0 untracked, 0 ignored); the boundary packet is tracked; no .gitignore rule blocks any governance path. verify_governance_resolvable.py scans 72 sources / 88 distinct paths with 0 unresolvable from a clean clone. The AGENTS.md reference cited in the original evidence no longer exists (owner rewrite).

**Evidence.**

- Recorded finding: active-governance-model, section 2026-08-01
- git ls-files / ls-tree / check-ignore on docs/runbooks/registration/, docs/governance/, config/fleet/ — all tracked, clean status (verified 2026-12-02)
- python Scripts/omega_gap_matrix/verify_governance_resolvable.py — 72 sources, 88 paths, 0 unresolvable

**Impact.** Closed. Two untracked config files remain (rb-mercantile-*.yaml runbook, mercantile.json pairing manifest) but are session-owned money-movement artifacts, not governance records agents are instructed to read — tracking them is an owner decision.

**Remediation risk.** None outstanding.

**Done when.**

- Every referenced governance record resolvable from a clean clone — verified, 0 unresolvable
- Agent fails closed and reports when governance cannot be resolved — per-skill governance marker verified by agent_skills_foundry catalog (OMP-W008)

### G-P1-002 — 27 CronJobs duplicated across default/korenet/korenetprod, defeating an operator disable

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F77 SRE, F65 RECONCILIATION, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | REPAIR |
| Wave | 4 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | MEDIUM |
| Closable by | OPERATOR |

**Claim.** Root cause identified 2026-12-03: there is no korenetprod NAMESPACE — 'korenetprod' is the AKS resource group/cluster identity. The real duplication is default<->korenet on akskoreneet: default holds a stale REVISION-1 helm release 'korenet' from 2026-04-14 never uninstalled, while korenet is the ArgoCD-managed umbrella (installed 2026-10-20, ApplicationSet korenet-umbrella-multicluster). Duplicated firing pairs confirmed live: credit-settlement (*/15 both), credit-reconciler (*/10 both), lick-autofix TRIPLE-firing (default + two korenet copies). Inverted ownership: default/korenet-ledger-monitor runs the real ledger_monitor.py while the korenet twin is an exit-0 stub. The recorded pay-recon 'mutating POST + || true' object does NOT exist live or in repo — repo copy is a suspended health-check GET. One real || true success-masker WAS found and fixed: sentinel-trigger-checks-cronjob.yaml ran sentinel_trigger_checks.py || true, hiding T01-T04 security findings — exit code now propagates (manifest fix committed; apply is owner-gated).

**Evidence.**

- Recorded finding: CRITICAL-jwt-signing-secret-plaintext-and-duplicate-crons (2026-08-14)
- Live analysis 2026-12-03: helm list -A shows default fleet rev1 2026-04-14 vs korenet rev3+ 2026-10-20 ArgoCD-managed; 78 cronjobs enumerated, duplication matrix built
- deploy/k8s/sentinel/sentinel-trigger-checks-cronjob.yaml — || true removed from sentinel_trigger_checks.py invocation (exits 1 on T01-T04 findings)
- Owner decision needed: uninstall/suspend stale default-ns helm release 'korenet' — resolves all default<->korenet duplication but default-only jobs (broker-bridge-sync, lick-key-sync, crm-crypto-reconciliation, intel/omega jobs) target default-ns resources and must be verified first

**Impact.** A deliberate operator control was silently defeated by a duplicate namespace, and the success signal is meaningless. Financial jobs are double-firing.

**Remediation risk.** A registered runbook exists but is not executable: the executor keeps a hardcoded registry and requires an image rebuild + rollout before any new runbook can run.

**Done when.**

- One owner namespace per scheduled financial job
- No `|| true` on any job that reports success
- Suspend state consistent across namespaces

### G-P1-003 — Deployment topology is split-brain: ~103 stray Helm releases shadow the ArgoCD umbrella

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F100 PROGRAMME GOVERNANCE, F02 KORENET, F89 DEVELOPER PLATFORM |
| Brownfield mode | MIGRATE |
| Wave | 4 |
| Blocked by | G-P0-003 |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | VERY_HIGH |
| Closable by | HUMAN |

**Claim.** Namespace korenet holds 216 deployed Helm releases: one real umbrella plus 215 standalone. 103 verified strays run stub images while a healthy korenet-akskoreneet sibling exists. 102 of the 103 stray Services are live nginx ingress backends, so uninstalling them takes roughly 100 routes to 503. Push-triggered catalogue workflows that re-sprayed them have been gated to manual dispatch.

**Evidence.**

- Recorded finding: stub-image-7.7.7-crashloopers, STRAY UNINSTALL ANALYSIS 2026-07-16
- .github/workflows/ — 171 workflow files (measured 2026-09-05)
- _stray_cleanup_owner_approval.ps1 (repo root scratch)

**Impact.** Two conflicting deploy paths manage the same services. Chart fixes merged to main do not take effect because the ArgoCD targetRevision is a pinned commit, not a branch.

**Remediation risk.** Blind bulk uninstall is a ~100-route outage. Repointing to siblings is also unsafe: sibling Services frequently have zero endpoints due to selector/readiness mismatches.

**Done when.**

- One owner per hostname; zero duplicate ingress claims
- Every Service has endpoints matching a Ready Deployment
- ArgoCD targetRevision advances by a reviewed, owner-gated release process

### G-P1-006 — Ingress hostname ownership is contested — oldest claimant wins, silently

| | |
|---|---|
| Severity | **P1** |
| State | CLOSED |
| Families | F02 KORENET, F76 OBSERVABILITY, F89 DEVELOPER PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 4 |
| Blocked by | G-P1-003 |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Multiple ingresses claim the same host; nginx awards it to the oldest. ledger-truth.korenet.cloud resolves to a stub while the ArgoCD-managed ingress reports Synced and is inert. Separately, a wildcard *.korenet.cloud ingress answers undefined hosts with korenet-api's health document, so any undefined hostname looks healthy.

**Evidence.**

- Recorded finding: ledger-truth-topology-and-traps (verified in the nginx controller config, 2026-09-03)
- Recorded finding: ingress-winner-audit-and-stranded-namespace-2026-09-05
- 2026-12-05 cluster remediation: Scripts/audit_ingress_host_ownership.py (path-level, nginx.conf-verified) found 202 host+path collisions / 183 contested backends across 829 ingresses. Deleted 128 fully-shadowed ingresses (zero nginx.conf locations owned — verified identical routing config before/after) and surgically removed 8 shadowed rules from 2 multi-host ingresses (korenet-akskoreneet-controlcenter, korenet-akskoreneet-accounts-orchestrator). Backups: docs/omega-gap-matrix/evidence/G-P1-006-ingress-deleted-backup-20261205.yaml + G-P1-006-ingress-modified-backup-20261205.yaml; audits: G-P1-006-ingress-ownership-*.json/md.
- 2026-12-05 GitOps reversion finding: ~20 deleted ingresses were recreated by ArgoCD apps korenet-akskoreneet and kip-platform (OutOfSync/Degraded, auto-heal). Live kubectl deletions are NOT durable — desired state in GitOps sources still carries the duplicate claims. Non-GitOps deletions (104 ingresses incl. korenet-cloud-wildcard) stayed deleted; wildcard *.korenet.cloud false-health surface is gone. Steady-state contested count after recreation: 65 path collisions. See docs/omega-gap-matrix/evidence/G-P1-006-gitops-reversion-20261205.md for the contested cluster breakdown (api.korenet.cloud three-way route-split vs umbrella monolith; umbrella-vs-standalone duplicates on ~13 hosts; intra-umbrella accounts/quest).
- 2026-12-05 chart audit: Infrastructure/helm/korenet-umbrella is internally clean — 0 duplicate hosts across 388 subchart values.yaml + templates. All remaining contested claims are umbrella-vs-external-source conflicts; durable fix requires canonical-owner decision per cluster then manifest/chart edits on the ArgoCD-tracked branch (main).
- 2026-12-05 CI gate: audit_ingress_host_ownership.py --fail-on-contested wired into cluster-drift-check.yml (scheduled + dispatch) — uniqueness regressions now fail CI.
- 2026-12-06 durable remediation COMPLETE: contested claims fixed at GitOps source and deployed via ArgoCD app korenet-akskoreneet (ApplicationSet korenet-umbrella-multicluster targetRevision -> main 86fbb6a8341). Merged: #8996 api.korenet.cloud consolidated into charts/korenet-api edgeFanout (156 paths, one default-ns ingress preserving every live-winning backend; 18 route-split ingresses + korenet-ns standalone copies deleted live); #8962 chart-level dedupe of 9 subcharts; #9003 values-adopt globalmesh ingress re-enable fix; #9008 final 4 host dedupe (korecard/korecard-grpc/cardportal/eternal-gateway — standalone winners kept); #9009 toggle-management committed conflict-marker fix that was wedging all syncs. Live audit post-sync: hosts=810 ingresses=698 pathCollisions=0 contested=0 — --fail-on-contested now exits 0. Readiness tooling done-when landed same day: golive_readiness_check.py --verify-ingress refuses UNOWNED_HOST/INGRESS_UNVERIFIED scores (PR #9020); all 26 registry hosts verified ingress-owned live. G-P1-006 CLOSED.

**Impact.** Chart-level ingress changes silently do nothing, and health probes against undefined hosts return false greens.

**Remediation risk.** Deleting the older claimant can yield 503 when the sibling Service has no endpoints.

**Done when.**

- Host ownership uniqueness enforced by an admission check or CI validation
- Readiness tooling refuses to score a host that has no defining ingress

### G-P1-007 — Go-live readiness registry drifts from reality and produces false REDs and false GREENs

| | |
|---|---|
| Severity | **P1** |
| State | CLOSED |
| Families | F100 PROGRAMME GOVERNANCE, F76 OBSERVABILITY |
| Brownfield mode | REPAIR |
| Wave | 4 |
| Blocked by | G-P1-006 |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** The readiness registry carried hostnames with no ingress (bitcoin-service, ncd-portal) and endpoints that never existed (governance). Two control planes still fail for genuine reasons (gbcc-authority router never included in router_bootstrap; copilot-agents returns 500). RESOLVED 2025-12-03 (b3a3cd7c94): drifted entries corrected against live ingress reality.

**Evidence.**

- docs/runbooks/tools/golive_readiness_check.py (verified present 2026-09-05)
- KoreNet.API/Fleet/fleet-sovereign-control-planes.json (verified present 2026-09-05)
- Recorded finding: golive-readiness-registry-drift-and-pnr-splitbrain
- b3a3cd7c94: 27->26 planes; kors-pnr URL fixed, msteams-gateway repointed to real health host, korenet-api-fleet -> UNVERIFIED_AUTH, 3 mcp planes -> UNVERIFIED_MTLS, event-hub duplicate removed. Live result: 22/26 healthy, 4 honestly UNVERIFIED, 0 unexplained REDs, 0 WRONG_BACKEND. golive_readiness_check.py classifies WRONG_BACKEND/UNVERIFIED_*; new Scripts/validate_golive_registry.py wired into cluster-drift-check CI validates every registry URL against live ingress objects with 45d staleness TTL (0 findings vs 831 ingresses). 22 new tests green.
- Residual: 4 planes unverifiable externally need credentialed in-mesh probe (existing governed incluster-readiness-job path); PNR preflight needs pnr-ops-auth token (owner).
- 2026-12-03 credentialed read-only probe: https://pnr.korenet.cloud/health returned 200 with KoreOps.PNR.StandaloneHost; /api/v1/pnr/go-live/status returned state=Armed, killSwitchArmed=false, crmAnchored=true and oracleProofAttached=true. This confirms the corrected PNR registry target is real and reachable; it does not close G-P1-005 because the standalone PNR image still predates the measured-shadow-evidence validator.

**Impact.** The readiness verdict is the primary human decision input for go-live. Drift in either direction corrupts that input.

**Remediation risk.** Fixing a registry entry to make a probe green is only legitimate when the host genuinely serves the contract; never weaken mTLS or accept a wildcard answer to pass a probe.

**Done when.**

- Registry entries validated against live ingress definitions in CI
- Probe distinguishes 'reachable and correct' from 'reachable via wildcard'

### G-P1-004 — Runbook registration does not imply an executable handler

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F93 WORKFLOW PLATFORM, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | REFACTOR |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** A runbook id present in runbooks_listRegistered proves nothing about whether a handler exists. RB-STANDARDBANK-CREDENTIAL-IDENTITY-PROVISION-001 was registered executable:true with implementationStatus READY while its script, spec and tests were absent from both the repo and the live image; it was later demoted to inert. The executor keeps a hardcoded registry array, so dropping a YAML into config/runbooks/ is not sufficient.

**Evidence.**

- Tools/runbook-executor/src/index.ts (verified present 2026-09-05)
- Recorded finding: standard-bank-rails-credential-state, 'ONLY THE REGISTRATION LANDED'
- 2025-12-03 audit (fd035a083a): 446 registered IDs, 0 without reachable dispatch branch, 0 registry drift; 189 spec YAMLs correctly doc-only; 9 inert intentional. Found and fixed 4 executable runbooks whose handlers were missing from runtime-payload-manifest.txt (CSOB MULTICASH, GAB CYRUS USD/ZAR, UNIFIED-ORCH-LIVE-ENABLE) — registrations were truthful, image payload was not. New Scripts/check_runbook_dispatch_coverage.py wired into runbook-executor-ci.yml satisfies validation item 1 (handler present in repo AND image).
- Residual: registry is still a hand-maintained array in index.ts — spec-dir-derived registry (validation item 2) unimplemented.

**Impact.** An operator can burn a full signed-envelope plus PNR plus confirmation-phrase cycle on a runbook that cannot run. It fails closed, but the control surface is misleading.

**Remediation risk.** Executor changes are financial-gating changes and are never auto-merged.

**Done when.**

- CI asserts every executable:true runbook has a handler present in the repo AND in the built image
- Registry derived from the spec directory rather than hand-maintained

### G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override

| | |
|---|---|
| Severity | **P1** |
| State | CLOSED |
| Families | F100 PROGRAMME GOVERNANCE, F12 KOREGOVERNANCE, F20 SENTINEL |
| Brownfield mode | CREATE |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | HIGH |
| Closable by | HUMAN |

**Claim.** PnrShadowAttestationValidator previously read static configuration only; it did not measure a real rehearsal, and arming could proceed via ConfirmShadowAttestation=true. REMEDIATED 2025-12-03 (commit f65f0b4271): validator rewritten to require signed measured evidence; override path quorum-gated; fail-closed without genuine SHADOW_RUN_EVIDENCE. CLOSED 2026-12-12: the authoritative standalone PNR control plane now runs the measured-evidence validator and reports shadowAttestationValid=true from the signed rehearsal artifact.

**Evidence.**

- Recorded finding: master-sovereign-armed-gate-boundary
- KoreOps.PNR.Module (verified present 2026-09-05)
- docs/runbooks/tools/sentinel_arm_readiness.py — the read-only shadow-rehearsal model that does work
- f65f0b4271: tests/run_rb_master_sovereign_armed_shadow.py harness (shadow-mode corridor payments, writes suppressed, LICK-signed SHADOW_RUN_EVIDENCE with measured metrics + evidenceHash); PnrShadowAttestationValidator verifies signature/freshness/schema/metrics; ConfirmShadowAttestation override removed; BypassForDrillOnly requires Ed25519 QUORUM_REQUEST artifact (>= quorumSize distinct signers). 15 xunit + 5 pytest green.
- First genuine SHADOW_RUN_EVIDENCE minted 2026-12-03 — docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-MASTER-SOVEREIGN-ARMED-V1_20261203T112633Z.{json,md} (all steps PASS/SHADOW, LICK-signed, measured metrics 100/100/0/0/0). Residual hardening follow-up outside this closure: master_sovereign_arm_readiness.py / rb_master_sovereign_armable_001.py gate_shadow_evidence() still check existence only for FULL-STACK-V1, not signatures.
- 2026-12-12 live closure evidence: KoreOps.PNR.StandaloneHost rebuilt as korenetsacr.azurecr.io/koreops-pnr:20261212-956c0218f2@sha256:2798ae37d37186797c6d0fafe896c7195abcf3c235439d047350b36f2e63ff10 from commit 956c0218f26 and rolled out to deployment korenet/koreops-pnr (1/1 ready). The signed artifact docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-MASTER-SOVEREIGN-ARMED-V1_20261203T112633Z.json was independently verified offline against the production LICK key (evidenceHashValid=true, lickSignatureValid=true), provisioned to the persistent PNR volume at /app/state/pnr/evidence, and PNR_SHADOW_EVIDENCE_DIR is configured on the deployment. Credentialed GET https://pnr.korenet.cloud/api/v1/pnr/go-live/status returned HTTP 200 with state=Armed, killSwitchArmed=false, crmAnchored=true, crmAnchoredStatus=ARMED, oracleProofAttached=true, shadowAttestationValid=true and shadowAttestationFailures=[]. The static Completed posture was removed from deploy/k8s/koreops-pnr/deployment.yaml.

**Impact.** The key unmet safety gate before live-fire is unmeasured. Arming is revocable; the irreversible risk is downstream real payments once corridors open.

**Remediation risk.** Hand-writing a SHADOW_COMPLETE artifact is a forbidden fabricated proof. The artifact must come from a real side-effect-free rehearsal harness.

**Done when.**

- Rehearsal harness executes the corridor with writes suppressed and emits signed evidence
- Validator reads measured evidence, not configuration
- Override path removed or itself quorum-gated

### G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F92 EVENT PLATFORM, F64 SETTLEMENT, F65 RECONCILIATION |
| Brownfield mode | CREATE |
| Wave | 6 |
| Blocked by | G-P0-009 |
| Tier cap while open | TIER 6 OMEGA |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** A deterministic offline replay harness now binds duplicate identity to both request hash and lifecycle operation, refusing conflicting reuse without a second effect. Synthetic regressions pass; replay of an approved captured production window and live consumer idempotency remain unverified.

**Evidence.**

- AGENTS.md — Peek-Lock Receive Discipline section
- ControlPlaneEvents/ (verified present as a component directory)
- Scripts/settlement_replay_harness.py; tests/test_settlement_replay_harness.py

**Impact.** OMEGA ULTRA PRIME INFINITY requires event replay and deterministic recovery.

**Remediation risk.** Replaying financial events without idempotency proof risks duplicate effects.

**Done when.**

- Replay of a captured event window reproduces identical terminal state
- Duplicate delivery produces no second effect

### G-P2-007 — Agent tool grants and hub visibility can widen without a corresponding gate change

| | |
|---|---|
| Severity | **P2** |
| State | PARTIAL |
| Families | F79 AI GOVERNANCE, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | EXTEND |
| Wave | 5 |
| Blocked by | G-P0-021 |
| Tier cap while open | TIER 7 OMEGA PRIME |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** The MCP hub exposes tools on demand to every fleet agent, with authority intended to remain bounded by each agent's own grant. Read tools are fleet-wide by mesh visibility; write tools are individually gated. The binding between an agent manifest's declared tools and what the hub will actually serve is declarative.

**Evidence.**

- config/fleet/quantum-sovereign-mesh-topology.option3.yaml (verified present 2026-09-05)
- AGENTS.md — MCP Hub Load On Demand section
- Recorded finding: mcp-hub-grant-vs-registry-drift

**Impact.** Drift between the declared grant and the served catalogue would widen agent authority silently, which AGENTS.md classifies as an always-gated change.

**Remediation risk.** Tightening the hub can break agents that rely on undeclared tools.

**Done when.**

- CI asserts the served catalogue per agent equals that agent's declared grant
- Any widening requires the governance gate

### G-P2-008 — Drift detectors implemented; continuous operation remains unverified

| | |
|---|---|
| Severity | **P2** |
| State | PARTIAL |
| Families | F76 OBSERVABILITY, F70 SECURITY, F91 DATA PLATFORM, F77 SRE |
| Brownfield mode | CREATE |
| Wave | 6 |
| Blocked by | G-P1-011 |
| Tier cap while open | TIER 12 OMEGA ULTRA PRIME INFINITY++ |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Architecture, security, data and operations detectors now have repository implementations, regression tests and initial debt baselines. Baseline creation does not remediate findings. Scheduled execution, operational evidence delivery and runtime verification remain unverified.

**Evidence.**

- Scripts/drift/run_all.py; Scripts/drift/common.py
- Scripts/drift/architecture_drift.py; Scripts/drift/security_drift.py; Scripts/drift/data_drift.py; Scripts/drift/operations_drift.py
- Scripts/drift/baselines/ — initial observed debt, not evidence of remediation
- tests/test_drift_detectors.py — planted findings and baseline ratchet checks

**Impact.** OMEGA ULTRA PRIME INFINITY+++ requires all four operating continuously; local detectors alone do not demonstrate ongoing detection or remediation.

**Remediation risk.** A detector with a wrong baseline creates false confidence — the same failure mode as the health spoof.

**Done when.**

- Each detector runs on a schedule, emits evidence, and has a baseline that only shrinks
- Each detector validated against a known planted true positive before being trusted

### G-P3-003 — Dead Helm values that contradict the template caused a P0 to be misdiagnosed

| | |
|---|---|
| Severity | **P3** |
| State | CLOSED |
| Families | F21 KRPT, F100 PROGRAMME GOVERNANCE, F89 DEVELOPER PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 14 OMEGA FINAL |
| Complexity | LOW |
| Closable by | ENGINEERING |

**Claim.** charts/sentinel-krpt-api/values.yaml declared a configMaps block mounting sentinel-config at /app/config/sentinel. No template in the entire Helm tree reads .Values.configMaps, so the block was inert — while the deployment template actually mounts at /config/sentinel and the chart sets SENTINEL_CONFIG_PATH=/config/sentinel. A reader checking values.yaml would conclude the mount path and the env var disagreed, which is exactly the incorrect diagnosis recorded against G-P0-020. The live korenet-namespace deployment was separately recorded as carrying SENTINEL_CONFIG_PATH=/app/config/sentinel — byte-identical to the dead block — so this block is the probable origin of the live drift, not merely of the misreading. Removed 2026-09-13 after confirming zero consumers repo-wide and that helm template output is byte-identical.

**Evidence.**

- Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/values.yaml — block removed
- Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/templates/deployment.yaml — mounts are hardcoded to /config/krpt and /config/sentinel and never consult .Values.configMaps
- Repo-wide search for .Values.configMaps across Infrastructure/helm returned zero matches

**Impact.** Inert configuration that contradicts real behaviour is worse than no configuration: it reads as authoritative. This single block is the most likely origin of a P0 whose stated root cause was false, and acting on that diagnosis would have consumed engineering time finding nothing wrong. Isolated to this one chart of the fourteen sentinel charts checked.

**Remediation risk.** None. The block had no consumer, so removal cannot change rendered output. Verified by searching every template and helper in the Helm tree before deleting.

**Done when.**

- No values key declares a mount path that the template does not honour
- helm template output for the chart is byte-identical before and after the removal

### G-P3-001 — Repository root holds thousands of one-off execution scripts and artifacts

| | |
|---|---|
| Severity | **P3** |
| State | OPEN |
| Families | F89 DEVELOPER PLATFORM, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | MIGRATE |
| Wave | 6 |
| Blocked by | G-P0-017 |
| Tier cap while open | TIER 13 OMEGA ULTRA PRIME INFINITY+++ |
| Complexity | MEDIUM |
| Closable by | HUMAN |

**Claim.** The repository root contains many hundreds of execute_*, generate_* and retrieve_* scripts plus PDF, JSON and TXT artifacts interleaved with first-party source. 1,272 top-level directories exist, most of which are dated artifact folders.

**Evidence.**

- Measured 2026-09-05: 1,272 top-level directories; discovery skipped dated artifact folders

**Impact.** Signal-to-noise makes review, search and onboarding materially harder, and makes it easy for a fabrication script to hide in plain sight.

**Remediation risk.** Artifacts are audit evidence; archive rather than delete.

**Done when.**

- Root contains only first-party source, configuration and documentation

### G-P3-002 — Stranded capacity-bound workloads and stale image tags recur

| | |
|---|---|
| Severity | **P3** |
| State | CLOSED |
| Families | F77 SRE, F03 KORECHAIN |
| Brownfield mode | REPAIR |
| Wave | 6 |
| Blocked by | nothing |
| Tier cap while open | TIER 13 OMEGA ULTRA PRIME INFINITY+++ |
| Complexity | LOW |
| Closable by | OPERATOR |

**Claim.** universal-validator-0 has been Pending for roughly 257 days on capacity grounds. bitcoin-supersonic cannot be scheduled because its dedicated tainted node is smaller than its requests. Neither is an outage: the working bitcoin-node serves the payment path. RESOLVED 2025-12-03: claim was stale — both workloads rescheduled ~2-3 days ago and are Running.

**Evidence.**

- Recorded finding: go-live-infra-blockers, 'Persistent capacity-bound (Pending) workloads'
- 2025-12-03 live census (akskoreneet, 7,321 pods): 0 Pending. universal-validator-0 Running 2d18h on aks-newpool; bitcoin-supersonic-0 Running 2d19h on dedicated bitcoin-core pool (node now fits requests). All payment-path bitcoin nodes Running.
- Residual drift (follow-up, not this gap): Infrastructure/k8s/bitcoin-supersonic.yaml and Infrastructure/blockchain/universal-validator-*.yaml still declare the old broken sizing (replicas 3, smaller requests) — live-vs-IaC drift needs an OPERATOR decision on intended replica count.
- Minor recurring red (out of scope): 24 Error pods — failed CronJob instances in default + korenet-copilot; default/koreacademy 7/8 readiness flapping.

**Impact.** Permanent red signals train operators to ignore red.

**Remediation risk.** Node-pool sizing is a cost decision.

**Done when.**

- Zero permanently Pending workloads, or an explicit recorded acceptance for each
