"""
KoreNation Sovereign Academy — full certification curriculum matrix.

Drives generation of course-material artefact PDFs for every (programme × track
× level) unit defined by the three certification whitepapers on main:

  * docs/whitepapers/koreacademy.md              (Kore Academy — core programme)
  * docs/whitepapers/korechain-certification.md  (KoreChain-DLT programme)
  * docs/whitepapers/korenet-certification-roles.md (Role families)

For each unit, six artefacts are produced:

  1. Syllabus (canonical course definition, outcomes, assessment weighting)
  2. Student Handbook (institutional textbook, 40–80pp)
  3. Laboratory Corridor Runbook (hands-on exercises against the KoreNet corridor)
  4. Mock Examination Bank (written paper question bank with model answers)
  5. Case Defence Scenarios (viva / case-defence scenarios with rubric)
  6. Instructor Facilitator Guide (teaching notes, timing, escalation paths)

Authored from the production whitepapers, module source tree, and approved
sovereign operating doctrine. No placeholder content — every unit is anchored
to concrete KoreNet subsystems, real enums, real crypto primitives, real
regulatory frameworks.
"""

from __future__ import annotations

from dataclasses import dataclass, field


# ======================================================================= Levels
# Kore Academy and KoreChain-DLT share a 5-level credential ladder, with DLT
# adding the Sovereign Validator Charter (SVC) as an institutional credential
# gated on the DLT-Architect tier.

LEVELS: dict[str, dict] = {
    "associate": {
        "code": "A",
        "name": "Associate",
        "tagline": "Sovereign platform literacy and doctrinal grounding.",
        "duration_weeks": 6,
        "contact_hours": 90,
        "self_study_hours": 120,
        "prerequisites": [
            "KoreID enrolment (CitizenOnly or higher)",
            "Numeracy and written English at institutional tertiary level",
        ],
        "bloom_ceiling": "Understand / Apply",
        "written_weight": 60,
        "lab_weight": 30,
        "viva_weight": 10,
        "pass_threshold": 60,
        "distinction_threshold": 80,
    },
    "practitioner": {
        "code": "P",
        "name": "Practitioner",
        "tagline": "Operational competence within a sovereign operating corridor.",
        "duration_weeks": 10,
        "contact_hours": 150,
        "self_study_hours": 210,
        "prerequisites": [
            "Associate credential in the same track (or equivalent cross-walk)",
            "12 months supervised logged corridor time",
        ],
        "bloom_ceiling": "Apply / Analyse",
        "written_weight": 45,
        "lab_weight": 40,
        "viva_weight": 15,
        "pass_threshold": 65,
        "distinction_threshold": 82,
    },
    "engineer": {
        "code": "E",
        "name": "Engineer",
        "tagline": "Designs and hardens sovereign subsystems end-to-end.",
        "duration_weeks": 14,
        "contact_hours": 210,
        "self_study_hours": 300,
        "prerequisites": [
            "Practitioner credential in the same track",
            "24 months combined Associate + Practitioner tenure",
            "Two signed production incident postmortems on record",
        ],
        "bloom_ceiling": "Analyse / Evaluate",
        "written_weight": 35,
        "lab_weight": 45,
        "viva_weight": 20,
        "pass_threshold": 70,
        "distinction_threshold": 85,
    },
    "architect": {
        "code": "X",
        "name": "Architect",
        "tagline": "Sets sovereign doctrine and rules on cross-track designs.",
        "duration_weeks": 18,
        "contact_hours": 270,
        "self_study_hours": 420,
        "prerequisites": [
            "Engineer credential in the same or adjacent track",
            "48 months aggregate sovereign operating experience",
            "Authored and ratified sovereign design document on the record",
        ],
        "bloom_ceiling": "Evaluate / Create",
        "written_weight": 25,
        "lab_weight": 40,
        "viva_weight": 35,
        "pass_threshold": 72,
        "distinction_threshold": 88,
    },
    "sovereign-auditor": {
        "code": "SA",
        "name": "Sovereign Auditor",
        "tagline": "Independent conscience of the Kore Nation.",
        "duration_weeks": 22,
        "contact_hours": 300,
        "self_study_hours": 540,
        "prerequisites": [
            "Architect credential in any track",
            "60 months sovereign tenure",
            "Board of Examiners nomination with two seconding officers",
            "Kore Nation Bond of Honour re-affirmed",
        ],
        "bloom_ceiling": "Create / Judge",
        "written_weight": 20,
        "lab_weight": 30,
        "viva_weight": 50,
        "pass_threshold": 75,
        "distinction_threshold": 90,
    },
    # Sovereign Validator Charter — a stand-alone institutional credential gated
    # on the DLT Architect tier. It is intentionally a distinct level key so its
    # course-material pack lands in its own directory
    # (korechain-dlt/validator-operations/svc-charter/) rather than colliding
    # with the Validator Operations Architect ladder unit.
    "svc-charter": {
        "code": "SVC",
        "name": "Sovereign Validator Charter",
        "tagline": "The constitutional charter binding a sovereign KoreChain validator.",
        "duration_weeks": 20,
        "contact_hours": 280,
        "self_study_hours": 480,
        "prerequisites": [
            "DLT Architect credential on the Validator Operations track (KN-X-DLT-VO)",
            "48 months aggregate sovereign validator operating experience",
            "Board of Examiners nomination with two seconding validator officers",
            "Kore Nation Bond of Honour re-affirmed for charter custody",
        ],
        "bloom_ceiling": "Create / Judge",
        "written_weight": 25,
        "lab_weight": 35,
        "viva_weight": 40,
        "pass_threshold": 75,
        "distinction_threshold": 90,
    },
}


# ===================================================================== Programmes


@dataclass
class Track:
    """A curricular pillar within a certification programme."""

    code: str
    slug: str
    name: str
    tagline: str
    # Primary KoreNet modules/subsystems the track governs.
    anchor_modules: list[str]
    # Doctrinal themes (phrased as sovereign capability statements).
    doctrinal_pillars: list[str]
    # Regulatory & standards anchors (ISO, FIPS, PCI-DSS, ICC, BIS, etc.).
    regulatory_anchors: list[str]
    # Core concept catalogue — non-placeholder list drawn from production code.
    concepts: list[tuple[str, str]]
    # Levels supported (subset of LEVELS keys).
    levels: list[str] = field(
        default_factory=lambda: [
            "associate",
            "practitioner",
            "engineer",
            "architect",
            "sovereign-auditor",
        ]
    )


# ---------------------------------------------------------------- Kore Academy
# Seven institutional tracks per koreacademy.md §5.

