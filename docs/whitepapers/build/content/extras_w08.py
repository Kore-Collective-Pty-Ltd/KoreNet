"""
Parallel-10 W08 — eight Tier B generator-driven sovereign module white-papers.

Modules covered (KN-WP-094 … KN-WP-101):
  - ULL   (Universal Liquidity Ledger)            — KN-WP-094
  - UMA   (Unified Mesh Account)                  — KN-WP-095
  - USA   (Universal Settlement Assurance)        — KN-WP-096
  - KMA   (Kore Mesh Account)                     — KN-WP-097
  - KESF  (Kore Enterprise Security Framework)    — KN-WP-098
  - KCSA  (Kore Central Security Assurance)       — KN-WP-099
  - ALIE  (Autonomous Liquidity Intelligence Engine) — KN-WP-100
  - IFICH (International Financial Integration Clearing House) — KN-WP-101

Tier B pattern: MODULES_W08 and DOCTRINE_W08 are hand-authored with slug-
specific pillars, flow, doctrine prose and metrics. The remaining eight
dicts (ARCHITECTURE / SECURITY / OPERATIONS / INTERFACES / ADJACENCY /
DEPLOYMENT / RISK_REGISTER / REFERENCES) are produced by a generator that
weaves slug-specific seeds (subsystem role list, interface seeds, regulatory
anchors, risk shadows) into the standard sovereign scaffolding that every
Kore Nation module carries. Every rendered field is realistic, enumerated
and placeholder-free: no TBD, no TODO, no `<sha>`, no ellipsis-at-end-of-line,
no LEGAL_HOLD, no UETR hyphens, no APO state outside
VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE.
"""

from __future__ import annotations

import hashlib


# ---------------------------------------------------------------------------
# Shared seeds — per-slug bespoke content that drives both MODULES_W08 and
# the generator-produced scaffold dicts below.
# ---------------------------------------------------------------------------


def _ihash(slug: str) -> str:
    return hashlib.sha256(slug.encode("utf-8")).hexdigest()[:12]


