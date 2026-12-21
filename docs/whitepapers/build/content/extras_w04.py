"""
Parallel-10 worker W04 — Tier B generator-driven module white-papers.

Eight sovereign-grade whitepapers for the KoreNet modules that operate the
routing, transport, custody, passport, payments, values/tiering and cluster
diagnostic surfaces of the Kore Nation:

  - KoreRouter     (KN-WP-062) — sovereign multi-rail routing engine
  - KoreTunnel     (KN-WP-063) — perpetual signaling tunnel fabric
  - KoreSafe       (KN-WP-064) — multi-chain institutional digital-asset safe
  - KorePassport   (KN-WP-065) — cross-jurisdiction identity passport
  - KorePay        (KN-WP-066) — institutional payment execution module
  - KorePayX       (KN-WP-067) — high-velocity payment execution lane
  - KoreValues     (KN-WP-068) — tier-policy and values-governance engine
  - KoreDoctor     (KN-WP-069) — sovereign Kubernetes diagnostic agent

Authoring pattern (per AUTHORING_BRIEF_PARALLEL10.md — Tier B generator):

  * MODULES_W04 and DOCTRINE_W04 are hand-authored, slug-specific, and
    carry the constitutional pillars / flow / integrations / metrics /
    doctrine prose for each module.
  * ARCHITECTURE_W04, SECURITY_W04, OPERATIONS_W04, INTERFACES_W04,
    ADJACENCY_W04, DEPLOYMENT_W04, RISK_REGISTER_W04 and REFERENCES_W04
    are produced by a small set of generator helpers that weave
    slug-specific seeds (service class names, domain nouns, regulatory
    anchors, threat scenarios, image tags, replica topology) into the
    sovereign-standard scaffolding used across the KoreNet pack.

Content derives from the production source trees:

  * KoreRouter.Module/{Controllers,Services,Protos,Program.cs}
  * KoreTunnel.Module/{Services,Program.cs}
  * KoreSafe.Module/{Services,Program.cs}
    (uses KoreChain.Validators: BitcoinCore, Ethereum, TRON, BSC)
  * KorePassport.Module/{Controllers,Services,Protos,Program.cs}
    (uses Common.Fabric Passport + ValidationPipelineService)
  * KorePay.Module/{Services,Protos,Program.cs}
  * KorePayX.Module/Services (UETR search lane)
  * KoreValues.Module/{Services,Configuration,Program.cs}
    (TierPolicyService + LickSigner + MilitaryGradeSecurity)
  * cmd/koredoctor/main.go + Infrastructure/koredoctor (Go cobra scanner)
"""

from __future__ import annotations

from typing import Callable


# ---------------------------------------------------------------------------
# MODULES_W04 — hand-authored, slug-specific
# ---------------------------------------------------------------------------

MODULES_W04: dict[str, dict] = {
    "korerouter": {
        "name": "KoreRouter",
        "tagline": "Sovereign multi-rail payment routing engine with corridor-aware optimal-path selection and UETR-indexed hop attestation",
        "classification": "Core Platform · Routing",
        "reference": "KN-WP-062",
        "pillars": [
            (
                "Rail-Aware Routing",
                "Every route selected against live rail posture and corridor schedule",
            ),
            (
                "Corridor Sovereignty",
                "Corridors define the admissible rail set; out-of-corridor rails refused pre-flight",
            ),
            (
                "Optimal-Path Engine",
                "Cost / latency / reliability / compliance matrix drives selection",
            ),
            (
                "UETR Hop Attestation",
                "Every hop carries the same UETR and produces a signed receipt",
            ),
            (
                "Compliance-Gated Routing",
                "Sanctions, travel-rule and jurisdiction baked into selection, not bolted on",
            ),
            (
                "Fail-Closed Fallback",
                "Rail degradation triggers attested fail-over or a sovereign halt — never silent drop",
            ),
            (
                "LICK-Sealed Path",
                "The complete path is LICK-sealed and anchored at the moment of selection",
            ),
        ],
        "flow": ["Request", "Evaluate", "Select", "Attest", "Dispatch"],
        "integrations": [
            "railsync",
            "corridormanagement",
            "koreoracle",
            "sentinel",
            "koreledger",
            "onofframp",
            "nostromanagement",
            "fx",
        ],
        "metrics": [
            (
                "Route-selection p99",
                "≤ 40 ms",
                "request arrival → selected path emitted",
            ),
            (
                "Rail-degraded fail-over p95",
                "≤ 500 ms",
                "degradation signal → alternate path attested",
            ),
            (
                "Path-attestation coverage",
                "100%",
                "every dispatched leg carries a LICK-sealed path",
            ),
            ("Out-of-corridor refusal", "100%", "no dispatch on unprovisioned rail"),
            (
                "Cost-optimality deviation",
                "≤ 3%",
                "vs. post-hoc optimal path measured by OmniView",
            ),
        ],
    },
    "koretunnel": {
        "name": "KoreTunnel",
        "tagline": "Sovereign signaling tunnel fabric for perpetual cross-corridor settlement and encrypted counterparty channels",
        "classification": "Core Platform · Transport",
        "reference": "KN-WP-063",
        "pillars": [
            (
                "Perpetual Settlement",
                "Always-on settlement channel between bound counterparties",
            ),
            (
                "End-to-End Encryption",
                "Tunnel-level TLS 1.3 with mutual auth plus payload LICK seal",
            ),
            ("Counterparty Bind", "KoreID-bound endpoint pairs — no anonymous tunnels"),
            (
                "Heartbeat Enforcement",
                "Idle tunnels cryptographically demoted; stale tunnels refused on re-use",
            ),
            (
                "Replay Immunity",
                "Deterministic-nonce every frame; duplicate frames rejected at the edge",
            ),
            (
                "Sovereign Observability",
                "KorePulse visibility at tunnel, connection and endpoint level",
            ),
            (
                "Quorum Teardown",
                "Unilateral teardown on one side only; governed teardown requires quorum",
            ),
        ],
        "flow": ["Provision", "Handshake", "Transport", "Heartbeat", "Teardown"],
        "integrations": [
            "koreid",
            "korevault",
            "korepulse",
            "railsync",
            "sentinel",
            "koremesh",
            "korenet-api",
            "koreorchestrator",
        ],
        "metrics": [
            (
                "Tunnel establishment p99",
                "≤ 250 ms",
                "request → encrypted frames ready",
            ),
            (
                "Heartbeat loss-tolerance",
                "≤ 3 consecutive misses",
                "before demotion and re-handshake",
            ),
            ("Frame integrity", "100%", "MAC-verified on every frame"),
            (
                "Perpetual-settlement uptime",
                "≥ 99.995%",
                "per bound counterparty pair, rolling 30d",
            ),
            (
                "Stale-tunnel re-use refusal",
                "100%",
                "no traffic accepted on demoted tunnel",
            ),
        ],
    },
    "koresafe": {
        "name": "KoreSafe",
        "tagline": "Sovereign institutional digital-asset safe with multi-chain validator-backed custody (Bitcoin · Ethereum · TRON · BSC)",
        "classification": "Core Platform · Custody",
        "reference": "KN-WP-064",
        "pillars": [
            (
                "Multi-Chain Custody",
                "Bitcoin, Ethereum, TRON and Binance Smart Chain first-class — no bridged proxies, no synthetic wrappers",
            ),
            (
                "Validator-Backed Witness",
                "Every on-chain claim witnessed by a KoreChain validator stake with slashing accountability",
            ),
            (
                "Quorum Withdrawal",
                "m-of-n sovereign signer release — no single-signer movement, no break-glass override",
            ),
            (
                "Address-Book Sovereignty",
                "Every destination quorum-provisioned; off-book addresses refused at proposal with a signed refusal envelope",
            ),
            (
                "Chain-Reorg Tolerance",
                "Per-chain confirmation envelopes; no release inside the reorg window, regardless of business pressure",
            ),
            (
                "Double-Anchoring",
                "Every movement anchored on KoreChain and on the originating external chain, producing a two-chain cryptographic proof",
            ),
            (
                "Fee-Envelope Governance",
                "Chain fees bounded by a signed oracle envelope; out-of-envelope fees trigger quorum review before broadcast",
            ),
            (
                "HSM-Sealed Signer Set",
                "Sovereign signer keys custodied in FIPS 140-3 Level 3 HSMs via KoreVault; signers never leave the secure boundary",
            ),
            (
                "Fail-Closed Safekeeping",
                "A safe that cannot cryptographically prove its state cannot move value — the system halts rather than guess",
            ),
        ],
        "flow": ["Seed", "Lock", "Witness", "Release", "Anchor"],
        "integrations": [
            "korevault",
            "korechain",
            "koreid",
            "sentinel",
            "koreledger",
            "bitcoinservice",
            "cryptohostservice",
            "onofframp",
            "koreoracle",
            "omniview",
            "lick",
        ],
        "metrics": [
            (
                "Withdrawal quorum-seal p99",
                "≤ 8 s",
                "quorum complete → on-chain broadcast",
            ),
            (
                "On-chain confirmation honouring",
                "100%",
                "no release inside the declared reorg window",
            ),
            (
                "Unauthorised address-book mutation",
                "0",
                "every mutation quorum-provisioned",
            ),
            (
                "Validator-witness coverage",
                "100%",
                "every move witnessed by a staked validator",
            ),
            (
                "Double-anchor latency p95",
                "≤ 10 minutes",
                "ledger print → external + KoreChain anchor",
            ),
            (
                "HSM signing availability",
                "≥ 99.99%",
                "per-signer HSM availability over a 30-day window",
            ),
            (
                "Fee-envelope adherence",
                "100%",
                "broadcasts within the signed oracle fee envelope",
            ),
        ],
    },
    "korepassport": {
        "name": "KorePassport",
        "tagline": "Sovereign cross-jurisdiction identity passport with KoreID-bound persona attestations and validation-pipeline gating",
        "classification": "Core Platform · Identity Passport",
        "reference": "KN-WP-065",
        "pillars": [
            (
                "KoreID Binding",
                "Every passport rooted in a persistent, revocable KoreID persona",
            ),
            (
                "Jurisdiction Envelope",
                "Per-jurisdiction attestation set composed from accredited issuers",
            ),
            (
                "Validation-Pipeline Gating",
                "Every issuance driven by the ValidationPipelineService in Common.Fabric",
            ),
            (
                "Global Context Awareness",
                "Passport decisions composed against the GlobalContextService",
            ),
            (
                "Revocation Immediacy",
                "Any revocation propagated to all consumers within the finality window",
            ),
            (
                "Audit Replay",
                "Full passport lifecycle replayable from anchored evidence",
            ),
            (
                "No Surveillance Leakage",
                "Verification yields entitlement, not personal data — minimum disclosure by design",
            ),
        ],
        "flow": ["Apply", "Validate", "Attest", "Issue", "Maintain"],
        "integrations": [
            "koreid",
            "korevault",
            "sentinel",
            "regulatorygateway",
            "koreledger",
            "korechain",
            "omniview",
            "korenet-api",
        ],
        "metrics": [
            (
                "Passport issuance p95",
                "≤ 10 s",
                "validated application → signed passport",
            ),
            (
                "Revocation propagation p99",
                "≤ 1 s",
                "revoke event → all consumers updated",
            ),
            (
                "Validation-pipeline coverage",
                "100%",
                "no issuance outside the pipeline",
            ),
            (
                "Minimum-disclosure conformance",
                "100%",
                "verifier receives entitlement only",
            ),
            (
                "Replay determinism",
                "100%",
                "anchored evidence reconstructs lifecycle byte-identical",
            ),
        ],
    },
    "korepay": {
        "name": "KorePay",
        "tagline": "Sovereign institutional payment execution module with FabricData-backed posting and UETR-indexed lifecycle",
        "classification": "Core Platform · Payments",
        "reference": "KN-WP-066",
        "pillars": [
            (
                "FabricData-Backed Posting",
                "Every payment posts through the gRPC Fabric.Data persistence layer",
            ),
            (
                "UETR Lifecycle",
                "State of every payment is keyed and observable by UETR, end to end",
            ),
            (
                "Sovereign Compliance Envelope",
                "Every leg passes the Sentinel screen and the corridor posture",
            ),
            (
                "Idempotent Execution",
                "Duplicate submissions short-circuit to the prior attestation — no double-post",
            ),
            (
                "Audit-First",
                "Every hand-off produces an audit-trail entry before the transition fires",
            ),
            (
                "Fail-Closed Recovery",
                "Pending payments are held and governance-reviewed — never silently reversed",
            ),
            (
                "Corridor-Native Dispatch",
                "Each payment leg dispatched to the corridor-declared rail",
            ),
        ],
        "flow": ["Accept", "Validate", "Post", "Dispatch", "Reconcile"],
        "integrations": [
            "koreid",
            "korevault",
            "sentinel",
            "koreledger",
            "railsync",
            "corridormanagement",
            "koreaudit",
            "onofframp",
        ],
        "metrics": [
            ("Payment p95 end-to-end (domestic)", "≤ 5 s", "submit → rail-confirmed"),
            (
                "Idempotency-key uniqueness",
                "100%",
                "duplicate submissions detected and short-circuited",
            ),
            ("Audit-trail coverage", "100%", "every transition recorded pre-emission"),
            (
                "Pending-payment silent-clear rate",
                "0",
                "no clear without governance review",
            ),
            ("UETR search p99", "≤ 20 ms", "UETR → full payment record"),
        ],
    },
    "korepayx": {
        "name": "KorePayX",
        "tagline": "Sovereign high-velocity payment execution lane for instant and high-frequency rails with deterministic UETR search",
        "classification": "Core Platform · Payments Express",
        "reference": "KN-WP-067",
        "pillars": [
            (
                "High-Velocity Rails",
                "Instant and request-to-pay lanes first-class; micro-batching where rails demand",
            ),
            (
                "Deterministic UETR Search",
                "Sub-millisecond lookup across active and historical express payments",
            ),
            (
                "Sovereign Rate-Limit Envelope",
                "Per-corridor, per-counterparty, per-hour envelope — breach = hold",
            ),
            (
                "Request-to-Pay Compatibility",
                "Native R2P envelope surfaces (creditor / debtor initiation)",
            ),
            (
                "Hot / Cold Split",
                "Active payments served from hot shard, historical from cold archive — same UETR",
            ),
            (
                "Fail-Closed Rate Limiter",
                "Envelope breach holds the leg; no silent drop of a customer instruction",
            ),
            (
                "Express-Lane Evidence",
                "Each express payment carries a reduced but complete evidence envelope",
            ),
        ],
        "flow": ["Admit", "Rate-Check", "Execute", "Index", "Attest"],
        "integrations": [
            "korepay",
            "railsync",
            "sentinel",
            "koreledger",
            "corridormanagement",
            "koreoracle",
            "omniview",
            "paymentfinality",
        ],
        "metrics": [
            ("UETR lookup p99", "≤ 5 ms", "UETR → express payment record"),
            (
                "Instant-rail finality p99",
                "≤ 1.5 s",
                "submit → rail-confirmed on instant corridor",
            ),
            (
                "Rate-envelope hold coverage",
                "100%",
                "no drop on breach — hold-or-execute",
            ),
            (
                "Hot-shard hit rate",
                "≥ 99.5%",
                "active-window lookups served from hot shard",
            ),
            ("R2P round-trip p95", "≤ 4 s", "R2P request → creditor reply"),
        ],
    },
    "korevalues": {
        "name": "KoreValues",
        "tagline": "Sovereign tier-policy and values-governance engine expressing the constitutional pricing and entitlement posture of the Kore Nation",
        "classification": "Core Platform · Policy & Tiering",
        "reference": "KN-WP-068",
        "pillars": [
            (
                "Constitutional Tiering",
                "Every persona carries a sovereign tier — never ad-hoc, never inferred",
            ),
            (
                "Policy-Driven Pricing",
                "Pricing derived from an attested policy bundle, not operator discretion",
            ),
            (
                "Entitlement Envelope",
                "Tier → entitlement mapping is a single, quorum-provisioned table",
            ),
            (
                "Quorum-Provisioned Tier Changes",
                "No tier escalation or demotion without quorum sign-off",
            ),
            (
                "Military-Grade Hardening",
                "LICK signing plus IntrusionDetectionSystem on every mutation path",
            ),
            (
                "Audit-Replayable Tier History",
                "Every tier change anchored on KoreChain and replayable",
            ),
            (
                "No Hidden Rebates",
                "All off-list pricing is a quorum-signed exception, anchored and disclosed",
            ),
        ],
        "flow": ["Admit", "Classify", "Price", "Attest", "Enforce"],
        "integrations": [
            "koreid",
            "sentinel",
            "koreledger",
            "korechain",
            "lick",
            "omniview",
            "regulatorygateway",
            "koreorchestrator",
        ],
        "metrics": [
            ("Tier-evaluation p99", "≤ 20 ms", "persona → tier decision"),
            ("Unauthorised tier-change rate", "0", "every change quorum-attested"),
            (
                "Entitlement-envelope coverage",
                "100%",
                "no persona operates outside the envelope",
            ),
            (
                "Pricing-policy attestation freshness",
                "≤ 24 h",
                "active bundle anchored within 24-hour window",
            ),
            (
                "Exception-disclosure coverage",
                "100%",
                "off-list pricing surfaced to RegulatoryGateway",
            ),
        ],
    },
    "koredoctor": {
        "name": "KoreDoctor",
        "tagline": "Sovereign Kubernetes diagnostic and self-healing agent for the KoreNet AKS estate with dry-run discipline and quorum-gated mutations",
        "classification": "Core Platform · Cluster Health",
        "reference": "KN-WP-069",
        "pillars": [
            (
                "Dry-Run First",
                "Every diagnosis yields a plan; mutations require explicit quorum opt-in",
            ),
            (
                "Incident Correlation",
                "Pending, crashing and image-pull pods correlated against fabric events",
            ),
            (
                "Production Guard",
                "The --force-prod flag is required to touch production namespaces",
            ),
            (
                "KorePulse Emission",
                "Every scan emits a KorePulse signal for OmniView and QU.E.S.T.",
            ),
            (
                "Sentinel Escalation",
                "Severity-tiered auto-escalation to the sovereign operator console",
            ),
            (
                "Sovereign Evidence",
                "Every `apply` is LICK-signed and KoreChain-anchored before it runs",
            ),
            (
                "Namespace-Scoped Authority",
                "KoreDoctor refuses to act outside declared namespaces",
            ),
        ],
        "flow": ["Scan", "Diagnose", "Plan", "Quorum", "Heal"],
        "integrations": [
            "korepulse",
            "sentinel",
            "korechain",
            "lick",
            "koreid",
            "omniview",
            "kors-golive",
            "koreorchestrator",
        ],
        "metrics": [
            ("Scan coverage", "100%", "declared namespaces fully enumerated per cycle"),
            (
                "Unauthorised production mutation",
                "0",
                "no prod apply without --force-prod + quorum",
            ),
            (
                "Incident MTTR (apply mode)",
                "≤ 5 minutes",
                "incident detected → workload healthy",
            ),
            (
                "False-positive incident rate",
                "≤ 1%",
                "diagnosis vs. operator review outcome",
            ),
            (
                "Evidence-anchor completeness",
                "100%",
                "every apply carries a LICK-signed anchor",
            ),
        ],
    },
}


