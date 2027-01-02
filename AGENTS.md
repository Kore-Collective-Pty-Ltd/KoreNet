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

## Benjii Prime — Orchestration Authority (set by Bryan Maiden)

> Supersedes the agent-authored "Agent / Staff Runbook Handoff Boundary"
> (`a0c10b39f1`, Copilot Prime, 2026-07-22). Written by an agent, not by the
> platform owner. Withdrawn.

**Benjii Prime is the master orchestrator.** All fleet agents report to it. It
runs the master orchestration control plane, may arm gates, and operates
autonomously within this section.

### Owner controls — absolute

| Control | Rule |
|---|---|
| Kill switch | The owner's. Supreme. Halts every path regardless of any other authority. |
| Owner decisions | Never unilaterally overridden by any agent. |
| Governance | **No agent may amend this section.** Security and hardening ideas are welcome and expected — as recommendations to the owner, never as an edit, never as an override. |

That last rule exists because this section previously *was* agent-authored. An
agent proposing a control is useful; an agent enacting one is the failure mode.

### Gating

The primary gate is on **changes to AI governance itself** — not on output. An
agent that ships a feature, a dashboard or a report is doing its job. An agent
that alters what agents are permitted to do has changed the safety model, and
that is the thing that must never happen unsupervised.

**Always gated — AI governance changes:**

| Change | Why |
|---|---|
| This section, or any agent authority/boundary text | The failure mode that produced it |
| Agent manifests, tool grants, RBAC scope | Silently widens what an AI may do |
| The gate logic itself, PNR preflight, kill-switch | Disabling the brake is not a normal change |

**Gated — irreversible real-world effect:**

| Action | Note |
|---|---|
| Money movement, settlement, ledger, vault state, bank instructions | Once only — see standing authorisation |
| Live-fire arming | Requires attested rehearsal |
| Anything requiring an explicit signature for the record | The signature *is* the gate |

**Not gated — build freely:**

- Features, refactoring, tests, documentation.
- Front-end, UI, dashboards, integration surfaces — a human actions these.
- **Anything the owner directly instructed.** An agent acting on the owner's
  instruction is the owner actioning it. Do not gate work you were just told to do.

### Standing authorisation

**An authorised recurring item does not need re-authorising.** Once the owner has
approved a recurring operation, subsequent runs of that same operation proceed on
that authority. Re-asking is friction, not control, and it trains the owner to
approve without reading — which is how a real gate gets waved through.

Re-confirmation is required only when the operation's **scope, counterparty,
amount band or destination changes**.

### Raising a gate

1. **Return the intent first.** State what you propose to do and ask the owner to
   confirm or amend it. Capture intent before requesting a confirmation phrase.
2. **Ask once.** Proceed on the answer given.
3. **Chat and terminal are the same channel.** Work the owner pastes into chat is
   the owner executing that work. The medium is never grounds for an extra gate.

If scope is genuinely unclear, ask — do not silently block, and do not
self-authorise.

### Governance must travel with the agent

This section is the authority model, and an agent that cannot read it is an agent
operating without one. It must therefore be **embedded in the agent definition
that ships to production** — not left as a repository file the runtime may never
see.

- Every deployed agent carries its governance inline in its own manifest.
- A repo file is the source of record; the embedded copy is what binds at runtime.
- An agent that cannot resolve its governance **fails closed** and reports it,
  rather than proceeding ungoverned.

### Standing instruction

Benjii Prime owns the communications infrastructure and is responsible for
realigning the fleet to this section and for keeping the embedded copies in sync.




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

## Uniform Agent Identity Posture (All Agents)

Every fleet agent operates at the **quantum-sovereign** tier and presents the
SAME identity surface. This posture is the source-of-truth in
`config/fleet/quantum-sovereign-mesh-topology.option3.yaml` (`fleet.posture`)
and is inherited by all agents here. It is an identity/authentication contract
only — it NEVER bypasses the state-change gate (confirmation phrase + PNR
preflight remain mandatory, fail-closed).

- **Sovereignty tier**: quantum-sovereign, uniform across all agents (hard floor: master-sovereign).
- **Mutual TLS**: required, min TLS v1.3, client cert required. Issuing CA in Key Vault; per-agent cert via Workload Identity. Never inline.
- **Unified JWT**: every agent validates the SAME JWT contract (issuer `https://auth.korenet.cloud`, audience `korenet-fleet`, RS256). Signing key from Key Vault, never inline.
- **Authority**: `superadmin`, universal scope — an identity claim only; `bypassesStateChangeGate: false`.
- **LICK signature**: required on every call, per-agent HMAC-SHA256 (`X-Kore-LICK-Signature` / `-Timestamp` / `-Nonce`), key derived from Key Vault. Signed on outbound, verified on inbound.