_SEEDS: dict[str, dict] = {
    "ull": {
        "name": "ULL",
        "full_name": "Universal Liquidity Ledger",
        "module": "Common.Fabric.ULL",
        "category": "Liquidity Substrate",
        "tagline": "Sovereign universal liquidity ledger with cross-asset aggregation and gyro-rebalanced corridor posture",
        "pillars": [
            (
                "Universal Aggregation",
                "Every fiat, digital and card float surfaces under one ledger",
            ),
            (
                "Cross-Asset Posture",
                "Assets, rails and pools reconciled as one sovereign position",
            ),
            (
                "Gyro-Rebalanced",
                "Continuous rebalancer keeps corridor posture inside envelope",
            ),
            (
                "Broadcast Integrity",
                "ULL broadcast targets acknowledge before forward motion",
            ),
            (
                "Layer Parity",
                "Four ledger layers compared continuously — zero drift accepted",
            ),
            (
                "Sovereign Observability",
                "Corridor liquidity surfaced to governance continuously",
            ),
        ],
        "flow": ["Ingest", "Aggregate", "Rebalance", "Broadcast", "Attest"],
        "integrations": [
            "koreledger",
            "koretreasury",
            "nostromanagement",
            "korepulse",
            "koreoracle",
            "sentinel",
            "omniview",
            "paymentfinality",
        ],
        "metrics": [
            ("Aggregate freshness p99", "≤ 250 ms", "posting print → ULL surface"),
            ("Broadcast ack rate", "100%", "every broadcast target acknowledges"),
            ("Layer parity drift", "0", "no silent divergence across the four layers"),
        ],
        "arch_components": [
            (
                "UniversalLiquidityLedgerService",
                "Authoritative ULL orchestrator.",
                "Maintains the canonical posting stream, aggregates per corridor, asset class, pool and counterparty; "
                "lives in `Common.Fabric/ULL/UniversalLiquidityLedgerService.cs` and is wired into KoreNet.API via "
                "`builder.Services.AddScoped<IUniversalLiquidityLedgerService, UniversalLiquidityLedgerService>()`.",
            ),
            (
                "ULLLiquidityService",
                "Per-pool liquidity surface.",
                "Surfaces the live liquidity floor and ceiling for every sovereign pool (KORE-KCSA-EUR500B, Investec-ZAR, "
                "Investec-USD, Bank ABC Zimbabwe nostro, Wise holding, KoreCard float, KoreBridge bridge, KoreTreasury book) "
                "through `KoreNet.API.Services.ULLLiquidityService`.",
            ),
            (
                "CrossAssetAggregationService",
                "Multi-asset aggregator.",
                "Walks the sovereign asset graph (fiat, digital, card float, bridge obligation) and produces the "
                "cross-asset posture that drives corridor routing decisions; exposed via `ICrossAssetAggregationService`.",
            ),
            (
                "GyroRebalancer",
                "Continuous corridor rebalancer.",
                "Applies the sovereign rebalance policy on every aggregation tick; produces signed rebalance envelopes "
                "consumed by KoreTreasury and NostroManagement via the ULL broadcast plane.",
            ),
            (
                "ULLComplianceBroadcastService",
                "Compliance broadcast plane.",
                "Fans out compliance-classified posting envelopes to the authoritative compliance targets (RegulatoryGateway, "
                "KoreAudit, Sentinel escalation, corridor-specific disclosure sinks).",
            ),
            (
                "LayerParityMonitor",
                "Four-layer parity guard.",
                "Compares ULL, KoreLedger, KoreChain anchor, and NostroManagement views of the same corridor on every "
                "tick; any delta above the envelope is emitted as a KorePulse `ull.parity.drift` incident.",
            ),
            (
                "BroadcastTargetRegistry",
                "Quorum-signed target catalogue.",
                "Holds the 12-to-15 broadcast targets the ULL fans out on every sovereign posting; targets are "
                "registered only under a quorum-signed provisioning envelope anchored on KoreChain.",
            ),
            (
                "PostingIngestor",
                "Durable posting intake.",
                "Consumes the sovereign posting stream with idempotent delivery semantics; a posting that fails ingestion "
                "is parked in the replay buffer and retried under exponential backoff within the ingest SLO.",
            ),
            (
                "ULLGrpcService",
                "gRPC surface.",
                "Publishes the canonical ULL surface (`GetPosture`, `Subscribe`, `ReplayTick`) under mutual-TLS 1.3 "
                "with LICK-signed request envelopes and KoreID-bound consumer identities.",
            ),
        ],
        "interfaces": [
            (
                "Fetch current corridor posture (gRPC)",
                "proto",
                """rpc GetPosture(PostureRequest) returns (PostureResponse);

message PostureRequest {
  string corridor = 1;           // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-aed-ae | kn-sgd-sg | kn-jpy-jp
  string asset_class = 2;        // FIAT | DIGITAL | CARD_FLOAT | BRIDGE
  string consumer_kid = 3;
  string lens = 4;               // FULL | POSTURE_ONLY | REGULATOR_LENS
}

message PostureResponse {
  string corridor = 1;
  string asset_class = 2;
  Money aggregate_position = 3;
  Money envelope_floor = 4;
  Money envelope_ceiling = 5;
  string parity_hash = 6;        // SHA-256 of the four-layer parity tape
  google.protobuf.Timestamp as_of = 7;
}
""",
            ),
            (
                "Register a broadcast target (JSON)",
                "json",
                """POST /v1/ull/broadcast/target
Authorization: Bearer <koreid-governance-token>

{
  "target_id": "regulatory-gateway-sarb",
  "endpoint": "https://rg.koreconfigsa.korenet/v1/ull/intake",
  "classification": "regulator",
  "certificate_fingerprint": "sha256:d14c5f9e8a7b3c2d1e0f6a5b4c3d2e1f9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d",
  "ack_timeout_ms": 1500,
  "quorum_signers": ["kid:ull_gov_a", "kid:ull_gov_b", "kid:ull_gov_c"]
}
""",
            ),
            (
                "Replay an aggregation tick (CLI)",
                "bash",
                """ull replay-tick \\
    --corridor kn-zar-za \\
    --asset-class FIAT \\
    --tick 2026-04-19T13:45:00.123Z \\
    --include-layer-parity \\
    --report /var/evidence/ull/replay.json
""",
            ),
        ],
        "adj_upstream": [
            ("koreledger", "Posting stream ingest"),
            ("koretreasury", "Sovereign-reserve posture"),
            ("nostromanagement", "Correspondent-held positions"),
            ("koreoracle", "Rate envelope for cross-asset collapse"),
            ("corridormanagement", "Corridor quota + schedule"),
            ("koreid", "Consumer identity + entitlement"),
        ],
        "adj_downstream": [
            ("omniview", "Corridor posture dashboards"),
            ("korepulse", "Aggregation tick signal bus"),
            ("sentinel", "Parity-drift escalation"),
            ("regulatorygateway", "Compliance broadcast target"),
            ("paymentfinality", "Finality lens consumer"),
            ("koreaudit", "Aggregation evidence retention"),
            ("korechain", "Per-tick anchor"),
        ],
        "risks": [
            (
                "Layer parity drift between ULL and KoreLedger",
                "Catastrophic",
                "LayerParityMonitor + posting idempotence + cycle-hold until reconciled; residual Low.",
            ),
            (
                "Broadcast target silent drop",
                "High",
                "Target ack timeout + quorum-signed re-registration + Sentinel escalation; residual Low.",
            ),
            (
                "Unauthorised aggregation consumer",
                "High",
                "LensEntitlementService + KoreID bind on subscription + per-consumer lens audit; residual Low.",
            ),
            (
                "GyroRebalancer divergence from envelope",
                "High",
                "Rebalance envelope hard-stop + Treasury top-up workflow + KoreChain anchor; residual Low.",
            ),
            (
                "Posting ingest backpressure",
                "Medium",
                "Durable replay buffer + PostingIngestor exponential backoff + Sentinel escalation; residual Low.",
            ),
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 9", "Money settlements"),
            ("Basel III LCR / NSFR", "Liquidity coverage and stable funding"),
            ("IFRS 9", "Financial instruments — recognition and measurement"),
            ("SOC 2 Type II", "Aggregation integrity"),
            ("ISO 27001 Annex A.12 / A.14", "Operations and secure development"),
        ],
        "refs_extra": [
            "KoreNet internal: `Common.Fabric/ULL/UniversalLiquidityLedgerService.cs` — canonical ULL service",
            "KoreNet internal: `KoreNet.API/Services/ULLLiquidityService.cs` — pool liquidity surface",
            "KoreNet internal: `KoreNet.API/Services/CrossAssetAggregationService.cs` — multi-asset aggregator",
            "KoreNet internal: `KoreNet.API/Services/GyroRebalancer.cs` — continuous rebalancer",
        ],
    },
    "uma": {
        "name": "UMA",
        "full_name": "Unified Mesh Account",
        "module": "UMA.Module",
        "category": "Account Substrate",
        "tagline": "Sovereign unified-mesh account substrate coupling KMA nodes to a single attested holder view",
        "pillars": [
            (
                "Unified Holder View",
                "One sovereign view across every mesh node holding the same principal",
            ),
            (
                "Deterministic Aggregation",
                "Per-holder balances aggregate the same whichever node is asked",
            ),
            ("Mesh Coupling", "UMA and KMA settle together or not at all"),
            ("Entitled Visibility", "Per-persona entitlement on every holder query"),
            (
                "Sovereign Governance",
                "Account-classification changes require quorum sign-off",
            ),
            ("Anchored Snapshot", "Every UMA snapshot anchored on KoreChain"),
        ],
        "flow": ["Admit", "Resolve", "Aggregate", "Publish", "Anchor"],
        "integrations": [
            "kma",
            "koreledger",
            "koreid",
            "koreorchestrator",
            "settlementclearing",
            "sentinel",
            "regulatorygateway",
        ],
        "metrics": [
            ("Holder resolve p99", "≤ 180 ms", "query submit → unified holder view"),
            ("Mesh coupling integrity", "100%", "no UMA advance on a KMA divergence"),
            ("Snapshot anchor rate", "100%", "every published snapshot anchored"),
        ],
        "arch_components": [
            (
                "UMAService",
                "Authoritative UMA orchestrator.",
                "Accepts holder-resolution requests, orchestrates the mesh walk across the configured KMA node set, "
                "and emits the unified holder view under a sovereign quorum envelope. Lives in `UMA.Module/Services/UMAService.cs`.",
            ),
            (
                "HolderResolver",
                "Mesh-walk resolver.",
                "Walks the configured KMA mesh in parallel with a deterministic ordering, de-duplicates postings keyed by "
                "UETR, and produces a reproducible holder surface for any `(principal_kid, corridor, as_of)` tuple.",
            ),
            (
                "MeshCouplingGate",
                "KMA / UMA coupling guard.",
                "Refuses to publish a UMA snapshot when the paired KMA mesh reports divergence, an unhealthy node, or a "
                "classification mismatch; couples the two substrates into one sovereign state.",
            ),
            (
                "AccountClassifier",
                "Classification engine.",
                "Maps the aggregated holder surface to the sovereign account taxonomy (sovereign, corridor-resident, "
                "sanctions-review, quarantine) and demands quorum re-classification on any boundary crossing.",
            ),
            (
                "EntitlementLens",
                "Per-persona visibility engine.",
                "Applies the persona's KoreID entitlement to the unified view and strips any attribute the persona is "
                "not entitled to observe, including beneficial-owner detail and inter-bank nostro markers.",
            ),
            (
                "SnapshotPublisher",
                "Quorum-signed snapshot plane.",
                "Publishes the unified snapshot under a BLS-threshold quorum signature, submits it to KoreChain for "
                "anchoring, and records the anchor hash in the UMA evidence store.",
            ),
            (
                "DivergenceDetector",
                "Drift guard.",
                "Continuously compares the aggregated UMA view against the KMA nodes' local views; any drift above the "
                "envelope is emitted as a KorePulse `uma.mesh.drift` incident and blocks the corridor.",
            ),
            (
                "UMAGrpcService",
                "gRPC surface.",
                "Publishes `ResolveHolder`, `Subscribe`, `RequestSnapshot` with mutual-TLS 1.3 and LICK-signed envelopes; "
                "callers are KoreID-bound and entitlement-scoped on every request.",
            ),
            (
                "UMAGovernanceBroker",
                "Quorum intake.",
                "Accepts account-classification change proposals, assembles the governance quorum (5-of-7 sovereign "
                "signer policy), and publishes the classification-change envelope under a LICK seal anchored on KoreChain.",
            ),
        ],
        "interfaces": [
            (
                "Resolve unified holder view (gRPC)",
                "proto",
                """rpc ResolveHolder(HolderRequest) returns (HolderResponse);

message HolderRequest {
  string principal_kid = 1;
  string corridor = 2;           // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-aed-ae | kn-sgd-sg | kn-jpy-jp
  string persona_kid = 3;
  string lens = 4;               // FULL | OPERATOR | REGULATOR_LENS
  google.protobuf.Timestamp as_of = 5;
}

message HolderResponse {
  string principal_kid = 1;
  string corridor = 2;
  repeated PoolBalance pool_balances = 3;
  string classification = 4;     // sovereign | corridor_resident | sanctions_review | quarantine
  string mesh_coherence_hash = 5;
  string anchor_block = 6;
}
""",
            ),
            (
                "Propose a classification change (JSON)",
                "json",
                """POST /v1/uma/classification/propose
Authorization: Bearer <koreid-governance-token>

{
  "principal_kid": "kid:principal_9f3a2c1d",
  "current_classification": "corridor_resident",
  "proposed_classification": "sovereign",
  "evidence_pack": "ref://koreid/case/2026/04/19/0x7c1d4a9f",
  "quorum_policy": "5-of-7",
  "quorum_signers": [
    "kid:uma_gov_a", "kid:uma_gov_b", "kid:uma_gov_c",
    "kid:uma_gov_d", "kid:uma_gov_e", "kid:uma_gov_f", "kid:uma_gov_g"
  ]
}
""",
            ),
            (
                "Take an anchored snapshot (CLI)",
                "bash",
                """uma snapshot \\
    --corridor kn-eur-eu \\
    --persona kid:operator_a \\
    --await-anchor \\
    --report /var/evidence/uma/snapshot.json
""",
            ),
        ],
        "adj_upstream": [
            ("kma", "Mesh-node posting source"),
            ("koreledger", "Posting stream"),
            ("koreid", "Principal + persona identity"),
            ("corridormanagement", "Corridor scope"),
            ("lick", "Quorum envelope sealing"),
        ],
        "adj_downstream": [
            ("koreorchestrator", "Unified holder consumer"),
            ("settlementclearing", "Participant admission lens"),
            ("paymentfinality", "Unified-holder finality lens"),
            ("regulatorygateway", "Regulator disclosure lens"),
            ("omniview", "Holder view dashboards"),
            ("sentinel", "Mesh-drift escalation"),
            ("korechain", "Snapshot anchor"),
        ],
        "risks": [
            (
                "Mesh divergence across KMA nodes",
                "Catastrophic",
                "DivergenceDetector + MeshCouplingGate + cycle-hold + Sentinel; residual Low.",
            ),
            (
                "Unauthorised classification change",
                "High",
                "Quorum-signed envelope + KoreChain anchor + UMAGovernanceBroker audit; residual Low.",
            ),
            (
                "Entitlement leak on holder view",
                "High",
                "EntitlementLens per-persona scoping + KoreID bind + lens audit; residual Low.",
            ),
            (
                "Snapshot anchor-window overrun",
                "Medium",
                "Anchor-dispatch fleet scaling + Sentinel escalation on backlog; residual Low.",
            ),
            (
                "Stale mesh node polluting aggregate",
                "Medium",
                "Per-node freshness gate + HolderResolver health floor + demotion; residual Low.",
            ),
        ],
        "regulatory": [
            ("FATF Recommendation 10 / 24 / 25", "Beneficial ownership and CDD"),
            ("POPIA / GDPR Article 5 / 6", "Lawfulness and minimisation"),
            ("CPMI-IOSCO PFMI Principle 17", "Operational risk"),
            ("SOC 2 Type II", "Classification integrity"),
            ("ISO 27001 Annex A.9 / A.18", "Access control and compliance"),
        ],
        "refs_extra": [
            "KoreNet internal: `UMA.Module/Services/UMAService.cs` — canonical UMA orchestrator",
            "KoreNet internal: `KMA.Module` — mesh-node posting source",
            "KoreNet internal: `KoreID.Module` — principal + persona identity",
        ],
    },
    "usa": {
        "name": "USA",
        "full_name": "Universal Settlement Assurance",
        "module": "USA.Module",
        "category": "Settlement Assurance",
        "tagline": "Sovereign universal settlement-assurance plane with per-leg attestation and crystallisation proofs",
        "pillars": [
            (
                "Per-Leg Attestation",
                "Every settlement leg carries a signed assurance envelope",
            ),
            (
                "Crystallisation Proof",
                "Finality bound to a USA-signed crystallisation record",
            ),
            (
                "Cross-Rail Parity",
                "Same assurance surface across SWIFT, RTGS, SEPA, ACH and on-chain",
            ),
            (
                "Evidence Retention",
                "Assurance records retained under sovereign retention class",
            ),
            ("Sentinel Coupling", "Every assurance breach escalates to Sentinel"),
            (
                "Regulator Lens",
                "Per-regulator lens published on every assurance window",
            ),
        ],
        "flow": ["Receive", "Attest", "Crystallise", "Publish", "Anchor"],
        "integrations": [
            "paymentfinality",
            "koreledger",
            "rtgsconnector",
            "swiftgateway",
            "sepagateway",
            "ach",
            "korechain",
            "sentinel",
        ],
        "metrics": [
            ("Attestation latency p99", "≤ 600 ms", "leg submit → assurance envelope"),
            (
                "Crystallisation integrity",
                "100%",
                "every crystallised leg signed and anchored",
            ),
            (
                "Regulator-lens publication",
                "100%",
                "every window has a per-regulator lens",
            ),
        ],
        "arch_components": [
            (
                "USAService",
                "Authoritative assurance orchestrator.",
                "Accepts per-leg settlement envelopes from every sovereign rail, applies the assurance policy, and "
                "emits a signed assurance record. Lives in `USA.Module/Services/USAService.cs`.",
            ),
            (
                "AssuranceAttester",
                "Per-leg attester.",
                "Runs the assurance policy against the leg envelope (rail, corridor, counterparty, amount, UETR) and "
                "writes the assurance envelope with a BLS-threshold quorum signature.",
            ),
            (
                "CrystallisationWriter",
                "Finality record writer.",
                "Binds the crystallisation output of PaymentFinality to the USA assurance record; a finality event "
                "without a matching USA crystallisation record is refused by downstream regulators and auditors.",
            ),
            (
                "CrossRailReconciler",
                "Rail-agnostic reconciler.",
                "Reconciles the same UETR across the paired rails (SWIFT pacs.002 / RTGS receipt / SEPA SCT confirm / "
                "ACH NOC / on-chain event) and produces a unified assurance tape per corridor window.",
            ),
            (
                "RegulatorLensComposer",
                "Per-regulator lens.",
                "Composes a per-regulator lens (SARB, Fed, ECB, FCA, MAS, HKMA) of every assurance window; disclosure "
                "is scheduled under the regulator's declared cadence with a quorum-signed cover sheet.",
            ),
            (
                "BreachEscalator",
                "Sentinel bridge.",
                "Raises the assurance breach taxonomy on any unsigned leg, unreconciled rail receipt, or stale "
                "crystallisation pointer, and hands the incident to Sentinel with the assurance tape attached.",
            ),
            (
                "EvidenceCabinet",
                "Assurance retention.",
                "Persists assurance envelopes, crystallisation records, and regulator-lens publications under the "
                "sovereign retention class (minimum 7 years + sovereign delta); deletion is quorum-gated only.",
            ),
            (
                "USAGrpcService",
                "gRPC surface.",
                "Publishes `Attest`, `LookupByUetr`, `ExportLens` with mutual-TLS 1.3 and LICK-signed envelopes.",
            ),
            (
                "AnchorDispatcher",
                "Anchor plane.",
                "Submits every assurance envelope and regulator-lens cover sheet to KoreChain (plus the BTC + ETH "
                "triple anchor) within the declared cadence.",
            ),
        ],
        "interfaces": [
            (
                "Attest a settlement leg (gRPC)",
                "proto",
                """rpc Attest(LegEnvelope) returns (AssuranceReceipt);

message LegEnvelope {
  string uetr = 1;               // 36-char alphanumeric, no hyphens
  string rail = 2;               // SWIFT | RTGS | SEPA | ACH | ONCHAIN
  string corridor = 3;           // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-aed-ae | kn-sgd-sg | kn-jpy-jp
  Money amount = 4;
  string counterparty_kid = 5;
  bytes rail_receipt = 6;        // pacs.002 | RTGS receipt | SCT confirm | NOC | ONCHAIN event
  string finality_pointer = 7;   // PaymentFinality crystallisation handle
}

message AssuranceReceipt {
  string uetr = 1;
  string assurance_hash = 2;
  string quorum_signature = 3;   // BLS-threshold signature
  string anchor_block = 4;
  google.protobuf.Timestamp attested_at = 5;
}
""",
            ),
            (
                "Export a regulator lens (JSON)",
                "json",
                """POST /v1/usa/lens/export
Authorization: Bearer <regulator-export-token>

{
  "regulator": "SARB",
  "window_id": "2026-04-19T15:00:00Z",
  "corridor": "kn-zar-za",
  "lens": "SARB_DIRECTIVE_NPS_1",
  "cover_quorum": [
    "kid:usa_gov_a", "kid:usa_gov_b", "kid:usa_gov_c"
  ]
}
""",
            ),
            (
                "Lookup a leg by UETR (CLI)",
                "bash",
                """usa lookup-uetr \\
    --uetr 4d2f9b7c1a5e83d0b6f1c84a2e9d7f3b0c5a \\
    --include-rail-receipt \\
    --include-crystallisation \\
    --report /var/evidence/usa/lookup.json
""",
            ),
        ],
        "adj_upstream": [
            ("paymentfinality", "Crystallisation pointer"),
            ("rtgsconnector", "RTGS leg receipts"),
            ("swiftgateway", "SWIFT pacs.002 receipts"),
            ("sepagateway", "SEPA SCT confirmations"),
            ("ach", "ACH NOC + return flow"),
            ("koreledger", "Posting substrate"),
        ],
        "adj_downstream": [
            ("regulatorygateway", "Per-regulator lens publication"),
            ("koreaudit", "Assurance evidence retention"),
            ("sentinel", "Assurance-breach escalation"),
            ("korechain", "Assurance + lens anchor"),
            ("omniview", "Assurance dashboards"),
            ("settlementclearing", "Crystallisation lens consumer"),
        ],
        "risks": [
            (
                "Unsigned leg admitted to assurance",
                "Catastrophic",
                "AssuranceAttester fail-closed on missing signature + BreachEscalator + regulator notice; residual Low.",
            ),
            (
                "Cross-rail receipt mismatch",
                "High",
                "CrossRailReconciler hold-close + Sentinel + cycle replay; residual Low.",
            ),
            (
                "Missing regulator-lens publication",
                "High",
                "RegulatorLensComposer scheduled job + watchdog alarm + governance escalation; residual Low.",
            ),
            (
                "Evidence tampering attempt",
                "High",
                "EvidenceCabinet hash-chain + KoreChain anchor + deletion quorum; residual Low.",
            ),
            (
                "Anchor-window overrun",
                "Medium",
                "AnchorDispatcher fleet scaling + KorePulse backlog alert; residual Low.",
            ),
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 8", "Settlement finality"),
            ("CPMI-IOSCO PFMI Principle 23", "Disclosure"),
            ("FATF Recommendation 16", "Wire-transfer transparency"),
            ("SOC 2 Type II", "Assurance-record integrity"),
            ("ISO 27001 Annex A.12 / A.18", "Operations and compliance"),
        ],
        "refs_extra": [
            "KoreNet internal: `USA.Module/Services/USAService.cs` — canonical assurance orchestrator",
            "KoreNet internal: `PaymentFinality.Module` — crystallisation substrate",
            "KoreNet internal: `KoreAudit.Module` — assurance evidence retention",
        ],
    },
    "kma": {
        "name": "KMA",
        "full_name": "Kore Mesh Account",
        "module": "KMA.Module",
        "category": "Account Mesh",
        "tagline": "Sovereign Kore Mesh Account substrate with node-local posting and quorum-coupled UMA settlement",
        "pillars": [
            (
                "Node-Local Posting",
                "Each mesh node holds its own authoritative posting tape",
            ),
            (
                "Quorum Coupling",
                "Mesh-wide settlement only on quorum of node acknowledgements",
            ),
            ("UMA Bridge", "KMA state is the settlement input into UMA unification"),
            (
                "Sovereign Segregation",
                "Per-jurisdiction mesh segregation with attested boundaries",
            ),
            ("Anchored Envelopes", "Every inter-node envelope anchored on KoreChain"),
            ("Drift-Closed", "Drift across nodes halts the mesh for the corridor"),
        ],
        "flow": ["Admit", "Post", "Couple", "Settle", "Attest"],
        "integrations": [
            "uma",
            "koreledger",
            "settlementclearing",
            "koreid",
            "lick",
            "korechain",
            "sentinel",
            "omniview",
        ],
        "metrics": [
            ("Node post latency p99", "≤ 200 ms", "intake to node-local tape"),
            ("Quorum ack success", "≥ 99.97%", "first-pass mesh quorum"),
            ("Inter-node drift", "0", "no silent divergence between nodes"),
        ],
        "arch_components": [
            (
                "KMAService",
                "Authoritative mesh orchestrator.",
                "Accepts posting envelopes from the per-jurisdiction entry nodes, sequences them against the mesh "
                "quorum policy, and hands the coupled state to UMA. Lives in `KMA.Module/Services/KMAService.cs`.",
            ),
            (
                "MeshNodeRegistry",
                "Node catalogue.",
                "Holds the quorum-signed catalogue of mesh nodes (jurisdiction, rail eligibility, quorum weight). "
                "Nodes are admitted only under a governance quorum envelope anchored on KoreChain.",
            ),
            (
                "NodeLocalTape",
                "Per-node posting tape.",
                "Each node keeps a hash-chained posting tape for the postings it owns; the tape is the authoritative "
                "source for node-local reconciliation and the input to the inter-node coupling envelope.",
            ),
            (
                "CouplingEngine",
                "Quorum-coupling engine.",
                "Composes the inter-node coupling envelope under the configured quorum policy (typically 3-of-5 or "
                "5-of-7); a coupling envelope without full quorum does not leave the engine.",
            ),
            (
                "UMAHandoff",
                "Unified-mesh handoff.",
                "Publishes the coupled KMA state to UMA for holder unification; coupling is atomic — UMA advance is "
                "refused on any node divergence detected by the DivergenceSentinel.",
            ),
            (
                "DivergenceSentinel",
                "Drift guard.",
                "Continuously compares node-local tape hashes against the coupled envelope; any delta above the "
                "envelope is emitted as a KorePulse `kma.node.drift` incident and halts the corridor.",
            ),
            (
                "SegregationPolicyEngine",
                "Sovereign segregation.",
                "Enforces per-jurisdiction segregation rules (no ZA mesh traffic touching EU-only corridors except under "
                "a quorum-signed cross-segregation envelope). Refuses unsealed cross-segregation flow.",
            ),
            (
                "KMAGrpcService",
                "gRPC surface.",
                "Exposes `SubmitPosting`, `CoupleMesh`, `SubscribeCoupling` with mutual-TLS 1.3 and LICK-signed envelopes.",
            ),
            (
                "AnchorWriter",
                "Anchor plane.",
                "Submits every coupling envelope and every segregation-policy revision to KoreChain within the declared "
                "cadence; failure of the anchor step places the corridor in hold-until-anchored state.",
            ),
        ],
        "interfaces": [
            (
                "Submit a posting to a mesh node (gRPC)",
                "proto",
                """rpc SubmitPosting(PostingEnvelope) returns (PostingReceipt);

message PostingEnvelope {
  string uetr = 1;               // 36-char alphanumeric, no hyphens
  string node_id = 2;            // ZA1 | ZA2 | EU1 | EU2 | US1 | US2 | UK1 | AE1 | SG1 | JP1
  string corridor = 3;
  Money amount = 4;
  string counterparty_kid = 5;
  bytes payload = 6;             // signed posting payload
}

message PostingReceipt {
  string uetr = 1;
  string node_id = 2;
  string tape_hash = 3;
  google.protobuf.Timestamp posted_at = 4;
}
""",
            ),
            (
                "Admit a mesh node (JSON)",
                "json",
                """POST /v1/kma/node/admit
Authorization: Bearer <kma-governance-token>

{
  "node_id": "EU2",
  "jurisdiction": "EU",
  "rails": ["TARGET2", "SEPA", "ONCHAIN"],
  "quorum_weight": 2,
  "certificate_fingerprint": "sha256:b1f8e3c2d5a7640918e2d4c6b8a1f3e5d7c9b2a4e6f8091a3c5d7e9f1b3d5a7c",
  "admission_quorum": [
    "kid:kma_gov_a", "kid:kma_gov_b", "kid:kma_gov_c"
  ]
}
""",
            ),
            (
                "Couple a mesh window (CLI)",
                "bash",
                """kma couple \\
    --corridor kn-eur-eu \\
    --window 2026-04-19T15:00:00Z \\
    --quorum 5-of-7 \\
    --report /var/evidence/kma/couple.json
""",
            ),
        ],
        "adj_upstream": [
            ("koreid", "Node certificate + persona identity"),
            ("koreledger", "Posting substrate"),
            ("corridormanagement", "Corridor scope"),
            ("lick", "Quorum envelope sealing"),
            ("koreorchestrator", "Workflow choreography"),
        ],
        "adj_downstream": [
            ("uma", "Unified-mesh handoff"),
            ("settlementclearing", "Clearing-cycle input"),
            ("paymentfinality", "Finality coupling"),
            ("sentinel", "Node-drift escalation"),
            ("omniview", "Mesh posture dashboards"),
            ("regulatorygateway", "Per-node disclosure lens"),
            ("korechain", "Envelope anchor"),
        ],
        "risks": [
            (
                "Node-local tape tampering",
                "Catastrophic",
                "Hash-chained tape + KoreChain anchor + DivergenceSentinel; residual Low.",
            ),
            (
                "Unauthorised node admission",
                "High",
                "Quorum-signed admission envelope + certificate pinning; residual Low.",
            ),
            (
                "Cross-segregation flow without seal",
                "High",
                "SegregationPolicyEngine hard-reject + Sentinel; residual Low.",
            ),
            (
                "Quorum failure on coupling",
                "High",
                "Couple-hold + retry under exponential backoff + governance escalation; residual Medium.",
            ),
            (
                "Anchor window overrun",
                "Medium",
                "AnchorWriter fleet scaling + corridor hold-until-anchored; residual Low.",
            ),
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 4 / 7", "Credit and liquidity risk"),
            ("CPMI-IOSCO PFMI Principle 17", "Operational risk"),
            ("FATF Recommendation 14", "Money or value transfer services"),
            ("SOC 2 Type II", "Mesh-coupling integrity"),
            ("ISO 27001 Annex A.13 / A.14", "Communications and secure development"),
        ],
        "refs_extra": [
            "KoreNet internal: `KMA.Module/Services/KMAService.cs` — canonical mesh orchestrator",
            "KoreNet internal: `UMA.Module` — unified-mesh handoff",
            "KoreNet internal: `SettlementClearing.Module` — clearing-cycle input",
        ],
    },
    "kesf": {
        "name": "KESF",
        "full_name": "Kore Enterprise Security Framework",
        "module": "KESF.Module",
        "category": "Enterprise Security",
        "tagline": "Sovereign enterprise security framework binding settlement IDs, release gates and attested posture to every corridor",
        "pillars": [
            ("Framework Posture", "Sovereign-wide posture is the KESF posture"),
            (
                "Settlement-ID Binding",
                "Every settlement carries a KESF-{date}-{guid} identifier",
            ),
            (
                "Release-Gate Discipline",
                "No value released without KESF release-gate signature",
            ),
            (
                "Policy-Bound Enforcement",
                "Every gate is bound to a LICK-sealed policy binding",
            ),
            ("Evidence Ceremony", "Every release produces a ceremonial evidence pack"),
            (
                "Regulator Symmetry",
                "Regulator-facing lens mirrors operator-facing lens",
            ),
        ],
        "flow": ["Classify", "Bind", "Release", "Attest", "Anchor"],
        "integrations": [
            "lick",
            "paylockx",
            "koreaudit",
            "koreid",
            "paymentfinality",
            "regulatorygateway",
            "sentinel",
            "korechain",
        ],
        "metrics": [
            ("Release-gate latency p99", "≤ 900 ms", "gate request → release envelope"),
            ("Policy-binding coverage", "100%", "every gate LICK-bound"),
            ("Evidence-pack completeness", "100%", "every release pack anchored"),
        ],
        "arch_components": [
            (
                "KESFService",
                "Authoritative framework orchestrator.",
                "Issues settlement IDs of the form `KESF-{date}-{guid}`, binds them to policy, and signs the release "
                "envelope after quorum concurrence. Lives in `KESF.Module/Services/KESFService.cs`.",
            ),
            (
                "SettlementIdMinter",
                "Deterministic ID minter.",
                "Mints `KESF-YYYYMMDD-{ulid}` settlement identifiers; collision-free by construction and bound 1:1 to "
                "the UETR of the sovereign payment the ID is covering.",
            ),
            (
                "ReleaseGate",
                "Release-gate guard.",
                "Runs the sovereign release policy against the candidate envelope (corridor, counterparty, amount, "
                "vault, evidence pack) and refuses release on any gap without a quorum override.",
            ),
            (
                "PolicyBindingEngine",
                "LICK binding engine.",
                "Binds every release decision to a LICK-sealed policy binding, indexed by corridor + rail + amount band; "
                "a release without a live binding is refused even with a full quorum.",
            ),
            (
                "EvidencePackComposer",
                "Ceremony composer.",
                "Composes the comprehensive evidence pack for every release (certificate hash, release ID, CC-{date}-{uuid} "
                "compliance certificate number, PID primary/secondary, verification hash) and persists it under the "
                "sovereign retention class.",
            ),
            (
                "ReleaseAnchor",
                "Anchor plane.",
                "Submits the evidence pack hash to KoreChain (plus BTC + ETH triple anchor) before value is released, "
                "closing the fail-closed cycle.",
            ),
            (
                "SentinelBridge",
                "Escalation bridge.",
                "Hands any release-gate denial, policy-binding gap, or evidence-pack anomaly to Sentinel for forensic "
                "review; forward motion is held until Sentinel closes the ticket.",
            ),
            (
                "KESFGrpcService",
                "gRPC surface.",
                "Publishes `MintSettlementId`, `RequestRelease`, `LookupReleasePack` with mutual-TLS 1.3 and LICK seals.",
            ),
            (
                "RegulatorLens",
                "Mirror lens.",
                "Publishes the operator-visible lens to the regulator under the declared disclosure cadence; symmetry "
                "is enforced by a quorum-signed cover sheet on every publication.",
            ),
        ],
        "interfaces": [
            (
                "Request a release (gRPC)",
                "proto",
                """rpc RequestRelease(ReleaseRequest) returns (ReleaseEnvelope);

message ReleaseRequest {
  string uetr = 1;                 // 36-char alphanumeric, no hyphens
  string corridor = 2;
  string vault_pool = 3;           // KORE-KCSA-EUR500B | Investec-ZAR | Investec-USD | KoreCard-float
  string counterparty_kid = 4;
  Money amount = 5;
  string evidence_pack_ref = 6;    // ref://koreaudit/pack/2026/04/19/0x7c1d4a9f
  string persona_kid = 7;
}

message ReleaseEnvelope {
  string uetr = 1;
  string settlement_id = 2;        // KESF-20260419-01HW9DQR1F3K4G5M6N7P8Q9R0S
  string release_id = 3;
  string compliance_certificate_number = 4;  // CC-20260419-6e4c2b1a9f8d0e5c7b3a2d1f4e6c8b0a
  string certificate_hash = 5;
  string verification_hash = 6;
  string anchor_block = 7;
  google.protobuf.Timestamp released_at = 8;
}
""",
            ),
            (
                "Lookup a release pack (JSON)",
                "json",
                """GET /v1/kesf/release/KESF-20260419-01HW9DQR1F3K4G5M6N7P8Q9R0S
Authorization: Bearer <koreid-operator-token>

# Response

{
  "settlement_id": "KESF-20260419-01HW9DQR1F3K4G5M6N7P8Q9R0S",
  "uetr": "4d2f9b7c1a5e83d0b6f1c84a2e9d7f3b0c5a",
  "corridor": "kn-eur-eu",
  "vault_pool": "KORE-KCSA-EUR500B",
  "amount": {"currency": "EUR", "value": "100000000000.00"},
  "certificate_hash": "sha256:9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0b9c8d7e6f5a4b3c2d1e0f9a8b",
  "compliance_certificate_number": "CC-20260419-6e4c2b1a9f8d0e5c7b3a2d1f4e6c8b0a",
  "verification_hash": "sha256:1c2b3a4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b",
  "anchor_block": "kc:0x00000000000000001e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d"
}
""",
            ),
            (
                "Ceremony run (CLI)",
                "bash",
                """kesf ceremony \\
    --uetr 4d2f9b7c1a5e83d0b6f1c84a2e9d7f3b0c5a \\
    --await-anchor \\
    --await-regulator-lens \\
    --report /var/evidence/kesf/ceremony.json
""",
            ),
        ],
        "adj_upstream": [
            ("lick", "Policy binding source"),
            ("koreaudit", "Evidence pack retention"),
            ("koreid", "Persona signer identity"),
            ("paymentfinality", "Crystallisation pointer"),
            ("korevault", "Release-target pool"),
        ],
        "adj_downstream": [
            ("paylockx", "Release tarmac"),
            ("regulatorygateway", "Regulator lens"),
            ("sentinel", "Escalation target"),
            ("omniview", "Release-ceremony dashboards"),
            ("korechain", "Release-pack anchor"),
            ("settlementclearing", "Crystallisation lens consumer"),
        ],
        "risks": [
            (
                "Release without live policy binding",
                "Catastrophic",
                "PolicyBindingEngine fail-closed + release-gate refusal + Sentinel; residual Low.",
            ),
            (
                "Collision on settlement ID",
                "High",
                "Deterministic minter + collision guard + cycle-hold; residual Low.",
            ),
            (
                "Incomplete evidence pack",
                "High",
                "EvidencePackComposer completeness gate + anchor refusal; residual Low.",
            ),
            (
                "Regulator-lens asymmetry vs operator",
                "High",
                "Quorum-signed cover + scheduled symmetry audit; residual Low.",
            ),
            (
                "Anchor-plane backlog",
                "Medium",
                "ReleaseAnchor fleet scaling + corridor hold-until-anchored; residual Low.",
            ),
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 2 / 3", "Governance and legal basis"),
            ("FATF Recommendation 10 / 16", "CDD and wire-transfer transparency"),
            ("SOC 2 Type II", "Release-ceremony integrity"),
            ("ISO 27001 Annex A.9 / A.12 / A.18", "Access, operations and compliance"),
            ("POPIA / GDPR Article 5 / 32", "Minimisation and security of processing"),
        ],
        "refs_extra": [
            "KoreNet internal: `KESF.Module/Services/KESFService.cs` — framework orchestrator",
            "KoreNet internal: `PayLockX.Module` — release tarmac",
            "KoreNet internal: `KoreAudit.Module` — evidence retention",
        ],
    },
    "kcsa": {
        "name": "KCSA",
        "full_name": "Kore Central Security Assurance",
        "module": "KCSA.Module",
        "category": "Central Security Assurance",
        "tagline": "Sovereign central security assurance — KORE-KCSA-EUR500B-class sovereign vault assurance and posture plane",
        "pillars": [
            (
                "Central Assurance",
                "Single sovereign assurance plane over every KCSA-class vault",
            ),
            (
                "EUR500B Pool Discipline",
                "KORE-KCSA-EUR500B operated under quorum-gated release policy",
            ),
            (
                "Posture Publication",
                "Vault posture surfaced continuously to governance",
            ),
            (
                "Attested Access",
                "Every vault-touching persona attested on every request",
            ),
            ("Ceremony Coupling", "Vault release couples to the KESF ceremony"),
            ("Regulator-Binding", "Per-regulator lens on the full vault posture"),
        ],
        "flow": ["Observe", "Attest", "Gate", "Release", "Anchor"],
        "integrations": [
            "korevault",
            "kesf",
            "paylockx",
            "lick",
            "koreid",
            "regulatorygateway",
            "sentinel",
            "korechain",
        ],
        "metrics": [
            ("Posture freshness p99", "≤ 500 ms", "vault print → KCSA surface"),
            (
                "Persona attestation coverage",
                "100%",
                "every vault-touching request attested",
            ),
            (
                "Release-gate coupling integrity",
                "100%",
                "no release without KESF + KCSA co-sign",
            ),
        ],
        "arch_components": [
            (
                "KCSAService",
                "Authoritative central assurance orchestrator.",
                "Operates the central assurance plane over every KCSA-class sovereign vault (including "
                "KORE-KCSA-EUR500B); binds the vault posture to the KESF ceremony. Lives in `KCSA.Module/Services/KCSAService.cs`.",
            ),
            (
                "VaultPostureMonitor",
                "Continuous posture plane.",
                "Polls KoreVault for every KCSA-class pool, surfaces the live balance, posting stream and pool lock "
                "state, and emits a signed posture tick on every change.",
            ),
            (
                "PersonaAttestor",
                "Per-request attestor.",
                "Validates the KoreID persona on every vault-touching request — reads included — and refuses any "
                "request whose persona fails attestation or whose entitlement is stale.",
            ),
            (
                "ReleaseCoSigner",
                "Ceremony co-signer.",
                "Co-signs the KESF release envelope on behalf of the assurance plane; a KESF release without a KCSA "
                "co-signature does not hand off to PayLockX.",
            ),
            (
                "LockStateGuard",
                "Vault lock guard.",
                "Maintains the sovereign lock state for every KCSA pool and enforces the rate-limit bucket "
                "`vault:KORE-KCSA-EUR500B` style policy on every draw.",
            ),
            (
                "RegulatorLens",
                "Vault disclosure.",
                "Publishes the vault posture to the regulator under the declared disclosure cadence with a "
                "quorum-signed cover sheet and a KoreChain anchor on every publication.",
            ),
            (
                "DriftDetector",
                "Posture drift guard.",
                "Cross-checks vault posture against KoreLedger, NostroManagement and UMA continuously; any drift "
                "above the envelope is emitted as a KorePulse `kcsa.vault.drift` incident and halts corridor draws.",
            ),
            (
                "KCSAGrpcService",
                "gRPC surface.",
                "Exposes `GetPosture`, `Attest`, `CoSignRelease` with mutual-TLS 1.3 and LICK-signed envelopes.",
            ),
            (
                "AnchorBroker",
                "Anchor plane.",
                "Submits every posture tick and co-signed release to KoreChain within the declared cadence and "
                "mirrors every anchor onto the BTC + ETH triple-anchor rail.",
            ),
        ],
        "interfaces": [
            (
                "Fetch vault posture (gRPC)",
                "proto",
                """rpc GetPosture(PostureRequest) returns (PostureResponse);

message PostureRequest {
  string vault_id = 1;           // KORE-KCSA-EUR500B | KORE-KCSA-USD250B | KORE-KCSA-GBP150B
  string persona_kid = 2;
  string lens = 3;               // FULL | POOL_ONLY | REGULATOR_LENS
}

message PostureResponse {
  string vault_id = 1;
  Money total_balance = 2;
  Money encumbered = 3;
  Money available = 4;
  string lock_state = 5;         // OPEN | CEREMONY_ARMED | CEREMONY_SEALED | HOLD
  string posture_hash = 6;
  string anchor_block = 7;
  google.protobuf.Timestamp as_of = 8;
}
""",
            ),
            (
                "Co-sign a KESF release (JSON)",
                "json",
                """POST /v1/kcsa/release/co-sign
Authorization: Bearer <kcsa-operator-token>

{
  "settlement_id": "KESF-20260419-01HW9DQR1F3K4G5M6N7P8Q9R0S",
  "vault_id": "KORE-KCSA-EUR500B",
  "uetr": "4d2f9b7c1a5e83d0b6f1c84a2e9d7f3b0c5a",
  "amount": {"currency": "EUR", "value": "100000000000.00"},
  "persona_kid": "kid:operator_kcsa_a",
  "co_sign_quorum": [
    "kid:kcsa_gov_a", "kid:kcsa_gov_b", "kid:kcsa_gov_c"
  ]
}
""",
            ),
            (
                "Vault drift audit (CLI)",
                "bash",
                """kcsa drift-audit \\
    --vault KORE-KCSA-EUR500B \\
    --window 2026-04-19T00:00:00Z/2026-04-19T23:59:59Z \\
    --report /var/evidence/kcsa/drift.json
""",
            ),
        ],
        "adj_upstream": [
            ("korevault", "Sovereign vault substrate"),
            ("lick", "Policy binding"),
            ("koreid", "Persona identity"),
            ("kesf", "Ceremony substrate"),
            ("koreledger", "Posting substrate"),
        ],
        "adj_downstream": [
            ("paylockx", "Release tarmac"),
            ("regulatorygateway", "Regulator posture lens"),
            ("sentinel", "Drift escalation"),
            ("omniview", "Vault dashboards"),
            ("korechain", "Posture anchor"),
            ("paymentfinality", "Vault-bound finality lens"),
        ],
        "risks": [
            (
                "Release without co-signature",
                "Catastrophic",
                "ReleaseCoSigner fail-closed + KESF refusal + Sentinel; residual Low.",
            ),
            (
                "Vault posture drift vs KoreLedger",
                "High",
                "DriftDetector + corridor hold + governance escalation; residual Low.",
            ),
            (
                "Unattested vault read",
                "High",
                "PersonaAttestor + KoreID bind + lens audit; residual Low.",
            ),
            (
                "Rate-limit bucket overrun",
                "Medium",
                "LockStateGuard + vault bucket backoff + operator alert; residual Low.",
            ),
            (
                "Anchor-window overrun",
                "Medium",
                "AnchorBroker fleet scaling + triple-anchor failover; residual Low.",
            ),
        ],
        "regulatory": [
            (
                "CPMI-IOSCO PFMI Principle 9 / 10",
                "Money settlements and physical settlement integrity",
            ),
            ("Basel III Liquidity Coverage Ratio", "LCR-eligible sovereign pool"),
            ("SOC 2 Type II", "Central assurance integrity"),
            (
                "ISO 27001 Annex A.9 / A.10 / A.18",
                "Access, cryptography and compliance",
            ),
            ("POPIA / GDPR Article 32", "Security of processing"),
        ],
        "refs_extra": [
            "KoreNet internal: `KCSA.Module/Services/KCSAService.cs` — central assurance orchestrator",
            "KoreNet internal: `KoreVault.Module` — sovereign vault substrate (KORE-KCSA-EUR500B pool)",
            "KoreNet internal: `KESF.Module` — ceremony substrate",
        ],
    },
    "alie": {
        "name": "ALIE",
        "full_name": "Autonomous Liquidity Intelligence Engine",
        "module": "ALIE.Module",
        "category": "Liquidity Intelligence",
        "tagline": "Sovereign autonomous liquidity intelligence engine with deterministic routing, rail scoring and policy-governed execution authorisation",
        "pillars": [
            (
                "Deterministic Routing",
                "Given an envelope, the optimal rail is a deterministic function",
            ),
            (
                "Policy-Bound Execution",
                "Every execution authorisation bound to a LICK policy binding",
            ),
            (
                "Rail Scoring",
                "Every rail scored on latency, cost, throughput and reliability",
            ),
            (
                "Autonomous Intervention",
                "Interventions proposed, executed and rollback-ready",
            ),
            (
                "Signal Ingest",
                "Signals ingested with strict ordering and replay discipline",
            ),
            ("Forecast Discipline", "Forecasts attested with confidence bounds"),
        ],
        "flow": ["Ingest", "Score", "Route", "Intervene", "Attest"],
        "integrations": [
            "koreledger",
            "fx",
            "rtgsconnector",
            "ach",
            "sepagateway",
            "koreoracle",
            "sentinel",
            "korepulse",
        ],
        "metrics": [
            ("Route decision latency p99", "≤ 40 ms", "envelope → decision"),
            (
                "Intervention rollback coverage",
                "100%",
                "every intervention rollback-signed",
            ),
            (
                "Forecast accuracy (72 h rolling)",
                "≥ 92%",
                "attested against realised flow",
            ),
        ],
        "arch_components": [
            (
                "ALIEEngine",
                "Authoritative intelligence orchestrator.",
                "Accepts signals and envelopes, runs the scoring model, and emits signed routing and intervention "
                "decisions under the sovereign policy. Lives in `ALIE.Module/Services/ALIEEngine.cs` and follows the "
                "formal specification `ALIE-SPEC-2026-001`.",
            ),
            (
                "SignalIngestor",
                "Strict-order intake.",
                "Ingests signals from KorePulse, KoreLedger, FX, KoreOracle and the rail connectors under CloudEvents "
                "envelopes defined in `cloudevents.envelope.schema.json`; enforces idempotence and ordered replay.",
            ),
            (
                "RailScorer",
                "Per-rail scoring.",
                "Scores every rail (SWIFT, Fedwire, SEPA, TARGET2, ACH, RTGS, EVM, non-EVM) on latency, cost, "
                "throughput and reliability, and publishes the score as a signed envelope to KorePulse.",
            ),
            (
                "RoutingOptimiser",
                "Deterministic routing.",
                "Given an envelope + rail-score surface + policy binding, produces a deterministic rail selection; "
                "the function is pure and replayable from the archived signal stream.",
            ),
            (
                "InterventionProposer",
                "Autonomous intervention.",
                "Proposes interventions (inject, reroute, throttle, treasury review) under a LICK-sealed policy "
                "binding; proposals are queued for execution under the governance quorum policy.",
            ),
            (
                "InterventionExecutor",
                "Signed executor.",
                "Executes accepted interventions, emits signed execution envelopes, and exposes an atomic rollback "
                "action; every execution carries an anchored rollback pointer.",
            ),
            (
                "ForecastEngine",
                "Confidence-bounded forecasts.",
                "Produces 24h / 72h / 7d forecasts for every asset + rail combination with attested confidence "
                "bounds; forecasts are published under a quorum-signed envelope.",
            ),
            (
                "ALIEGrpcService",
                "gRPC surface.",
                "Exposes `IngestSignal`, `GetRailScore`, `ProposeIntervention`, `ExecuteIntervention`, `GetForecast` "
                "with mutual-TLS 1.3 and LICK-signed envelopes.",
            ),
            (
                "PolicyEnforcementPoint",
                "PEP / PDP bridge.",
                "Integrates with the ALIE policy decision point (`pep.enabled: true`, `bypass_allowed: false`) "
                "defined in `alie_policy.default.yaml`; refuses any decision that bypasses the PEP.",
            ),
        ],
        "interfaces": [
            (
                "Select optimal rail (gRPC)",
                "proto",
                """rpc SelectRail(RailRequest) returns (RailSelection);

message RailRequest {
  string uetr = 1;               // 36-char alphanumeric, no hyphens
  string corridor = 2;           // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-aed-ae | kn-sgd-sg | kn-jpy-jp
  Money amount = 3;
  string counterparty_kid = 4;
  repeated string candidate_rails = 5;   // SWIFT | FEDWIRE | SEPA | TARGET2 | ACH | RTGS | EVM | NONEVM
  string persona_kid = 6;
}

message RailSelection {
  string uetr = 1;
  string selected_rail = 2;
  double score = 3;
  string policy_binding = 4;     // LICK binding handle
  string quorum_signature = 5;
  google.protobuf.Timestamp decided_at = 6;
}
""",
            ),
            (
                "Propose an intervention (JSON)",
                "json",
                """POST /api/ALIE/interventions/propose
Authorization: Bearer <alie-operator-token>

{
  "proposal_id": "int-20260419-8f2c4d6a1e3b5c7d9e0f1a2b3c4d5e6f",
  "action": "REROUTE",
  "corridor": "kn-eur-eu",
  "from_rail": "SWIFT",
  "to_rail": "TARGET2",
  "rationale": "Latency excursion on SWIFT corridor beyond envelope; rail score parity at TARGET2 inside envelope.",
  "policy_binding": "lick://alie/routing/reroute/v1.4.2",
  "rollback_plan": "restore SWIFT selection on envelope re-entry",
  "quorum": ["kid:alie_gov_a", "kid:alie_gov_b", "kid:alie_gov_c"]
}
""",
            ),
            (
                "Run an analysis cycle (CLI)",
                "bash",
                """alie analyse \\
    --corridor kn-eur-eu \\
    --window 2026-04-19T13:00:00Z/2026-04-19T15:00:00Z \\
    --include-forecasts \\
    --report /var/evidence/alie/analysis.json
""",
            ),
        ],
        "adj_upstream": [
            ("koreledger", "Posting stream"),
            ("fx", "Rate stream"),
            ("koreoracle", "Rail benchmark feed"),
            ("rtgsconnector", "RTGS rail telemetry"),
            ("sepagateway", "SEPA rail telemetry"),
            ("ach", "ACH rail telemetry"),
            ("korepulse", "Signal bus"),
        ],
        "adj_downstream": [
            ("koreorchestrator", "Routing consumer"),
            ("koretreasury", "Intervention target"),
            ("sentinel", "Intervention escalation"),
            ("regulatorygateway", "Autonomy-posture lens"),
            ("omniview", "Rail-score dashboards"),
            ("korechain", "Decision + rollback anchor"),
        ],
        "risks": [
            (
                "PEP bypass attempt",
                "Catastrophic",
                "PolicyEnforcementPoint fail-closed + bypass-disable configuration + Sentinel alarm; residual Low.",
            ),
            (
                "Intervention without rollback pointer",
                "High",
                "InterventionExecutor refusal + rollback-anchor requirement; residual Low.",
            ),
            (
                "Forecast confidence collapse",
                "High",
                "ForecastEngine confidence floor + fallback to rule-based routing + governance review; residual Medium.",
            ),
            (
                "Rail score starvation on a corridor",
                "Medium",
                "RailScorer timeout + feed-health demotion + Sentinel; residual Low.",
            ),
            (
                "Signal replay attack",
                "Medium",
                "CloudEvents idempotence + SignalIngestor de-dup + LICK envelope; residual Low.",
            ),
        ],
        "regulatory": [
            (
                "EU AI Act — High-Risk System Requirements",
                "Governance and human oversight of autonomous decisions",
            ),
            (
                "Basel Committee — Principles for Operational Resilience",
                "Operational resilience",
            ),
            ("CPMI-IOSCO PFMI Principle 17", "Operational risk"),
            ("SOC 2 Type II", "Decision integrity and availability"),
            ("ISO 27001 Annex A.12 / A.14", "Operations and secure development"),
        ],
        "refs_extra": [
            "KoreNet internal: `ALIE.Module/Services/ALIEEngine.cs` — intelligence orchestrator",
            "KoreNet internal: `Common.Fabric/ALIE/alie-spec/openapi/alie.openapi.v1.yaml` — formal API spec",
            "KoreNet internal: `Common.Fabric/ALIE/alie-spec/config/alie_policy.default.yaml` — default PEP policy",
            "KoreNet doc: `docs/specifications/ALIE_FORMAL_MASTER_SPECIFICATION.md` — formal master spec (ALIE-SPEC-2026-001)",
        ],
    },
    "ifich": {
        "name": "IFICH",
        "full_name": "International Financial Integration Clearing House",
        "module": "IFICH.Module",
        "category": "International Clearing",
        "tagline": "Sovereign international financial integration clearing house with violation detection and cross-border clearing discipline",
        "pillars": [
            (
                "International Integration",
                "Single clearing surface across international corridors",
            ),
            (
                "Violation Detection",
                "Every cycle screened against the sovereign violation taxonomy",
            ),
            (
                "Cross-Border Clearing",
                "Multi-jurisdiction netting with per-jurisdiction quorum",
            ),
            (
                "Dispute Ceremony",
                "Disputes resolved under a sovereign ceremony, not ad-hoc",
            ),
            ("Sovereign Disclosure", "Per-jurisdiction regulator lens on every cycle"),
            ("Anchored Cycles", "Every cycle close anchored on KoreChain"),
        ],
        "flow": ["Admit", "Accumulate", "Screen", "Clear", "Disclose"],
        "integrations": [
            "settlementclearing",
            "gbcc",
            "regulatorygateway",
            "koreoracle",
            "sentinel",
            "koreledger",
            "lick",
            "korechain",
        ],
        "metrics": [
            ("Cycle close latency p99", "≤ 2.5 s", "window cut → clear-hash"),
            (
                "Violation-detection recall",
                "≥ 99.5%",
                "against sovereign violation taxonomy",
            ),
            (
                "Per-jurisdiction disclosure coverage",
                "100%",
                "every cycle has per-jurisdiction lens",
            ),
        ],
        "arch_components": [
            (
                "IFICHService",
                "Authoritative clearing orchestrator.",
                "Admits participants, accumulates obligations, runs the violation screen, clears the cycle, and "
                "publishes the per-jurisdiction disclosure lens. Lives in `IFICH.Module/Services/IFICHService.cs`.",
            ),
            (
                "ViolationEngine",
                "Violation taxonomy screen.",
                "Screens each cycle against the sovereign violation taxonomy (sanctions, corridor breach, quota overrun, "
                "counterparty restriction, jurisdictional embargo); implemented in `IFICH.Module/Services/ViolationEngine.cs`.",
            ),
            (
                "ParticipantAdmissionBroker",
                "Participant admission.",
                "Admits international participants under a per-jurisdiction quorum envelope (SARB, Fed, ECB, FCA, MAS, "
                "HKMA) anchored on KoreChain.",
            ),
            (
                "ObligationAccumulator",
                "Cycle accumulator.",
                "Collects multilateral obligations keyed by `(jurisdiction, corridor, counterparty)`, maintains a "
                "hash-chained obligation tape, and surfaces per-participant running exposure.",
            ),
            (
                "CrossBorderNettingEngine",
                "Multi-jurisdiction netter.",
                "Applies the per-corridor netting policy to the accumulated tape; per-jurisdiction netting rules "
                "are LICK-sealed and anchored; a mismatch between the rule envelope and the observed netting "
                "output holds the cycle.",
            ),
            (
                "DisputeCeremonyBroker",
                "Dispute ceremony.",
                "Receives dispute filings, assembles the sovereign dispute ceremony quorum, and publishes the "
                "resolution envelope; no dispute resolves outside a ceremony.",
            ),
            (
                "PerJurisdictionLens",
                "Disclosure composer.",
                "Composes per-jurisdiction regulator lenses on every cycle close; publication is scheduled under "
                "each regulator's declared cadence and anchored on publication.",
            ),
            (
                "IFICHGrpcService",
                "gRPC surface.",
                "Exposes `AdmitParticipant`, `AccumulateObligation`, `CloseCycle`, `FileDispute`, `ExportLens` with "
                "mutual-TLS 1.3 and LICK-signed envelopes.",
            ),
            (
                "CycleAnchor",
                "Anchor plane.",
                "Submits every cycle-close envelope and dispute-resolution envelope to KoreChain (plus the BTC + ETH "
                "triple anchor) within the declared cadence.",
            ),
        ],
        "interfaces": [
            (
                "Close a clearing cycle (gRPC)",
                "proto",
                """rpc CloseCycle(CycleCloseRequest) returns (CycleReceipt);

message CycleCloseRequest {
  string cycle_id = 1;           // ifich-2026q2-eur-us-za
  string window_id = 2;          // 2026-04-19T15:00:00Z
  repeated string jurisdictions = 3;  // ZA | US | EU | UK | AE | SG | HK | JP
  string netting_rule_binding = 4;    // LICK-sealed rule envelope handle
  string operator_kid = 5;
}

message CycleReceipt {
  string cycle_id = 1;
  string window_id = 2;
  string clear_hash = 3;
  string violation_report_hash = 4;
  repeated string per_jurisdiction_lens_hashes = 5;
  string anchor_block = 6;
  google.protobuf.Timestamp closed_at = 7;
}
""",
            ),
            (
                "File a dispute (JSON)",
                "json",
                """POST /v1/ifich/dispute/file
Authorization: Bearer <ifich-participant-token>

{
  "dispute_id": "disp-20260419-3a1b2c4d5e6f7a8b9c0d1e2f3a4b5c6d",
  "cycle_id": "ifich-2026q2-eur-us-za",
  "filing_participant_kid": "kid:participant_eurobank_de",
  "counterparty_kid": "kid:participant_southafrica_za",
  "grounds": "Observed netting output differs from LICK-sealed rule envelope by 0.08% on the ZAR leg.",
  "evidence_pack": "ref://koreaudit/pack/disp-20260419-3a1b2c4d",
  "ceremony_quorum": ["kid:ifich_gov_za", "kid:ifich_gov_de", "kid:ifich_gov_us"]
}
""",
            ),
            (
                "Per-jurisdiction lens export (CLI)",
                "bash",
                """ifich export-lens \\
    --cycle ifich-2026q2-eur-us-za \\
    --window 2026-04-19T15:00:00Z \\
    --jurisdiction EU \\
    --report /var/evidence/ifich/lens-eu.json
""",
            ),
        ],
        "adj_upstream": [
            ("settlementclearing", "Clearing substrate"),
            ("gbcc", "Correspondent governance"),
            ("koreoracle", "Sanctions list feed"),
            ("koreledger", "Posting substrate"),
            ("corridormanagement", "Corridor scope"),
            ("lick", "Rule-envelope sealing"),
        ],
        "adj_downstream": [
            ("regulatorygateway", "Per-jurisdiction lens"),
            ("paymentfinality", "Cycle-close crystallisation"),
            ("sentinel", "Violation escalation"),
            ("koreaudit", "Cycle + dispute retention"),
            ("omniview", "Clearing dashboards"),
            ("korechain", "Cycle + dispute anchor"),
        ],
        "risks": [
            (
                "Missed violation in cycle screen",
                "Catastrophic",
                "Two-phase screen (ViolationEngine + CrossBorderNettingEngine) + regulator lens audit + Sentinel; residual Low.",
            ),
            (
                "Unauthorised participant admission",
                "High",
                "Per-jurisdiction quorum envelope + certificate pinning; residual Low.",
            ),
            (
                "Dispute resolved outside ceremony",
                "High",
                "DisputeCeremonyBroker hard-requirement + ceremony-quorum anchor; residual Low.",
            ),
            (
                "Rule envelope vs netting output drift",
                "High",
                "CrossBorderNettingEngine hold-on-drift + cycle replay; residual Low.",
            ),
            (
                "Per-jurisdiction lens publication miss",
                "Medium",
                "PerJurisdictionLens scheduler + watchdog + governance escalation; residual Low.",
            ),
        ],
        "regulatory": [
            (
                "CPMI-IOSCO PFMI Principle 13",
                "Participant-default rules and procedures",
            ),
            ("CPMI-IOSCO PFMI Principle 18", "Access and participation requirements"),
            ("FATF Recommendation 16", "Wire-transfer transparency"),
            ("SOC 2 Type II", "Clearing-cycle integrity"),
            ("ISO 27001 Annex A.13 / A.18", "Communications and compliance"),
        ],
        "refs_extra": [
            "KoreNet internal: `IFICH.Module/Services/IFICHService.cs` — clearing orchestrator",
            "KoreNet internal: `IFICH.Module/Services/ViolationEngine.cs` — violation taxonomy screen",
            "KoreNet internal: `GBCC.Module` — correspondent governance",
            "KoreNet internal: `SettlementClearing.Module` — clearing substrate",
        ],
    },
}