KORE_ACADEMY_TRACKS: list[Track] = [
    Track(
        code="CP",
        slug="core-platform",
        name="Core Platform",
        tagline="Sovereign gateway, orchestration, and APO spendability pipeline.",
        anchor_modules=[
            "KoreNet.API",
            "KoreOrchestrator",
            "KoreVault",
            "RailSync",
            "LICK",
        ],
        doctrinal_pillars=[
            "Fail-closed ingress — nothing spends without LICK-signed evidence.",
            "APO state machine — VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE.",
            "Rail dispatcher — SWIFT, RTGS, CBDC, Bitcoin–Fiat relay.",
            "Entitlement-aware gateway — KoreID + scope + corridor resolution.",
            "Evidence brokerage — ISO 20022 PACS.008 / MT103 receipt chaining.",
            "Active-active AKS posture with sovereign regional tolerance.",
        ],
        regulatory_anchors=[
            "ISO 20022 (FIserv CBPR+ usage guidelines)",
            "SWIFT CSP (Customer Security Programme)",
            "FATF Recommendation 16 (Wire Transfer Rule)",
            "PSD2 / PSD3 strong-customer-authentication",
            "BIS Principles for Financial Market Infrastructures",
        ],
        concepts=[
            ("LICK", "HMAC-SHA256 signing envelope used by every gateway call."),
            (
                "UETR",
                "Unique End-to-End Transaction Reference — UUIDv4 propagated across rails.",
            ),
            ("APO Pipeline", "Four-state spendability ladder enforced by RailSync."),
            (
                "RailDispatcher",
                "Deterministic rail selection engine with corridor filters.",
            ),
            (
                "GatewayPolicyScope",
                "Triple of (entitlement, rail, corridor) evaluated on ingress.",
            ),
            (
                "EvidenceBroker",
                "Persists and anchors signed rail receipts to KoreChain.",
            ),
            (
                "FailClosedInterceptor",
                "ASP.NET middleware that halts on any validation gap.",
            ),
            (
                "SovereignHeader",
                "Signed request header carrying persona, device, and policy hash.",
            ),
            (
                "GatewayTelemetry",
                "OpenTelemetry spans emitted for every sovereign hop.",
            ),
            (
                "ActiveActiveTopology",
                "Regional AKS clusters under a Traffic Manager sovereign health-probe.",
            ),
            (
                "IdempotencyTicket",
                "Deterministic de-dup handle for rail retransmissions.",
            ),
            (
                "SubmissionEnvelope",
                "Signed ISO 20022 PACS.008 framing emitted by RailSync.",
            ),
            (
                "CorridorManifest",
                "YAML-declared jurisdiction, rail, and asset-class triples.",
            ),
            (
                "BreakGlassProcedure",
                "Quorum-gated override sequence registered with Sentinel.",
            ),
            (
                "ReplayLedger",
                "Append-only record of every re-play of a gateway envelope.",
            ),
        ],
    ),
    Track(
        code="IAS",
        slug="identity-signing-access",
        name="Identity, Signing & Access",
        tagline="KoreID, LICK, Bond of Honour, and entitlement composition.",
        anchor_modules=[
            "KoreID",
            "LICK",
            "KoreNet.API (auth plane)",
            "KoreChain (signing anchor)",
        ],
        doctrinal_pillars=[
            "KorePassport as sovereign verifiable credential.",
            "X.509 PKI with Azure Key Vault HSM-backed RSA-4096.",
            "LICK HMAC-SHA256 ingress authentication across the mesh.",
            "Entitlement graph — role × scope × rail × corridor × rail-segment.",
            "Behavioural binding — device, geography, velocity, cadence.",
            "Revocation surface — CRL, OCSP, live attestation, honour breach.",
        ],
        regulatory_anchors=[
            "FIPS 140-3 (cryptographic module validation)",
            "eIDAS v2 (qualified electronic signatures)",
            "ISO/IEC 29115 (entity authentication assurance framework)",
            "NIST SP 800-63-3 (digital identity guidelines)",
            "RFC 5280 (X.509 PKI Certificate and CRL Profile)",
        ],
        concepts=[
            (
                "KorePassport",
                "Verifiable sovereign credential bound to a persona and device.",
            ),
            (
                "LICK Signing Envelope",
                "HMAC-SHA256 frame covering canonical request body.",
            ),
            (
                "Bond of Honour",
                "Signed sovereign undertaking countersigned at enrolment.",
            ),
            (
                "EntitlementGraph",
                "Directed acyclic graph resolving scope from role claims.",
            ),
            (
                "ResolveContext",
                "Runtime resolver composing persona × track × level × corridor.",
            ),
            (
                "PersonaBinding",
                "Link between KoreID principal and Azure AD persona object.",
            ),
            (
                "DeviceAttestation",
                "Attested device fingerprint stored with signing key handle.",
            ),
            ("VelocityGuard", "Temporal anomaly detector on authentication cadence."),
            ("RoleClaimSchema", "JSON schema defining TEC/ADM/GOV/OPS role shapes."),
            (
                "RevocationManifest",
                "CRL + OCSP + sovereign-revocation-event unified surface.",
            ),
            ("BreachRubric", "Bond of Honour breach scoring matrix."),
            (
                "HSMBindingCertificate",
                "Azure Key Vault certificate linking key handle to persona.",
            ),
            (
                "ZeroTrustIssuance",
                "Multi-party approval required for any new credential.",
            ),
            (
                "SovereignReattestation",
                "Continuous live attestation cycle on active principals.",
            ),
            (
                "HonourLedger",
                "Append-only record of bond states, breaches, and restorations.",
            ),
        ],
    ),
    Track(
        code="CT",
        slug="custody-treasury",
        name="Custody & Treasury",
        tagline="KoreVault, KoreTreasury, NCD, PayLockX, and sovereign liquidity.",
        anchor_modules=[
            "KoreVault",
            "KoreTreasury",
            "PayLockX",
            "Escrow",
            "KoreSettlement",
        ],
        doctrinal_pillars=[
            "APO pipeline enforced inside the vault envelope.",
            "Threading-aware PayLockX locking and escrow.",
            "NCD (Negotiable Certificate of Deposit) institutional funding.",
            "Sovereign liquidity baskets with tiered extraction.",
            "LICK-signed treasury events and witnessed by OmniView.",
            "Jurisdictional compartments with treaty-governed releases.",
        ],
        regulatory_anchors=[
            "Basel III — High-Quality Liquid Asset (HQLA) categorisation",
            "ISO 20022 camt.* (cash management)",
            "EMIR / Dodd-Frank custody and reporting rules",
            "MiFID II — investor protection and safeguarding of client assets",
            "UCC Article 9 — secured transactions (for escrow doctrine)",
        ],
        concepts=[
            (
                "ApoStateMachine",
                "Canonical 4-state spendability enforcer within the vault.",
            ),
            ("VaultCompartment", "Jurisdiction-bound envelope for custodial balances."),
            ("PayLockX Lock", "Threading-aware hold-and-escrow primitive."),
            (
                "NCDInstrument",
                "Issued and redeemable certificate with maturity and coupon.",
            ),
            ("LiquidityTierLadder", "HQLA / L1 / L2A / L2B classification ladder."),
            (
                "TreasurySweepJob",
                "Scheduled corridor-to-corridor liquidity balancing task.",
            ),
            (
                "DoubleAnchorReceipt",
                "Vault write + KoreChain anchor dual-receipt envelope.",
            ),
            ("ExtractionQuorum", "Multi-signatory quorum required to release custody."),
            ("EscrowContract", "Sovereign escrow primitive with release conditions."),
            ("CustodyAttestation", "Periodic third-party-attested custody snapshot."),
            ("RehypothecationGuard", "Policy guard blocking unauthorised asset reuse."),
            (
                "RiskWeightedPosture",
                "Capital-adequacy posture vector maintained by KoreTreasury.",
            ),
            (
                "CorridorBalancer",
                "Planner rebalancing across open sovereign corridors.",
            ),
            (
                "SettlementFingerprint",
                "Cryptographic fingerprint of a settled position.",
            ),
            (
                "LiquidityStressKit",
                "Standardised stress scenarios run nightly by KoreTreasury.",
            ),
        ],
    ),
    Track(
        code="LCB",
        slug="ledger-chain-bridge",
        name="Ledger, Chain & Bridge",
        tagline="KoreChain anchors, KoreBridge atomic swaps, and proof services.",
        anchor_modules=[
            "KoreChain",
            "KoreBridge",
            "KoreMesh",
            "KoreChain.Validators",
        ],
        doctrinal_pillars=[
            "Double anchoring — PostgreSQL state ↔ KoreChain hash.",
            "BFT validator quorum with threshold signatures.",
            "External anchors — Bitcoin, Ethereum, TRON.",
            "Merkle inclusion and exclusion proof services.",
            "Atomic swap bridge with custody binding.",
            "Deterministic ledger replay and forensic recovery.",
        ],
        regulatory_anchors=[
            "ISO 20022 — messaging for tokenised assets",
            "FATF Travel Rule (VASP obligations)",
            "Basel Committee — cryptoasset prudential treatment",
            "MAS PS-N02 (Singapore) — DPT service provider standards",
            "FCA CP23/23 (UK) — financial promotion regime for cryptoassets",
        ],
        concepts=[
            (
                "DoubleAnchorReceipt",
                "Atomic pair (DB write, chain anchor) stored as one evidence unit.",
            ),
            ("ValidatorQuorum", "BFT quorum — ⌈2N/3⌉+1 threshold signatures required."),
            (
                "ExternalAnchor",
                "External-chain hash commitment (BTC/ETH/TRON) for KoreChain roots.",
            ),
            (
                "MerkleProof",
                "Inclusion proof produced by KoreChain against a committed root.",
            ),
            (
                "AtomicSwap",
                "Cross-ledger hashed time-lock contract with vault binding.",
            ),
            ("BridgeCustodyKey", "Multi-party threshold key holding bridge liquidity."),
            (
                "ReplayLedger",
                "Append-only replay log enabling deterministic forensic re-run.",
            ),
            (
                "GenesisPipeline",
                "Multi-stage activation of a sovereign validator node.",
            ),
            ("ProofService", "Merkle inclusion + exclusion proof service endpoint."),
            ("ChainEpoch", "Epoch-based validator rotation cadence."),
            (
                "ForkRecoveryKit",
                "Documented runbook for forward-progress after divergence.",
            ),
            ("SlashingPolicy", "Economic penalty schedule for validator malfeasance."),
            ("HTLC", "Hashed Time-Locked Contract used inside KoreBridge."),
            ("CheckpointManifest", "Periodic committed checkpoint enforced by quorum."),
            (
                "ChainObserver",
                "Independent watcher signing external anchor confirmations.",
            ),
        ],
    ),
    Track(
        code="CES",
        slug="compliance-enforcement-sovereignty",
        name="Compliance, Enforcement & Sovereignty",
        tagline="Sentinel, Hummingbird, GBCC, and sovereign enforcement doctrine.",
        anchor_modules=[
            "Sentinel.Module",
            "KoreNet.Sentinel.Contracts",
            "Hummingbird",
            "GBCC",
            "KorePulse (compliance lane)",
        ],
        doctrinal_pillars=[
            "Fail-closed risk enforcement with tiered escalation.",
            "Behavioural sniff-trace via Hummingbird AI.",
            "Sovereign jurisdiction filtering through GBCC.",
            "Dual-enum state model (TransactionState × SentinelState).",
            "FROZEN-with-external-authority lift pattern.",
            "Sanctions, PEP, and FATF Travel-Rule evidence chain.",
        ],
        regulatory_anchors=[
            "FATF Recommendations 10, 16, 20 (CDD, wire-transfer, STR)",
            "EU 5AMLD / 6AMLD",
            "OFAC (SDN, SSI, NS-MBS-List) and UK OFSI sanctions regimes",
            "ISO 20022 camt.026 / camt.029 (reject / negative-response framing)",
            "ISO 37301 (Compliance management systems)",
        ],
        concepts=[
            (
                "TransactionState",
                "Sentinel enum 0–12 (CREATED..FROZEN) from Sentinel.Module.",
            ),
            (
                "SentinelState",
                "Tier-based escalation enum (CASE_OPEN..ERROR_REQUIRES_HUMAN).",
            ),
            (
                "TierEscalationLadder",
                "Stepwise escalation from tech-nudge to human-in-the-loop.",
            ),
            (
                "HummingbirdSniff",
                "Behavioural anomaly sniff-trace with score and evidence.",
            ),
            ("GBCCFilter", "Jurisdictional boundary filter on every envelope."),
            (
                "SanctionsScreener",
                "OFAC/UN/EU sanctions match engine with fuzzy rules.",
            ),
            ("PEPScoring", "Politically Exposed Person risk scoring pipeline."),
            ("TravelRulePayload", "FATF Rec 16 originator/beneficiary envelope."),
            ("FreezeOrder", "FROZEN-with-external-authority directive record."),
            ("LiftAuthorisation", "Quorum-countersigned order lifting a freeze."),
            (
                "STRArtefact",
                "Suspicious Transaction Report artefact emitted to the regulator.",
            ),
            ("RiskRubric", "Normalised risk scoring schema spanning all screens."),
            ("EnforcementLedger", "Append-only record of every Sentinel directive."),
            (
                "BehaviouralBaseline",
                "Hummingbird's personal/institutional baseline vector.",
            ),
            (
                "ComplianceAttestation",
                "Periodic compliance attestation sealed by a sovereign auditor.",
            ),
        ],
    ),
    Track(
        code="OPS",
        slug="observability-operations",
        name="Observability & Operations",
        tagline="OmniView, KorePulse, Quest, KORS.GoLive, incident doctrine.",
        anchor_modules=[
            "OmniView",
            "KorePulse",
            "Quest",
            "KORS.GoLive.Module",
            "Hummingbird (operations lane)",
        ],
        doctrinal_pillars=[
            "Universal Visibility — UV state broadcast across tiers.",
            "Drift-score reconciliation across five ledger layers.",
            "KORS.GoLive 19-section activation pipeline.",
            "Runbooks bound to LICK-signed operator personas.",
            "SignalR, OpenTelemetry, Prometheus observability plane.",
            "Incident doctrine — fail-closed first, reverse only via quorum.",
        ],
        regulatory_anchors=[
            "ISO/IEC 20000-1 (Service management)",
            "ISO/IEC 27035 (Incident management)",
            "NIST SP 800-61 Rev 2 (Incident handling guide)",
            "BCBS 239 (Principles for risk data aggregation and reporting)",
            "SOC 2 Type II — Security, Availability, Processing Integrity",
        ],
        concepts=[
            (
                "UniversalVisibility",
                "OmniView's canonical UV state broadcast subsystem.",
            ),
            (
                "DriftScore",
                "Delta vector across five independently-sourced ledger layers.",
            ),
            (
                "KORSGoLive19",
                "Nineteen-section activation pipeline for sovereign go-live.",
            ),
            (
                "OperatorPersona",
                "LICK-bound persona attaching operator identity to runbooks.",
            ),
            (
                "RunbookEnvelope",
                "Signed runbook instance with parameters, scope, and witness list.",
            ),
            (
                "TelemetrySpan",
                "OpenTelemetry span tagged with sovereign corridor metadata.",
            ),
            (
                "PrometheusAlertRule",
                "Declarative alert with Sentinel-aware escalation hook.",
            ),
            (
                "SignalRHub",
                "Realtime pub-sub hub carrying UV state to sovereign consoles.",
            ),
            (
                "IncidentDossier",
                "Canonical incident record with timeline, evidence, and sign-offs.",
            ),
            (
                "QuestLedger",
                "Durable quest ledger tracking long-running operator missions.",
            ),
            (
                "RevertQuorum",
                "Multi-signatory quorum required to reverse a fail-closed halt.",
            ),
            (
                "ChaosExerciseKit",
                "Documented chaos drill catalogue with expected UV invariants.",
            ),
            ("CapacityBudget", "Sovereign capacity budget owned by a named architect."),
            ("SLOContract", "Formal SLO with error budget burn and alert escalation."),
            (
                "PostmortemEnvelope",
                "Signed postmortem with ratified corrective action list.",
            ),
        ],
    ),
    Track(
        code="SCR",
        slug="settlement-card-rails",
        name="Settlement, Card & Rails",
        tagline="KoreSettlement, KoreCard, KoreBridge rails, PAC.008 / MT103 corridor craft.",
        anchor_modules=[
            "KoreSettlement",
            "KoreCard",
            "RailSync",
            "KoreBridge",
            "KoreNation (sovereign rails plane)",
        ],
        doctrinal_pillars=[
            "ISO 20022 PACS.008 / MT103 wire-grade integrity.",
            "Card processing with PCI-DSS 4.0 ring-fencing.",
            "Sovereign corridor planning and failover.",
            "Settlement windows aligned to central-bank cutoffs.",
            "Cross-rail reconciliation with drift-score contracts.",
            "Regional RTGS, CBDC, and stablecoin on-ramps.",
        ],
        regulatory_anchors=[
            "ISO 20022 PACS.008, PACS.002, camt.056",
            "SWIFT MT103 / MT202COV / MT199",
            "PCI-DSS 4.0 (Payment Card Industry Data Security Standard)",
            "EMV 3-D Secure 2.2",
            "PSR (UK Payment Systems Regulator) Specific Direction on APP fraud",
        ],
        concepts=[
            ("Pacs008Envelope", "ISO 20022 PACS.008 framing emitted by RailSync."),
            (
                "Mt103Framing",
                "Legacy SWIFT MT103 translation surface with field-76 doctrine.",
            ),
            (
                "CoverPaymentChain",
                "MT202COV cover-payment chain for correspondent settlements.",
            ),
            (
                "CardAuthorisation",
                "PCI-DSS-compliant authorisation envelope carrying LICK-signed PAN token.",
            ),
            ("PANVaultToken", "Tokenised PAN held only inside PCI zone."),
            (
                "SettlementWindow",
                "Central-bank cutoff-aligned window for sovereign settlement.",
            ),
            (
                "RailFailoverPlan",
                "Deterministic plan selecting alternate rails on primary failure.",
            ),
            (
                "DriftContract",
                "SLO-backed reconciliation contract bounding ledger drift.",
            ),
            (
                "NostroPosition",
                "Correspondent account balance projection maintained per corridor.",
            ),
            ("VostroLedger", "Counterparty-facing vostro ledger reconciled to nostro."),
            (
                "Rtgs2Mesh",
                "Adapter turning domestic RTGS rails into KoreMesh-compatible events.",
            ),
            (
                "CbdcBridge",
                "Sovereign CBDC bridge adapter with policy-driven throttles.",
            ),
            (
                "SettlementFinality",
                "Regulator-recognised finality certificate envelope.",
            ),
            (
                "ChargebackDossier",
                "PCI-compliant chargeback case dossier with forensic trail.",
            ),
            (
                "CorridorFeeMatrix",
                "Canonical fee matrix per corridor, rail, and asset class.",
            ),
        ],
    ),
]