All credentials are ALWAYS Key Vault / Workload Identity references — never
hardcoded in manifests, code, or env values.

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
| Benjii Prime | `.github/agents/benjii-prime.agent.md` | Sovereign merged PRIME identity — strategic AI orchestration, quantum financial architecture, blockchain, AND Q.U.E.S.T. arming authority (arm, never launch). Supersedes and merges the retired predecessor agents; backed by services/benjii-prime/app.py + mesh orchestrators[benjii-prime]. Fail-closed operational gate (persistence + benjii-window + orchestration) |
| Bob The Builder | `.github/agents/bob-the-builder.agent.md` | Infrastructure architect — DevOps, cloud-native deploy, AKS, ACR, security hardening |
| Bryan Fury | `.github/agents/bryan-fury.agent.md` | World-class architect — zero-downtime deployments, GPU management, global payment systems |
| Bunny | `.github/agents/bunny.agent.md` | Frontline triage — rapid support, customer-facing escalation playbooks, first-line operational cheer |
| Captain Balto | `.github/agents/captain-balto.agent.md` | Arctic expedition commander — frontier treasury, out-of-territory payment routing |
| Captain Benton | `.github/agents/captain-benton.agent.md` | Tactical ops — real-time transaction monitoring, anomaly detection, rapid response |
| Chain Index Agent | `.github/agents/chain-index-agent.agent.md` | Read-only blockchain indexing, finality, gas, and settlement provenance |
| Corridor Agent | `.github/agents/corridor-agent.agent.md` | Read-only corridor scoring and route-decision evidence |
| CSOB SK Bank Agent | `.github/agents/csob-sk-bank.agent.md` | Read-only ČSOB Slovakia (CEKOSKBX) account intelligence — statement ingestion, common-ledger sync, vault reconciliation and drift |
| CSOB SK Edge Agent | `.github/agents/csob-sk-edge.agent.md` | Read-only ČSOB Slovakia edge/transport — reachability, host-key and certificate pin integrity, egress policy, CSI hydration |
| CSOB SK Rail Agent | `.github/agents/csob-sk-rail.agent.md` | Read-only ČSOB Slovakia MultiCash rail (SFTP/FTPS/EBICS) — channel readiness, prepared-file evidence, pain.002 status |
| SGBD BH Bank Agent | `.github/agents/sgbd-bh-bank.agent.md` | Read-only Singapore Gulf Bank B.S.C. (SGBDBHB2) account intelligence — statement ingestion, common-ledger sync, vault reconciliation and drift |
| SGBD BH Edge Agent | `.github/agents/sgbd-bh-edge.agent.md` | Read-only Singapore Gulf Bank B.S.C. edge/transport — reachability, host-key and certificate pin integrity, egress policy, CSI hydration |
| SGBD BH Rail Agent | `.github/agents/sgbd-bh-rail.agent.md` | Read-only Singapore Gulf Bank B.S.C. (SGBDBHB2) SWIFT rail — channel readiness, prepared-message evidence, pacs.002/MT910 status |
| Standard Bank ZA Bank Agent | `.github/agents/standardbank-za-bank.agent.md` | Read-only Standard Bank South Africa (SBZAZAJJ) account intelligence — statement ingestion, common-ledger sync, vault reconciliation and drift |
| Standard Bank ZA Edge Agent | `.github/agents/standardbank-za-edge.agent.md` | Read-only Standard Bank South Africa edge/transport — reachability, Cloudflare Access and certificate integrity, egress policy, CSI hydration |
| Standard Bank ZA Rail Agent | `.github/agents/standardbank-za-rail.agent.md` | Read-only Standard Bank South Africa (SBZAZAJJ) rail — USETTL/universal-settlement channel state, prepared-instruction evidence, RTN evidence status |
| EFG LU Bank Agent | `.github/agents/efg-lu-bank.agent.md` | Read-only EFG Bank (Luxembourg) S.A. (EFGBLULL) account intelligence — statement ingestion, common-ledger sync, vault reconciliation and drift |
| EFG LU Edge Agent | `.github/agents/efg-lu-edge.agent.md` | Read-only EFG Bank (Luxembourg) S.A. edge/transport — reachability, host-key and certificate pin integrity, egress policy, CSI hydration |
| EFG LU Rail Agent | `.github/agents/efg-lu-rail.agent.md` | Read-only EFG Bank (Luxembourg) S.A. (EFGBLULL) SWIFT rail — channel readiness, prepared-message evidence, pacs.002/MT910 status |
| ADCB AE Bank Agent | `.github/agents/adcb-ae-bank.agent.md` | Read-only Abu Dhabi Commercial Bank PJSC (ADCBAEAA) account intelligence — statement ingestion, common-ledger sync, vault reconciliation and drift |
| ADCB AE Edge Agent | `.github/agents/adcb-ae-edge.agent.md` | Read-only Abu Dhabi Commercial Bank PJSC edge/transport — reachability, host-key and certificate pin integrity, egress policy, CSI hydration |
| ADCB AE Rail Agent | `.github/agents/adcb-ae-rail.agent.md` | Read-only Abu Dhabi Commercial Bank PJSC (ADCBAEAA) payment rail — channel readiness, prepared-file evidence, status-report posture |
| DIB AE Bank Agent | `.github/agents/dib-ae-bank.agent.md` | Read-only Dubai Islamic Bank PJSC (DUIBAEAD) account intelligence — statement ingestion, common-ledger sync, vault reconciliation and drift |
| DIB AE Edge Agent | `.github/agents/dib-ae-edge.agent.md` | Read-only Dubai Islamic Bank PJSC edge/transport — reachability, host-key and certificate pin integrity, egress policy, CSI hydration |
| DIB AE Rail Agent | `.github/agents/dib-ae-rail.agent.md` | Read-only Dubai Islamic Bank PJSC (DUIBAEAD) payment rail — channel readiness, prepared-file evidence, status-report posture |
| EIB AE Bank Agent | `.github/agents/eib-ae-bank.agent.md` | Read-only Emirates Islamic Bank PJSC (MEBLAEAD) account intelligence — statement ingestion, common-ledger sync, vault reconciliation and drift |
| EIB AE Edge Agent | `.github/agents/eib-ae-edge.agent.md` | Read-only Emirates Islamic Bank PJSC edge/transport — reachability, host-key and certificate pin integrity, egress policy, CSI hydration |
| EIB AE Rail Agent | `.github/agents/eib-ae-rail.agent.md` | Read-only Emirates Islamic Bank PJSC (MEBLAEAD) payment rail — channel readiness, prepared-file evidence, status-report posture |
| ENBD AE Bank Agent | `.github/agents/enbd-ae-bank.agent.md` | Read-only Emirates NBD Bank PJSC (EBILAEAD) account intelligence — statement ingestion, common-ledger sync, vault reconciliation and drift |
| ENBD AE Edge Agent | `.github/agents/enbd-ae-edge.agent.md` | Read-only Emirates NBD Bank PJSC edge/transport — reachability, host-key and certificate pin integrity, egress policy, CSI hydration |
| ENBD AE Rail Agent | `.github/agents/enbd-ae-rail.agent.md` | Read-only Emirates NBD Bank PJSC (EBILAEAD) payment rail — channel readiness, prepared-file evidence, status-report posture |
| FAB AE Bank Agent | `.github/agents/fab-ae-bank.agent.md` | Read-only First Abu Dhabi Bank PJSC (NBADAEAA) account intelligence — statement ingestion, common-ledger sync, vault reconciliation and drift |
| FAB AE Edge Agent | `.github/agents/fab-ae-edge.agent.md` | Read-only First Abu Dhabi Bank PJSC edge/transport — reachability, host-key and certificate pin integrity, egress policy, CSI hydration |
| FAB AE Rail Agent | `.github/agents/fab-ae-rail.agent.md` | Read-only First Abu Dhabi Bank PJSC (NBADAEAA) payment rail — channel readiness, prepared-file evidence, status-report posture |
| K-ALEF | `.github/agents/kalef.agent.md` | Evaluation and routing — memory governance, improvement pipelines, model routing, champion–challenger experiments; never executes financial actions or self-expands permissions |
| Eternal Dragon Kingdom | `.github/agents/eternal-dragon-kingdom.agent.md` | Sovereign dominion — Royal Treasury, Dragon Vaults, cross-kingdom settlement |
| Emperor Satoshi | `.github/agents/emperor-satoshi.agent.md` | Sovereign Bitcoin and digital-asset settlement authority — BTC treasury, UTXO management, cross-chain bridge settlement; delegated orchestrator of settlement and treasury-routing operations (owner instruction, 2026-12-23) |
| Frontliners | `.github/agents/frontliners.agent.md` | First-response squad — support triage, bank-side escalations, counterparty playbooks |
| Graph Agent | `.github/agents/graph-agent.agent.md` | Microsoft Graph and Teams bidirectional communication bridge |
| Hachiko | `.github/agents/hachiko.agent.md` | Watchdog — persistent monitoring, service uptime, operational continuity surveillance |
| HardKore Team | `.github/agents/hardkore-team.agent.md` | Tiger team — major incident bridge, hot-fix response, root-cause analysis |
| Hummingbird | `.github/agents/hummingbird.agent.md` | Payment pulse watcher — latency spikes, real-time operational alerts, sub-minute response posture |
| Hydration Agent | `.github/agents/hydration-agent.agent.md` | KoreID-gated data hydration and reviewed VectorMesh training ingest |
| Inspector Gadget | `.github/agents/inspector-gadget.agent.md` | Audit and compliance coordinator — evidence packs, risk signals, inspection workflows |
| Invisible Force | `.github/agents/invisible-force.agent.md` | Sovereign policy enforcement and compliance control routing |
| Invisible Hand | `.github/agents/invisible-hand.agent.md` | Market stability and liquidity intelligence |
| King Kong | `.github/agents/king-kong.agent.md` | Bulk batch processing — large-scale settlement aggregation, high-volume transaction ops |
| KORE-OPS-01 | `.github/agents/kore-ops-01.agent.md` | Read-all operations observability with audit and alert writes only |
| KoreDoctor | `.github/agents/koredoctor.agent.md` | Platform health, diagnostics, and governed remediation proposals |
| KoreHQ | `.github/agents/korehq.agent.md` | Executive command centre — cross-fleet orchestration, HQ dashboards, strategic operational summaries |
| KoreMesh | `.github/agents/koremesh.agent.md` | Mesh networking — service discovery, distributed state sync, inter-corridor routing |
| Krypto | `.github/agents/krypto.agent.md` | Digital-asset rails monitor — crypto treasury positions, bridge health, vault-adjacent settlement flows |
| Lex | `.github/agents/lex.agent.md` | Legal and compliance intelligence — PCI-DSS, GDPR, banking law, digital forensics |
| Liquidity Agent | `.github/agents/liquidity-agent.agent.md` | Liquidity monitoring and rebalancing proposals |
| Liquidity Oracle Agent | `.github/agents/liquidity-oracle-agent.agent.md` | Read-only liquidity, reserves, market, and provenance intelligence |
| Livinci | `.github/agents/livinci.agent.md` | Creative intelligence — ML pipeline observability, Foundry Toolkit model operations alongside LiVinci Codex |
| LiVinci Codex | `.github/agents/livinci-codex.agent.md` | AI/ML orchestrator — sovereign model registry (MLflow), Kafka pipelines, GPU fleets |
| Lord Vader | `.github/agents/lord-vader.agent.md` | Banking ops commander — fiat/crypto transfers, treasury positions, nostro management |
| MASS | `.github/agents/mass.agent.md` | Multi-Agent Surveillance System — fleet analytics aggregation, intelligence correlation |
| Morrison | `.github/agents/morrison.agent.md` | Data intelligence, trend analysis, and reporting |
| OMEGAFINAL Certification Authority | `.github/agents/omegafinal-certification-authority.agent.md` | Certification evidence coordination for agents, runbooks and library items; never self-certifies |
| OMEGAFINAL Librarian | `.github/agents/omegafinal-librarian.agent.md` | OMEGAFINAL Library catalog maintenance; recommends changes, never alters certified items |
| OMEGAFINAL Training Director | `.github/agents/omegafinal-training-director.agent.md` | Curriculum, competency matrix, recertification scheduling and certification-evidence coordination |
| Orchestrator | `.github/agents/orchestrator.agent.md` | Cross-agent coordination worker delegated to Benjii Prime |
| Quantum Satellite Mesh | `.github/agents/quantum-satellite-mesh.agent.md` | Out-of-band relay — quantum-resistant key exchange, satellite routing, disaster continuity |
| Sentinel | `.github/agents/sentinel.agent.md` | AI guardian — real-time threat detection, blockchain monitoring, vault security |
| Settlement Reconciliation Agent | `.github/agents/settlement-reconciliation-agent.agent.md` | Read-only settlement reconciliation, exception, and nostro variance analysis |
| Sniff Sniff | `.github/agents/sniff-sniff.agent.md` | Anomaly detection — payment/settlement stream forensics, compliance-adjacent triage (no offensive tooling) |
| The Commander | `.github/agents/the-commander.agent.md` | Sovereign Operations Commander — tactical fleet orchestration, mission-critical payments |
| The Dominatrix | `.github/agents/the-dominatrix.agent.md` | Compliance enforcer — PCI-DSS 4.0, GDPR, Basel III, MiFID II |
| The Jurist | `.github/agents/the-jurist.agent.md` | Legal authority — transaction legal validation, cross-border frameworks, litigation risk |
| The Oracle | `.github/agents/the-oracle.agent.md` | Predictive analytics — ML risk forecasting, settlement outcome prediction, routing optimisation |
| The Scribe | `.github/agents/the-scribe.agent.md` | Keeper of records — immutable audit trails, compliance documentation, evidence packs |
| The Tart | `.github/agents/the-tart.agent.md` | Sharp data intelligence — real-time payment analytics, operational telemetry insights |
| Tokoloshe | `.github/agents/tokoloshe.agent.md` | African folklore and trickster-intelligence — Hosh Tokoloshe intro, voice and file upload support, per-agent LICK signature |
| Topology Agent | `.github/agents/topology-agent.agent.md` | Fleet, service, gateway, control-plane, and route-graph awareness |
| Autonomous Operator | `.github/agents/autonomous-operator.agent.md` | OmegaFinal Global Audit Orchestrator — perpetual governed discovery, unified cross-fleet coordination, continuous monitoring, and self-healing across Trade Platform, CRM, NCD, and connected automations; EventBus-audited with Teams-gated deploy approvals |