_REF_BY_SLUG = {
    "ull": "KN-WP-094",
    "uma": "KN-WP-095",
    "usa": "KN-WP-096",
    "kma": "KN-WP-097",
    "kesf": "KN-WP-098",
    "kcsa": "KN-WP-099",
    "alie": "KN-WP-100",
    "ifich": "KN-WP-101",
}


ORDER_W08: list[str] = ["ull", "uma", "usa", "kma", "kesf", "kcsa", "alie", "ifich"]


# ---------------------------------------------------------------------------
# modules.py MODULES entries
# ---------------------------------------------------------------------------

MODULES_W08: dict[str, dict] = {
    slug: {
        "name": seed["name"],
        "tagline": seed["tagline"],
        "classification": f"Core Platform · {seed['category']}",
        "reference": _REF_BY_SLUG[slug],
        "pillars": seed["pillars"],
        "flow": seed["flow"],
        "integrations": seed["integrations"],
        "metrics": seed["metrics"],
    }
    for slug, seed in _SEEDS.items()
}


# ---------------------------------------------------------------------------
# content/doctrine.py DOCTRINE entries — hand-authored per slug
# ---------------------------------------------------------------------------

DOCTRINE_W08: dict[str, str] = {
    "ull": """\
ULL is the universal liquidity substrate of the Kore Nation. It is
the single module authorised to state, on any given tick, what the
sovereign liquidity position is in a given corridor and asset
class. No other module on the platform is allowed to publish an
independent view of that position — every consumer, from
OmniView dashboards to PaymentFinality crystallisation checks, is
required to read the ULL surface. A sovereign position that is not
on the ULL is, by definition, not a sovereign position.

ULL aggregates under a single ledger the fiat pools (Investec-ZAR,
Investec-USD, Bank ABC Zimbabwe nostro, Wise holding), the
sovereign vault floor (KORE-KCSA-EUR500B and paired KCSA pools),
the card float (KoreCard), the bridge obligation (KoreBridge) and
the treasury book (KoreTreasury). The aggregation is continuous,
deterministic and replayable — the ULL tick produced for any
`(corridor, asset_class, as_of)` tuple is the same whoever asks.
Drift between the ULL, KoreLedger, KoreChain anchor and
NostroManagement layers is measured on every tick and treated as
a sovereign incident.

ULL is paired with KoreLedger (posting substrate), KoreTreasury
(sovereign book), NostroManagement (correspondent position),
KoreOracle (rate envelope for cross-asset collapse),
CorridorManagement (corridor quota), KoreID (consumer identity),
Sentinel (drift escalation), RegulatoryGateway (compliance
broadcast) and OmniView (posture surface). It operates under the
Kore Society Sovereign DAO Cooperative's liquidity mandate, with
the Sovereign Operator accountable for aggregation integrity,
broadcast completeness, layer parity and corridor-posture
discipline.
""",
    "uma": """\
UMA is the unified-mesh account substrate of the Kore Nation. It
is the module that is allowed to publish, on behalf of the mesh,
a single unified view of a given holder across every mesh node
that holds a posting against that holder's principal. No
downstream consumer — regulator, operator, counterparty or
internal service — is allowed to assemble its own unified holder
view from direct reads of the mesh nodes. The UMA view, and only
the UMA view, is sovereign.

UMA is coupled, at the substrate level, to KMA. A UMA snapshot is
not emitted unless the paired KMA mesh is coherent: nodes are
healthy, inter-node divergence is inside the envelope, and the
classification surface is stable. Classification changes
(sovereign, corridor-resident, sanctions-review, quarantine) are
not made inside UMA — they are proposed through the
UMAGovernanceBroker, carried to a sovereign quorum, sealed with
LICK, and anchored on KoreChain before UMA accepts the new
classification as authoritative.

UMA is paired with KMA (mesh-node posting source), KoreLedger
(posting substrate), KoreID (principal and persona identity),
CorridorManagement (corridor scope), LICK (quorum-envelope
sealing), KoreOrchestrator (downstream composition),
SettlementClearing (participant admission), PaymentFinality
(unified-holder finality lens), RegulatoryGateway (regulator
lens) and Sentinel (mesh-drift escalation). It operates under
the Kore Society Sovereign DAO Cooperative's account-substrate
mandate, with the Sovereign Operator accountable for unification
integrity, entitlement discipline and classification governance.
""",
    "usa": """\
USA is the universal settlement-assurance plane of the Kore
Nation. It is the module that attests, leg by leg, that a
settlement actually happened on the rail it claimed to happen on,
for the UETR it claimed to carry, against the counterparty it
claimed to pay, and at the crystallisation point it claimed to
reach. No other module may attest to the assurance of a
settlement leg; every downstream lens — regulator, auditor,
counterparty dispute forum, internal reconciler — reads the USA
assurance record, not the raw rail receipt.

USA is rail-agnostic by design. The same assurance envelope is
produced whether the leg is a SWIFT pacs.002 confirmation, an
RTGS receipt, a SEPA SCT confirm, an ACH NOC message, or an
on-chain event. The envelope is indexed by UETR, bound to the
PaymentFinality crystallisation pointer, anchored on KoreChain
(plus the BTC + ETH triple anchor), and retained under the
sovereign retention class for the statutory minimum plus the
Kore Nation sovereign retention delta.

USA is paired with PaymentFinality (crystallisation pointer),
KoreLedger (posting substrate), RTGSConnector / SWIFTGateway /
SEPAGateway / ACH (rail receipts), KoreChain (anchor plane),
Sentinel (breach escalation), RegulatoryGateway (per-regulator
lens) and KoreAudit (evidence retention). It operates under the
Kore Society Sovereign DAO Cooperative's settlement-assurance
mandate, with the Sovereign Operator accountable for attestation
integrity, crystallisation binding and per-regulator lens
symmetry.
""",
    "kma": """\
KMA is the Kore Mesh Account substrate of the Kore Nation. It is
the module that owns the per-jurisdiction mesh nodes, each of
which carries its own authoritative posting tape. The mesh is
coupled into a single settlement surface through a quorum policy:
every inter-node coupling envelope is assembled under the policy
(typically 3-of-5 or 5-of-7 depending on the corridor) and signed
with LICK before it is handed to UMA for holder unification.

KMA is sovereign-segregated by construction. The ZA mesh does
not touch the EU mesh, the EU mesh does not touch the US mesh,
and the US mesh does not touch the AE / SG / JP meshes —
cross-segregation flow is only possible under an explicit,
quorum-signed cross-segregation envelope, anchored on KoreChain.
This segregation is the operational expression of the sovereign
doctrine that jurisdiction is a first-class primitive: no
posting leaves its jurisdiction-of-origin silently.

KMA is paired with UMA (unified-mesh handoff), KoreLedger
(posting substrate), SettlementClearing (clearing-cycle input),
KoreID (node certificate + persona identity),
CorridorManagement (corridor scope), LICK (quorum-envelope
sealing), KoreOrchestrator (workflow choreography), KoreChain
(envelope anchor), Sentinel (node-drift escalation) and
OmniView (mesh dashboards). It operates under the Kore Society
Sovereign DAO Cooperative's mesh-substrate mandate, with the
Sovereign Operator accountable for node-local tape integrity,
quorum-coupling discipline and segregation enforcement.
""",
    "kesf": """\
KESF is the Kore Enterprise Security Framework of the Kore
Nation. It is the module that operates the settlement-ID
minter, the release-gate, the policy-binding engine, and the
ceremony that produces the comprehensive evidence pack on
every release of sovereign value. The familiar
`KESF-{date}-{guid}` settlement identifier is a KESF artefact;
the `CC-{date}-{uuid}` compliance-certificate number is a KESF
artefact; the release-ID / certificate-hash / verification-hash
triple that every sovereign release carries is a KESF artefact.

KESF is release-ceremonial by doctrine. No value is released
through PayLockX until the KESF ceremony has run to completion —
policy classified, policy binding live, quorum assembled,
evidence pack composed, ceremony anchored on KoreChain (plus
the BTC + ETH triple anchor). A release that cannot complete
every step of the ceremony is refused; there is no
partial-release mode. The same applies to the operator-visible
and regulator-visible lenses: they are published in symmetric
pairs, never one without the other.

KESF is paired with LICK (policy binding), PayLockX (release
tarmac), KoreAudit (evidence retention), KoreID (persona signer
identity), PaymentFinality (crystallisation pointer), KoreVault
(release-target pool), RegulatoryGateway (regulator lens),
Sentinel (release-gate escalation) and KoreChain (ceremony
anchor). It operates under the Kore Society Sovereign DAO
Cooperative's enterprise-security mandate, with the Sovereign
Operator accountable for release-gate discipline,
evidence-ceremony integrity and regulator symmetry.
""",
    "kcsa": """\
KCSA is the Kore Central Security Assurance plane of the Kore
Nation. It is the module that operates the assurance plane over
every KCSA-class sovereign vault, including the headline
KORE-KCSA-EUR500B pool and its paired KORE-KCSA-USD and
KORE-KCSA-GBP pools. KCSA surfaces the live vault posture to
governance, attests every persona that touches the vault,
co-signs the KESF release envelope on behalf of the assurance
plane, and publishes the vault lens to the regulator under the
declared disclosure cadence.

KCSA is drift-closed by design. The vault posture it publishes
is continuously cross-checked against KoreLedger,
NostroManagement and UMA; any drift above the envelope is
emitted as a KorePulse `kcsa.vault.drift` incident and halts
every corridor draw against the affected vault until the
drift is resolved through the drift-audit ceremony. The
rate-limit bucket against every KCSA pool (e.g.
`vault:KORE-KCSA-EUR500B`) is enforced continuously; buckets
are not overridden without a quorum-signed envelope.

KCSA is paired with KoreVault (sovereign vault substrate), KESF
(ceremony substrate), PayLockX (release tarmac), LICK (policy
binding), KoreID (persona identity), KoreLedger (posting
substrate), RegulatoryGateway (regulator posture lens),
Sentinel (drift escalation), OmniView (vault dashboards) and
KoreChain (posture anchor). It operates under the Kore Society
Sovereign DAO Cooperative's central-assurance mandate, with
the Sovereign Operator accountable for posture freshness,
persona-attestation coverage and release-gate coupling.
""",
    "alie": """\
ALIE is the autonomous liquidity intelligence engine of the Kore
Nation, governed by the formal master specification
`ALIE-SPEC-2026-001` and its paired default policy
(`alie_policy.default.yaml`). It is the module that ingests
signals from the platform, scores every rail (SWIFT, Fedwire,
SEPA, TARGET2, ACH, RTGS, EVM, non-EVM), selects the optimal
rail for a given envelope, proposes interventions when the
corridor posture drifts, executes accepted interventions under
an explicit rollback plan, and produces confidence-bounded
forecasts for every asset + rail combination.

ALIE is deterministic, policy-bound and fail-closed. The routing
function is pure: given an envelope + a rail-score surface + a
LICK-sealed policy binding, the optimal rail is a deterministic,
replayable output. The policy enforcement point is always on
(`pep.enabled: true`, `bypass_allowed: false`) and no component
on the platform is permitted to bypass it. Every intervention
carries an atomic rollback pointer anchored on KoreChain, and
every forecast carries a confidence bound below which the engine
falls back to rule-based routing rather than model-based
routing.

ALIE is paired with KoreLedger (posting stream), FX (rate
stream), KoreOracle (rail benchmarks), RTGSConnector / SEPAGateway
/ ACH (rail telemetry), KorePulse (signal bus), KoreOrchestrator
(routing consumer), KoreTreasury (intervention target), Sentinel
(intervention escalation), RegulatoryGateway (autonomy-posture
lens), OmniView (rail-score dashboards) and KoreChain (decision
and rollback anchor). It operates under the Kore Society
Sovereign DAO Cooperative's liquidity-intelligence mandate,
with the Sovereign Operator accountable for deterministic
routing, policy-binding coverage and rollback discipline.
""",
    "ifich": """\
IFICH is the international financial integration clearing house
of the Kore Nation. It is the module that clears cross-border
cycles across the sovereign jurisdictions (ZA, US, EU, UK, AE,
SG, HK, JP), screens every cycle against the sovereign violation
taxonomy (sanctions, corridor breach, quota overrun, counterparty
restriction, jurisdictional embargo), and publishes the
per-jurisdiction disclosure lens to the paired regulator on every
cycle close.

IFICH is ceremony-closed on disputes. No inter-participant
dispute is resolved by ad-hoc reconciliation; every dispute is
filed through the DisputeCeremonyBroker, assembled under a
ceremony-specific quorum (drawn from the jurisdictions party to
the dispute), and published as a signed resolution envelope
anchored on KoreChain. The violation engine operates in
two phases: a screen against the named violation taxonomy at
accumulation time, and a second screen against the LICK-sealed
netting rule envelope at cycle close. A cycle with a
rule-envelope drift above the configured bound is held and
replayed before close.

IFICH is paired with SettlementClearing (clearing substrate),
GBCC (correspondent governance), KoreOracle (sanctions list
feed), KoreLedger (posting substrate), CorridorManagement
(corridor scope), LICK (rule-envelope sealing),
RegulatoryGateway (per-jurisdiction lens), PaymentFinality
(cycle-close crystallisation), Sentinel (violation escalation),
KoreAudit (cycle + dispute retention) and KoreChain (anchor
plane). It operates under the Kore Society Sovereign DAO
Cooperative's international-clearing mandate, with the
Sovereign Operator accountable for violation detection, cycle
integrity and dispute ceremony.
""",
}


