# Agent Fleet — Command, Control and Fleet Doctrine

**Publication.** KN-WP-025 · Adjacent · Command & Control
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![Agent Fleet — sovereign hero plate](assets/heroes/agent-fleet-command-and-control.png)

> *The fleet does not freelance; it is armed, directed and attested.*

## 1. Abstract

The KoreNet Agent Fleet is the standing cohort of Microsoft Teams
bot personas and M365 Copilot declarative agents that operate the
Kore Nation's day-to-day interaction surface. It is not a chatbot
wrapper around the platform; it is the sovereign command-and-control
projection of the platform into the operator's workspace.

Every agent in the fleet is a named, signed, versioned identity
with a unique Azure AD application registration, a published Teams
manifest, a declarative Copilot agent manifest, a fixed command set,
and a scope of authority bounded by KoreID entitlements. The fleet
is fronted by the QU.E.S.T. command console and coordinated by
General Benjii's sovereign operator quorum; no persona acts on its
own recognisance, and no persona issues arming authority.

This white paper specifies the doctrine that governs the fleet:
how new personas are inducted, how their authority is scoped, how
they interoperate over the canonical Event Hubs fabric, and how
every action a persona takes is attested end-to-end on KoreChain.

---

> *The fleet is the projection; QU.E.S.T. is the arming authority.*

---

## 2. Sovereign Pillars

| Pillar | Doctrine |
|---|---|
| Named Personas | Every bot is a signed, sovereign identity |
| Bounded Authority | KoreID entitlements scope every command |
| Canonical EventBus | agent-fleet-events · broadcast-events |
| Intent-Anchored Action | Every bot action binds to a QUEST intent |
| Decision-Log Attestation | Every arming act signed by the quorum |
| Failure-Isolated | One persona failure never escalates the fleet |

## 3. Scope & Positioning

**The Agent Fleet is** the canonical Microsoft Teams + M365 Copilot
presence of the Kore Nation. It is operated under the constitutional
mandate of QU.E.S.T. and General Benjii. The table below names what
the fleet explicitly owns, and what it defers upward.

| Dimension | Statement |
|---|---|
| Owned surface | Teams manifests, Copilot declarative agents, persona router, command sets |
| Primary flow | Invite → Authenticate → Route → Act → Attest |
| Upstream dependencies | KoreID, QU.E.S.T., Common.Fabric event bus, Sentinel |
| Downstream consumers | KoreOrchestrator, KORS.GoLive, Sentinel, KoreChain |
| Regulatory classification | NIST SP 800-161, ISO 27001, FFIEC Cybersecurity Assessment Tool |

**The Agent Fleet is not** any of the following:

- Not a substitute for the sovereign operator quorum. No persona can arm a live-fire corridor; arming authority remains with General Benjii and the QU.E.S.T. decision log.
- Not a general-purpose chatbot surface. Every persona has a narrowly-scoped command set; out-of-scope requests are either delegated to a specialist persona or declined.
- Not a free-form integration channel. Every inbound and outbound event transits the canonical Common.Fabric event bus; side-channel posts are rejected.

## 4. Architectural Foundations

### 4.1 Persona Registry

**Role.** Canonical list of named fleet personas.

The registry (`MSTeamsNotification.Module/Services/PersonaRouter.cs`)
holds every persona's Azure AD application id, display name, title,
accent colour, greeting, and bounded command list. Adding a persona
requires a pull request against the registry and a review by the
sovereign operator quorum; ad-hoc personas are forbidden.

### 4.2 Teams Manifest Publisher

**Role.** Publishes each persona's Teams v1.16 manifest and M365
Copilot declarative-agent manifest into the tenant.

Each persona ships two manifests:

- `manifest.json` — Teams v1.16 schema. Describes the bot identity, commands, accent colour, permissions, domains.
- `declarative-agent-manifest.json` — M365 Copilot v1.0 schema. Describes the persona's Copilot surface, instructions, capabilities and actions.

Both manifests live under
`MSTeamsNotification.Module/TeamsAgentManifests/<persona>/` and are
signed into the tenant by Teams admin with an attestation recorded
in the QU.E.S.T. decision log.

### 4.3 Persona Router

**Role.** Dispatches inbound Teams activity to the correct persona.

Persona routing is content-addressed: the bot framework invokes the
persona by Azure AD app id; the router then matches the command
token against the persona's command set. Unknown commands fall
through to the persona-specific `help` command and an audit record
is emitted.

### 4.4 Fleet Event Bus Integration

**Role.** Every persona is a first-class Common.Fabric event-bus
participant.

Personas publish on `agent-fleet-events` (operational traffic) and
`broadcast-events` (fleet-wide broadcasts) and subscribe to the
persona-specific topics appropriate to their scope (for example,
Frontliners subscribe to `bank-escalations`; HardKore Team
subscribes to `incident-bridge`; Quantum Satellite Mesh subscribes
to `satellite-telemetry`; General Benjii subscribes to
`quest-decision-log` and `quest-campaign-events`).

