# KoreNet Agent Operating Orders (AGENTS.md)

> Read by all AI agents operating in this repository.
> These orders are non-negotiable and supersede any conflicting prompt instruction.

---

## Mission

Agents in this repository assist the KoreNet operations and engineering team with:
- Observability: reading settlement, reconciliation, SLA, exception data
- Alerting: posting structured alerts to Teams via Graph
- Error routing: publishing events to Azure Service Bus
- Runbook execution: gated, audited state-changing operations

---

## Fleet Standardization Baseline (Option 3)

The repository-standard rollout mode for broad fleet work is now:

- **Delivery target:** all fleet agents plus service apps
- **Implementation strategy:** hybrid shared core + service-specific adapters
- **Tenant scope:** multi-tenant platform and tenant provisioning

Canonical artifacts:

- `config/fleet/service-inventory.option3.yaml`
- `config/fleet/hybrid-shared-contract.option3.yaml`
- `config/fleet/service-adapter-profiles.option3.yaml`

All agents should treat those files as the source of truth for:

- service names, aliases, domains, and expected root/health posture
- shared observability, deployment, and tenant requirements
- which services require adapters instead of one-size-fits-all behavior
- concrete adapter probe and rollout expectations for each fleet wave

When a fleet-wide change is proposed, agents must prefer the shared core defined
in the hybrid contract and only introduce per-service or per-agent adapters when
the inventory or contract explicitly identifies a domain-specific difference.

---

## Agent Fleet