# ---------------------------------------------------------- KoreChain-DLT tracks
# Five DLT tracks per korechain-certification.md §5, plus the Sovereign Validator
# Charter (SVC) as a stand-alone institutional credential (not a level-ladder track).

KORECHAIN_DLT_TRACKS: list[Track] = [
    Track(
        code="VO",
        slug="validator-operations",
        name="Validator Operations",
        tagline="Operate a production KoreChain validator under sovereign discipline.",
        anchor_modules=[
            "KoreChain.Validators",
            "KoreChain",
            "KoreMesh (validator transport)",
        ],
        doctrinal_pillars=[
            "Genesis pipeline — stage-gated validator activation.",
            "BFT quorum maths and threshold-signature operation.",
            "Epoch rotation and key hygiene.",
            "Slashing conditions and forfeiture ledger.",
            "Validator observability — DriftScore, QuestLedger.",
            "Disaster recovery with deterministic replay.",
        ],
        regulatory_anchors=[
            "BIS Principles for Financial Market Infrastructures",
            "MAS Notice PSN02 (PT & DPT operators)",
            "ISO/IEC 27035 (Incident management)",
            "SOC 2 Type II",
            "IOSCO Principles for the oversight of ETN/ETP markets",
        ],
        concepts=[
            (
                "GenesisPipeline",
                "Validator activation pipeline with cryptographic stage gates.",
            ),
            (
                "ValidatorKeyHierarchy",
                "Root/Epoch/Operational key tree with HSM custody.",
            ),
            ("BFTQuorum", "⌈2N/3⌉+1 threshold signature rule enforced per epoch."),
            ("EpochRotation", "Periodic epoch boundary with validator set commitment."),
            ("SlashingLedger", "Forfeiture record for validator misbehaviour."),
            ("DoubleSignGuard", "Detector preventing double-signing across forks."),
            ("SafetyLivenessPair", "Invariant pair observed on every block proposal."),
            (
                "ValidatorDossier",
                "Canonical dossier covering legal entity, custody, insurance.",
            ),
            (
                "AttestationGossip",
                "Peer gossip channel carrying attestations across mesh.",
            ),
            (
                "ConsensusReplay",
                "Deterministic replay tool for post-incident forensics.",
            ),
            (
                "CheckpointManifest",
                "Committed checkpoint block enforced every N epochs.",
            ),
            (
                "BondSlashSchedule",
                "Economic penalty schedule tied to offence severity.",
            ),
            (
                "FinalityCertificate",
                "Quorum-signed finality artefact for external consumers.",
            ),
            ("ValidatorUptimeSLO", "99.95 % block-signing availability SLO per epoch."),
            (
                "EpochRetroAttestation",
                "End-of-epoch retrospective attestation of duties performed.",
            ),
        ],
    ),
    Track(
        code="DAP",
        slug="double-anchor-proofs",
        name="Double Anchor & Proofs",
        tagline="Anchor sovereign state to two independent ledgers and prove inclusion.",
        anchor_modules=[
            "KoreChain",
            "KoreChain.Validators",
            "PostgreSQL (Fabric.Data)",
        ],
        doctrinal_pillars=[
            "Atomic double-anchor — DB write and chain anchor as one receipt.",
            "Merkle root construction and witness retention.",
            "Inclusion/exclusion proof production and verification.",
            "Proof retention, rotation, and revocation.",
            "Cross-ledger reconciliation with cryptographic witness.",
            "Audit-chain integrity under institutional review.",
        ],
        regulatory_anchors=[
            "ISO 20022 — asset tokenisation messaging",
            "Basel Committee — cryptoasset prudential treatment",
            "NIST SP 800-107 (hash function security recommendations)",
            "RFC 6962 (Certificate Transparency, Merkle tree patterns)",
            "ISO/IEC 27037 (digital evidence handling)",
        ],
        concepts=[
            (
                "DoubleAnchorReceipt",
                "Pair (DB write, chain anchor) emitted atomically.",
            ),
            ("MerkleRoot", "Committed root over a block of sovereign events."),
            ("InclusionProof", "Merkle path proving membership of a leaf in a root."),
            ("ExclusionProof", "Proof that a claimed leaf is not in a committed root."),
            (
                "ProofRetentionPolicy",
                "Retention schedule for proof artefacts per asset class.",
            ),
            (
                "ProofRevocation",
                "Documented revocation of a previously published proof.",
            ),
            (
                "AnchorCompactor",
                "Periodic compaction of anchor artefacts into audit bundles.",
            ),
            (
                "ChainWitness",
                "Independent observer co-signing external anchor confirmations.",
            ),
            ("HashChainLedger", "SHA-256 forward-chained audit log."),
            (
                "RootCommitSchedule",
                "Cadence at which roots are committed and externally anchored.",
            ),
            (
                "DisputeResolutionPack",
                "Evidence bundle for cryptographic dispute resolution.",
            ),
            (
                "ProofPortal",
                "Public-facing API emitting proofs with rate-limit and entitlement.",
            ),
            (
                "AuditBundleEnvelope",
                "Signed audit bundle with proof metadata and scope.",
            ),
            ("ForensicReplayKit", "Tool reproducing a proof from raw ledger data."),
            (
                "WitnessLedger",
                "Ledger of external anchor confirmations with independent signers.",
            ),
        ],
    ),
    Track(
        code="EA",
        slug="external-anchors",
        name="External Anchors",
        tagline="Anchor KoreChain roots to Bitcoin, Ethereum, TRON, and recover evidence.",
        anchor_modules=[
            "KoreChain",
            "Bitcoin adapter (Nethereum/NBitcoin variants)",
            "Ethereum adapter (Nethereum)",
            "TRON adapter",
        ],
        doctrinal_pillars=[
            "External chain adapter topology and custody.",
            "Anchor transaction lifecycle — submit, confirm, prove.",
            "Fee market posture and sovereign budget envelope.",
            "Re-org tolerance and confirmation depth discipline.",
            "Chain-specific forensics and evidence retrieval.",
            "Recovery under external network stress.",
        ],
        regulatory_anchors=[
            "FATF Rec 15 (New Technologies)",
            "EU MiCAR (Markets in Crypto-Assets Regulation)",
            "UK FCA Cryptoasset Financial Promotions Regime",
            "MAS PS-N02 (Singapore) DPT guidelines",
            "US FinCEN 31 CFR 1010 (MSB obligations)",
        ],
        concepts=[
            (
                "ExternalAnchorPayload",
                "Chain-specific payload embedding a KoreChain root.",
            ),
            ("ConfirmationDepth", "Sovereign confirmation depth per external chain."),
            ("FeeMarketOracle", "Oracle producing dynamic fee bids per chain."),
            ("ReorgWindow", "Maximum allowed depth for reorganisation tolerance."),
            ("BitcoinOpReturn", "OP_RETURN commitment embedding the KoreChain root."),
            (
                "EthereumAnchorContract",
                "Smart contract holding committed roots with governance.",
            ),
            (
                "TronAnchorTx",
                "TRON transaction carrying anchor payload with governance.",
            ),
            ("AnchorWallet", "Threshold-custody wallet funding external anchors."),
            (
                "EvidenceRecoveryKit",
                "Runbook for reconstructing anchor evidence from raw chain data.",
            ),
            ("AnchorRateLimit", "Sovereign-budget rate limit on anchor transactions."),
            (
                "ExternalChainObserver",
                "Independent external observer co-signing confirmations.",
            ),
            (
                "ForensicLedger",
                "Ledger indexing external anchor transactions per root.",
            ),
            (
                "ChainSelectionMatrix",
                "Matrix governing which chain anchors which asset class.",
            ),
            ("SovereignBudgetBook", "Sovereign treasury book tracking anchor costs."),
            (
                "CrossChainBridgePosture",
                "Posture doc describing bridge relationships with each chain.",
            ),
        ],
    ),
    Track(
        code="BAS",
        slug="bridge-atomic-swap",
        name="Bridge & Atomic Swap",
        tagline="Cross-ledger atomic swaps with sovereign custody binding.",
        anchor_modules=[
            "KoreBridge",
            "KoreVault",
            "KoreChain",
            "KoreNation (corridor plane)",
        ],
        doctrinal_pillars=[
            "HTLC construction and sovereign time-bounds.",
            "Bridge custody keys under threshold cryptography.",
            "Atomic swap lifecycle — propose, fund, claim, refund.",
            "Bridge observability — flows, inventory, drift.",
            "Defence against re-entrancy and partial-swap exploits.",
            "Recovery via SovereignIntervention primitive.",
        ],
        regulatory_anchors=[
            "ISO 20022 asset-tokenisation messaging",
            "FATF Rec 16 Travel Rule (VASP-to-VASP)",
            "MiCAR — CASP requirements for crypto-asset services",
            "MAS PS-N02 DPT and DPT-gateway rules",
            "UK JMLSG guidance on cryptoasset onboarding",
        ],
        concepts=[
            ("HTLC", "Hashed time-locked contract governing an atomic swap."),
            ("SwapProposal", "Originator proposal describing both legs and expiry."),
            (
                "BridgeCustodyKey",
                "Threshold-signed custody key holding bridge inventory.",
            ),
            ("ClaimProofWindow", "Window within which claim proofs must be presented."),
            (
                "ReentrancyGuard",
                "Defence preventing re-entrant claim or refund attempts.",
            ),
            ("SovereignIntervention", "Quorum-gated primitive rescuing stuck swaps."),
            ("BridgeInventory", "Live inventory ledger per asset class and corridor."),
            ("SwapTelemetry", "Telemetry stream exposing bridge health metrics."),
            ("PartialFillBuffer", "Transient buffer holding partially-filled swaps."),
            (
                "FeeRouter",
                "Splits fees across Kore Nation, corridor, and operator accounts.",
            ),
            (
                "BridgeAttestation",
                "Periodic cryptographic attestation of bridge state.",
            ),
            (
                "CorridorWhitelist",
                "Whitelist of permitted bridge corridors per counterparty.",
            ),
            ("SwapRefundPath", "Deterministic refund path if the counterparty fails."),
            ("WitnessCommittee", "Committee validating bridge swap evidence."),
            (
                "BridgeIncidentDossier",
                "Canonical dossier for bridge incidents and resolutions.",
            ),
        ],
    ),
    Track(
        code="MT",
        slug="mesh-transport",
        name="Mesh & Transport",
        tagline="KoreMesh peer-to-peer gossip, transport security, and sovereign routing.",
        anchor_modules=[
            "KoreMesh",
            "KoreChain.Validators (transport)",
            "KoreBridge (mesh transport)",
        ],
        doctrinal_pillars=[
            "Libp2p / gRPC hybrid transport with mTLS.",
            "Gossip discipline — rate, TTL, anti-amplification.",
            "Peer scoring and eviction doctrine.",
            "NAT traversal and sovereign edge ingress.",
            "Transport observability and sovereign routing metrics.",
            "DDoS posture and throttled ingress via KorePulse signals.",
        ],
        regulatory_anchors=[
            "RFC 5246 / RFC 8446 (TLS 1.2 / 1.3)",
            "NIST SP 800-77 Rev 1 (IPsec VPNs)",
            "RFC 9000 (QUIC) — transport-layer multiplexing",
            "ENISA guidelines on secure communications",
            "ISO/IEC 27033 (Network security)",
        ],
        concepts=[
            ("PeerGraph", "Live graph of peers with scores and liveness signals."),
            ("GossipProtocol", "Rate-limited gossip over libp2p/pubsub pattern."),
            ("MTLSHandshake", "Mutual-TLS handshake with sovereign trust anchors."),
            (
                "PeerScoreRubric",
                "Normalised rubric composing latency, drop, and honesty.",
            ),
            ("EvictionPolicy", "Deterministic eviction of misbehaving peers."),
            ("MeshTelemetry", "Telemetry on fanout, latency, and delivery guarantees."),
            ("RouteTable", "Dynamic route table selecting sovereign corridor paths."),
            (
                "IngressThrottle",
                "KorePulse-signal-driven throttle on sovereign ingress.",
            ),
            (
                "DDoSShield",
                "Rate-limiting ingress protection with cryptographic hashing.",
            ),
            (
                "TransportAttestation",
                "Periodic attestation of transport health and peer set.",
            ),
            ("NATTraversalKit", "STUN/TURN-style kit for sovereign edge ingress."),
            ("QuicMultiplexer", "QUIC-based multiplexer for validator duties."),
            ("SessionResumptionCache", "Resumption cache reducing handshake cost."),
            (
                "MeshForensicsKit",
                "Forensic toolkit reconstructing mesh state from traces.",
            ),
            ("CorridorSdn", "Software-defined networking overlay mapping corridors."),
        ],
    ),
]


