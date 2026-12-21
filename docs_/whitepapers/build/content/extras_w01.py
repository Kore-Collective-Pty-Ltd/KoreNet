"""
Parallel-10 worker W01 — four Tier A bespoke sovereign module white-papers
beyond the base 26 / batch 1+2 / batch 3 pack.

Each dict below mirrors the shape of the equivalent dict in ``extras.py`` and
``extras_b3.py`` so ``expand.py`` merges base + batch 1/2 + batch 3 + W01 at
runtime under the same collision-safe pipeline.

Modules covered (KN-WP-050 … KN-WP-053):
  - Watchdog          — sovereign liveness / health-attestation watchdog
  - MLG.AnomalyHunt   — sovereign forensic anomaly hunter (IOLTA limbo /
                        silent credit-reject banking anomalies)
  - KoreQuantum       — sovereign quantum-safe crypto envelope
  - AtomicSettlement  — sovereign atomic swap / atomic multi-leg settlement

All content is authored from the production codebase (``Watchdog.Module``,
``MLG.AnomalyHunt.Module``, ``KoreQuantum.Module``, ``QuantumHandshake.Module``,
``AtomicSettlement.Module``) and the sovereign operating doctrine of the
Kore Nation.
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# modules.py MODULES entries
# ---------------------------------------------------------------------------

MODULES_W01: dict[str, dict] = {
    "watchdog": {
        "name": "Watchdog",
        "tagline": "Sovereign liveness, health-attestation and recovery-governor for the Kore Nation module estate",
        "classification": "Core Platform · Liveness & Recovery",
        "reference": "KN-WP-050",
        "pillars": [
            (
                "Sovereign Liveness",
                "Every critical module health-attested continuously",
            ),
            (
                "Evidence-Backed Health",
                "No liveness claim without a signed health envelope",
            ),
            ("Graduated Posture", "HEALTHY / DEGRADED / UNHEALTHY surfaced per module"),
            (
                "Incident Lifecycle",
                "Start → escalate → remediate → close, anchored end-to-end",
            ),
            (
                "Controlled Recovery",
                "Recovery actions quorum-approved before execution",
            ),
            ("KorePulse Fan-Out", "Every transition emitted as a KorePulse signal"),
            ("KoreChain-Anchored", "Every incident and recovery envelope anchored"),
        ],
        "flow": ["Register", "Probe", "Classify", "Escalate", "Recover", "Attest"],
        "integrations": [
            "korepulse",
            "sentinel",
            "omniview",
            "koreid",
            "lick",
            "korechain",
            "koreorchestrator",
            "fabricdata",
            "regulatorygateway",
        ],
        "metrics": [
            (
                "Probe cadence adherence",
                "≥ 99.99%",
                "configured interval honoured per service",
            ),
            (
                "Mean time to detect (MTTD) p95",
                "≤ 30 s",
                "failure onset → UNHEALTHY classification",
            ),
            (
                "Alert delivery p99",
                "≤ 2 s",
                "classification → KorePulse + operator page",
            ),
            (
                "Recovery-action success-rate",
                "≥ 99.5%",
                "first-attempt success on approved action",
            ),
            (
                "False-positive alert rate",
                "≤ 0.1%",
                "alerts that do not map to a real incident",
            ),
        ],
    },
    "mlg-anomalyhunt": {
        "name": "MLG.AnomalyHunt",
        "tagline": "Sovereign forensic anomaly hunter for IOLTA-limbo and silent-credit-reject banking anomalies",
        "classification": "Core Platform · Forensic Detection",
        "reference": "KN-WP-051",
        "pillars": [
            (
                "Scenario-A Detection",
                "IOLTA-limbo / bank-held-block detection across lawyer-trust corridors",
            ),
            (
                "Scenario-B Detection",
                "Silent-credit → reject without beneficiary notification",
            ),
            (
                "Multi-Source Ingest",
                "CSV / PDF statements, SWIFT gpi, Fedwire, ACH / NACHA, KoreNet events",
            ),
            (
                "Correlation by Rail ID",
                "UETR, IMAD / OMAD, ACH trace, SEPA E2E ID, fuzzy-scored joins",
            ),
            (
                "Evidence Pack Discipline",
                "LICK-signed, UV-verified, Omnivision-traced pack per case",
            ),
            (
                "Sovereign Case Lattice",
                "Every detection becomes a governed case with a lifecycle",
            ),
            (
                "Regulator-Ready Export",
                "Case index exportable to CSV / JSON / PDF on demand",
            ),
        ],
        "flow": ["Ingest", "Correlate", "Detect", "Evidence", "Case", "Export"],
        "integrations": [
            "sentinel",
            "koreid",
            "korevault",
            "lick",
            "omniview",
            "regulatorygateway",
            "koreaudit",
            "korechain",
            "korepulse",
        ],
        "metrics": [
            (
                "Detection precision (Scenario A)",
                "≥ 99.5%",
                "flagged IOLTA-limbo cases confirmed on review",
            ),
            (
                "Detection precision (Scenario B)",
                "≥ 99.5%",
                "flagged silent-credit-reject cases confirmed on review",
            ),
            (
                "Evidence pack completeness",
                "100%",
                "every case carries the full pack matrix",
            ),
            (
                "Ingest-to-case latency p95",
                "≤ 15 min",
                "raw file landing → case surfaced",
            ),
            ("Export cycle SLA", "100%", "regulator export delivered within window"),
        ],
    },
    "korequantum": {
        "name": "KoreQuantum",
        "tagline": "Sovereign quantum-safe cryptographic envelope for every high-value Kore Nation settlement",
        "classification": "Core Platform · Quantum-Safe Cryptography",
        "reference": "KN-WP-052",
        "pillars": [
            (
                "Post-Quantum Envelope",
                "ML-KEM-1024 + ML-DSA-87 hybrid with classical fallback",
            ),
            (
                "Quantum-Handshake Channels",
                "Authenticated, forward-secret KoreQuantum channels",
            ),
            (
                "LICK-Quantum Layering",
                "HMAC-SHA256 LICK seals wrapped in PQ signatures",
            ),
            (
                "Valuation-to-Liquidity",
                "Quantum-sealed liquidity tokens minted from sovereign valuations",
            ),
            (
                "UETR-Indexed Channel Register",
                "Every channel bound to a UETR-indexed handshake receipt",
            ),
            (
                "HSM-Anchored Custody",
                "Key material custodied in KoreVault HSM pods only",
            ),
            (
                "Sovereign Migration Window",
                "Continuous, versioned migration to stronger PQ parameters",
            ),
        ],
        "flow": ["Provision", "Handshake", "Seal", "Sign", "Verify", "Rotate"],
        "integrations": [
            "korevault",
            "koreid",
            "lick",
            "koreledger",
            "korechain",
            "sentinel",
            "atomicsettlement",
            "sovereignescrow",
            "koreoracle",
        ],
        "metrics": [
            (
                "Handshake latency p99",
                "≤ 180 ms",
                "initiator → channel-active across sovereign pods",
            ),
            (
                "Seal verification p99",
                "≤ 25 ms",
                "PQ-sealed envelope verification at consumer",
            ),
            ("Key-rotation cadence adherence", "100%", "rotation windows never missed"),
            (
                "Migration-version drift",
                "0",
                "no production pod behind the mandated PQ profile",
            ),
            (
                "Channel-provisioning success-rate",
                "≥ 99.99%",
                "first-pass channel activation",
            ),
        ],
    },
    "atomicsettlement": {
        "name": "AtomicSettlement",
        "tagline": "Sovereign atomic swap and multi-leg atomic settlement primitive of the Kore Nation",
        "classification": "Core Platform · Settlement Primitive",
        "reference": "KN-WP-053",
        "pillars": [
            (
                "All-or-Nothing Finality",
                "Every leg of the settlement crystallises, or none does",
            ),
            (
                "HTLC Discipline",
                "Hash-timelock-contract primitive with 32-byte secret + SHA-256 hash",
            ),
            (
                "Multi-Leg Orchestration",
                "Sovereign multi-leg settlements across rails and chains",
            ),
            (
                "LICK-Sealed Operations",
                "Every initiate / complete / refund is LICK-sealed",
            ),
            (
                "KoreChain Triple-Anchor",
                "KoreChain + BTC + ETH anchors on the settlement envelope",
            ),
            (
                "Deterministic Replay",
                "Swap and settlement lifecycle replayable from evidence",
            ),
            (
                "Fail-Closed on Partial",
                "Partial-leg failure is never silently rolled back",
            ),
        ],
        "flow": ["Initiate", "Lock", "Reveal", "Finalise", "Anchor"],
        "integrations": [
            "korechain",
            "koreledger",
            "koreid",
            "lick",
            "sovereignescrow",
            "paymentfinality",
            "fx",
            "stablecoin",
            "sentinel",
            "korequantum",
        ],
        "metrics": [
            ("Swap initiation p99", "≤ 350 ms", "request accepted → locked on chain"),
            (
                "Reveal-to-finalise p99",
                "≤ 900 ms",
                "secret reveal → all-legs crystallised",
            ),
            (
                "Atomic-coupling integrity",
                "100%",
                "no silently-partial settlements in production",
            ),
            ("Refund-window adherence", "100%", "every timelock refund honoured"),
            (
                "Triple-anchor completion rate",
                "≥ 99.99%",
                "KoreChain + BTC + ETH anchors landed",
            ),
        ],
    },
}


ORDER_W01: list[str] = [
    "watchdog",
    "mlg-anomalyhunt",
    "korequantum",
    "atomicsettlement",
]


# ---------------------------------------------------------------------------
# content/doctrine.py DOCTRINE entries (3-4 paragraph mandate prose)
# ---------------------------------------------------------------------------

DOCTRINE_W01: dict[str, str] = {
    "watchdog": """\
Watchdog is the sovereign liveness and health-attestation
governor of the Kore Nation. It is the single module authorised
to declare whether a Kore Nation surface — KoreNet.API,
Fabric.Data, KoreID, KorePulse, Sentinel, RailSync, KoreLedger,
KoreChain validators, RTGS connectors, clearing cycles, every
.NET module on AKS cluster `akskoreneet` and every Python
service under `korenet_infrastructure` — is healthy, degraded
or unhealthy at any moment. No other module may publish its own
posture as authoritative; the Watchdog envelope is the
constitutional source on liveness.

Operationally, Watchdog runs a continuous probe fleet against
the registered endpoint catalogue. Each registration carries a
`HealthCheckConfig` (interval, timeout, failure threshold,
success threshold, health endpoints, auto-recovery toggle,
allowed recovery actions) and is persisted through Fabric.Data.
Probes evaluate against the configured endpoints and produce a
`ServiceHealth` record; crossing the failure threshold
transitions the service to UNHEALTHY, opens a
`WatchdogAlert`, fires a KorePulse signal, composes an
`WatchdogIncident` envelope, and — if the service's
auto-recovery policy permits — dispatches the ranked
`RecoveryAction` list for approval.

