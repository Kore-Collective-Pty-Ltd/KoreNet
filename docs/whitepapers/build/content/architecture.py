"""
Per-module Architectural Foundations blocks — named components with
concrete responsibilities, data flows and state-machine semantics.

Each block renders as a sequence of ~8-14 named subsystems. Content is
sourced from:
  - /home/ubuntu/repos/KoreNet/KoreNet.API/** (Program.cs, Middleware/,
    Controllers/, Extensions/)
  - /home/ubuntu/repos/KoreNet/Sentinel.Module/** (Enums, Policies)
  - /home/ubuntu/repos/KoreNet/Corebanking.Connectors.Module/**
  - /home/ubuntu/repos/KoreNet/Fabric.Data/**
  - /home/ubuntu/repos/KoreNet/KORS.GoLive.Module/**
  - PayLockx companion repo (backend/app/main.py, services/*, ...)
  - Auto-generated knowledge index for the KoreNet monorepo
"""

from __future__ import annotations


# Each entry: list of (component_name, one_line_role, three-or-four-sentence_detail)
ARCHITECTURE: dict[str, list[tuple[str, str, str]]] = {
    "korenet-api": [
        (
            "KoreApiGateway (ASP.NET Core host)",
            "Edge listener, TLS 1.3 terminator, HSTS enforcer.",
            "Built on ASP.NET Core 10 with Kestrel behind the AKS ingress-nginx controller. "
            "Terminates TLS 1.3 at the AKS ingress and re-opens mTLS against the service mesh "
            "inside the cluster. Strict HSTS, HTTP/3 where negotiable, max request body of "
            "32MiB for signed evidence envelopes, connection quiescence at deployment rollover.",
        ),
        (
            "LickSignatureMiddleware",
            "Verifies LICK HMAC-SHA256 signature on every inbound request.",
            "Reads `X-Kore-Signature`, `X-Kore-Timestamp`, `X-Kore-Key-Id` headers; pulls the "
            "bound key material from LICK's production signing floor; validates the canonical "
            "request string (method + path + query + body-hash + timestamp) against the HMAC. "
            "A stale timestamp window (default ±120s) fails fast; replay-cache rejects repeats.",
        ),
        (
            "InvisibleForceValidator",
            "Strict JSON-schema + short-lived certificate enforcement.",
            "Validates every payload against the per-endpoint JSON schema registered in "
            "Fabric.Data; refuses payloads with unknown fields. Parses the attached 15-minute "
            "X.509 signer certificate, walks the chain to the KoreID intermediate CA, and checks "
            "OCSP freshness (≤5s). Emits a `validator.rejected` signal on any failure.",
        ),
        (
            "EntitlementResolver",
            "Live evaluation of persona × corridor × jurisdiction entitlement.",
            "Queries KoreID's Entitlement Graph for the presenting identity, combines with "
            "KoreNation's per-country policy matrix, Sentinel's current enforcement state, "
            "and Hummingbird's behavioural score. Returns a signed EntitlementDecision that is "
            "stamped onto the request envelope and propagated to downstream workers.",
        ),
        (
            "RateLimitKrptGate",
            "Token-bucket rate limits composed with KRPT tripwires.",
            "Enforces per-identity, per-endpoint, per-corridor and global token buckets. Each "
            "bucket is linked to a KRPT tripwire — breaching the bucket fires a Sentinel "
            "observe/enforce event and causes the request to be held until the bucket refills "
            "or the tripwire is manually cleared by the supervisor quorum.",
        ),
        (
            "CorridorRouter",
            "Selects the downstream worker pool based on corridor + rail.",
            "Maps the validated instruction onto one of the named corridor pools: the "
            "`gbcc-swift` dispatcher, the `koresettlement-mx` dispatcher, the `korebridge-swap` "
            "dispatcher, the `korecard-auth` dispatcher, the `koreorchestrator-saga` dispatcher, "
            "or the `quest-command` dispatcher for operator-initiated campaigns.",
        ),
        (
            "EvidenceBroker",
            "Writes the ingress attestation to KorePulse and KoreChain.",
            "Synthesises the ingress evidence record (request hash, signer identity, "
            "entitlement decision, timestamp, corridor, UETR) and publishes to KorePulse under "
            "the `korenet.api.ingress.accepted` topic and to KoreChain as part of the next "
            "Merkle batch. Evidence is written before the downstream dispatch returns.",
        ),
        (
            "SignalRHub (`/hubs/stream`)",
            "Server-push telemetry to authorised operator consoles.",
            "ASP.NET Core SignalR hub carrying per-corridor live streams (transaction "
            "progress, Sentinel state transitions, KoreVault APO advancement, OmniView drift "
            "score). Clients authenticate with a short-lived JWT issued by KoreID; subscription "
            "scope is governed by the EntitlementResolver's signed decision.",
        ),
        (
            "OpenTelemetryExporter",
            "OTLP exporter to the central observability stack.",
            "Every request produces an OTLP span with attributes (method, path, signer-id, "
            "corridor, rail, UETR, entitlement-decision, outcome). Spans flow to the Azure "
            "Monitor OTLP endpoint and are federated into Grafana for the operator dashboards.",
        ),
        (
            "IngressEvidenceStore (Fabric.Data)",
            "Durable write-ahead log of every ingress attempt.",
            "Every request — accepted or rejected — is written to the "
            "`korenet_api_ingress_log` table in Fabric.Data with its full envelope, headers, "
            "entitlement decision, and outcome. Retention is governed by the sovereign "
            "audit schedule (minimum 10 years for ULTRA_CRITICAL corridors).",
        ),
    ],
    "korechain": [
        (
            "ChainCommitService",
            "Orchestrates batch assembly, Merkle construction and commit.",
            "Runs on a 250ms batch cadence. Collects all signed evidence envelopes produced "
            "by KoreNet modules in the current window, canonicalises them, hashes each leaf "
            "with SHA-256, and assembles the Merkle tree. Signs the root with the "
            "commit-service key (HSM-held via LICK) and emits the batch to the validator set.",
        ),
        (
            "ValidatorMesh (BFT)",
            "21 BTC / 35 ETH / 48 TRON validator quorum with threshold signatures.",
            "Each validator runs the `korechain-validator` workload, tails the commit service's "
            "batch stream, re-computes the Merkle root from the canonicalised leaves, and "
            "signs the batch with its BLS key. A batch is committed when ≥2f+1 signatures are "
            "collected (BFT threshold). Validators rotate on a governance-signed cadence.",
        ),
        (
            "AnchorPublisher (BTC / ETH)",
            "External double-anchor on public Bitcoin and Ethereum.",
            "Every 60 minutes (or earlier if value-at-risk exceeds the configured band), the "
            "committed Merkle root is embedded into a Bitcoin OP_RETURN transaction and an "
            "Ethereum contract call. The two anchor transactions and their confirmations form "
            "the external notarisation that is independent of KoreNet's own operators.",
        ),
        (
            "MerkleProofService",
            "Serves inclusion and exclusion proofs on demand.",
            "Exposes `GET /proof/{epoch}/{leaf-hash}` and `GET /exclusion/{epoch}/{leaf-hash}` "
            "endpoints. Every proof response is signed with the proof-service key so that a "
            "receiving auditor can verify the proof offline. The proof surface supports both "
            "Merkle inclusion (leaf + siblings) and Merkle exclusion (two surrounding leaves).",
        ),
        (
            "ReplayRunner",
            "Nightly deterministic replay against Fabric.Data snapshot.",
            "Takes a Fabric.Data snapshot at a canonical epoch, replays the chronologically-"
            "ordered committed leaves forward through the replay engine, and asserts bit-for-"
            "bit equality with the reported state. A replay divergence halts outbound traffic "
            "on the affected corridor under the OmniView drift-score guardrail.",
        ),
        (
            "AnchorVerifier",
            "Cross-checks internal commit against external anchors.",
            "Watches the BTC and ETH anchor inclusion stream, recomputes the Merkle root, "
            "and cross-references against the internal validator-mesh commit for the same "
            "epoch. A divergence between internal commit and external anchor is classed as "
            "a Sentinel CRIT-1 enforcement event and halts all outbound traffic.",
        ),
        (
            "ChainStore (Fabric.Data shard)",
            "Durable storage of every committed leaf, root and signature set.",
            "Partitioned by epoch, replicated three ways across AKS availability zones, "
            "encrypted at rest with per-epoch keys held in the Azure Key Vault `koreconfigsa`. "
            "Retention is permanent — KoreChain is the sovereign audit record of the Kore "
            "Nation and is never pruned.",
        ),
        (
            "GovernanceRegistry",
            "Validator-set membership, threshold and rotation policy.",
            "Signed by the sovereign operator quorum (including BW Maiden, Governor, and the "
            "KSS DAO Cooperative). Every change to the validator set, the BFT threshold, or "
            "the anchor cadence is recorded in the registry and committed to the chain as "
            "the first leaf of the subsequent epoch.",
        ),
    ],
    "koreid": [
        (
            "PKIAuthority (Root + Intermediates)",
            "HSM-backed X.509 PKI with root held in Azure Dedicated HSM.",
            "Root CA generated in a tri-party ceremony (operator, compliance, external "
            "notary), held offline in Azure Dedicated HSM under the `koreconfigsa` key vault "
            "lineage. Intermediate CAs for service mesh, signer certificates, persona "
            "certificates, and rail-connector certificates issued from the root on a signed "
            "governance schedule.",
        ),
        (
            "CertificateIssuer",
            "Short-lived certificate mint for every identity class.",
            "Signer certificates: 15 minutes (matches the InvisibleForceValidator window). "
            "Service mesh certificates: 24 hours (mTLS rotation cadence). Persona certificates: "
            "90 days. Rail-connector certificates: 30 days. All issued via the PKIAuthority "
            "and distributed through the EntitlementGraph attestation channel.",
        ),
        (
            "EntitlementGraph",
            "Persona × corridor × jurisdiction policy engine.",
            "Backed by a graph database (cosmos-gremlin) with nodes for identities, "
            "corridors, rails, jurisdictions, asset classes, and operations; edges carry "
            "entitlement assertions signed by the appropriate authority (KoreNation for "
            "jurisdictional assertions, Sentinel for risk assertions, KoreTreasury for "
            "exposure assertions).",
        ),
        (
            "BehaviouralBinder",
            "Binds certificate to device, geography, velocity and Hummingbird score.",
            "At authentication time, the presenting certificate is bound to the session's "
            "device fingerprint (TLS stack signature, user-agent, WebAuthn attestation if "
            "present), geographic posture (IP-geo with sovereign jurisdiction cross-check), "
            "velocity band (requests/second), and Hummingbird behavioural score. A drift "
            "from the binding triggers live revocation.",
        ),
        (
            "OCSPResponder",
            "Live certificate revocation with ≤5s cache refresh.",
            "Every certificate carries an OCSP URL pointing to the KoreID responder. A "
            "revoked certificate is reflected in the OCSP response within 5 seconds of "
            "the revocation decision. Responders are geographically distributed across "
            "three AKS regions for availability.",
        ),
        (
            "KorePassport",
            "Verifiable credential for correspondent identification.",
            "W3C Verifiable Credential issued by KoreID, bound to a sovereign DID "
            "(`did:kore:<nation>:<identity>`), signed with the Kore Nation's institutional "
            "credential key. Used for correspondent-bank introduction, regulatory onboarding, "
            "and bilateral sovereign attestations.",
        ),
        (
            "RevocationCoordinator",
            "Dispatches revocation events across the platform.",
            "On a revocation decision (from compliance, from Sentinel, from the operator "
            "quorum, from the BehaviouralBinder), the coordinator publishes revocation events "
            "to KorePulse, invalidates active sessions via KoreNet.API, freezes KoreVault "
            "entitlements, and writes the revocation attestation to KoreChain.",
        ),
        (
            "EntitlementDecisionCache",
            "Short-TTL cache of signed entitlement decisions for hot paths.",
            "Signed EntitlementDecision tokens are cached by (identity, corridor, rail, "
            "amount-band) tuple with a TTL that does not exceed the shortest lifetime of "
            "any input (typically the 15-minute signer cert). Cache hits are served from "
            "memory; cache misses re-evaluate against the EntitlementGraph.",
        ),
    ],
    "korevault": [
        (
            "VaultLedger",
            "Authoritative balance of record across all managed pools.",
            "Partitioned by pool (KCSA-EUR500B sovereign, Investec-ZAR, Investec-USD, "
            "Bank ABC Zimbabwe nostro, Wise holding, KoreCard float, KoreBridge liquidity "
            "bridge, KoreTreasury institutional book, escrow sub-ledgers). Every posting is "
            "a double-entry record signed by LICK and anchored on KoreChain.",
        ),
        (
            "ApoStateMachine",
            "VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE (→ EXTRACTED).",
            "Each pool entry advances through the sovereign spendability pipeline. Each "
            "transition carries the evidence required for that transition: VISIBLE → DEPENDABLE "
            "requires KoreChain confirmation; DEPENDABLE → AVAILABLE requires double-anchor "
            "inclusion and PASA-rail node-desk crossing; AVAILABLE → SPENDABLE requires "
            "entitlement, Sentinel clearance, Hummingbird match, KoreTreasury sign-off.",
        ),
        (
            "PayLockXLock",
            "Threading-aware concurrency lock over vault capacity.",
            "Reserves the exact capacity required for a live transfer, including the fee "
            "buffer, for the duration of the PayLockX transaction. Released on settlement "
            "finality or on signed abort. Prevents any other actor from spending the same "
            "units while a multi-signature execution is in flight.",
        ),
        (
            "EncumbranceController",
            "Non-PayLockX holds: escrow, dispute, regulatory, legal.",
            "Places holds that are not tied to a live PayLockX transaction. Sources include "
            "Escrow (conditional holds), Sentinel (dispute/legal hold), KoreNation "
            "(regulatory hold), KoreTreasury (exposure hold). Every hold is attested and "
            "time-bounded with an explicit release authority.",
        ),
        (
            "NostroReconciler",
            "Daily reconciliation against correspondent nostro / vostro books.",
            "Pulls the counterparty's EOD statement (camt.053 or MT950), normalises to the "
            "KoreNet canonical balance format, compares line-for-line against the VaultLedger "
            "for the corresponding pool, and produces a signed reconciliation attestation. "
            "Any divergence raises an OmniView drift event for the corridor.",
        ),
        (
            "FiveLayerDriftAgent",
            "Continuous diff against edge / core / chain / rail ledgers.",
            "Consumer of the OmniView drift feed. For every managed pool, computes the "
            "difference between the vault balance and the correspondent at the edge "
            "(KoreNet.API), the core (Fabric.Data), the chain (KoreChain), and the rail "
            "(GBCC/KoreSettlement). A non-zero drift halts outbound movement.",
        ),
        (
            "VaultExtractionGate",
            "Governs EXTRACTED transitions — capital leaving the vault envelope.",
            "No EXTRACTED transition is permitted without: (i) a PayLockX multi-signature "
            "quorum, (ii) a Sentinel evidence dossier in SETTLED-or-higher state, (iii) a "
            "KoreChain double-anchor on the release transaction, and (iv) a KoreTreasury "
            "sign-off that the extraction is consistent with the position envelope.",
        ),
        (
            "AuditStreamEmitter",
            "Forward-chained append-only audit stream.",
            "Every vault event (posting, transition, hold, release, reconciliation) is "
            "appended to the `korevault-audit-<pool>` KoreChain stream with a forward-chained "
            "SHA-256 hash. The stream is the canonical audit record for the pool and is "
            "delivered to regulators as part of the daily reporting pack.",
        ),
    ],
    "korepulse": [
        (
            "SignalIngress",
            "Accepts golden-signal telemetry from every module.",
            "Every module publishes latency/saturation/error-rate/traffic signals to the "
            "`signal.ingress` KorePulse endpoint at a minimum cadence of 1Hz. The ingress "
            "layer validates the signal schema, stamps arrival time, tags the emitting "
            "module identity, and fans out to the enrichment layer.",
        ),
        (
            "Enricher",
            "Joins signals against identity, corridor, and persona metadata.",
            "Enriches every incoming signal with the corridor, rail, persona, and current "
            "Sentinel enforcement state. Joined signals are the primary input to the vital-"
            "signs computation and to the SignalR fan-out for operator consoles.",
        ),
        (
            "GoldenSignalsEngine",
            "Computes p50/p95/p99, error rate, saturation, traffic per module.",
            "Streaming aggregation over a rolling 1s / 10s / 1m / 5m window. Each module is "
            "compared against its declared SLO band; breaches drive Sentinel observe/enforce "
            "events and opens a P1/P2/P3 incident according to the severity matrix.",
        ),
        (
            "DriftScoreComputer",
            "Computes the cross-layer drift score in conjunction with OmniView.",
            "Ingests the per-ledger balance snapshots from OmniView's collectors, computes "
            "the scalar divergence across the five ledger tiers, and publishes the per-"
            "corridor drift score on `drift.score` at 1Hz. A non-zero drift halts outbound "
            "traffic on the affected corridor.",
        ),
        (
            "KoreDoctor",
            "Self-healing remediation playbook runner.",
            "Consumes the golden-signals breach and drift-score events, selects the matching "
            "remediation playbook (pod restart, queue drain, cache purge, rail failover, "
            "sanctions-list refresh, HSM handshake), and executes it via the appropriate "
            "KoreOrchestrator saga. Every remediation is logged as an intent-anchored event.",
        ),
        (
            "EventBusFanOut",
            "Azure Service Bus and KEDA-scaled worker fan-out.",
            "Every KorePulse event is published to the Azure Service Bus topic tree under "
            "`korepulse/<domain>/<event>`. Subscribed workers are KEDA-scaled on queue depth; "
            "scaling events are themselves monitored as golden signals.",
        ),
        (
            "SignalRFanOut",
            "Operator-console live stream for every subscribed persona.",
            "Per-corridor, per-persona SignalR groups carry the subset of the event bus "
            "that the subscribed persona is entitled to see. The entitlement scope is "
            "enforced on subscribe (KoreID signed decision) and re-validated per-event at "
            "the hub.",
        ),
        (
            "TelemetryStore (Prometheus + OTLP)",
            "Long-horizon storage of signals and spans.",
            "Prometheus scrapes every module's `/metrics` endpoint at 15s cadence; OTLP "
            "spans flow to Azure Monitor. Grafana dashboards federate both sources for "
            "operator and supervisor views.",
        ),
    ],
    "sentinel": [
        (
            "CanonicalStateMachine",
            "13 `TransactionState` values — `CREATED` (0) through `FINAL` (5) on the happy path, plus `REJECTED`, `RETURNED`, `FAILED`, `CANCELLED`, `PENDING_REVIEW`, `ESCALATED`, and `FROZEN` (12) for exception and freeze paths.",
            "Implemented in `Sentinel.Module/Enums/SentinelEnums.cs` as a discriminated enum; "
            "transitions are guarded by KRPT tripwires defined in `Sentinel.Module/Policies`. "
            "Every transition emits a `sentinel.state.changed` signal carrying the before/after "
            "states, the triggering evidence, and the KRPT outcome.",
        ),
        (
            "KrptEngine (Kore Risk Prevention Tripwire)",
            "Rule-driven evaluator for every state transition.",
            "Each KRPT rule declares its trigger scope (state, event, corridor, rail, "
            "persona), its evaluation predicate (policy expression), and its enforcement "
            "outcome (observe | warn | freeze | enforce). Rules are loaded from the signed "
            "governance registry and are cryptographically versioned.",
        ),
        (
            "EvidenceCollector",
            "Assembles the canonical evidence dossier per transaction.",
            "Collects the ingress attestation (KoreNet.API), the entitlement decision "
            "(KoreID), the signature chain (LICK), the APO transitions (KoreVault), the "
            "rail dispatch proof (GBCC / KoreSettlement / KoreBridge / KoreCard), the "
            "counterparty ACK, the KoreChain inclusion proof, the PayLockX trace pack if "
            "applicable, and the OmniView drift attestation.",
        ),
        (
            "ShadowModeHarness",
            "24-72h dry-run environment for new KRPT rules.",
            "Every proposed KRPT rule is first deployed into the shadow environment where "
            "it evaluates live traffic and emits only observe events. Operators review the "
            "shadow delta on the `sentinelapi.korenet.cloud` dashboard; only after operator "
            "quorum sign-off does the rule promote to live-fire.",
        ),
        (
            "FreezeCoordinator",
            "Operates the FROZEN state: capital hold, rail block, escalation.",
            "When a transaction enters FROZEN, the coordinator (i) places a KoreVault hold "
            "on the affected capital, (ii) blocks outbound rail dispatch on the affected "
            "corridor, (iii) escalates to the supervisor quorum through QU.E.S.T., (iv) "
            "writes a Sentinel CRIT event to KoreChain, and (v) pauses further state "
            "transitions until the freeze is lifted.",
        ),
        (
            "LegalHoldCoordinator",
            "Externally imposed holds (court order, regulator demand).",
            "Operates the `FROZEN`-with-external-authority lift pattern — a freeze that cannot "
            "be cleared by the operator quorum alone and requires the Governor signatory plus "
            "the presenting external authority's attestation to lift. Holds are governed by the "
            "KoreNation jurisdictional policy and the bilateral MLATs recorded there.",
        ),
        (
            "EscalationGraph",
            "Review → freeze → legal hold ladder.",
            "Every Sentinel exception type maps to a ladder position (review at the "
            "first rung; freeze at the middle; legal hold at the top). Time in state "
            "on the ladder has declared escalation SLAs; breaches of the SLA escalate "
            "automatically to the next rung.",
        ),
        (
            "EvidenceAnchorer",
            "Writes the dossier to KoreChain at `FINAL` or `FROZEN` terminal states.",
            "On every terminal state, the complete evidence dossier is serialised, hashed, "
            "signed by the sentinel-service key, and written to KoreChain as the canonical "
            "closure record for the transaction. This is the artefact delivered to "
            "regulators and auditors.",
        ),
    ],
    "gbcc": [
        (
            "CorrespondentGraph",
            "Nostro / vostro / loro graph across all allied institutions.",
            "Nodes: Kore Nation institutions (KCSA vault, KoreCard processor), allied "
            "correspondents (Investec, Standard Chartered, Bank ABC Zimbabwe, HSBC, Wise, "
            "Standard Bank, Bank of China CBDC bridge). Edges: nostro / vostro / loro "
            "relationships with per-edge SLA, cutoff, format variant, and cryptographic "
            "identity.",
        ),
        (
            "PlaybookRegistry",
            "Per-bank operational playbook (cutoff, format, rails).",
            "Each counterparty has a signed playbook: acceptable formats (MT vs MX "
            "preference, specific field variants, STP / non-STP branching), cutoff times "
            "by currency, rail selection defaults, acknowledgement expectations, dispute "
            "flow, and reconciliation cadence. Playbooks are updated via the governance "
            "signing ceremony.",
        ),
        (
            "MxMtTranslator",
            "Bidirectional ISO 20022 ↔ SWIFT MT translation.",
            "Canonicalises KoreNet instructions, emits MX (pacs.008 / pacs.009 / pacs.002 / "
            "camt.053 / camt.054 / camt.056) for CBPR+-ready counterparties, emits MT "
            "(MT103 / MT202COV / MT202 / MT900 / MT910 / MT199) for non-CBPR+ counterparties. "
            "Every translation carries a cryptographic equivalence attestation.",
        ),
        (
            "RailDispatcher",
            "SWIFT / RTGS / ACH / CBDC outbound dispatcher.",
            "Submits the translated instruction to the appropriate rail — SWIFT Alliance "
            "Gateway for SWIFT traffic, the RTGS host interface for domestic RTGS, ACH "
            "file upload for ACH corridors, CBDC bridge call for CBDC corridors. Each "
            "dispatch is signed by LICK and recorded as a Sentinel evidence artefact.",
        ),
        (
            "SanctionsPerimeter",
            "Continuous screening against OFAC / EU / UN / UK / local lists.",
            "Lists are ingested at least every 60 minutes from the authoritative "
            "government feeds. Every outbound instruction is screened against every list "
            "before dispatch; hits quarantine the instruction to the sanctions-review "
            "queue and raise a Sentinel enforcement event.",
        ),
        (
            "AcknowledgementMatcher",
            "Matches inbound MT199/900/910 and pacs.002 to outbound instructions.",
            "Correlates acknowledgements on UETR, reference number, and amount; updates "
            "the KoreSettlement finality state machine on match; raises a Sentinel "
            "exception on mismatch or timeout.",
        ),
        (
            "CutoffScheduler",
            "Per-corridor cutoff clock and queueing.",
            "Runs the per-currency, per-corridor cutoff clock. Outbound instructions "
            "arriving after cutoff are queued for the next business window; exception "
            "paths are available for Governor-signed emergency releases. The clock is "
            "tied to the KoreNation jurisdictional time-zone policy.",
        ),
        (
            "ReconciliationEngine",
            "Daily nostro / vostro reconciliation.",
            "Pulls EOD statements (camt.053 or MT950), normalises, compares against "
            "KoreVault's per-pool balance, produces the reconciliation attestation. "
            "Divergences raise an OmniView drift event and are routed to KoreTreasury "
            "for investigation.",
        ),
    ],
    "koreorchestrator": [
        (
            "SagaCoordinator",
            "Compensating-saga orchestration engine.",
            "Each composed plan declares forward actions and their compensating inverses. "
            "The coordinator drives forward actions sequentially, recording each commit; "
            "on a downstream failure it walks the compensation chain backward to fully "
            "unwind the partial state. Persistence is durable in Fabric.Data so that "
            "coordinator restarts resume in-flight sagas correctly.",
        ),
        (
            "PersonaRouter",
            "Routes sub-instructions to the right persona at the right moment.",
            "Every composed plan names the personas involved (originator, signer quorum, "
            "counterparty, beneficiary, compliance officer, auditor-of-record). Sub-"
            "instructions carrying persona-specific actions are routed through the "
            "appropriate KoreID-bound channel at the appropriate saga step.",
        ),
        (
            "RailSelector",
            "Corridor-aware, cost-aware, risk-aware rail selection.",
            "Evaluates the candidate rails for a given instruction against the corridor "
            "cost model (GBCC fees, KoreSettlement finality speed, KoreBridge swap rate, "
            "KoreCard authorisation friction) and the risk budget (KoreTreasury exposure, "
            "Sentinel enforcement band, Hummingbird behavioural envelope). Emits a signed "
            "rail decision that is binding on the saga.",
        ),
        (
            "EscrowChoreographer",
            "Arms, observes, evaluates and releases escrow legs.",
            "Wraps the Escrow module for multi-leg transactions: arms the escrow leg with "
            "declared conditions, subscribes to the condition-satisfaction feed, triggers "
            "the release on satisfaction, and handles dispute paths through the sovereign "
            "arbitration panel.",
        ),
        (
            "HumanInLoopLadder",
            "Approval ladders for high-value or high-risk transactions.",
            "When a plan's value or risk envelope triggers human review, the ladder "
            "suspends saga progress, raises the approval request on QU.E.S.T. with the "
            "full context pack, waits for the required quorum sign-off, and resumes the "
            "saga on approval (or walks the compensation chain on denial).",
        ),
        (
            "AiAdvisoryInterface",
            "LLM-assisted decisioning at composition time.",
            "Queries the QU.E.S.T. LLM advisory plane with the plan context (amount, "
            "corridor, counterparty, historical pattern) and receives a recommendation "
            "(rail, timing, escalation trigger). The recommendation is stored in the "
            "evidence dossier but is *advisory only* — policy-engine decisions prevail.",
        ),
        (
            "PolicyEngine",
            "Hard policy evaluation — KoreNation, Sentinel, KoreTreasury.",
            "Every composed plan is evaluated against the sovereign jurisdiction policy "
            "(KoreNation), the current Sentinel enforcement state, and the KoreTreasury "
            "exposure envelope. A hard deny from any of these three halts composition; "
            "there is no AI-advisory path that can override a policy deny.",
        ),
        (
            "EvidenceBundler",
            "Aggregates saga-wide evidence into the Sentinel dossier.",
            "Every forward action and every compensation produces an evidence artefact. "
            "The bundler aggregates them into the composite saga dossier, attaches the "
            "policy-engine decisions and the AI-advisory records, and hands the complete "
            "pack to Sentinel at saga terminal.",
        ),
    ],
    "lick": [
        (
            "SigningGateway",
            "Single ingress for every signing request in the platform.",
            "Exposes `POST /v1/sign` for HMAC-SHA256 signatures and `POST /v1/hsm/sign` "
            "for RSA-4096 HSM signatures. Every request must carry a valid policy binding "
            "envelope; requests without one are refused at the gateway and logged to "
            "KoreChain as signing-floor breaches.",
        ),
        (
            "PolicyBinder",
            "Enforces the no-policy no-sign doctrinal boundary.",
            "Parses the policy binding on every signing request: the envelope hash, the "
            "authorised signer identity (bound to KoreID), the authorised counterparty, "
            "the authorised window, and the authorised rail. Any missing element causes "
            "rejection. Valid bindings are persisted for the duration of the signature's "
            "validity for audit.",
        ),
        (
            "HmacFloor",
            "HMAC-SHA256 signing for high-throughput service-to-service use.",
            "Backed by AKS-local key material protected by the Azure Dedicated HSM-"
            "sealed KEK. Used for KoreNet.API ingress verification, receipt signing, and "
            "service-mesh attestation. Rotation cadence: 30 days under quorum approval.",
        ),
        (
            "HsmCeiling",
            "RSA-4096 HSM signing for sovereign-tier authorisations.",
            "Backed by Azure Dedicated HSM (FIPS 140-3 Level 3). Used for NCD issuance, "
            "KORS.GoLive arming, high-value (>£1M-equivalent) transfer authorisations, "
            "and release-note notarisation. Each HSM sign operation produces an HSM "
            "attestation log entry anchored to KoreChain.",
        ),
        (
            "KeyCeremonyOrchestrator",
            "Tri-party HSM key generation / rotation / destruction.",
            "Every key ceremony requires three authorised participants (operator quorum "
            "member, compliance officer, external notary) co-present via the three-way "
            "attestation protocol. Emits a signed ceremony receipt that is committed to "
            "KoreChain alongside the HSM attestation log.",
        ),
        (
            "QuadSignatoryCollector",
            "Collects the four sovereign notarisation signatures.",
            "For release notes and notarised financial documentation, enforces the four-"
            "signatory requirement: BW Maiden, Governor, Kore Society Sovereign DAO "
            "Cooperative, and General Benjii. Requests missing any of the four are "
            "rejected at the collector and the attempt is logged.",
        ),
        (
            "ReceiptChain",
            "Forward-chained audit of every signing operation.",
            "Every signing operation — successful or failed — is appended to the "
            "`lick-receipt-<environment>` KoreChain stream with a forward-chained SHA-256 "
            "hash over the policy binding, the signer identity, the timestamp, and the "
            "outcome. The stream is the canonical audit record of LICK's signing floor.",
        ),
        (
            "PqcHybridSigner",
            "ECDSA + Dilithium3-SHA3 hybrid signing for quantum-resistant paths.",
            "For KoreMesh, KoreSettlement S2S IBAN, and external sovereign attestations, "
            "produces hybrid ECDSA (P-384) + Dilithium3-SHA3 signatures. A verifier must "
            "validate both components; this gives a binding defence against both classical "
            "forgery and future quantum attack.",
        ),
    ],
    "koremesh": [
        (
            "MeshUplinkManager",
            "LEO / MEO / GEO satellite uplink pool manager.",
            "Maintains connectivity to the KoreMesh QuantumSatelliteMesh constellation. "
            "Tracks per-uplink availability, latency, bandwidth, and per-hop signed "
            "attestation capability. Selects uplinks based on destination jurisdiction "
            "and operator quorum preference.",
        ),
        (
            "PqcChannelEstablisher",
            "CRYSTALS-Kyber-1024 / Dilithium-5 channel establishment.",
            "Establishes a post-quantum key-exchange session per uplink pair. KEM uses "
            "Kyber-1024 (NIST PQC Level 5); signatures use Dilithium-5. Every session is "
            "fresh; session keys rotate on a 15-minute cadence or on volumetric threshold.",
        ),
        (
            "StoreAndForwardQueue",
            "Latency-tolerant, jurisdictional-aware message queue.",
            "Envelopes are persisted in the per-jurisdiction forward queue, encrypted at "
            "rest with the destination-jurisdiction's sovereign public key, and dequeued "
            "when the next authorised uplink to the destination is available. Persistence "
            "is durable for at least 7 days.",
        ),
        (
            "PerHopAttestor",
            "Signs every hop envelope with the station-specific PQC key.",
            "Each satellite relay carries its own station-specific Dilithium-5 key. Every "
            "envelope is signed on transit, producing a cumulative hop chain that the "
            "receiver verifies on delivery. A broken hop chain quarantines the envelope "
            "and fails over the corridor to an alternate uplink set.",
        ),
        (
            "JurisdictionRouter",
            "Sovereign-policy-aware routing decisions.",
            "Queries KoreNation's jurisdictional policy for the destination, the "
            "traversal set, and any sanctioned intermediate hops. Routes are chosen to "
            "satisfy the policy (e.g. sanctioned-corridor messages route through the "
            "designated neutral uplink; allied-sovereign messages through the bilateral "
            "channel).",
        ),
        (
            "DestinationGateway",
            "Re-entry into the canonical KoreNet.API ingress.",
            "On arrival at the destination gateway, envelopes re-enter the platform "
            "through the normal KoreNet.API ingress path — same LICK verification, same "
            "entitlement evaluation, same evidence-dossier assembly. The KoreMesh "
            "transport is transparent to the downstream processing.",
        ),
        (
            "TamperEvidenceAuditor",
            "Reviews hop chains post-delivery for integrity.",
            "Runs on a batch cadence, reviews delivered envelopes' hop chains, cross-"
            "references against the station attestation logs, and raises Sentinel events "
            "on any detected anomaly. The auditor's outcomes are part of the KoreMesh "
            "evidence record for every transaction.",
        ),
    ],
    "korebridge": [
        (
            "CorridorRegister",
            "Signed register of bridge-eligible asset × fiat × rate band × venue.",
            "Canonical catalogue of which assets may bridge against which fiat corridors "
            "at which rate band through which venue. Every entry names the risk budget, "
            "the exposure cap, the counterparty set, and the corridor-specific controls. "
            "Signed by the KoreTreasury quorum.",
        ),
        (
            "HtlcPairOrchestrator",
            "Pairs fiat-leg and crypto-leg HTLC contracts.",
            "Authors the fiat-leg contract (KoreVault encumbrance or GBCC dispatch) and "
            "the crypto-leg contract (Bitcoin P2SH HTLC, Ethereum HTLC contract, TRON "
            "equivalent) with matching preimages and time locks. Both legs commit "
            "atomically or both abort.",
        ),
        (
            "PreimageCustodian",
            "LICK-held preimage with quorum release.",
            "The HTLC preimage is held in LICK under the PayLockX-grade quorum discipline. "
            "Release of the preimage requires both legs' signed ready state and the "
            "KoreTreasury exposure clearance. Release is atomic — once disclosed, the "
            "preimage unlocks both legs simultaneously.",
        ),
        (
            "ChainObservers (BTC / ETH / TRON)",
            "Per-chain inclusion watchers.",
            "Node-client observers (Bitcoin Core, Ethereum execution client, TRON full "
            "node) subscribed to the chain's inclusion stream. Each observer emits a "
            "confirmation event on target depth (6 BTC confirmations, 15 ETH blocks, "
            "19 TRON blocks), and feeds it into the pair orchestrator.",
        ),
        (
            "LiquidityPoolManager",
            "Internal crypto-fiat liquidity pool coordination.",
            "Manages the institutional stablecoin pools (USDT ERC-20 / TRC-20, USDC ERC-20), "
            "balances positions across venues (OKX, Binance, Kraken, Bank of China CBDC "
            "bridge), and coordinates rebalancing with KoreTreasury's position-keeping desk.",
        ),
        (
            "SwapVenue Integrations",
            "OKX, Binance, Kraken, CBDC bridge adapter ports.",
            "Per-venue adapter ports normalising the venue's order lifecycle into the "
            "canonical KoreBridge model. Production flags (`FORCE_OKX_PRODUCTION`, "
            "`FORCE_KRAKEN_PRODUCTION`, `BLOCKCHAIN_MODE`) govern whether the adapter "
            "routes to the live venue or to the bench environment.",
        ),
        (
            "EvidenceAssembler",
            "Composite bridge evidence pack.",
            "Assembles the fiat leg evidence (pacs.008/pacs.002/MT103/MT900/MT910), the "
            "crypto leg evidence (txid + confirmations), the HTLC preimage disclosure, "
            "the pair-commit attestation, and the KoreChain double-anchor into the "
            "canonical bridge evidence pack.",
        ),
    ],
    "korecard": [
        (
            "IssuanceEngine",
            "Virtual, physical, and KoreOne Black metal issuance pipeline.",
            "Production of virtual card PANs (CMS-backed), physical plastics via the "
            "contracted personalisation bureau, and KoreOne Black metal tier via the "
            "hand-milling partner. Every PAN is tokenised at issuance with DUKPT keys "
            "derived from the LICK HSM.",
        ),
        (
            "PciTokenisationVault",
            "PCI-DSS Level 1 cardholder-data environment.",
            "Stores every PAN as an HSM-wrapped token under DUKPT. The cardholder data "
            "environment is network-isolated in a dedicated AKS namespace with NetworkPolicy "
            "locking down ingress / egress to only the authorised scheme endpoints and the "
            "tokenisation service.",
        ),
        (
            "AuthorisationEngine (ISO 8583)",
            "Scheme-facing authorisation request / response processor.",
            "Handles the ISO 8583 authorisation message set from the scheme (Visa, "
            "Mastercard, American Express). Applies stand-in rules when the issuer "
            "connection is impaired, velocity controls, behavioural binding via "
            "Hummingbird, and KoreVault encumbrance on approval.",
        ),
        (
            "ClearingProcessor",
            "Scheme clearing file import / export (IPM, TCR, ECCF).",
            "Processes inbound scheme clearing files, reconciles against prior "
            "authorisations, creates the Sentinel evidence dossier for each cleared "
            "transaction, and emits the outbound clearing file for the Kore Nation's "
            "own acquired traffic.",
        ),
        (
            "SettlementReconciler",
            "Scheme settlement report reconciliation.",
            "Imports scheme settlement reports, reconciles against KoreVault's card-float "
            "pool, and produces the cleared net settlement instruction for KoreSettlement "
            "to dispatch to the scheme-nominated settlement bank.",
        ),
        (
            "DisputesAndChargebacks",
            "Back-office chargeback, arbitration, and dispute lifecycle.",
            "Handles the inbound chargeback stream, drives the KoreOrchestrator dispute "
            "saga, coordinates evidence collection (transaction detail, 3DS record, "
            "authorisation log, behavioural trace), submits the response per scheme "
            "timetable, and resolves the outcome.",
        ),
        (
            "FraudControls",
            "Behavioural, velocity, geographic, merchant-category controls.",
            "Per-card, per-persona, per-corridor controls. Integrates with Hummingbird "
            "for behavioural scoring, Sentinel for enforcement state, and the "
            "EntitlementGraph for persona × merchant-category policy.",
        ),
        (
            "ScheduledComplianceRunner",
            "Quarterly ASV scan and annual QSA assessment orchestrator.",
            "Triggers the quarterly ASV scan programme and the annual on-site QSA "
            "assessment; archives the outcomes to KoreChain as part of the compliance "
            "evidence pack delivered to regulators.",
        ),
    ],
    "kors-golive": [
        (
            "NineteenSectionPipeline",
            "Ordered activation pipeline from key ceremony to sovereign declaration.",
            "Implements the nineteen canonical sections in order: (01) Cryptographic key "
            "ceremony, (02) HSM arming, (03) Validator-mesh activation, (04) KoreChain "
            "anchor cadence, (05) KoreVault pool import, (06) KoreNation policy arm, "
            "(07) KoreID PKI arm, (08) LICK signing floor arm, (09) Sentinel KRPT load, "
            "(10) GBCC playbook arm, (11) KoreSettlement corridor arm, (12) KoreBridge "
            "corridor register, (13) KoreCard scheme arm, (14) PayLockX quorum arm, "
            "(15) KoreTreasury envelope load, (16) KorePulse golden-signal baseline, "
            "(17) OmniView drift baseline, (18) QU.E.S.T. campaign library load, "
            "(19) Sovereign declaration and handover.",
        ),
        (
            "ReadinessGateEvaluator",
            "Per-section automated + attested readiness evaluator.",
            "Every section declares its readiness criteria: automated checks (health-"
            "probes green for N minutes, golden signals within band, drift score zero), "
            "attested criteria (operator signature, compliance signature, external notary "
            "signature). A section advances only when every criterion passes.",
        ),
        (
            "ArmingAuthority",
            "Quorum-gated section advancement.",
            "Advancement of each section to its ACTIVE state requires a quorum signature "
            "from the designated arming authority (different authorities for different "
            "sections — validator mesh requires validator quorum, sovereign declaration "
            "requires the full sovereign operator quorum).",
        ),
        (
            "GlobalAutonomyStateFlag",
            "Process-wide fail-closed guardrail.",
            "A single flag — ACTIVE or INACTIVE — governed by the arming authority. "
            "ACTIVE requires Sentinel, GBCC and KORS.GoLive itself to all be in their "
            "ACTIVE-armed states. A transition of any of these three to non-ACTIVE "
            "returns the flag to INACTIVE and halts all outbound traffic within the "
            "configured evacuation window (default 300 seconds).",
        ),
        (
            "RollbackCoordinator",
            "Staged deactivation path for every section.",
            "For every advance, a compensating rollback is declared. A section's "
            "advancement can be reversed in any order down to the pre-section state. "
            "Rollback is used for controlled maintenance and for rejected arming "
            "attempts.",
        ),
        (
            "OperatorHandoverProtocol",
            "Signed baton pass from activation to steady-state.",
            "Activation operator signs the sovereign handover attestation; steady-state "
            "operator quorum countersigns; signed handover pack is committed to KoreChain; "
            "the steady-state operator quorum becomes the authorised signer quorum for "
            "the live platform.",
        ),
        (
            "EvidenceArchiver",
            "Section-by-section evidence pack.",
            "Every section produces its own evidence pack (readiness-evaluator output, "
            "quorum signatures, timing, anomalies). The pack is archived to KoreChain and "
            "is part of the platform's regulatory evidence base.",
        ),
    ],
    "hummingbird": [
        (
            "HB777 Ensemble Model",
            "Per-persona behavioural anomaly scorer.",
            "Ensemble of gradient-boosted trees, sequence transformers, and graph-neural "
            "feature embedders. Features span velocity, geography, device, counterparty, "
            "corridor, rail, amount, time-of-day and graph-neighbourhood signals. Returns "
            "a scalar anomaly score plus a per-feature contribution vector.",
        ),
        (
            "BaselineComputer",
            "Per-persona, per-corridor, per-scenario baseline.",
            "Continuously maintains rolling baseline distributions per persona. Baselines "
            "are segmented by corridor, by counterparty class, and by operational scenario "
            "(steady-state vs campaign vs drill). Score is the standardised divergence "
            "from the applicable baseline.",
        ),
        (
            "SniffTraceEmitter",
            "Canonical behavioural trace artefact.",
            "Every transaction emits a sniff-trace entry capturing the score at each "
            "state transition, the baseline against which it was computed, the features "
            "that contributed, and the model version. Sniff-traces are part of the "
            "Sentinel evidence dossier.",
        ),
        (
            "DriftDetector",
            "Statistical drift monitor on model inputs and outputs.",
            "Monitors input feature distributions and output score distributions against "
            "the training reference. Drift beyond the declared band triggers an operator "
            "review and (if sustained) a shadow-model retrain cycle.",
        ),
        (
            "ClosedLoopTrainer",
            "Feedback-driven retraining loop.",
            "Every supervisor review outcome feeds back into the training set. Weekly "
            "retraining in the shadow environment; promotion to live follows the Sentinel "
            "shadow-mode discipline (24-72h dry-run, operator sign-off, signed promotion "
            "attestation to KoreChain).",
        ),
        (
            "PepScreener",
            "Politically-exposed-person and adverse-media screening.",
            "Continuous screening of counterparties against the PEP list, the adverse-"
            "media feed, and the sanctions lists. Hits are written into the sniff-trace "
            "and trigger the appropriate Sentinel enforcement path.",
        ),
        (
            "BehaviouralBindingCoordinator",
            "Live binding of active sessions to behavioural envelope.",
            "In conjunction with KoreID, binds every active session to its behavioural "
            "envelope (device, geo, velocity, score). Drift beyond the binding triggers "
            "KoreID live revocation.",
        ),
        (
            "EnforcementHookSet",
            "Sentinel / KoreID / KoreVault integration hooks.",
            "On hard-block thresholds and sustained advisory patterns, dispatches the "
            "enforcement actions: KoreID revocation, KoreVault lock, Sentinel freeze, "
            "escalation to the operator quorum through QU.E.S.T.",
        ),
    ],
    "omniview": [
        (
            "FiveTierCollector",
            "Scheduled balance collectors for edge / core / vault / chain / rail.",
            "Five specialised collectors: the edge collector queries KoreNet.API's "
            "ingress attestations; the core collector queries Fabric.Data's canonical "
            "tables; the vault collector queries KoreVault's APO ledger; the chain "
            "collector queries KoreChain's committed leaves; the rail collector queries "
            "GBCC and KoreSettlement's rail-side reconciliation.",
        ),
        (
            "CanonicalUnion",
            "Normalises the five tiers into a single canonical composite.",
            "Resolves timezone, currency, decimal-precision and identifier differences "
            "across the five tiers into a single canonical representation. The canonical "
            "union is the sovereign source of consistency truth.",
        ),
        (
            "DriftScoreComputer",
            "Scalar cross-tier divergence per corridor.",
            "Computes the scalar drift score as a weighted sum of tier divergences, "
            "published on a 1Hz cadence to KorePulse. A non-zero drift halts outbound "
            "traffic on the affected corridor.",
        ),
        (
            "ExceptionQueue",
            "Persistent queue of unresolved drift events.",
            "Every non-zero drift opens an exception in the queue with its context "
            "(corridor, tiers involved, current score, trend). Exceptions are routed to "
            "the appropriate persona (treasury for FX, compliance for sanctions, "
            "operations for rail reconciliation).",
        ),
        (
            "PersonaDashboards",
            "Corridor-scoped, persona-scoped live dashboards.",
            "Dashboards for KoreTreasury (liquidity drift), Sentinel supervisor "
            "(enforcement drift), KoreNation sovereign operator (jurisdiction drift), "
            "KoreCard processor (scheme drift), PayLockX operator (transaction drift). "
            "All fed from the canonical union.",
        ),
        (
            "ReconciliationRunner",
            "Scheduled reconciliation jobs per tier pair.",
            "Pairs (edge, core), (core, vault), (vault, chain), (chain, rail) run "
            "scheduled reconciliations at corridor-specific cadence (seconds for the "
            "hot corridors, minutes for the warm, hours for the cold).",
        ),
        (
            "SignedAttestationProducer",
            "Daily signed reconciliation attestation to KoreChain.",
            "Produces the signed daily reconciliation attestation carrying the drift "
            "score per corridor, the set of unresolved exceptions, and the supervisor "
            "acknowledgements. Committed to KoreChain as part of the daily audit pack.",
        ),
    ],
    "quest": [
        (
            "CommandConsole",
            "Operator-facing web console for General Benjii and the quorum.",
            "The primary operator UI — real-time corridor status, campaign library, "
            "decision log, shadow-mode drill environment, arming authority panel. "
            "Access governed by KoreID with behavioural binding.",
        ),
        (
            "CampaignEngine",
            "Multi-step strategic campaign orchestrator.",
            "Authors and drives campaigns (cross-border institutional liquidity "
            "movements, sanctioned-corridor settlements, sovereign-bilateral exchanges, "
            "KORS.GoLive rehearsals). Campaigns are executed through the "
            "KoreOrchestrator saga engine.",
        ),
        (
            "PlaybookLibrary",
            "Signed, versioned library of pre-vetted response playbooks.",
            "Every playbook is a named, signed, versioned artefact. Playbooks cover "
            "incident response (rail outage, sanctions escalation, HSM failure), "
            "campaign execution (sovereign liquidity movement, strategic escrow "
            "release), and drill rehearsal.",
        ),
        (
            "ReadinessScoreboard",
            "Operational health score per corridor and per module.",
            "Composite readiness score combining KorePulse golden signals, Sentinel "
            "enforcement state, OmniView drift score, KoreTreasury envelope posture, "
            "and arming-authority state. Dashboarded for supervisor review.",
        ),
        (
            "DrillHarness",
            "Shadow-mode rehearsal environment for campaigns.",
            "Every live-fire campaign is preceded by a drill in the shadow environment. "
            "The drill runs the full campaign against the shadow platform, produces the "
            "full Sentinel evidence pack, and requires operator quorum sign-off before "
            "the live-fire arming gate opens.",
        ),
        (
            "DecisionLog",
            "Cryptographically-anchored intent log.",
            "Every operator decision is recorded as a signed intent envelope with the "
            "full context. Committed to KoreChain alongside the Sentinel dossier for "
            "the resulting transactions. The log is the *what was intended* stream in "
            "the sovereign audit record.",
        ),
        (
            "AfterActionArchiver",
            "Post-campaign evidence archive and lessons-learned pack.",
            "After every campaign, assembles the full evidence pack (campaign plan, "
            "execution trace, Sentinel dossier, operator decisions, outcome), runs the "
            "after-action review with the operator quorum, and archives the signed "
            "lessons-learned pack to KoreChain.",
        ),
    ],
    "koretreasury": [
        (
            "PositionBook",
            "Real-time consolidated position across all pools and rails.",
            "Every KoreVault encumbrance, PayLockX execution, KoreBridge swap, KoreCard "
            "authorisation, KoreSettlement dispatch, GBCC correspondent draw produces a "
            "position entry. The book is maintained in memory with durable snapshots "
            "to Fabric.Data on a 1s cadence.",
        ),
        (
            "LiquidityLadder",
            "Intraday through 90-day cash ladder planner.",
            "Projects available, committed, encumbered, in-flight, and forecast liquidity "
            "across all currencies and rails. Planning horizons: intraday (15-minute "
            "buckets), daily (next 14 days), and strategic (next 90 days).",
        ),
        (
            "FxHedgingDesk",
            "Multi-currency exposure hedging programme.",
            "Computes aggregate FX exposure per currency pair, proposes hedges against "
            "the declared risk envelope, and executes approved hedges through the "
            "relevant rail (KoreBridge for crypto-denominated hedges, KoreSettlement "
            "for bank-counterparty hedges, KoreCard for scheme-denominated hedges).",
        ),
        (
            "ExposureLimitEngine",
            "Per-counterparty, per-corridor, per-asset limit enforcement.",
            "Enforces the declared exposure limits in real time. A proposed action "
            "that would breach any limit is either quorum-reviewed, hedged, or refused. "
            "Breaches produce an OmniView exception and a Sentinel enforcement event.",
        ),
        (
            "MoneySupplyAggregator",
            "Sovereign money-supply aggregate across all pools.",
            "Aggregates across every KoreVault pool, nostro / vostro, stablecoin "
            "position, active bridge, outstanding card float. The aggregate is the "
            "authoritative sovereign money-supply figure for the Kore Nation.",
        ),
        (
            "StressTestRunner",
            "Scenario simulation of adverse FX / rail / sanctions events.",
            "Continuously simulates adverse scenarios — FX shocks, correspondent-bank "
            "shocks, rail outages, sanctions escalations. Outcomes feed back into the "
            "treasury envelope as dynamic limits.",
        ),
        (
            "ReportingPackGenerator",
            "Regulatory and internal reporting pack producer.",
            "Produces the daily sovereign reporting pack (liquidity, exposure, FX, "
            "stress-test outcomes), the monthly regulatory pack, and the quarterly "
            "institutional pack. Signed by the treasury quorum and committed to "
            "KoreChain.",
        ),
    ],
    "paylockx": [
        (
            "VaultTransactionProcessor",
            "300-second transaction lifecycle state machine.",
            "`initiate → add-co-signer-approvals → (on quorum) execute → attest`. "
            "Initiation starts the 300s timer; approvals must arrive within it or the "
            "transaction auto-expires. Implemented in the PayLockx companion "
            "`backend/app/main.py` as the canonical FastAPI lifecycle handler.",
        ),
        (
            "InvisibleForceValidator",
            "Strict JSON schema + X.509 cert + PoW + rate limit.",
            "Strict JSON-schema validation, 15-minute X.509 signer certificates "
            "(RSA-2048), per-vault rate limiting (10 × required_signers per hour with "
            "24-hour freeze on breach), SHA3-256 proof-of-work with `0000` difficulty "
            "for rejection votes, hybrid ECDSA + Dilithium3-SHA3 signatures.",
        ),
        (
            "MultiSignatureCollector",
            "Quorum management for 2+ signers.",
            "Collects and validates signatures from authorised signers (typically "
            "General Benjii and BW Maiden, with the Governor and KSS DAO Cooperative "
            "for release-note artefacts). Each signature is bound to a policy envelope "
            "and validated via LICK.",
        ),
        (
            "PayLockXLock",
            "Threading-aware vault-capacity lock.",
            "Reserves the exact capacity required for a live transfer, including the "
            "fee buffer, for the duration of the PayLockX transaction. Released on "
            "settlement finality or on signed abort.",
        ),
        (
            "TraceGenerators",
            "Four canonical traces per transaction.",
            "`CopySlipGenerator` (payment details, beneficiary, authorisation, "
            "compliance), `MirrorLedgerTraceGenerator` (Merkle root + blockchain "
            "anchors), `SniffSniffAiTraceGenerator` (Hummingbird anomaly + PEP), "
            "`HB777TraceGenerator` (Hummingbird Data Logic Engine GPU metrics).",
        ),
        (
            "PdfPackAssembler",
            "Kore Collective template assembler with release codes.",
            "Builds the comprehensive PDF pack using the Kore Collective Template "
            "(A4, word-wrapped tables, non-breaking sections, adequate header/footer "
            "space). Embeds the release codes (Certificate Hash, KESF-{date}-{guid} "
            "Settlement Transaction ID, Release ID, CC-{date}-{uuid} Compliance "
            "Certificate Number, PID primary/secondary, Verification Hash).",
        ),
        (
            "ForcedCreditProcessor",
            "T+0 immediate-settlement path for specific rails.",
            'For Investec nostro and Zimbabwe nostro: `settlement_mode="T+0_IMMEDIATE"`, '
            '`processing_priority="EMERGENCY"` after dual-control approval. Produces '
            "the forced-credit evidence record signed by the four sovereign signatories.",
        ),
        (
            "GlobalFinancialGateway",
            "QuantumRouter, ComplianceNexus, SettlementMatrix, AISupervisor.",
            "The outbound payment-plane composition: `QuantumRouter` selects the corridor "
            "and rail; `ComplianceNexus` enforces the jurisdiction policy; "
            "`SettlementMatrix` coordinates the rail dispatch; `AISupervisor` provides "
            "the Hummingbird-assisted advisory.",
        ),
    ],
    "korenation": [
        (
            "JurisdictionRegistry",
            "Per-country sovereign policy encoding.",
            "For every declared jurisdiction: permitted rails, permitted counterparty "
            "classes, permitted asset classes, permitted operations, reporting schema, "
            "local sanctions list, local AML escalation path. Signed and versioned.",
        ),
        (
            "PolicyEvaluator",
            "Per-instruction jurisdictional policy evaluation.",
            "Every instruction is evaluated against every jurisdiction it touches. A "
            "non-permitted combination halts the instruction at the gateway; a "
            "permitted combination produces a signed jurisdictional decision that is "
            "stamped onto the envelope.",
        ),
        (
            "SanctionsIngester",
            "Continuous ingest of OFAC / EU / UN / UK / local lists.",
            "Ingests the authoritative feeds at least every 60 minutes, normalises to "
            "the canonical sanctions schema, and publishes deltas through KorePulse "
            "for downstream propagation.",
        ),
        (
            "ReportingSchemaManager",
            "Per-jurisdiction regulatory reporting schemas.",
            "OECD CRS, FATCA, EU DAC6, local tax, local sanctions reporting, local AML "
            "escalation reports. Maintained as signed schema versions with "
            "backward-compatible migration rules.",
        ),
        (
            "S2SIbanRegistrar",
            "Sovereign-to-Sovereign IBAN rail registry.",
            "Registry of allied sovereign states that have signed the bilateral "
            "operating agreement. Each entry binds the sovereign authority, the signer "
            "quorum, the corridor envelope, and the rail operator.",
        ),
        (
            "BilateralMlatRegistry",
            "Mutual Legal Assistance Treaty registry per corridor.",
            "Encoding of the bilateral MLATs governing legal-hold, data-request, and "
            "asset-freezing cooperation between the Kore Nation and each counterparty "
            "jurisdiction.",
        ),
        (
            "SovereignReportingPackGenerator",
            "Daily regulatory reporting pack producer.",
            "Produces the daily per-jurisdiction reporting pack: sanctions activity, "
            "regulator-relevant transactions, AML escalations, legal-hold status. "
            "Signed by the sovereign operator quorum and committed to KoreChain.",
        ),
    ],
    "koresettlement": [
        (
            "CanonicalInstructionBuilder",
            "KoreNet-canonical instruction representation.",
            "Accepts the upstream composed instruction from KoreOrchestrator and "
            "produces the KoreNet-canonical form: UETR, debit side, credit side, "
            "amount, currency, value date, intermediary chain, remittance info, "
            "regulatory annex, LICK signature. The canonical form is the stable "
            "representation from which all rail formats are derived.",
        ),
        (
            "MtFormatter",
            "SWIFT MT103 / MT202COV / MT202 / MT900 / MT910 / MT199 formatter.",
            "Produces the SWIFT MT format from the canonical instruction with full "
            "field validation (2-char codes, 3-char codes, BIC, IBAN, LEI). Output "
            "passes SWIFT Alliance Gateway validation before dispatch.",
        ),
        (
            "MxFormatter",
            "ISO 20022 pacs.008 / pacs.009 / pacs.002 / camt.053 / camt.054 / camt.056.",
            "Produces the ISO 20022 MX format, CBPR+-aligned. Output is validated "
            "against the ISO 20022 XSD before dispatch and carries the CBPR+ "
            "enhanced data (LEI, purpose-of-payment, structured remittance).",
        ),
        (
            "MxMtEquivalenceAttestor",
            "Cryptographic equivalence attestation for MX ↔ MT fallback.",
            "When falling back from MX to MT for a non-CBPR+ counterparty, produces a "
            "cryptographic equivalence attestation signed by LICK. The attestation is "
            "stored alongside the instruction so that a regulator can audit the "
            "equivalence without re-deriving it.",
        ),
        (
            "FinalityDeclarator",
            "Seven-artefact evidence-bound finality declaration.",
            "Declares a settlement FINAL only when: (i) the outbound instruction is held "
            "in canonical form; (ii) the rail dispatch attestation from GBCC is held; "
            "(iii) the counterparty ACK in the matching format is held; (iv) the "
            "KoreChain double-anchor inclusion proof is held; (v) the KoreVault APO "
            "is at SPENDABLE; (vi) the Sentinel dossier is complete; (vii) the OmniView "
            "drift-score confirmation is zero for the corridor.",
        ),
        (
            "AckIntake",
            "MT199/900/910 and pacs.002 inbound acknowledgement intake.",
            "Ingests inbound acknowledgements, correlates on UETR, updates the "
            "canonical instruction's finality state, and emits a `settlement.ack.received` "
            "KorePulse signal. Mismatches or timeouts raise Sentinel exceptions.",
        ),
        (
            "S2SIbanDispatcher",
            "Sovereign-to-Sovereign IBAN outbound dispatcher.",
            "For allied sovereign corridors, dispatches over the KoreMesh transport "
            "rather than SWIFT. The S2S IBAN dispatcher uses the Kyber-1024 / "
            "Dilithium-5 PQC channel and produces a hybrid-signed evidence record.",
        ),
        (
            "ReconciliationExporter",
            "Daily settlement reconciliation to KoreTreasury and OmniView.",
            "Exports the daily settlement reconciliation — every dispatched instruction "
            "with its finality state, its ACK, its KoreChain anchor — to KoreTreasury "
            "for the position book and to OmniView for the drift-score baseline.",
        ),
    ],
    "escrow": [
        (
            "EscrowArmingGate",
            "Conditional-hold arming with declared release authority.",
            "Accepts the escrow arming instruction with the declared conditions "
            "(time, event, evidence, oracle, arbitration), the declared release "
            "authority (automated, quorum, arbitrator, sovereign), the value to hold, "
            "and the rail target on release. Produces a signed arming envelope.",
        ),
        (
            "ConditionEngine",
            "Multi-source condition evaluator.",
            "Evaluates every declared condition continuously. Time conditions against "
            "the corridor clock; event conditions against the KorePulse stream; "
            "evidence conditions against the KoreChain inclusion stream; oracle "
            "conditions against the declared external feed; arbitration conditions "
            "against the sovereign arbitration panel.",
        ),
        (
            "ReleaseAuthorityGate",
            "Release-path-specific enforcement.",
            "Automated release: on proven satisfaction. Quorum release: on full "
            "declared quorum signature. Arbitrator release: on arbitration-panel "
            "ruling. Sovereign release: on KoreNation constitutional-authority ruling.",
        ),
        (
            "DisputePlaybook",
            "Sovereign arbitration panel integration.",
            "When a condition is contested, opens a dispute case with the sovereign "
            "arbitration panel. The panel reviews the evidence, issues a signed "
            "ruling, and the ruling drives the release decision.",
        ),
        (
            "AtomicReleaser",
            "All-or-nothing release dispatch.",
            "On release decision, dispatches the payment to the rail target "
            "(KoreSettlement, KoreBridge, PayLockX, or KoreVault transfer) in a "
            "single atomic operation. Partial releases are disallowed; if the rail "
            "dispatch fails, the escrow is held and Sentinel is raised.",
        ),
        (
            "ReleaseCodeGenerator",
            "Canonical release codes per release event.",
            "Generates the canonical codes: Certificate Hash (for bond releases), "
            "KESF-{date}-{guid} Settlement Transaction ID, Release ID (timestamp "
            "format), CC-{date}-{uuid} Compliance Certificate Number, PID primary/"
            "secondary, Verification Hash. Embedded in the release evidence pack.",
        ),
        (
            "EvidenceAttestor",
            "Conditional evidence pack producer.",
            "Produces the canonical conditional evidence pack: arming envelope, "
            "condition-satisfaction trail, release decision, release dispatch evidence, "
            "KoreChain double-anchor, release codes. Delivered as the legal record of "
            "the condition's fulfilment.",
        ),
    ],
}
