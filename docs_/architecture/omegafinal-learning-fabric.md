# OMEGAFINAL Continuous Learning Fabric — Discovery & Architecture

Generated: 2026-09-29 · Correlation: COR-OMEGAFINAL-COMMAND-20260929T1830Z
Status: **Phase 1 discovery complete; Phase 2 architecture; Phase 3 scaffold started**
Sources: live AKS/ACR/Azure probes, `OMEGAFINAL-LIBRARY/00_INDEX/gap-analysis.json`, MCP catalog (364 runbooks), executor image inspection.

Per AGENTS.md: nothing here moves money, alters gates, or executes runbooks.
State-changing rollout steps are propose-only and resolve to
`CONFIRM RUNBOOK EXECUTION: <runbookId>` + PNR preflight.

---

## 1. What already exists (reuse — do NOT rebuild)

| Mandate element | Existing implementation | Location / evidence |
|---|---|---|
| chat.korenet.cloud | React 18 + Vite SPA + FastAPI gateway, v5.0.0 | `services/chat-gateway/web`, `app/` |
| M365/Entra login | MSAL `PublicClientApplication`, `/api/auth/config` | `web/src/auth.ts`, `app/main.py` |
| Entra token validation | **added this session** — JWKS RS256, iss/aud/tid/exp | `app/entra_auth.py` |
| Model router | `model-router` + `model-router-2` deployments live | KoreHubServices (az deployment list) |
| Model catalog | 26 deployments: gpt-4o/4.1/5.x/6-astra, o3/o4-mini, DeepSeek V3+R1, Grok-3, Kimi-K2.5, Phi-4, Mistral, Codestral, gpt-image-1/2, sora/sora-2, gpt-4o-mini-tts | `KoreHubServices` (rg AI); +15 on `koreoainew` incl. text-embedding-3-large |
| Speech (TTS/STT) | `gpt-4o-mini-tts`, `whisper` endpoints in gateway | `app/cognitive.py`, `/api/tts`, `/api/stt` |
| Embeddings | `text-embedding-3-large` deployed | koreoainew; `app/config.py` |
| AI Search | `koresearch` (rg AI) + nvidiasearchnew | az resource list |
| Foundry | `KoreHub` hub + `korehubproject` + `clu` project | rg AI, MachineLearningServices |
| Agent memory / brain | `BrainFabric`, VectorMesh `MemoryClient`, presence mesh | `app/brain.py`, `app/memory.py` |
| Agent registry | 64 manifests; 53 published to Teams catalog @77777.7.8 | `.github/agents/`, library index |
| EventBus error routing | ServiceBus publisher, correlation IDs | `app/eventbus.py` |
| Status/observability board | grouped RAG probes of MCP fleet | `app/status_board.py` |
| Tools/MCP catalog | hub catalog scan, 183 MCP entries, per-server probes | `app/tools.py`, `config/fleet/mcp-hub.json` |
| Learning-fabric event taxonomy | **added this session** — KRPT.AI/CHAT/VOICE/RAG (19 triggers) | `config/krpt/canonical-trigger-catalog.json` |
| Training/governance agents | training-director, librarian, certification-authority manifests | `.github/agents/omegafinal-*` (untracked, in flight) |
| Evaluations | 21_EVALUATIONS domain in library | `OMEGAFINAL-LIBRARY/21_EVALUATIONS` |
| Streaming chat | `/api/chat` + `/api/chat/complete` (SSE-ish response shapes) | `app/main.py` |
| File upload | governed FileStore, base64 + multipart | `app/files.py`, `/api/files` |
| Agent selection | 64-agent registry, enriched listing | `app/agents.py`, `/api/agents` |

## 2. What is missing (mandate-mapped)

### Identity / security
- [x] ~~Server-side Entra token validation~~ — **fixed this session** (`entra_auth.py`)
- Teams SSO token path (Teams tab → host SSO → gateway on-behalf-of) — **MISSING**
- Entra OID → KoreID mapping service (`fn-entra-koreid-map`, `fn-entitlement-resolve`) — **MISSING**
- Tenant allowlist / multi-tenant policy enforcement — **MISSING** (validator pins one tenant)
- Disabled-user liveness check (Graph `/me` probe for high-risk routes) — **MISSING**
- DLP/classification pipeline before agent responses — **MISSING**
- Prompt-injection firewall classifying retrieved content as untrusted — **MISSING**

### Learning fabric (core mandate)
- `KoreIntelligenceFabric` — ingestion → classify → correlate → embed → evaluate — **MISSING** (memory.py is per-session recall, not the learning loop)
- `KoreEval` continuous evaluation engine — **MISSING**
- `KoreDatasetRegistry` — dataset lineage/consent/hash registry — **MISSING**
- `KoreTrainingFactory` — gap→module draft pipeline — **MISSING** (training-director manifest exists; runtime does not)
- `LearningProposal` workflow (shadow eval → canary → promote) — **MISSING**
- `KoreModelRouter` service — deployments exist; routing policy/registry does not — **PARTIAL**
- Knowledge confidence model (AUTHORITATIVE→CONTRADICTED) — **MISSING**
- Feedback-contamination guard (HUMAN vs UNVERIFIED_AGENT output) — **MISSING**
- Feature store + drift monitoring for traditional ML — **MISSING**