Watchdog is paired with Sentinel (escalation on confirmed
incident), KoreID (operator identity on acknowledge / resolve),
LICK (signing on incident close), KoreChain (anchor of every
incident envelope), KorePulse (alert fan-out), OmniView
(operator dashboards), KoreOrchestrator (workflow-side recovery
choreography), Fabric.Data (registration + incident persistence)
and RegulatoryGateway (material-incident disclosure). It operates
under the Kore Society Sovereign DAO Cooperative's operational-
integrity mandate, with the Sovereign Operator accountable for
probe discipline, recovery safety and incident disclosure.
""",
    "mlg-anomalyhunt": """\
MLG.AnomalyHunt is the sovereign forensic anomaly hunter of the
Kore Nation. It is the single module authorised to declare, on
the Kore Nation's behalf, that a specific cross-rail banking
flow is either (Scenario A) an IOLTA-limbo / bank-held-block
anomaly — where a bank holds funds destined for, or flowing
through, a lawyer trust (IOLTA) account such that settlement or
tender cannot occur — or (Scenario B) a silent credit-then-
reject anomaly — where a bank credits funds (posted, internal,
provisional or suspense) and subsequently rejects or reverses
the credit without notifying the lawyer or beneficiary of
either event.

The module ingests from the full operational banking estate of
the Media Law Group corridor: ABSA Bank (South Africa), First
National Bank (South Africa), Capitec Bank (South Africa), Bank
of America (United States) and Circle One Credit Union (United
States). It accepts CSV and PDF bank-statement exports, SWIFT
gpi confirmation events, Fedwire message payloads, ACH / NACHA
return and addenda files, and native KoreNet events. The
CorrelationEngine joins those sources by UETR (36-char
alphanumeric, no hyphens), IMAD / OMAD, ACH trace, SEPA E2E ID
and fuzzy-scored identity match with an explicit confidence
floor. Two detectors — `IOLTALimboDetector` and
`SilentCreditRejectDetector` — run explicit, auditable rules
over the correlated lattice; every detection produces a
sovereign `MLGCaseEntity` and an evidence pack generated by
`EvidencePackGenerator`, signed by `LICKSigningService`,
verified through `UVVerificationService` and traced through
`OmnivisionTraceService`.

MLG.AnomalyHunt is paired with Sentinel (event publication and
corridor-posture integration via `SentinelEventPublisher`),
KoreID (lawyer / beneficiary identity binding), LICK (pack
signing), KoreVault (pack retention), OmniView (case-index
dashboards), RegulatoryGateway (regulator-ready case export),
KoreAudit (statutory retention), KoreChain (per-case anchor)
and KorePulse (detection signal bus). It operates under the
Kore Society Sovereign DAO Cooperative's fiduciary-integrity
mandate, with the Sovereign Operator accountable for detection
precision, evidence completeness and regulator-export SLA.
""",
    "korequantum": """\
KoreQuantum is the sovereign quantum-safe cryptographic
envelope of the Kore Nation. It is the module that wraps every
high-value settlement, escrow release, clearing-cycle
attestation, ramp posting, oracle publication and sentinel
escalation in a post-quantum seal so that an adversary with a
cryptographically-relevant quantum computer cannot replay,
forge or alter the envelope's claims. KoreQuantum is layered
above — never instead of — the LICK HMAC-SHA256 signing layer:
the sovereign HMAC seal remains authoritative, the PQ seal
wraps it against the quantum-horizon threat model.

The envelope is constructed inside the `KoreQuantum.Module`
services. `QuantumService` provisions authenticated
KoreQuantum channels (`QuantumChannel`) between sovereign pods,
generating per-channel `QuantumKeyPair` material whose private
half lives only inside KoreVault HSM pods. `KoreQuantumService`
is the valuation-to-liquidity signer — it mints signed
liquidity tokens from sovereign valuations using a configured
`POST_SIGNING_KEY` (no default key is ever permitted; a missing
key is a fail-closed production guard). `KoreQuantumUetrSearchService`
exposes the authoritative UETR-indexed surface for any party
asking which PQ envelope covered a specific settlement. The
companion `QuantumHandshake.Module` is used for PQ-authenticated
open-banking and card-network sessions (Barclays Open Banking,
card-network API).

KoreQuantum is paired with KoreVault (HSM-anchored key custody),
KoreID (signer identity), LICK (HMAC layer underneath the PQ
seal), KoreLedger (envelope record), KoreChain (anchor),
AtomicSettlement and SovereignEscrow (settlement-primitive
consumers), KoreOracle (tick signature layering) and Sentinel
(quantum-posture escalation). It operates under the Kore
Society Sovereign DAO Cooperative's quantum-resilience mandate,
with the Sovereign Operator accountable for parameter-profile
migration, key rotation discipline and envelope-verification
integrity.
""",
    "atomicsettlement": """\
AtomicSettlement is the sovereign all-or-nothing settlement
primitive of the Kore Nation. It is the module that guarantees
that a multi-leg settlement — whether a two-chain atomic swap
between KoreChain and Bitcoin or Ethereum, or a multi-leg
sovereign multi-rail settlement across the platform's
nostro / vostro estate — either crystallises in full or does
not crystallise at all. Partial-leg finality is not a
permissible state; the primitive fails closed the moment a
single leg's crystallisation is uncertain, and recomposes only
after remediation.

The primitive is implemented through `AtomicSettlement.Module`
services. `AtomicSettlementService` initiates hash-timelock
atomic swaps by generating a 32-byte secret inside
`RandomNumberGenerator`, hashing it with SHA-256 to produce the
secret hash, locking the counterparty value against that hash
on KoreChain, and driving the HTLC lifecycle — initiate,
complete (secret reveal), refund (timelock expiry). For multi-
leg sovereign settlements the same service composes an
`AtomicSettlementRequest` from a list of `SettlementLeg`
records, binds every leg to a LICK signature, and posts the
settlement envelope to KoreChain; `FinalizeSettlementAsync`
crystallises every leg together against the anchored envelope.
UETR-indexed lookups are exposed through the service's
`GetSwapAsync` / `GetActiveSwapsAsync` surface.