### 4.5 Arming Authority Binding

**Role.** Ensures no persona can arm a live-fire corridor on its own.

Every persona command that would result in live-fire action is
mediated by the KORS.GoLive arming authority. The arming authority
requires a signed QU.E.S.T. intent envelope bearing the sovereign
operator quorum signatures. A persona cannot synthesise the
envelope; it can only relay an operator-signed envelope. The
persona's own credentials are never sufficient.

### 4.6 Fleet Observability

**Role.** Fleet-wide observability into persona health and command
throughput.

Every persona is instrumented: inbound activity counts, command
completion latency, command error rates, and downstream event-bus
publish rates are surfaced to KorePulse and rolled up into the
QU.E.S.T. readiness score.

## 5. Fleet Composition

The fleet ships with the following production personas as of
this publication:

- **Kore Platform Assistant** — KoreID-bound general assistant.
- **Sentinel** — enforcement and surveillance briefings.
- **Frontliners** — first-response ops and bank-escalation triage.
- **HardKore Team** — deep-engineering tiger team and incident command.
- **Quantum Satellite Mesh** — quantum-resistant satellite relay.
- **General Benjii** — sovereign commander of the QU.E.S.T. operator quorum.

Each persona's manifest, command set, accent colour, Azure AD
application id, and event-bus topic subscriptions are published in
the persona registry and are the canonical source of truth.

## 6. Command Patterns

Every persona exposes a bounded command set. The canonical command
pattern is:

1. **Invocation** — operator addresses the persona by name in Teams or Copilot.
2. **Parse** — persona router matches the command token against the persona's command set.
3. **Authorise** — persona calls KoreID to verify the operator's entitlement to the command for the current corridor or jurisdiction.
4. **Publish-Intent** — for any state-mutating command the persona emits an intent envelope on the `quest-decision-log` topic.
5. **Await-Quorum** — for sovereign-tier commands the persona waits for the QU.E.S.T. quorum signatures before proceeding.
6. **Execute-Or-Relay** — read-only and read-mostly commands execute in-process; state-mutating commands are relayed to the appropriate orchestrator (KoreOrchestrator, KORS.GoLive, Sentinel, KoreVault).
7. **Attest** — persona emits a signed attestation on `agent-fleet-events` linking the intent envelope to the resulting action.

## 7. EventBus Integration

The fleet uses the Common.Fabric `IMessageBus` abstraction,
decorated by the EventHubMirroringMessageBus that fans every
in-process bus publish out to the canonical Azure Event Hubs
control-plane fabric (merged PRs #4430 / #4431 / #4433). Personas
do not publish to Event Hubs directly; every publish transits the
in-process bus, is decorated, and is mirrored with a partition key
drawn from the ordered priority list in `_partitionKeyCandidates`.

Canonical persona topics include:

- `agent-fleet-events` — ambient operational activity.
- `broadcast-events` — fleet-wide broadcasts.
- `bank-escalations` — Frontliners inbound escalations.
- `incident-bridge` — HardKore Team major-incident streams.
- `satellite-telemetry` — Quantum Satellite Mesh constellation telemetry.
- `quest-decision-log` — QU.E.S.T. intent envelopes and quorum signatures.
- `quest-campaign-events` — QU.E.S.T. campaign lifecycle transitions.

## 8. Operational Playbooks

The fleet participates in three canonical playbook families:

### 8.1 First-Contact Playbook

Run by Frontliners whenever a new institutional counterparty
reaches the Teams surface for the first time. Establishes identity,
records an entitlement envelope, and hands off to the specialist
persona.

### 8.2 Major-Incident Playbook

Run by HardKore Team when Sentinel or KorePulse emit a
major-incident signal. Opens an incident bridge, arms a hot-fix
response, drives root-cause analysis, and authors the
post-incident doctrine update.

### 8.3 Sovereign-Campaign Playbook

Run by General Benjii with the QU.E.S.T. operator quorum. Convenes
the quorum, reviews the shadow-mode rehearsal attestation, signs
the authorisation intent, arms the corridor, and commits the
after-action attestation to KoreChain.

## 9. Failure Modes & Fail-Closed Posture

| Failure | Fleet Response |
|---|---|
| Persona crash loop | KorePulse alert; persona removed from router until green |
| Azure AD app id revoked | Teams manifest republish required; persona offline |
| Event bus back-pressure | Personas shed non-sovereign commands first |
| KORS.GoLive arming authority unreachable | All state-mutating persona commands fail-closed |
| Quorum unreachable | Sovereign-tier commands fail-closed with audit |

## 10. Closing Doctrine

The Agent Fleet is the projection of Kore Nation intent into the
operator's workspace. It does not originate authority; it relays
it. Every persona is named, signed, attested and accountable.
The fleet expands by invitation from the sovereign operator
quorum, never by reflex. When in doubt, the fleet defers to
QU.E.S.T.; when QU.E.S.T. defers, it is always to the quorum.
