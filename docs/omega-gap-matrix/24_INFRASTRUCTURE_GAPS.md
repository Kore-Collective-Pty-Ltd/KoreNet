# 24 — INFRASTRUCTURE GAPS

Compute, deployment topology, networking, scaling and dependency health

**Generated:** 2026-09-13T02:35:05Z  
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
| G-P0-003 — 50 live workloads serve a fabricated HTTP 200 health response on every path | **P0** | PARTIAL | 0 | REPAIR | ENGINEERING |
| G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days | **P0** | OPEN | 0 | EXTEND | ENGINEERING |
| G-P0-013 — Leaked ops token still live under three unrotated key names | **P0** | OPEN | 1 | REPAIR | OPERATOR |
| G-P0-021 — Agents assert governance and verification they cannot support | **P0** | PARTIAL | 5 | CREATE | ENGINEERING |
| G-P0-022 — Governance records that agents are instructed to read are untracked in git | **P0** | OPEN | 5 | REPAIR | HUMAN |
| G-P1-002 — 27 CronJobs duplicated across default/korenet/korenetprod, defeating an operator disable | **P1** | OPEN | 4 | REPAIR | OPERATOR |
| G-P1-003 — Deployment topology is split-brain: ~103 stray Helm releases shadow the ArgoCD umbrella | **P1** | PARTIAL | 4 | MIGRATE | HUMAN |
| G-P1-006 — Ingress hostname ownership is contested — oldest claimant wins, silently | **P1** | PARTIAL | 4 | REPAIR | ENGINEERING |
| G-P1-007 — Go-live readiness registry drifts from reality and produces false REDs and false GREENs | **P1** | PARTIAL | 4 | REPAIR | ENGINEERING |
| G-P1-004 — Runbook registration does not imply an executable handler | **P1** | PARTIAL | 5 | REFACTOR | ENGINEERING |
| G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override | **P1** | OPEN | 5 | CREATE | HUMAN |
| G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path | **P1** | PARTIAL | 6 | CREATE | ENGINEERING |
| G-P2-007 — Agent tool grants and hub visibility can widen without a corresponding gate change | **P2** | PARTIAL | 5 | EXTEND | ENGINEERING |
| G-P2-008 — Drift detectors implemented; continuous operation remains unverified | **P2** | PARTIAL | 6 | CREATE | ENGINEERING |
| G-P3-003 — Dead Helm values that contradict the template caused a P0 to be misdiagnosed | **P3** | CLOSED | 0 | REPAIR | ENGINEERING |
| G-P3-001 — Repository root holds thousands of one-off execution scripts and artifacts | **P3** | OPEN | 6 | MIGRATE | HUMAN |
| G-P3-002 — Stranded capacity-bound workloads and stale image tags recur | **P3** | OPEN | 6 | REPAIR | OPERATOR |

## Detail

### G-P0-003 — 50 live workloads serve a fabricated HTTP 200 health response on every path

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F76 OBSERVABILITY, F77 SRE, F02 KORENET |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Deployments run a base64 socket responder that answers every request with 200 {"status":"ok"} without reading the path. 50 pure spoofers plus 2 mixed. 18 with genuinely no implementation were converted to an honest 503; the remainder were not.

**Evidence.**

- Recorded finding: CRITICAL-fake-health-responder-52-workloads (proof by port-forward, 2026-07-28)
- _scan_health_spoof.py, _health_spoof_report.json, _spoof_blast_radius.py (repo root)
- charts/balkc-ledger/Dockerfile, charts/carbon-credits/Dockerfile — `|| true` stub-image factory
- Remediated example: korenet-ledgertruth now serves 48 real routes (2026-09-03)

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
| State | OPEN |
| Families | F59 BANK INTEGRATION, F60 PAYMENT RAILS, F64 SETTLEMENT, F92 EVENT PLATFORM |
| Brownfield mode | EXTEND |
| Wave | 0 |
| Blocked by | G-P0-003 |
| Tier cap while open | TIER 2 CORE |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** The originally recorded defect — a fake responder returning 200 {"status":"ok"} on every path while discarding the body — is no longer present. default/kore-jpm-callback-unifier runs the real ASP.NET Core service (image jwt-failclosed-20260731-1551, 3/3 ready) behind a zero-trust ingress auth-url, and every unauthenticated path now returns 401 from nginx. Two defects remain. First, the service defines no HTTP POST route at all: Program.cs calls MapControllers() but the project has no controllers and no MapPost, so the only HTTP surface is MapGet("/"), /health and Swagger. An authenticated POST to /api/v1/callback reaches a 404, not a handler; inbound callbacks are accepted only over gRPC. Second, CallbackUnifierService.SaveCallbackAsync writes to Redis with TimeSpan.FromDays(30) and to no durable store, so a counterparty bank's record of a payment or settlement is deleted by design 30 days after receipt.