AtomicSettlement is paired with KoreChain (on-chain anchor of
every swap and settlement), KoreLedger (off-chain posting
substrate), KoreID (initiator / participant identity), LICK
(operation sealing), SovereignEscrow (contingent-release
binding), PaymentFinality (crystallisation gate), FX (cross-
currency leg coupling), Stablecoin (digital-leg tokens),
Sentinel (partial-leg escalation) and KoreQuantum (PQ envelope
over every high-value swap). It operates under the Kore Society
Sovereign DAO Cooperative's atomic-settlement mandate, with the
Sovereign Operator accountable for HTLC discipline, multi-leg
integrity and triple-anchor completion.
""",
}


# ---------------------------------------------------------------------------
# content/architecture.py ARCHITECTURE entries (8-14 named components)
# ---------------------------------------------------------------------------

ARCHITECTURE_W01: dict[str, list[tuple[str, str, str]]] = {
    "watchdog": [
        (
            "WatchdogService",
            "Authoritative liveness orchestrator.",
            "Implemented in `Watchdog.Module/Services/WatchdogService.cs`. "
            "Holds the registered catalogue of monitored services, drives "
            "probes against the configured `HealthCheckConfig`, classifies "
            "each probe into HEALTHY / DEGRADED / UNHEALTHY and composes the "
            "`WatchdogStatus` envelope that Sentinel, OmniView and "
            "RegulatoryGateway consume.",
        ),
        (
            "MonitoringService",
            "Probe fleet and metrics aggregator.",
            "Implemented in `Watchdog.Module/MonitoringService.cs`. Runs "
            "the continuous probe fleet against the registered endpoint "
            "catalogue — `https://api.korenet.cloud/health`, "
            "`https://fabric.korenet.cloud/health`, "
            "`https://koreid.korenet.cloud/health`, "
            "`https://korepulse.korenet.cloud/health` and every additional "
            "registered surface — aggregates per-service metrics and "
            "publishes the `MetricsSnapshot` consumed by the dashboard.",
        ),
        (
            "RegistrationRegistry",
            "Service-catalogue custody.",
            "Admits `ServiceRegistration` envelopes, validates the "
            "`HealthCheckConfig` for interval floor, timeout ceiling, "
            "failure / success threshold coherence and recovery-action "
            "authorisation; persists the registration through Fabric.Data "
            "so the catalogue survives restart and rolling deployment.",
        ),
        (
            "HealthCheckConductor",
            "Per-service probe scheduler.",
            "Schedules the probe cadence per service against the "
            "`IntervalSeconds` configured in the `HealthCheckConfig`; "
            "enforces `TimeoutSeconds` via `HttpClient` cancellation "
            "tokens; tracks `ConsecutiveFailures` for failure-threshold "
            "crossing; respects the `SuccessThreshold` before a service is "
            "re-classified HEALTHY.",
        ),
        (
            "ClassificationEngine",
            "Graduated posture classifier.",
            "Reduces the stream of `ServiceHealth` records to a posture "
            "(HEALTHY, DEGRADED, UNHEALTHY) using the service's "
            "classification policy — consecutive-failure floor, response-"
            "time envelope, error-rate ceiling, dependency-posture "
            "propagation — and emits a KorePulse signal on every "
            "transition.",
        ),
        (
            "AlertEngine",
            "WatchdogAlert composer and router.",
            "Opens a `WatchdogAlert` on crossing into DEGRADED or "
            "UNHEALTHY, carrying severity, title, description, creation "
            "timestamp and initial acknowledgement state; routes to "
            "KorePulse for fan-out and to the QU.E.S.T. operator console "
            "for paging.",
        ),
        (
            "IncidentLifecycleEngine",
            "WatchdogIncident state machine.",
            "Composes and closes `WatchdogIncident` envelopes — "
            "IncidentId, ServiceId, Type, StartedAt, ResolvedAt, Duration, "
            "Resolution, chronologically-ordered IncidentEvent list. "
            "Anchored on KoreChain on creation and on close so the "
            "incident record is immutable from end to end.",
        ),
        (
            "RecoveryActionEngine",
            "Controlled-recovery dispatcher.",
            "Enumerates `RecoveryAction` entries for a service — restart, "
            "failover, scale-out, circuit-break, traffic-shed, cache-"
            "warm — gated on the registration's `EnableAutoRecovery` flag "
            "and the operator-or-quorum approval required by sovereign "
            "policy; dispatches only the approved action against the "
            "target.",
        ),
        (
            "WatchdogUetrSearchService",
            "UETR-indexed incident lookup.",
            "Implemented in `Watchdog.Module/Services/"
            "WatchdogUetrSearchService.cs`. Exposes the authoritative "
            "UETR-indexed surface so OmniView and RegulatoryGateway can "
            "trace a specific incident back to the UETR it disrupted, "
            "even across aged incidents retained under the statutory "
            "retention class.",
        ),
        (
            "EvidenceRetainer",
            "Incident-envelope retention.",
            "Retains the per-incident evidence matrix — probe tape, "
            "metrics snapshot, recovery-action receipts, acknowledgement "
            "records — under the sovereign retention class, indexed by "
            "IncidentId and UETR, anchored on KoreChain at incident close.",
        ),
        (
            "MetricsPublisher",
            "Prometheus / KorePulse fan-out.",
            "Publishes `WatchdogMetrics` — TotalHealthChecks, "
            "SuccessfulChecks, FailedChecks, AverageResponseTimeMs, "
            "TotalIncidents, TotalDowntime, per-service availability / "
            "failure counts — to Prometheus via scrape endpoint and to "
            "KorePulse as rolled-up posture signals.",
        ),
        (
            "SentinelIntegrator",
            "Corridor-posture bridge to Sentinel.",
            "On incident escalation, binds the incident envelope to the "
            "affected corridor(s) in Sentinel so corridor posture — OPEN, "
            "DEGRADED, FROZEN, QUARANTINED — can be re-evaluated against "
            "the live liveness signal without Watchdog having to speak "
            "corridor-state directly.",
        ),
    ],
    "mlg-anomalyhunt": [
        (
            "DetectionOrchestrator",
            "Authoritative detection conductor.",
            "Implemented in `MLG.AnomalyHunt.Module/Services/"
            "DetectionOrchestrator.cs`. Accepts a `DetectionRequest` "
            "(window start / end, optional bank-code filter), runs both "
            "detectors in sequence against the correlated transaction "
            "estate, opens a `MLGDetectionRunEntity`, composes a "
            "`MLGCaseEntity` per anomaly, and returns a "
            "`DetectionRunResult` with the case roster.",
        ),
        (
            "IOLTALimboDetector",
            "Scenario A rule set.",
            "Implemented in `MLG.AnomalyHunt.Module/Detectors/"
            "IOLTALimboDetector.cs`. Detects bank-held funds in limbo on "
            "their path to or through an IOLTA lawyer-trust account where "
            "settlement or tender could not occur; emits a "
            "`DetectionResult` per flagged `MLGTransactionEntity`.",
        ),
        (
            "SilentCreditRejectDetector",
            "Scenario B rule set.",
            "Implemented in `MLG.AnomalyHunt.Module/Detectors/"
            "SilentCreditRejectDetector.cs`. Detects posted, internal, "
            "provisional or suspense credits that were rejected or "
            "reversed without a notification envelope to the lawyer or "
            "beneficiary; emits a `DetectionResult` with the credit-"
            "reject chain.",
        ),
        (
            "IngestionFleet",
            "Multi-format source ingest.",
            "Ingests bank-statement CSV / PDF exports, SWIFT gpi "
            "confirmation events, Fedwire message payloads, ACH / NACHA "
            "return and addenda files, and KoreNet native events. "
            "Normalises each source into the sovereign "
            "`MLGTransactionEntity` schema and persists through "
            "`MLGAnomalyHuntDbContext`.",
        ),
        (
            "CorrelationEngine",
            "Rail-ID correlation surface.",
            "Implemented in `MLG.AnomalyHunt.Module/Services/"
            "CorrelationEngine.cs`. Correlates transactions by UETR, "
            "IMAD / OMAD, ACH trace, SEPA E2E ID and a fuzzy identity "
            "match with an explicit confidence-floor; publishes the "
            "correlated lattice to the detectors.",
        ),
        (
            "EvidencePackGenerator",
            "Bank-grade evidence composer.",
            "Composes the per-case evidence pack — raw source excerpts, "
            "correlated rail-ID chain, detector input / output, UV trace "
            "hash, Omnivision trace hash, LICK signature, KoreID signer "
            "binding — and writes the pack to KoreVault under the case "
            "retention class.",
        ),
        (
            "LICKSigningService",
            "Sovereign LICK seal on every pack.",
            "Implemented in `MLG.AnomalyHunt.Module/Services/"
            "LICKSigningService.cs`. Signs the evidence pack with the "
            "module's configured LICK HMAC-SHA256 key sourced through "
            "Azure Key Vault (`koreconfigsa` → `KORE-LICK-HMAC-KEY`); a "
            "missing key is a fail-closed production guard.",
        ),
        (
            "UVVerificationService",
            "Omnivision UV-layer verifier.",
            "Implemented in `MLG.AnomalyHunt.Module/Services/"
            "UVVerificationService.cs`. Verifies the UV (Omnivision) "
            "signature chain across the correlated transactions so the "
            "evidence pack carries a machine-verifiable provenance stamp "
            "beyond the LICK seal.",
        ),
        (
            "OmnivisionTraceService",
            "Cross-rail narrative composer.",
            "Implemented in `MLG.AnomalyHunt.Module/Services/"
            "OmnivisionTraceService.cs`. Builds the human-readable "
            "cross-rail narrative — source → bank → rail → counterparty "
            "— around a case's rail-ID chain; rendered into the "
            "dashboard and exported into the regulator-ready pack.",
        ),
        (
            "SentinelEventPublisher",
            "Sentinel incident bridge.",
            "Implemented in `MLG.AnomalyHunt.Module/Services/"
            "SentinelEventPublisher.cs`. Publishes a Sentinel event "
            "for every confirmed case, carrying the case id, the "
            "scenario class, the affected bank code and corridor, and "
            "the LICK-sealed pack handle for Sentinel escalation.",
        ),
        (
            "CaseLifecycleEngine",
            "Case state machine.",
            "Walks the case through OPEN → REVIEW → CONFIRMED → "
            "DISCLOSED → CLOSED, binding every transition to a KoreID "
            "signer and a LICK signature; a transition without both is "
            "refused by the engine.",
        ),
        (
            "CaseIndexExporter",
            "Regulator-ready export surface.",
            "Exports the full case roster over a window as CSV, JSON "
            "or PDF — `CaseIndexEntry` carries the case id, scenario "
            "class, bank code, UETR, pack hash, LICK signature, "
            "KoreChain anchor — and delivers through RegulatoryGateway.",
        ),
    ],
    "korequantum": [
        (
            "QuantumService",
            "Sovereign channel and key-pair provisioner.",
            "Implemented in `KoreQuantum.Module/Services/QuantumService.cs`. "
            "Provisions `QuantumChannel` instances between sovereign "
            "pods, generates `QuantumKeyPair` material using "
            "`RandomNumberGenerator.Fill` for cryptographically-secure "
            "randomness, and drives the `QuantumHandshakeRequest` → "
            "`QuantumHandshakeResult` lifecycle that activates a channel "
            "for downstream sealing.",
        ),
        (
            "KoreQuantumService",
            "Valuation-to-liquidity signer.",
            "Implemented in `KoreQuantum.Module/Services/"
            "KoreQuantumService.cs`. Signs `ConvertValuationToLiquidityAsync` "
            "requests with an HMAC-SHA256 seal keyed on "
            "`POST_SIGNING_KEY` (Azure Key Vault sourced; a missing key "
            "throws `InvalidOperationException` so a default key is "
            "never used in production) and mints a signed liquidity "
            "token carrying the `KORE-YYYYMMDD-<12-char>` form.",
        ),
        (
            "KoreQuantumUetrSearchService",
            "UETR-indexed envelope lookup.",
            "Implemented in `KoreQuantum.Module/Services/"
            "KoreQuantumUetrSearchService.cs`. Exposes the authoritative "
            "UETR-indexed search surface for any party asking which "
            "quantum envelope covers a specific settlement, escrow "
            "release, ramp posting or oracle publication.",
        ),
        (
            "HandshakeOrchestrator",
            "Sovereign PQ handshake choreographer.",
            "Drives the handshake protocol (`hs-<32-char-hex>` handshake "
            "id, `ch-<32-char-hex>` channel id, `qk-<32-char-hex>` key "
            "id), chooses the negotiated protocol from the sovereign PQ "
            "profile (ML-KEM-1024 KEM + ML-DSA-87 signature + hybrid X25519 "
            "fallback) and seals the resulting channel into the per-pod "
            "channel register.",
        ),
        (
            "PQEnvelopeComposer",
            "Post-quantum envelope builder.",
            "Wraps any upstream LICK-sealed payload in a PQ signature "
            "using the active `QuantumKeyPair` on the channel; emits the "
            "envelope as canonical JSON with `envelope_version`, "
            "`lick_seal`, `pq_seal`, `signer_key_id`, `channel_id`, "
            "`anchor_block` and `uetr`.",
        ),
        (
            "HsmKeyCustodian",
            "KoreVault HSM-anchored custody.",
            "Ensures every `QuantumKeyPair` persists only as an HSM-"
            "referenced handle (`HSM:<key-id>`) inside KoreVault; a raw "
            "private-key export is refused by the custodian under any "
            "operator identity short of a sovereign-quorum override.",
        ),
        (
            "MigrationGovernor",
            "PQ parameter-profile migration governor.",
            "Maintains the active sovereign PQ profile (algorithm set, "
            "parameter floor, signature size ceiling, handshake timeout) "
            "and runs the rolling-migration workflow so no production "
            "pod falls behind the mandated profile; every profile change "
            "is quorum-signed and anchored on KoreChain.",
        ),
        (
            "BarclaysOpenBankingService",
            "PQ-authenticated open-banking channel.",
            "Implemented in `QuantumHandshake.Module/Services/"
            "BarclaysOpenBankingService.cs`. Uses a KoreQuantum-provisioned "
            "channel to authenticate the sovereign open-banking session "
            "with Barclays, wrapping the existing OAuth2 / mutual-TLS "
            "layer in a PQ-signed envelope for every request.",
        ),
        (
            "CardNetworkApiService",
            "PQ-authenticated card-network channel.",
            "Implemented in `QuantumHandshake.Module/Services/"
            "CardNetworkApiService.cs`. Provides the same PQ-authenticated "
            "surface for card-network API calls (Visa / Mastercard / "
            "AMEX / card-scheme scheme operator) so card-network sessions "
            "carry the same quantum-envelope integrity as internal Kore "
            "Nation channels.",
        ),
        (
            "RotationScheduler",
            "Key-rotation cadence governor.",
            "Drives the per-channel rotation window — short-lived "
            "channels rotate keys every 15 min, long-lived pod channels "
            "every 4 h, custodial channels every 24 h — with a "
            "mandatory rotation on any Sentinel quantum-posture "
            "incident.",
        ),
        (
            "EnvelopeVerifier",
            "Consumer-side verification surface.",
            "Verifies a PQ envelope against the published channel "
            "public key, the active LICK key, the expected signer-key-id "
            "and the anchored channel register; a verification miss "
            "fires a KorePulse `quantum.envelope.miss` signal and holds "
            "the consuming transaction fail-closed.",
        ),
        (
            "SentinelIntegrator",
            "Quantum-posture bridge.",
            "Publishes quantum-posture signals — degraded RNG entropy, "
            "migration-drift, rotation-miss, envelope-verify-miss — to "
            "Sentinel so corridor posture can be updated live.",
        ),
    ],
    "atomicsettlement": [
        (
            "AtomicSettlementService",
            "Authoritative atomic-settlement orchestrator.",
            "Implemented in `AtomicSettlement.Module/Services/"
            "AtomicSettlementService.cs`. Owns the atomic-swap and "
            "multi-leg atomic-settlement lifecycles; composes the "
            "`AtomicSwapRequest` → `SettlementResult` surface, enforces "
            "LICK authorisation headers on every outbound call to "
            "KoreChain, and persists the swap / settlement record "
            "through Fabric.Data.",
        ),
        (
            "SecretComposer",
            "32-byte secret generator.",
            "Generates the per-swap 32-byte secret using "
            "`RandomNumberGenerator.Create()` into a stack-allocated "
            "byte array, hex-encodes the secret, computes the SHA-256 "
            "hash and publishes `secret_hash` as the counterparty-"
            "visible locking primitive while the raw secret is held "
            "under KoreVault custody.",
        ),
        (
            "HtlcLockEngine",
            "HTLC lock dispatcher.",
            "Posts the initiate envelope to `POST "
            "{korechain}/atomicswap/initiate` with the swap id, "
            "source / destination chain, initiator / participant "
            "address, amounts, currencies, `secret_hash`, `timelock_hours` "
            "and `lick_signature`; receives the counterparty-observable "
            "lock transaction hash.",
        ),
        (
            "HtlcRevealEngine",
            "Secret-reveal completer.",
            "Implements `CompleteAtomicSwapAsync`: the participant "
            "reveals the pre-image by posting the secret plus a fresh "
            "`lick_signature`; the engine relays the reveal to "
            "KoreChain, observes the counterparty claim on the "
            "destination chain, and composes the `SettlementResult` "
            "with the crystallisation transaction hash.",
        ),
        (
            "HtlcRefundEngine",
            "Timelock-refund executor.",
            "Implements `RefundAtomicSwapAsync`: on timelock expiry "
            "without a secret reveal, the initiator posts a refund "
            "envelope, the engine unwinds the lock on the source chain "
            "and the SettlementResult records the refund crystallisation "
            "hash.",
        ),
        (
            "MultiLegComposer",
            "Sovereign multi-leg envelope builder.",
            "Implements `InitiateAtomicSettlementAsync`: composes the "
            "atomic multi-leg envelope from the list of `SettlementLeg` "
            "records (from-address, to-address, amount, currency, "
            "chain), binds every leg to the same `lick_signature` and "
            "posts the envelope to KoreChain under one finality anchor.",
        ),
        (
            "MultiLegFinaliser",
            "All-or-nothing crystalliser.",
            "Implements `FinalizeSettlementAsync`: drives the per-leg "
            "crystallisation watcher; if every leg clears against the "
            "anchored envelope, the settlement is crystallised; if any "
            "leg fails to crystallise before the envelope deadline, "
            "the entire settlement is reversed against the envelope "
            "anchor.",
        ),
        (
            "LickAuthInjector",
            "Sovereign LICK authorisation bootstrap.",
            "Implements `AddLickAuthHeaders`: reads the module's LICK "
            "HMAC key through Azure Key Vault, derives the per-request "
            "LICK signature over the canonical method + path + payload "
            "hash + nonce, and injects it as the `X-LICK-Signature` "
            "header on every outbound KoreChain and Fabric.Data call.",
        ),
        (
            "TripleAnchorDispatcher",
            "KoreChain + BTC + ETH anchor fan-out.",
            "Publishes the settlement envelope hash to KoreChain, "
            "Bitcoin (via the KoreChain relay) and Ethereum (via the "
            "KoreChain relay) so the envelope carries the sovereign "
            "triple anchor mandated for high-value atomic operations.",
        ),
        (
            "SwapQueryService",
            "Lifecycle read surface.",
            "Implements `GetSwapAsync` / `GetActiveSwapsAsync`: "
            "returns the `SwapInfo` record — swap id, chains, "
            "addresses, amounts, secret hash, status, created / "
            "expires timestamps — and the active-swap roster for "
            "operator and counterparty review.",
        ),
        (
            "AuditTrailBinder",
            "IAuditTrail integration.",
            "Emits an `AtomicSwap.Initiated` / `Completed` / "
            "`Refunded` / `Settled` audit event on every lifecycle "
            "transition through `IAuditTrail.LogAsync`, carrying the "
            "swap id, chains, `secret_hash`, transaction hash and the "
            "LICK-signed payload.",
        ),
        (
            "EscrowCoupler",
            "SovereignEscrow binding.",
            "On contingent-release settlements, binds the atomic "
            "envelope to a SovereignEscrow quorum-release envelope so "
            "the atomic crystallisation and the escrow release "
            "crystallise together or neither does; partial states are "
            "refused by the coupler.",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/security.py SECURITY entries (STRIDE + crypto + regulatory)
# ---------------------------------------------------------------------------

SECURITY_W01: dict[str, dict] = {
    "watchdog": {
        "threats": [
            (
                "Spoofing",
                "Fabricated probe result masking an unhealthy service",
                "Probes are mutual-TLS pinned to the registered endpoint certificate fingerprint and the response payload is HMAC-SHA256-sealed by the target under a shared LICK key; a missing or mismatched seal classifies the service UNHEALTHY immediately.",
            ),
            (
                "Tampering",
                "Altered incident record post-close",
                "Every `WatchdogIncident` is hash-chained on creation and anchored on KoreChain at open and at close; any alteration breaks the hash chain and fails attestation on read.",
            ),
            (
                "Repudiation",
                "Operator denies acknowledging an alert",
                "`AcknowledgeAlertAsync` and `ResolveAlertAsync` require a KoreID signature on the operator identity; the acknowledgement envelope is LICK-sealed and KoreChain-anchored so repudiation is refused by the record.",
            ),
            (
                "Information Disclosure",
                "Leak of per-service metrics or incident narrative to an un-entitled consumer",
                "WatchdogMetrics and WatchdogIncident reads are gated by KoreID entitlement to the service scope; unscoped reads are refused at the edge.",
            ),
            (
                "Denial of Service",
                "Probe-storm saturating the Watchdog fleet",
                "Probe fleet is bulkheaded per service and KEDA-scaled against probe-depth; overflow is persisted and replayed post-surge without dropping classification cadence.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised recovery-action execution",
                "`ExecuteRecoveryActionAsync` requires a quorum-signed approval envelope for CRITICAL-priority services; auto-recovery is refused for services whose registration does not explicitly enable it.",
            ),
        ],
        "crypto": [
            "Mutual-TLS 1.3 on every probe endpoint with per-service certificate pinning",
            "HMAC-SHA256 LICK seals on probe-response payloads and recovery-action envelopes",
            "SHA-256 hash-chain across every `WatchdogIncident` event",
            "BLS threshold signatures on quorum-approved recovery dispatches",
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 17", "Operational risk and resilience"),
            ("ISO 27001 Annex A.12 / A.17", "Operations security and continuity"),
            ("ISO 22301", "Business continuity management"),
            ("SOC 2 Type II", "Availability and monitoring controls"),
            ("NIST SP 800-61", "Computer security incident handling"),
        ],
    },
    "mlg-anomalyhunt": {
        "threats": [
            (
                "Spoofing",
                "Fabricated bank-statement ingest masquerading as a genuine source",
                "Ingest endpoints accept only files signed by the source bank's operational certificate; unsigned or mismatched files are refused and logged as Sentinel events.",
            ),
            (
                "Tampering",
                "Altered correlation tape between ingest and detection",
                "The correlation tape is hash-chained; any alteration breaks the chain and `DetectionOrchestrator` fails the run closed with a `CORRELATION_TAPE_INTEGRITY` incident.",
            ),
            (
                "Repudiation",
                "Bank denies a notification-absence claim underlying a Scenario B case",
                "Every notification-absence claim is evidenced by the full notification-channel correlation (email, SFTP drop, SWIFT MT199, pacs.002 audit trail) persisted in the case pack and LICK-sealed.",
            ),
            (
                "Information Disclosure",
                "Cross-tenant bleed of a lawyer-trust account's limbo status",
                "Case reads are KoreID-entitled and scope-bound to the lawyer / beneficiary; unscoped reads are refused at the API surface and logged.",
            ),
            (
                "Denial of Service",
                "Malformed ACH addenda flood saturating the ingest fleet",
                "Ingest fleet is KEDA-scaled on ingest-depth and each source is bulkheaded; malformed files are quarantined and replayed after validation without blocking the healthy feeds.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised case-confirmation bypass",
                "Case-state transition CONFIRMED requires a KoreID signature on a reviewer with the `mlg.case.confirm` entitlement and a LICK seal on the transition envelope.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK seals on every evidence pack",
            "SHA-256 hash-chain across the correlation tape and the case lifecycle",
            "Mutual-TLS 1.3 on every ingest endpoint with source-certificate pinning",
            "BLS threshold signatures on regulator-export envelopes",
        ],
        "regulatory": [
            (
                "FATF Recommendations 10 / 11 / 16",
                "Customer due diligence, record-keeping and wire-transfer transparency",
            ),
            (
                "US ABA Model Rule 1.15",
                "Safekeeping of client property in IOLTA / trust accounts",
            ),
            ("SARB Directive NPS 1 / 2", "Domestic and cross-border payment integrity"),
            (
                "POPIA / GDPR Article 5",
                "Lawfulness, fairness and minimisation of processing",
            ),
            ("SOC 2 Type II", "Forensic-evidence integrity and availability"),
            ("ISO 27001 Annex A.12 / A.18", "Operations security and compliance"),
        ],
    },
    "korequantum": {
        "threats": [
            (
                "Spoofing",
                "Adversary impersonating a sovereign pod on a KoreQuantum channel",
                "Channel initiation requires mutual PQ signatures (ML-DSA-87) plus mutual-TLS 1.3; an unsigned or mismatched handshake is refused before any sealing key is exchanged.",
            ),
            (
                "Tampering",
                "Altered PQ envelope between signer and consumer",
                "Every envelope carries a PQ signature, a LICK HMAC-SHA256 seal and a KoreChain anchor hash; any alteration fails at `EnvelopeVerifier` and holds the consuming transaction fail-closed.",
            ),
            (
                "Repudiation",
                "Signer denies a sealed envelope post-finality",
                "Every seal is bound to a KoreID-anchored signer certificate and the envelope is KoreChain-anchored on emit; repudiation is refused by the envelope-record.",
            ),
            (
                "Information Disclosure",
                "Leak of a `QuantumKeyPair` private half outside the HSM",
                "Private-key material lives only as an HSM reference (`HSM:<key-id>`); raw exports are refused by `HsmKeyCustodian` under any operator identity short of a sovereign-quorum override.",
            ),
            (
                "Denial of Service",
                "Handshake flood saturating the channel-provisioning fleet",
                "Handshake fleet is bulkheaded per pod-pair, KEDA-scaled on handshake-depth and rate-limited per initiator; overflow is queued and replayed without channel-provisioning loss.",
            ),
            (
                "Elevation of Privilege",
                "Consumer downgrade to a weaker PQ profile",
                "`EnvelopeVerifier` refuses any envelope whose `envelope_version` is below the active sovereign profile; downgrade attempts fire a KorePulse `quantum.profile.downgrade` signal.",
            ),
        ],
        "crypto": [
            "ML-KEM-1024 key encapsulation for post-quantum key establishment",
            "ML-DSA-87 signatures on every PQ envelope and handshake",
            "HMAC-SHA256 LICK seals layered underneath the PQ signature on every envelope",
            "Hybrid X25519 + ML-KEM fallback during the migration window",
            "AES-256-GCM symmetric sealing on the in-channel payload",
        ],
        "regulatory": [
            (
                "NIST FIPS 203",
                "Module-Lattice-based Key-Encapsulation Mechanism (ML-KEM)",
            ),
            (
                "NIST FIPS 204",
                "Module-Lattice-based Digital Signature Algorithm (ML-DSA)",
            ),
            ("NIST SP 800-208", "Stateful hash-based signatures"),
            (
                "CNSA Suite 2.0",
                "US Commercial National Security Algorithm suite post-quantum parameters",
            ),
            ("ISO 27001 Annex A.10 / A.14", "Cryptography and secure development"),
            ("SOC 2 Type II", "Cryptographic-control integrity"),
        ],
    },
    "atomicsettlement": {
        "threats": [
            (
                "Spoofing",
                "Counterparty impersonation on swap initiation",
                "Every `AtomicSwapRequest` is bound to a KoreID-authenticated initiator and a published participant address; mutual-TLS 1.3 plus LICK seal on the initiate envelope rejects spoofed requests at the KoreChain edge.",
            ),
            (
                "Tampering",
                "Altered secret hash between initiate and complete",
                "The `secret_hash` is SHA-256 over a 32-byte `RandomNumberGenerator`-generated secret; any alteration fails the KoreChain lock-record verification and the reveal is refused.",
            ),
            (
                "Repudiation",
                "Participant denies having revealed the secret",
                "Reveal is posted with a fresh `lick_signature` over the swap id plus secret, persisted on KoreChain and mirrored on BTC / ETH; repudiation is refused by the on-chain record.",
            ),
            (
                "Information Disclosure",
                "Leak of pre-reveal secret material",
                "The raw secret lives only in KoreVault custody until the participant reveal window opens; pre-reveal reads are refused by the vault at the policy gate.",
            ),
            (
                "Denial of Service",
                "Timelock-forcing attack by flooding the reveal surface",
                "Reveal surface is KEDA-scaled, rate-limited per swap, and the `HtlcRefundEngine` is pre-scheduled against the timelock so genuine refunds crystallise on expiry regardless of reveal-flood.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised multi-leg initiation",
                "`InitiateAtomicSettlementAsync` requires a quorum-signed LICK envelope on the list of `SettlementLeg` records; an unsigned or under-quorum envelope is refused before the KoreChain post.",
            ),
        ],
        "crypto": [
            "SHA-256 hash-timelock primitive on every atomic swap",
            "HMAC-SHA256 LICK seals on initiate / complete / refund / settle envelopes",
            "Mutual-TLS 1.3 on every KoreChain and Fabric.Data outbound call",
            "BLS threshold signatures on multi-leg settlement envelopes",
            "Ed25519 / ECDSA counterparty-address signatures per source / destination chain",
        ],
        "regulatory": [
            (
                "CPMI-IOSCO PFMI Principle 8 / 9",
                "Settlement finality and money settlements",
            ),
            ("CPMI-IOSCO PFMI Principle 10", "Physical settlement integrity"),
            (
                "BIS Annex D — Cross-border payment interoperability",
                "Atomic cross-border settlement principles",
            ),
            ("FATF Recommendation 16", "Wire-transfer transparency"),
            ("ISO 27001 Annex A.12 / A.13", "Operations and communications security"),
            ("SOC 2 Type II", "Settlement-surface integrity"),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/operations.py OPERATIONS entries (SLO + runbook + observability + evidence)
# ---------------------------------------------------------------------------

OPERATIONS_W01: dict[str, dict] = {
    "watchdog": {
        "slo": [
            (
                "Probe cadence adherence",
                "≥ 99.99%",
                "configured interval honoured per service",
            ),
            ("Mean time to detect p95", "≤ 30 s", "failure onset → UNHEALTHY"),
            (
                "Alert delivery p99",
                "≤ 2 s",
                "classification → KorePulse + operator page",
            ),
            (
                "Recovery-action success",
                "≥ 99.5%",
                "first-attempt success on approved action",
            ),
            (
                "False-positive alert rate",
                "≤ 0.1%",
                "alerts not mapped to a real incident",
            ),
        ],
        "runbooks": [
            (
                "Probe saturation",
                "Probe fleet queue-depth crosses the warning threshold; KEDA scales the fleet; if saturation persists, the affected service cohort is bulkhead-isolated and probe-cadence is preserved on the critical subset until capacity is restored.",
            ),
            (
                "False-positive surge",
                "False-positive rate crosses 0.1% on a service; `ClassificationEngine` tuning ticket opens; probe envelope and classification policy are reviewed; registration is re-issued under governance sign-off before the service re-enters auto-recovery.",
            ),
            (
                "Recovery-action failure",
                "`ExecuteRecoveryActionAsync` returns a non-success receipt; incident escalates through Sentinel; secondary action from the ranked list is attempted under quorum approval; incident is held OPEN until a successful remediation is recorded.",
            ),
            (
                "Incident-anchor backlog",
                "KoreChain anchor fan-out falls behind the sovereign anchor window; anchor-dispatch fleet is scaled; backlog drains; incident records are re-verified against the anchor on completion.",
            ),
        ],
        "observability": [
            "KorePulse signals: `watchdog.service.registered`, `watchdog.probe.failed`, `watchdog.service.degraded`, `watchdog.service.unhealthy`, `watchdog.alert.opened`, `watchdog.incident.opened`, `watchdog.incident.closed`, `watchdog.recovery.executed`.",
            "Metrics: `probe_latency_ms`, `probe_failure_rate`, `classification_transition_count`, `alert_delivery_latency_ms`, `recovery_success_rate`, `service_availability_pct`.",
            "Traces: register → probe → classify → alert → incident → recover → attest → anchor.",
            "Dashboards: Service Health Grid, Probe Latency Heatmap, Incident Lifecycle, Recovery Success, Corridor-Posture Impact.",
            "Per-service id + incident id + UETR in structured logs across every transition.",
        ],
        "evidence": [
            ("Per-incident event tape", "Hash-chained IncidentEvent record"),
            ("Per-incident alert envelope", "LICK-sealed WatchdogAlert capture"),
            ("Per-incident recovery-action receipt", "Quorum-signed action envelope"),
            ("Per-incident KoreChain anchor", "Anchored open + close attestation"),
        ],
    },
    "mlg-anomalyhunt": {
        "slo": [
            (
                "Detection precision (Scenario A)",
                "≥ 99.5%",
                "flagged cases confirmed on review",
            ),
            (
                "Detection precision (Scenario B)",
                "≥ 99.5%",
                "flagged cases confirmed on review",
            ),
            (
                "Evidence pack completeness",
                "100%",
                "every case carries the full pack matrix",
            ),
            (
                "Ingest-to-case latency p95",
                "≤ 15 min",
                "raw file landing → case surfaced",
            ),
            ("Export SLA", "100%", "regulator export delivered within window"),
        ],
        "runbooks": [
            (
                "Ingest schema drift",
                "A bank's CSV or PDF schema changes on the next daily export; ingest fleet raises `schema_drift`; the bank-specific parser is re-released under a new version through the module's migration path; missed files are replayed from durable source storage without loss of detection-window coverage.",
            ),
            (
                "Correlation-confidence starvation",
                "Fuzzy-match confidence falls below the floor on a corridor; `CorrelationEngine` holds open-for-review; governance decision either tightens the rail-ID set, adjusts the match window, or opens a case-roster reconciliation with the source bank.",
            ),
            (
                "Evidence-pack generator failure",
                "`EvidencePackGenerator` returns incomplete-pack; detection run marks the case PENDING_PACK; regenerate attempt fires on the next run; case is refused for disclosure until pack completeness is restored.",
            ),
            (
                "Regulator-export cycle miss",
                "Export window lapses without delivery; Sentinel page opens; manual export composed under governance approval; disclosure is posted through RegulatoryGateway with a delay-notification envelope.",
            ),
        ],
        "observability": [
            "KorePulse signals: `mlg.ingest.admitted`, `mlg.correlation.linked`, `mlg.detect.scenario-a`, `mlg.detect.scenario-b`, `mlg.case.opened`, `mlg.case.confirmed`, `mlg.case.exported`, `mlg.pack.signed`.",
            "Metrics: `ingest_latency_ms`, `correlation_confidence_score`, `detection_precision_pct`, `pack_generation_latency_ms`, `export_sla_adherence_pct`.",
            "Traces: ingest → correlate → detect → pack → sign → case → export.",
            "Dashboards: Case Index, Detection Precision, Evidence-Pack Health, Corridor Coverage, Export SLA.",
            "Per-case id + scenario + bank code + UETR in structured logs across every transition.",
        ],
        "evidence": [
            ("Per-case evidence pack", "LICK-sealed, UV-verified, Omnivision-traced"),
            (
                "Per-case rail-ID correlation chain",
                "Hash-chained across UETR / IMAD / OMAD / ACH trace",
            ),
            ("Per-case KoreChain anchor", "Anchored case-envelope"),
            (
                "Per-export regulator receipt",
                "Receipt of delivery via RegulatoryGateway",
            ),
        ],
    },
    "korequantum": {
        "slo": [
            ("Handshake latency p99", "≤ 180 ms", "initiator → channel-active"),
            ("Seal verification p99", "≤ 25 ms", "PQ-sealed envelope at the consumer"),
            ("Rotation cadence adherence", "100%", "rotation windows never missed"),
            (
                "Migration-version drift",
                "0",
                "no production pod behind the mandated profile",
            ),
            ("Channel-provisioning success-rate", "≥ 99.99%", "first-pass activation"),
        ],
        "runbooks": [
            (
                "RNG entropy starvation",
                "`RandomNumberGenerator.Fill` reports entropy below the sovereign floor on a pod; pod is drained from the channel fleet; HSM entropy-pool is refreshed; pod re-joins only after a KoreVault-signed entropy attestation.",
            ),
            (
                "Migration-drift",
                "A pod is detected running below the active PQ profile; `MigrationGovernor` opens a rolling-migration ticket; the pod is taken out of the active channel register until the profile is re-attested; production traffic continues through the migrated majority.",
            ),
            (
                "Rotation-miss",
                "A channel misses its rotation window; `RotationScheduler` forces an emergency rotation under quorum approval; a `quantum.rotation.miss` KorePulse signal is fired; Sentinel updates corridor posture.",
            ),
            (
                "Envelope-verify miss",
                "`EnvelopeVerifier` fails on a production envelope; the consuming transaction is held fail-closed; Sentinel incident opens; the signer's channel and key-id are rotated; verification resumes only on the new envelope version.",
            ),
        ],
        "observability": [
            "KorePulse signals: `quantum.channel.activated`, `quantum.channel.retired`, `quantum.envelope.signed`, `quantum.envelope.verified`, `quantum.envelope.miss`, `quantum.key.rotated`, `quantum.profile.updated`, `quantum.profile.downgrade`.",
            "Metrics: `handshake_latency_ms`, `seal_verify_latency_ms`, `rotation_adherence_pct`, `migration_drift_count`, `channel_provisioning_success_pct`, `envelope_miss_count`.",
            "Traces: provision → handshake → seal → sign → verify → rotate → anchor.",
            "Dashboards: Quantum Channel Health, Envelope Verification, Rotation Cadence, Migration Drift, HSM Custody.",
            "Per-channel id + handshake id + key id + UETR in structured logs on every transition.",
        ],
        "evidence": [
            ("Per-channel handshake receipt", "ML-DSA-signed activation envelope"),
            ("Per-envelope PQ + LICK seal pair", "Dual-seal record"),
            ("Per-rotation quorum envelope", "Quorum-signed rotation attestation"),
            ("Per-profile migration record", "Quorum-signed profile update anchor"),
        ],
    },
    "atomicsettlement": {
        "slo": [
            ("Swap initiation p99", "≤ 350 ms", "request accepted → locked on chain"),
            (
                "Reveal-to-finalise p99",
                "≤ 900 ms",
                "secret reveal → all-legs crystallised",
            ),
            ("Atomic-coupling integrity", "100%", "no silently-partial settlements"),
            ("Refund-window adherence", "100%", "every timelock refund honoured"),
            (
                "Triple-anchor completion rate",
                "≥ 99.99%",
                "KoreChain + BTC + ETH anchors landed",
            ),
        ],
        "runbooks": [
            (
                "Counterparty no-show at reveal",
                "Participant does not reveal the secret inside the timelock; `HtlcRefundEngine` auto-posts the refund at timelock expiry; funds return to the initiator under the original LICK signature and the swap is closed as REFUNDED.",
            ),
            (
                "Destination-chain confirmation lag",
                "Destination-chain confirmation lags the sovereign deadline; `MultiLegFinaliser` holds the settlement in `FINALISING`; if the deadline lapses, the entire multi-leg settlement is reversed against the KoreChain anchor; a sovereign incident opens.",
            ),
            (
                "Triple-anchor partial",
                "KoreChain + BTC + ETH anchor fan-out completes on two of three anchors; `TripleAnchorDispatcher` retries the missing anchor with exponential back-off; if the anchor still fails to land, Sentinel escalates and the envelope is flagged `ANCHOR_DEGRADED` until completion.",
            ),
            (
                "LICK authorisation miss",
                "`AddLickAuthHeaders` fails to inject the signature (Key Vault outage or missing secret); every outbound call is refused fail-closed; operator is paged; no swap / settlement proceeds without a valid LICK header.",
            ),
        ],
        "observability": [
            "KorePulse signals: `atomic.swap.initiated`, `atomic.swap.revealed`, `atomic.swap.completed`, `atomic.swap.refunded`, `atomic.settlement.initiated`, `atomic.settlement.finalised`, `atomic.settlement.reversed`, `atomic.anchor.landed`.",
            "Metrics: `swap_initiation_latency_ms`, `reveal_to_finalise_latency_ms`, `refund_rate`, `triple_anchor_completion_pct`, `multi_leg_finality_rate`, `lick_auth_miss_count`.",
            "Traces: initiate → lock → reveal → finalise → anchor.",
            "Dashboards: Atomic Swap Lifecycle, Multi-Leg Finality, Triple-Anchor Health, Refund Volume, LICK-Auth Health.",
            "Per-swap id + UETR + secret hash + anchor block in structured logs on every transition.",
        ],
        "evidence": [
            ("Per-swap lock record", "KoreChain-anchored initiate envelope"),
            ("Per-swap reveal / refund record", "LICK-sealed completion envelope"),
            (
                "Per-settlement multi-leg envelope",
                "LICK-sealed, anchored settlement record",
            ),
            (
                "Per-settlement triple-anchor receipt",
                "KoreChain + BTC + ETH anchor chain",
            ),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/interfaces.py INTERFACES entries (3 samples per slug)
# ---------------------------------------------------------------------------

INTERFACES_W01: dict[str, list[tuple[str, str, str]]] = {
    "watchdog": [
        (
            "Register a monitored service (gRPC)",
            "proto",
            """rpc RegisterService(ServiceRegistration) returns (RegistrationReceipt);