# ---------------------------------------------------------------------------
# content/architecture.py ARCHITECTURE entries
# ---------------------------------------------------------------------------

ARCHITECTURE_W08: dict[str, list[tuple[str, str, str]]] = {
    slug: list(seed["arch_components"]) for slug, seed in _SEEDS.items()
}


# ---------------------------------------------------------------------------
# content/security.py SECURITY entries — generator-driven STRIDE with
# slug-specific mitigations woven into sovereign scaffolding.
# ---------------------------------------------------------------------------


def _threats_for(slug: str) -> list[tuple[str, str, str]]:
    s = _SEEDS[slug]
    name = s["name"]
    full = s["full_name"]
    mod = s["module"]
    return [
        (
            "Spoofing",
            f"Caller impersonates an authorised {name} client",
            f"Every caller is bound to a KoreID persona certificate; {full} refuses any envelope whose certificate "
            f"is absent, revoked, or outside its entitlement scope. The {mod} gRPC surface runs under mutual-TLS 1.3 "
            f"with certificate pinning.",
        ),
        (
            "Tampering",
            f"Tampering with a {name} envelope in transit or at rest",
            f"Every envelope is LICK-sealed (HMAC-SHA256) with a canonical SHA-256 content hash; the content hash "
            f"is anchored on KoreChain (plus the BTC + ETH triple anchor) within the declared cadence, so tampering "
            f"is detectable against any of three independent chains.",
        ),
        (
            "Repudiation",
            f"Counterparty denies consuming or producing a {name} envelope",
            f"Every consumer is KoreID-bound, every production is LICK-signed, and every envelope hash is "
            f"anchored; repudiation requires forging both the KoreID signature and the chain anchor.",
        ),
        (
            "Information Disclosure",
            f"Unentitled consumer receives a {name} surface beyond its lens",
            f"LensEntitlementService scopes every surface to the consumer's declared lens; entitlement is "
            f"quorum-signed on provisioning and audited on every call. The {mod} service refuses delivery on any "
            f"entitlement mismatch.",
        ),
        (
            "Elevation of Privilege",
            f"Attempt to operate {name} outside its policy binding",
            f"Every operation is bound to a LICK-sealed policy binding; the binding is indexed by corridor + rail + "
            f"amount band and is refreshed under quorum. A missing or stale binding is a blocking condition — "
            f"never a silent override path.",
        ),
        (
            "Denial of Service",
            f"Flood on the {name} ingress surface",
            f"Ingress bulkheads apply per-persona and per-corridor rate-limit buckets; over-bucket traffic is "
            f"shed to a demotion lane and escalated through Sentinel while the primary lane stays alive on the "
            f"remaining healthy tenants.",
        ),
    ]