# ---------------------------------------------------------- Role-family orientation
# Four role families per korenet-certification-roles.md. These are orientation
# modules (institutional onboarding plus role-specific doctrine), not a level-
# ladder track — each family produces one orientation unit.

ROLE_FAMILIES: list[Track] = [
    Track(
        code="TEC",
        slug="technical",
        name="Technical Family",
        tagline="Builds, operates, and evolves KoreNet subsystems under sovereign discipline.",
        anchor_modules=[
            "All core platform, DLT, and observability modules",
        ],
        doctrinal_pillars=[
            "Engineering boundaries — what TEC may author vs. what requires GOV consent.",
            "Deployment entitlements and separation from production approvals.",
            "Incident authoring and evidence discipline.",
            "Sovereign code-review and sign-off cadence.",
            "Postmortem ownership and corrective action doctrine.",
            "Continuous re-attestation with manager + sovereign auditor.",
        ],
        regulatory_anchors=[
            "ISO/IEC 27001 (Information security management)",
            "ISO/IEC 20000-1 (Service management)",
            "NIST SP 800-53 (Security and Privacy Controls)",
            "SOC 2 Type II — Security, Availability, Processing Integrity",
            "BCBS 239 (Risk data aggregation)",
        ],
        concepts=[
            (
                "RoleClaim (TEC)",
                "KoreID JSON claim marking a principal as Technical family.",
            ),
            (
                "ChangeEnvelope",
                "Signed change record covering a code or config change.",
            ),
            (
                "ReviewQuorum",
                "Two-reviewer minimum quorum with sovereign signoff trail.",
            ),
            (
                "DeployEntitlement",
                "Entitlement permitting deploy to a specific sovereign corridor.",
            ),
            (
                "IncidentScribe",
                "Role authoring incident dossiers for a fail-closed halt.",
            ),
            ("OnCallManifest", "Signed manifest enumerating active on-call personas."),
            ("SandboxEnvelope", "Signed sandbox entitlement with scope and expiry."),
            ("BuildProvenance", "Attested build provenance including SBOM and signer."),
            (
                "ReattestationWindow",
                "Monthly re-attestation window for TEC principals.",
            ),
            ("CodeCustodyKey", "Signing key ceremony bound to TEC family members."),
            (
                "ChaosDrillLog",
                "Ledger of chaos drills each TEC engineer has participated in.",
            ),
            (
                "KnownDependencyRegistry",
                "Registry of third-party dependencies and their review status.",
            ),
            (
                "PerformanceBudgetContract",
                "Budget contract binding TEC deliverables to SLOs.",
            ),
            ("ContributorBond", "Bond of Honour extension for TEC contributors."),
            (
                "ArtefactAttestation",
                "Signed attestation of build and deploy artefacts.",
            ),
        ],
        levels=["orientation"],
    ),
    Track(
        code="ADM",
        slug="administrative",
        name="Administrative Family",
        tagline="Runs the sovereign institution — accounts, vendors, treaties, records.",
        anchor_modules=[
            "KoreID (admin plane)",
            "KoreNation (administrative fabric)",
            "KoreVault (records)",
        ],
        doctrinal_pillars=[
            "Records discipline and cryptographic archival.",
            "Vendor onboarding with sovereign entitlement binding.",
            "Treaty administration and counterparty registry.",
            "Separation of duties between ADM and TEC/GOV.",
            "Administrative reporting cadence and audit trail.",
            "Escalation paths to Sovereign Auditor / Bond Court.",
        ],
        regulatory_anchors=[
            "ISO 9001 (Quality management)",
            "ISO 30301 (Records management)",
            "GDPR / POPIA (data protection)",
            "ISO 27005 (Risk management)",
            "BCBS 230 (Operational risk management)",
        ],
        concepts=[
            (
                "RoleClaim (ADM)",
                "KoreID JSON claim marking a principal as Administrative family.",
            ),
            (
                "CounterpartyRegistry",
                "Canonical registry of counterparties with sovereign entitlements.",
            ),
            (
                "TreatyManifest",
                "Signed treaty doc binding a counterparty to the Kore Nation.",
            ),
            (
                "VendorOnboardingDossier",
                "Complete onboarding dossier with KYC/AML, attestations.",
            ),
            ("RecordsLedger", "Long-term cryptographic archive of sovereign records."),
            (
                "AdministrativeReviewQuorum",
                "Quorum of ADM signatories for record actions.",
            ),
            (
                "ConsentRegister",
                "Register of consent events and counterparty signed bonds.",
            ),
            (
                "AdminAttestation",
                "Periodic attestation of ADM principal status and scope.",
            ),
            ("RetentionSchedule", "Records retention schedule by document class."),
            (
                "PrivacyImpactAssessment",
                "PIA attached to any new cross-border dataset.",
            ),
            ("VendorRiskScoring", "Scoring rubric applied to every vendor."),
            (
                "AdminBreakGlass",
                "Break-glass primitive reserved for administrative crises.",
            ),
            (
                "RegulatorRegistry",
                "Registry of regulators, mandates, and contact personas.",
            ),
            ("BondCourtDossier", "Dossier formatted for Bond Court escalation."),
            (
                "AdminReattestation",
                "Quarterly re-attestation cycle for ADM principals.",
            ),
        ],
        levels=["orientation"],
    ),
    Track(
        code="GOV",
        slug="governance",
        name="Governance Family",
        tagline="Sets doctrine, approves sovereign actions, and holds the Bond of Honour.",
        anchor_modules=[
            "KoreNation (governance fabric)",
            "KoreID (governance plane)",
            "Sentinel (enforcement lane)",
        ],
        doctrinal_pillars=[
            "Sovereign doctrine authoring and ratification.",
            "Bond of Honour issuance, retention, and revocation.",
            "Quorum maths for sovereign approvals.",
            "Appeals and Bond Court procedure.",
            "Treaty making with external sovereign partners.",
            "Governance transparency and public ledger posture.",
        ],
        regulatory_anchors=[
            "OECD Principles of Corporate Governance",
            "Basel Committee — Corporate governance principles for banks",
            "ISO 37001 (Anti-bribery management)",
            "ISO 37301 (Compliance management)",
            "UN Convention against Corruption",
        ],
        concepts=[
            (
                "RoleClaim (GOV)",
                "KoreID JSON claim marking a principal as Governance family.",
            ),
            (
                "DoctrineEnvelope",
                "Signed doctrinal document ratified by the governing quorum.",
            ),
            ("SovereignQuorum", "Quorum definition per approval category."),
            ("BondOfHonour", "Sovereign bond document signed by principals."),
            ("AppealDossier", "Bond Court appeal dossier with full evidentiary chain."),
            ("RatificationLedger", "Append-only ledger of doctrinal ratifications."),
            ("TreatyInstrument", "External treaty instrument with counterparty state."),
            ("GovernanceBallot", "Ballot record for sovereign votes."),
            ("RevocationDecree", "Sovereign revocation decree for a principal."),
            (
                "ConsentOfTheGoverned",
                "Recorded consent of the wider sovereign membership.",
            ),
            ("GovernanceTransparencyReport", "Quarterly transparency report pack."),
            (
                "EthicsCommitteeManifest",
                "Signed manifest of ethics committee membership.",
            ),
            (
                "SanctionedActionsLedger",
                "Ledger of sanctioned actions the governance family takes.",
            ),
            ("PublicRecordBundle", "Public record bundle for citizen review."),
            ("SovereignJudgement", "Signed sovereign judgement from the Bond Court."),
        ],
        levels=["orientation"],
    ),
    Track(
        code="OPS",
        slug="operative",
        name="Operative Family",
        tagline="Runs the Kore Nation day-by-day — operators, tellers, officers of the watch.",
        anchor_modules=[
            "KoreNet.API (operations plane)",
            "OmniView",
            "KorePulse",
            "KoreCard (teller operations)",
        ],
        doctrinal_pillars=[
            "Line-operator entitlement and scope.",
            "Shift handover with sovereign witness.",
            "Runbook execution under LICK-signed persona.",
            "Incident first-responder duties.",
            "Teller operations and client-facing conduct.",
            "Watch rotation and fatigue management.",
        ],
        regulatory_anchors=[
            "ISO/IEC 27035 (Incident management)",
            "ISO 22301 (Business continuity management)",
            "ISO 10002 (Customer complaint handling)",
            "FCA / FINRA conduct of business rules",
            "OSH / ILO guidelines on shift work",
        ],
        concepts=[
            (
                "RoleClaim (OPS)",
                "KoreID JSON claim marking a principal as Operative family.",
            ),
            ("ShiftHandoverEnvelope", "Signed handover record with witness persona."),
            (
                "LineRunbookEnvelope",
                "Signed runbook envelope tied to a specific operation.",
            ),
            (
                "FirstResponderDossier",
                "Dossier produced by the first responder to an incident.",
            ),
            (
                "TellerSession",
                "Authorised teller session with customer-facing entitlement.",
            ),
            (
                "WatchRotation",
                "Rotation schedule with fatigue and on-call constraints.",
            ),
            ("EscalationLadder", "Defined ladder — operator → architect → auditor."),
            (
                "OperativeAttestation",
                "Weekly attestation of operative scope and training.",
            ),
            ("BranchLedger", "Ledger of branch-level operative events."),
            (
                "CustomerContactLog",
                "Signed contact log for every customer interaction.",
            ),
            ("FloorManagerManifest", "Manifest of active floor managers on duty."),
            ("OpsBreakGlass", "Break-glass procedure scoped to operational crises."),
            ("OpsReattestation", "Bi-weekly re-attestation cycle for operatives."),
            ("OperationalCapacityBudget", "Per-team operational capacity budget."),
            ("WatchIncidentRegister", "Register of incidents during a watch rotation."),
        ],
        levels=["orientation"],
    ),
]


