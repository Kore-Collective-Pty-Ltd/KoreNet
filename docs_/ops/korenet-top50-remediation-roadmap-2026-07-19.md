# KoreNet — Top 50 Repair & Maintenance Roadmap (evidence-grounded)

> Generated 2026-07-19 by KoreNet Prime. Every item traces to a real source:
> a documented repo finding (`/memories/repo/*.md`), a live cluster/Azure
> diagnostic captured this session, or an incident record. **No speculation.**
> Severity: **P0** prod-blocking/security · **P1** reliability/deploy · **P2**
> maintenance/tech-debt · **P3** governance/hygiene.
>
> Status legend: `OPEN` · `PARTIAL` · `VERIFY` (believed fixed — confirm live).
> Governance: items touching money/settlement/identity remain owner-gated via the
> runbook executor (confirmation phrase + PNR preflight). This roadmap proposes;
> humans approve execution.

## P0 — Critical (security / production-blocking)

| # | Area | Finding | Evidence source | Remediation |
|---|---|---|---|---|
| 1 | Secrets | Private keys committed to the repo; require rotation + purge from history | `private-keys-committed-rotation-required.md` | Rotate every exposed key in Key Vault, invalidate old, scrub git history, add pre-commit secret scanning |
| 2 | Network | AKS `akskoreneet` `authorizedIpRanges` includes `0.0.0.0/0` — API server open to internet | live Azure check (this session); `go-live-infra-blockers.md` | Restrict to self-hosted runner egress + admin /32s (coupled to runner recovery, item 24); or migrate to private cluster |
| 3 | Compliance | Pack generators emit fabricated Clearstream/Euroclear/DTC registration proofs | `fabricated-financial-proofs-finding.md` | Roll the fail-closed custody-registration guard (`KORE_CUSTODY_CONFIRMATIONS`) across ALL NCD/pack generators |
| 4 | Auth | JWT signing key rotation overdue / rotation map incomplete | `jwt-signing-key-rotation-map.md` | Execute the documented rotation map; automate rotation + dual-key overlap |
| 5 | Signing | HSM signing gateway not deployable | `hsm-signing-gateway-not-deployable.md` | Fix Dockerfile/manifest, provision Managed HSM access, deploy + smoke |
| 6 | Signing | HSM signing RBAC vs access-policy mismatch on the vault | `hsm-signing-rbac-accesspolicy-mismatch.md` | Reconcile to a single model (RBAC), grant the signer identity, verify |
| 7 | LICK/KIP | KIP/LICK vault issuer degraded | `kip-lick-vault-issuer-degraded.md` | Restore issuer cert chain in Key Vault; verify LICK sign/verify round-trip |
| 8 | Secrets | Platform KV `koreconfigsa` missing `korenet-jwt-public-key`, `korenet-pg-connection-string`, per-service `*-lick-key` | live KV check (this session) | Provision the shared secrets so services run auth+persistence, not degraded |
| 9 | Eventing | Teams-events Service Bus namespace split-brain (two namespaces) | `teams-events-servicebus-namespace-splitbrain.md` | Consolidate to one namespace; repoint producers/consumers; drain the orphan |
| 10 | LICK | RS256 dual-verify not fully rolled out | `lick-rs256-dual-verify.md`, `lick-dualverify-s2b-workitem.md` | Complete dual (HS256+RS256) verify path; migrate verifiers; retire HS256-only |

## P1 — High (reliability / deployment)