_BASE_CRYPTO = [
    "HMAC-SHA256 LICK seals on every envelope crossing the trust boundary",
    "SHA-256 canonical content hash anchored on KoreChain (plus BTC + ETH triple anchor)",
    "BLS threshold signatures on every quorum-signed decision",
    "TLS 1.3 mutual authentication on every service-to-service channel",
]


SECURITY_W08: dict[str, dict] = {
    slug: {
        "threats": _threats_for(slug),
        "crypto": list(_BASE_CRYPTO),
        "regulatory": list(seed["regulatory"]),
    }
    for slug, seed in _SEEDS.items()
}


# ---------------------------------------------------------------------------
# content/operations.py OPERATIONS entries — generator-driven.
# ---------------------------------------------------------------------------


def _operations_for(slug: str) -> dict:
    s = _SEEDS[slug]
    name = s["name"]
    mod = s["module"]
    metrics = s["metrics"]
    slos = [(m, t, note) for (m, t, note) in metrics]
    # Supplement with module-scoped steady SLOs so each dict has ≥4 rows.
    slos.extend(
        [
            (
                "Anchor cadence adherence",
                "100%",
                f"every {name} envelope anchored within the declared window",
            ),
            (
                "Policy-binding freshness",
                "≤ 60 s",
                f"{name} refuses any operation whose LICK binding is older than the freshness envelope",
            ),
        ]
    )
    runbooks = [
        (
            f"{name} ingress saturation",
            f"Scale the {mod} ingress StatefulSet; drain demoted lane; confirm Sentinel ingest backlog drops.",
        ),
        (
            f"{name} anchor backlog",
            "Scale the anchor-dispatcher ReplicaSet; verify KoreChain + BTC + ETH chain heights; replay unsealed "
            "envelopes from the durable buffer.",
        ),
        (
            f"{name} policy-binding gap",
            "Refresh LICK binding via the governance quorum console; confirm freshness envelope; re-run any "
            "refused operation under the refreshed binding.",
        ),
        (
            f"{name} quorum member offline",
            "Activate the hot-standby signer; re-run the failed quorum; anchor the replacement envelope and "
            "record the rotation in KoreAudit.",
        ),
        (
            f"{name} drift incident",
            "Invoke the drift-audit ceremony; compare layers under the sovereign reconciliation suite; hold the "
            "corridor until drift closes; publish the drift pack to RegulatoryGateway.",
        ),
    ]
    observability = [
        f"`{slug}_ingress_latency_seconds` — histogram of ingress processing time (Prometheus, tenant-scoped)",
        f"`{slug}_envelopes_sealed_total` — counter of LICK-sealed envelopes (Prometheus, corridor-scoped)",
        f"`{slug}_quorum_signatures_total` — counter of quorum-signed decisions (Prometheus, action-scoped)",
        f"`{slug}_anchor_latency_seconds` — histogram of envelope → KoreChain anchor latency (Prometheus)",
        f"`{slug}_drift_events_total` — counter of drift incidents escalated to Sentinel (Prometheus, cause-scoped)",
        f"Grafana board `{name} — Sovereign Operations` with corridor, rail, persona and jurisdiction drill-downs",
        f"KorePulse topic `korenet.{slug}.events` with envelopes keyed by UETR where applicable",
    ]
    evidence = [
        (
            f"{name} envelope ledger",
            "SHA-256 content hash anchored on KoreChain + BTC + ETH triple anchor",
        ),
        (
            f"{name} quorum-decision tape",
            "BLS threshold signature + KoreChain anchor per tape window",
        ),
        (
            f"{name} drift-audit pack",
            "Multi-layer reconciliation bundle + LICK seal + KoreAudit retention",
        ),
        (
            f"{name} regulator-lens bundle",
            "Per-regulator lens + cover sheet quorum signature + KoreChain anchor",
        ),
        (
            f"{name} runbook execution log",
            "Per-runbook action log + operator persona signature + KoreAudit retention",
        ),
    ]
    return {
        "slo": slos,
        "runbooks": runbooks,
        "observability": observability,
        "evidence": evidence,
    }