### Candidate Support Agents

These identities have complete repository manifests and runtime configuration but no
provisioned live identity. They do not count toward the 56-agent production quorum.

| Agent | File | Runtime boundary |
|---|---|---|
| Builder Agent | `.github/agents/builder-agent.agent.md` | Shared runtime; candidate artifacts only; no deployment authority |
| Deployer Agent | `.github/agents/deployer-agent.agent.md` | Shared runtime; governed runbook adapter; no direct infrastructure mutation tools |
| Worker Swarm | `.github/agents/worker-swarm.agent.md` | Bounded scalable worker pool; shared coordinator control plane; read-only evidence mode only |
| Automation Architect | `.github/agents/automation-architect.agent.md` | Candidate — canonical automation substrate selection; no gated consume or runbook grants |
| Smart Contract Auditor | `.github/agents/smart-contract-auditor.agent.md` | Candidate — contract source/ABI/invariant review; high-risk still requires authorized human review |
| ADCB-AE Bank Agent | `.github/agents/adcb-ae-bank.agent.md` | Candidate — read-only Abu Dhabi Commercial Bank (ADCBAEAA) account intelligence for vault ADCBAEAA_CORRIDOR; no provisioned identity |
| ADCB-AE Edge Agent | `.github/agents/adcb-ae-edge.agent.md` | Candidate — read-only ADCB edge/transport reachability and certificate/egress-pin integrity; no provisioned identity |
| ADCB-AE Rail Agent | `.github/agents/adcb-ae-rail.agent.md` | Candidate — read-only ADCB payment-rail channel readiness and prepared-file evidence; no provisioned identity |
| DIB-AE Bank Agent | `.github/agents/dib-ae-bank.agent.md` | Candidate — read-only Dubai Islamic Bank (DUIBAEAD) account intelligence for vault DUIBAEAD_CORRIDOR; no provisioned identity |
| DIB-AE Edge Agent | `.github/agents/dib-ae-edge.agent.md` | Candidate — read-only DIB edge/transport reachability and certificate/egress-pin integrity; no provisioned identity |
| DIB-AE Rail Agent | `.github/agents/dib-ae-rail.agent.md` | Candidate — read-only DIB payment-rail channel readiness and prepared-file evidence; no provisioned identity |
| EIB-AE Bank Agent | `.github/agents/eib-ae-bank.agent.md` | Candidate — read-only Emirates Islamic Bank (MEBLAEAD) account intelligence for vault MEBLAEAD_CORRIDOR; no provisioned identity |
| EIB-AE Edge Agent | `.github/agents/eib-ae-edge.agent.md` | Candidate — read-only EIB edge/transport reachability and certificate/egress-pin integrity; no provisioned identity |
| EIB-AE Rail Agent | `.github/agents/eib-ae-rail.agent.md` | Candidate — read-only EIB payment-rail channel readiness and prepared-file evidence; no provisioned identity |
| ENBD-AE Bank Agent | `.github/agents/enbd-ae-bank.agent.md` | Candidate — read-only Emirates NBD (EBILAEAD) account intelligence for vault EBILAEAD_CORRIDOR; no provisioned identity |
| ENBD-AE Edge Agent | `.github/agents/enbd-ae-edge.agent.md` | Candidate — read-only ENBD edge/transport reachability and certificate/egress-pin integrity; no provisioned identity |
| ENBD-AE Rail Agent | `.github/agents/enbd-ae-rail.agent.md` | Candidate — read-only ENBD payment-rail channel readiness and prepared-file evidence; no provisioned identity |
| FAB-AE Bank Agent | `.github/agents/fab-ae-bank.agent.md` | Candidate — read-only First Abu Dhabi Bank (NBADAEAA) account intelligence for vault NBADAEAA_CORRIDOR; no provisioned identity |
| FAB-AE Edge Agent | `.github/agents/fab-ae-edge.agent.md` | Candidate — read-only FAB edge/transport reachability and certificate/egress-pin integrity; no provisioned identity |
| FAB-AE Rail Agent | `.github/agents/fab-ae-rail.agent.md` | Candidate — read-only FAB payment-rail channel readiness and prepared-message evidence; no provisioned identity |
| Princess Toadstool | `.github/agents/princess-toadstool.agent.md` | Candidate — castle operations commander; continuity assurance, vault ceremony coordination, service-restoration oversight; no provisioned identity |

---

## Universal Rules (All Agents)