**Evidence.**

- KoreNet.JPM.Totality/kore-jpm-callback-unifier — no Controllers directory; no MapPost or HttpPost anywhere in the project
- kore-jpm-callback-unifier/Services/CallbackUnifierService.cs:258-261 — StringSetAsync with a 30-day TTL is the only persistence
- Live ns=default: image jwt-failclosed-20260731-1551, ASP.NET Core request logs, ingress auth-url to korenet-api zero-trust validate; GET / and GET /health both return nginx 401
- Duplicate ingress on the same public host in ns=korenet declares backend-protocol=HTTP but targets port 50051 (gRPC), which can serve neither protocol correctly
- KoreNet.JPM.Totality/helm/kore-jpm-callback-unifier/values.yaml — the chart's own ingress sets backend-protocol GRPC on grpcPort 50051, matching neither live ingress

**Impact.** A counterparty bank posting a payment or settlement callback over HTTPS reaches a service with no route to receive it. Callbacks that do arrive over gRPC are retained for 30 days and then removed, so the evidence of what the bank told us expires well inside any financial retention obligation.

**Remediation risk.** Blocked on a fact that is not in the repository: the protocol, path and payload JPMorgan actually posts. Building an HTTP endpoint without the counterparty integration specification would be inventing the contract. Confirm whether the bank was ever intended to call gRPC, or whether an HTTP endpoint was assumed and never written, before any code is added. Changing the ingress or deploying a callback processor is a change to an external counterparty path.

**Done when.**

- Callback payload persisted to a durable store with a retention period set by policy, not a 30-day cache TTL
- Callback retrievable by correlation id after the cache would have expired
- Malformed payload dead-lettered, never 200-ACKed
- Counterparty-visible acknowledgement matches internal persistence
- Exactly one ingress claims jpm-callback.korenet.cloud, and its backend-protocol matches the port it targets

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

**Claim.** The 64-char ops token that SENTINEL_BEARER was rotated away from was reused verbatim for JWT_BEARER (korenet-copilot), PnrEmergencyPayroll__ApiBearer (x3) and CRM_API_KEY (x2). SENTINEL_BEARER itself was rotated; the siblings were not.

**Evidence.**

- Recorded finding: pnr-ops-auth-leaked-token-shared-keys (verified by hash comparison 2026-08-02)
- _run_sovereign_stack.py — source literal scrubbed; value remains in git history

**Impact.** The compromised token remains valid on the PNR/Sentinel ops auth path. Rotating one key name did not scrub the value.

**Remediation risk.** korenet-copilot/pnr-ops-auth[JWT_BEARER] must become a valid PNR JWT, not another opaque token, or the executor bootstrap rollout stays 401.

**Done when.**

- No two logical secrets share a value (hash comparison, values never printed)
- Old token rejected on the PNR endpoint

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
| State | OPEN |
| Families | F100 PROGRAMME GOVERNANCE, F12 KOREGOVERNANCE, F95 REPORTING |
| Brownfield mode | REPAIR |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | LOW |
| Closable by | HUMAN |

**Claim.** 17 of 25 files in docs/runbooks/registration/ are untracked, including the canonical boundary packet AGENTS.md instructs every agent to read, plus QUORUM_REQUEST_*, ATTESTATION_SIGN_REQUEST_* and WITNESS_DECISION_LOG_*.

**Evidence.**

- Recorded finding: active-governance-model, section 2026-08-01
- AGENTS.md — references docs/runbooks/registration/korenet_agent_staff_file_location_and_boundary_packet.json