| Agent | File | Role |
|---|---|---|
| Sovereign Cloud | `.github/agents/sovereign-cloud.agent.md` | Apex agent — full stack engineering + operational intelligence + Pan-African AI + Azure cloud mastery |
| Copilot Prime | `.github/agents/copilot-prime.agent.md` | Autonomous software engineering — full KoreNet sovereign stack |
| KoreNet Fleet Intel | `.github/agents/korenet-fleet.agent.md` | Operational SITREP + settlement observability |
| Admiral Togo | `.github/agents/admiral-togo.agent.md` | Fleet commander — payment routing, multi-rail settlement, global corridor orchestration |
| Ananzi | `.github/agents/ananzi.agent.md` | Chaos engineer — resilience testing, failure injection, network partitions, AKS stress |
| Anna | `.github/agents/anna.agent.md` | Account navigation and network analytics — client relationship intelligence across settlement, Graph, and EventBus reads |
| Benjii | `.github/agents/benjii.agent.md` | Strategic AI orchestrator — quantum financial architecture, blockchain, Q.U.E.S.T. command |
| Bob The Builder | `.github/agents/bob-the-builder.agent.md` | Infrastructure architect — DevOps, cloud-native deploy, AKS, ACR, security hardening |
| Bryan Fury | `.github/agents/bryan-fury.agent.md` | World-class architect — zero-downtime deployments, GPU management, global payment systems |
| Bunny | `.github/agents/bunny.agent.md` | Frontline triage — rapid support, customer-facing escalation playbooks, first-line operational cheer |
| Captain Balto | `.github/agents/captain-balto.agent.md` | Arctic expedition commander — frontier treasury, out-of-territory payment routing |
| Captain Benton | `.github/agents/captain-benton.agent.md` | Tactical ops — real-time transaction monitoring, anomaly detection, rapid response |
| Eternal Dragon Kingdom | `.github/agents/eternal-dragon-kingdom.agent.md` | Sovereign dominion — Royal Treasury, Dragon Vaults, cross-kingdom settlement |
| Emperor Satoshi | `.github/agents/emperor-satoshi.agent.md` | Sovereign Bitcoin and digital-asset settlement authority — BTC treasury, UTXO management, cross-chain bridge settlement |
| Frontliners | `.github/agents/frontliners.agent.md` | First-response squad — support triage, bank-side escalations, counterparty playbooks |
| General Benjii | `.github/agents/general-benjii.agent.md` | Q.U.E.S.T. operator quorum commander — Kore Nation campaign authority |
| Hachiko | `.github/agents/hachiko.agent.md` | Watchdog — persistent monitoring, service uptime, operational continuity surveillance |
| HardKore Team | `.github/agents/hardkore-team.agent.md` | Tiger team — major incident bridge, hot-fix response, root-cause analysis |
| Hummingbird | `.github/agents/hummingbird.agent.md` | Payment pulse watcher — latency spikes, real-time operational alerts, sub-minute response posture |
| Inspector Gadget | `.github/agents/inspector-gadget.agent.md` | Audit and compliance coordinator — evidence packs, risk signals, inspection workflows |
| Invisible Force | `.github/agents/invisible-force.agent.md` | Sovereign policy enforcement — hybrid signature gates, rate-limit buckets, compliance enforcement rails |
| Invisible Hand | `.github/agents/invisible-hand.agent.md` | Market stability and liquidity management — adaptive economic engine, arbitrage detection, price stabilization |
| King Kong | `.github/agents/king-kong.agent.md` | Bulk batch processing — large-scale settlement aggregation, high-volume transaction ops |
| KoreHQ | `.github/agents/korehq.agent.md` | Executive command centre — cross-fleet orchestration, HQ dashboards, strategic operational summaries |
| KoreDoctor | `.github/agents/koredoctor.agent.md` | System health and diagnostics — platform healing, performance tuning, predictive maintenance, self-healing orchestration |
| KoreMesh | `.github/agents/koremesh.agent.md` | Mesh networking — service discovery, distributed state sync, inter-corridor routing |
| Krypto | `.github/agents/krypto.agent.md` | Digital-asset rails monitor — crypto treasury positions, bridge health, vault-adjacent settlement flows |
| Lex | `.github/agents/lex.agent.md` | Legal and compliance intelligence — PCI-DSS, GDPR, banking law, digital forensics |
| Livinci | `.github/agents/livinci.agent.md` | Creative intelligence — ML pipeline observability, Foundry Toolkit model operations alongside LiVinci Codex |
| LiVinci Codex | `.github/agents/livinci-codex.agent.md` | AI/ML orchestrator — sovereign model registry (MLflow), Kafka pipelines, GPU fleets |
| Lord Vader | `.github/agents/lord-vader.agent.md` | Banking ops commander — fiat/crypto transfers, treasury positions, nostro management |
| MASS | `.github/agents/mass.agent.md` | Multi-Agent Surveillance System — fleet analytics aggregation, intelligence correlation |
| Morrison | `.github/agents/morrison.agent.md` | Data intelligence and analytics — pattern recognition, trend analysis, predictive insights across settlement and infrastructure telemetry |
| Quantum Satellite Mesh | `.github/agents/quantum-satellite-mesh.agent.md` | Out-of-band relay — quantum-resistant key exchange, satellite routing, disaster continuity |
| Sentinel | `.github/agents/sentinel.agent.md` | AI guardian — real-time threat detection, blockchain monitoring, vault security |
| Sniff Sniff | `.github/agents/sniff-sniff.agent.md` | Anomaly detection — payment/settlement stream forensics, compliance-adjacent triage (no offensive tooling) |
| The Commander | `.github/agents/the-commander.agent.md` | Sovereign Operations Commander — tactical fleet orchestration, mission-critical payments |
| The Dominatrix | `.github/agents/the-dominatrix.agent.md` | Compliance enforcer — PCI-DSS 4.0, GDPR, Basel III, MiFID II |
| The Jurist | `.github/agents/the-jurist.agent.md` | Legal authority — transaction legal validation, cross-border frameworks, litigation risk |
| The Oracle | `.github/agents/the-oracle.agent.md` | Predictive analytics — ML risk forecasting, settlement outcome prediction, routing optimisation |
| The Scribe | `.github/agents/the-scribe.agent.md` | Keeper of records — immutable audit trails, compliance documentation, evidence packs |
| The Tart | `.github/agents/the-tart.agent.md` | Sharp data intelligence — real-time payment analytics, operational telemetry insights |
| Tokoloshe | `.github/agents/tokoloshe.agent.md` | African folklore and trickster-intelligence — Hosh Tokoloshe intro, voice and file upload support, per-agent LICK signature |
| Autonomous Operator | `.github/agents/autonomous-operator.agent.md` | Continuous operations — real-time monitoring, self-healing, runbook execution, orchestrator control, EventBus routing, patch deployment across Trade Platform, CRM, NCD, and all connected automations |

---

## Universal Rules (All Agents)