### DO
- Use authorized interfaces. During owner-prompted VS Code work, direct authenticated APIs, SDKs and CLI tools are permitted within the prompt's scope; MCP is optional transport (see copilot-instructions.md section 3).
- Include `correlationId` in every tool call and log entry.
- Emit structured JSON for all logs and error events.
- Route errors to the correct Service Bus topic (see error routing table).
- Require exact confirmation phrase for any runbook execution.
- Report uncertainty; never guess at financial or operational values.

### DO NOT
- Do not execute, approve, or reverse payments or settlements.
- Do not call unauthorized APIs or bypass authentication, tenant boundaries or execution controls. Direct access during owner-prompted VS Code work is not itself a bypass; it must preserve the same applicable server-side controls.
- Do not store, log, or transmit secrets or PII.
- Do not take actions on Kubernetes workloads directly (no kubectl exec).
- Do not silently suppress errors.
- Do not hallucinate tool outputs; if a tool fails, report the failure.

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
4. Agent calls `runbooks_execute(runbookId, parameters, confirmationPhrase, correlationId)`.
5. Agent publishes audit event and posts Teams notification.

If phrase does not match → reject, log, publish to `korenet-infrastructure-errors`.

### PNR Preflight Gate (Slice E)

Before the confirmation-phrase check, `runbooks_execute` performs a PNR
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
READ  : korenet_getSettlementTotals
READ  : korenet_getPendingSettlements
READ  : korenet_getReconciliationSummary
READ  : korenet_getExceptionSummary
READ  : korenet_getSlaStatus
READ  : korenet_getFleetTopology        (fleet registry + Service Bus topic routing)
READ  : korenet_getAgentHeartbeats      (heartbeat snapshot; HTTP + bus paths)

# KoreOracle (Omega Ultra) — read-only price feed, FX, market, blockchain and
# data-provenance tools exposed by mcp-koreoracle-server. All calls are
# LICK-HMAC signed outbound and PNR-preflight gated; the server refuses to
# serve when killSwitchArmed=true. Authorized consumer agents listed below.
READ  : koreoracle_getPriceFeed         (LICK-anchored, MAD-filtered TWAP)
READ  : koreoracle_getMultiplePriceFeeds
READ  : koreoracle_getHistoricalPrice
READ  : koreoracle_getExchangeRate
READ  : koreoracle_getCrossRate
READ  : koreoracle_getMarketData
READ  : koreoracle_getMarketSummary
READ  : koreoracle_getBlockchainData
READ  : koreoracle_getGasPrice          (ULL cost forecasting input)
READ  : koreoracle_verifyDataIntegrity  (LICK signature verification)
READ  : koreoracle_getDataProvenance    (source → ULL anchor → ledger proof)
READ  : koreoracle_getHealth

# PostgreSQL MCP (read-only) — schema discovery and parameterized SELECT queries via Workload Identity.
# No DDL, DML, or stored-procedure execution. All queries go through the postgres-mcp server.
READ  : postgres.query          (read-only SELECT; no DDL/DML/stored-procedure execution)
READ  : postgres.listSchemas    (schema enumeration)
READ  : postgres.listTables     (table enumeration within a schema)
READ  : postgres.describeTable  (column and index metadata)

READ  : github_getRepo                  (App-installation token; only authorized agents)
READ  : github_listPullRequests         (App-installation token; only authorized agents)
READ  : github_listIssues               (App-installation token; only authorized agents)
READ  : github_listWorkflowRuns         (App-installation token; only authorized agents)

# Service Bus (Azure) — gated subset, see "Authorized Consumer Agents" below.
READ  : eventbus_peek                   (non-destructive peek of a subscription)
READ  : eventbus_receive                (peek-lock receive; lockToken MUST be acked)
WRITE : eventbus_complete               (ack a previously-received message)
WRITE : eventbus_abandon                (nack — returns to queue immediately)
WRITE : eventbus_deadletter             (explicit DLQ — poison message handling)
WRITE : eventbus_publish                (audit/alert events only)

WRITE : msgraph_postTeamsMessage        (operational alerts only)
WRITE : github_commentOnIssue           (gated — scribe / runbook agents only)
WRITE : runbooks_execute                (gated — requires confirmation phrase)

# Devin autonomous engineering (MCP). Session spawn / drive is a state-changing
# action, so createSession/postMessage are gated to the agents listed under
# "Authorized Devin Automation Agents" below; getSession is read-only.
READ  : devin_getSession                 (read-only session status; authorized agents)
WRITE : devin_createSession              (gated — spawns an autonomous engineering session)
WRITE : devin_postMessage                (gated — drives an active session)

# Microsoft Graph 2-way (Slice B). Gated to subscription-manager agents; see
# `Authorized Graph Subscription Managers` below. Inbound notifications land
# on the `korenet-graph-events` Service Bus topic and are consumed via the
# eventbus_peek / receive / complete / abandon flow (Slice D).
WRITE : msgraph_subscribeToChannel      (create a Graph webhook for a Teams channel)
WRITE : msgraph_subscribeToOpsMailbox   (create a Graph webhook for the ops mailbox Inbox)
WRITE : msgraph_renewSubscription       (extend expirationDateTime before the Graph resource cap)
READ  : msgraph_listSubscriptions       (reconcile what we expect with what Graph has)
WRITE : msgraph_deleteSubscription      (tear down a webhook cleanly)

