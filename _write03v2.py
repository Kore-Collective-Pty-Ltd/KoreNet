import pathlib, textwrap

TARGET = pathlib.Path(r"C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\korechain-dlt\mesh-transport\sovereign-auditor\03-lab-runbook.md")

sections = []

sections.append("""# KoreChain-DLT — Mesh & Transport — Sovereign Auditor (KN-SA-DLT-MT) — Laboratory Runbook

> **Credential reference:** KN-CM-DLT-MT-SA-001  
> **Document version:** 3.0  
> **Classification:** Academy-Internal / Candidate-Restricted  
> **Retention:** Working artefacts 24 months; AuditBundle archives and Board findings 7 years.

---

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of the KoreChain-DLT Mesh and Transport Sovereign Auditor credential (`KN-SA-DLT-MT`). It defines the sandbox corridor topology, a fifteen-item pre-flight checklist, ten numbered audit exercises (L-01 through L-10), three advanced exercises (L-11 through L-13), an evidence submission framework, a post-session closure checklist, and the evaluation rubric. This document governs every formal laboratory session in this credential track.

Candidates arrive at the laboratory after completing the handbook readings assigned to the relevant curriculum week. The runbook presupposes handbook literacy at the Sovereign Auditor tier; definitions, doctrine, and regulatory anchor commentary from the handbook are assumed as background and are not restated here. Candidates who encounter conceptual gaps consult `02-handbook.md` directly. The invigilator does not re-teach handbook material during a formal laboratory session.

Every exercise in this runbook is framed as an audit procedure rather than a practitioner operation. The distinction is doctrinal. The practitioner builds, configures, and operates sovereign infrastructure. The Sovereign Auditor examines, verifies, classifies, and opines upon it. The candidate in this laboratory is acting in the role of Sovereign Auditor throughout. Candidates who approach exercises as practitioners rather than auditors consistently fail the completion standard because their outputs lack the required finding structure, regulatory anchor citations, and AuditBundle entries.

The primary instrument for every exercise is `korecli`, the sovereign command-line client. All commands are executed against the sandbox corridor `corridor:sandbox:mesh-transport-sa` under the candidate's own LICK-signed credentials. LICK signing uses HMAC-SHA256 for message authentication codes and RSA-4096 for asymmetric signing operations. Evidence artefacts are written to the candidate's evidence folder and submitted to the invigilator as the completion record for each exercise. No exercise passes on assertion alone; every pass criterion requires a machine-verifiable artefact that can be re-checked independently by the Board of Examiners.

The Bond of Honour is in force throughout every laboratory session. Any academic misconduct — including fabrication of evidence artefacts, use of another candidate's credentials, deliberate interference with the sandbox corridor, or any communication with parties outside the session that is intended to influence an invigilator assessment — is escalated to the Board of Examiners immediately and unconditionally. The invigilator records all escalations on the Bond ledger. A candidate under Bond inquiry may not progress to the next exercise until the inquiry is resolved; in cases of confirmed misconduct, the session is terminated and the Academy's standard academic integrity procedure is followed.

The sovereign evidence retention floor is seven years for all AuditBundle archives, audit opinions, and Board-level findings produced under this credential. Working artefacts produced in the laboratory are retained for twenty-four months unless a Bond of Honour inquiry is in progress at the twenty-four-month mark, in which case the affected artefacts are retained until the inquiry is formally closed by written determination of the Board of Examiners.

---

## 2. Sovereign Pillars

The seven Sovereign Pillars anchor every exercise in this runbook. Each exercise completion note must cite the pillar or pillars that the exercise evidences. A note that does not cite a pillar is considered incomplete and is returned to the candidate for revision before the session evidence bundle is accepted by the invigilator.

### Pillar I — Libp2p / gRPC Hybrid Transport with mTLS

The sovereign mesh uses a libp2p peer-discovery substrate combined with gRPC application-layer transport. Every data-plane connection is protected by mutual TLS. mTLS requires both the client and server to present valid certificates issued under the sovereign CA hierarchy. A connection that lacks a valid client certificate, uses an expired certificate, or uses a certificate chain that does not resolve to the sovereign root CA is rejected at the gateway layer without exception. Audit exercises in this runbook that touch transport configuration or cipher suite selection are anchored to this pillar.

### Pillar II — Gossip Discipline (Rate, TTL, Anti-Amplification)

Gossip propagation in the `GossipProtocol` subsystem is governed by three constraints: a maximum per-peer gossip rate, a message TTL that prevents indefinite propagation of stale records, and an anti-amplification coefficient that limits the fan-out ratio at each relay hop. Violations of gossip discipline produce audit findings under this pillar. The audit exercises that analyse evidence bundles for TTL compliance and relay fan-out ratios are anchored here.

### Pillar III — Peer Scoring and Eviction Doctrine

Every peer in the `PeerGraph` carries a live peer score computed by the `PeerScoreRubric`. Peers whose scores fall below the sovereign eviction threshold are subject to eviction under the `EvictionPolicy`. An eviction event must produce a signed eviction record that is anchored to the KoreChain within the ninety-second write SLO. Audit exercises that review topology discrepancies, eviction records, and peer score histories are anchored to this pillar.

### Pillar IV — NAT Traversal and Sovereign Edge Ingress

Peers operating behind NAT must use the `NATTraversalKit` to maintain routable addresses. The `NATTraversalKit` includes hole-punching, relay-assisted discovery, and the `QuicMultiplexer` for UDP multiplexing of QUIC sessions. Sovereign edge ingress through `CorridorSdn` applies ingress policy enforcement at the network boundary. Audit exercises that review topology completeness and node reachability evidence are anchored to this pillar.

### Pillar V — Transport Observability and Sovereign Routing Metrics

`MeshTelemetry` records all transport events in the `RouteTable`. The observability pipeline emits sovereign routing metrics that are accessible via the observability dashboard. Transport events not visible in the `MeshTelemetry` record are considered unwitnessed and are audit findings. Audit exercises that review trace spans, SLO compliance, and evidence bundle completeness are anchored to this pillar.

### Pillar VI — DDoS Posture and Throttled Ingress via KorePulse Signals

Throttled ingress at the `IngressThrottle` component is driven by KorePulse signals. The `DDoSShield` applies rate-limiting, burst-capping, and session-level filtering based on KorePulse signal values. A DDoS-posture audit must confirm that KorePulse signals are current, that the `IngressThrottle` parameters reflect the current threat posture, and that the `DDoSShield` configuration has been co-signed by a registered security authority within the required rotation window. Audit exercises that check ingress configuration and KorePulse signal currency are anchored to this pillar.

### Pillar VII — Evidence Over Assertion

This is the meta-pillar that governs the audit method itself. Every factual claim in a sovereign audit must be supported by a machine-verifiable evidence record. An auditor who writes "the corridor appears to be compliant" without citing specific `koremesh_id` values, `anchor_tx_id` values, and regulatory anchor references has not produced a sovereign audit — they have produced an opinion without basis. The Board of Examiners does not accept unsupported assertions. Candidates whose audit notes consist primarily of assertion will fail the relevant completion standard.

---

## 3. Corridor Topology

### 3.1 Sandbox Corridor Overview

Candidates work on the sovereign sandbox corridor `corridor:sandbox:mesh-transport-sa`. The corridor is topologically equivalent to the production corridor for audit purposes: it supports the same evidence schema, the same LICK signing requirements, the same SLO thresholds (ninety seconds for write operations, three hundred seconds for batch compactions), and the same regulatory anchor checks. The sandbox KoreChain anchors every fifteen minutes, matching the production cadence. The only differences are that node operator identities are sovereign-controlled test agents and no real financial settlement occurs.

The sandbox is physically isolated from production. No production data enters the sandbox under any circumstances. Evidence records produced in the sandbox carry a `corridor_class: sandbox` flag in their metadata. Candidates must not attempt to use sandbox credentials against production endpoints; such attempts are detected by the gateway layer, logged, and escalated to the invigilator as a potential Bond of Honour matter.

### 3.2 Sandbox Credentials

Each candidate receives the following at cohort opening:

- KoreID persona: `persona:kn:sandbox:mesh-transport:sa:candidate-<NNN>`
- Sovereign client configuration: `/home/candidate/.korenet/candidate-<NNN>.toml`
- LICK key family handle: `lick-family:sandbox:mesh-transport:sa:<NNN>`
- Track entitlement: `entitlement:mesh-transport:sandbox:sa`

Candidates must not share credentials. A candidate found using another candidate's persona handle or LICK key family is in immediate Bond breach. Shared credentials also invalidate the audit evidence because the evidence records carry the `persona_ref` as an immutable field; evidence produced under a shared or borrowed persona cannot be attributed to the candidate and is invalid.

### 3.3 Endpoint Map

| Endpoint | Host | Purpose |
|---|---|---|
| Sovereign Gateway | `gw.sandbox.mesh-transport.kore.net` | All client API calls |
| KoreMesh | internal via gateway | Peer graph and gossip layer |
| KoreChain.Validators | internal via gateway | Transport validation |
| KoreBridge | internal via gateway | Mesh transport relay |
| KoreChain Reader | `chain.sandbox.mesh-transport.kore.net` | Anchor verification |
| Observability | `obs.sandbox.mesh-transport.kore.net` | Trace and metric queries |
| Sentinel (read-only) | internal via gateway | Case and intervention queries |

### 3.4 Reset Discipline

- Sessions reset on sovereign cadence at 18:00 UTC daily.
- Mid-session resets are at invigilator discretion following a Bond infraction or a systemic infrastructure failure.
- A reset retains all evidence anchors already written to the sandbox KoreChain; it clears only the candidate's in-memory gateway state and the session's working variable environment.
- A candidate who loses evidence artefacts to a mid-session reset must notify the invigilator immediately; the invigilator records the event and may authorise a partial exercise repeat if the anchor trail is intact.
- Candidates who fail to notify the invigilator of a mid-session reset within five minutes of its occurrence are in breach of the session log obligation under the Bond of Honour.

### 3.5 Subsystem Reference

| Subsystem | Purpose | Audit exercises that reference it |
|---|---|---|
| `PeerGraph` | Live mesh topology | L-02, L-05, L-11, L-12 |
| `GossipProtocol` | Gossip discipline | L-01, L-02 |
| `MTLSHandshake` | Transport encryption | L-07 |
| `PeerScoreRubric` | Peer score computation | L-04, L-05 |
| `EvictionPolicy` | Peer eviction | L-05, L-12 |
| `MeshTelemetry` | Observability data | L-03, L-05 |
| `RouteTable` | Routing state | L-05 |
| `IngressThrottle` | DDoS throttling | L-04 |
| `DDoSShield` | DDoS protection | L-04 |
| `TransportAttestation` | Transport evidence signing | L-01, L-07 |
| `NATTraversalKit` | NAT traversal | L-05 |
| `QuicMultiplexer` | QUIC session multiplexing | L-07 |
| `SessionResumptionCache` | mTLS session resumption | L-07 |
| `MeshForensicsKit` | Historical state reconstruction | L-09, L-12 |
| `CorridorSdn` | Sovereign edge ingress | L-04 |

---

## 4. Pre-Flight Checklist

The following fifteen items must all be confirmed before any exercise commences. The candidate records the result of each check in the session log. The invigilator co-signs the session log at item 15. A session that proceeds without a completed pre-flight is not valid; evidence produced before pre-flight completion is not accepted. Invigilators who observe a candidate beginning an exercise before pre-flight completion are required to halt the exercise and require the candidate to complete the pre-flight.

**Item 1 — Persona acknowledgement.**
The candidate confirms their persona handle verbally and in writing in the session log. The invigilator verifies the handle against the cohort register. The candidate signs the session log to acknowledge receipt of their persona.

**Item 2 — Clock synchronisation.**
The candidate runs `korecli diagnostics clock-check` and confirms that clock drift is below 100 milliseconds. The clock drift value is recorded in the session log. Clock drift above 100 milliseconds causes LICK signature timestamp validation to fail; a drifting candidate must resynchronise before proceeding.

**Item 3 — SDK version.**
The candidate confirms the sovereign client SDK version against the Academy-mandated version for the current cohort. The version string is recorded in the session log. A version mismatch with the Academy mandate halts the session pending resolution.

**Item 4 — LICK key family verification.**
The candidate runs `korecli lick verify-test` with their LICK key family handle to sign a known test payload and verify the signature against KoreMesh. The verification result is recorded in the session log.

**Item 5 — KoreID certificate validity.**
The candidate confirms that their KoreID persona certificate is valid and has a remaining validity period of more than seven days. The expiry date and current date are recorded in the session log.

**Item 6 — Track entitlement confirmation.**
The candidate runs `korecli entitlements query --persona $CANDIDATE_PERSONA` and confirms that the response includes `entitlement:mesh-transport:sandbox:sa`. The response body is recorded in the session log.

**Item 7 — Corridor manifest version.**
The candidate runs `korecli mesh-transport manifest version --corridor corridor:sandbox:mesh-transport-sa` and records the manifest version in the session log. The version serves as the baseline for topology discrepancy analysis in L-05.

**Item 8 — Sandbox gateway health.**
The candidate confirms that `GET https://gw.sandbox.mesh-transport.kore.net/v1/health` returns HTTP 200 with `status: ok`. The full response body is recorded in the session log.

**Item 9 — KoreMesh health.**
The candidate confirms that `GET https://gw.sandbox.mesh-transport.kore.net/v1/koremesh/health` returns HTTP 200. The full response body is recorded in the session log.

**Item 10 — KoreChain reader connectivity and anchor freshness.**
The candidate queries the KoreChain reader and confirms that the last anchor transaction timestamp is within fifteen minutes of the check time. The anchor `tx_id` and timestamp are recorded in the session log.

**Item 11 — Observability dashboard.**
The candidate logs into the observability dashboard and locates their own trace spans by filtering on their persona handle. The span count for the current session date is recorded. A zero count is expected; the candidate confirms the dashboard is reachable and responsive.

**Item 12 — Sentinel case check.**
The candidate confirms that the Sentinel case dashboard shows zero open Sentinel cases against their persona. The dashboard response body is recorded. A non-zero case count must be escalated to the invigilator before the session proceeds.

**Item 13 — Evidence folder structure.**
The candidate creates the evidence folder hierarchy for today's exercises: `./evidence/L-01/` through `./evidence/L-10/`, plus advanced folders if scheduled. Folder paths are recorded in the session log.

**Item 14 — Invigilator Bond ledger acknowledgement.**
The invigilator records the session date, candidate persona, and cohort reference on the Bond ledger. The ledger entry reference is recorded in the session log.

**Item 15 — Bond of Honour declaration.**
The candidate recites the Bond of Honour text aloud in the presence of the invigilator. The invigilator counter-signs the session log. The counter-signature timestamp is recorded. No exercise may begin before this item is complete.

---

## 5. Lab Exercises

### 5.1 L-01 — Review Transport Evidence Bundle

**Outcome mapping.** LO-MT-SA-01, LO-MT-SA-10.

**Objective.** The candidate retrieves and reviews a transport evidence bundle from the sandbox KoreMesh, confirms completeness of all required fields against the canonical data model, identifies any anchor gaps against the ninety-second write SLO, and documents findings in a structured audit note.

**Pre-conditions.** Pre-flight complete. Candidate holds `entitlement:mesh-transport:sandbox:sa`. The sandbox corridor has been active for at least one hour.

**Sovereign commands.**

```bash
korecli mesh-transport evidence list \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --module koremesh \\
  --from "2026-04-28T00:00:00Z" \\
  --to "2026-04-28T23:59:59Z" \\
  --out ./evidence/L-01/evidence-bundle.json

korecli mesh-transport evidence verify-bundle \\
  --input ./evidence/L-01/evidence-bundle.json \\
  --required-fields koremesh_id,corridor_ref,persona_ref,state_code,anchor_tx_id,lick_key_ref,recorded_at \\
  --out ./evidence/L-01/bundle-completeness.json

korecli chain reader verify-anchors \\
  --input ./evidence/L-01/evidence-bundle.json \\
  --chain-reader chain.sandbox.mesh-transport.kore.net \\
  --out ./evidence/L-01/anchor-verification.json
```

**Expected output.**
- `evidence-bundle.json`: one or more records with all required fields populated. State codes are 1 (ACCEPTED) or 3 (ANCHORED). No record has `anchor_pending=true` unless it falls within the current ninety-second write window.
- `bundle-completeness.json`: zero missing-field violations.
- `anchor-verification.json`: each `anchor_tx_id` resolves successfully on the sandbox KoreChain reader.

**Completion standard.** The candidate submits all three artefacts and writes a structured audit note of no fewer than five sentences covering: total records reviewed, any missing fields, any anchor gaps, the LICK key family used, the relevant sovereign pillar, and the audit conclusion. A note that omits any of these elements is returned for revision.

**Evidence artefacts.**
- `./evidence/L-01/evidence-bundle.json`
- `./evidence/L-01/bundle-completeness.json`
- `./evidence/L-01/anchor-verification.json`
- `./evidence/L-01/audit-note.txt`

**Common errors.**
- Omitting `--module koremesh` returns records from all modules and makes per-module completeness analysis ambiguous.
- Specifying a date range before the corridor's active window returns an empty bundle. Verify the corridor start time first.
- Assuming that a non-null `anchor_tx_id` implies a valid anchor without running the verification step.
- Using the current clock time as `--to` when a full-day window is required; specify end-of-day UTC explicitly.

---

### 5.2 L-02 — Verify Relay Chain-of-Custody

**Outcome mapping.** LO-MT-SA-02, LO-MT-SA-07.

**Objective.** The candidate traces the relay chain-of-custody for `GossipProtocol` records from the originating `PeerGraph` event through to the final KoreChain anchor, confirming that the `correlation_id` chain is unbroken at every relay hop.

**Pre-conditions.** L-01 completed. Evidence bundle available at `./evidence/L-01/evidence-bundle.json`.

**Sovereign commands.**

```bash
korecli mesh-transport audit trace-correlation \\
  --input ./evidence/L-01/evidence-bundle.json \\
  --chain-reader chain.sandbox.mesh-transport.kore.net \\
  --out ./evidence/L-02/correlation-trace.json

korecli mesh-transport audit relay-custody \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --from "2026-04-28T00:00:00Z" \\
  --to "2026-04-28T23:59:59Z" \\
  --out ./evidence/L-02/relay-custody.json

korecli mesh-transport audit custody-gaps \\
  --correlation-trace ./evidence/L-02/correlation-trace.json \\
  --relay-custody ./evidence/L-02/relay-custody.json \\
  --out ./evidence/L-02/custody-gaps.json
```

**Expected output.**
- `correlation-trace.json`: a complete chain for every `correlation_id`; each entry carries the hop timestamp, relay node identifier, and signed witness reference.
- `relay-custody.json`: each relay hop with a signed witness record at each transition point.
- `custody-gaps.json`: zero chain breaks in a compliant corridor. Any gap is an audit finding requiring severity classification and regulatory anchor citation.

**Completion standard.** A chain-of-custody summary naming each witness node, the timestamp of each relay event, the signed record reference at each hop, and the `custody-gaps.json` verdict. Any broken chain is escalated as a Severity-1 finding with a regulatory anchor citation.

**Evidence artefacts.**
- `./evidence/L-02/correlation-trace.json`
- `./evidence/L-02/relay-custody.json`
- `./evidence/L-02/custody-gaps.json`
- `./evidence/L-02/custody-summary.txt`

**Common errors.**
- Confusing `correlation_id` with `koremesh_id`. The `correlation_id` spans the full chain; the `koremesh_id` is local to the KoreMesh record.
- Skipping the `custody-gaps` command. Candidates who skip this step may miss breaks where a witness signature on one hop is cryptographically invalid.
- Not consulting the relay agreement log when a `correlation_id` appears in multiple corridors. Absent documentation of a relay agreement, the cross-corridor appearance is a Severity-1 contamination finding.

---

### 5.3 L-03 — Audit Node SLO Compliance

**Outcome mapping.** LO-MT-SA-05, LO-MT-SA-06.

**Objective.** The candidate audits the sandbox mesh for SLO compliance over a twenty-four-hour window, identifying any transport event that exceeded the ninety-second write SLO or the three-hundred-second batch compaction SLO, classifying each violation by severity, and confirming whether a sovereign compaction-lag waiver exists for each out-of-SLO record.

**Pre-conditions.** Pre-flight complete.

**Sovereign commands.**

```bash
korecli mesh-transport evidence verify-anchors \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --slo-write-seconds 90 \\
  --slo-compaction-seconds 300 \\
  --from "2026-04-28T00:00:00Z" \\
  --to "2026-04-28T23:59:59Z" \\
  --out ./evidence/L-03/slo-violations.json

korecli mesh-transport evidence slo-summary \\
  --input ./evidence/L-03/slo-violations.json \\
  --out ./evidence/L-03/slo-report.json

korecli mesh-transport audit waiver-check \\
  --violations ./evidence/L-03/slo-violations.json \\
  --waiver-registry waiver-registry:sandbox:mesh-transport \\
  --out ./evidence/L-03/waiver-status.json
```

**Expected output.**
- `slo-violations.json`: each record where `anchor_pending=true` beyond the applicable SLO threshold with the overrun duration in seconds.
- `slo-report.json`: aggregate counts — total records, write SLO violations, compaction SLO violations, records with approved waivers.
- `waiver-status.json`: for each violation, whether a corresponding waiver record exists with a valid approval timestamp, an identified approving authority, and a stated reason.

**Completion standard.** A written findings summary per violation stating: `koremesh_id`, applicable SLO, overrun duration, waiver status, severity classification per the handbook severity matrix, and relevant sovereign pillar. Any violation without a waiver is a finding. Any violation with an expired, unsigned, or unauthorised waiver is also a finding.

**Evidence artefacts.**
- `./evidence/L-03/slo-violations.json`
- `./evidence/L-03/slo-report.json`
- `./evidence/L-03/waiver-status.json`
- `./evidence/L-03/findings-summary.txt`

**Common errors.**
- Omitting explicit SLO threshold flags causes the command to apply defaults that may not match sovereign doctrine.
- Classifying all violations as Severity-2 without checking whether the violation occurred during an approved maintenance window.
- Not verifying the waiver issuer's entitlement authority; a waiver signed by an unauthorised persona is invalid.

---

### 5.4 L-04 — Check Corridor Entitlements for Mesh Operators

**Outcome mapping.** LO-MT-SA-04, LO-MT-SA-09.

**Objective.** The candidate reviews the corridor entitlement register, confirms that each active mesh operator holds the correct entitlement for operations they performed during the audit window, and identifies any entitlement gap, excess, or temporal mismatch. The candidate also audits DDoS posture under Pillar VI.

**Pre-conditions.** Pre-flight complete.

**Sovereign commands.**

```bash
korecli mesh-transport entitlements list \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --out ./evidence/L-04/entitlement-register.json

korecli mesh-transport audit entitlement-crosscheck \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --evidence-input ./evidence/L-01/evidence-bundle.json \\
  --entitlements-input ./evidence/L-04/entitlement-register.json \\
  --out ./evidence/L-04/entitlement-gaps.json

korecli mesh-transport audit entitlement-temporal \\
  --evidence-input ./evidence/L-01/evidence-bundle.json \\
  --entitlements-input ./evidence/L-04/entitlement-register.json \\
  --out ./evidence/L-04/entitlement-temporal-check.json

korecli mesh-transport audit dDoS-posture \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --out ./evidence/L-04/dDoS-posture.json
```

**Expected output.**
- `entitlement-register.json`: all active entitlement assignments with handle, `persona_ref`, valid-from, valid-to, and issuing authority.
- `entitlement-gaps.json`: any persona in the evidence bundle whose entitlement does not cover the recorded operation.
- `entitlement-temporal-check.json`: whether each entitlement was valid at the `recorded_at` timestamp of each evidence record.
- `dDoS-posture.json`: current `IngressThrottle` parameters, KorePulse signal currency, and `DDoSShield` co-signature status.

**Completion standard.** Each entitlement gap, excess, and temporal mismatch documented with: `persona_ref`, operation performed, `recorded_at` timestamp, entitlement status at that timestamp, and whether the gap constitutes a Bond of Honour matter. DDoS posture report must state whether KorePulse signals are within the required rotation window and whether the `DDoSShield` co-signature is valid.

**Evidence artefacts.**
- `./evidence/L-04/entitlement-register.json`
- `./evidence/L-04/entitlement-gaps.json`
- `./evidence/L-04/entitlement-temporal-check.json`
- `./evidence/L-04/dDoS-posture.json`
- `./evidence/L-04/entitlement-audit-note.txt`

**Common errors.**
- Assuming that an entitlement valid at the current audit time is sufficient to cover operations performed during the audit window.
- Treating entitlement excess as a fault. Excess is informational; it must be documented but does not constitute a violation unless the excess entitlement was actively used to perform an unauthorised operation.
- Omitting the DDoS posture check, leaving Pillar VI unaddressed.

---

### 5.5 L-05 — Review Mesh Topology for Undocumented Nodes

**Outcome mapping.** LO-MT-SA-01, LO-MT-SA-12.

**Objective.** The candidate compares the live mesh topology against the corridor manifest, identifies any node present in the live topology but absent from the manifest, and produces a topology discrepancy report classifying each discrepancy by type and severity.

**Pre-conditions.** Pre-flight complete. Corridor manifest version recorded at pre-flight item 7.

**Sovereign commands.**

```bash
korecli mesh-transport topology describe \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --out ./evidence/L-05/live-topology.json

korecli mesh-transport manifest describe \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --out ./evidence/L-05/corridor-manifest.json

korecli mesh-transport audit topology-diff \\
  --live ./evidence/L-05/live-topology.json \\
  --manifest ./evidence/L-05/corridor-manifest.json \\
  --out ./evidence/L-05/topology-discrepancy.json

korecli mesh-transport audit eviction-records \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --from "2026-04-28T00:00:00Z" \\
  --to "2026-04-28T23:59:59Z" \\
  --out ./evidence/L-05/eviction-records.json
```

**Expected output.**
- `live-topology.json`: every peer in the `PeerGraph` with node identifier, liveness status, and peer score.
- `corridor-manifest.json`: every node authorised for the corridor with the authorisation timestamp.
- `topology-discrepancy.json`: nodes in live topology but absent from manifest; nodes in manifest but absent from live topology.
- `eviction-records.json`: all eviction events with the evicting authority, timestamp, and LICK co-signature reference.

**Completion standard.** Each discrepancy classified as: (a) undocumented node — present in live topology, absent from manifest (Severity-2); (b) absent authorised node; or (c) stale manifest entry — in manifest but evicted with a valid eviction record. Each classification must be supported by evidence field citations.

**Evidence artefacts.**
- `./evidence/L-05/live-topology.json`
- `./evidence/L-05/corridor-manifest.json`
- `./evidence/L-05/topology-discrepancy.json`
- `./evidence/L-05/eviction-records.json`
- `./evidence/L-05/topology-report.txt`

**Common errors.**
- Omitting the pre-flight manifest version means the candidate cannot confirm whether a discrepancy predates the session.
- Not cross-referencing discrepancies against eviction records causes false positives.
- Not verifying the LICK co-signature on eviction records; an eviction record without a valid LICK co-signature is itself a finding.

---

### 5.6 L-06 — Produce Board Finding on Transport Gap

**Outcome mapping.** LO-MT-SA-05, LO-MT-SA-10, LO-MT-SA-14.

**Objective.** The candidate synthesises findings from exercises L-01 through L-05 into a Board-level finding document following the sovereign AuditBundle format, citing applicable regulatory anchors, assigning severity levels, and producing a Board summary for transmission to the Board of Examiners.

**Pre-conditions.** L-01 through L-05 completed.

**Sovereign commands.**

```bash
korecli mesh-transport audit bundle-init \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --auditor $CANDIDATE_PERSONA \\
  --session-date "2026-04-28" \\
  --out ./evidence/L-06/audit-bundle-draft.json

korecli mesh-transport audit bundle-add-finding \\
  --bundle ./evidence/L-06/audit-bundle-draft.json \\
  --exercise L-01 --exercise L-02 --exercise L-03 \\
  --exercise L-04 --exercise L-05 \\
  --out ./evidence/L-06/audit-bundle-full.json

korecli mesh-transport audit bundle-sign \\
  --bundle ./evidence/L-06/audit-bundle-full.json \\
  --key $LICK_KEY_FAMILY \\
  --out ./evidence/L-06/audit-bundle-signed.json
```

**Expected output.**
- `audit-bundle-full.json`: a numbered, timestamped AuditBundle entry for each finding with finding code, severity level, regulatory anchor citation, evidence record references, remediation recommendation, and auditor persona handle.
- `audit-bundle-signed.json`: LICK-signed bundle ready for Board submission.

**Completion standard.** Completed signed AuditBundle plus a Board summary of no fewer than eight sentences covering: total findings, severity distribution by count, any Bond of Honour matters, regulatory standards implicated, doctrinal pillars most affected, and a corridor fitness recommendation.

**Evidence artefacts.**
- `./evidence/L-06/audit-bundle-draft.json`
- `./evidence/L-06/audit-bundle-full.json`
- `./evidence/L-06/audit-bundle-signed.json`
- `./evidence/L-06/board-summary.txt`

**Common errors.**
- Omitting regulatory anchor citations from individual AuditBundle entries. Each finding entry must carry its own citation; the Board summary cannot carry them on behalf of individual entries.
- Forgetting to sign the AuditBundle; an unsigned bundle is not a valid Board submission.
- Producing a Board summary that lists findings without analysis, interpretation, or reasoned recommendation.

---

### 5.7 L-07 — Verify Regulatory Compliance of Mesh Evidence

**Outcome mapping.** LO-MT-SA-03, LO-MT-SA-13.

**Objective.** The candidate verifies that the mesh evidence bundle from L-01 satisfies the regulatory obligations of each applicable standard: RFC 5246/8446, NIST SP 800-77 Rev 1, RFC 9000, ENISA secure communications guidelines, and ISO/IEC 27033. Any non-compliant or partially compliant area is escalated as an AuditBundle finding.

**Pre-conditions.** L-01 completed.

**Sovereign commands.**

```bash
korecli mesh-transport audit regulatory-check \\
  --input ./evidence/L-01/evidence-bundle.json \\
  --anchor rfc8446 --anchor nist-sp-800-77 --anchor rfc9000 \\
  --anchor enisa-secure-comms --anchor iso-27033 \\
  --out ./evidence/L-07/regulatory-compliance.json

korecli lick verify-batch \\
  --input ./evidence/L-01/evidence-bundle.json \\
  --key-registry lick-registry:sandbox:mesh-transport \\
  --out ./evidence/L-07/lick-verification.json

korecli mesh-transport audit cipher-suite-check \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --required-tls-version tls1.3 \\
  --out ./evidence/L-07/cipher-suite-compliance.json
```

**Expected output.**
- `regulatory-compliance.json`: each standard with COMPLIANT, NON-COMPLIANT, or PARTIAL status and the evidence fields checked.
- `lick-verification.json`: every record carries a valid HMAC-SHA256 MAC and RSA-4096 signature.
- `cipher-suite-compliance.json`: each mTLS connection with negotiated cipher suite; suites below TLS 1.3 flagged.

**Completion standard.** A regulatory compliance summary table with one row per standard stating: compliance status, evidence fields checked, and required remediation. Any NON-COMPLIANT or PARTIAL result is escalated as a numbered AuditBundle finding.

**Evidence artefacts.**
- `./evidence/L-07/regulatory-compliance.json`
- `./evidence/L-07/lick-verification.json`
- `./evidence/L-07/cipher-suite-compliance.json`
- `./evidence/L-07/compliance-summary-table.txt`

**Common errors.**
- LICK verification failures from clock skew. Candidates who see unexpected LICK failures must recheck NTP before concluding a record is malformed.
- Treating PARTIAL compliance as equivalent to COMPLIANT; partial compliance requires a finding with a remediation recommendation.
- Omitting the `SessionResumptionCache` check; resumed sessions must be checked for cipher suite compliance separately.

---

### 5.8 L-08 — Audit Relay Witness Co-Signatures

**Outcome mapping.** LO-MT-SA-02, LO-MT-SA-08.

**Objective.** The candidate audits the relay witness co-signatures in the custody record from L-02, confirming that each relay hop is co-signed by a registered relay witness, and identifying any hop where a co-signature is absent, uses an unregistered witness key, or fails cryptographic verification.

**Pre-conditions.** L-02 completed.

**Sovereign commands.**

```bash
korecli mesh-transport audit relay-witnesses \\
  --input ./evidence/L-02/relay-custody.json \\
  --witness-registry witness-registry:sandbox:mesh-transport \\
  --out ./evidence/L-08/witness-verification.json

korecli mesh-transport audit cosignature-gaps \\
  --input ./evidence/L-08/witness-verification.json \\
  --out ./evidence/L-08/cosignature-gaps.json

korecli mesh-transport audit witness-key-validity \\
  --witness-verification ./evidence/L-08/witness-verification.json \\
  --witness-registry witness-registry:sandbox:mesh-transport \\
  --out ./evidence/L-08/witness-key-status.json
```

**Expected output.**
- `witness-verification.json`: verification result per relay hop including witness node identifier, co-signature timestamp, and cryptographic verification outcome.
- `cosignature-gaps.json`: hops where co-signature is absent, uses an unregistered key, or fails verification.
- `witness-key-status.json`: validity period of each witness key used.

**Completion standard.** Each co-signature gap documented with: relay hop identifier, missing or invalid witness node, hop timestamp, and severity classification. Absent co-signature: Severity-1. Expired-key co-signature: Severity-2. Present co-signature from a registered key that fails cryptographic verification: Severity-1 indicating potential evidence manipulation.

**Evidence artefacts.**
- `./evidence/L-08/witness-verification.json`
- `./evidence/L-08/cosignature-gaps.json`
- `./evidence/L-08/witness-key-status.json`
- `./evidence/L-08/cosignature-audit-note.txt`

**Common errors.**
- Classifying an expired-key co-signature as Severity-3. Expired-key is Severity-2; severity misclassification is penalised.
- Not distinguishing between "key expired at time of signing" and "key expired after signing." A key that expired after the co-signature timestamp was valid at time of signing; the historical signature remains valid under the key's lifetime.

---

### 5.9 L-09 — Investigate SovereignIntervention Trigger for Mesh Failure

**Outcome mapping.** LO-MT-SA-05, LO-MT-SA-09, LO-MT-SA-15.

**Objective.** The candidate investigates a simulated SovereignIntervention trigger, identifies the root cause from the mesh evidence trail, and produces an investigation report with a recommendation on corridor clearance.

**Pre-conditions.** Pre-flight complete. The invigilator has activated the sandbox SovereignIntervention simulation and provided `SIMULATED_INTERVENTION_REF`.

**Sovereign commands.**

```bash
korecli mesh-transport sentinel describe-intervention \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --intervention-ref $SIMULATED_INTERVENTION_REF \\
  --out ./evidence/L-09/intervention-record.json

korecli mesh-transport evidence list \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --intervention-ref $SIMULATED_INTERVENTION_REF \\
  --out ./evidence/L-09/intervention-evidence.json

korecli mesh-transport audit intervention-root-cause \\
  --intervention ./evidence/L-09/intervention-record.json \\
  --evidence ./evidence/L-09/intervention-evidence.json \\
  --out ./evidence/L-09/root-cause-analysis.json

korecli mesh-transport audit clearance-checklist \\
  --root-cause ./evidence/L-09/root-cause-analysis.json \\
  --out ./evidence/L-09/clearance-checklist.json
```

**Expected output.**
- `intervention-record.json`: trigger event including trigger condition type, triggering persona, trigger timestamp, and corridor state at trigger time.
- `intervention-evidence.json`: all transport evidence records associated with the intervention window.
- `root-cause-analysis.json`: each trigger condition mapped to its causal evidence record.
- `clearance-checklist.json`: conditions that must be satisfied before corridor clearance may be recommended.

**Completion standard.** The investigation report names the root cause, cites each causal evidence record by `koremesh_id`, assigns regulatory anchor citations to violation conditions, states whether each clearance condition is met, and recommends whether the corridor should remain suspended or may be cleared. A clearance recommendation not supported by a complete clearance checklist is not accepted.

**Evidence artefacts.**
- `./evidence/L-09/intervention-record.json`
- `./evidence/L-09/intervention-evidence.json`
- `./evidence/L-09/root-cause-analysis.json`
- `./evidence/L-09/clearance-checklist.json`
- `./evidence/L-09/investigation-report.txt`

**Common errors.**
- Recommending corridor clearance before the root-cause analysis is complete. A premature clearance recommendation is itself a Bond of Honour matter.
- Using the `MeshForensicsKit` without citing its output in the investigation report.

---

### 5.10 L-10 — Produce Audit Opinion on Mesh Infrastructure

**Outcome mapping.** LO-MT-SA-01 through LO-MT-SA-15 (synthesis exercise).

**Objective.** The candidate synthesises all prior exercise findings into a formal audit opinion on the mesh infrastructure, signed with LICK credentials and anchored to the sandbox KoreChain.

**Pre-conditions.** L-01 through L-09 completed.

**Sovereign commands.**

```bash
korecli mesh-transport audit opinion-init \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --auditor $CANDIDATE_PERSONA \\
  --session-date "2026-04-28" \\
  --exercises L-01,L-02,L-03,L-04,L-05,L-06,L-07,L-08,L-09 \\
  --out ./evidence/L-10/audit-opinion-draft.json

korecli mesh-transport audit opinion-sign \\
  --opinion ./evidence/L-10/audit-opinion-draft.json \\
  --key $LICK_KEY_FAMILY \\
  --out ./evidence/L-10/audit-opinion-signed.json

korecli mesh-transport evidence anchor \\
  --corridor corridor:sandbox:mesh-transport-sa \\
  --input ./evidence/L-10/audit-opinion-signed.json \\
  --out ./evidence/L-10/audit-opinion-anchor.json
```

**Expected output.**
- `audit-opinion-signed.json`: LICK-signed audit opinion with scope, findings summary, regulatory compliance section, pillar mapping, and overall verdict (COMPLIANT, NON-COMPLIANT, or QUALIFIED).
- `audit-opinion-anchor.json`: KoreChain anchor transaction reference.

**Completion standard.** The audit opinion must include: audit scope, total findings, severity distribution table, regulatory compliance summary per standard, sovereign pillar compliance summary per pillar, any Bond of Honour matters, overall verdict, basis for verdict, and confirmed `anchor_tx_id`. A signed-but-unanchored opinion is inadmissible.

**Evidence artefacts.**
- `./evidence/L-10/audit-opinion-draft.json`
- `./evidence/L-10/audit-opinion-signed.json`
- `./evidence/L-10/audit-opinion-anchor.json`

**Common errors.**
- Treating the signing step as the final step; anchoring is mandatory and an unanchored opinion has no tamper-evident timestamp.
- Failing to confirm that `audit-opinion-anchor.json` contains a non-null `anchor_tx_id` before declaring L-10 complete.

---

## 6. Advanced Exercises

### 6.1 L-11 — Cross-Corridor Relay Evidence Analysis

**Outcome mapping.** LO-MT-SA-03, LO-MT-SA-12, LO-MT-SA-15.

**Objective.** Analyse relay evidence across two sandbox corridors to identify any `correlation_id` appearing in both evidence streams, determine whether each cross-corridor appearance is the result of a documented relay agreement or unintended stream contamination, and escalate each undocumented occurrence as a Severity-1 finding.

**Pre-conditions.** L-02 and L-07 completed. Access to secondary corridor `corridor:sandbox:mesh-transport-sa-b` provisioned by the invigilator.

**Key tasks.**

1. Retrieve evidence bundles from both corridors for the same twenty-four-hour window; output files named `bundle-corridor-a.json` and `bundle-corridor-b.json` respectively.
2. Extract all `correlation_id` values from each bundle into two named sets and compute their intersection.
3. For each `correlation_id` in the intersection, consult the relay agreement log to determine whether the cross-corridor appearance is documented under a valid relay agreement.
4. Classify each undocumented cross-corridor occurrence as a Severity-1 finding under RFC 9000.
5. For each documented occurrence, confirm that the relay agreement covers the specific `corridor_ref` values involved and was valid at the `recorded_at` timestamp.

**Advanced criterion.** The candidate must correctly distinguish between a legitimate corridor handoff and unintended stream contamination. This distinction is assessed in Section D of the mock examination.

**Evidence artefacts.**
- `./evidence/L-11/bundle-corridor-a.json`
- `./evidence/L-11/bundle-corridor-b.json`
- `./evidence/L-11/correlation-intersection.json`
- `./evidence/L-11/relay-agreement-check.json`
- `./evidence/L-11/cross-corridor-findings.txt`

---

### 6.2 L-12 — MeshForensicsKit Reconstruction

**Outcome mapping.** LO-MT-SA-14.

**Objective.** Use the `MeshForensicsKit` to reconstruct the mesh state at the time of a simulated historical SovereignIntervention trigger, produce a state-at-incident snapshot, compare it against the current corridor manifest, and confirm that the reconstruction is reproducible from the evidence record.

**Pre-conditions.** L-09 completed. The invigilator provides the historical intervention reference and incident timestamp.

**Key tasks.**

1. Invoke the `MeshForensicsKit` with the intervention timestamp to retrieve the reconstructed mesh state.
2. Compare the reconstructed state against the current corridor manifest to identify additions, removals, and peer score changes.
3. Identify peers present at the time of incident that have since been evicted by `EvictionPolicy`.
4. Confirm that each post-incident eviction is recorded with a proper `EvictionPolicy` evidence record and a valid LICK co-signature.
5. Produce a forensic narrative describing the mesh state progression from incident onset through `EvictionPolicy` execution to the current state, citing each `koremesh_id` that constitutes a state change.
6. Provide the complete command sequence with all parameters alongside the output to demonstrate reproducibility.

**Advanced criterion.** The candidate must demonstrate that the forensic reconstruction is reproducible from the evidence record alone, without relying on any environmental state not captured in the artefacts. A non-reproducible reconstruction is itself a Severity-2 finding.

**Evidence artefacts.**
- `./evidence/L-12/forensic-reconstruction.json`
- `./evidence/L-12/manifest-comparison.json`
- `./evidence/L-12/eviction-crosscheck.json`
- `./evidence/L-12/forensic-narrative.txt`
- `./evidence/L-12/command-sequence.txt`

---

### 6.3 L-13 — Full-Scope Sovereign Audit Report

**Outcome mapping.** LO-MT-SA-01 through LO-MT-SA-15 (capstone).

**Objective.** The candidate produces a full-scope sovereign audit report for the sandbox corridor covering all three modules (KoreMesh, KoreChain.Validators (transport), KoreBridge (mesh transport)), all five regulatory anchors, and all seven doctrinal pillars. The report is signed and anchored under sovereign doctrine.

**Pre-conditions.** L-01 through L-12 completed.

**Key tasks.**

1. Collate all AuditBundle entries from L-01 through L-12 into a single consolidated report, de-duplicating findings that appear in multiple exercises.
2. Produce a module-by-module compliance section for KoreMesh, KoreChain.Validators (transport), and KoreBridge, citing supporting evidence for each determination.
3. Produce a regulatory anchor section for each of the five applicable standards with the specific evidence cited.
4. Produce a sovereign pillar section mapping each of the seven pillars to supporting evidence from the audit exercises.
5. Sign and anchor the complete report; record the `anchor_tx_id` in the executive summary.
6. Prepare a one-page executive summary for the Board of Examiners written in the register appropriate for Board-level institutional communication.

**Advanced criterion.** Inconsistencies between findings across exercises must be explicitly acknowledged, reconciled, and resolved in the report. An unacknowledged inconsistency is penalised equally with a missing finding.

**Evidence artefacts.**
- `./evidence/L-13/consolidated-bundle.json`
- `./evidence/L-13/audit-report-signed.json`
- `./evidence/L-13/audit-report-anchor.json`
- `./evidence/L-13/executive-summary.txt`

---

## 7. Post-Session Closure Checklist

The following eight items must be completed by the candidate and verified by the invigilator at the end of every formal laboratory session. A session is not formally closed until all eight items are complete. Evidence artefacts that have not been submitted to the invigilator prior to session closure are not accepted after the session is closed.

1. **Evidence folder archive.** The candidate archives the complete `./evidence/` directory to a tar.gz archive and computes the SHA-256 checksum. The archive path and checksum are recorded in the session log.
2. **Archive LICK signature.** The candidate signs the archive checksum with their LICK key family. The signature is recorded in the session log.
3. **Archive submission.** The candidate transfers the signed archive to the Academy evidence repository. The transfer confirmation is recorded in the session log.
4. **Session log finalisation.** The candidate reviews the session log for completeness, adds a final entry noting the session end time in UTC, and signs the session log.
5. **Invigilator countersignature.** The invigilator countersigns the finalised session log. The countersignature timestamp is recorded.
6. **Bond ledger closure.** The invigilator closes the Bond ledger entry for the session, noting that no Bond infractions were recorded or citing the Bond inquiry reference if one was initiated.
7. **Workspace clearance.** The candidate confirms that no credentials, private keys, or LICK key family material remain on the laboratory workstation. The confirmation is recorded in the session log.
8. **Candidate receipt.** The candidate receives a signed receipt from the invigilator confirming that the session evidence archive has been accepted. The receipt reference is recorded by the candidate for their own records.

---

## 8. Evaluation Rubric

The following rubric is applied by the invigilator to each exercise. The maximum score per exercise is ten marks. The total for exercises L-01 through L-10 is one hundred marks. Advanced exercises L-11 through L-13 are assessed on a pass/fail criterion for progression to the credential examination.

| Criterion | Unsatisfactory (0–2) | Developing (3–5) | Proficient (6–8) | Sovereign (9–10) |
|---|---|---|---|---|
| Evidence completeness | Bundle retrieved; verification absent | Fields partially verified | All fields confirmed; minor gap noted | All fields confirmed; gaps analysed with regulatory anchor |
| Chain-of-custody integrity | Trace not attempted | Trace run; breaks not identified | Breaks identified; classified | Breaks classified; regulatory anchor cited per break |
| SLO compliance analysis | Violations not identified | Violations identified; not classified | Violations classified; waiver check run | Violations classified; waiver authority confirmed |
| Regulatory anchor citations | Anchors named in summary | Anchors mapped to finding types | Anchors cited per finding | Anchors cited per finding with specific standard clause |
| AuditBundle completeness | Bundle not signed or anchored | Signed; anchor not confirmed | Signed and anchored | Signed, anchored, `tx_id` confirmed, retention noted |
| Board finding quality | Severity omitted | Severity assigned; generic remediation | Severity assigned; specific remediation | Severity, remediation, timeline, and Bond check |
| Audit opinion coherence | Verdict unsupported | Verdict supported by summary only | Verdict supported by findings | Verdict supported by per-finding analysis and pillar map |
| Bond of Honour discipline | Bond not acknowledged | Bond cited in executive summary | Bond cited at escalation-worthy findings | Bond cited per finding with escalation determination |
| Pillar citation | Pillar not cited | One pillar cited per note | Primary pillar cited per step | All applicable pillars cited per step with basis |
| Sovereign methodology | Assertion without artefact | Artefacts present; not cross-referenced | Artefacts cross-referenced | Artefacts cross-referenced; reproducibility confirmed |

---

## 9. Regulatory Anchors Quick Reference

| Standard | Abbreviation | Sovereign domain |
|---|---|---|
| RFC 5246 / 8446 | TLS 1.2/1.3 | mTLS cipher suite and certificate requirements |
| NIST SP 800-77 Rev 1 | NIST-VPN | IPsec VPN configuration within the mesh transport layer |
| RFC 9000 | QUIC | QUIC transport-layer multiplexing via `QuicMultiplexer`; cross-corridor contamination analysis |
| ENISA Secure Communications Guidelines | ENISA-SC | Secure communications posture across the sovereign mesh |
| ISO/IEC 27033 | ISO-NS | Network security architecture and evidence requirements |

Candidates must memorise these five anchors and be able to assign the correct anchor to a finding without reference to notes. This ability is tested in Section A of the mock examination (`04-mock-exam.md`).

---

## 10. Glossary of Evidence Artefact Fields

| Field | Canonical type | Description |
|---|---|---|
| `koremesh_id` | UUID | Unique identifier for a KoreMesh transport event record |
| `corridor_ref` | URN | Reference to the sovereign corridor in which the event was recorded |
| `persona_ref` | URN | Reference to the KoreID persona responsible for the event |
| `state_code` | Integer | Record lifecycle state: 1 ACCEPTED, 2 PENDING, 3 ANCHORED, 4 REJECTED |
| `anchor_tx_id` | String | KoreChain transaction identifier for the evidence anchor |
| `anchor_pending` | Boolean | True if the evidence record has not yet been anchored |
| `lick_key_ref` | URN | Reference to the LICK key family used to sign the record |
| `recorded_at` | ISO 8601 datetime | Timestamp at which the event was recorded in KoreMesh |
| `correlation_id` | UUID | Chain-spanning identifier for tracing a record from origination to anchor |
| `corridor_class` | Enum | `production` or `sandbox`; must match the corridor being audited |

---

## 11. Session Environment Variables

Candidates must set the following environment variables at the start of every session before running any `korecli` command. The values are found in the candidate's sovereign client configuration file at `/home/candidate/.korenet/candidate-<NNN>.toml`.

```bash
export CANDIDATE_PERSONA="persona:kn:sandbox:mesh-transport:sa:candidate-NNN"
export LICK_KEY_FAMILY="lick-family:sandbox:mesh-transport:sa:NNN"
export CORRIDOR="corridor:sandbox:mesh-transport-sa"
export CHAIN_READER="chain.sandbox.mesh-transport.kore.net"
export GW="https://gw.sandbox.mesh-transport.kore.net"
```

These variables are referenced throughout the exercise command blocks. A candidate who runs a command before setting these variables will receive either an authentication failure (if the `CANDIDATE_PERSONA` or `LICK_KEY_FAMILY` is unset) or an incorrect corridor reference (if `CORRIDOR` is unset). All such failures are avoidable by following this section before beginning pre-flight.

---

## 12. Invigilator Notes

This section is addressed to the invigilator. It is visible to candidates but is not required reading for exercise completion.

**Cohort preparation.** The invigilator must confirm that the sandbox corridor is active and that at least one full cycle of KoreChain anchoring has completed before the first candidate begins pre-flight. A corridor that has not completed at least one anchor cycle will produce an empty `anchor_verification.json` at L-01, causing candidates to reach an incorrect completion outcome through no fault of their own.

**SovereignIntervention simulation.** The invigilator must activate the SovereignIntervention simulation for each candidate's persona individually, not at the corridor level. A corridor-level simulation would affect all candidates simultaneously and produce confounded evidence records. Activation is via the invigilator console at `https://inv.sandbox.mesh-transport.kore.net/simulate/intervention`. The invigilator records the `SIMULATED_INTERVENTION_REF` assigned to each candidate and distributes it at the point when the candidate is ready to begin L-09.

**Bond of Honour escalations.** All Bond escalations during the session must be recorded on the Bond ledger within five minutes of the triggering event. The invigilator does not exercise discretion on whether to escalate; the obligation is absolute. The invigilator may note contextual information alongside the escalation record, but the escalation itself is unconditional.

**Evidence archive validation.** At post-session closure, the invigilator must independently compute the SHA-256 checksum of the received archive and verify it against the checksum recorded in the candidate's session log. A checksum mismatch must be investigated before the receipt is issued.

**Accessible accommodations.** Candidates with documented accessible-assessment accommodations may receive extended time per pre-flight item and per exercise according to the accommodations record held by the Academy registrar. The invigilator confirms applicable accommodations before the session begins.

---

*End of document. This runbook governs the laboratory component of the `KN-SA-DLT-MT` credential. Candidates are on Bond throughout. Evidence over assertion. Sovereign doctrine applies.*
""")

content = "\n".join(sections)
TARGET.write_text(content, encoding="utf-8")
count = content.count("\n")
print(f"Written: {count} lines")