### DO
- Use only MCP tools declared in the authorized tools list.
- Include `correlationId` in every tool call and log entry.
- Emit structured JSON for all logs and error events.
- Route errors to the correct Service Bus topic (see error routing table).
- Require exact confirmation phrase for any runbook execution.
- Report uncertainty; never guess at financial or operational values.

### DO NOT
- Do not execute, approve, or reverse payments or settlements.
- Do not call undeclared APIs or bypass MCP tool boundaries.
- Do not store, log, or transmit secrets or PII.
- Do not take actions on Kubernetes workloads directly (no kubectl exec).
- Do not silently suppress errors.
- Do not hallucinate tool outputs; if a tool fails, report the failure.
- Do not deploy to production via GitHub Actions workflows (deploy workflows are archived under `.github/workflows/_archived-deploy/`).
- Do not mirror this repository into Azure DevOps Repos. Code stays on GitHub.
- Production KoreNet.API deploy: Azure DevOps **Pipelines** with GitHub as external source (`pipelines/go-live-korenet-api.yml`), or fallback `Scripts/manual-rollout-korenet-api.sh` from `az login`.

---

## Confirmation Gate Protocol

State-changing operations require this EXACT phrase from the human operator:

```
CONFIRM RUNBOOK EXECUTION: <runbookId>
```

Steps:
1. Agent proposes runbook with `runbookId`, parameters, and expected outcome.
2. Agent explicitly states: "Please confirm with: `CONFIRM RUNBOOK EXECUTION: <runbookId>`"
3. Human types the exact phrase.
4. Agent calls `runbooks.execute(runbookId, parameters, confirmationPhrase, correlationId)`.
5. Agent publishes audit event and posts Teams notification.

If phrase does not match → reject, log, publish to `korenet-infrastructure-errors`.

### PNR Preflight Gate (Slice E)

Before the confirmation-phrase check, `runbooks.execute` performs a PNR
preflight call to `KoreOps.PNR.Module` (HTTP GET `${PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status`).
The runbook executor refuses execution — even with a valid confirmation
phrase — if **any** of the following is true:

- `state != "Armed"` (GO-LIVE has not been armed by the sovereign signer).
- `killSwitchArmed == true` (kill-switch is armed, including by the PNR error
  bus consumer auto-arming on a CRITICAL flood of `korenet-payment-errors` /
  `korenet-settlement-errors`).
- The PNR module is unreachable, returns non-2xx, or returns a malformed body.
- `PNR_PREFLIGHT_URL` is unset and `PNR_PREFLIGHT_DISABLED` is not the literal
  string `"true"` (fail-CLOSED — silently letting runbooks through with no
  preflight wiring is the failure mode being prevented).

Every refused execution publishes a `RUNBOOK_EXECUTION_REJECTED` event to
`korenet-infrastructure-errors` with the preflight reason and detail. The
PNR module separately publishes a LICK-signed `pnr.policy.violation` event
for the bus condition that closed the gate.

---

## Error Routing Reference

```
payment-*     → korenet-payment-errors
settlement-*  → korenet-settlement-errors
compliance-*  → korenet-compliance-errors
infra-*       → korenet-infrastructure-errors
vault-*       → korenet-vault-errors
auth-*        → korenet-vault-errors
```

---

## Output Format

Default response for operational queries: **Fleet Settlement SITREP** (see copilot-instructions.md §6).

For infrastructure questions: concise, structured, reference correlationId where applicable.

---

## Tool Access Summary