| # | Area | Finding | Evidence source | Remediation |
|---|---|---|---|---|
| 11 | Deploy | omega30 CI does raw `kubectl apply` — re-reverts SPC to `${KEYVAULT_NAME}`; new rollouts break | this session; `omega30-deploy-secret-bootstrap.md` | Add `envsubst` (KEYVAULT_NAME/AZURE_TENANT_ID/client-id from GH vars) to `omega30-*-cicd.yml`, or bake real values into `k8s.yaml` |
| 12 | IaC | omega30 reg/cpty/setrisk UAMIs + fed-creds created by hand, absent from bicep/terraform | this session | Capture `id-omega30-{reg,cpty,setrisk}` + fed creds + KV role in each service's `deploy/.../bicep` + `terraform` |
| 13 | Deploy | omega30 `k8s.yaml` hardcodes image `:1.0.0` (never pushed); deploy relies on `set image` | this session | Template the tag or default to the CI-built `1.0.0-<date>-<sha>` |
| 14 | Runtime | Stub `:7.7.7` images crashlooping | `stub-image-7.7.7-crashloopers.md` | Replace with real built images or scale to 0 / remove the deployments |
| 15 | CronJobs | Stripe / TLS-cert-sync cronjobs crashloop | `cronjob-crashloops-stripe-tlscertsync.md` | Fix image/config; validate schedule + RBAC; add alerting |
| 16 | CronJobs | Stripe webhook injector cronjob broken (workload-identity regression) | `stripe-webhook-injector-cronjob-broken.md`, `stripe-webhook-injector-wi-regression.md` | Restore WI binding; re-verify webhook delivery |
| 17 | Eventing | `sentinel-events` heartbeat flood | `sentinel-events-heartbeat-flood.md` | Throttle heartbeat cadence; dedupe; right-size subscription |
| 18 | Cache | FastAPI not connecting to Azure Cache for Redis | `fastapi-redis-not-connecting-azure-cache.md` | Fix connection string/TLS/firewall; verify from pod |
| 19 | Deploy | korenet-api vector-zulu JWT secret deploy blocker | `korenet-api-vectorzulu-jwt-secret-deploy-blocker.md` | Provision the JWT secret + SPC; unblock rollout |
| 20 | Deploy | runbook-executor image build blocked (Dockerfile drift) + migration blocked | `runbook-executor-image-build-blocked-dockerfile-drift.md`, `runbook-executor-image-migration-blocked.md` | Reconcile Dockerfile; rebuild; complete image migration |
| 21 | Deploy | korenet-api Dockerfile drift | `korenet-api-dockerfile-drift.md` | Align Dockerfile with runtime expectations; rebuild + verify |
| 22 | Runtime | KoreChain treasury bad image | `korechain-treasury-badimage-fix.md` | Point to a valid image tag; roll out |
| 23 | Runtime | Bitcoin supersonic RPC probe failing | `bitcoin-supersonic-rpc-probe-fix.md` | Fix probe endpoint/auth; confirm node reachability |
| 24 | CI | Self-hosted runner fleet hung (online but not draining queue) | `ci-self-hosted-posture-stabilization.md`, `self-hosted-runner-label-gate.md` | Recover external runner hosts (needs host-level access); then revert ubuntu-latest exemptions |
| 25 | CI | omega20 CICD fabric runner offline | `omega20-cicd-fabric-runner-offline.md` | Bring fabric runner online or route to healthy pool |
| 26 | CI | omega20 concurrent build collisions | `omega20-concurrent-build-collisions.md` | Add concurrency groups / build locks per vertical |
| 27 | Deploy | omega20 first-deploy secret-bootstrap gap (same class as omega30 #11) | `omega20-deploy-state-and-firstdeploy-gap.md` | Apply the same UAMI+SPC bootstrap recipe; make CI self-sufficient |
| 28 | Brain | Brain-layer deploy prerequisites incomplete | `brain-layer-deploy-prereqs.md`, `vectormesh-brain-layer-deploy.md` | Satisfy pgvector/secret/identity prereqs; deploy brain MCP servers |
| 29 | MCP | MCP server build backlog | `mcp-server-build-backlog.md` | Work the backlog; build+push+deploy the pending servers |
| 30 | MCP | MCP fleet deploy-state gaps + self-heal | `mcp-fleet-deploy-state.md`, `mcp-fleet-selfheal-fix.md` | Close deploy gaps; verify self-heal wiring |

## P2 — Medium (maintenance / tech-debt)

| # | Area | Finding | Evidence source | Remediation |
|---|---|---|---|---|
| 31 | MCP | Watchdog autoheal + registry drift | `mcp-watchdog-autoheal.md`, `mcp-watchdog-registry.md` | Reconcile registry with live servers; verify autoheal triggers |
| 32 | MCP | "cancelled" error surfacing — verify whole fleet after golive fix | `mcp-error-handling-inventory.md`, `postgres-mcp-cancelled-fix.md` (golive fixed this session) | Confirm all servers return `createToolFailureResult`; add a CI lint against bare `throw` in tool catch |
| 33 | Fleet | Agent SSO repair | `fleet-agent-sso-repair.md` | Complete SSO wiring for the fleet agents |
| 34 | Fleet | Bot appId reconciliation | `fleet-bot-appid-reconciliation.md` | Reconcile manifest appIds with Entra registrations |
| 35 | Graph | App-only token for fleet install | `graph-app-only-token-for-fleet-install.md` | Wire app-only token path; verify catalog install |
| 36 | Teams | Agent RAI publishing wording | `teams-agent-rai-publishing.md` | Finish RAI-compliant manifest wording; republish |
| 37 | Fleet | Retire deprecated agents / Teams uninstall | `retire-agents-teams-uninstall.md` | Uninstall retired agents from tenant catalog |
| 38 | Fleet | Agent display-name standardization | `agent-display-name-standardization.md` | Apply the naming standard across manifests |
| 39 | Portal | Apex-elite module missing / build context | `portal-apex-elite-module-missing.md`, `portal-apex-module-buildcontext.md` | Restore module; fix Docker build context |
| 40 | Portal | Docker build-context gotcha | `portal-docker-build-context-gotcha.md` | Correct build context paths in portal images |
| 41 | Deploy | NCD portal deploy completion | `ncd-portal-deploy.md` | Finish NCD portal rollout + smoke |
| 42 | Settlement | payment-confirmation-reconciler activation | `payment-confirmation-reconciler-deploy.md` | Confirm mode/transmit config; activate loop under gate |
| 43 | Settlement | inward-confirmation-ingestor readiness | `inward-confirmation-ingestor.md` | Verify secret materialization + /readyz; confirm ingestion |
| 44 | Monitoring | Bank application monitor | `bank-application-monitor.md` | Complete monitor wiring + alerts |
| 45 | SWIFT | Field 86 builder completion | `swift-field86-builder.md` | Finish field 86 structured builder + tests |
| 46 | Identity | KoreID issuance / passport gate | `koreid-issuance-and-passport-gate.md` | Complete issuance flow + passport gate enforcement |
| 47 | Settlement | Treasury clearing core follow-ups | `treasury-clearing-core.md` | Close remaining clearing-core workitems |

## P3 — Governance / hygiene

| # | Area | Finding | Evidence source | Remediation |
|---|---|---|---|---|
| 48 | Repo | Windows git case collisions + main-tree-wipe incident guardrails | `git-case-collisions-windows.md`, `INCIDENT-main-tree-wipe-nocheckout.md`, `temp-worktree-wipe-commit-early.md` | Add case-collision guard + worktree-hygiene checks; document safe worktree flow |
| 49 | Gateway | Sovereign SSL + gateway deploy/agent wiring completion | `sovereign-ssl.md`, `sovereign-gateway-deploy.md`, `sovereign-gateway-agent-wiring.md` | Finish SSL + gateway agent wiring; verify TLS chain |
| 50 | Ops | Receipt register maintenance + migration inventory steps 2–3 | `receipt-register.md`, `migration-inventory-step2-3.md` | Reconcile receipt register; complete migration inventory follow-ups |

---

## Recommended execution order

1. **Security first (P0):** items 1–10 — keys, network exposure, fabricated proofs,
   signing/LICK integrity. These are the highest-risk and several gate go-live.
2. **Stabilise deploy plane (P1 11–13, 24–27):** make CI self-sufficient (envsubst),
   capture IaC, recover runners — this unblocks everything else and stops regressions.
3. **Clear crashloops / broken runtime (P1 14–23, 28–30).**
4. **Maintenance sweep (P2 31–47)** and **hygiene (P3 48–50)** in parallel once the
   deploy plane is stable.

## Notes on already-closed items (excluded from the 50)
`benjii-controlplane-deploy-DONE`, `koreid-workforce-issuance-DONE`,
`korenet-prime-persistence-DONE`, `sovereign-crypto-core-complete`,
`omega20-docs-parity-complete`, and the omega30 build/deploy (all 10 services live
2/2 this session) are DONE and intentionally not listed.