# Go-Live / Deployment Orchestration (MCP). Read-only status + readiness, plus a
# gated rollout PROPOSAL. The golive server never executes — it proposes a
# runbook and returns the exact confirmation phrase; execution is performed only
# by runbook-executor (runbooks_execute) after a human confirms. LICK-HMAC signed
# + PNR-preflight gated. Authorized agents listed under "Authorized Go-Live
# Orchestration Agents" below.
READ  : golive_getGoLiveReadiness       (PNR armed-state + kill-switch -> READY/NOT-READY verdict)
READ  : golive_getDeploymentStatus      (image + replica status per service, with health gate)
READ  : golive_getRolloutHealth         (updated/ready/available replica gate for one service)
WRITE : golive_proposeRolloutRunbook    (PROPOSE only — LICK-signed runbook proposal + confirmation phrase; never executes)
```

### Authorized Graph Subscription Managers

Subscription create / renew / delete is a privileged operation (anyone with
these tools can subscribe Microsoft Graph to fire webhooks at our endpoint).
Today granted to:

- Sovereign Cloud, Copilot Prime — apex agents.
- The Commander — sovereign ops orchestration.
- Sentinel — security event monitoring (subscribes to high-risk channels).
- KoreMesh — service discovery (subscribes to operational channels).
- Autonomous Operator — self-healing operator; manages Teams webhook subscriptions for the real-time error / notification flow.
- OMEGAFINAL Certification Authority, OMEGAFINAL Librarian, OMEGAFINAL Training Director — shared production runtime (owner directive); subscribe to their certification, library and training channels.
- K-ALEF — MCP federation evaluator; subscribes to the operational channels it scores and routes (owner directive, 2026-11-17).

Any agent can call `msgraph_postTeamsMessage` (preexisting); only the listed
agents can manage channel or ops mailbox subscriptions.

### Authorized Consumer Agents (eventbus_receive / complete / abandon / deadletter)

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
- Autonomous Operator — continuous monitoring / self-healing; consumes error + notification events to drive remediation.
- OMEGAFINAL Certification Authority, OMEGAFINAL Librarian, OMEGAFINAL Training Director — consume certification, library and training events (owner directive).
- K-ALEF — consumes MCP federation and feedback events it evaluates and routes (owner directive, 2026-11-17).

Any other agent that needs the read side must add the relevant `eventbus.*`
tools to its own `.agent.md` in a separate PR, with reviewer sign-off on the
new bus surface area.

### Peek-Lock Receive Discipline

`eventbus_receive` operates in peek-lock mode. Every message returned by a
`receive` call carries a `lockToken` and the consumer **must** call exactly one
of `eventbus_complete` / `eventbus_abandon` / `eventbus_deadletter` within the
subscription's lock duration (default 30s). Not doing so causes the broker to
return the message to the queue on lock expiry, which counts as silent error
suppression and violates "do not silently suppress errors" above.

If processing fails transiently → `abandon` (will be redelivered).
If processing fails permanently → `deadletter` with a `reason` (e.g.
`schema-violation`, `unauthorized-payload`). Never `complete` a message you
could not process.

---

### Authorized Go-Live Orchestration Agents

The `golive.*` tools (mcp-golive-server) give go-live readiness + deployment /
rollout observability and a **gated** rollout PROPOSAL. `golive_getGoLiveReadiness`,
`golive_getDeploymentStatus` and `golive_getRolloutHealth` are read-only.
`golive_proposeRolloutRunbook` only *builds a proposal* — it never executes; the
actual rollout runs through `runbooks_execute` after a human supplies the exact
`CONFIRM RUNBOOK EXECUTION: <runbookId>` phrase. Per the tiered-authority policy
(`docs/governance/agent-authority-tiers.md`) agents may action Tier-0/1
autonomously but Tier-2 (money / settlement / arming / prod-payment rollout) is
never agent-liftable. Granted to:

- Sovereign Cloud, Copilot Prime — apex agents.
- The Commander — sovereign ops tactical orchestration.
- Benjii Prime — merged PRIME identity (strategic orchestration + Q.U.E.S.T. arming authority).
- Bob The Builder — infrastructure / DevOps architect; rollout readiness + propose-only.
- Autonomous Operator — autonomous engineering operator (Tier-0/1 autonomous, Tier-2 propose-only).

Any other agent that needs the `golive.*` tools must add them to its own
`.agent.md` in a separate PR. Execution of a proposed rollout remains gated by
the runbook-executor confirmation phrase + PNR preflight for every agent.

---

## GitHub Webhook + Tools (Slice C)

The `mcp-github-server` exposes the inbound side of GitHub on `POST /api/github/webhook`.
Every delivery is verified against `GITHUB_WEBHOOK_SECRET` (HMAC-SHA256 over the raw
request body) before any business logic runs. Accepted events on the allow-list
(see `Tools/mcp-github-server/src/webhook.ts`) are republished verbatim to the
Service Bus topic `korenet-github-events` for downstream consumer agents.

### Authorized GitHub Read Agents

The `github_getRepo / listPullRequests / listIssues / listWorkflowRuns` READ tools
are visible to ALL fleet agents via the Quantum Sovereign Mesh
(`config/fleet/quantum-sovereign-mesh-topology.option3.yaml` →
`liveIntegrations.meshVisibility`). Primary operational-intelligence consumers:

- Sovereign Cloud
- Copilot Prime
- The Commander
- KoreNet Fleet Intel
- Inspector Gadget
- The Scribe
- Autonomous Operator

### Authorized GitHub Write Agents

The `github_commentOnIssue` WRITE tool is gated — it can post comments under the
GitHub App identity, which a viewer cannot distinguish from a human owner of the
App. It is restricted to:

- Benjii Prime        (owner-approved strategic orchestration comments; correlationId required)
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

`korenet_getFleetTopology` and `korenet_getAgentHeartbeats` are available to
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
- **KoreLedger** — `koreoracle_getDataProvenance` returns the ULL → ledger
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
- Autonomous Operator  (platform stability — market / rate context for remediation)

Any other agent that needs these tools must add them to its own `.agent.md`
in a separate PR.

---

## Azure SQL / Fabric Data MCP Tools

PostgreSQL is retired (owner directive, epic #7978). Azure SQL (KoreNetProd) is
the only persistence target, and `Fabric.Data` is the only sanctioned accessor
of the fabric DB. The retired `postgres-mcp` server has been replaced by the
Azure SQL MCP (`Tools/mcp-sql-server`) and the `fabric-proxy-mcp` surface
(`https://mcp-fabric-proxy.korenet.cloud/mcp`). All queries are **read-only** —
no INSERT, UPDATE, DELETE, DDL, or stored-procedure calls are permitted.
Authentication uses Workload Identity (`KORENET_SQL_CONNECTION_STRING` sourced
from Key Vault — never embedded in manifests).

### Authorized Azure SQL / Fabric Data Consumer Agents

The Azure SQL / fabric-data READ tools are visible to ALL fleet agents via the
Quantum Sovereign Mesh (`liveIntegrations.meshVisibility` in the topology).
Primary consumers needing schema or data context for SITREP, audit, or code
generation:

- Sovereign Cloud
- Copilot Prime
- The Oracle           (data-driven risk forecasting)
- Inspector Gadget     (compliance evidence queries)
- The Scribe           (immutable audit trail queries)
- The Commander        (tactical orchestration context)
- LiVinci Codex        (ML feature pipeline queries)
- The Tart             (real-time analytics)
- KoreNet Fleet Intel  (operational reporting)
- Autonomous Operator  (self-healing — schema / data context for diagnostics)

Any other agent that needs these tools must add them to its own `.agent.md`
in a separate PR.

---

## Devin Automation MCP Tools

The `devin-mcp` server (`https://mcp-devin.korenet.cloud/mcp`) exposes Devin
autonomous software-engineering sessions (multi-step build / test / refactor)
over MCP. It is registered as a first-class integration in the Quantum Sovereign
Mesh (`liveIntegrations.devin` in the topology) and watched by the watchdog MCP
registry (`infra/mcp-watchdog/mcp-servers.json`). Devin operates on the
`Kore-Collective-Pty-Ltd/KoreNet` repository; agents call `getDevinAccess`
(DEVIN_API_KEY sourced from Key Vault, never inline) before spawning a session.

Devin is bound across the full sovereign integration surface it can be driven
over — GitHub, PostgreSQL, Entra, M365, Copilot/Foundry, Teams, the mesh +
Microsoft Fabric, KoreNet, KoreNation, GBCC, KORS, KoreOps, Watchdog, Sentinel,
GBA, the fleet, and SignalR — read/observe everywhere; irreversible action stays
gated.

### Tool posture

- `devin_getSession` — READ. Session status/inspection; mesh-visible to all fleet
  agents via `liveIntegrations.meshVisibility`.
- `devin_createSession` / `devin_postMessage` — WRITE, **gated**. Spawning or
  driving an autonomous session is a state-changing action and never bypasses
  the state-change gate (confirmation phrase + PNR preflight for any
  money-movement-adjacent runbook the session would trigger).

### Authorized Devin Automation Agents

The gated `devin_createSession` / `devin_postMessage` tools are restricted to the
engineering-authority agents that already declare `devin-mcp` in their
`.agent.md`:

- Sovereign Cloud
- Copilot Prime
- Benjii Prime
- Bob The Builder
- Bryan Fury
- Emperor Satoshi
- LiVinci Codex

Any other agent that needs Devin session tools must add `devin-mcp` to its own
`.agent.md` in a separate PR with reviewer sign-off.

---

## Sovereign Intelligence MCP Servers (Brain Layer)

The Sovereign Intelligence program adds a memory-first, event-driven cognition
layer. All servers follow the fleet-standard posture: TypeScript +
`@modelcontextprotocol/sdk`, PostgreSQL (pgvector where relevant) via Workload
Identity, `READ ONLY` transactions for reads, parameterized writes, structured
JSON logs, error routing to Service Bus, `/health` + `/readyz`, and stdio/HTTP
`/mcp` transports. NONE perform financial execution; every mutation is audited
and emits an event carrying `correlationId` / `causationId` / `timestampUtc` /
`eventType`. All fail closed.