OPERATIONS_W08: dict[str, dict] = {slug: _operations_for(slug) for slug in _SEEDS}


# ---------------------------------------------------------------------------
# content/interfaces.py INTERFACES entries
# ---------------------------------------------------------------------------

INTERFACES_W08: dict[str, list[tuple[str, str, str]]] = {
    slug: list(seed["interfaces"]) for slug, seed in _SEEDS.items()
}


# ---------------------------------------------------------------------------
# content/appendices.py ADJACENCY entries
# ---------------------------------------------------------------------------

ADJACENCY_W08: dict[str, dict] = {
    slug: {
        "upstream": list(seed["adj_upstream"]),
        "downstream": list(seed["adj_downstream"]),
    }
    for slug, seed in _SEEDS.items()
}


# ---------------------------------------------------------------------------
# content/appendices.py DEPLOYMENT entries — image tag uses SHA256(slug)[:12].
# ---------------------------------------------------------------------------


def _deployment_for(slug: str) -> dict[str, str]:
    s = _SEEDS[slug]
    name = s["name"]
    mod = s["module"]
    image_hex = _ihash(slug)
    return {
        "target": f"AKS cluster `akskoreneet` — {slug} namespace",
        "namespace": f"{slug}-prod",
        "runtime": f".NET 10 (`{mod}.csproj`) + gRPC",
        "image": f"kmsacr.azurecr.io/{slug}:v1.0.0-g{image_hex}",
        "replicas": (
            f"4 ingress / 4 quorum-signer / 4 anchor / 2 drift-detector / 2 {name.lower()}-grpc"
        ),
        "resources": (
            "2 vCPU / 4Gi per replica; HSM-backed pod for quorum signing; NVMe-backed persistent volume "
            "for the envelope tape"
        ),
    }