rpc CheckAllServicesHealth(google.protobuf.Empty) returns (stream ServiceHealth);

message ServiceRegistration {
  string service_id = 1;               // korenet-api | fabric-data | koreid | korepulse
  string name = 2;
  string endpoint = 3;
  HealthCheckConfig config = 4;
  map<string, string> metadata = 5;
}

message HealthCheckConfig {
  int32 interval_seconds = 1;          // probe cadence
  int32 timeout_seconds = 2;
  int32 failure_threshold = 3;
  int32 success_threshold = 4;
  repeated string health_endpoints = 5;
  bool enable_auto_recovery = 6;
  repeated string recovery_actions = 7;
}

message ServiceHealth {
  string service_id = 1;
  string status = 2;                   // HEALTHY | DEGRADED | UNHEALTHY
  google.protobuf.Timestamp checked_at = 3;
  int32 response_time_ms = 4;
  string error_message = 5;
  map<string, string> details = 6;
}
""",
        ),
        (
            "Acknowledge an active alert (JSON)",
            "json",
            """POST /v1/watchdog/alert/WD-ALRT-2026-04-21-00041/acknowledge
Authorization: Bearer <koreid-operator-token>
X-LICK-Signature: 1d8f29c6b4a730e75f03c2a168e47b1d4a9062c3eb85f41a9d6b2e0f7c3d8a1b