# ============================================================= Unit registration


@dataclass
class Unit:
    """A single (programme × track × level) course unit."""

    programme: str  # "kore-academy" | "korechain-dlt" | "role-family"
    programme_code: str  # "KA" | "DLT" | "RF"
    track: Track
    level_key: str  # "associate" | "practitioner" | "engineer"
    # Canonical credential code, e.g. "KN-A-CP", "KN-X-DLT-DAP", "KN-RF-TEC".
    credential_code: str
    slug: str  # Short filesystem slug, e.g. "ka-cp-associate".
    reference: str  # Reference number, e.g. "KN-CM-KA-CP-A-001".
    title: str

    @property
    def level(self) -> dict:
        return LEVELS[self.level_key] if self.level_key != "orientation" else {}


def _ka_units() -> list[Unit]:
    units: list[Unit] = []
    for track in KORE_ACADEMY_TRACKS:
        for level_key in track.levels:
            lvl = LEVELS[level_key]
            cred = f"KN-{lvl['code']}-{track.code}"
            slug = f"ka-{track.code.lower()}-{level_key}"
            ref = f"KN-CM-KA-{track.code}-{lvl['code']}-001"
            title = f"Kore Academy — {track.name} — {lvl['name']} ({cred})"
            units.append(
                Unit(
                    programme="kore-academy",
                    programme_code="KA",
                    track=track,
                    level_key=level_key,
                    credential_code=cred,
                    slug=slug,
                    reference=ref,
                    title=title,
                )
            )
    return units


