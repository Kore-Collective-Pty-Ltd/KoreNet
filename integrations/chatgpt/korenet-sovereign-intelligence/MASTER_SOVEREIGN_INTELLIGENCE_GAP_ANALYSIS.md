# Master Sovereign Intelligence — historical requirements and gap analysis

Assessment date: 8 December 2026 (Africa/Johannesburg).
Baseline inspected: stored plugin 0.16.0. Candidate migration: 0.17.0.
This is a requirements comparison and package/routing change record, not certification, production deployment or a recovered verbatim master prompt.

## Historical retrieval
Historical-session retrieval identified these relevant earlier assistant outputs:
- 2 November 2026, approximately 02:27 UTC: “OMEGA777 — Ultimate Global General Benjii & ChatGPT Integration Master Prompt”, also described as “KoreNet Sovereign Intelligence Gateway”. Recovered summaries require original-identity verification, two-way federation, durable memory/knowledge, fleet orchestration, OAuth/PKCE, persistent missions, signing/provenance and evidence-based GO LIVE.
- 5 November 2026: Omega-50/K-ALEF addendum requiring attributable cross-agent feedback, learning/evaluation, skill/tool/prompt evolution, persistent execution, MQSGA and distinct implementation/continuous-operations status.
- 15 November 2026: OAuth connection guidance used the Sovereign Gateway endpoint and a separate setup application.
- 2 December 2026: “OMEGA77+ FINAL Unified Sovereign Intelligence Estate” and V2 expansion included node pools, gateway/bridge, payroll, Sentinel, ULL, Flight Recorder, shared skills and two-way communication.