{
  "acknowledged_by": "kid:ops.watchdog.on_call_a",
  "note": "Investigating fabric-data p99 latency breach; deploying cache-warm recovery action.",
  "uetr": "9f2e3a7c4b1d0e8a65c4b9f2a0e1d3c5b4e7"
}
""",
        ),
        (
            "Query incident history for a service (CLI)",
            "bash",
            """watchdog incident-history \\
    --service korenet-api \\
    --from 2026-04-14T00:00:00Z \\
    --to 2026-04-21T00:00:00Z \\
    --include-events \\
    --include-recovery-actions \\
    --report /var/evidence/watchdog/korenet-api-history.json
""",
        ),
    ],
    "mlg-anomalyhunt": [
        (
            "Run detection over a window (gRPC)",
            "proto",
            """rpc RunDetection(DetectionRequest) returns (DetectionRunResult);
rpc ExportCaseIndex(CaseIndexRequest) returns (stream CaseIndexEntry);

message DetectionRequest {
  google.protobuf.Timestamp window_start = 1;
  google.protobuf.Timestamp window_end = 2;
  string bank_code_filter = 3;         // ABSA | FNB | CAPITEC | BOA | CIRCLE_ONE | empty = all
}

message DetectionRunResult {
  string run_id = 1;                   // RUN-YYYYMMDDHHMMSS-<32-char>
  int32 cases_opened = 2;
  int32 scenario_a_count = 3;
  int32 scenario_b_count = 4;
  google.protobuf.Timestamp started_at = 5;
  google.protobuf.Timestamp finished_at = 6;
}