**Impact.** The evidence chain for authority decisions exists on one workstation. A fresh clone cannot see it, so an agent that cannot resolve its governance is operating ungoverned.

**Remediation risk.** Registration is human-gated; agents must not mass-commit governance records unilaterally.

**Done when.**

- Every referenced governance record resolvable from a clean clone
- Agent fails closed and reports when governance cannot be resolved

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

**Claim.** pay-recon-reconciliation is suspend=true in default but suspend=false in korenetprod and has been succeeding every 15 minutes for about a month, POSTing a mutating reconcile call. Its command ends in `|| true`, so the Job reports success regardless of the result. 27 CronJobs are duplicated, all unsuspended, firing at identical timestamps — including credit settlement, credit reconciler and ledger monitor.

**Evidence.**

- Recorded finding: CRITICAL-jwt-signing-secret-plaintext-and-duplicate-crons (2026-08-14)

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
| State | PARTIAL |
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

**Impact.** Chart-level ingress changes silently do nothing, and health probes against undefined hosts return false greens.

**Remediation risk.** Deleting the older claimant can yield 503 when the sibling Service has no endpoints.

**Done when.**

- Host ownership uniqueness enforced by an admission check or CI validation
- Readiness tooling refuses to score a host that has no defining ingress

### G-P1-007 — Go-live readiness registry drifts from reality and produces false REDs and false GREENs

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F100 PROGRAMME GOVERNANCE, F76 OBSERVABILITY |
| Brownfield mode | REPAIR |
| Wave | 4 |
| Blocked by | G-P1-006 |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** The readiness registry carried hostnames with no ingress (bitcoin-service, ncd-portal) and endpoints that never existed (governance). Two control planes still fail for genuine reasons (gbcc-authority router never included in router_bootstrap; copilot-agents returns 500).

**Evidence.**

- docs/runbooks/tools/golive_readiness_check.py (verified present 2026-09-05)
- KoreNet.API/Fleet/fleet-sovereign-control-planes.json (verified present 2026-09-05)
- Recorded finding: golive-readiness-registry-drift-and-pnr-splitbrain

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

**Impact.** An operator can burn a full signed-envelope plus PNR plus confirmation-phrase cycle on a runbook that cannot run. It fails closed, but the control surface is misleading.

**Remediation risk.** Executor changes are financial-gating changes and are never auto-merged.

**Done when.**

- CI asserts every executable:true runbook has a handler present in the repo AND in the built image
- Registry derived from the spec directory rather than hand-maintained

### G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F100 PROGRAMME GOVERNANCE, F12 KOREGOVERNANCE, F20 SENTINEL |
| Brownfield mode | CREATE |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | HIGH |
| Closable by | HUMAN |

**Claim.** PnrShadowAttestationValidator reads static configuration only; it does not measure a real rehearsal. Arming can proceed via ConfirmShadowAttestation=true, and history shows the override used every time. No SHADOW_RUN_EVIDENCE artifact exists for RB-MASTER-SOVEREIGN-ARMED-V1.

**Evidence.**

- Recorded finding: master-sovereign-armed-gate-boundary
- KoreOps.PNR.Module (verified present 2026-09-05)
- docs/runbooks/tools/sentinel_arm_readiness.py — the read-only shadow-rehearsal model that does work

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
| State | OPEN |
| Families | F77 SRE, F03 KORECHAIN |
| Brownfield mode | REPAIR |
| Wave | 6 |
| Blocked by | nothing |
| Tier cap while open | TIER 13 OMEGA ULTRA PRIME INFINITY+++ |
| Complexity | LOW |
| Closable by | OPERATOR |

**Claim.** universal-validator-0 has been Pending for roughly 257 days on capacity grounds. bitcoin-supersonic cannot be scheduled because its dedicated tainted node is smaller than its requests. Neither is an outage: the working bitcoin-node serves the payment path.

**Evidence.**

- Recorded finding: go-live-infra-blockers, 'Persistent capacity-bound (Pending) workloads'

**Impact.** Permanent red signals train operators to ignore red.

**Remediation risk.** Node-pool sizing is a cost decision.

**Done when.**

- Zero permanently Pending workloads, or an explicit recorded acceptance for each