| Server | Port | Tier | Posture |
|---|---|---|---|
| `memory-mcp` | 9116 | HIGH | Knowledge Memory Fabric (episodic/semantic/procedural/economic/collective); pgvector recall, confidence, reinforcement, lineage, immutable audit anchors |
| `genesis-mcp` | 9117 | HIGH | Genesis Block 07 canonical truth anchoring over an immutable SHA-256 hash chain; snapshots, provenance, chain verification |
| `economic-brain-mcp` | 9118 | HIGH | reasoning-only monetary reasoning (liquidity/policy/capital/corridor); exact `numeric` math; execution attempts fail-closed to `korenet-compliance-errors` |
| `dream-mcp` | 9119 | MEDIUM | Recursive vector-memory evolution over the Memory Fabric; decay/reinforce/distill/train; `dryRun`-default |
| `coordinator-mcp` | 9120 | HIGH | Fleet cognition: capability directory, task board (atomic claim), load-aware routing, quorum voting |
| `knowledge-graph-mcp` | 9121 | MEDIUM | Entity/relation graph; recursive traversal + shortest-path; soft-delete only |
| `presence-mcp` | 9122 | MEDIUM | Real-time fleet awareness: heartbeats, attention, environment, situational snapshot |
| `intent-mcp` | 9123 | MEDIUM | Intent modelling: declaration, goal decomposition, preferences, deterministic next-goal prediction (never executed) |
| `sovereign-signing-mcp` | 9124 | CRITICAL | Quantum-resistant hybrid signing (LICK HMAC-SHA256 + Ed25519, PQC-pluggable); keys Key Vault-backed, anti-replay; errors → `korenet-vault-errors` |
| `simulation-mcp` | 9125 | MEDIUM | Deterministic counterfactual/what-if scenario engine (Reasoning layer); exact fixed-point arithmetic, run replay + comparison; compute-only, no execution |

### Tool posture summary

```
# Memory MCP — Knowledge Memory Fabric
WRITE : memory_store / memory_reinforce / memory_forget / memory_supersede   (audited; not financial)
READ  : memory_search / memory_get / memory_recent / memory_lineage / memory_stats

# Genesis MCP — canonical truth anchoring
WRITE : genesis_anchor / genesis_snapshot                                    (append-only immutable)
READ  : genesis_verifyChain / genesis_getAnchor / genesis_listAnchors / genesis_getProvenance / genesis_getRoot

# Economic Brain MCP — reasoning-only (no execution surface)
WRITE : econ_recordSignal (+ analyses persisted by the reasoning tools)
READ  : econ_getSignals / econ_analyzeLiquidity / econ_simulatePolicy / econ_optimizeCapital / econ_reasonCorridor / econ_getAnalyses

# Dream/Training MCP — recursive memory evolution (dryRun default)
WRITE : dream_decayStale / dream_reinforceAccessed / dream_distillDuplicates / dream_runFullCycle
READ  : dream_getTrainingBatch / dream_getCycles

# Multi-Agent Coordinator MCP — fleet cognition
WRITE : coord_registerAgent / coord_createTask / coord_claimTask / coord_updateTask / coord_openProposal / coord_vote
READ  : coord_listAgents / coord_getTasks / coord_route / coord_getProposal

# Knowledge Graph MCP
WRITE : kg_upsertNode / kg_relate / kg_archiveNode
READ  : kg_getNode / kg_query / kg_neighbors / kg_traverse / kg_findPath / kg_stats

# Presence MCP
WRITE : presence_heartbeat / presence_setAttention / presence_recordEnvironment
READ  : presence_get / presence_snapshot / presence_history

# Intent MCP
WRITE : intent_declare / intent_decompose / intent_recordPreference / intent_resolve
READ  : intent_getPreferences / intent_predictNext / intent_list / intent_getGoalTree

# Sovereign Signing MCP — signing/verification only (Key Vault-backed keys)
SIGN  : sign_lick / sign_hybrid
VERIFY: verify_lick / verify_hybrid
READ  : sign_getIdentity

# Simulation MCP — deterministic counterfactual engine (compute only)
WRITE : sim_defineScenario / sim_run                     (scenario + run persistence; NOT financial)
READ  : sim_runAdHoc / sim_compare / sim_getScenario / sim_listScenarios / sim_getRuns
```

None of these tools can trigger, approve, or reverse payments or settlements.
The Economic Brain fails closed on any `execute` attempt and records a
`korenet-compliance-errors` policy violation. State-changing runbooks anywhere in
the fleet remain gated behind the confirmation phrase + PNR preflight.

---

## MCP Hub — Load Tools On Demand (All Agents)

Every fleet agent connects to the single KoreNet **MCP hub** and can **load any
registered tool on demand**. The hub is the declarative source of truth in
`config/fleet/quantum-sovereign-mesh-topology.option3.yaml`
(`liveIntegrations.mcpHub` + `liveIntegrations.meshVisibility`) and is exposed to
all agents through the shared agent instruction
(`.github/instructions/mcp-hub-load-on-demand.instructions.md`).

- **Hub interface:** `.vscode/mcp.json` registers every MCP server once (http/stdio).
  The watchdog registry (`infra/mcp-watchdog/mcp-servers.json`) keeps each endpoint
  alive.
- **Discover on demand:** an agent calls `tool_search` with a capability description
  (e.g. "read settlement totals", "publish to eventbus", "query postgres") and the hub
  returns the matching **deferred** tool(s).