message CaseIndexEntry {
  string case_id = 1;
  string scenario = 2;                 // SCENARIO_A | SCENARIO_B
  string bank_code = 3;
  string uetr = 4;
  string pack_hash = 5;
  string lick_signature = 6;
  string anchor_block = 7;
}
""",
        ),
        (
            "Ingest a daily bank statement (JSON)",
            "json",
            """POST /v1/mlg/ingest
Authorization: Bearer <koreid-intake-token>
X-LICK-Signature: 4a2b83d9c607e4b19af506d8c2e37a94b8f10d6c29b3a57e8b9d0c1a2f3e4d5b6

{
  "bank_code": "ABSA",
  "source_type": "CSV",
  "path": "/data/daily/absa_20260421.csv",
  "uploaded_by": "kid:mlg.intake.bot",
  "bytes": 4838720,
  "file_sha256": "5c2e7f9a0b3d1c4e6a8b7d2f0c9e4a1b3d5c6e9f8a2b4d1e3c5a7b9d0e2f4a6c",
  "retention_class": "MLG.EvidencePack.Statutory"
}
""",
        ),
        (
            "Build and sign evidence packs for new cases (CLI)",
            "bash",
            """mlg build-case-packs \\
    --window 2026-04-14..2026-04-21 \\
    --sign-with lick \\
    --verify-uv \\
    --trace-omnivision \\
    --output /var/evidence/mlg/packs/2026-04-21 \\
    --regulator-export /var/evidence/mlg/export/2026-04-21.json