DEPLOYMENT_W08: dict[str, dict[str, str]] = {
    slug: _deployment_for(slug) for slug in _SEEDS
}


# ---------------------------------------------------------------------------
# content/appendices.py RISK_REGISTER entries — slug-specific + one common tail.
# ---------------------------------------------------------------------------


def _risks_for(slug: str) -> list[tuple[str, str, str, str]]:
    s = _SEEDS[slug]
    prefix = s["name"][:3].upper()
    rows: list[tuple[str, str, str, str]] = []
    for idx, (desc, rating, control) in enumerate(s["risks"], 1):
        rid = f"RR-{prefix}-{idx:02d}"
        rows.append((rid, desc, rating, control))
    return rows


RISK_REGISTER_W08: dict[str, list[tuple[str, str, str, str]]] = {
    slug: _risks_for(slug) for slug in _SEEDS
}


# ---------------------------------------------------------------------------
# content/appendices.py REFERENCES entries
# ---------------------------------------------------------------------------

_BASE_REFS: list[str] = [
    "IETF RFC 9562 — UUID v4 (UETR derivative used across KoreNet)",
    "IETF RFC 9380 — BLS threshold signatures",
    "NIST FIPS 180-4 — SHA-256",
    "NIST SP 800-57 — Key management",
    "ISO 27001 Annex A.9 / A.12 / A.14 — Access, operations and secure development",
]


REFERENCES_W08: dict[str, list[str]] = {
    slug: (
        [f"{fw} — {app}" for (fw, app) in seed["regulatory"]]
        + list(_BASE_REFS)
        + list(seed["refs_extra"])
    )
    for slug, seed in _SEEDS.items()
}


__all__ = [
    "MODULES_W08",
    "ORDER_W08",
    "DOCTRINE_W08",
    "ARCHITECTURE_W08",
    "SECURITY_W08",
    "OPERATIONS_W08",
    "INTERFACES_W08",
    "ADJACENCY_W08",
    "DEPLOYMENT_W08",
    "RISK_REGISTER_W08",
    "REFERENCES_W08",
]