def _dlt_units() -> list[Unit]:
    units: list[Unit] = []
    for track in KORECHAIN_DLT_TRACKS:
        for level_key in track.levels:
            lvl = LEVELS[level_key]
            cred = f"KN-{lvl['code']}-DLT-{track.code}"
            slug = f"dlt-{track.code.lower()}-{level_key}"
            ref = f"KN-CM-DLT-{track.code}-{lvl['code']}-001"
            title = f"KoreChain-DLT — {track.name} — {lvl['name']} ({cred})"
            units.append(
                Unit(
                    programme="korechain-dlt",
                    programme_code="DLT",
                    track=track,
                    level_key=level_key,
                    credential_code=cred,
                    slug=slug,
                    reference=ref,
                    title=title,
                )
            )
    # Sovereign Validator Charter — a stand-alone institutional credential at
    # Architect tier on the Validator Operations track.
    svc_track = next(t for t in KORECHAIN_DLT_TRACKS if t.code == "VO")
    units.append(
        Unit(
            programme="korechain-dlt",
            programme_code="DLT",
            track=svc_track,
            level_key="svc-charter",
            credential_code="KN-SVC",
            slug="dlt-svc-charter",
            reference="KN-CM-DLT-SVC-001",
            title="KoreChain-DLT — Sovereign Validator Charter (KN-SVC)",
        )
    )
    return units