""",
        ),
    ],
    "korequantum": [
        (
            "Provision a quantum channel (gRPC)",
            "proto",
            """rpc InitiateHandshake(QuantumHandshakeRequest) returns (QuantumHandshakeResult);
rpc GenerateKeyPair(KeyGenerationRequest) returns (QuantumKeyPair);
rpc SealEnvelope(EnvelopeRequest) returns (PqEnvelope);

message QuantumHandshakeRequest {
  string initiator_id = 1;
  string target_id = 2;
  string protocol = 3;                 // ML_KEM_1024_ML_DSA_87 | HYBRID_X25519_ML_KEM
  int32 key_length = 4;                // 1024 | 2048 | 4096
  string uetr = 5;
}

message QuantumHandshakeResult {
  string handshake_id = 1;             // hs-<32-char-hex>
  string status = 2;                   // Completed | Pending | Refused
  string channel_id = 3;               // ch-<32-char-hex>
  google.protobuf.Timestamp started_at = 4;
  google.protobuf.Timestamp completed_at = 5;
  string key_id = 6;                   // qk-<32-char-hex>
  int32 key_length = 7;
  string protocol = 8;
}

message PqEnvelope {
  string envelope_version = 1;         // korequantum/2.1
  string payload_sha256 = 2;
  string lick_seal = 3;                // HMAC-SHA256 base64
  string pq_seal = 4;                  // ML-DSA-87 signature base64
  string signer_key_id = 5;
  string channel_id = 6;
  string anchor_block = 7;
  string uetr = 8;
}
""",
        ),
        (
            "Convert a sovereign valuation to a liquidity token (JSON)",
            "json",
            """POST /v1/korequantum/valuation/liquidity
Authorization: Bearer <koreid-treasury-token>
X-LICK-Signature: 8c1b4a2e5d7f9301b6a8c0e2d4f6a9b1c3e5d7f8a0b2c4e6d8f0a2c4e6b8d0a2c

{
  "valuation_id": "VAL-2026-Q1-SOV-ZAR-00117",
  "requested_by": "kid:treasury.ops.principal_a",
  "liquidity_class": "postable",
  "signing_key_ref": "HSM:kore-post-signing-active-2026-Q2",
  "uetr": "6b0a1c3d5e7f8a9c2b4d6e8f0a1c3e5b7d9f",
  "quantum_profile": "korequantum/2.1"
}
""",
        ),
        (
            "Rotate a channel key (CLI)",
            "bash",
            """korequantum rotate-channel \\
    --channel ch-8a1c3b5d7e9f1a3c5e7b9d1f3a5c7e9b1d3f \\
    --reason scheduled \\
    --profile korequantum/2.1 \\
    --quorum-approver kid:quantum.gov_a \\
    --quorum-approver kid:quantum.gov_b \\
    --report /var/evidence/korequantum/rotation/ch-8a1c3b5d7e9f.json
""",
        ),
    ],
    "atomicsettlement": [
        (
            "Initiate an atomic swap (gRPC)",
            "proto",
            """rpc InitiateAtomicSwap(AtomicSwapRequest) returns (SettlementResult);
rpc CompleteAtomicSwap(CompleteRequest) returns (SettlementResult);
rpc RefundAtomicSwap(RefundRequest) returns (SettlementResult);
rpc InitiateAtomicSettlement(AtomicSettlementRequest) returns (SettlementResult);
rpc FinalizeSettlement(FinalizeRequest) returns (SettlementResult);

message AtomicSwapRequest {
  string source_chain = 1;             // korechain | bitcoin | ethereum
  string destination_chain = 2;
  string initiator_address = 3;
  string participant_address = 4;
  string source_amount = 5;            // decimal string
  string source_currency = 6;          // ZAR | USD | EUR | BTC | ETH | koreUSD
  string destination_amount = 7;
  string destination_currency = 8;
  int32 timelock_hours = 9;
  string lick_signature = 10;
  string uetr = 11;
}

message SettlementResult {
  bool success = 1;
  string operation_id = 2;             // ASWP-<32-char-hex> | ASET-<32-char-hex>
  string status = 3;                   // Initiated | Completed | Refunded | Finalised | Reversed
  string secret_hash = 4;              // SHA-256 hex of 32-byte secret
  string transaction_hash = 5;
  google.protobuf.Timestamp timestamp = 6;
  string error_message = 7;
}

message AtomicSettlementRequest {
  string source_chain = 1;
  string destination_chain = 2;
  repeated SettlementLeg legs = 3;
  string lick_signature = 4;
  string uetr = 5;
}

message SettlementLeg {
  string from_address = 1;
  string to_address = 2;
  string amount = 3;
  string currency = 4;
  string chain = 5;
}
""",
        ),
        (
            "Post a multi-leg atomic settlement (JSON)",
            "json",
            """POST /v1/atomicsettlement/initiate
Authorization: Bearer <koreid-treasury-token>
X-LICK-Signature: b7a3d61f9c2a8e40e95f2b6d1c3a5e7b9d0f2a4c6b8d0f2a4c6e8b0d2f4a6c8e0b

{
  "source_chain": "korechain",
  "destination_chain": "ethereum",
  "legs": [
    {
      "from_address": "kc1qtreasurypooly8d2hs8v9m3a0x7c5b1a2e",
      "to_address": "kc1qsettlementbufferj4k9s7r2t8v0n6m3b1c",
      "amount": "12500000.00",
      "currency": "koreUSD",
      "chain": "korechain"
    },
    {
      "from_address": "0x9c4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e1f2a",
      "to_address": "0xe1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0",
      "amount": "12500000.00",
      "currency": "USDC",
      "chain": "ethereum"
    }
  ],
  "lick_signature": "3c5e7a9b1d3f5a7c9e1b3d5f7a9c1e3b5d7f9a1c",
  "uetr": "3b5d7f9a1c3e5b7d9f1a3c5e7b9d1f3a5c7e"
}
""",
        ),
        (
            "Query an active swap (CLI)",
            "bash",
            """atomicsettlement get-swap \\
    --swap-id ASWP-7a9c1b3d5e7f9a1c3b5d7e9f1a3c5b7d9f1a \\
    --include-triple-anchor \\
    --include-lick-signature \\
    --report /var/evidence/atomicsettlement/swap.json
