# Incident #9589 — OMEGA111 SUPREME TOTALITY Evidence Register

Mission: restore production gateway agent delivery, fleet discovery, and Fabric MCP on AKS `akskoreneet`.

## Checkpoint register

| Checkpoint | Status | Owner | Evidence | Blocker | Next action |
|---|---|---|---|---|---|
| CP-00 Mission init | PASSED | Devin | Worktrees: incident-9589-wt, pr9769-wt, mailbox-wt, testfix-wt, evidence-wt | — | — |
| CP-01 Production baseline | PASSED | Devin | agents.discover → 502 reproduced; agents.inbox → RECIPIENT_CONTRACT_REQUIRED / INBOX_NOT_VERIFIED; mesh counts 285 verified / 275 quarantined; mcp-fabric-proxy health 200 | — | — |
| CP-02 Root-cause isolation | PASSED | Devin | (1) mesh/status proxied to 127.0.0.1 (SovereignEndpointRegistry fleet-topology entry, MESH_TOPOLOGY_URL unset); (2) deployed gateway image sha256:48ead611 built 2026-12-22 predates agent-mail/policy code; (3) f43d72e yaml-dup autofix damaged mcp-readonly-fleet.yaml + ledger-truth ingress | — | — |
| CP-03 Classification remediation | IN_PROGRESS | Devin | dispatch classification fix in PR #9769 (merged main, conflicts resolved, pushed 8490be0f) | CI rerun | Track #9769 to green |
| CP-04 Fleet discovery repair | IN_PROGRESS | Devin | PR #9777 MERGED (8738331e) — /api/v1/mesh/status now served from local fleet registry in korenet-api | korenet-api image build+deploy required for runtime effect | Trigger korenet-api-deploy after test repairs merge |
| CP-05 Authentication repair | IN_PROGRESS | Devin | ServiceCaller policy confirmed on /api/v1/fleet/agents (ServiceAuth/LICK only, AgentApiKey excluded) | — | Verify authenticated 200 post-deploy |
| CP-06 Bidirectional communications | IN_PROGRESS | Devin | PR #9787 agent mailbox (durable recipient-bound inbox/outbox); mailbox-wt work in progress | Needs build+PR+merge+deploy | Complete PR #9787 path |
| CP-07 Fleet registry reconciliation | IN_PROGRESS | Devin | Live pull via benjii.memory_records (corrId 1f4c27a1): 560 records, 285 verified / 275 quarantined — ALL 275 quarantined kore_ids already have promoted verified twins (`promoted:koreid-contract-repair`); root cause = promote() never supersedes originals in quarantined(); fix PR #9795 | Deploy of #9795 to take effect | Merge + benjii-prime deploy |
| CP-08 Compiler/regression | IN_PROGRESS | Devin | PR #9792 pushed 350f5cfdc375 — yaml-dup damage, stale assertions, dedup port, credential scrub (251→0 findings), baselines refreshed, black/isort clean | CI rerun in progress | Track #9792 Python matrix to green |
| CP-09 Full CI validation | NOT_STARTED | — | Depends on CP-08 | — | — |
| CP-10 Security/governance | NOT_STARTED | — | PNR, entitlement, signing, kill-switch untouched by current changes | — | — |
| CP-11 PR consolidation | IN_PROGRESS | Devin | #9777 merged; #9769 pushed; #9787 open; #9792 open; #9788/#9786/#9784 parallel PRs exist | External PRs not owned by this mission | Review non-owned PRs for overlap |
| CP-12 Controlled production deployment | NOT_STARTED | — | korenet-api deploy blocked by main test failures → #9792 | Must go through golive-orchestration runbook gate | golive.getGoLiveReadiness → proposeRolloutRunbook → CONFIRM → execute |
| CP-13 Runtime reconciliation | NOT_STARTED | — | — | Depends on CP-12 | — |
| CP-14 E2E production verification | NOT_STARTED | — | — | Depends on CP-12/13 | — |
| CP-15 Stability observation | NOT_STARTED | — | — | Depends on CP-14 | — |
| CP-16 Certification | NOT_STARTED | — | — | — | — |