The retrieval returned historical summaries/excerpts, not a complete reproducible transcript or stable conversation links. A targeted search did not recover an original prompt explicitly titled “Master Sovereign Intelligence”. Do not label newly authored material as that recovered original. Related broader saved directives were read directly:
- [Pasted text(3).txt](https://chatgpt.com/library?file_id=libfile_1b7cf5a0ef0c81918986c3b1f38d0588&account_id=personal), created 19 November 2026, lines 1–210 read: durable KoreNet-hosted orchestration, verified handover, recovery/heartbeats, MCP/skill inventory and evidence-based state labels.
- [Pasted text(2).txt](https://chatgpt.com/library?file_id=libfile_df2df976db248191a40169a68675b80a&account_id=personal), created 19 November 2026, opening 70 lines read: corroborates the broader directive's title and persistent master-orchestrator requirements.

Those broader documents are not proof of live plugin implementation.

## Evidence inspected
- Current saved plugin manifests, connection declarations and 15 packaged skills at 0.16.0.
- services/mcp-entra-edge/app.py and chatgpt-tool-policy.v1.yaml.
- Tools/mcp-sovereign-gateway-server/src/index.ts.
- config/fleet/mcp-hub.json, root .mcp.json and the historical .mcp.json.bak-predirect.
- Tools/mcp-sovereign-signing-server/src/index.ts and deploy/k8s/mcp-brain-layer.yaml.
- Gateway OAuth discovery/health previously returned HTTP 200; resource/scopes identify gateway app b145aae8-d696-45db-b2f3-edb06cf75c32. This differs from edge app 40509499-c09d-481f-ba4b-8e514efcad0f.
- Latest unauthenticated MCP initialization probes for gateway and seven service URLs timed out from this execution environment. This proves neither an outage nor successful authentication/tool exposure.
- No authenticated tools/list, signing operation, deployment or agent conversation was completed in this task.

## Gap matrix

| Requirement | Baseline finding | 0.17.0 package change | Remaining acceptance evidence |
|---|---|---|---|
| Sovereign Gateway entry point | Six names pointed to the filtered Entra edge | Five retained gateway/module entries now use gateway URL and app/scopes; duplicate OAuth entry removed | Successful per-user OAuth and authenticated tools/list |
| Independent service routes | Service implementations existed but were not directly declared | Seven source-configured direct URLs added | Service-specific auth, TLS/transport and harmless tool reads |
| Host installation/Connect | Stored package; no verified App binding/native Connect control | Correct setup documentation and explicit blocked status | Native host registration/connection and discoverability |
| M365 delegated context | Work IQ endpoint declared; gateway m365 projections use application identity | Separate Microsoft connection preserved | User sign-in, tenant consent and permitted read |
| Fleet/persona two-way conversation | agents.ask/inbox/presence exist in source; workflow packaged | Master menu, recipient verification, correlated reply/resume and handoff | A real recipient's authenticated acknowledgement and reply |
| Individual persona skills | No live registry snapshot obtained | Registry-driven approach documented; no fabricated per-agent skills | Verified IDs/capabilities and generated skills bound to actual routes |
| Original Global General Benjii | Internal Command Center/delegate distinct from external original | Explicit identity/provenance workflow retained | Independent external enrollment and authenticated response |
| Shared memory/knowledge | Retrieval and memory.write source contracts exist | Audience-aware versioned knowledge/experience workflow | Durable readback, conflict handling and per-target receipts |
| Skill/experience sharing | Memory sharing can carry references/content | Reviewed versioned sharing workflow and menu | Recipient installation/promotion receipts; memory propagation alone is insufficient |
| Presence | Source-defined reads and separate presence service | Dedicated route and freshness/identity checks | Live signed heartbeat and stale-agent handling |
| Read/write/execute | Labels present; labels do not grant backend authority | Retained modes; explicit routing and resource requirements | User entitlement and actual permitted tools/receipts |
| Signing | Standalone signing implementation exists; not exposed via inspected gateway | Own signing URL declared; former estate-wide absence wording corrected | Authenticated signer identity, digest-bound signature and verification |
| GO LIVE/runbooks | Source-defined services and hub records exist | Own service URLs declared | Exact scoped approval, actual execution receipt, readback/rollback |
| Durable continuity | Historical prompt requires post-session workers and recovery | Master workflow defines checkpoint/handover evidence | Worker, queue, lease, restart, independent-task and reconnect tests |
| K-ALEF learning | Historical requirement, not verified model training | Evidence-bound experience/evaluation records and reviewed promotion workflow | Measured evaluation, authorized distribution and promotion history |
| Omega/Sentinel/MQSGA | Source tool families exist; no live probe results here | Master evidence/gap workflow integrates those named tool families | Actual runtime telemetry and release-specific independent evidence |
| Suggested prompts/menu | Three starter cards existed | Three task-oriented starters plus expanded in-chat command menu | UI rendering; text menu is not a native host-menu extension |
| Automatic availability | Package skills may be enabled per conversation | Master/fleet metadata permits implicit invocation | Host selection/loading in a fresh chat; no global auto-attachment claim |
| Always-on operation | Not proven | Separated from chat availability in workflow | Backend workers, events, persistent mission state and heartbeats |
| Split agent conversations | No user-visible thread-creation tool available | Minimum-context handoff workflow and menu | Supported host thread API/control or user-created chat |
| Recovery/observability | No end-to-end session evidence | Per-source status, drift checks, correlation, bounded polling and unknown-outcome reconciliation | Fault/reconnect/cancellation tests and durable receipts |

## Connection inventory

| Entry | URL | Route | Authentication state |
|---|---|---|---|
| korenet-sovereign | https://mcp-sovereign.korenet.cloud/mcp | Provider connection | GATEWAY_ENTRA_PROVIDED_CLIENT |
| node-desk | https://mcp-sovereign.korenet.cloud/mcp | Gateway module alias | GATEWAY_ENTRA_PROVIDED_CLIENT |
| payroll | https://mcp-sovereign.korenet.cloud/mcp | Gateway module alias | GATEWAY_ENTRA_PROVIDED_CLIENT |
| sovereign-bridge | https://mcp-sovereign.korenet.cloud/mcp | Gateway module alias | GATEWAY_ENTRA_PROVIDED_CLIENT |
| mcp-hub | https://mcp-sovereign.korenet.cloud/mcp | Gateway module alias | GATEWAY_ENTRA_PROVIDED_CLIENT |
| microsoft-m365 | https://workiq.svc.cloud.microsoft/mcp | Provider connection | OAUTH_CONNECTION_UNVERIFIED |
| golive-mcp | https://mcp-golive.korenet.cloud/mcp | Direct service | SERVICE_SPECIFIC_AUTH_UNVERIFIED |
| runbook-mcp | https://mcp-runbook-executor.korenet.cloud/mcp | Direct service | SERVICE_SPECIFIC_AUTH_UNVERIFIED |
| sovereign-signing-mcp | https://mcp-sovereign-signing.korenet.cloud/mcp | Direct service | SERVICE_SPECIFIC_AUTH_UNVERIFIED |
| memory-mcp | https://mcp-memory.korenet.cloud/mcp | Direct service | SERVICE_SPECIFIC_AUTH_UNVERIFIED |
| presence-mcp | https://mcp-presence.korenet.cloud/mcp | Direct service | SERVICE_SPECIFIC_AUTH_UNVERIFIED |
| knowledge-graph-mcp | https://mcp-knowledge-graph.korenet.cloud/mcp | Direct service | SERVICE_SPECIFIC_AUTH_UNVERIFIED |
| gbcc-mcp | https://mcp-gbcc.korenet.cloud/mcp | Direct service | SERVICE_SPECIFIC_AUTH_UNVERIFIED |

Node Desk, Payroll, Sovereign Bridge and MCP Hub remain explicit module aliases on the gateway because distinct public endpoints were not verified. Changing those labels to guessed URLs would not create a working service.

Direct services are declared without an auth:none override or invented Entra client/scopes. Their actual supported authentication must be established before invocation. Gateway tokens must not be reused on another resource. The gateway registration implementation should be reviewed before general deployment because the inspected route can return preprovisioned client credentials and modify redirect registrations; it was not invoked during this task.

## Enhancements implemented in the plugin workflow
A new master-sovereign-intelligence skill brings together the recovered requirements: explicit routing, connection status, fleet/persona conversations, identity provenance, shared lessons, knowledge conflicts/freshness, Sentinel/Omega evidence, durable mission handover, signing/GO LIVE readiness, drift/recovery and new-thread handoff. The fleet skill's earlier signing/execute absence statement is corrected to distinguish the current connection from estate-wide services.

Three listing starter prompts open the menu, start a verified agent conversation and inspect readiness/gaps. The in-chat menu has ten actions with per-action availability states and twelve suggested prompts. Native ChatGPT menus, global chat attachment, secret custody, backend workers and actual tool execution are not implemented by those instructions.

## Priority completion sequence
1. Register/activate the correct gateway OAuth client and callback securely; complete a per-user login and harmless discovery/read.
2. Verify each direct service's actual auth and transport; keep unavailable services visibly blocked.
3. Run a correlated fleet conversation and independent original-identity check.
4. Verify audience-scoped memory/knowledge write and readback with synthetic non-sensitive content.
5. Verify signing identity and signature verification against a non-operational test payload.
6. Verify non-financial runbook readiness and a scoped diagnostic run only with actual entitlement.
7. Obtain a registry snapshot and generate individual agent/persona skills without impersonation.
8. Test mission continuation, restart/recovery, cancellation and reconnect after chat closure.
9. Validate the fresh-chat menu, prompts, implicit invocation and supported thread handoff.
10. Complete release-specific independent acceptance evidence; no blanket Omega certification from packaging.

The desired design is a gateway-authenticated master plugin with explicit service routes and verifiable collaboration. The migration advances configuration and workflow coverage; it does not establish live finality, operational signing or autonomous production execution.