""",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/appendices.py ADJACENCY entries (upstream + downstream)
# ---------------------------------------------------------------------------

ADJACENCY_W01: dict[str, dict[str, list[tuple[str, str]]]] = {
    "watchdog": {
        "upstream": [
            ("fabricdata", "Registration + incident persistence"),
            ("koreid", "Operator identity on acknowledge / resolve"),
            ("lick", "Signing on incident close"),
            ("korevault", "Recovery-action credential custody"),
            ("koreorchestrator", "Workflow-side recovery choreography"),
        ],
        "downstream": [
            ("korepulse", "Classification + alert fan-out"),
            ("sentinel", "Confirmed-incident escalation + corridor posture"),
            ("omniview", "Operator dashboards"),
            ("korechain", "Incident-envelope anchor"),
            ("regulatorygateway", "Material-incident disclosure"),
            ("koreaudit", "Incident evidence retention"),
        ],
    },
    "mlg-anomalyhunt": {
        "upstream": [
            ("fabricdata", "Transaction estate persistence (MLGAnomalyHuntDbContext)"),
            ("koreid", "Lawyer / beneficiary identity binding"),
            ("lick", "Evidence-pack signing key (LICKSigningService)"),
            ("korevault", "Evidence-pack retention"),
            ("omniview", "UV + Omnivision trace ingest"),
        ],
        "downstream": [
            ("sentinel", "Case-event publication + corridor posture"),
            ("regulatorygateway", "Regulator-ready case export"),
            ("koreaudit", "Statutory case retention"),
            ("korechain", "Per-case envelope anchor"),
            ("korepulse", "Detection signal bus"),
        ],
    },
    "korequantum": {
        "upstream": [
            ("korevault", "HSM-anchored QuantumKeyPair custody"),
            ("koreid", "Signer identity"),
            ("lick", "Inner HMAC-SHA256 seal layered underneath the PQ signature"),
            ("koreconfigsa", "Azure Key Vault sourcing of POST_SIGNING_KEY"),
            ("korepulse", "Handshake + rotation + verify signal bus"),
        ],
        "downstream": [
            ("atomicsettlement", "PQ envelope over every high-value swap"),
            ("sovereignescrow", "PQ envelope over every quorum release"),
            ("koreledger", "PQ envelope over postings above the sovereign threshold"),
            ("koreoracle", "PQ envelope layered on every published tick"),
            ("korechain", "PQ envelope anchor"),
            ("sentinel", "Quantum-posture escalation"),
            ("regulatorygateway", "Quantum-profile attestation lens"),
        ],
    },
    "atomicsettlement": {
        "upstream": [
            ("koreid", "Initiator + participant identity"),
            ("lick", "Operation sealing key"),
            ("korevault", "Pre-reveal secret custody"),
            ("koreconfigsa", "Azure Key Vault sourcing of LICK_HMAC_SECRET"),
            ("korequantum", "PQ envelope over high-value swaps"),
            ("fabricdata", "Swap / settlement record persistence"),
        ],
        "downstream": [
            ("korechain", "On-chain anchor of every swap and settlement"),
            ("koreledger", "Off-chain posting substrate"),
            ("sovereignescrow", "Contingent-release binding"),
            ("paymentfinality", "Crystallisation gate"),
            ("fx", "Cross-currency leg coupling"),
            ("stablecoin", "Digital-leg tokens"),
            ("sentinel", "Partial-leg escalation"),
            ("regulatorygateway", "Cross-border settlement disclosure lens"),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/appendices.py DEPLOYMENT entries
# ---------------------------------------------------------------------------

DEPLOYMENT_W01: dict[str, dict[str, str]] = {
    "watchdog": {
        "target": "AKS cluster `akskoreneet` — watchdog namespace",
        "namespace": "watchdog-prod",
        "runtime": ".NET 10 (`Watchdog.Module.csproj`) + gRPC + EF Core migrations",
        "image": "kmsacr.azurecr.io/watchdog:v1.0.0-g422718fe17b0",
        "replicas": "4 probe / 2 classifier / 2 alert / 2 incident / 2 recovery / 2 uetr-search",
        "resources": "2 vCPU / 4Gi per replica; dedicated egress NSG to every monitored endpoint; active-active across two sovereign regions",
    },
    "mlg-anomalyhunt": {
        "target": "AKS cluster `akskoreneet` — mlg namespace",
        "namespace": "mlg-anomalyhunt-prod",
        "runtime": ".NET 10 (`MLG.AnomalyHunt.Module.csproj`) + EF Core + PostgreSQL 14",
        "image": "kmsacr.azurecr.io/mlg-anomalyhunt:v1.0.0-g91383550bd2b",
        "replicas": "4 ingest / 2 correlator / 2 detector / 2 pack-generator / 2 signer / 2 publisher / 2 exporter",
        "resources": "4 vCPU / 8Gi per correlator replica; NVMe-backed persistent volume for correlation tape; PostgreSQL primary + read-replica per region",
    },
    "korequantum": {
        "target": "AKS cluster `akskoreneet` — korequantum namespace",
        "namespace": "korequantum-prod",
        "runtime": ".NET 10 (`KoreQuantum.Module.csproj` + `QuantumHandshake.Module.csproj`) + gRPC",
        "image": "kmsacr.azurecr.io/korequantum:v1.0.0-g7e5a4ad22e99",
        "replicas": "4 channel / 4 signer / 2 verifier / 2 rotation / 2 migration / 2 uetr-search",
        "resources": "4 vCPU / 8Gi per replica; HSM-backed pod for QuantumKeyPair custody (KoreVault Premium HSM SKU); dedicated PQ acceleration node pool",
    },
    "atomicsettlement": {
        "target": "AKS cluster `akskoreneet` — atomicsettlement namespace",
        "namespace": "atomicsettlement-prod",
        "runtime": ".NET 10 (`AtomicSettlement.Module.csproj`) + gRPC client to Fabric.Data",
        "image": "kmsacr.azurecr.io/atomicsettlement:v1.0.0-g4616d8125a4f",
        "replicas": "4 initiate / 4 reveal / 2 refund / 4 multi-leg / 2 finaliser / 2 anchor / 2 query",
        "resources": "4 vCPU / 8Gi per replica; dedicated mutual-TLS egress to KoreChain, Bitcoin relay and Ethereum relay endpoints; active-active across two sovereign regions",
    },
}


# ---------------------------------------------------------------------------
# content/appendices.py RISK_REGISTER entries
# ---------------------------------------------------------------------------

RISK_REGISTER_W01: dict[str, list[tuple[str, str, str, str]]] = {
    "watchdog": [
        (
            "RR-WDG-01",
            "Silent probe failure masking an unhealthy service",
            "Catastrophic",
            "Mutual-TLS pinning + LICK-sealed probe responses + ClassificationEngine consecutive-failure floor; residual Low.",
        ),
        (
            "RR-WDG-02",
            "Unauthorised recovery-action execution",
            "High",
            "Quorum-signed approval for CRITICAL services + `EnableAutoRecovery` gating + per-service recovery-action allow-list; residual Low.",
        ),
        (
            "RR-WDG-03",
            "Incident-anchor backlog",
            "High",
            "Anchor-dispatch fleet scaling + Sentinel escalation on backlog crossing; residual Low.",
        ),
        (
            "RR-WDG-04",
            "False-positive alert flood",
            "Medium",
            "ClassificationEngine policy review + per-service tuning under governance sign-off + alert-rate ceiling gating; residual Medium.",
        ),
        (
            "RR-WDG-05",
            "Registration-catalogue drift across regions",
            "Medium",
            "Fabric.Data replication floor + cross-region registration reconciliation job + drift-signal KorePulse; residual Low.",
        ),
    ],
    "mlg-anomalyhunt": [
        (
            "RR-MLG-01",
            "Missed Scenario A / B detection on a material flow",
            "Catastrophic",
            "Dual-detector coverage + correlation-confidence floor + regulator-facing export reconciliation; residual Medium.",
        ),
        (
            "RR-MLG-02",
            "Correlation-tape tampering",
            "Catastrophic",
            "Hash-chained correlation tape + run-level integrity gate in DetectionOrchestrator; residual Low.",
        ),
        (
            "RR-MLG-03",
            "Evidence-pack incompleteness",
            "High",
            "EvidencePackGenerator completeness matrix + LICK seal + UV verification + Omnivision trace requirement; residual Low.",
        ),
        (
            "RR-MLG-04",
            "Ingest schema drift",
            "High",
            "Bank-specific parser versioning + Schema-drift KorePulse + replay-from-durable-source; residual Medium.",
        ),
        (
            "RR-MLG-05",
            "Regulator-export SLA miss",
            "High",
            "Export cycle KorePulse + Sentinel page + manual export under governance approval; residual Low.",
        ),
    ],
    "korequantum": [
        (
            "RR-KQT-01",
            "Cryptographically-relevant quantum adversary",
            "Catastrophic",
            "ML-KEM-1024 + ML-DSA-87 PQ envelope + migration governor + hybrid fallback during rollout; residual Low.",
        ),
        (
            "RR-KQT-02",
            "Private-key leakage outside the HSM",
            "Catastrophic",
            "HSM-only custody via KoreVault + quorum-override-only raw export + HSM access audit; residual Low.",
        ),
        (
            "RR-KQT-03",
            "PQ-profile downgrade on a consumer",
            "High",
            "EnvelopeVerifier profile-floor enforcement + quantum.profile.downgrade KorePulse; residual Low.",
        ),
        (
            "RR-KQT-04",
            "Rotation miss on a channel",
            "High",
            "RotationScheduler emergency rotation under quorum approval + Sentinel corridor-posture update; residual Low.",
        ),
        (
            "RR-KQT-05",
            "POST_SIGNING_KEY absence in production",
            "High",
            "Fail-closed production guard (`InvalidOperationException` on missing key) + Key Vault drift alert; residual Low.",
        ),
    ],
    "atomicsettlement": [
        (
            "RR-ATS-01",
            "Silently-partial multi-leg settlement",
            "Catastrophic",
            "All-or-nothing envelope contract + MultiLegFinaliser per-leg confirmation + reversal-against-anchor on deadline; residual Low.",
        ),
        (
            "RR-ATS-02",
            "Secret leakage before reveal window",
            "Catastrophic",
            "KoreVault pre-reveal custody + policy-gate on vault read + timelock envelope discipline; residual Low.",
        ),
        (
            "RR-ATS-03",
            "Triple-anchor failure on KoreChain + BTC + ETH",
            "High",
            "TripleAnchorDispatcher exponential retry + Sentinel ANCHOR_DEGRADED flag + manual re-anchor path; residual Medium.",
        ),
        (
            "RR-ATS-04",
            "LICK authorisation miss on an outbound call",
            "High",
            "Fail-closed refusal on missing LICK header + Key Vault drift alert + operator page; residual Low.",
        ),
        (
            "RR-ATS-05",
            "Counterparty no-show at reveal",
            "Medium",
            "HtlcRefundEngine auto-refund at timelock expiry + initiator notification + swap closed as REFUNDED; residual Low.",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/appendices.py REFERENCES entries
# ---------------------------------------------------------------------------

REFERENCES_W01: dict[str, list[str]] = {
    "watchdog": [
        "CPMI-IOSCO PFMI Principle 17 — Operational risk and resilience",
        "ISO 27001 Annex A.12 — Operations security",
        "ISO 27001 Annex A.17 — Information security aspects of business continuity",
        "ISO 22301 — Societal security, business continuity management systems",
        "SOC 2 Type II — Availability and monitoring controls",
        "NIST SP 800-61 — Computer security incident handling guide",
        "NIST FIPS 180-4 — SHA-256",
        "IETF RFC 9380 — BLS signatures",
        "KoreNet internal: `Watchdog.Module/Services/WatchdogService.cs`",
        "KoreNet internal: `Watchdog.Module/MonitoringService.cs`",
        "KoreNet internal: `Watchdog.Module/Services/WatchdogUetrSearchService.cs`",
    ],
    "mlg-anomalyhunt": [
        "FATF Recommendation 10 — Customer due diligence",
        "FATF Recommendation 11 — Record-keeping",
        "FATF Recommendation 16 — Wire-transfer transparency",
        "US ABA Model Rule 1.15 — Safekeeping of client property in IOLTA / trust accounts",
        "SARB Directive NPS 1 / 2 — Domestic and cross-border payment integrity",
        "POPIA / GDPR Article 5 — Lawfulness, fairness and minimisation of processing",
        "SOC 2 Type II — Forensic-evidence integrity and availability",
        "ISO 27001 Annex A.12 / A.18 — Operations security and compliance",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `MLG.AnomalyHunt.Module/Services/DetectionOrchestrator.cs`",
        "KoreNet internal: `MLG.AnomalyHunt.Module/Detectors/IOLTALimboDetector.cs`",
        "KoreNet internal: `MLG.AnomalyHunt.Module/Detectors/SilentCreditRejectDetector.cs`",
        "KoreNet internal: `MLG.AnomalyHunt.Module/Services/LICKSigningService.cs`",
    ],
    "korequantum": [
        "NIST FIPS 203 — Module-Lattice-based Key-Encapsulation Mechanism (ML-KEM)",
        "NIST FIPS 204 — Module-Lattice-based Digital Signature Algorithm (ML-DSA)",
        "NIST SP 800-208 — Stateful hash-based signatures",
        "CNSA Suite 2.0 — US Commercial National Security Algorithm suite (post-quantum)",
        "ISO 27001 Annex A.10 — Cryptography",
        "ISO 27001 Annex A.14 — System acquisition, development and maintenance",
        "SOC 2 Type II — Cryptographic-control integrity",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `KoreQuantum.Module/Services/QuantumService.cs`",
        "KoreNet internal: `KoreQuantum.Module/Services/KoreQuantumService.cs`",
        "KoreNet internal: `KoreQuantum.Module/Services/KoreQuantumUetrSearchService.cs`",
        "KoreNet internal: `QuantumHandshake.Module/Services/BarclaysOpenBankingService.cs`",
        "KoreNet internal: `QuantumHandshake.Module/Services/CardNetworkApiService.cs`",
    ],
    "atomicsettlement": [
        "CPMI-IOSCO PFMI Principle 8 — Settlement finality",
        "CPMI-IOSCO PFMI Principle 9 — Money settlements",
        "CPMI-IOSCO PFMI Principle 10 — Physical settlement integrity",
        "BIS Annex D — Cross-border payment interoperability",
        "FATF Recommendation 16 — Wire-transfer transparency",
        "ISO 27001 Annex A.12 / A.13 — Operations and communications security",
        "SOC 2 Type II — Settlement-surface integrity",
        "NIST FIPS 180-4 — SHA-256",
        "IETF RFC 9380 — BLS signatures",
        "KoreNet internal: `AtomicSettlement.Module/Services/AtomicSettlementService.cs`",
        "KoreNet internal: `AtomicSettlement.Module/Services/IAtomicSettlementService.cs`",
        "KoreNet internal: `KoreChain.Module` — on-chain anchor relay",
    ],
}