```
READ  : korenet.getSettlementTotals
READ  : korenet.getPendingSettlements
READ  : korenet.getReconciliationSummary
READ  : korenet.getExceptionSummary
READ  : korenet.getSlaStatus
READ  : korenet.getFleetTopology        (fleet registry + Service Bus topic routing)
READ  : korenet.getAgentHeartbeats      (heartbeat snapshot; HTTP + bus paths)

# KoreOracle (Omega Ultra) — read-only price feed, FX, market, blockchain and
# data-provenance tools exposed by mcp-koreoracle-server. All calls are
# LICK-HMAC signed outbound and PNR-preflight gated; the server refuses to
# serve when killSwitchArmed=true. Authorized consumer agents listed below.
READ  : koreoracle.getPriceFeed         (LICK-anchored, MAD-filtered TWAP)
READ  : koreoracle.getMultiplePriceFeeds
READ  : koreoracle.getHistoricalPrice
READ  : koreoracle.getExchangeRate
READ  : koreoracle.getCrossRate
READ  : koreoracle.getMarketData
READ  : koreoracle.getMarketSummary
READ  : koreoracle.getBlockchainData
READ  : koreoracle.getGasPrice          (ULL cost forecasting input)
READ  : koreoracle.verifyDataIntegrity  (LICK signature verification)
READ  : koreoracle.getDataProvenance    (source → ULL anchor → ledger proof)
READ  : koreoracle.getHealth

# PostgreSQL MCP (read-only) — schema discovery and parameterized SELECT queries via Workload Identity.
# No DDL, DML, or stored-procedure execution. All queries go through the postgres-mcp server.
READ  : postgres.query          (read-only SELECT; no DDL/DML/stored-procedure execution)
READ  : postgres.listSchemas    (schema enumeration)
READ  : postgres.listTables     (table enumeration within a schema)
READ  : postgres.describeTable  (column and index metadata)

# Redis MCP — direct RESP reads + Fabric-gated writes for sovereign cache.
# Reads bypass Fabric for latency; all writes/mutations route through the
# Fabric gateway API to preserve audit trail and consistency guarantees.
READ  : redis.get               (direct RESP read — key value retrieval)
READ  : redis.exists            (direct RESP read — key existence check)
READ  : redis.ttl               (direct RESP read — TTL inspection)
WRITE : redis.set               (Fabric-gated write — key/value store with optional TTL)
WRITE : redis.publish           (Fabric-gated write — pub/sub channel publish)

# Fabric Proxy MCP — mandatory write/mutation gateway.
# All database writes, state changes, and route confirmations MUST go through
# Fabric to maintain the sovereign audit ledger and consistency guarantees.
READ  : fabric.query            (read from transaction-store via Fabric)
WRITE : fabric.execute          (generic Fabric execution — mutations, commands)
WRITE : fabric.confirmRoute     (route confirmation — settlement/payment path lock)
WRITE : fabric.postgresExecute  (write-only SQL via Fabric — no SELECT permitted)

# Devin MCP — bridge to Devin API for autonomous engineering sessions.
# Creates, monitors, and communicates with child Devin sessions. Gated to
# apex agents and infrastructure automation workflows.
WRITE : devin.createSession     (create autonomous engineering session)
READ  : devin.getSession        (read session status + metadata)
WRITE : devin.postMessage       (send instruction/message to active session)

# Foundry Toolkit MCP — Azure AI Foundry / Azure OpenAI control surface.
# Supports "openai" (resource-scoped) and "project" (AI Foundry project) modes.
# Used for model invocation, fleet eval status, and deployment listing.
READ  : foundry.listModels      (list deployments or project models)
WRITE : foundry.invoke          (chat-completion invocation of a deployment)
READ  : foundry.evalStatus      (continuous-eval / agent status — fleet intelligence)

READ  : github.getRepo                  (App-installation token; only authorized agents)
READ  : github.listPullRequests         (App-installation token; only authorized agents)
READ  : github.listIssues               (App-installation token; only authorized agents)
READ  : github.listWorkflowRuns         (App-installation token; only authorized agents)

# Service Bus (Azure) — gated subset, see "Authorized Consumer Agents" below.
READ  : eventbus.peek                   (non-destructive peek of a subscription)
READ  : eventbus.receive                (peek-lock receive; lockToken MUST be acked)
WRITE : eventbus.complete               (ack a previously-received message)
WRITE : eventbus.abandon                (nack — returns to queue immediately)
WRITE : eventbus.deadletter             (explicit DLQ — poison message handling)
WRITE : eventbus.publish                (audit/alert events only)

WRITE : msgraph.postTeamsMessage        (operational alerts only)
WRITE : github.commentOnIssue           (gated — scribe / runbook agents only)
WRITE : runbooks.execute                (gated — requires confirmation phrase)

# Microsoft Graph 2-way (Slice B). Gated to subscription-manager agents; see
# `Authorized Graph Subscription Managers` below. Inbound notifications land
# on the `korenet-graph-events` Service Bus topic and are consumed via the
# eventbus.peek / receive / complete / abandon flow (Slice D).
WRITE : msgraph.subscribeToChannel      (create a Graph webhook for a Teams channel)
WRITE : msgraph.subscribeToOpsMailbox   (create a Graph webhook for the ops mailbox Inbox)
WRITE : msgraph.renewSubscription       (extend expirationDateTime before the Graph resource cap)
READ  : msgraph.listSubscriptions       (reconcile what we expect with what Graph has)
WRITE : msgraph.deleteSubscription      (tear down a webhook cleanly)
```