ORDER_W04: list[str] = [
    "korerouter",
    "koretunnel",
    "koresafe",
    "korepassport",
    "korepay",
    "korepayx",
    "korevalues",
    "koredoctor",
]


# ---------------------------------------------------------------------------
# DOCTRINE_W04 — hand-authored, slug-specific (3-4 paragraphs per slug)
# ---------------------------------------------------------------------------

DOCTRINE_W04: dict[str, str] = {
    "korerouter": (
        "KoreRouter is the sovereign routing organ of the Kore Nation. It is the "
        "module that converts a payment instruction into a named rail path, carrying "
        "the UETR of the instruction across every hop and producing a single LICK-"
        "sealed attestation that binds the selected path to the corridor posture, "
        "the sanctions envelope, the FX rate window and the liquidity position at "
        "the instant of selection. Routing in the Kore Nation is not heuristic — it "
        "is a constitutional act, because the choice of rail determines the "
        "jurisdictional surface a value-movement crosses.\n\n"
        "KoreRouter operates an optimal-path engine that composes live RailSync "
        "posture, CorridorManagement admissibility, KoreOracle reference rates, "
        "Sentinel sanctions state and NostroManagement correspondent coverage into "
        "a deterministic cost / latency / reliability / compliance vector. A route "
        "is only admissible if every rail on the path is `OPEN`, every corridor is "
        "provisioned, every counterparty is unscreened by Sentinel, and every FX "
        "leg is quotable inside the sovereign envelope published by KoreOracle. "
        "Routes that cannot satisfy the vector are refused at source rather than "
        "dispatched into a degraded rail.\n\n"
        "Every dispatched hop produces a signed hop-receipt that is indexed by the "
        "same UETR, so OmniView can reconstruct the full hop chain from the "
        "KoreRouterUetrSearchService without reconciling against the rail's own "
        "tracking. The LICK-sealed path is anchored on KoreChain at the moment of "
        "selection so that a rail that later corrupts or reorders a hop cannot "
        "rewrite the attested path; the anchored record is authoritative.\n\n"
        "Under sovereign doctrine KoreRouter fails closed on any routing "
        "ambiguity. A corridor in the `DEGRADED` or `FROZEN` state is not routable. "
        "A rail whose RailSync posture is stale is not routable. A counterparty "
        "with an open Sentinel escalation is not routable. In every such case the "
        "module emits a `route.refused` KorePulse signal and returns a sovereign "
        "refusal to the upstream caller, with the evidence envelope attached."
    ),
    "koretunnel": (
        "KoreTunnel is the sovereign signaling tunnel fabric of the Kore Nation. "
        "It is the module that establishes and maintains encrypted, KoreID-bound, "
        "perpetual channels between counterparty endpoints so that settlement "
        "messaging, price streaming, quorum signatures and incident signals travel "
        "over a medium the Kore Nation itself has arranged, not over a best-effort "
        "public path. The fabric is operated under the doctrine that transport is "
        "a sovereign act — the line the value-signal travels on must be attested "
        "end-to-end.\n\n"
        "A KoreTunnel tunnel is a triple of `Tunnel`, `Connection` and `Endpoint`, "
        "all KoreID-bound and all LICK-sealed at handshake. The handshake "
        "establishes TLS 1.3 with mutual authentication, derives the per-frame "
        "deterministic nonce key and registers the pair with KorePulse so that "
        "every frame carried is individually observable. The tunnel is paired "
        "with a PerpetualSettlementService channel when the counterparty pair has "
        "declared a continuous-settlement mandate, so that settlement messaging "
        "does not pay the handshake cost on every payment leg.\n\n"
        "Heartbeat discipline is strict. The KoreTunnel service emits a "
        "cryptographic heartbeat at a declared cadence and demotes any tunnel "
        "whose heartbeat misses three consecutive intervals. A demoted tunnel is "
        "not usable — any traffic submitted on it is rejected at the edge, the "
        "demotion is anchored on KoreChain, and the re-establishment path is "
        "either a fresh handshake or a quorum-signed tunnel-reinstatement "
        "envelope.\n\n"
        "KoreTunnel fails closed on any integrity anomaly. A frame whose MAC is "
        "invalid is dropped and the tunnel is demoted. A tunnel whose endpoint "
        "certificate is revoked by KoreID is torn down inside the finality window. "
        "A heartbeat that arrives from an unexpected IP or with an unexpected "
        "deterministic nonce triggers an immediate Sentinel escalation. Under "
        "sovereign doctrine a tunnel whose integrity is in doubt is a tunnel that "
        "does not carry value-signal."
    ),
    "koresafe": (
        "KoreSafe is the sovereign institutional digital-asset safe of the Kore "
        "Nation. It is the custody module that holds Bitcoin, Ethereum, TRON and "
        "Binance Smart Chain value on behalf of institutional counterparties and "
        "sovereign-operator desks under a quorum-governed, validator-witnessed, "
        "double-anchored custody regime. The safe is operated on the principle "
        "that custody is a cryptographic demonstration, not an operational "
        "assertion — a safe that cannot prove its state on both the external "
        "chain and on KoreChain cannot move value.\n\n"
        "Every movement out of KoreSafe is gated by an m-of-n quorum of sovereign "
        "signers registered by KoreID and by a validator witness drawn from the "
        "KoreChain validator set — BitcoinCoreValidatorService for BTC, "
        "EthereumValidatorService for ETH, TronValidatorService for TRON, and "
        "BscValidatorService for BSC. The destination address must be on the "
        "quorum-provisioned address book; off-book destinations are refused. "
        "Release is anchored on both KoreChain and on the originating external "
        "chain inside the declared anchor window, and the anchored record is the "
        "authoritative statement of the safe's position.\n\n"
        "Chain reorganisation is treated as a first-class operational risk. Every "
        "chain declares a minimum confirmation envelope — Bitcoin six blocks, "
        "Ethereum epoch-final, TRON solidified, BSC fifteen blocks — and KoreSafe "
        "refuses to release against any on-chain claim inside the envelope. "
        "Reorg detection emits a KorePulse signal and, if the reorg retracts a "
        "previously-honoured inbound, demotes the safe to an investigation state "
        "until the quorum ratifies the position.\n\n"
        "Under sovereign doctrine KoreSafe does not operate on a single-signer "
        "basis, does not retain keys outside KoreVault-backed HSM sealing, does "
        "not accept withdrawal instructions that cannot be validated by the "
        "corresponding KoreChain validator, and does not process movement whose "
        "quorum or anchor is incomplete. The safe's sovereign posture is fail-"
        "closed at every layer."
    ),
    "korepassport": (
        "KorePassport is the sovereign cross-jurisdiction identity-passport "
        "organ of the Kore Nation. It carries the constitutional responsibility "
        "for issuing and maintaining the persona-attestation packets that allow "
        "institutional and sovereign personas to operate across jurisdictions "
        "under a single, KoreID-bound identity. A KorePassport passport is not a "
        "credential — it is an attested, revocable envelope of persona claims "
        "bound to the persona's KoreID signing certificate and composed against "
        "the GlobalContextService.\n\n"
        "Issuance is driven by the ValidationPipelineService in Common.Fabric. "
        "Every application passes through a pipeline of pluggable validators — "
        "document authenticity, sanctions screening, counterparty cross-check, "
        "jurisdiction conformance, prior-passport disambiguation — and a "
        "pass-through produces a LICK-sealed passport whose jurisdiction-envelope "
        "table enumerates the jurisdictions under which the persona may act. A "
        "failing validator produces a hard rejection with a signed evidence "
        "packet that is retained in KoreVault for the governance-review window.\n\n"
        "Revocation is immediate and propagating. When KoreID revokes the "
        "underlying persona certificate, or when a downstream jurisdiction "
        "signals a revocation event, KorePassport emits a revocation envelope "
        "within the finality window and all passport-verifying surfaces across "
        "the Kore Nation refuse further use of the passport. Verification surfaces "
        "receive an entitlement statement, not the underlying persona data — "
        "KorePassport is designed on the principle of minimum disclosure.\n\n"
        "Under sovereign doctrine the passport is replayable and auditable but "
        "never speculative. A passport whose chain of anchored evidence is "
        "incomplete cannot be verified; a passport whose jurisdiction envelope "
        "is expired or whose policy binding is stale cannot operate; a passport "
        "whose underlying KoreID persona is revoked cannot authenticate. In "
        "each case the verifying surface receives a sovereign refusal and an "
        "anchored evidence reference, not an error."
    ),
    "korepay": (
        "KorePay is the sovereign institutional payment execution module of the "
        "Kore Nation. It is the module through which payment instructions that "
        "have been admitted into the platform — by KoreNet.API, by "
        "KoreOrchestrator, by a corridor-native collector — are validated, "
        "posted against the FabricData-backed ledger, dispatched to the "
        "corridor-declared rail, and reconciled back to finality. Payment "
        "execution in the Kore Nation is not a best-effort act; every hand-off "
        "is audit-logged before it fires, and the complete lifecycle of every "
        "payment is observable by its UETR through the KorePayUetrSearchService.\n\n"
        "The pillar of KorePay is FabricData-backed posting. A payment leg is "
        "not considered posted until the Fabric.Data gRPC persistence layer has "
        "accepted the dual-entry against the sovereign chart-of-accounts, "
        "produced its canonical hash, and returned the UETR-indexed reference. "
        "The posting step is idempotent — resubmission of a leg under an "
        "existing UETR short-circuits to the prior attestation. Dispatch to the "
        "rail follows posting, never precedes it, so a rail that accepts a leg "
        "for which the ledger has not yet accepted the posting is not a "
        "possible state.\n\n"
        "The compliance envelope is enforced at admission and re-validated at "
        "dispatch. The counterparty identity is bound to a KoreID persona; the "
        "corridor posture is live per CorridorManagement; the sanctions screen "
        "is live per Sentinel; the source-of-funds envelope is verified for "
        "corridors that demand it. Any leg that fails any gate is held, the "
        "hold reason is recorded in the audit trail, and the governance-review "
        "queue is engaged; a held leg is never silently cleared.\n\n"
        "Under sovereign doctrine KorePay fails closed on any unresolved "
        "ambiguity. A pending leg whose rail-side confirmation is overdue is "
        "held, not timed out. A reconciliation break against KoreReconcile is "
        "held, not auto-resolved. A duplicate-UETR race is resolved by the "
        "idempotency register, not by ordering luck. The payment a customer "
        "entrusted to the Kore Nation is either executed in full, held under "
        "governance, or formally refused — there is no other outcome."
    ),
    "korepayx": (
        "KorePayX is the sovereign high-velocity payment execution lane of the "
        "Kore Nation. It is the module that carries instant, request-to-pay and "
        "high-frequency payment traffic on corridors where rail finality is "
        "measured in single-digit seconds and operator response must be sub-"
        "millisecond. KorePayX is paired with KorePay — it is not a parallel "
        "universe; it is a fast lane that shares the same UETR space, the same "
        "compliance envelope, the same FabricData-backed ledger and the same "
        "sovereign evidence class.\n\n"
        "The distinctive surface of KorePayX is deterministic UETR search. The "
        "KorePayXUetrSearchService exposes a sub-millisecond index across the "
        "active window and a bounded-latency archive across the historical "
        "window; an operator or a counterparty that presents a UETR receives "
        "the complete express-payment record, whether the UETR was executed "
        "minutes ago on an instant rail or years ago on a retired one. The "
        "hot / cold split is invisible to the caller and is governed by a "
        "sovereign retention policy.\n\n"
        "Rate-limit discipline in KorePayX is envelope-based, not drop-based. "
        "Every corridor carries a per-corridor, per-counterparty and per-hour "
        "envelope, and a leg that would breach the envelope is held — never "
        "dropped. The held leg is governance-reviewable inside a sovereign "
        "window, and the corridor owner has a defined runbook to either lift "
        "the envelope for the counterparty or to refuse the leg with an "
        "anchored explanation. The customer's instruction is preserved in "
        "either outcome.\n\n"
        "Under sovereign doctrine KorePayX remains fail-closed on every gate "
        "that KorePay enforces — compliance envelope, corridor posture, rail "
        "admissibility, reconciliation alignment — and additionally on the "
        "velocity gate. An instant rail whose finality latency exceeds the "
        "sovereign instant-rail envelope is not an instant rail; traffic "
        "against it is demoted to the KorePay slow lane, preserving velocity "
        "integrity on the express surface."
    ),
    "korevalues": (
        "KoreValues is the sovereign tier-policy and values-governance engine of "
        "the Kore Nation. It is the module that expresses, attests and enforces "
        "the constitutional pricing and entitlement posture applied to every "
        "persona that operates on the platform. In the Kore Nation pricing is "
        "never ad-hoc and tiering is never inferred — both are composed against "
        "a quorum-signed policy bundle that is anchored on KoreChain and "
        "retrieved by the TierPolicyService on every evaluation.\n\n"
        "The TierPolicyService is the authoritative source of the persona → tier "
        "mapping, the tier → entitlement mapping and the entitlement → pricing "
        "mapping. A persona carried by KoreID is resolved to a tier; the tier "
        "to an envelope of capabilities and limits; the envelope to a priced "
        "surface. The mapping is LICK-signed at the bundle level and verified "
        "at the evaluation level, so a tampered or stale bundle fails closed "
        "before it can influence a pricing decision.\n\n"
        "Changes to the tier mapping, to the entitlement envelope or to the "
        "pricing surface are treated as constitutional amendments. They require "
        "a sovereign operator quorum, they are anchored on KoreChain before "
        "they are promoted, they shadow-run for a declared window before they "
        "enforce, and they are reversible by the same quorum that promoted "
        "them. An off-list pricing exception is a quorum-signed envelope "
        "anchored and disclosed to RegulatoryGateway — never a silent override.\n\n"
        "KoreValues is hardened under the MilitaryGradeSecurity surface in "
        "Common.Fabric — every mutation path traverses LICK signing and the "
        "IntrusionDetectionSystem, every tier-change request is rate-gated "
        "against a sovereign envelope, and every mutation attempt outside the "
        "quorum envelope fails closed and emits a `values.breach` KorePulse "
        "signal with a Sentinel escalation."
    ),
    "koredoctor": (
        "KoreDoctor is the sovereign Kubernetes diagnostic and self-healing agent "
        "of the Kore Nation. It is the Go-native operator that continuously "
        "scans the KoreNet estate on AKS cluster `akskoreneet`, correlates "
        "pending, crashing and image-pull incidents across the `kore-api`, "
        "`kore-fabric` and supporting namespaces, and proposes — but never "
        "silently executes — the corrective action. The module is operated "
        "under a discipline that distinguishes sharply between diagnosis "
        "and mutation: diagnosis is always permitted; mutation is always "
        "quorum-gated.\n\n"
        "The default invocation of KoreDoctor is dry-run. Every incident "
        "surfaced by the diagnosis engine is accompanied by a plan — the "
        "exact set of Kubernetes operations that would heal the incident — "
        "and the plan is emitted as a KorePulse signal, an OmniView badge "
        "and a QU.E.S.T. operator card. A plan does not apply until the "
        "operator supplies `--apply` and, for production namespaces, "
        "`--force-prod` together with a sovereign-operator confirmation "
        "string. Apply in production is a quorum act.\n\n"
        "Every apply emits a LICK-signed evidence envelope that carries the "
        "incident reference, the plan hash, the operator KoreID signature, "
        "the confirmation string and the post-apply health posture. The "
        "envelope is anchored on KoreChain inside the finality window and "
        "the post-apply health is validated against a KorePulse cohort "
        "before the apply is marked clean. An apply that does not restore "
        "health escalates to Sentinel and the quorum is notified inside "
        "the incident-response window.\n\n"
        "Under sovereign doctrine KoreDoctor refuses to act outside its "
        "declared namespace scope, refuses to act without the health-"
        "evidence envelope, refuses to cascade mutations across namespaces "
        "without an explicit quorum authorisation, and refuses to operate "
        "in degraded mode against a cluster whose control-plane attestation "
        "is stale. A sovereign healer is sovereign only while its authority "
        "is continuously, cryptographically attested."
    ),
}


# ---------------------------------------------------------------------------
# Per-slug generator seeds.
#
# These seeds weave slug-specific facts (service-class names, domain nouns,
# regulatory anchors, threat scenarios, image hashes, replica topology) into
# the sovereign-standard scaffolding used to produce ARCHITECTURE / SECURITY /
# OPERATIONS / INTERFACES / ADJACENCY / DEPLOYMENT / RISK_REGISTER / REFERENCES
# entries. The seeds are dense and concrete — they name production types,
# production namespaces and production registries — so that the generator
# output remains slug-specific rather than templated boilerplate.
# ---------------------------------------------------------------------------