def _role_units() -> list[Unit]:
    units: list[Unit] = []
    for family in ROLE_FAMILIES:
        cred = f"KN-RF-{family.code}"
        slug = f"rf-{family.code.lower()}-orientation"
        ref = f"KN-CM-RF-{family.code}-ORI-001"
        title = f"Role Family — {family.name} — Orientation ({cred})"
        units.append(
            Unit(
                programme="role-family",
                programme_code="RF",
                track=family,
                level_key="orientation",
                credential_code=cred,
                slug=slug,
                reference=ref,
                title=title,
            )
        )
    return units


UNITS: list[Unit] = _ka_units() + _dlt_units() + _role_units()


# ================================================================ Artefact types

ARTEFACTS: list[tuple[str, str, str]] = [
    (
        "01-syllabus",
        "Syllabus",
        "Canonical course definition, learning outcomes, and assessment weighting.",
    ),
    (
        "02-handbook",
        "Student Handbook",
        "Institutional textbook — full expanded treatment, 40–80pp.",
    ),
    (
        "03-lab-runbook",
        "Laboratory Corridor Runbook",
        "Hands-on lab corridor exercises with pass criteria.",
    ),
    (
        "04-mock-exam",
        "Mock Examination Bank",
        "Written examination question bank with model answers.",
    ),
    (
        "05-case-scenarios",
        "Case Defence Scenarios",
        "Viva / case-defence scenarios with rubric.",
    ),
    (
        "06-instructor-guide",
        "Instructor Facilitator Guide",
        "Teaching notes, timing, escalation paths, rubric calibration.",
    ),
]


if __name__ == "__main__":
    # Self-check: print the unit roster.
    print(f"Total units: {len(UNITS)}")
    by_prog: dict[str, int] = {}
    for u in UNITS:
        by_prog[u.programme] = by_prog.get(u.programme, 0) + 1
    for k, v in by_prog.items():
        print(f"  {k}: {v}")
    print(f"Total artefacts per unit: {len(ARTEFACTS)}")
    print(f"Grand total PDFs: {len(UNITS) * len(ARTEFACTS)}")