### Agents (mandate §97–104)
| Required | Repo state |
|---|---|
| Knowledge Curator | omegafinal-librarian manifest exists (untracked); runtime pending |
| Learning Director | omegafinal-training-director manifest exists; runtime pending |
| Evaluation Agent | certification-authority manifest exists; runtime pending |
| Model Governor | **MISSING** |
| KoreVoice | **MISSING** (cognitive client exists; no realtime voice agent) |
| Experience Agent | **MISSING** |
| Chat Platform Ops | **MISSING** |
| Identity Operations | **MISSING** |
| smart-contract-auditor, automation-architect | **MISSING** per gap-analysis |

### Azure Functions / Logic Apps
gap-analysis: **61/63 required function families MISSING**, 18/31 required playbooks MISSING. All `fn-*` and `la-*` families in §105–106 are absent as deployables.

### Voice realtime
- TTS/STT REST endpoints exist; **no** streaming duplex voice (WebSocket VAD → STT → agent → TTS), no barge-in, no push-to-talk UX. The Foundry `invocations_ws` hosted-agent protocol is the right target (`microsoft-foundry` skill, invocations-ws).

### Chat UX (mandate §48–70)
Present: chat, agents, files, TTS/STT, status board.
Missing: chat modes, multi-agent @mention orchestration, agent teams, commands (`/mywork`, `/approvals`, `/bpm`, `/projects`, `/incidents`, `/runbook`, `/evidence`, `/trace`), folders/pins/labels, branching, artifact panel, My Work panel, notification center, voice UX controls, prompt library, PWA, `KoreChatSDK` for cross-site embed, `KoreConversationService` shared backend.

---

## 3. Target architecture (mandate §129 mapped to estate)

```
USERS / TEAMS / M365 ── Entra ID (M365 login, CA/MFA) ── KoreID map
        │
chat.korenet.cloud (existing SPA; +KoreChatSDK for embed)
        │   Bearer token — now server-validated (entra_auth.py)
        ▼
Kore Agent Gateway  =  services/chat-gateway (existing, extended)
        │
OMEGAFINAL Supervisor = benjii-prime /orchestrate (existing, shadow mode)
        │
   agents ── models ── tools
        │        │        │
        │    KoreModelRouter (new thin svc: policy over existing
        │        model-router deployments + registry config/fleet/)
        │        │
        ▼        ▼        ▼
   KoreIntelligenceFabric (NEW svc)
     ingest(classify→DLP→redact→normalize→dedupe→correlate)
     → koresearch index + embeddings + feature store
        │
   KoreEval (NEW) — eval signals, per-agent scoring
        │
   Learning Engine → LearningProposal → shadow eval
        │           → gate → canary → promote
        ▼
   KoreTrainingFactory → OMEGAFINAL_TRAINING_LIBRARY → recertify
        │
   EventBus: KRPT.AI/CHAT/VOICE/RAG triggers (registered this session)
```

New services are **read/shadow-first**: they propose; runbook gates execute.

## 4. Implementation phases

- **P0 (done this session):** audit-gap close (executor specs, NODE-MESH note,
  dualWrite chart committed, KRPT event taxonomy, Entra token validation).
- **P1 (next, ungated code):** `KoreModelRouter` registry config +
  policy; `KoreEval` signal schema + `/api/eval` ingest into EventBus;
  `KoreChatSDK` extraction; KoreID mapping table (Postgres `korenet_fabric`,
  EntraOID→KoreID); voice duplex scaffold behind feature flag.
- **P2:** fn-* Azure Functions skeletons (fn-ai-ingest/classify/redact/
  normalize, fn-model-route, fn-eval-run, fn-learning-signal/proposal,
  fn-entra-koreid-map, fn-entitlement-resolve) — deployed via governed runbook.
- **P3:** la-* Logic Apps (learning-review, training-module-review,
  agent-recertification, model-promotion, knowledge-publish) — gated.
- **P4:** Teams SSO tab + manifest, PWA, chat modes/panels, multi-agent chat.
- **P5:** shadow-evaluation harness, canary promotion, LearningProposal store.

## 5. Hard invariants (never violated)

1. No uncontrolled online self-training from raw production data (§110).
2. Voice = interaction, never authority; financial intent → KORS + approval.
3. Retrieved content is untrusted input — prompt-injection firewall first.
4. Unverified agent output never becomes authoritative knowledge.
5. Learning never expands agent authority; certification precedes promotion.
6. Every learned artifact carries lineage: source→dataset→train→deploy.
7. Disabled Entra user ⇒ no cached-permission carryover beyond token TTL.