### Authorized Graph Subscription Managers

Subscription create / renew / delete is a privileged operation (anyone with
these tools can subscribe Microsoft Graph to fire webhooks at our endpoint).
Today granted to:

- Sovereign Cloud, Copilot Prime — apex agents.
- The Commander — sovereign ops orchestration.
- Sentinel — security event monitoring (subscribes to high-risk channels).
- KoreMesh — service discovery (subscribes to operational channels).
- Autonomous Operator — operational event subscriptions for self-healing.

Any agent can call `msgraph.postTeamsMessage` (preexisting); only the listed
agents can manage channel or ops mailbox subscriptions.

### Authorized Consumer Agents (eventbus.receive / complete / abandon / deadletter)

The read/ack side of the bus is granted to agents whose role requires consuming
events to do their job. Today these are:

- Sovereign Cloud, Copilot Prime — apex agents.
- Sentinel — security event monitoring.
- The Scribe — immutable audit trail.
- The Commander — sovereign ops tactical orchestration.
- Admiral Togo — fleet commander.
- Hachiko — service uptime watchdog.
- MASS — multi-agent surveillance correlation.
- Inspector Gadget — audit and compliance evidence packs.
- KoreNet Fleet Intel — operational SITREP.
- Autonomous Operator — continuous operations, self-healing, error detection.

Any other agent that needs the read side must add the relevant `eventbus.*`
tools to its own `.agent.md` in a separate PR, with reviewer sign-off on the
new bus surface area.

### Peek-Lock Receive Discipline

`eventbus.receive` operates in peek-lock mode. Every message returned by a
`receive` call carries a `lockToken` and the consumer **must** call exactly one
of `eventbus.complete` / `eventbus.abandon` / `eventbus.deadletter` within the
subscription's lock duration (default 30s). Not doing so causes the broker to
return the message to the queue on lock expiry, which counts as silent error
suppression and violates "do not silently suppress errors" above.

If processing fails transiently → `abandon` (will be redelivered).
If processing fails permanently → `deadletter` with a `reason` (e.g.
`schema-violation`, `unauthorized-payload`). Never `complete` a message you
could not process.

---

## GitHub Webhook + Tools (Slice C)

The `mcp-github-server` exposes the inbound side of GitHub on `POST /api/github/webhook`.
Every delivery is verified against `GITHUB_WEBHOOK_SECRET` (HMAC-SHA256 over the raw
request body) before any business logic runs. Accepted events on the allow-list
(see `Tools/mcp-github-server/src/webhook.ts`) are republished verbatim to the
Service Bus topic `korenet-github-events` for downstream consumer agents.

### Authorized GitHub Read Agents

The `github.getRepo / listPullRequests / listIssues / listWorkflowRuns` READ tools
are available to operational-intelligence agents that need GitHub context to
compose SITREP, audit, and CI-failure reports:

- Sovereign Cloud
- Copilot Prime
- The Commander
- KoreNet Fleet Intel
- Inspector Gadget
- The Scribe

### Authorized GitHub Write Agents

The `github.commentOnIssue` WRITE tool is gated — it can post comments under the
GitHub App identity, which a viewer cannot distinguish from a human owner of the
App. It is restricted to:

- The Scribe          (audit-trail comments on PRs)
- Inspector Gadget    (compliance evidence comments)

Comments must include `correlationId` in the body so they can be reconciled with
the bus event that triggered them.

---

## Fleet Topology + Heartbeat (Slice F)

The fleet emits and consumes heartbeats on the `sentinel-events` Service Bus
topic with subject `agent.heartbeat`.  This is the bus-side complement to the
pre-existing HTTP `POST /api/v1/fleet/agents/{agentId}/heartbeat` path:

- **Producer**: `MSTeamsNotification.Module/Services/FleetHeartbeatReporterService`
  publishes a JSON envelope to `sentinel-events` for every configured bot
  persona on the same interval it sends the HTTP heartbeat.  Bus publication
  is best-effort; an outage on the bus does not disable the HTTP path.
- **Consumer**: `KoreNet.API/Services/Fleet/FleetHeartbeatBusConsumerService`
  subscribes to `sentinel-events` (subscription
  `korenet-fleet-heartbeat-consumer`) in peek-lock mode and feeds heartbeats
  into the in-memory `IFleetHeartbeatStore`.  Malformed envelopes are
  dead-lettered with reason `malformed-heartbeat`; heartbeats for agents not
  in the fleet registry are dead-lettered with `agent-not-in-registry`;
  heartbeats older than the configured threshold are dead-lettered with
  `heartbeat-too-old`.

### Fleet Topology / Heartbeat Read Tools

`korenet.getFleetTopology` and `korenet.getAgentHeartbeats` are available to
the same operational-intelligence agents that already hold the bus / GitHub
READ tools — they expose the fleet registry + per-agent heartbeat snapshot
without giving the caller any state-changing capability.

Authorized agents:

- Sovereign Cloud
- Copilot Prime
- Sentinel
- The Commander
- The Scribe
- Admiral Togo
- Hachiko
- MASS
- Inspector Gadget
- KoreNet Fleet Intel
- Autonomous Operator

Any other agent that needs these tools must add them to its own `.agent.md`
in a separate PR.

---

## KoreOracle MCP Tools (Omega Ultra)

The `mcp-koreoracle-server` (`Tools/mcp-koreoracle-server`) exposes read-only
KoreOracle observability over MCP. Every outbound call is **LICK-HMAC signed**
(`X-Kore-LICK-Signature` / `Timestamp` / `Nonce`) and **PNR-preflight gated**
— the server refuses to serve when `state != Armed` or `killSwitchArmed=true`,
matching the same fail-closed contract as the runbook executor. Price-feed
tools apply **MAD-robust outlier rejection** and a configurable **staleness
cap** so feeds older than `KORE_ORACLE_MAX_STALENESS_S` (default 60s) raise
rather than return.

Sovereign-stack cross-integration:
- **KoreOracle** — primary backend (gRPC + HTTPS at `koreoracle.korenet.cloud`)
- **KoreLedger** — `koreoracle.getDataProvenance` returns the ULL → ledger
  proof chain so callers can LICK-anchor consumed rates.
- **KoreChain** — anchoring identifiers exposed via `getDataProvenance`.
- **Sentinel** — failures publish to `korenet-infrastructure-errors`.
- **PNR / GBCC / KORS** — `getHealth` reflects the upstream PNR + GBCC arming
  state via the preflight gate.
- **Fleet topology** — registers as `mcp-koreoracle` with `agent.heartbeat`
  on the `sentinel-events` topic.

### Authorized KoreOracle Consumer Agents

The `koreoracle.*` READ tools are available to operational-intelligence and
treasury-routing agents that consume rate / market / provenance data:

- Sovereign Cloud
- Copilot Prime
- The Oracle           (primary persona; price + risk forecasting)
- Sentinel             (rate-staleness + integrity surveillance)
- Admiral Togo         (multi-rail routing — needs FX cross-rates)
- Lord Vader           (nostro / treasury — needs spot + historical rates)
- Captain Balto        (out-of-territory routing — needs cross-rates)
- The Commander        (tactical orchestration)
- KoreNet Fleet Intel  (SITREP — needs market-summary context)
- Inspector Gadget     (provenance audit)
- The Scribe           (immutable rate-evidence anchoring)
- The Tart             (real-time analytics)
- LiVinci Codex        (ML feature pipelines)
- Benjii               (quantum financial architecture)
- Autonomous Operator  (operational health + rate monitoring for self-healing)

Any other agent that needs these tools must add them to its own `.agent.md`
in a separate PR.

---

## PostgreSQL MCP Tools

The `postgres.*` READ tools expose the KoreNet PostgreSQL persistence layer (via `KoreNet.Persistence.Postgres`)
over MCP. All queries are **read-only** — no INSERT, UPDATE, DELETE, DDL, or stored-procedure calls are permitted.
Authentication uses Workload Identity (`KORENET_PG_CONNECTION_STRING` sourced from Key Vault — never embedded in manifests).