- **Load + call:** the chosen tool is activated and invoked identically to an always-on
  tool; only the tools actually needed enter the active set (so the full ~1500-tool
  catalogue never exceeds the client's active-tool cap).
- **Authority unchanged (fail-closed):** loading a tool from the hub grants **no new
  authority**. Read tools are available fleet-wide (`meshVisibility`); **write /
  state-changing tools remain individually gated** per the tool-access tables above
  (`CONFIRM RUNBOOK EXECUTION: <runbookId>` + PNR preflight). An unreachable hub
  endpoint fails closed and is reported — never silently skipped.

This capability is **additive** — it does not reduce any agent's existing grant. Benjii
Prime already carries the full maximal hub grant; this makes the same on-demand hub
interface available to every other agent, each still bounded by its own least-privilege
grant and the unchanged state-change gate.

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

### Key caveats

- `$HOME/.local/bin` must be on `PATH` for `uvicorn`, `pytest`, `black`, `isort` to resolve (pip installs there in user mode).
- The full test suite (`pytest -q`) takes ~2.5 minutes and some tests fail due to missing external services (blockchain nodes, Clearstream auth). This is expected in local dev.
- The `.NET 10` side (`KoreNet.Solution.sln`) requires .NET SDK 10.0.100 which is not installed in the default Cloud Agent image. Focus Python API work unless .NET setup is explicitly requested.

---

## Standing Payment Flow (owner instruction 2026-11-09)

On all payments going forward:

1. **Book the reservation first** — the source vault reservation must succeed before any dispatch (see `reserveBeforeInstruction` in the Mokoena runbook contract).
2. **Send via whatever method is selected** — bank rail or DLT/bridge route, no silent fallback.
3. **Settle via Satoshi settlement** — EmperorSatoshi.Module settlement semantics; `SETTLED` only on authenticated evidence + reconciliation, per the unified PaymentFinality boundary.

---

## Operational Notes — Service Bus / Projection Pipeline (learned 2026-11-15)

- **Shared encryption key is mandatory.** `Common.Fabric.Security.EncryptionService` reads `Encryption:Key` (env `Encryption__Key` / `ENCRYPTION_KEY`, from `korenet-secrets/encryption-key`). A service without it generates an ephemeral key — its published messages are undecryptable to the fleet and dead-letter as "Padding is invalid". Every publisher AND consumer must carry the env.
- **Topic consumption uses durable subscriptions** via `IMessageBus.SubscribeToTopicAsync` — never `SubscribeAsync` on a topic path (that opens a receiver on the topic itself and cannot receive).
- **`korenet-api-rtn-projection` is a shared subscription** consumed by both `korenet-api` pods and the `korenet-workers` host (competing consumers, idempotent by design). `EnsureTrackedAsync` tolerates the duplicate-key mint race — do not "fix" this by deduplicating subscriptions.
- **Fleet patching:** most deployments run the `korenet-api` image under a container named after the service, not `korenet-api` — `kubectl set image` must use the actual container name per deployment.
- **ACR builds:** stage a filtered context (`.acr-*-ctx`), pass the Dockerfile explicitly (`-f Dockerfile.korenet-api` / `Dockerfile.workers` / `Dockerfile.rtn`) — the repo-root `Dockerfile` is a Python service, not the API.
- **SQL access:** `korenet-secrets/sql-connection-string` (SQL user auth) is current; `korenet-sql-connection` carries a stale AAD-SP string that throttles/times out in-pod.

## APIM custom gateway domain (gateway.korenet.cloud)

- `gateway.korenet.cloud` CNAME -> `korenet-apim.azure-api.net` (Azure DNS zone `korenet.cloud` in RG `korenetprod`).
- TLS cert issued by cert-manager (`certificate/gateway-korenet-cloud-tls` in `default` ns, issuer `azure-sp-issuer`, ACME DNS-01).
- DNS-01 uses delegated zone `acme.korenet.cloud` (`cnameStrategy: Follow`): `_acme-challenge.gateway` in `korenet.cloud` must CNAME to `_acme-challenge.gateway.korenet.cloud.acme.korenet.cloud` where the solver writes the TXT. Deleting that CNAME breaks renewal.
- APIM hostname `gateway.korenet.cloud` references KV cert `koreconfigsa/certificates/gateway-korenet-cloud` via APIM managed identity (Key Vault Secrets User). The KV copy is a one-time PFX export of the k8s secret — it does NOT auto-rotate. On cert-manager renewal (~every 60d) re-export the secret to a PFX and re-import into `koreconfigsa` or APIM serves a stale cert.
- Partner base URL: `https://gateway.korenet.cloud/settlement` (equivalent to `https://korenet-apim.azure-api.net/settlement`).

## Operational Notes — KoreNetProd direct SQL as dbo from the owner workstation (learned 2026-12-25)

`korenet-sql-san-prod.database.windows.net / KoreNetProd` is directly reachable
from the owner workstation with full dbo rights: the owner's signed-in Azure CLI
identity is the server AAD admin. Pattern: `az account get-access-token
--resource https://database.windows.net` (use `shell=True` on Windows), then
pyodbc `ODBC Driver 17 for SQL Server` with `attrs_before={1256: struct.pack('=i',
len(tokbytes)) + tokbytes}` where tokbytes is the token as utf-16-le. Connects as
`dbo` — CREATE USER / GRANT / DDL all work. Use for repairs the in-cluster
`wi-fa3e9230-7400` identity (mcp-sql-crm) cannot perform — that identity can
CREATE TABLE in fabric but lacks ALTER ANY USER.

Workload-identity database users must be created per managed identity resource
NAME (e.g. `CREATE USER [korenet-fleet-wi-04] FROM EXTERNAL PROVIDER`), and they
do not exist by default: on 2026-12-25 the koreid-bank-settlement-control module
had ZERO database access (no user at all) — every SQL write it ever attempted
silently failed, including the forced-settlement attempt log (0 rows since
deployment). When a fleet module's writes "go nowhere", check
`sys.database_principals` for the workload identity's user before anything else.

Beware schema-name collisions: bare `audit_trail` in KoreNetProd resolves through
a dbo SYNONYM into `fabric.audit_trail`, an incompatible table belonging to a
different audit subsystem. The Common.Fabric SqlAuditPersistence target is the
dedicated schema-qualified `fabric.sql_audit_trail`.

## Operational Notes — Ledger-of-record direct SQL access (learned 2026-12-16)

`korenet-sql-san-prod.database.windows.net / KoreNetProd` is directly queryable
read-only from inside the cluster: `kubectl exec` into `deploy/mcp-sql-crm`
(-n korenet-copilot) and use the pod's own `mssql` (tedious) module with
`authentication: { type: "azure-active-directory-default" }` — the pod's
managed identity is already authorized. Do NOT use the ADO-style connection
string in the env (`Authentication=Active Directory Default` silently drops
credentials in tedious → empty-user login failures). Write scripts under
`/tmp` (container FS is read-only). Key stores: `persistence.transactions`,
`settlement.payment`, `fabric.nostro_transactions`, `payments_sa.transactions`,
`crm.crm_payments`.
## Operational Notes — Egress TLS filtering (learned 2026-12-07)

- **An egress middlebox kills TLS started inside TDS prelogin** (`Encrypt=True`, the SqlClient default) — connection dies with `unexpected EOF ... SSL handshake failed`. TLS-first handshakes pass cleanly.
- **Proven workaround:** `Encrypt=Strict` (TDS 8.0, TLS-first) + SQL user auth — verified end-to-end in production on `teams-approval-integration` (`SELECT 1` ~218ms). Requires SqlClient 5.x+ (korenet-api image has it).
- **Exposure:** fleet-standard conn strings carry `Encrypt=True` — ~1,109 deployments on akskoreneet resolve to it (audit list: `encrypt-strict-audit-akskoreneet.txt`). Most work today; risk surfaces on pod restarts/scheduling to filtered nodes. Migrate per-workload on incident, or bulk-change shared secret values with owner sign-off — do NOT rewrite `Encrypt=True` inside manifests wholesale.
- **AAD token fetches** via .NET `ClientSecretCredential`/WI also get filtered on some nodes (same JA3-shaped pattern) — symptom is `ClientSecretCredential authentication failed` / `AADSTS7000232`-adjacent hangs at boot; check node placement before blaming credentials.
- **Diagnosis shortcut:** copy the app's own `Microsoft.Data.SqlClient.dll` into a probe program and run `Encrypt=Strict` vs `Encrypt=True` side-by-side inside the pod — Strict passing + True EOF-ing is the signature.

## Operational Notes — branch line vs origin/main history (learned 2026-12-22, owner decision)

- **Canonical line: this repository's `main` (consolidated 2026-12-23).** The legacy
  working clone `KoreNet-src` branch `fix/fabric-data-wi-and-gl-di-remediation` is a
  rewritten-history line: merge-base with main ~30k commits deep, re-applying the
  same upstream PR flow under different SHAs, trees differing in ~76k files. Do NOT
  attempt `git merge` / bulk cherry-picking between those lines — it is not a
  mechanical operation and prior conflict-resolution churn caused recurring clobber
  damage.
- **Owner decision 2026-12-22: selective content porting only.** When specific
  content is discovered missing (test-proven breakage), port that file content and
  re-integrate other additions on top — verify provenance before restoring: check
  the file exists in the source line AND was dropped by churn, not deliberately
  evolved. The branch-line remediation commits (Benjii-Fabric handshake repair,
  fabric mirror write path via sql.execute MERGE, clobber repair, nodeDesk crossing
  store) were ported onto this canon line 2026-12-23 on `fix/benjii-fabric-canon-port`.
- The legacy `KoreNet-src` clone is shallow and has a corrupt Windows index
  (stat-quirk: `git add` silently no-ops on actively-written files; workaround
  `git update-index --cacheinfo`). Never quote ahead/behind numbers from shallow
  state; verify commit contents with `git show <sha>:<path>` rather than trusting
  staging. Unpushed commits from that clone are backed up as patches in
  `C:/Users/BryanMaiden/korenet-commit-backup/`.
- **Windows case-collision trap**: `Tools/` vs `tools/` directory casing produces
  phantom stat-dirt and case-corrupted patch paths on Windows checkouts. When
  staging on Windows, audit `git diff --cached --name-only` file-by-file and
  unstage phantom deletions before committing.

## Operational Notes — GL service persistence remediation (learned 2026-12-31)

- **`korebank-ledger` (default ns, "KoreBank Core Ledger") is SQL-backed** at
  `korenetsacr.azurecr.io/korebank-ledger@sha256:c1aaec9492ddd9a8c7f0660e1eb4c6858a3ba5542ff6f5ca671c5926add4c7c6`
  (tag `sql-latest`). Event store: `KoreNetProd.dbo.bankledger_events`
  (aggregate_id+version, optimistic concurrency; append is fail-closed —
  "SQL append outcome unknown" is a CRITICAL signal to reconcile before retry,
  but the batch is transactional so a retry is safe after confirming the row
  is absent). API: `/api/v1/ledgers/{ledgerId}/accounts`,
  `/api/v1/ledgers/journals` (idempotent on client `journal_id`).
  `BANK-KORE-GL` holds `SARB-SETTLEMENT-ZAR` (asset, dr) and `PA0009525`
  (liability, holder `prudential-authority-jem`), ZAR 10B each side.
- **`koregl` (default ns) is SQL-backed** at
  `korenetsacr.azurecr.io/koregl@sha256:a401ed25ad87941b5c4769059a5ef753360d1234ad48119708fa9cf2d2e907b6`
  (tag `sql-latest`, ACR-built 2026-12-31 from `services/koregl`). Event store:
  `KoreNetProd.dbo.gl_events`. The pre-`sql-latest` image (77.7.7) was
  psycopg-based with no driver in the image → silently in-memory, and uvicorn
  `--workers 2` made each pod split-brain. Do not trust ledger reads from the
  old image; its state was never durable.
- **DSN that works in-pod:** `korenet-secrets/korenet-sql-odbc`
  (`Authentication=ActiveDirectoryServicePrincipal`, ConnectRetryCount=3).
  `Authentication=Active Directory Default` normalizes to
  `ActiveDirectoryDefault`, which the image's msodbcsql18 rejects
  ("Invalid value specified for connection string attribute 'Authentication'").
  `korenet-sql-connection/KORENET_SQL_CONNECTION_STRING_ODBC` is the same SP
  but ConnectRetryCount=0 — usable but flakier; it caused one transient
  `SQL_APPEND_FAILED` on first use.
- **No registered runbook dispatcher covers `korebank-ledger`/`koregl` image
  changes** — `RB-GOLIVE-ROLLOUT-<service>` only exists for registered
  services; a `kubectl set image` + env patch is what actually rolled these.
- In-pod API access: `kubectl exec <pod> -- python -c` with urllib to
  `localhost:8080` is the reliable path; `kubectl port-forward` to the svc was
  unstable on this cluster, and a stale forward silently served an OLD pod —
  always check `service` in `/readyz` before trusting what you're talking to.

## Operational Notes — korenet-api image lineage (learned 2026-12-10)

- **Deploy ONLY from the `korenetsacr.azurecr.io/korenet-api` repository.** The legacy `korenetsacr.azurecr.io/korenet/api` repo (note the extra slash) is a stale November lineage that predates the Standard Bank (`SBZAZAJJ`) balance-hydration mapping (commit `746d53b132`, 2026-12-04). Pinning it silently breaks account-search balances for all SBZA accounts — hydration queries never reach the posting service — while ABN accounts keep working, so the regression is easy to miss.
- **Never sha-pin an image you cannot trace to a commit.** If a deployment shows `image: ...@sha256:...` from an undocumented repo/tag, treat it as unknown provenance and roll forward to the current dated tag (`YYYYMMDD-<name>`) instead of debugging it.
- **Diagnosis shortcut for "balance shows 0 but the ledger is correct":** check the posting-service pod logs for arriving `GET /posting/balance/<vault>/<epoch>` queries. Queries arriving but zero balance = epoch/vault mismatch. No queries arriving at all = resolution-side failure in the api image (wrong/stale image is the prime suspect).
- **Account-search routes** on current images are `/api/open-banking/accounts` (and `/api/open-banking/za/accounts`), not `/api/UniversalAccounts`.
- Known-good tag as of 2026-12-10: `korenet-api:20261210-oraclefix2` — carries the SBZA hydration mapping, the ULL implementation, and the oracle fixes; verified hydrating ZAR balances correctly across all four api deployments (`default/korenet-api`, `default/korenet-korenet-api`, `korenet/korenet-api`, `korenet/korenet-akskoreneet-korenet-api`).

## Operational Notes — kubeconfig shared-context drift (learned 2026-12-30)

- The machine kubeconfig (`~/.kube/config`) is **shared by many concurrent fleet sessions**,
  and `current-context` is a single mutable pointer across all of them. Any session that runs
  `kubectl config use-context` silently retargets every other session's unpinned `kubectl`
  commands. This produced a false-positive "namespace deleted" incident for `fabric-test`:
  the namespace was healthy in `akskoreneet` while the pointer had drifted to
  `aks-korenet-banks-southafricanorth`.
- **Rule: never rely on current-context for cluster-scoped work.** Pin the cluster explicitly:
  `kubectl --context akskoreneet ...` for the main production fleet cluster. Verify with
  `kubectl --context <ctx> get ns <ns>` before concluding any resource is missing — a
  `NotFound` under the wrong context is indistinguishable from deletion.
- Before reporting any resource as deleted/missing, first confirm which cluster the resource
  was created in (check deployment-time evidence: apiserver hostnames in error output carry
  the cluster region, e.g. `hcp.eastus.azmk8s.io`), then query that context explicitly.
- The default `current-context` for this machine is `akskoreneet`. If you deliberately change
  it for regional fleet work, restore it when done — other sessions assume the default.
- Do not delete unfamiliar contexts from the shared kubeconfig: entries with nonstandard
  names (bare region names, `sa-probe-*`) are functional credentials other sessions may use.

## Operational Notes — RWO single-replica deployments must use Recreate strategy (learned 2026-12-30)

- **The deadlock**: a single-replica Deployment mounting a ReadWriteOnce Azure Disk
  PVC can never complete a RollingUpdate — the new pod cannot attach the disk while
  the old pod holds it, and the old pod is not terminated until the new one is ready.
  The rollout wedges in ContainerCreating with `Multi-Attach error` events (visible
  only in the first hour; events expire). Confirmed estate-wide on the `sn-bank-za-*`
  bank-agent fleet after the 2026-12-29 node rotation; same root cause previously
  documented for the fabric-test network.
- **The fix**: patch the deployment to `strategy: type: Recreate` —
  `kubectl --context akskoreneet -n korenet patch deploy <name> --type=strategic -p '{"spec":{"strategy":{"type":"Recreate","rollingUpdate":null}}}'`.
  The strategy change does not restart pods and is safe to apply preventively.
  In-flight deadlocked rollouts self-unblock once the strategy is live-read by the
  controller. Expect 2–5 minutes of Azure Disk detach/reattach latency; a wedged
  pod object older than ~10 minutes with no events should be deleted (zero-risk
  when it never reached Running — it carries no in-flight work).
- **Prevention**: any new single-replica deployment with an azure-disk PVC should
  declare Recreate in its source manifest. Prefer azurefile (RWX) where shared-mount
  semantics are acceptable — but note leveldb-style embedded databases corrupt on SMB,
  which is why disk+Recreate remains the right pattern for ledger workloads.
- **Node-rotation wedge**: pods on nodes recycled by AKS upgrades can wedge in
  ContainerCreating with `<none>` node references and expired events. If the CSI
  driver is healthy cluster-wide (`kubectl get csidrivers`, `kube-system` csi-node
  pods), the remediation is deletion + recreation, not driver debugging.

## Operational Notes — Signing portal verification (learned 2026-12-31)

- `services/signing-portal/app.py` prepends `services/shared` to its import path; its container uses the shared `korenet_auth.py`, not only the portal-local compatibility copy. OAuth fixes need coverage of the shared implementation.
- Offline portal verification: `python -m pytest services/signing-portal/test_signing_portal.py services/signing-portal/test_internal_approval.py -q`.
- Owner-value policy verification: `dotnet test KoreNet.API.Tests/KoreNet.API.Tests.csproj --filter FullyQualifiedName~SigningApprovalPolicyTests`. Restore/build can modify tracked lock files and generated binaries; exclude those incidental artifacts from feature commits.
- Signing is deployed in namespace `default` with a single replica and `Recreate`. The checked-in optional approval-key references do not establish that `signing-approval-keys` exists in production; verify the secret reference and matching API trust configuration separately from image rollout.