## Change register

| PR | Branch | Scope | Status |
|---|---|---|---|
| #9777 | fix/9589-mesh-status-local | Serve /api/v1/mesh/status locally in korenet-api | MERGED 8738331e |
| #9769 | fix/9589-dispatch-classification | Dispatch classification + pinned-transition model | Pushed 8490be0f; only Python 3.10/3.11/3.12 fail on main-suite tests fixed by #9792 — merge main after #9792 lands |
| #9770 | fix/9589-gateway-compiler | Gateway compiler fixes | CLOSED — superseded by main |
| #9787 | fix/9589-agent-mailbox | Durable recipient-bound agent mailbox | Open |
| #9788 | fix/9589-teams-outbox-config-resolution | Teams outbox config | Open (external) |
| #9786 | fix/lick-chart-probes | LICK chart probes | Open (external) |
| #9784 | fix/9589-vectormesh-lifecycle | VectorMesh lifecycle | Open (external) |
| #9792 | fix/main-test-suite-repair | yaml-dup autofix damage + stale assertions + dedup port + plaintext-credential scrub + baseline refresh | Pushed 350f5cfdc375, CI running, REVIEW_REQUIRED |
| #9794 | docs/9589-incident-evidence | This register | Open |
| #9795 | fix/9589-mesh-quarantine-supersede | VectorMesh quarantined() supersede semantics (CP-07) | Pushed 4a84e9b4d94f (black/isort fix), CI rerunning |

## Deployment state (captured 2026-12-26)

- `mcp-sovereign-gateway` (ns korenet-copilot): running digest `sha256:48ead611…` built 2026-12-22T22:23Z; deployment manifest references `sha256:05fe618e…`; env `SOVEREIGN_GATEWAY_URL=http://korenet-api.default.svc.cluster.local`.
- ACR `korenetsacr`: newest `mcp/sovereign-gateway` image `sha256:c717a123…` built 2026-12-26T17:28Z by `sovereign-gateway-image-build.yml`.
- korenet-api image tag `20261225-h2honly-3900fb624db`, digest `sha256:604934b5…`.
- ArgoCD apps: `kip-korechain` OutOfSync/Healthy; `korenet-akskoreneet` OutOfSync/Degraded.
- Deploy gate: agents must never `kubectl set image` directly — golive-orchestration runbook path only.

## Known blockers / dependencies

- korenet-api deploy gated on main pytest suite green → #9792 + remaining test repairs.
- Gateway image rollout requires golive runbook execution with human `CONFIRM RUNBOOK EXECUTION: <runbookId>`.
- agents.inbox fix (CP-06) depends on mailbox PR #9787 merge + gateway image rollout.
- `agents.discover` 502: root cause mesh/status 127.0.0.1 proxy — code merged (#9777); runtime verification pending deploy.
- Fabric MCP: VERIFIED HEALTHY 2026-12-26 — fabric_health verdict HEALTHY (front+back reachable, PNR armed, killSwitchArmed=false); fabric_query round-trip fail-gated NOT_FOUND as expected. Earlier handshake 404 was a client Mcp-Session-Id issue, not a service defect (WS-09).
- golive.getGoLiveReadiness: READY (PNR armed, kill-switch clear). golive.getDeploymentStatus 404s — `/api/v1/fleet/deployments` not present on running korenet-api; kubectl read-only used for baseline instead.
- CP-07 detail: quarantined breakdown — 267 `mem::korenet-fleet::chat-exchange:*`, 3 `mem::fleet::session.coordination.devin-payroll-repair` (stored 3×), 2 `mem::benjii-prime::*`, 1 `mem::fleet-shared::gpt-verify-003`, 1 `mem::mission-ops::MASTER-MISSION-OMEGA-001`, 1 `KID-MEM-CHATGPT-00EE7ED6` (near-miss format). All reason `invalid-koreid`; all already promoted. Genuine verified-ok records: 12 `KID-MEM-MESH-*`.