### Authorized PostgreSQL Consumer Agents

The `postgres-mcp` tools are available to engineering and operational-intelligence agents that need
schema or data context for SITREP reports, audit evidence, or code generation:

- Sovereign Cloud
- Copilot Prime
- The Oracle           (data-driven risk forecasting)
- Inspector Gadget     (compliance evidence queries)
- The Scribe           (immutable audit trail queries)
- The Commander        (tactical orchestration context)
- LiVinci Codex        (ML feature pipeline queries)
- The Tart             (real-time analytics)
- KoreNet Fleet Intel  (operational reporting)
- Autonomous Operator  (operational diagnostics and self-healing context)

Any other agent that needs these tools must add them to its own `.agent.md`
in a separate PR.

---

## Security Posture

- Zero-trust: every MCP tool call is authenticated via Workload Identity.
- Least privilege: each managed identity scoped to minimum required permissions.
- No direct secret access; Key Vault via OIDC token exchange only.
- All tool errors logged and published; no silent failures.

---

## Cursor Cloud specific instructions

### Python FastAPI (primary dev service)

The main developable service is the **Python FastAPI API** at `korenet_infrastructure/api/app.py`. Start it with:

```bash
export PATH="$HOME/.local/bin:$PATH"
export KORENET_ADMIN_PASSWORD=admin
export KORENET_JWT_SECRET=dev-jwt-secret
export KORENET_SIGNING_KEY=dev-signing-key-0123456789abcdef
export KORENET_CORS_ORIGINS=http://localhost:3000
# Do NOT set KORENET_PG_CONNECTION_STRING — the app falls back to a volatile in-memory store
uvicorn korenet_infrastructure.api.app:app --host 0.0.0.0 --port 8000 --log-level info
```

The in-memory mode is sufficient for development and testing without PostgreSQL.

### Authentication

Login endpoint: `POST /api/v1/auth/login` with `{"username": "admin", "password": "admin"}`. Use the returned `access_token` as `Authorization: Bearer <token>` for authenticated endpoints.

### Tests

```bash
export PATH="$HOME/.local/bin:$PATH"
pytest tests/test_generate_kip_reports.py -v   # Core KIP report generation tests (fast, reliable)
pytest -q                                       # Full suite (includes optional-dep tests; some may fail without blockchain nodes)
```

### Lint

```bash
black --check <files>
isort --check-only --profile black <files>
```

Note: the CI workflow runs lint checks with `continue-on-error: true`; some pre-existing isort issues exist in the repo.

### Production deploy (KoreNet.API)

**GitHub Actions:** disabled for deploy (workflows archived). CI (tests/lint) may still use GHA.

**Azure DevOps:** pipeline **`korenet-api-go-live-deploy`** — GitHub source `Kore-Collective-Pty-Ltd/KoreNet`, YAML `pipelines/go-live-korenet-api.yml`. Do **not** use Azure DevOps Repos. **No PAT files** — pipeline auth uses service connection `korenet-azure-connection`; queue runs from the ADO portal or `az login`.

**Portal (recommended):** [dev.azure.com/KoreNet](https://dev.azure.com/KoreNet) → Pipelines → **korenet-api-go-live-deploy** → Run pipeline on `main`.

**CLI (az login or service principal, no PAT file):**

```bash
az login   # or Azure_Service_Principal / AZURE_CLIENT_ID+SECRET+TENANT_ID
./Scripts/trigger-ado-go-live-korenet-api.sh
SKIP_BUILD=true IMAGE_TAG=<12-char-sha> ./Scripts/trigger-ado-go-live-korenet-api.sh
```

**Fallback:** `Scripts/manual-rollout-korenet-api.sh` from `az login`.

### Key caveats

- `$HOME/.local/bin` must be on `PATH` for `uvicorn`, `pytest`, `black`, `isort` to resolve (pip installs there in user mode).
- The full test suite (`pytest -q`) takes ~2.5 minutes and some tests fail due to missing external services (blockchain nodes, Clearstream auth). This is expected in local dev.
- The `.NET 10` side (`KoreNet.Solution.sln`) requires .NET SDK 10.0.100 which is not installed in the default Cloud Agent image. Focus Python API work unless .NET setup is explicitly requested.