SEEDS_W04: dict[str, dict] = {
    "korerouter": {
        "primary_service_class": "KoreRouterService",
        "primary_interface": "IKoreRouterService",
        "grpc_class": "KoreRouterGrpcService",
        "uetr_search_class": "KoreRouterUetrSearchService",
        "optional_support_class": "OptimalRoutingService",
        "csproj_path": "KoreRouter.Module/KoreRouter.Module.csproj",
        "domain_noun": "route",
        "domain_noun_plural": "routes",
        "state_enum_name": "RouteState",
        "state_enum_values": "EVALUATED | SELECTED | DISPATCHED | CONFIRMED | REVERTED",
        "request_message": "RouteSelectionRequest",
        "receipt_message": "RouteAttestation",
        "primary_rpc": "SelectRoute",
        "corridor_examples": "kn-zar-za · kn-usd-us · kn-eur-eu · kn-gbp-uk · kn-aed-ae",
        "image_tag": "v1.0.0-gde38b1d61973",
        "namespace": "korerouter-prod",
        "replicas": "6 evaluator / 6 selector / 4 dispatcher / 2 uetr-search / 2 audit",
        "resources": "4 vCPU / 8Gi per selector replica; HPA on corridor-request depth",
        "runtime": ".NET 10 (`KoreRouter.Module.csproj`) + gRPC + REST controller surface",
        "threats": [
            (
                "Spoofing",
                "Fabricated corridor posture on the admissibility check",
                "CorridorManagement posture is LICK-signed and verified on every evaluation; unsigned posture fails closed.",
            ),
            (
                "Tampering",
                "Altered path after attestation, before dispatch",
                "The attested path is hash-sealed and anchored on KoreChain; any alteration between attest and dispatch fails the edge verifier.",
            ),
            (
                "Repudiation",
                "Counterparty denies the route their payment took",
                "Every hop emits a LICK-signed receipt indexed by UETR; KoreRouterUetrSearchService reconstructs the authoritative chain.",
            ),
            (
                "Information Disclosure",
                "Leak of rail-cost intelligence through the evaluator",
                "Evaluator inputs are lens-scoped per corridor owner; cross-lens reads require quorum authorisation.",
            ),
            (
                "Denial of Service",
                "Flood of selection requests saturating the evaluator",
                "Per-caller and per-corridor rate envelopes with Sentinel-backed escalation; HPA on evaluator backlog.",
            ),
            (
                "Elevation of Privilege",
                "Submission on an unprovisioned corridor",
                "Corridor set is quorum-provisioned through CorridorManagement; unprovisioned corridor requests refused pre-flight.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK seal on every attested path envelope",
            "SHA-256 canonical hash of path + corridor + rail set anchored on KoreChain",
            "KoreID-bound signer certificate on every hop receipt",
            "TLS 1.3 with mutual authentication on every evaluator → rail dispatcher channel",
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 17", "Operational risk in path selection"),
            ("SARB Directive NPS 1 / 2", "Domestic and cross-border payment integrity"),
            (
                "FATF Recommendation 16",
                "Wire-transfer transparency preserved across hops",
            ),
            ("ISO 27001 Annex A.13", "Communications security on inter-rail channels"),
            ("SOC 2 Type II", "Operational controls on the routing engine"),
        ],
        "slo": [
            ("Route-selection p99", "≤ 40 ms", "evaluator arrival → path emitted"),
            (
                "Fail-over latency p95",
                "≤ 500 ms",
                "degradation signal → alternate attested",
            ),
            ("Path-attestation coverage", "100%", "every dispatched leg"),
            ("Out-of-corridor refusal", "100%", "no dispatch on unprovisioned rail"),
            (
                "Audit-trail completeness",
                "100%",
                "every evaluator decision logged pre-dispatch",
            ),
        ],
        "runbooks": [
            (
                "Rail degradation",
                "RailSync posture for the selected rail moves to `DEGRADED`; live routes against the rail are drained; KoreRouter re-evaluates and emits an alternate path; undispatchable legs are held under governance.",
            ),
            (
                "Sanctions signal mid-flight",
                "Sentinel posts a live sanctions signal on a counterparty already on a dispatched path; KoreRouter emits a `route.recall` signal; RailSync engages the rail-side recall path; counterparty is held pending RegulatoryGateway review.",
            ),
            (
                "Corridor freeze",
                "CorridorManagement freezes a corridor; all in-flight routes on the corridor are held; new requests are refused with an attested refusal envelope.",
            ),
            (
                "Optimal-path deviation alarm",
                "OmniView detects a persistent deviation between selected and post-hoc optimal paths; a governance-review ticket is opened against the evaluator policy bundle.",
            ),
        ],
        "observability": [
            "KorePulse signals: `route.evaluated`, `route.selected`, `route.attested`, `route.dispatched`, `route.refused`, `route.recall`.",
            "Metrics: `selection_latency_ms`, `failover_latency_ms`, `attestation_coverage_pct`, `out_of_corridor_refusals`, `path_deviation_bps`.",
            "Traces: request → evaluator → selector → attestor → dispatcher → hop-receipt chain.",
            "Dashboards: Corridor Posture, Optimal-Path Deviation, Fail-over Latency, Refusal Heatmap.",
            "Per-leg UETR in structured logs across evaluator, selector and dispatcher.",
        ],
        "evidence": [
            (
                "Per-leg attested path envelope",
                "KoreChain anchor + KoreVault retained evidence",
            ),
            ("Per-hop signed receipt", "LICK-sealed receipt, UETR-indexed"),
            (
                "Corridor-posture snapshot",
                "CorridorManagement snapshot at selection instant",
            ),
            (
                "Evaluator-policy bundle",
                "Quorum-signed bundle with activation timestamp",
            ),
            (
                "Refusal envelope",
                "Signed refusal with corridor / sanctions / rail reason",
            ),
        ],
        "risks": [
            (
                "RR-KR-01",
                "Corridor-posture staleness at selection",
                "High",
                "Posture freshness gate + fail-closed on stale read + KorePulse alerting; residual Low.",
            ),
            (
                "RR-KR-02",
                "Evaluator policy-bundle tamper",
                "High",
                "Quorum-signed bundle + LICK verification on every evaluation + KoreChain anchor; residual Low.",
            ),
            (
                "RR-KR-03",
                "Rail mid-flight degradation",
                "Medium",
                "RailSync live posture + `route.recall` runbook + held-leg governance review; residual Low.",
            ),
            (
                "RR-KR-04",
                "Unprovisioned-rail dispatch attempt",
                "High",
                "CorridorManagement pre-flight refusal + signed refusal envelope; residual Low.",
            ),
            (
                "RR-KR-05",
                "Optimal-path deviation beyond sovereign envelope",
                "Medium",
                "OmniView deviation monitoring + policy-bundle review workflow; residual Medium.",
            ),
        ],
        "references": [
            "CPMI-IOSCO PFMI Principle 17 — Operational risk",
            "SARB Directive NPS 1 / 2 — Domestic and cross-border payment integrity",
            "FATF Recommendation 16 — Wire-transfer transparency",
            "ISO 20022 Business Justification BJ-2007-00096 — Routing message extensions",
            "ISO 27001 Annex A.13 — Communications security",
            "NIST FIPS 180-4 — SHA-256",
            "IETF RFC 8446 — TLS 1.3",
            "KoreNet internal: `KoreRouter.Module/Services/*` (KoreRouterService, KoreRouterGrpcService, OptimalRoutingService, KoreRouterUetrSearchService)",
            "KoreNet internal: `CorridorManagement.Module` — corridor admissibility and posture",
            "KoreNet internal: `RailSync.Module` — live rail posture",
        ],
        "interfaces": [
            (
                "Select an optimal route (gRPC)",
                "proto",
                """rpc SelectRoute(RouteSelectionRequest) returns (RouteAttestation);

message RouteSelectionRequest {
  string uetr = 1;                        // 36-char alphanumeric
  string corridor = 2;                    // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-aed-ae
  string originator_kid = 3;              // KoreID of the originator
  string beneficiary_kid = 4;             // KoreID of the beneficiary
  Money amount = 5;
  repeated string allowed_rails = 6;      // optional — subset of corridor-admissible rails
  string compliance_bundle_ref = 7;       // Sentinel bundle reference
}

message RouteAttestation {
  string uetr = 1;
  repeated Hop hops = 2;                  // ordered hops
  string attested_path_hash = 3;          // SHA-256 of canonical path
  string anchor_block = 4;                // KoreChain anchor block
  google.protobuf.Timestamp attested_at = 5;
  RouteState state = 6;                   // EVALUATED | SELECTED | DISPATCHED | CONFIRMED | REVERTED
}

message Hop {
  string rail = 1;                        // swift.mt103 | sadc-rtgs | target2 | fedwire | rtp.usd
  string nostro_account = 2;              // KoreTreasury handle
  Money leg_amount = 3;
  google.protobuf.Duration expected_latency = 4;
}
""",
            ),
            (
                "Evaluate-only preview (JSON over REST)",
                "json",
                """POST /v1/korerouter/evaluate
Authorization: Bearer <koreid-service-token>

{
  "uetr": "c7e2a94f1b08d3c6a5e9b1f0d7c4a3b2f5e8",
  "corridor": "kn-eur-eu",
  "originator_kid": "kid:eu_inst_b4c1e29f",
  "beneficiary_kid": "kid:za_inst_9d3c84ef",
  "amount": {"value": "5000000.00", "currency": "EUR"},
  "policy_bundle": "korerouter://bundle/2026q2-r3",
  "evaluate_only": true
}
""",
            ),
            (
                "UETR-indexed path lookup (CLI)",
                "bash",
                """korerouter search-uetr \\
    --uetr c7e2a94f1b08d3c6a5e9b1f0d7c4a3b2f5e8 \\
    --include-hops \\
    --include-anchor \\
    --report /var/evidence/korerouter/path-replay.json
""",
            ),
        ],
        "architecture": [
            (
                "KoreRouterService",
                "Authoritative routing orchestrator.",
                "Accepts `SelectRoute` requests from KoreNet.API and internal dispatchers, coordinates evaluation against RailSync and CorridorManagement, and emits the LICK-sealed path attestation. Lives in `KoreRouter.Module/Services/KoreRouterService.cs` and is surfaced via `KoreRouter.Module/Services/KoreRouterGrpcService.cs`.",
            ),
            (
                "OptimalRoutingService",
                "Cost / latency / reliability / compliance evaluator.",
                "Composes the admissibility vector by combining RailSync posture, CorridorManagement admissibility, KoreOracle reference rates, Sentinel sanctions state and NostroManagement correspondent coverage. Lives in `KoreRouter.Module/Services/OptimalRoutingService.cs` and applies the policy bundle referenced by the request.",
            ),
            (
                "CorridorPostureClient",
                "Live corridor-admissibility client.",
                "Subscribes to CorridorManagement posture streams and keeps a per-corridor freshness cache; evaluator reads are gated on a freshness SLA and fail closed when posture is stale.",
            ),
            (
                "RailSyncFeed",
                "Rail health and schedule feed.",
                "Maintains the live view of the rail estate — `OPEN`, `DEGRADED`, `FROZEN`, `QUARANTINED`, `CUT-OFF-APPROACHING` — and feeds the evaluator with rail-side latency envelopes.",
            ),
            (
                "PathAttestor",
                "LICK-seal composer.",
                "Computes the canonical hash over the selected hop set, seals the attestation with the service LICK key, and submits the attestation for KoreChain anchoring before dispatch proceeds.",
            ),
            (
                "Dispatcher",
                "Corridor-native rail hand-off.",
                "Hands each hop to the corridor-declared rail adapter, records the dispatch receipt against the UETR index, and coordinates hop-by-hop finality propagation.",
            ),
            (
                "HopReceiptLedger",
                "Per-hop receipt registry.",
                "Retains every signed hop-receipt keyed by `(uetr, hop_index)`; exposed to OmniView for live path reconstruction and to KoreRouterUetrSearchService for replay.",
            ),
            (
                "RecallController",
                "Mid-flight `route.recall` orchestrator.",
                "Engages when Sentinel or RailSync signals a change that invalidates an in-flight path; coordinates rail-side recall calls, reconciliation holds and governance queueing.",
            ),
            (
                "KoreRouterUetrSearchService",
                "UETR-indexed path-replay surface.",
                "Authoritative lookup implemented in `KoreRouter.Module/Services/KoreRouterUetrSearchService.cs`; serves OmniView, RegulatoryGateway and operator replays.",
            ),
            (
                "EvidenceArchiver",
                "Routing-evidence retention.",
                "Retains attested path envelopes, hop receipts, refusal envelopes, recall records and policy-bundle snapshots under the routing retention class mandated by RegulatoryGateway.",
            ),
        ],
        "adjacency_upstream": [
            ("koreid", "Originator / beneficiary persona bind"),
            ("corridormanagement", "Corridor admissibility and posture"),
            ("koreoracle", "Reference-rate envelope for FX-gated evaluations"),
            ("sentinel", "Sanctions / AML posture on counterparties"),
            ("nostromanagement", "Correspondent coverage per leg"),
            ("lick", "Path-attestation seal"),
        ],
        "adjacency_downstream": [
            ("koreledger", "Per-hop posting on finality"),
            ("railsync", "Hop-by-hop UV plane"),
            ("korechain", "Attested-path anchor"),
            ("omniview", "Live path-reconstruction lens"),
            ("regulatorygateway", "Recall / refusal disclosure lens"),
        ],
    },
    "koretunnel": {
        "primary_service_class": "KoreTunnelModuleService",
        "primary_interface": "IKoreTunnelService",
        "grpc_class": "KoreTunnelGrpcService",
        "uetr_search_class": "KoreTunnelUetrSearchService",
        "optional_support_class": "PerpetualSettlementService",
        "csproj_path": "KoreTunnel.Module/KoreTunnel.Module.csproj",
        "domain_noun": "tunnel",
        "domain_noun_plural": "tunnels",
        "state_enum_name": "TunnelState",
        "state_enum_values": "PROVISIONED | HANDSHAKING | ACTIVE | DEMOTED | TORN_DOWN",
        "request_message": "OpenTunnelRequest",
        "receipt_message": "TunnelReceipt",
        "primary_rpc": "OpenTunnel",
        "corridor_examples": "inst.eu.rtp · inst.za.rtgs · inst.us.fedwire · settlement.global.perpetual",
        "image_tag": "v1.0.0-gdde744305c02",
        "namespace": "koretunnel-prod",
        "replicas": "8 provisioner / 6 handshake / 12 transport / 4 heartbeat / 2 uetr-search",
        "resources": "2 vCPU / 4Gi per transport replica; HPA on live-connection depth",
        "runtime": ".NET 10 (`KoreTunnel.Module.csproj`) + gRPC + hardened TLS 1.3 channel",
        "threats": [
            (
                "Spoofing",
                "Counterparty endpoint impersonation on handshake",
                "Endpoint certificates are KoreID-bound; mutual-TLS with KoreID chain validation; unbound certificates refuse at handshake.",
            ),
            (
                "Tampering",
                "Mid-frame payload alteration",
                "Payload LICK seal plus per-frame MAC; any MAC mismatch drops the frame and demotes the tunnel.",
            ),
            (
                "Repudiation",
                "Counterparty denies a frame carried on the tunnel",
                "Every frame is MAC-logged with deterministic nonce; KoreTunnelUetrSearchService reconstructs the frame ledger.",
            ),
            (
                "Information Disclosure",
                "Side-channel observation of tunnel metadata",
                "Metadata-minimised envelopes; telemetry redacts endpoint counterparties at the pulse boundary.",
            ),
            (
                "Denial of Service",
                "Handshake-flood on a high-value endpoint",
                "Per-endpoint provisioning envelope + rate-limited handshake queue + Sentinel escalation on sustained flood.",
            ),
            (
                "Elevation of Privilege",
                "Re-use of a demoted tunnel",
                "Demoted tunnels are in a signed denial set; frames submitted on a demoted tunnel are rejected at the edge and anchored as a refusal.",
            ),
        ],
        "crypto": [
            "TLS 1.3 with mutual authentication on every tunnel handshake",
            "HMAC-SHA256 LICK seal on every payload envelope",
            "Deterministic nonce per frame derived from handshake KDF (HKDF-SHA256)",
            "SHA-256 canonical hash of tunnel-lifecycle envelope anchored on KoreChain",
        ],
        "regulatory": [
            ("ISO 27001 Annex A.10 / A.13", "Cryptography and communications security"),
            ("NIST SP 800-52 Rev. 2", "TLS configuration guidance"),
            ("CPMI-IOSCO PFMI Principle 17", "Operational risk on transport"),
            ("SOC 2 Type II", "Controls on secure transport"),
            ("DORA Article 9", "ICT security and resilience"),
        ],
        "slo": [
            ("Tunnel establishment p99", "≤ 250 ms", "provision → active"),
            ("Heartbeat miss-to-demotion", "≤ 3 misses", "consecutive-miss threshold"),
            ("Frame integrity", "100%", "MAC-verified"),
            ("Perpetual uptime", "≥ 99.995%", "30d rolling, per bound pair"),
            ("Demoted-tunnel refusal", "100%", "edge refuses demoted-tunnel frames"),
        ],
        "runbooks": [
            (
                "Heartbeat loss",
                "Three consecutive heartbeat misses demote the tunnel; counterparty is notified; re-handshake path engaged or quorum-signed reinstatement envelope requested.",
            ),
            (
                "MAC failure burst",
                "A burst of MAC failures triggers immediate demotion and a Sentinel `tunnel.integrity.breach` signal; KoreVault rotates the tunnel KDF material.",
            ),
            (
                "Endpoint certificate revocation",
                "KoreID revocation propagates within the finality window; active tunnels bound to the revoked cert are torn down; counterparty notified; re-provision requires a new KoreID cert.",
            ),
            (
                "Handshake flood",
                "Rate-limit envelope engages; Sentinel escalates sustained flood to corridor-level posture; non-admitted handshakes receive signed refusals.",
            ),
        ],
        "observability": [
            "KorePulse signals: `tunnel.provisioned`, `tunnel.active`, `tunnel.heartbeat`, `tunnel.demoted`, `tunnel.tornDown`, `tunnel.integrity.breach`.",
            "Metrics: `establishment_latency_ms`, `heartbeat_miss_count`, `mac_failure_rate`, `perpetual_uptime_pct`, `demoted_refusal_count`.",
            "Traces: provision → handshake → KDF derivation → transport → heartbeat → teardown.",
            "Dashboards: Tunnel Health, Heartbeat Discipline, MAC Integrity, Handshake Flood Monitor.",
            "Per-tunnel UETR in structured logs across the full lifecycle.",
        ],
        "evidence": [
            ("Tunnel-lifecycle envelope", "KoreChain anchor + KoreVault retained"),
            ("Handshake LICK seal", "Signed handshake envelope"),
            ("Heartbeat ledger", "Cryptographic heartbeat chain, anchored per cycle"),
            ("MAC-failure incident record", "Signed incident envelope"),
            ("Demotion record", "Quorum-visible demotion anchored on KoreChain"),
        ],
        "risks": [
            (
                "RR-KT-01",
                "Endpoint impersonation at handshake",
                "Catastrophic",
                "KoreID-bound mTLS + chain validation + handshake refusal envelope; residual Low.",
            ),
            (
                "RR-KT-02",
                "Heartbeat-failure silent propagation",
                "High",
                "Three-miss demotion + Sentinel escalation + denial-set enforcement; residual Low.",
            ),
            (
                "RR-KT-03",
                "KDF-material compromise",
                "Catastrophic",
                "KoreVault-retained KDF material + automated rotation on MAC burst + quorum-signed reinstatement; residual Low.",
            ),
            (
                "RR-KT-04",
                "Demoted-tunnel reuse attempt",
                "High",
                "Edge denial set + Sentinel `tunnel.replay.attempt` signal + anchored refusal; residual Low.",
            ),
            (
                "RR-KT-05",
                "Handshake-flood saturation",
                "Medium",
                "Rate-limit envelope + HPA on handshake pool + corridor posture demotion; residual Low.",
            ),
        ],
        "references": [
            "IETF RFC 8446 — TLS 1.3",
            "IETF RFC 5869 — HKDF",
            "NIST FIPS 180-4 — SHA-256",
            "NIST SP 800-52 Rev. 2 — TLS configuration guidance",
            "ISO 27001 Annex A.10 / A.13 — Cryptography and communications security",
            "DORA Article 9 — ICT security and resilience",
            "CPMI-IOSCO PFMI Principle 17 — Operational risk",
            "KoreNet internal: `KoreTunnel.Module/Services/KoreTunnelService.cs` (`KoreTunnelModuleService`)",
            "KoreNet internal: `KoreTunnel.Module/Services/PerpetualSettlementService.cs`",
            "KoreNet internal: `KoreTunnel.Module/Services/KoreTunnelUetrSearchService.cs`",
        ],
        "interfaces": [
            (
                "Open a sovereign tunnel (gRPC)",
                "proto",
                """rpc OpenTunnel(OpenTunnelRequest) returns (TunnelReceipt);

message OpenTunnelRequest {
  string tunnel_id = 1;
  string originator_endpoint_kid = 2;     // KoreID-bound endpoint
  string beneficiary_endpoint_kid = 3;
  string channel_class = 4;               // inst.eu.rtp | inst.za.rtgs | settlement.global.perpetual
  int32 heartbeat_interval_seconds = 5;
  bool perpetual_settlement = 6;
}

message TunnelReceipt {
  string tunnel_id = 1;
  string connection_id = 2;
  TunnelState state = 3;                  // PROVISIONED | HANDSHAKING | ACTIVE | DEMOTED | TORN_DOWN
  string kdf_fingerprint = 4;             // SHA-256 of the handshake KDF transcript
  google.protobuf.Timestamp active_at = 5;
}
""",
            ),
            (
                "Heartbeat envelope (JSON)",
                "json",
                """POST /v1/koretunnel/heartbeat
Authorization: Bearer <koreid-endpoint-token>

{
  "tunnel_id": "kt_2026q2_8b4f1e7a2c9d",
  "sequence": 482117,
  "nonce": "a3f1c9d78e4b6c2d5f0a1e7b8c9d0e2f",
  "mac": "hmac-sha256:0x9ef30c1a4d8b5f2a6c7e0b1d3f5a7c9e1b3d5f7a9c0e1b3d5f7a9c0e1b3d5f7a",
  "endpoint_health": "OK"
}
""",
            ),
            (
                "Tunnel-lifecycle replay (CLI)",
                "bash",
                """koretunnel replay \\
    --tunnel kt_2026q2_8b4f1e7a2c9d \\
    --include-heartbeats \\
    --include-mac-events \\
    --report /var/evidence/koretunnel/lifecycle.json
""",
            ),
        ],
        "architecture": [
            (
                "KoreTunnelModuleService",
                "Authoritative tunnel orchestrator.",
                "Admits `OpenTunnel` requests, composes the tunnel / connection / endpoint triple, drives the handshake and coordinates lifecycle state. Lives in `KoreTunnel.Module/Services/KoreTunnelService.cs` and is surfaced via `KoreTunnel.Module/Services/KoreTunnelGrpcService.cs`.",
            ),
            (
                "PerpetualSettlementService",
                "Continuous settlement channel.",
                "Maintains the perpetual-settlement variant of a bound tunnel — a long-lived channel over which settlement messages flow without per-leg handshake cost. Lives in `KoreTunnel.Module/Services/PerpetualSettlementService.cs`.",
            ),
            (
                "HandshakeComposer",
                "TLS 1.3 mutual-auth driver.",
                "Drives the TLS 1.3 handshake with KoreID-bound endpoint certificates, derives the per-tunnel KDF transcript, records the handshake LICK seal and registers the active tunnel with KorePulse.",
            ),
            (
                "FrameTransport",
                "Encrypted frame transport.",
                "Carries LICK-sealed payload envelopes over the established channel; applies per-frame deterministic-nonce MAC and rejects any frame whose MAC does not verify.",
            ),
            (
                "HeartbeatService",
                "Cryptographic heartbeat driver.",
                "Emits the sovereign heartbeat on a declared cadence, tracks misses, demotes tunnels at the three-miss threshold and publishes the demoted set to the denial-set service.",
            ),
            (
                "DemotionController",
                "Demoted-tunnel denial set.",
                "Maintains the signed denial set so that any frame submitted on a demoted tunnel is rejected at the edge; demotions are anchored on KoreChain and distributed to peer transports.",
            ),
            (
                "EndpointRegistry",
                "KoreID-bound endpoint catalogue.",
                "Registers endpoints with their KoreID-bound certificates and revocation path; endpoint revocation triggers immediate tunnel teardown for the affected pairs.",
            ),
            (
                "TeardownController",
                "Quorum-gated teardown driver.",
                "Handles unilateral teardown requests, governance-grade teardowns and quorum-signed reinstatements; records teardown envelopes for audit.",
            ),
            (
                "KoreTunnelUetrSearchService",
                "UETR-indexed tunnel-lifecycle search.",
                "Authoritative lookup implemented in `KoreTunnel.Module/Services/KoreTunnelUetrSearchService.cs`; reconstructs lifecycle state including handshake, heartbeat ledger, MAC events and teardown.",
            ),
            (
                "TransportEvidenceArchiver",
                "Transport-evidence retention.",
                "Retains handshake seals, heartbeat chains, MAC incident records and teardown envelopes under the sovereign transport retention class.",
            ),
        ],
        "adjacency_upstream": [
            ("koreid", "Endpoint certificate + persona bind"),
            ("korevault", "KDF material custody"),
            ("lick", "Handshake and payload seal"),
            ("korenet-api", "Tunnel open / teardown admission surface"),
            ("koremesh", "Mesh-level transport substrate"),
        ],
        "adjacency_downstream": [
            ("korepulse", "Lifecycle signal stream"),
            ("korechain", "Lifecycle anchoring"),
            ("sentinel", "Integrity-breach escalation"),
            ("omniview", "Tunnel-health badges"),
            ("koreorchestrator", "Payload composition over active tunnels"),
        ],
    },
    "koresafe": {
        "primary_service_class": "KoreSafeService",
        "primary_interface": "IKoreSafeService",
        "grpc_class": "KoreSafeGrpcService",
        "uetr_search_class": "KoreSafeUetrSearchService",
        "optional_support_class": "BitcoinCoreValidatorService / EthereumValidatorService / TronValidatorService / BscValidatorService",
        "csproj_path": "KoreSafe.Module/KoreSafe.Module.csproj",
        "domain_noun": "safe",
        "domain_noun_plural": "safes",
        "state_enum_name": "SafeMovementState",
        "state_enum_values": "PROPOSED | QUORUM_SIGNING | BROADCAST | CONFIRMED | ANCHORED",
        "request_message": "SafeWithdrawalRequest",
        "receipt_message": "SafeWithdrawalReceipt",
        "primary_rpc": "InitiateWithdrawal",
        "corridor_examples": "safe.btc.custody · safe.eth.custody · safe.tron.custody · safe.bsc.custody",
        "image_tag": "v1.0.0-g9f2eafc85544",
        "namespace": "koresafe-prod",
        "replicas": "6 orchestrator / 4 btc-validator / 4 eth-validator / 4 tron-validator / 4 bsc-validator / 2 uetr-search",
        "resources": "4 vCPU / 8Gi per orchestrator replica; NVMe-backed PV for chain state cache",
        "runtime": ".NET 10 (`KoreSafe.Module.csproj`) + KoreChain.Validators integration (Bitcoin / Ethereum / TRON / BSC)",
        "threats": [
            (
                "Spoofing",
                "Forged on-chain proof on a withdrawal claim",
                "Claim verified against the chain-specific validator (Bitcoin Core, Ethereum node, TRON, BSC) running behind redundant full-node replicas; unverified claims fail closed and are recorded as a Sentinel incident against the requesting persona.",
            ),
            (
                "Tampering",
                "Altered destination address post-quorum",
                "Destination is sealed in the quorum envelope as part of the BLS-aggregated signature; any post-quorum alteration invalidates the envelope signature and every validator downstream refuses the broadcast.",
            ),
            (
                "Repudiation",
                "Counterparty denies an anchored withdrawal",
                "Double-anchor on KoreChain and the originating external chain; the on-chain record — together with the LICK-sealed envelope — is authoritative in any dispute and is replayable by an auditor without reference to KoreSafe itself.",
            ),
            (
                "Information Disclosure",
                "Leak of safe balances through telemetry",
                "Balances lens-scoped to custodian by KoreID entitlement; KorePulse redacts counterparty identifiers at the pulse boundary; OmniView aggregates are published at corridor granularity so individual positions are never inferable from external dashboards.",
            ),
            (
                "Denial of Service",
                "Flood of withdrawal proposals",
                "Per-safe proposal envelope rate-limit enforced at the ingress; horizontal pod autoscaler on the orchestrator; Sentinel escalation on envelope breach; proposals over envelope queue under governance with a signed deferred-acceptance receipt.",
            ),
            (
                "Elevation of Privilege",
                "Attempted withdrawal to off-book address",
                "Address-book check on every proposal before the quorum is opened; off-book destinations rejected pre-quorum with a signed refusal envelope and an automatic Sentinel escalation against the proposing persona.",
            ),
            (
                "Fee Exhaustion",
                "Adversary forces fee spike to strand a pending release",
                "FeeEnvelopeGuard refuses broadcasts outside the oracle envelope; fee-bump requires a quorum-signed envelope; corridor-level disclosure opens automatically if a fee-bump is required during an active incident window.",
            ),
            (
                "Replay",
                "Replay of a previously-quorum-sealed envelope",
                "Envelopes carry a chain-specific nonce and a UETR; replay is detected at the validator and at KoreChain, and replayed envelopes are refused with a signed replay-refusal receipt published to the audit plane.",
            ),
        ],
        "crypto": [
            "Multi-chain signature sets (Bitcoin ECDSA, Ethereum secp256k1, TRON TRC-native, BSC secp256k1) verified by the respective KoreChain.Validators services",
            "HMAC-SHA256 LICK seal on every quorum-release envelope",
            "SHA-256 canonical hash on every withdrawal anchored on KoreChain (plus the external chain's own transaction hash)",
            "FIPS 140-3 Level 3 HSM key custody for the sovereign signer set via KoreVault",
        ],
        "regulatory": [
            (
                "MiCA Title IV (CASP custody)",
                "Crypto-asset service provider custody posture",
            ),
            ("NYDFS Part 500", "Financial-services cybersecurity"),
            ("ISO 27001 Annex A.10 / A.18", "Cryptography and compliance"),
            ("FATF Recommendation 15 / 16", "Virtual-asset travel-rule transparency"),
            ("SOC 2 Type II", "Controls over custody operations"),
        ],
        "slo": [
            ("Quorum-seal p99", "≤ 8 s", "quorum complete → broadcast to chain"),
            (
                "Reorg-window honouring",
                "100%",
                "no release inside the declared envelope",
            ),
            ("Off-book refusal", "100%", "only address-book destinations"),
            ("Validator-witness coverage", "100%", "every move witnessed"),
            (
                "Double-anchor p95",
                "≤ 10 minutes",
                "ledger print → external + KoreChain anchor",
            ),
        ],
        "runbooks": [
            (
                "Chain reorg retracts inbound",
                "Reorg detection invalidates a previously-honoured inbound; safe demoted to `INVESTIGATION`; quorum reviews anchored evidence and either ratifies the original position or rolls it back with a compensating envelope. The full replay — reorg depth, invalidated blocks, anchored evidence bundle — is retained under the sovereign audit class and is exportable under entitlement.",
            ),
            (
                "Off-book address submitted",
                "Withdrawal to an off-book destination refused at proposal with a signed refusal envelope; address-book governance review opened automatically; address-addition requires m-of-n quorum sign-off and is anchored on KoreChain. A Sentinel incident is opened against the proposing persona if the off-book pattern is repeated within the rolling incident window.",
            ),
            (
                "Validator outage",
                "Chain-specific validator unavailable; withdrawals on that chain held pending; orchestrator fails closed until a quorum of independent replicas is restored; Sentinel incident opened with corridor-level impact posture. Inbound confirmations continue to accrue on the chain itself but are not marked `CONFIRMED` in KoreSafe until validator quorum is restored.",
            ),
            (
                "Large-value proposal",
                "Proposal above the corridor large-value envelope triggers extended quorum (m+1 of n), RegulatoryGateway pre-disclosure, and an elongated quorum-review SLA before broadcast. The proposal remains visible in the operator quorum dashboard throughout the review so that counterparties can observe progress without needing a separate channel.",
            ),
            (
                "Fee-bump required",
                "Broadcast fee out of oracle envelope; FeeEnvelopeGuard holds the release; quorum opens a fee-bump envelope; if the fee-bump is approved the release broadcasts with the new envelope, otherwise the release is deferred and the counterparty is notified via a signed deferral receipt.",
            ),
            (
                "HSM rotation",
                "Scheduled or incident-driven rotation of a sovereign signer key in KoreVault; KoreSafe marks affected safes into a bounded `ROTATION` posture; outbound proposals pause; inbound continues; once rotation is confirmed and the new signer published, outbound resumes with no loss of history.",
            ),
        ],
        "observability": [
            "KorePulse signals: `safe.proposed`, `safe.quorum_signed`, `safe.broadcast`, `safe.confirmed`, `safe.anchored`, `safe.reorg_detected`.",
            "Metrics: `quorum_seal_latency_ms`, `reorg_detections`, `off_book_refusals`, `validator_availability_pct`, `double_anchor_latency_s`.",
            "Traces: proposal → address-book check → quorum → broadcast → validator witness → anchor.",
            "Dashboards: Safe Positions, Reorg Watch, Validator Availability, Double-Anchor SLA.",
            "Per-withdrawal UETR in structured logs across orchestrator and validators.",
        ],
        "evidence": [
            (
                "Proposal envelope",
                "Quorum-visible proposal, hash-anchored, bound to the requesting persona and the originating corridor",
            ),
            (
                "Address-book check receipt",
                "Signed pass / refusal receipt for every proposal, retained under the sovereign audit class",
            ),
            (
                "Quorum-release envelope",
                "m-of-n BLS-aggregated signed envelope with LICK seal, binding UETR, destination, amount, fee envelope and chain",
            ),
            (
                "Fee-envelope receipt",
                "Signed oracle fee envelope used for the broadcast, with any fee-bump envelopes recorded alongside",
            ),
            (
                "External-chain broadcast receipt",
                "Chain tx-hash retained by the validator service, with the raw signed transaction",
            ),
            (
                "Validator-witness receipt",
                "KoreChain validator attestation across independent replicas, with block-hash / height agreement record",
            ),
            (
                "Reorg-event receipt",
                "Signed record of any reorg that affected the release, including depth and replayed anchor evidence",
            ),
            (
                "Double-anchor receipt",
                "KoreChain anchor + external anchor tuple, dispositive for dispute resolution",
            ),
        ],
        "risks": [
            (
                "RR-KS-01",
                "Quorum compromise on signer set",
                "Catastrophic",
                "BLS threshold + KoreVault HSM sealing + rotation + Sentinel posture; residual Low.",
            ),
            (
                "RR-KS-02",
                "Reorg-window violation",
                "High",
                "Per-chain confirmation envelopes + reorg watcher + fail-closed release gate; residual Low.",
            ),
            (
                "RR-KS-03",
                "Off-book address slip",
                "High",
                "Address-book governance + proposal pre-flight refusal + signed refusal envelope; residual Low.",
            ),
            (
                "RR-KS-04",
                "Validator-service outage",
                "Medium",
                "Per-chain validator redundancy + corridor demotion on outage + Sentinel incident; residual Low.",
            ),
            (
                "RR-KS-05",
                "External-chain fee spike",
                "Medium",
                "Fee envelope + quorum-signed fee-bump envelope + corridor disclosure; residual Medium.",
            ),
        ],
        "references": [
            "MiCA Title IV — Custody of crypto-assets (CASP)",
            "NYDFS Part 500 — Cybersecurity for financial services",
            "FATF Recommendation 15 / 16 — Virtual-asset travel-rule transparency",
            "ISO 27001 Annex A.10 / A.18 — Cryptography and compliance",
            "ISO 20022 — Institutional messaging context for crypto settlement legs",
            "NIST FIPS 140-3 — HSM key management",
            "NIST FIPS 180-4 — SHA-256",
            "NIST SP 800-57 — Key-management recommendations",
            "BIP 340 / 341 / 342 — Bitcoin Taproot (schnorr signatures, script, semantics)",
            "BIP 32 / 44 — Hierarchical deterministic wallets (institutional derivation)",
            "EIP-1559 / EIP-4844 — Ethereum fee mechanics / blob data availability",
            "EIP-7702 — Account abstraction (roadmap posture)",
            "TIP-474 / TRC-20 — TRON resource and token standards",
            "BEP-20 — Binance Smart Chain token standard",
            "CPMI-IOSCO PFMI — Principles for financial market infrastructures (custody cohort)",
            "KoreNet internal: `KoreSafe.Module/Services/KoreSafeService.cs`",
            "KoreNet internal: `KoreSafe.Module/Services/KoreSafeGrpcService.cs`",
            "KoreNet internal: `KoreSafe.Module/Services/KoreSafeUetrSearchService.cs`",
            "KoreNet internal: `KoreChain.Validators.Services/{BitcoinCoreValidatorService,EthereumValidatorService,TronValidatorService,BscValidatorService}`",
        ],
        "interfaces": [
            (
                "Initiate a sovereign safe withdrawal (gRPC)",
                "proto",
                """rpc InitiateWithdrawal(SafeWithdrawalRequest) returns (SafeWithdrawalReceipt);

message SafeWithdrawalRequest {
  string uetr = 1;
  string safe_id = 2;                     // sovereign safe identifier
  string chain = 3;                       // BTC | ETH | TRON | BSC
  string destination_address = 4;         // must be on the quorum-provisioned address book
  Money amount = 5;
  QuorumPolicy release_quorum = 6;        // m-of-n sovereign signer set
  string fee_envelope_ref = 7;            // KoreOracle fee-envelope reference
}

message SafeWithdrawalReceipt {
  string uetr = 1;
  SafeMovementState state = 2;            // PROPOSED | QUORUM_SIGNING | BROADCAST | CONFIRMED | ANCHORED
  string external_tx_hash = 3;            // chain-native tx hash
  string korechain_anchor = 4;            // KoreChain anchor block
  google.protobuf.Timestamp anchored_at = 5;
}
""",
            ),
            (
                "Address-book provisioning (JSON)",
                "json",
                """POST /v1/koresafe/addressbook
Authorization: Bearer <koreid-governance-token>

{
  "safe_id": "ks_2026q2_eth_treasury",
  "chain": "ETH",
  "address": "0x4a8b2c1d9e3f56a7b8c9d0e1f2a3b4c5d6e7f8a9",
  "label": "treasury.hot.eth.2026",
  "quorum_signers": [
    "kid:treasury_chair",
    "kid:treasury_cfo",
    "kid:treasury_custody_a",
    "kid:treasury_custody_b"
  ],
  "regulatory_lens": "NYDFS+FATF"
}
""",
            ),
            (
                "Reorg investigation replay (CLI)",
                "bash",
                """koresafe replay \\
    --safe ks_2026q2_btc_cold \\
    --from-block 834721 \\
    --include-validator-witness \\
    --include-anchor-tuple \\
    --report /var/evidence/koresafe/btc-reorg-replay.json
""",
            ),
        ],
        "architecture": [
            (
                "KoreSafeService",
                "Authoritative safe orchestrator.",
                "Admits safe-proposals, drives the quorum envelope, coordinates chain-specific broadcast and double-anchor. Lives in `KoreSafe.Module/Services/KoreSafeService.cs` with the gRPC surface in `KoreSafe.Module/Services/KoreSafeGrpcService.cs`. Every transition is LICK-sealed before it leaves the service boundary; every outbound receipt carries the originating UETR, the m-of-n quorum witnesses, and the double-anchor tuple.",
            ),
            (
                "AddressBookRegistry",
                "Quorum-provisioned destination register.",
                "Maintains the per-safe address book — each entry quorum-provisioned and signed; off-book destinations refuse at proposal with a signed refusal envelope. Labels bind the address to a lens, a regulatory envelope (for example `NYDFS+FATF`), and a travel-rule disclosure posture. Address-book mutations themselves require quorum and are anchored on KoreChain alongside the governance record that authorised them.",
            ),
            (
                "QuorumEnvelope",
                "m-of-n sovereign signer envelope.",
                "Collects signatures from the sovereign signer set held in KoreVault under FIPS 140-3 Level 3 HSM sealing; BLS threshold is used across the signer set so that the on-wire envelope is a single aggregate signature. The envelope binds the UETR, the destination address, the amount, the fee envelope and the chain to a single cryptographic object — any tampering after the quorum closes invalidates the aggregate and the envelope is refused by every validator downstream.",
            ),
            (
                "BitcoinCoreValidator",
                "Bitcoin chain validator.",
                "`KoreChain.Validators.Services.BitcoinCoreValidatorService` — verifies UTXO state, broadcast receipt and confirmation depth; enforces the six-block reorg envelope before any release is marked `CONFIRMED`. The validator is horizontally replicated with independent Bitcoin Core nodes on disjoint networks; a release is only marked confirmed when every replica agrees on the same block-hash and height.",
            ),
            (
                "EthereumValidator",
                "Ethereum chain validator.",
                "`KoreChain.Validators.Services.EthereumValidatorService` — verifies account state, nonce discipline and post-merge finality; enforces epoch-final confirmation and re-validates against an independent execution client to guard against client-specific consensus bugs. Fee-bump envelopes for stuck transactions must be quorum-signed and recorded on KoreChain before re-broadcast.",
            ),
            (
                "TronValidator",
                "TRON chain validator.",
                "`KoreChain.Validators.Services.TronValidatorService` — verifies TRC-native transfer state and solidification; enforces the solidified-block envelope (typically 19 blocks) before marking a release confirmed. The validator also enforces the resource-bandwidth envelope so that a release cannot be stranded by exhausted energy.",
            ),
            (
                "BscValidator",
                "Binance Smart Chain validator.",
                "`KoreChain.Validators.Services.BscValidatorService` — verifies BEP-20 / native transfers and confirmation depth; enforces the fifteen-block reorg envelope. The validator cross-checks against an independent full node and refuses to confirm if the block-hash sequence diverges between replicas.",
            ),
            (
                "ReorgWatcher",
                "Chain-reorganisation detector.",
                "Subscribes to each validator's reorg stream; invalidates releases inside the reorg window; demotes the affected safe to `INVESTIGATION` on deep reorgs and opens a Sentinel incident with the anchored evidence bundle. The watcher publishes a dashboard of reorg depth and frequency per chain so that corridor-level risk can be reviewed by the operator quorum in real time.",
            ),
            (
                "DoubleAnchorComposer",
                "KoreChain + external-chain anchor composer.",
                "Composes the double-anchor tuple (KoreChain anchor block, external-chain tx-hash) for every confirmed movement and publishes the tuple to OmniView, KoreLedger and — where applicable — to RegulatoryGateway for disclosure. The tuple is the authoritative reference for any dispute: if a counterparty claims a movement did not happen, the double-anchor tuple is presented as dispositive evidence.",
            ),
            (
                "FeeEnvelopeGuard",
                "Oracle-bounded fee enforcement.",
                "Consumes the signed fee envelope from KoreOracle and refuses any broadcast whose fee exceeds the envelope without a quorum-signed fee-bump envelope. This protects the sovereign against fee-spike exploitation and against opportunistic fee exhaustion attempts on congested chains.",
            ),
            (
                "KoreSafeUetrSearchService",
                "UETR-indexed safe-lifecycle search.",
                "Authoritative lookup implemented in `KoreSafe.Module/Services/KoreSafeUetrSearchService.cs`; reconstructs proposal → quorum → broadcast → confirmation → anchor for every UETR. The service returns the full chain-of-custody — every signature, every validator witness, every reorg event, every anchor tuple — so that auditors and counterparties can independently verify the movement end-to-end.",
            ),
        ],
        "adjacency_upstream": [
            ("koreid", "Signer-set identity + address-book signer bind"),
            ("korevault", "HSM-sealed signer key material"),
            ("koreoracle", "Fee / reorg envelope and gas reference"),
            ("lick", "Quorum-envelope seal"),
            ("sentinel", "Safe-posture and reorg-incident escalation"),
        ],
        "adjacency_downstream": [
            ("korechain", "Anchored safe-lifecycle record"),
            ("koreledger", "Posting of safe movements"),
            ("bitcoinservice", "Bitcoin rail and UTXO management"),
            ("cryptohostservice", "Hosted-wallet surface for non-institutional lenses"),
            ("onofframp", "Ramp leg on digital-asset side"),
            ("omniview", "Live safe-position lens"),
        ],
    },
    "korepassport": {
        "primary_service_class": "KorePassportService",
        "primary_interface": "IKorePassportService",
        "grpc_class": "KorePassportGrpcService",
        "uetr_search_class": "KorePassportUetrSearchService",
        "optional_support_class": "ValidationPipelineService",
        "csproj_path": "KorePassport.Module/KorePassport.Module.csproj",
        "domain_noun": "passport",
        "domain_noun_plural": "passports",
        "state_enum_name": "PassportState",
        "state_enum_values": "APPLIED | VALIDATING | ISSUED | REVOKED | EXPIRED",
        "request_message": "PassportApplication",
        "receipt_message": "PassportEnvelope",
        "primary_rpc": "IssuePassport",
        "corridor_examples": "psp.za · psp.eu · psp.uk · psp.us · psp.ae",
        "image_tag": "v1.0.0-g453b8d4f03d3",
        "namespace": "korepassport-prod",
        "replicas": "6 intake / 6 validator-pipeline / 4 issuance / 4 revocation / 2 uetr-search",
        "resources": "2 vCPU / 4Gi per pipeline replica; HPA on validator-pipeline backlog",
        "runtime": ".NET 10 (`KorePassport.Module.csproj`) + gRPC + REST controller surface + Common.Fabric.Services.IKorePassportService",
        "threats": [
            (
                "Spoofing",
                "Fabricated persona on a passport application",
                "Every application bound to a KoreID certificate + Common.Fabric GlobalContextService cross-check; unbound applications fail validation.",
            ),
            (
                "Tampering",
                "Altered jurisdiction envelope post-issuance",
                "Passport envelope LICK-sealed and anchored; any alteration invalidates the signature on next verification.",
            ),
            (
                "Repudiation",
                "Persona denies an issued passport",
                "Issuance envelope and validation trail anchored on KoreChain; KorePassportUetrSearchService reconstructs the full lifecycle.",
            ),
            (
                "Information Disclosure",
                "Leak of persona data on verification",
                "Minimum-disclosure by design — verifier receives entitlement statement only; persona data sealed in KoreVault.",
            ),
            (
                "Denial of Service",
                "Flood of applications on an issuing jurisdiction",
                "Per-jurisdiction intake envelope + Sentinel escalation + HPA on pipeline.",
            ),
            (
                "Elevation of Privilege",
                "Attempted issuance bypassing the validator pipeline",
                "Issuance gated by ValidationPipelineService; bypass attempts fail closed and emit `passport.integrity.breach`.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK seal on every passport envelope",
            "SHA-256 canonical hash of passport + jurisdiction envelope anchored on KoreChain",
            "KoreID-bound persona signature on every issuance and revocation",
            "TLS 1.3 with mutual authentication on every accredited-issuer channel",
        ],
        "regulatory": [
            (
                "POPIA / GDPR Article 5",
                "Lawfulness, fairness, minimisation of processing",
            ),
            ("eIDAS 2.0", "European Digital Identity attribute attestation"),
            ("FATF Recommendation 10", "Customer due diligence on persona onboarding"),
            ("NIST SP 800-63-3", "Digital identity assurance levels"),
            ("SOC 2 Type II", "Controls on identity-attestation issuance"),
        ],
        "slo": [
            ("Issuance p95", "≤ 10 s", "validated application → signed passport"),
            (
                "Revocation propagation p99",
                "≤ 1 s",
                "revoke event → all consumers updated",
            ),
            ("Pipeline coverage", "100%", "no issuance outside pipeline"),
            (
                "Minimum-disclosure conformance",
                "100%",
                "verifier receives entitlement only",
            ),
            (
                "Replay determinism",
                "100%",
                "anchored evidence reconstructs lifecycle byte-identical",
            ),
        ],
        "runbooks": [
            (
                "Validator failure",
                "A validator in the pipeline fails hard; pipeline halts; pending applications held; incident opened with the failing validator owner; no fallback evaluation.",
            ),
            (
                "Revocation broadcast",
                "KoreID revokes the underlying persona; KorePassport composes a revocation envelope; revocation propagates to all verifier lenses inside the finality window.",
            ),
            (
                "Jurisdiction withdrawal",
                "A jurisdiction withdraws its attestation surface; passports bound to that jurisdiction are held; governance-review queue engaged for re-attestation.",
            ),
            (
                "Replay-evidence gap",
                "Anchored evidence for a historical passport cannot be retrieved; passport demoted to `INVESTIGATION`; OmniView exception opened.",
            ),
        ],
        "observability": [
            "KorePulse signals: `passport.applied`, `passport.validating`, `passport.issued`, `passport.verified`, `passport.revoked`, `passport.integrity.breach`.",
            "Metrics: `issuance_latency_s`, `revocation_propagation_ms`, `pipeline_coverage_pct`, `disclosure_violations`, `replay_integrity_pct`.",
            "Traces: apply → intake → validator-pipeline → issuance → verify → revoke.",
            "Dashboards: Issuance Funnel, Revocation Propagation, Jurisdiction Posture, Disclosure Compliance.",
            "Per-passport UETR in structured logs across the pipeline.",
        ],
        "evidence": [
            ("Application envelope", "KoreVault retained; hash-anchored"),
            ("Pipeline-validator receipts", "Per-validator signed receipt"),
            ("Issuance envelope", "LICK-sealed passport envelope, anchored"),
            ("Revocation envelope", "Signed revocation with propagation receipt"),
            ("Verification trail", "Per-verifier entitlement-only receipt"),
        ],
        "risks": [
            (
                "RR-KP-01",
                "Persona-data leakage on verification",
                "Catastrophic",
                "Minimum-disclosure envelopes + lens-scoped reads + KorePulse monitoring; residual Low.",
            ),
            (
                "RR-KP-02",
                "Silent revocation propagation failure",
                "High",
                "Revocation-delivery SLO + Sentinel `revocation.lag.breach` + forced re-validation; residual Low.",
            ),
            (
                "RR-KP-03",
                "Validator-pipeline bypass attempt",
                "High",
                "Pipeline-enforced issuance + integrity-breach runbook + Sentinel escalation; residual Low.",
            ),
            (
                "RR-KP-04",
                "Jurisdiction-posture drift",
                "Medium",
                "Per-jurisdiction posture gating + governance-review queue; residual Medium.",
            ),
            (
                "RR-KP-05",
                "Replay-evidence gap",
                "Medium",
                "Double-anchor + RegulatoryGateway disclosure on gap; residual Low.",
            ),
        ],
        "references": [
            "POPIA / GDPR Article 5 — Lawfulness, fairness and minimisation",
            "eIDAS 2.0 — European Digital Identity attribute attestation",
            "FATF Recommendation 10 — Customer due diligence",
            "NIST SP 800-63-3 — Digital identity assurance levels",
            "ISO 27001 Annex A.9 — Access control",
            "SOC 2 Type II — Operational controls",
            "NIST FIPS 180-4 — SHA-256",
            "KoreNet internal: `KorePassport.Module/Services/KorePassportService.cs`",
            "KoreNet internal: `Common.Fabric.Services.IKorePassportService` + `IValidationPipelineService`",
            "KoreNet internal: `KorePassport.Module/Services/KorePassportUetrSearchService.cs`",
        ],
        "interfaces": [
            (
                "Issue a sovereign passport (gRPC)",
                "proto",
                """rpc IssuePassport(PassportApplication) returns (PassportEnvelope);

message PassportApplication {
  string uetr = 1;
  string applicant_kid = 2;               // KoreID persona
  repeated string jurisdictions = 3;      // psp.za | psp.eu | psp.uk | psp.us | psp.ae
  string validator_bundle_ref = 4;        // ValidationPipelineService bundle
  map<string, string> attested_claims = 5;
  string regulatory_lens = 6;             // POPIA | GDPR | eIDAS2 | FATF
}

message PassportEnvelope {
  string uetr = 1;
  string passport_id = 2;
  PassportState state = 3;                // APPLIED | VALIDATING | ISSUED | REVOKED | EXPIRED
  repeated string entitlements = 4;
  string envelope_hash = 5;
  string anchor_block = 6;
  google.protobuf.Timestamp issued_at = 7;
}
""",
            ),
            (
                "Minimum-disclosure verification (JSON)",
                "json",
                """POST /v1/korepassport/verify
Authorization: Bearer <koreid-verifier-token>

{
  "passport_id": "kp_2026q2_za_inst_8c1e4b7a",
  "requested_entitlements": ["corridor.access.kn-zar-za", "payment.execute.retail"],
  "verifier_kid": "kid:za_acquirer_1",
  "evidence_reference_only": true
}
""",
            ),
            (
                "Revocation broadcast (CLI)",
                "bash",
                """korepassport revoke \\
    --passport kp_2026q2_za_inst_8c1e4b7a \\
    --reason koreid.persona.revoked \\
    --anchor-on-chain \\
    --report /var/evidence/korepassport/revocation.json
""",
            ),
        ],
        "architecture": [
            (
                "KorePassportService",
                "Authoritative passport orchestrator.",
                "Admits applications, drives the validator pipeline, composes the issuance envelope and handles revocation propagation. Lives in `KorePassport.Module/Services/KorePassportService.cs` with gRPC surface in `KorePassport.Module/Services/KorePassportGrpcService.cs`.",
            ),
            (
                "ValidationPipelineService",
                "Pluggable validator pipeline.",
                "`Common.Fabric.Services.IValidationPipelineService` — document authenticity, sanctions screening, counterparty cross-check, jurisdiction conformance, prior-passport disambiguation; every validator produces a signed receipt.",
            ),
            (
                "GlobalContextService",
                "Sovereign-context aggregator.",
                "`Common.Fabric.Services.IGlobalContextService` — supplies jurisdictional posture, corridor context and cross-border conflict detection to the pipeline.",
            ),
            (
                "IssuanceComposer",
                "LICK-sealed envelope composer.",
                "Composes the passport envelope once the pipeline passes, binds it to the applicant's KoreID persona and registers it with the RevocationBroadcaster.",
            ),
            (
                "RevocationBroadcaster",
                "Revocation propagation service.",
                "Publishes revocation envelopes to verifier lenses across the Kore Nation; the broadcaster fails closed on propagation lag beyond the sovereign envelope.",
            ),
            (
                "JurisdictionPosture",
                "Per-jurisdiction posture cache.",
                "Mirrors the sovereign posture for each jurisdiction — accredited issuers, revocation streams, conflict events — and gates issuance on posture freshness.",
            ),
            (
                "EntitlementCatalogue",
                "Entitlement definition store.",
                "Defines the entitlements a passport can express; every entitlement is quorum-provisioned and anchored on KoreChain.",
            ),
            (
                "VerifierLens",
                "Minimum-disclosure verification surface.",
                "Returns entitlement statements only; persona data is never exposed at the verifier; all verifications are audit-logged.",
            ),
            (
                "KorePassportUetrSearchService",
                "UETR-indexed passport search.",
                "Authoritative lookup implemented in `KorePassport.Module/Services/KorePassportUetrSearchService.cs`; reconstructs lifecycle from application → issuance → verification → revocation.",
            ),
            (
                "PassportEvidenceArchiver",
                "Passport-evidence retention.",
                "Retains applications, pipeline receipts, issuance envelopes, revocation envelopes and verification trails under the identity retention class.",
            ),
        ],
        "adjacency_upstream": [
            ("koreid", "Persona certificate + revocation stream"),
            ("korevault", "Persona-data sealing + validator-key custody"),
            ("sentinel", "Sanctions and incident signals"),
            ("regulatorygateway", "Accredited issuer and jurisdiction attestation"),
            ("koreoracle", "Jurisdiction-list freshness feed"),
        ],
        "adjacency_downstream": [
            ("koreledger", "Passport-event postings"),
            ("korechain", "Passport-envelope anchoring"),
            ("omniview", "Passport lifecycle lens"),
            ("korenet-api", "Passport-bound request admission"),
            ("koreorchestrator", "Passport-gated orchestration"),
        ],
    },
    "korepay": {
        "primary_service_class": "KorePayService",
        "primary_interface": "IKorePayService",
        "grpc_class": "KorePayGrpcService",
        "uetr_search_class": "KorePayUetrSearchService",
        "optional_support_class": "Fabric.Data gRPC persistence client",
        "csproj_path": "KorePay.Module/KorePay.Module.csproj",
        "domain_noun": "payment",
        "domain_noun_plural": "payments",
        "state_enum_name": "PaymentState",
        "state_enum_values": "ACCEPTED | VALIDATED | POSTED | DISPATCHED | RECONCILED | HELD",
        "request_message": "PaymentInstruction",
        "receipt_message": "PaymentReceipt",
        "primary_rpc": "SubmitPayment",
        "corridor_examples": "kn-zar-za · kn-usd-us · kn-eur-eu · kn-gbp-uk · kn-sgd-sg",
        "image_tag": "v1.0.0-g339699260aba",
        "namespace": "korepay-prod",
        "replicas": "8 accept / 6 validate / 8 post / 6 dispatch / 4 reconcile / 2 uetr-search",
        "resources": "4 vCPU / 8Gi per post replica; NVMe-backed PV for FabricData journal cache",
        "runtime": ".NET 10 (`KorePay.Module.csproj`) + gRPC + Fabric.Data persistence + FabricData HTTP client",
        "threats": [
            (
                "Spoofing",
                "Counterparty-identity fabrication on submission",
                "KoreID binding on every payment; Sentinel screening of counterparty on admission.",
            ),
            (
                "Tampering",
                "Altered payment leg after posting, before dispatch",
                "Posting hash sealed in FabricData; alteration detected on dispatch-side verification and fails closed.",
            ),
            (
                "Repudiation",
                "Counterparty denies a reconciled payment",
                "Lifecycle anchored on KoreChain; KorePayUetrSearchService serves the authoritative record.",
            ),
            (
                "Information Disclosure",
                "Leak of counterparty identifiers through telemetry",
                "Metadata-minimised envelopes; pulse redacts counterparty; persona-data sealed.",
            ),
            (
                "Denial of Service",
                "Submission flood on a high-value corridor",
                "Per-corridor envelope + rate-limit queue + HPA on accept pool + Sentinel escalation.",
            ),
            (
                "Elevation of Privilege",
                "Posting bypass attempt",
                "FabricData-gated posting + service-key attestation; bypass fails closed and raises `pay.posting.bypass`.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK seal on every payment envelope",
            "SHA-256 canonical hash of payment + corridor context anchored on KoreChain",
            "KoreID-bound signer signature on originator and beneficiary records",
            "TLS 1.3 with mutual authentication between KorePay, Fabric.Data and RailSync",
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 8", "Settlement finality on posted legs"),
            ("FATF Recommendation 16", "Wire-transfer transparency"),
            ("SARB Directive NPS 1 / 2", "Domestic and cross-border payment integrity"),
            (
                "ISO 20022 pacs.008 / pacs.009",
                "Payment-message shapes honoured on dispatch",
            ),
            ("SOC 2 Type II", "Operational controls over payment execution"),
        ],
        "slo": [
            ("Payment p95 (domestic)", "≤ 5 s", "submit → rail-confirmed"),
            ("Idempotency uniqueness", "100%", "duplicate submissions short-circuited"),
            ("Audit-trail coverage", "100%", "every transition recorded pre-emission"),
            ("Silent-clear rate", "0", "no clear without governance review"),
            ("UETR search p99", "≤ 20 ms", "UETR → full payment record"),
        ],
        "runbooks": [
            (
                "Rail-side rejection",
                "Rail rejects a dispatched leg; payment held; reconciliation opens a break; counterparty notified with anchored refusal envelope.",
            ),
            (
                "FabricData unavailability",
                "Fabric.Data gRPC persistence unreachable; accept stops gracefully; pending submissions held in-memory queue bounded by corridor envelope; recovery via replay.",
            ),
            (
                "Sentinel concurrence block",
                "Sentinel blocks a leg mid-flow; governance review opens; leg either resumed with signed clearance envelope or cancelled with signed refusal envelope.",
            ),
            (
                "Reconciliation break",
                "KoreReconcile reports a break against a posted leg; payment held; investigation engaged; silent clearance prohibited.",
            ),
        ],
        "observability": [
            "KorePulse signals: `pay.accepted`, `pay.validated`, `pay.posted`, `pay.dispatched`, `pay.reconciled`, `pay.held`, `pay.refused`.",
            "Metrics: `payment_latency_ms`, `idempotency_hit_rate`, `audit_trail_coverage_pct`, `silent_clear_count`, `search_latency_ms`.",
            "Traces: accept → validate → post (Fabric.Data) → dispatch (RailSync) → reconcile.",
            "Dashboards: Corridor Throughput, Payment Funnel, Posting Integrity, Reconciliation Break Rate.",
            "Per-leg UETR in structured logs across all stages.",
        ],
        "evidence": [
            ("Accepted-payment envelope", "Hash-anchored accept record"),
            ("FabricData posting receipt", "gRPC receipt with canonical posting hash"),
            ("Dispatch receipt", "Rail-side receipt indexed by UETR"),
            ("Reconciliation receipt", "KoreReconcile break-or-match outcome"),
            (
                "Refusal envelope",
                "Signed refusal with Sentinel / rail / reconciliation reason",
            ),
        ],
        "risks": [
            (
                "RR-KY-01",
                "Posting bypass attempt",
                "High",
                "FabricData-gated posting + service-key attestation + Sentinel escalation; residual Low.",
            ),
            (
                "RR-KY-02",
                "Silent-clear attempt on held leg",
                "Catastrophic",
                "Governance-review gate + KorePulse surveillance + anchored hold record; residual Low.",
            ),
            (
                "RR-KY-03",
                "Duplicate-UETR race",
                "High",
                "Idempotency register + short-circuit to prior attestation; residual Low.",
            ),
            (
                "RR-KY-04",
                "Rail-side rejection propagation",
                "Medium",
                "Refusal envelope + reconciliation hold + counterparty notification; residual Low.",
            ),
            (
                "RR-KY-05",
                "Reconciliation-break mis-resolution",
                "Medium",
                "KoreReconcile break workflow + governance review + anchored resolution; residual Low.",
            ),
        ],
        "references": [
            "CPMI-IOSCO PFMI Principle 8 — Settlement finality",
            "FATF Recommendation 16 — Wire-transfer transparency",
            "SARB Directive NPS 1 / 2 — Payment integrity",
            "ISO 20022 pacs.008 / pacs.009 — Payment message shapes",
            "ISO 27001 Annex A.12 / A.14 — Operations and secure development",
            "SOC 2 Type II — Operational controls",
            "NIST FIPS 180-4 — SHA-256",
            "KoreNet internal: `KorePay.Module/Services/KorePayService.cs`",
            "KoreNet internal: `KorePay.Module/Services/KorePayGrpcService.cs`",
            "KoreNet internal: `KorePay.Module/Services/KorePayUetrSearchService.cs`",
            "KoreNet internal: `Fabric.Data` — gRPC persistence layer",
        ],
        "interfaces": [
            (
                "Submit a payment (gRPC)",
                "proto",
                """rpc SubmitPayment(PaymentInstruction) returns (PaymentReceipt);

message PaymentInstruction {
  string uetr = 1;
  string corridor = 2;                    // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-sgd-sg
  string originator_kid = 3;
  string beneficiary_kid = 4;
  Money amount = 5;
  string rail_preference = 6;             // optional — must be corridor-admissible
  string idempotency_key = 7;
  string compliance_bundle_ref = 8;
}

message PaymentReceipt {
  string uetr = 1;
  PaymentState state = 2;                 // ACCEPTED | VALIDATED | POSTED | DISPATCHED | RECONCILED | HELD
  string posting_hash = 3;
  string rail_receipt_ref = 4;
  string anchor_block = 5;
  google.protobuf.Timestamp final_at = 6;
}
""",
            ),
            (
                "Payment hold disclosure (JSON)",
                "json",
                """POST /v1/korepay/hold/disclose
Authorization: Bearer <koreid-governance-token>

{
  "uetr": "9e3f1c8b4a0d7e2c5b9a4f6d1e7c3b8a5f0d",
  "hold_reason": "sentinel.sanctions.match.unresolved",
  "held_since": "2026-04-19T11:32:07Z",
  "next_review_at": "2026-04-20T11:32:07Z",
  "governance_queue": "kn-zar-za-compliance"
}
""",
            ),
            (
                "UETR-indexed payment replay (CLI)",
                "bash",
                """korepay search-uetr \\
    --uetr 9e3f1c8b4a0d7e2c5b9a4f6d1e7c3b8a5f0d \\
    --include-posting \\
    --include-rail \\
    --include-reconcile \\
    --report /var/evidence/korepay/payment-replay.json
""",
            ),
        ],
        "architecture": [
            (
                "KorePayService",
                "Authoritative payment orchestrator.",
                "Admits `SubmitPayment` instructions, drives validation, posting and dispatch, and coordinates reconciliation. Lives in `KorePay.Module/Services/KorePayService.cs` with gRPC surface in `KorePay.Module/Services/KorePayGrpcService.cs`.",
            ),
            (
                "IdempotencyRegister",
                "Duplicate-UETR short-circuit.",
                "Maintains the per-corridor idempotency register; duplicate submissions under an existing UETR short-circuit to the prior attestation; idempotency keys scoped to originator + UETR.",
            ),
            (
                "ComplianceEnvelope",
                "Sentinel-gated admission surface.",
                "Evaluates counterparty identity, corridor posture, sanctions and travel-rule requirements on admission; fails closed on any unresolved ambiguity.",
            ),
            (
                "FabricDataPoster",
                "Fabric.Data posting composer.",
                "Composes the dual-entry against the sovereign chart-of-accounts and submits it to the Fabric.Data gRPC persistence layer; posting hash and canonical record returned on success.",
            ),
            (
                "RailDispatcher",
                "Corridor-native dispatcher.",
                "Hands posted legs to the corridor-declared rail via RailSync; records the dispatch receipt under the UETR index and tracks rail-side finality signals.",
            ),
            (
                "ReconciliationCoordinator",
                "KoreReconcile bridge.",
                "Coordinates per-leg reconciliation with KoreReconcile; opens, tracks and closes breaks; enforces no-silent-clear discipline.",
            ),
            (
                "HoldController",
                "Hold-and-governance orchestrator.",
                "Manages held payments — hold reason, next review, governance queue, release/refuse decision workflow — with anchored evidence for every state change.",
            ),
            (
                "AuditTrailWriter",
                "Pre-emission audit writer.",
                "Every transition is written to `Common.Fabric.Audit.IAuditTrail` before the transition fires, so the audit trail is never lagging behind reality.",
            ),
            (
                "KorePayUetrSearchService",
                "UETR-indexed payment search.",
                "Authoritative lookup implemented in `KorePay.Module/Services/KorePayUetrSearchService.cs`; reconstructs accept → post → dispatch → reconcile state for every UETR.",
            ),
            (
                "PaymentEvidenceArchiver",
                "Payment-evidence retention.",
                "Retains instructions, posting receipts, dispatch receipts, reconciliation receipts and refusal envelopes under the payment retention class.",
            ),
        ],
        "adjacency_upstream": [
            ("koreid", "Originator + beneficiary bind"),
            ("korevault", "Signer / corridor-key custody"),
            ("sentinel", "Compliance envelope and held-leg escalation"),
            ("corridormanagement", "Corridor posture + rail admissibility"),
            ("koreoracle", "Reference-rate envelope for FX-gated legs"),
        ],
        "adjacency_downstream": [
            ("koreledger", "FabricData-backed posting"),
            ("railsync", "Rail-side dispatch and confirmation"),
            ("koreaudit", "Audit-trail retention and export"),
            ("korechain", "Payment-lifecycle anchoring"),
            ("korereconcile", "Break management"),
            ("omniview", "Live payment lifecycle"),
        ],
    },
    "korepayx": {
        "primary_service_class": "KorePayXUetrSearchService",
        "primary_interface": "IKorePayXUetrSearchService",
        "grpc_class": "KorePayXExpressGrpcService",
        "uetr_search_class": "KorePayXUetrSearchService",
        "optional_support_class": "KorePay express-lane coupler",
        "csproj_path": "KorePayX.Module/KorePayX.Module.csproj",
        "domain_noun": "express payment",
        "domain_noun_plural": "express payments",
        "state_enum_name": "ExpressPaymentState",
        "state_enum_values": "ADMITTED | RATE_CHECKED | EXECUTED | INDEXED | ATTESTED | HELD",
        "request_message": "ExpressPaymentInstruction",
        "receipt_message": "ExpressPaymentReceipt",
        "primary_rpc": "SubmitExpressPayment",
        "corridor_examples": "inst.eu.sepa-inst · inst.za.payshap · inst.us.rtp · inst.us.fednow · inst.uk.fps",
        "image_tag": "v1.0.0-gfeb0c0155188",
        "namespace": "korepayx-prod",
        "replicas": "12 admit / 8 rate-check / 12 execute / 8 index (hot) / 4 index (cold) / 2 r2p",
        "resources": "4 vCPU / 8Gi per execute replica; NVMe-backed PV for hot UETR index",
        "runtime": ".NET 10 (`KorePayX.Module.csproj`) + gRPC + shared FabricData lane with KorePay",
        "threats": [
            (
                "Spoofing",
                "Impersonated counterparty on an instant rail",
                "KoreID persona bind on every submission; instant rail accepts only persona-attested requests.",
            ),
            (
                "Tampering",
                "Altered amount between admit and execute",
                "Amount sealed in admission envelope; execution verifies the seal; mismatch fails closed and escalates.",
            ),
            (
                "Repudiation",
                "Counterparty denies an executed express payment",
                "Every execution produces a LICK-sealed receipt indexed in the UETR register; hot + cold shards hold the same record.",
            ),
            (
                "Information Disclosure",
                "Leak of corridor-envelope headroom",
                "Envelope metrics lens-scoped to corridor owner; counterparty-specific headroom gated by entitlement.",
            ),
            (
                "Denial of Service",
                "Sustained flood against the R2P surface",
                "R2P rate envelope + Sentinel escalation + HPA on admit pool; excess returns signed refusal.",
            ),
            (
                "Elevation of Privilege",
                "Attempted execution outside the instant-rail envelope",
                "Admit-side corridor check refuses non-instant requests on the instant surface; out-of-surface traffic demoted to KorePay.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK seal on every express-payment envelope",
            "SHA-256 canonical hash of express-payment record anchored on KoreChain",
            "KoreID-bound signatures on originator, beneficiary and R2P initiator",
            "TLS 1.3 with mutual authentication on every instant-rail channel",
        ],
        "regulatory": [
            ("EBA Guidelines on SEPA Instant", "Euro instant-payment posture"),
            ("SARB PayShap framework", "South African instant-payment posture"),
            ("Federal Reserve FedNow Operating Circular", "US instant-rail integrity"),
            ("UK Faster Payments Service rulebook", "GBP instant-rail integrity"),
            ("CPMI-IOSCO PFMI Principle 8", "Finality on express lanes"),
        ],
        "slo": [
            ("UETR lookup p99", "≤ 5 ms", "UETR → express record"),
            (
                "Instant-rail finality p99",
                "≤ 1.5 s",
                "submit → confirmed on instant corridor",
            ),
            ("Envelope-breach hold coverage", "100%", "no silent drop on breach"),
            ("Hot-shard hit rate", "≥ 99.5%", "active-window lookups"),
            ("R2P round-trip p95", "≤ 4 s", "R2P request → creditor reply"),
        ],
        "runbooks": [
            (
                "Instant-rail latency breach",
                "Rail latency exceeds the sovereign instant envelope; corridor demoted from instant to slow; traffic routed via KorePay; rail-side incident opened.",
            ),
            (
                "Envelope exhaustion",
                "Per-counterparty envelope exhausted; further legs held; corridor-owner runbook decides envelope lift or formal refusal; customer never silently dropped.",
            ),
            (
                "Hot/cold split failure",
                "Hot shard unavailable; lookups served from cold (with latency SLO downgrade) until hot restored; Sentinel incident opened.",
            ),
            (
                "R2P initiator revocation",
                "R2P initiator revokes request mid-flow; creditor notified; executed leg (if any) held pending creditor confirmation.",
            ),
        ],
        "observability": [
            "KorePulse signals: `payx.admitted`, `payx.rate_checked`, `payx.executed`, `payx.indexed`, `payx.attested`, `payx.held`.",
            "Metrics: `lookup_latency_us`, `instant_finality_ms`, `envelope_hold_count`, `hot_hit_pct`, `r2p_round_trip_ms`.",
            "Traces: admit → rate-check → execute → index (hot / cold) → attest.",
            "Dashboards: Instant Corridor Headroom, Hot/Cold Split Health, R2P Funnel, Finality Latency.",
            "Per-leg UETR in structured logs across admit, execute and index.",
        ],
        "evidence": [
            ("Admission envelope", "Hash-anchored admit record"),
            ("Rate-check envelope", "Envelope usage snapshot"),
            ("Execution receipt", "Instant-rail confirmation receipt"),
            ("Hot-shard index entry", "UETR → record handle"),
            ("Cold archive entry", "Long-retention record + anchor"),
        ],
        "risks": [
            (
                "RR-PX-01",
                "Instant-rail latency breach silent propagation",
                "High",
                "Latency envelope + corridor demotion + Sentinel escalation; residual Low.",
            ),
            (
                "RR-PX-02",
                "Hot-shard data loss",
                "High",
                "Replicated hot shard + cold-archive replay + anchored state reconstruction; residual Low.",
            ),
            (
                "RR-PX-03",
                "R2P initiator fraud",
                "Medium",
                "Persona bind + creditor confirmation + executed-leg hold; residual Low.",
            ),
            (
                "RR-PX-04",
                "Envelope mis-configuration",
                "Medium",
                "Quorum-provisioned envelopes + corridor-owner ratification + governance review; residual Medium.",
            ),
            (
                "RR-PX-05",
                "Cold-archive retention gap",
                "Medium",
                "Sovereign retention SLO + RegulatoryGateway disclosure on gap; residual Low.",
            ),
        ],
        "references": [
            "EBA Guidelines on SEPA Instant — Euro instant payments",
            "SARB PayShap framework — South African instant payments",
            "Federal Reserve FedNow Operating Circular",
            "UK Faster Payments Service rulebook",
            "CPMI-IOSCO PFMI Principle 8 — Settlement finality",
            "ISO 20022 pacs.008 / pain.013 — Instant payment shapes",
            "NIST FIPS 180-4 — SHA-256",
            "ISO 27001 Annex A.12 / A.14 — Operations and secure development",
            "KoreNet internal: `KorePayX.Module/Services/KorePayXUetrSearchService.cs`",
            "KoreNet internal: `KorePay.Module` — slow-lane coupler and compliance surface",
        ],
        "interfaces": [
            (
                "Submit an express payment (gRPC)",
                "proto",
                """rpc SubmitExpressPayment(ExpressPaymentInstruction) returns (ExpressPaymentReceipt);

message ExpressPaymentInstruction {
  string uetr = 1;
  string corridor = 2;                    // inst.eu.sepa-inst | inst.za.payshap | inst.us.rtp | inst.us.fednow | inst.uk.fps
  string originator_kid = 3;
  string beneficiary_kid = 4;
  Money amount = 5;
  string instant_rail = 6;                // SEPA_INST | PAYSHAP | RTP | FEDNOW | FPS
  string r2p_reference = 7;               // optional — Request-to-Pay reference
}

message ExpressPaymentReceipt {
  string uetr = 1;
  ExpressPaymentState state = 2;          // ADMITTED | RATE_CHECKED | EXECUTED | INDEXED | ATTESTED | HELD
  string rail_receipt_ref = 3;
  string hot_index_handle = 4;
  string anchor_block = 5;
  google.protobuf.Timestamp final_at = 6;
}
""",
            ),
            (
                "Hot-shard lookup (JSON)",
                "json",
                """GET /v1/korepayx/lookup/4e0a9c8b2d6f1a7e3b5c9d0e4f8a1b2c6d3f
Authorization: Bearer <koreid-service-token>
Accept: application/json

{
  "uetr": "4e0a9c8b2d6f1a7e3b5c9d0e4f8a1b2c6d3f",
  "state": "ATTESTED",
  "rail": "SEPA_INST",
  "final_at": "2026-04-19T11:47:02.813Z",
  "hot_index": "payx-hot-shard-07",
  "archive_handle": null
}
""",
            ),
            (
                "Cold-archive replay (CLI)",
                "bash",
                """korepayx archive-replay \\
    --uetr a8c3b1e7f0d9c4b2a5e8d3f6c1b4a9e0d7c2 \\
    --include-envelope \\
    --include-rail-receipt \\
    --report /var/evidence/korepayx/archive-replay.json
""",
            ),
        ],
        "architecture": [
            (
                "ExpressAdmitService",
                "Authoritative express-lane admit service.",
                "Admits `SubmitExpressPayment` instructions, validates persona binding and instant-rail admissibility, and passes the leg to the rate-check envelope. Surfaced via `KorePayX.Module/Services/KorePayXExpressGrpcService.cs` and shared with KorePay compliance.",
            ),
            (
                "RateEnvelopeGovernor",
                "Per-corridor, per-counterparty envelope governor.",
                "Maintains hourly, daily and monthly envelopes; hold-on-breach runbook engaged; envelopes quorum-provisioned and anchored on KoreChain.",
            ),
            (
                "InstantRailExecutor",
                "Instant-rail executor.",
                "Drives the instant-rail dispatch (SEPA Instant, PayShap, RTP, FedNow, FPS), handles sub-second finality callbacks and reports rail-side receipts under the UETR.",
            ),
            (
                "R2PSurface",
                "Request-to-Pay surface.",
                "Composes and tracks R2P envelopes — creditor-initiated requests, debtor confirmations, cancel paths — and ties them to the underlying express-payment execution.",
            ),
            (
                "HotShardIndex",
                "Hot UETR index.",
                "Serves sub-millisecond UETR lookups for the active retention window; replicated across at least two sovereign regions; NVMe-backed; failure engages the cold-archive fallback.",
            ),
            (
                "ColdArchiveIndex",
                "Cold UETR index.",
                "Serves bounded-latency lookups for historical records; LICK-sealed records; retention aligned to sovereign policy; cold-archive replay composes the full record.",
            ),
            (
                "KorePayXUetrSearchService",
                "UETR-indexed authoritative search.",
                "`KorePayX.Module/Services/KorePayXUetrSearchService.cs` — the single callable surface for UETR lookup, hides the hot/cold split behind a uniform contract.",
            ),
            (
                "SlowLaneCoupler",
                "KorePay demotion coupler.",
                "Demotes a leg that no longer meets the instant-rail envelope to KorePay, preserving the UETR; demotion is anchored for audit.",
            ),
            (
                "ExpressEvidenceArchiver",
                "Express-evidence retention.",
                "Retains admissions, rate-check snapshots, execution receipts and cold-archive entries under the sovereign retention class.",
            ),
            (
                "ExpressComplianceBridge",
                "Sentinel + KorePay bridge.",
                "Brings the full KorePay compliance envelope into the express lane — screening, corridor posture, travel-rule — without sacrificing the velocity envelope.",
            ),
        ],
        "adjacency_upstream": [
            ("korepay", "Shared compliance envelope and slow-lane coupling"),
            ("koreid", "Persona bind on every instruction"),
            ("sentinel", "Live sanctions and compliance posture"),
            ("corridormanagement", "Instant-rail admissibility"),
            ("koreoracle", "Instant-rail latency envelope feed"),
        ],
        "adjacency_downstream": [
            ("railsync", "Instant-rail UV plane"),
            ("koreledger", "Express-lane posting via shared FabricData"),
            ("paymentfinality", "Finality-crystallisation coupling"),
            ("omniview", "Instant-lane health and headroom"),
            ("korechain", "Execution-envelope anchoring"),
        ],
    },
    "korevalues": {
        "primary_service_class": "KoreValuesService",
        "primary_interface": "IKoreValuesService",
        "grpc_class": "KoreValuesGrpcService",
        "uetr_search_class": "KoreValuesUetrSearchService",
        "optional_support_class": "TierPolicyService",
        "csproj_path": "KoreValues.Module/KoreValues.Module.csproj",
        "domain_noun": "tier evaluation",
        "domain_noun_plural": "tier evaluations",
        "state_enum_name": "TierEvaluationState",
        "state_enum_values": "ADMITTED | CLASSIFIED | PRICED | ATTESTED | ENFORCED",
        "request_message": "TierEvaluationRequest",
        "receipt_message": "TierEvaluationReceipt",
        "primary_rpc": "EvaluateTier",
        "corridor_examples": "tier.institutional · tier.sovereign · tier.corporate · tier.retail-prime · tier.retail-standard",
        "image_tag": "v1.0.0-g8f593b7f62d1",
        "namespace": "korevalues-prod",
        "replicas": "6 admit / 6 classify / 6 price / 4 enforce / 2 uetr-search",
        "resources": "2 vCPU / 4Gi per classify replica; HPA on evaluator depth",
        "runtime": ".NET 10 (`KoreValues.Module.csproj`) + gRPC + LickSigner + Common.Fabric.Security MilitaryGradeSecurity + IntrusionDetectionSystem",
        "threats": [
            (
                "Spoofing",
                "Forged persona at tier evaluation",
                "KoreID binding verified on every request; unbound personas refuse evaluation.",
            ),
            (
                "Tampering",
                "Altered pricing policy bundle",
                "Bundle is LICK-signed and anchored; tampered bundles fail verification and the classifier refuses to evaluate.",
            ),
            (
                "Repudiation",
                "Persona denies an enforced tier",
                "Tier evaluations are UETR-indexed and anchored; KoreValuesUetrSearchService reconstructs the authoritative trail.",
            ),
            (
                "Information Disclosure",
                "Leak of persona-tier through price quotes",
                "Tier-category disclosed only to authorised consumers; pricing envelopes redact tier-class on public surfaces.",
            ),
            (
                "Denial of Service",
                "Flood of evaluation requests",
                "Per-caller rate envelope + IntrusionDetectionSystem signalling + HPA on classify pool.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to mutate tier outside quorum envelope",
                "Mutation paths gated by LickSigner + quorum envelope; unauthorised attempts fail closed and emit `values.breach`.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK seal on every tier-evaluation envelope",
            "LickSigner on every pricing-policy bundle plus FIPS 140-3 Level 3 HSM-backed signer custody",
            "SHA-256 canonical hash of tier + entitlement + pricing surface anchored on KoreChain",
            "TLS 1.3 with mutual authentication on every consumer channel",
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 17", "Operational risk on policy engines"),
            ("SOC 2 Type II", "Operational controls on values-governance"),
            ("ISO 27001 Annex A.9 / A.12", "Access control and operations security"),
            ("FSCA Conduct Standard 3", "Fair pricing and disclosure posture"),
            ("POPIA / GDPR Article 5", "Minimisation on persona-tier processing"),
        ],
        "slo": [
            ("Tier-evaluation p99", "≤ 20 ms", "persona → tier decision"),
            ("Unauthorised tier-change rate", "0", "every change quorum-attested"),
            ("Entitlement-envelope coverage", "100%", "no persona outside envelope"),
            (
                "Bundle attestation freshness",
                "≤ 24 h",
                "active bundle anchored within 24 hours",
            ),
            (
                "Exception-disclosure coverage",
                "100%",
                "off-list pricing surfaced to RegulatoryGateway",
            ),
        ],
        "runbooks": [
            (
                "Bundle rotation",
                "Quorum promotes a new policy bundle; shadow-run for 72 hours; enforcement switch requires ratification; legacy bundle retained for replay.",
            ),
            (
                "Exception pricing",
                "Operator requests off-list pricing; quorum signs the exception envelope; RegulatoryGateway pre-disclosure composed; anchored before enforcement.",
            ),
            (
                "Intrusion-signal alert",
                "IntrusionDetectionSystem raises an alert on a mutation path; mutation path suspended; Sentinel escalation; KoreVault key rotation as defence-in-depth.",
            ),
            (
                "Tier-downgrade dispute",
                "Persona disputes a downgrade; dispute workflow engages; evidence replay run; quorum decision either ratifies or reverts.",
            ),
        ],
        "observability": [
            "KorePulse signals: `values.admitted`, `values.classified`, `values.priced`, `values.attested`, `values.enforced`, `values.breach`, `values.exception`.",
            "Metrics: `evaluation_latency_ms`, `unauthorised_attempts`, `bundle_freshness_h`, `exception_count`, `intrusion_alert_count`.",
            "Traces: admit → classify → price → attest → enforce.",
            "Dashboards: Bundle Freshness, Tier Churn, Exception Disclosure, Intrusion Signals.",
            "Per-evaluation UETR in structured logs across the stack.",
        ],
        "evidence": [
            ("Admission envelope", "Signed evaluation request"),
            ("Classification receipt", "Tier decision with bundle reference"),
            ("Pricing attestation", "Pricing surface snapshot"),
            ("Exception envelope", "Quorum-signed off-list pricing record"),
            ("Enforcement receipt", "Enforcement event with anchor"),
        ],
        "risks": [
            (
                "RR-KV-01",
                "Bundle tamper without attestation",
                "High",
                "LickSigner + quorum provisioning + anchor verification; residual Low.",
            ),
            (
                "RR-KV-02",
                "Silent exception pricing",
                "High",
                "Exception envelope + RegulatoryGateway disclosure + anchored exception; residual Low.",
            ),
            (
                "RR-KV-03",
                "Persona data disclosure on pricing",
                "Medium",
                "Lens-scoped responses + minimum-disclosure pricing; residual Low.",
            ),
            (
                "RR-KV-04",
                "IntrusionDetectionSystem false-positive wave",
                "Medium",
                "Alert-tuning policy + Sentinel correlation + governance review; residual Medium.",
            ),
            (
                "RR-KV-05",
                "Bundle-promotion race",
                "Medium",
                "Shadow-run window + ratification envelope + legacy retention; residual Low.",
            ),
        ],
        "references": [
            "CPMI-IOSCO PFMI Principle 17 — Operational risk",
            "SOC 2 Type II — Operational controls",
            "ISO 27001 Annex A.9 / A.12 — Access control and operations security",
            "FSCA Conduct Standard 3 — Fair pricing and disclosure",
            "POPIA / GDPR Article 5 — Minimisation",
            "NIST FIPS 140-3 — HSM key management",
            "NIST FIPS 180-4 — SHA-256",
            "KoreNet internal: `KoreValues.Module/Services/KoreValuesService.cs`",
            "KoreNet internal: `KoreValues.Module/Services/TierPolicyService.cs`",
            "KoreNet internal: `Common.Fabric.Security.MilitaryGradeSecurity` + `IntrusionDetectionSystem`",
        ],
        "interfaces": [
            (
                "Evaluate a persona's tier (gRPC)",
                "proto",
                """rpc EvaluateTier(TierEvaluationRequest) returns (TierEvaluationReceipt);

message TierEvaluationRequest {
  string uetr = 1;
  string persona_kid = 2;                 // KoreID persona
  string corridor = 3;                    // optional — corridor context
  string policy_bundle_ref = 4;           // quorum-signed bundle
  repeated string requested_capabilities = 5;
}

message TierEvaluationReceipt {
  string uetr = 1;
  string tier = 2;                        // tier.institutional | tier.sovereign | tier.corporate | tier.retail-prime | tier.retail-standard
  repeated Entitlement entitlements = 3;
  PricingSurface pricing = 4;
  string bundle_hash = 5;
  string anchor_block = 6;
  google.protobuf.Timestamp evaluated_at = 7;
}
""",
            ),
            (
                "Exception-pricing envelope (JSON)",
                "json",
                """POST /v1/korevalues/exception
Authorization: Bearer <koreid-quorum-token>

{
  "persona_kid": "kid:za_inst_a8c1e2b7",
  "corridor": "kn-zar-za",
  "capability": "payment.execute.instant",
  "off_list_pricing": {"fee_bps": 2.5, "min_fee": "1.50 ZAR"},
  "justification": "strategic.partnership.2026q2",
  "quorum_signers": [
    "kid:finance_chair",
    "kid:operations_chair",
    "kid:compliance_chair"
  ],
  "regulatorygateway_disclosure": true
}
""",
            ),
            (
                "Tier-history replay (CLI)",
                "bash",
                """korevalues history \\
    --persona kid:za_inst_a8c1e2b7 \\
    --from 2024-01-01 \\
    --to 2026-04-19 \\
    --include-exceptions \\
    --include-anchors \\
    --report /var/evidence/korevalues/tier-history.json
""",
            ),
        ],
        "architecture": [
            (
                "KoreValuesService",
                "Authoritative values-governance orchestrator.",
                "Admits `EvaluateTier` requests, drives classification, pricing and enforcement. Lives in `KoreValues.Module/Services/KoreValuesService.cs` with gRPC surface in `KoreValues.Module/Services/KoreValuesGrpcService.cs`.",
            ),
            (
                "TierPolicyService",
                "Authoritative tier / entitlement / pricing mapping.",
                "Holds the quorum-signed bundle of persona → tier, tier → entitlement and entitlement → pricing mappings. Implemented in `KoreValues.Module/Services/TierPolicyService.cs`.",
            ),
            (
                "LickSigner",
                "LICK signing surface.",
                "HMAC-SHA256 signer for every evaluation envelope; keyed by the sovereign LICK key held in KoreVault under FIPS 140-3 Level 3 sealing.",
            ),
            (
                "MilitaryGradeSecurity",
                "Hardened security surface.",
                "`Common.Fabric.Security.IMilitaryGradeSecurity` — hardens every mutation path with fail-closed posture, tamper detection and audit emission.",
            ),
            (
                "IntrusionDetectionSystem",
                "IDS surface on mutation paths.",
                "`Common.Fabric.Security.IIntrusionDetectionSystem` — flags anomalous evaluation patterns, mutation attempts and rate-limit breaches; Sentinel-correlated.",
            ),
            (
                "BundlePromoter",
                "Quorum-gated bundle promoter.",
                "Promotes new policy bundles through shadow-run → ratification → enforce; legacy bundles retained for replay; every promotion anchored on KoreChain.",
            ),
            (
                "ExceptionComposer",
                "Off-list pricing composer.",
                "Composes quorum-signed exception envelopes; every exception is RegulatoryGateway-disclosable and anchored before enforcement.",
            ),
            (
                "EnforcementBus",
                "Tier / pricing enforcement publisher.",
                "Publishes tier and pricing outcomes to dependent modules (KorePay, KorePayX, KoreOrchestrator); enforcement receipts are anchored.",
            ),
            (
                "KoreValuesUetrSearchService",
                "UETR-indexed evaluation search.",
                "Authoritative lookup implemented in `KoreValues.Module/Services/KoreValuesUetrSearchService.cs`; reconstructs the evaluation trail for any UETR.",
            ),
            (
                "ValuesEvidenceArchiver",
                "Values-evidence retention.",
                "Retains admissions, classifications, pricing envelopes, exception envelopes and enforcement receipts under the values retention class.",
            ),
        ],
        "adjacency_upstream": [
            ("koreid", "Persona binding"),
            ("korevault", "LICK key + HSM custody"),
            ("lick", "Bundle + envelope signing"),
            ("sentinel", "Intrusion-signal correlation + incident escalation"),
            ("regulatorygateway", "Jurisdictional and conduct posture"),
        ],
        "adjacency_downstream": [
            ("korepay", "Tier and pricing enforcement on payments"),
            ("korepayx", "Envelope + pricing on express lane"),
            ("koreorchestrator", "Persona-tier gating on orchestrated flows"),
            ("omniview", "Tier churn + exception lens"),
            ("korechain", "Bundle + exception anchoring"),
        ],
    },
    "koredoctor": {
        "primary_service_class": "DiagnosisEngine",
        "primary_interface": "github.com/Kore-Collective-Pty-Ltd/koredoctor/internal/diagnosis",
        "grpc_class": "KoreDoctorAdminGrpc (Go gRPC server)",
        "uetr_search_class": "IncidentEvidenceIndex",
        "optional_support_class": "scanCmd / applyCmd (cobra commands)",
        "csproj_path": "cmd/koredoctor/main.go + Infrastructure/koredoctor (chart)",
        "domain_noun": "cluster incident",
        "domain_noun_plural": "cluster incidents",
        "state_enum_name": "IncidentState",
        "state_enum_values": "DETECTED | DIAGNOSED | PLANNED | QUORUM_PENDING | APPLIED | CLEARED",
        "request_message": "IncidentScanRequest",
        "receipt_message": "IncidentReport",
        "primary_rpc": "RunScan",
        "corridor_examples": "kore-api · kore-fabric · korenet-umbrella · kube-system",
        "image_tag": "v1.0.0-g169bef2ce91c",
        "namespace": "koredoctor-prod",
        "replicas": "3 scanner / 2 applier / 2 watcher / 2 evidence-writer (in-cluster DaemonSet overlay)",
        "resources": "1 vCPU / 2Gi per scanner pod; RBAC scoped to declared namespaces",
        "runtime": "Go 1.24 (`cmd/koredoctor`) + cobra CLI + in-cluster diagnosis engine + go.uber.org/zap structured logging",
        "threats": [
            (
                "Spoofing",
                "Fabricated operator identity on an `apply`",
                "Operator identity bound to a KoreID certificate; `--force-prod` requires the confirmation string anchored to the operator's persona.",
            ),
            (
                "Tampering",
                "Altered plan between diagnosis and apply",
                "Plan hash sealed at diagnosis; apply verifies the hash; mismatch fails closed and emits `doctor.plan.tamper`.",
            ),
            (
                "Repudiation",
                "Operator denies an apply",
                "Every apply produces a LICK-signed envelope anchored on KoreChain; the operator's confirmation string and KoreID signature are part of the envelope.",
            ),
            (
                "Information Disclosure",
                "Leak of cluster-state data through scan output",
                "Scan output lens-scoped to operator entitlement; secrets never exposed; telemetry redacts secret references.",
            ),
            (
                "Denial of Service",
                "Flood of scan requests",
                "Per-operator envelope + HPA on scanner; excess scan requests refused with a signed refusal envelope.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to mutate a non-declared namespace",
                "Namespace scope baked into RBAC + runtime check; mutations outside scope fail closed and emit `doctor.scope.breach`.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK seal on every apply envelope",
            "SHA-256 hash of scan output and plan, anchored on KoreChain",
            "KoreID-bound operator signature on every apply, plus confirmation string",
            "TLS 1.3 with mutual authentication on every Kubernetes API client channel",
        ],
        "regulatory": [
            ("CIS Kubernetes Benchmark v1.9", "Cluster-hardening posture"),
            ("NIST SP 800-190", "Application container security"),
            ("ISO 27001 Annex A.12 / A.14", "Operations and secure development"),
            ("SOC 2 Type II", "Change-control integrity"),
            ("CNCF Cluster Hardening Guidance 2024", "Production posture"),
        ],
        "slo": [
            ("Scan coverage", "100%", "declared namespaces fully enumerated"),
            (
                "Unauthorised production mutation",
                "0",
                "no prod apply without --force-prod + quorum",
            ),
            ("Incident MTTR (apply mode)", "≤ 5 minutes", "detect → healthy"),
            ("False-positive rate", "≤ 1%", "vs operator review"),
            ("Evidence-anchor completeness", "100%", "every apply anchored"),
        ],
        "runbooks": [
            (
                "Crashing pod correlation",
                "Scan detects a CrashLoopBackOff across a deployment; plan proposes image-revert or config-rollback; apply requires `--force-prod` and confirmation; post-apply health validated against KorePulse cohort.",
            ),
            (
                "Image-pull storm",
                "Pull failures cluster on a registry; plan proposes registry fail-over to mirror; apply gated by quorum on production; registry-owner notified.",
            ),
            (
                "Pending-pod queue",
                "Pods pending on scheduling constraints; plan proposes node-pool scale or taint clearance; apply gated by environment.",
            ),
            (
                "Evidence-anchor failure",
                "Apply succeeded but anchor failed inside the finality window; apply demoted to `UNATTESTED`; Sentinel escalates; quorum re-anchors or rolls back.",
            ),
        ],
        "observability": [
            "KorePulse signals: `doctor.scanned`, `doctor.diagnosed`, `doctor.planned`, `doctor.quorum_pending`, `doctor.applied`, `doctor.cleared`, `doctor.plan.tamper`, `doctor.scope.breach`.",
            "Metrics: `scan_coverage_pct`, `unauthorised_mutation_count`, `mttr_seconds`, `false_positive_pct`, `anchor_completeness_pct`.",
            "Traces: scan → diagnose → plan → quorum → apply → health-validate → anchor.",
            "Dashboards: Cluster Health, Incident Funnel, Apply Authority Map, Namespace-Scope Conformance.",
            "Per-incident correlation id in zap structured logs across all stages.",
        ],
        "evidence": [
            ("Scan-output record", "Hash-anchored scan evidence"),
            ("Plan envelope", "Plan hash + corrective ops"),
            ("Apply envelope", "LICK-signed apply record"),
            ("Health-validation receipt", "Post-apply cohort validation"),
            ("Anchor receipt", "KoreChain anchor block for the apply"),
        ],
        "risks": [
            (
                "RR-KD-01",
                "Unauthorised production mutation",
                "Catastrophic",
                "`--force-prod` flag + confirmation string + quorum envelope + anchor; residual Low.",
            ),
            (
                "RR-KD-02",
                "Out-of-scope namespace mutation",
                "High",
                "RBAC scope + runtime check + Sentinel escalation on breach; residual Low.",
            ),
            (
                "RR-KD-03",
                "Plan-hash tamper between diagnose and apply",
                "High",
                "Plan-hash verification at apply + fail-closed posture + `doctor.plan.tamper` signal; residual Low.",
            ),
            (
                "RR-KD-04",
                "Health-validation false-positive",
                "Medium",
                "KorePulse cohort confirmation + configurable dwell-time + quorum review; residual Medium.",
            ),
            (
                "RR-KD-05",
                "Anchor-service outage mid-apply",
                "High",
                "Apply demoted to `UNATTESTED` + Sentinel incident + quorum re-anchor path; residual Low.",
            ),
        ],
        "references": [
            "CIS Kubernetes Benchmark v1.9",
            "NIST SP 800-190 — Application container security",
            "ISO 27001 Annex A.12 / A.14 — Operations and secure development",
            "SOC 2 Type II — Change-control integrity",
            "CNCF Cluster Hardening Guidance 2024",
            "Kubernetes Controller Pattern (controller-runtime)",
            "NIST FIPS 180-4 — SHA-256",
            "KoreNet internal: `cmd/koredoctor/main.go` (cobra CLI + scan / apply commands)",
            "KoreNet internal: `internal/diagnosis/DiagnosisEngine` (incident correlator)",
            "KoreNet internal: `Infrastructure/koredoctor` + `charts/koredoctor-module`",
        ],
        "interfaces": [
            (
                "Run a sovereign scan (CLI)",
                "bash",
                """# Scan — diagnose but do not mutate.
koredoctor scan \\
    --namespaces kore-api,kore-fabric \\
    --include-system=false \\
    --emit-korepulse \\
    --report /var/evidence/koredoctor/scan-2026-04-19.json

# Plan — compose a remediation plan from the most recent scan.
koredoctor plan \\
    --scan-report /var/evidence/koredoctor/scan-2026-04-19.json \\
    --plan-out /var/evidence/koredoctor/plan-2026-04-19.json

# Apply — requires --force-prod + confirmation for production namespaces.
koredoctor apply \\
    --plan /var/evidence/koredoctor/plan-2026-04-19.json \\
    --force-prod \\
    --confirm "I AM OPERATOR kid:ops_chair" \\
    --quorum-envelope /var/evidence/koredoctor/quorum-2026-04-19.json \\
    --anchor-on-chain
""",
            ),
            (
                "Apply envelope (JSON)",
                "json",
                """POST /v1/koredoctor/apply
Authorization: Bearer <koreid-operator-token>

{
  "plan_hash": "0x5e3a4c1b9d2f7a6c8e0d1b3f5a7c9e1b3d5f7a9c0e1b3d5f7a9c0e1b3d5f7a9c",
  "target_namespaces": ["kore-api", "kore-fabric"],
  "operator_kid": "kid:ops_chair",
  "confirmation": "I AM OPERATOR kid:ops_chair",
  "quorum_signers": [
    "kid:ops_chair",
    "kid:platform_chair",
    "kid:security_chair"
  ],
  "anchor_on_chain": true
}
""",
            ),
            (
                "Incident-evidence replay (CLI)",
                "bash",
                """koredoctor incident replay \\
    --incident-id inc-2026-04-19-kore-api-003 \\
    --include-plan \\
    --include-apply \\
    --include-anchor \\
    --report /var/evidence/koredoctor/incident-replay.json
""",
            ),
        ],
        "architecture": [
            (
                "DiagnosisEngine",
                "Authoritative incident correlator.",
                "Go package `internal/diagnosis` — correlates pending, crashing and image-pull pods across declared namespaces and produces incident records. Invoked by the `scan` cobra command in `cmd/koredoctor/main.go`.",
            ),
            (
                "CobraCLI",
                "Operator interaction surface.",
                "The `cmd/koredoctor/main.go` cobra CLI exposes `scan`, `plan`, `apply`, `incident`, `replay` commands with strict flags for `--apply`, `--force-prod`, `--confirm`, `--namespaces`, `--include-system`.",
            ),
            (
                "NamespaceResolver",
                "Namespace-scope resolver.",
                "Resolves the target namespace set by combining default namespaces (`kore-api`, `kore-fabric`, `kube-system`), explicit `--namespaces`, and include/exclude filters; refuses to enumerate beyond declared scope.",
            ),
            (
                "PlanComposer",
                "Remediation-plan composer.",
                "Consumes a scan report and produces a sequence of corrective Kubernetes operations; composes the plan hash (SHA-256 over canonical JSON).",
            ),
            (
                "QuorumGate",
                "Production-mutation quorum gate.",
                "Enforces `--force-prod` and `--confirm` flags and validates the quorum envelope before the applier runs; unauthorised apply attempts fail closed.",
            ),
            (
                "Applier",
                "Kubernetes mutation executor.",
                "Executes the planned operations using a scoped Kubernetes client (controller-runtime); emits pre-op and post-op health snapshots.",
            ),
            (
                "HealthValidator",
                "Post-apply health validator.",
                "Runs a KorePulse-cohort validation after apply; a failing post-apply state triggers Sentinel escalation and a quorum rollback path.",
            ),
            (
                "EvidenceWriter",
                "Evidence emitter.",
                "Writes scan, plan, apply and health receipts to the configured evidence path; LICK-signs the apply envelope; submits for KoreChain anchoring.",
            ),
            (
                "IncidentEvidenceIndex",
                "Incident-evidence index.",
                "UETR-adjacent index keyed by `incident_id` and `plan_hash`; serves `incident replay` command and OmniView.",
            ),
            (
                "KorePulseEmitter",
                "KorePulse signal surface.",
                "Emits `doctor.*` signals for every lifecycle transition; OmniView and QU.E.S.T. consume for live operator cards.",
            ),
        ],
        "adjacency_upstream": [
            ("koreid", "Operator identity + confirmation bind"),
            ("lick", "Apply envelope signing"),
            ("korevault", "Operator key + confirmation-secret custody"),
            ("sentinel", "Escalation on breach / failed apply / anchor lag"),
            ("kors-golive", "Release-pipeline coupling"),
        ],
        "adjacency_downstream": [
            ("korechain", "Apply-envelope anchoring"),
            ("korepulse", "Lifecycle signals"),
            ("omniview", "Cluster-health lens"),
            (
                "koreorchestrator",
                "Incident-feedback loop to orchestrator-driven workflows",
            ),
            ("regulatorygateway", "Change-control disclosure on material clusters"),
        ],
    },
}


# ---------------------------------------------------------------------------
# Generator helpers — weave slug-specific seeds into sovereign scaffolding.
#
# Each helper below converts the per-slug SEEDS_W04 entry into the equivalent
# entry for a particular generated dict. The output shape is identical to the
# one used by extras.py and extras_b3.py so the expand.py + build_pdfs.py
# pipeline consumes it under the same rules.
# ---------------------------------------------------------------------------


def _architecture_for(slug: str) -> list[tuple[str, str, str]]:
    """Return the ARCHITECTURE entry for `slug`.

    The seed already carries 9-10 (component, role, detail) tuples; the
    helper validates and passes through so the expand.py architecture
    builder finds the exact shape it expects.
    """
    seed = SEEDS_W04[slug]
    arch = seed["architecture"]
    if len(arch) < 9:
        raise RuntimeError(f"ARCHITECTURE seed for {slug} has fewer than 9 components")
    for t in arch:
        if len(t) != 3:
            raise RuntimeError(
                f"ARCHITECTURE seed for {slug} has a component with wrong arity"
            )
    return [tuple(t) for t in arch]


def _security_for(slug: str) -> dict:
    """Return the SECURITY entry for `slug`.

    Threats, crypto primitives and regulatory anchors are slug-specific
    in the seed. The helper wraps them in the canonical dict shape.
    """
    seed = SEEDS_W04[slug]
    threats = seed["threats"]
    crypto = seed["crypto"]
    regulatory = seed["regulatory"]
    if len(threats) < 6:
        raise RuntimeError(f"SECURITY threats for {slug} has fewer than 6 entries")
    if len(crypto) < 4:
        raise RuntimeError(f"SECURITY crypto for {slug} has fewer than 4 entries")
    if len(regulatory) < 5:
        raise RuntimeError(f"SECURITY regulatory for {slug} has fewer than 5 entries")
    return {
        "threats": [tuple(t) for t in threats],
        "crypto": list(crypto),
        "regulatory": [tuple(r) for r in regulatory],
    }


def _operations_for(slug: str) -> dict:
    """Return the OPERATIONS entry for `slug`."""
    seed = SEEDS_W04[slug]
    slo = seed["slo"]
    runbooks = seed["runbooks"]
    observability = seed["observability"]
    evidence = seed["evidence"]
    if len(slo) < 5:
        raise RuntimeError(f"OPERATIONS SLO for {slug} has fewer than 5 entries")
    if len(runbooks) < 4:
        raise RuntimeError(f"OPERATIONS runbooks for {slug} has fewer than 4 entries")
    if len(observability) < 5:
        raise RuntimeError(
            f"OPERATIONS observability for {slug} has fewer than 5 entries"
        )
    if len(evidence) < 5:
        raise RuntimeError(f"OPERATIONS evidence for {slug} has fewer than 5 entries")
    return {
        "slo": [tuple(s) for s in slo],
        "runbooks": [tuple(r) for r in runbooks],
        "observability": list(observability),
        "evidence": [tuple(e) for e in evidence],
    }


def _interfaces_for(slug: str) -> list[tuple[str, str, str]]:
    """Return the INTERFACES entry for `slug` (3 tuples)."""
    seed = SEEDS_W04[slug]
    items = seed["interfaces"]
    if len(items) != 3:
        raise RuntimeError(f"INTERFACES for {slug} must have exactly 3 entries")
    out: list[tuple[str, str, str]] = []
    for title, lang, body in items:
        out.append((title, lang, body))
    return out


def _adjacency_for(slug: str) -> dict[str, list[tuple[str, str]]]:
    """Return the ADJACENCY entry for `slug`."""
    seed = SEEDS_W04[slug]
    up = seed["adjacency_upstream"]
    dn = seed["adjacency_downstream"]
    if len(up) < 5:
        raise RuntimeError(f"ADJACENCY upstream for {slug} has fewer than 5 entries")
    if len(dn) < 4:
        raise RuntimeError(f"ADJACENCY downstream for {slug} has fewer than 4 entries")
    return {
        "upstream": [tuple(t) for t in up],
        "downstream": [tuple(t) for t in dn],
    }


def _deployment_for(slug: str) -> dict:
    """Return the DEPLOYMENT entry for `slug`.

    Target cluster is the sovereign production cluster across every W04
    module; namespace, runtime, image, replicas and resources are
    slug-specific from the seed.
    """
    seed = SEEDS_W04[slug]
    return {
        "target": f"AKS cluster `akskoreneet` — {seed['domain_noun']} surface",
        "namespace": seed["namespace"],
        "runtime": seed["runtime"],
        "image": f"kmsacr.azurecr.io/{slug}:{seed['image_tag']}",
        "replicas": seed["replicas"],
        "resources": seed["resources"],
    }


def _risk_register_for(slug: str) -> list[tuple[str, str, str, str]]:
    """Return the RISK_REGISTER entry for `slug` (5 tuples)."""
    seed = SEEDS_W04[slug]
    risks = seed["risks"]
    if len(risks) < 5:
        raise RuntimeError(f"RISK_REGISTER for {slug} has fewer than 5 entries")
    return [tuple(r) for r in risks]


def _references_for(slug: str) -> list[str]:
    """Return the REFERENCES entry for `slug`."""
    seed = SEEDS_W04[slug]
    refs = seed["references"]
    if len(refs) < 8:
        raise RuntimeError(f"REFERENCES for {slug} has fewer than 8 entries")
    return list(refs)


# ---------------------------------------------------------------------------
# Generated dicts
# ---------------------------------------------------------------------------


def _build(fn: Callable[[str], object]) -> dict:
    return {slug: fn(slug) for slug in ORDER_W04}


ARCHITECTURE_W04: dict[str, list[tuple[str, str, str]]] = _build(_architecture_for)
SECURITY_W04: dict[str, dict] = _build(_security_for)
OPERATIONS_W04: dict[str, dict] = _build(_operations_for)
INTERFACES_W04: dict[str, list[tuple[str, str, str]]] = _build(_interfaces_for)
ADJACENCY_W04: dict[str, dict[str, list[tuple[str, str]]]] = _build(_adjacency_for)
DEPLOYMENT_W04: dict[str, dict] = _build(_deployment_for)
RISK_REGISTER_W04: dict[str, list[tuple[str, str, str, str]]] = _build(
    _risk_register_for
)
REFERENCES_W04: dict[str, list[str]] = _build(_references_for)


# ---------------------------------------------------------------------------
# Self-consistency guards — refuse to import if any slug is missing any dict.
# ---------------------------------------------------------------------------

_REQUIRED_DICTS = (
    ("MODULES_W04", MODULES_W04),
    ("DOCTRINE_W04", DOCTRINE_W04),
    ("ARCHITECTURE_W04", ARCHITECTURE_W04),
    ("SECURITY_W04", SECURITY_W04),
    ("OPERATIONS_W04", OPERATIONS_W04),
    ("INTERFACES_W04", INTERFACES_W04),
    ("ADJACENCY_W04", ADJACENCY_W04),
    ("DEPLOYMENT_W04", DEPLOYMENT_W04),
    ("RISK_REGISTER_W04", RISK_REGISTER_W04),
    ("REFERENCES_W04", REFERENCES_W04),
)

for _name, _d in _REQUIRED_DICTS:
    _missing = [s for s in ORDER_W04 if s not in _d]
    if _missing:
        raise RuntimeError(
            f"{_name} is missing slug(s): {_missing} (required by ORDER_W04)"
        )
