"""
Tier A batch 3 — eight sovereign module white-papers beyond the batch 1 / 2 pack.

Each dict below mirrors the shape of the equivalent dict in extras.py so
expand.py merges base + batch 1/2 + batch 3 at runtime under the same
collision-safe pipeline.

Modules covered (KN-WP-042 … KN-WP-049):
  - OnOffRamp             — fiat / digital asset ramp
  - SovereignEscrow       — sovereign quorum-release escrow
  - RTGSConnector         — real-time gross-settlement connector
  - SettlementClearing    — clearing-house netting / exposure / defaulter-pays
  - KoreOracle            — sovereign price / rate / list oracle
  - MoneySupply           — money-supply measurement and quota governance
  - FX                    — sovereign foreign-exchange engine
  - PaymentFinality       — payment-finality doctrine and posting discipline

All content is authored from the production codebase (OnOffRamp.Module,
SovereignEscrow.Module, RTGSConnector.Module, SettlementClearing.Module,
KoreOracle.Module, MoneySupply.Module, FX.Module, PaymentFinality.Module)
and the sovereign operating doctrine of the Kore Nation.
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# modules.py MODULES entries
# ---------------------------------------------------------------------------

MODULES_B3: dict[str, dict] = {
    "onofframp": {
        "name": "OnOffRamp",
        "tagline": "Sovereign fiat ↔ digital-asset ramp with source-of-funds gating and finality guarantees",
        "classification": "Core Platform · Ramp",
        "reference": "KN-WP-042",
        "pillars": [
            ("Source-of-Funds Gating", "Every ramp leg evidence-backed"),
            ("KYC / AML Envelope", "KoreID-bound identity + Sentinel screening"),
            ("Atomic Ramp", "Fiat and digital legs settle together or not at all"),
            ("UETR-Indexed", "End-to-end reference across both legs"),
            ("Sovereign Quota", "Per-corridor daily / monthly quota envelopes"),
            ("Finality Guarantee", "KoreChain anchor before value release"),
        ],
        "flow": ["Intake", "Screen", "Quote", "Settle", "Attest"],
        "integrations": [
            "koreid",
            "korevault",
            "sentinel",
            "railsync",
            "koreledger",
            "stablecoin",
            "corridormanagement",
            "fx",
        ],
        "metrics": [
            ("Ramp finality p95", "≤ 90 s", "customer submit → value available"),
            ("Source-of-funds hit-rate", "100%", "every leg gated"),
            ("Reversal rate", "≤ 0.02%", "post-finality reversals"),
        ],
    },
    "sovereignescrow": {
        "name": "SovereignEscrow",
        "tagline": "Sovereign-grade quorum-release escrow for high-value and contingent settlement",
        "classification": "Core Platform · Settlement Primitive",
        "reference": "KN-WP-043",
        "pillars": [
            ("Quorum Release", "m-of-n sovereign signer envelope on release"),
            ("Condition Evidence", "Every release backed by signed evidence"),
            ("Atomic Coupling", "Release coupled to atomic settlement primitive"),
            ("Tamper-Evident Custody", "Vault-backed key material, hash-linked"),
            ("Deterministic Replay", "Full escrow lifecycle replayable"),
            ("KoreChain-Anchored", "Every state transition anchored"),
        ],
        "flow": ["Lock", "Witness", "Evaluate", "Release", "Attest"],
        "integrations": [
            "korevault",
            "koreledger",
            "korechain",
            "koreid",
            "sentinel",
            "lick",
            "paymentfinality",
        ],
        "metrics": [
            ("Release latency p99", "≤ 12 s", "quorum-seal to settlement"),
            ("Quorum success", "≥ 99.97%", "first-pass quorum collection"),
            ("Escrow drift", "0", "no silent value change in lock"),
        ],
    },
    "rtgsconnector": {
        "name": "RTGSConnector",
        "tagline": "Sovereign real-time gross-settlement connector to central-bank systems",
        "classification": "Core Platform · Rail Connector",
        "reference": "KN-WP-044",
        "pillars": [
            ("Central-Bank Channels", "SAMOS · FedWire · TARGET2 · CHAPS · BI-RTGS"),
            ("Gross Settlement", "No netting — every message final per leg"),
            ("ISO 20022 Native", "pacs.009 / pacs.002 / camt on every corridor"),
            ("Liquidity Governance", "Position envelope per central-bank window"),
            ("Timed Windows", "Cut-off clocks aligned to each RTGS schedule"),
            ("Sovereign Posture", "Per-central-bank posture surfaced live"),
        ],
        "flow": ["Prepare", "Submit", "Confirm", "Anchor", "Reconcile"],
        "integrations": [
            "koreiso20022",
            "koreledger",
            "railsync",
            "corridormanagement",
            "nostromanagement",
            "sentinel",
            "omniview",
            "regulatorygateway",
        ],
        "metrics": [
            ("Submit latency p99", "≤ 400 ms", "payload-ready to rail accept"),
            ("RTGS accept rate", "≥ 99.95%", "first-attempt accept by central bank"),
            ("Cut-off adherence", "100%", "no post-window submissions"),
        ],
    },
    "settlementclearing": {
        "name": "SettlementClearing",
        "tagline": "Sovereign clearing-house pipeline with netting, exposure windows and defaulter-pays discipline",
        "classification": "Core Platform · Clearing",
        "reference": "KN-WP-045",
        "pillars": [
            (
                "Bilateral / Multilateral Netting",
                "Participant-by-participant netting sets",
            ),
            ("Exposure Windows", "Per-participant running exposure envelope"),
            ("Defaulter-Pays", "Participant default pre-funded against margin"),
            ("Finality Point", "Crystallised finality at each window close"),
            ("KMA / UMA Integration", "Kore Mesh / Unified Mesh Account coupling"),
            ("Sovereign Oversight", "Every clearing cycle anchored and attested"),
        ],
        "flow": ["Admit", "Accumulate", "Net", "Settle", "Attest"],
        "integrations": [
            "koreledger",
            "korereconcile",
            "koreorchestrator",
            "koreexchange",
            "corridormanagement",
            "sentinel",
            "regulatorygateway",
            "paymentfinality",
        ],
        "metrics": [
            ("Window close latency p99", "≤ 2 s", "window-cut to finality"),
            ("Net-zero accuracy", "100%", "netting equation balances"),
            ("Default coverage", "≥ 110%", "pre-funded margin vs peak exposure"),
        ],
    },
    "koreoracle": {
        "name": "KoreOracle",
        "tagline": "Sovereign price, rate and reference-list oracle with quorum-attested publication",
        "classification": "Core Platform · Reference Data",
        "reference": "KN-WP-046",
        "pillars": [
            ("Multi-Source Ingest", "≥ 5 upstream providers per feed"),
            ("Median-of-Medians", "Outlier-robust aggregation"),
            ("Quorum Publication", "BLS-threshold signature on every tick"),
            ("Deviation Gating", "Tick rejected when source spread exceeds envelope"),
            ("KoreChain Anchoring", "Every published tick anchored"),
            ("Sovereign Subscription", "Per-consumer lens + entitlement"),
        ],
        "flow": ["Ingest", "Aggregate", "Attest", "Publish", "Anchor"],
        "integrations": [
            "korepulse",
            "koreledger",
            "fx",
            "koreexchange",
            "koredex",
            "stablecoin",
            "sentinel",
            "lick",
        ],
        "metrics": [
            ("Tick latency p99", "≤ 250 ms", "upstream print to consumer tick"),
            ("Deviation-rejection rate", "≤ 0.5%", "ticks rejected for spread"),
            ("Publication integrity", "100%", "every tick quorum-signed"),
        ],
    },
    "moneysupply": {
        "name": "MoneySupply",
        "tagline": "Sovereign money-supply measurement, velocity attestation and quota governance",
        "classification": "Core Platform · Monetary Governance",
        "reference": "KN-WP-047",
        "pillars": [
            ("M0–M3 Measurement", "Sovereign aggregates over the ledger estate"),
            ("Velocity Attestation", "GDP-free on-ledger velocity surface"),
            ("Quota Envelopes", "Per-corridor issuance / redemption ceilings"),
            ("Sovereign Posture", "M-aggregate posture surfaced to governance"),
            ("Attested Publication", "Quorum-signed disclosure per reporting window"),
            ("KoreChain-Anchored", "Every aggregate anchored on publication"),
        ],
        "flow": ["Collect", "Aggregate", "Attest", "Disclose", "Govern"],
        "integrations": [
            "koreledger",
            "stablecoin",
            "koretreasury",
            "nostromanagement",
            "corridormanagement",
            "regulatorygateway",
            "omniview",
            "koreoracle",
        ],
        "metrics": [
            ("Aggregate freshness", "≤ 60 s", "ledger print → aggregate surface"),
            ("Quota-gate hit-rate", "100%", "no un-gated issuance / redemption"),
            ("Disclosure integrity", "100%", "every aggregate quorum-signed"),
        ],
    },
    "fx": {
        "name": "FX",
        "tagline": "Sovereign foreign-exchange engine with rate envelopes, hedged positions and UETR-linked settlement",
        "classification": "Core Platform · FX",
        "reference": "KN-WP-048",
        "pillars": [
            ("Rate Envelope", "Sovereign rate band around oracle mid"),
            ("Matched Position", "Every leg matched to an opposite-side obligation"),
            ("Atomic Settlement Link", "Coupled to atomic settlement primitive"),
            ("UETR Indexing", "Cross-leg UETR traceability"),
            ("Hedge Ledger", "Deterministic hedge position and unwind"),
            ("Sovereign Posture", "Net open position surfaced to governance"),
        ],
        "flow": ["Quote", "Match", "Hedge", "Settle", "Attest"],
        "integrations": [
            "koreoracle",
            "koreledger",
            "koreexchange",
            "koredex",
            "stablecoin",
            "nostromanagement",
            "corridormanagement",
            "paymentfinality",
        ],
        "metrics": [
            ("Quote latency p99", "≤ 90 ms", "request to quote"),
            ("Match ratio", "≥ 99.8%", "fills with opposite-side coverage"),
            ("Net-open drift", "≤ 0.1%", "vs sovereign position envelope"),
        ],
    },
    "paymentfinality": {
        "name": "PaymentFinality",
        "tagline": "Sovereign payment-finality doctrine with booking classification, posting discipline and parallel sentinel review",
        "classification": "Core Platform · Finality",
        "reference": "KN-WP-049",
        "pillars": [
            ("Booking Classification", "Every posting typed against sovereign classes"),
            ("Parallel Finality Processing", "Concurrent booking + attestation"),
            ("Posting Sentinel", "Dual-review on posting before crystallisation"),
            ("Settlement Sentinel", "Dual-review on settlement before finality"),
            ("Reconciliation Engine", "Layer-by-layer finality reconciliation"),
            ("UETR Search", "Any finality state lookup by UETR"),
        ],
        "flow": ["Accept", "Classify", "Post", "Reconcile", "Crystallise"],
        "integrations": [
            "koreledger",
            "korereconcile",
            "railsync",
            "sentinel",
            "koreorchestrator",
            "koreaudit",
            "sovereignescrow",
            "settlementclearing",
        ],
        "metrics": [
            ("Crystallisation latency p99", "≤ 800 ms", "accept-to-crystallise"),
            ("Sentinel concurrence", "100%", "dual-review on every posting"),
            ("Finality reversal", "0", "crystallised payments never reversed"),
        ],
    },
}


ORDER_B3: list[str] = [
    "onofframp",
    "sovereignescrow",
    "rtgsconnector",
    "settlementclearing",
    "koreoracle",
    "moneysupply",
    "fx",
    "paymentfinality",
]


# ---------------------------------------------------------------------------
# content/doctrine.py DOCTRINE entries (3-4 paragraph mandate prose)
# ---------------------------------------------------------------------------

DOCTRINE_B3: dict[str, str] = {
    "onofframp": """\
OnOffRamp is the sovereign boundary between fiat and digital
value inside the Kore Nation. It is the single module authorised
to initiate a posting that either issues a digital-asset
obligation against an incoming fiat leg or redeems a digital-asset
obligation against an outgoing fiat leg. No other module in the
platform may cross that boundary in either direction — every ramp
leg carries a deterministic UETR that indexes both the fiat
movement and the digital movement, and every leg is evidenced,
screened, quota-gated and KoreChain-anchored before value is
released to the counterparty.

Ramp operations are scoped by sovereign corridor. A ramp request
is admitted only when the counterparty carries a KoreID-bound
identity, the source-of-funds envelope is satisfied, the Sentinel
AML/sanctions screen returns clear, the corridor's daily and
monthly quota envelopes are intact, and the FX leg (when one is
required) has been priced inside the sovereign rate envelope
published by KoreOracle. A ramp that fails any of those gates
does not proceed silently — it is held, escalated and, where
appropriate, disclosed to RegulatoryGateway for regulator review.

OnOffRamp is paired with KoreID (identity + KYC), KoreVault (key
custody for source-of-funds proofs), Sentinel (screening and
escalation), RailSync (fiat-leg visibility), KoreLedger (posting),
Stablecoin (digital-leg issuance/redemption), FX (rate quotation)
and CorridorManagement (quota envelopes). It operates under the
Kore Society Sovereign DAO Cooperative's ramp-operations mandate,
with the Sovereign Operator accountable for screening integrity,
finality discipline and regulator disclosure.
""",
    "sovereignescrow": """\
SovereignEscrow is the sovereign-grade escrow primitive of the
Kore Nation. It is distinct from the lighter Escrow module — where
Escrow provides short-horizon, single-beneficiary custody for
routine payment workflows, SovereignEscrow is reserved for
high-value, contingent and multi-party settlements where release
must be gated by a sovereign quorum, where condition evidence
must be reproducible, and where tamper-evidence must survive
independent audit. Every lock, witness attestation, condition
evaluation and release transition is anchored on KoreChain.

A SovereignEscrow lock is a two-party (or n-party) custody
envelope with a structured condition predicate. Conditions are
expressed against signed evidence classes — regulator attestation,
oracle-price envelopes, external confirmation receipts, time
windows, corridor posture — never against opaque flags. When
conditions evaluate true, the release envelope is composed and
signed by a sovereign quorum (typically a subset of the Kore
Society's Treasury and Operations cohorts); when they evaluate
false for the hold window, a quorum-signed unwind returns value
to the originator. A release cannot be issued without a
reproducible evidence envelope.

SovereignEscrow is paired with KoreVault (key custody),
KoreLedger (posting), KoreChain (anchoring), KoreID (quorum-signer
identity), Sentinel (incident escalation), LICK (envelope
sealing) and PaymentFinality (settlement crystallisation). It
operates under the Kore Society Sovereign DAO Cooperative's
treasury mandate, with the Sovereign Operator accountable for
escrow integrity, release discipline and evidence retention.
""",
    "rtgsconnector": """\
RTGSConnector is the Kore Nation's sovereign connector to
central-bank real-time gross-settlement systems. It is the single
channel through which the platform delivers and accepts central-
bank-operated settlement messages across the sovereign corridor
set: SAMOS (South African Reserve Bank), FedWire (U.S. Federal
Reserve), TARGET2 (European Central Bank), CHAPS (Bank of
England), BI-RTGS (Bank Indonesia) and the other RTGS operators
the corridor lattice admits. No module other than RTGSConnector
may originate or terminate an RTGS leg — every submission is
authored against an ISO 20022 pacs.009 / pacs.002 / camt envelope
and timed to the central bank's cut-off clock.

Gross settlement means each leg is final on its own terms: there
is no netting, no deferred settlement, no intraday offsetting.
That discipline is reflected in the module's architecture — a
liquidity envelope is checked per corridor before submission, the
submission is scheduled against the central bank's window, the
confirmation is captured when returned, the leg is reconciled
against the posting on KoreLedger, and the corridor posture is
updated for OmniView and RegulatoryGateway. An RTGS leg that is
accepted by the central bank but cannot be reconciled on the
platform is treated as a sovereign incident and is escalated
through Sentinel.

RTGSConnector is paired with KoreISO20022 (payload composition),
KoreLedger (posting), RailSync (UV plane visibility),
CorridorManagement (posture), NostroManagement (counterparty
accounts), Sentinel (incident escalation), OmniView (operator
view) and RegulatoryGateway (central-bank disclosure). It
operates under the Kore Society Sovereign DAO Cooperative's
payments mandate, with the Sovereign Operator accountable for
cut-off adherence, liquidity envelope discipline and reconciled
finality.
""",
    "settlementclearing": """\
SettlementClearing is the sovereign clearing-house pipeline of
the Kore Nation. It governs bilateral and multilateral netting,
participant exposure windows, crystallised finality points at
window close and the defaulter-pays discipline that underwrites
every net settlement. The module is authoritative for every
clearing cycle run on the platform — a cycle that is not
admitted, accumulated, netted and finalised through
SettlementClearing does not exist as far as the Kore Nation is
concerned.

A clearing cycle begins when a participant is admitted into a
netting set, either bilaterally or multilaterally scoped. The
module accumulates participant obligations against the netting
set, maintains a running exposure envelope per participant, and
fires escalation when the envelope approaches the margin ceiling.
At window close the netting equation is computed, the gross-to-net
compression is attested and the net settlement legs are dispatched
to the appropriate rail — through RTGSConnector for central-bank
settlement, through SovereignEscrow for contingent settlement,
through KoreLedger for on-platform settlement. Defaulter-pays is
enforced at each window close: a participant whose net obligation
cannot be funded is closed out against its pre-funded margin, and
the residual — if any — is socialised through the clearing fund
according to the cycle's defaulter-pays table.

SettlementClearing is paired with KoreLedger (posting),
KoreReconcile (break-resolution on cycle close), KoreOrchestrator
(cycle choreography), KoreExchange (instrument-level netting
feed), CorridorManagement (corridor-scoped cycles), Sentinel
(exposure-breach escalation), RegulatoryGateway (window-close
disclosure) and PaymentFinality (finality crystallisation). It
operates under the Kore Society Sovereign DAO Cooperative's
clearing mandate, with the Sovereign Operator accountable for
cycle integrity, exposure discipline and defaulter-pays coverage.
""",
    "koreoracle": """\
KoreOracle is the sovereign reference-data oracle of the Kore
Nation. It is the single module authorised to publish prices,
foreign-exchange rates, sanctions-list updates, reference-rate
attestations and supply-data attestations that the platform's
finality layers consume. Every tick that appears downstream — on
FX, on KoreExchange, on KoreDex, on Stablecoin, on MoneySupply —
derives from a KoreOracle publication; no module may consume a
price or rate that did not cross the oracle's publication
envelope.

KoreOracle is built to survive individual upstream compromise.
Every feed aggregates at least five independent upstream providers;
the aggregation applies a median-of-medians reduction that is
robust to outlier manipulation; a tick whose source spread
exceeds the deviation envelope published for that feed is
rejected and the incident escalated through Sentinel; a tick that
survives aggregation is sealed by a BLS-threshold quorum of
sovereign oracle validators before it is published. Consumers
subscribe through entitled lenses: an FX consumer sees rates, a
sanctions consumer sees list updates, a regulator lens sees
publication integrity metadata — each tick anchored on KoreChain.

KoreOracle is paired with KorePulse (signal bus), KoreLedger
(publication record), FX / KoreExchange / KoreDex (quote
consumers), Stablecoin (peg-oracle consumer), Sentinel (incident
escalation) and LICK (envelope sealing). It operates under the
Kore Society Sovereign DAO Cooperative's reference-data mandate,
with the Sovereign Operator accountable for publication
integrity, deviation discipline and consumer entitlement scoping.
""",
    "moneysupply": """\
MoneySupply is the sovereign money-supply measurement and quota
governance module of the Kore Nation. It is authoritative for
the platform's on-ledger M0, M1, M2 and M3 aggregates, for the
velocity surface that derives from those aggregates without
borrowing a GDP denominator, and for the per-corridor issuance
and redemption quota envelopes that bound Stablecoin operations
and ramp activity.

Aggregation is a continuous operation. MoneySupply ingests every
material posting from KoreLedger, classifies the posting against
the sovereign M-class taxonomy (M0: sovereign reserve and
currency-in-issue; M1: sovereign-demand-payable instruments; M2:
sovereign-term instruments ≤ 90 d; M3: sovereign-term instruments
> 90 d), refreshes the aggregate, fires a KorePulse signal, and —
at each disclosure window — composes an attested aggregate pack
that is quorum-sealed, anchored on KoreChain and surfaced through
RegulatoryGateway. Quota envelopes are computed against the live
aggregates: an issuance that would breach the corridor's M1
ceiling, a redemption that would breach the sovereign-reserve
floor, or a ramp that would breach the daily / monthly envelope
is held before it reaches KoreLedger.

MoneySupply is paired with KoreLedger (posting ingest), Stablecoin
(issuance / redemption coupling), KoreTreasury (sovereign-reserve
accounts), NostroManagement (correspondent-held aggregates),
CorridorManagement (quota scope), RegulatoryGateway (disclosure),
OmniView (aggregate dashboards) and KoreOracle (peer-aggregate
benchmarks). It operates under the Kore Society Sovereign DAO
Cooperative's monetary-governance mandate, with the Sovereign
Operator accountable for aggregate integrity, quota discipline
and disclosure timeliness.
""",
    "fx": """\
FX is the sovereign foreign-exchange engine of the Kore Nation.
It is authoritative for every cross-currency exposure the
platform admits — every quote, every match, every hedge leg,
every net open position on the book. Every quote derives from a
KoreOracle mid, is bounded by the sovereign rate envelope
published per corridor, and carries a UETR that follows both the
buy leg and the sell leg through their respective rails to
settlement.

An FX match is matched against an opposite-side obligation before
it is released. That opposite side may be another customer order,
a scheduled corridor flow, a hedge leg booked against a
correspondent, or — when none is available in the book — a
hedge leg opened on a Kore-operated exchange venue (KoreExchange
for sovereign venues, KoreDex for the sovereign DEX). The match
is posted to the hedge ledger; the hedge ledger surfaces the net
open position to governance continuously and holds any further
match that would breach the net-open envelope. Settlement is
coupled to the atomic-settlement primitive — both legs crystallise
or neither does. A match whose settlement partially fails is
escalated as a sovereign incident, never silently rolled back.

FX is paired with KoreOracle (mid rate), KoreLedger (posting),
KoreExchange / KoreDex (hedge venues), Stablecoin (settlement
tokens), NostroManagement (correspondent-side coverage),
CorridorManagement (corridor scope), PaymentFinality
(crystallisation) and Sentinel (incident escalation). It operates
under the Kore Society Sovereign DAO Cooperative's FX mandate,
with the Sovereign Operator accountable for rate-envelope
discipline, net-open governance and atomic-settlement integrity.
""",
    "paymentfinality": """\
PaymentFinality is the sovereign finality doctrine of the Kore
Nation. It is the module that decides when a payment stops being
a payment-in-flight and starts being a crystallised obligation
on the sovereign ledger. Every finality state transition on the
platform — accept, classify, post, reconcile, crystallise —
passes through PaymentFinality's discipline; no other module
may declare a payment final on its own terms.

Finality is a booking-classified, dual-reviewed, reconciled
operation. Every payment admitted to the module is first
classified against the sovereign booking taxonomy
(`BookingClassificationService`), then processed in parallel
through the finality pipeline (`ParallelFinalityProcessorService`)
which couples posting, posting-sentinel review, settlement,
settlement-sentinel review and layer-by-layer reconciliation
(`ReconciliationEngineService`). The two sentinels —
`PostingSentinelService` and `SettlementSentinelService` — are
mandatory dual-reviewers: a posting without posting-sentinel
concurrence does not advance, and a settlement without settlement-
sentinel concurrence does not crystallise. UETR search
(`PaymentFinalityUetrSearchService`) is the authoritative cross-
module surface for any party asking where a specific payment
sits in the finality lifecycle.

PaymentFinality is paired with KoreLedger (posting),
KoreReconcile (finality reconciliation), RailSync (UV plane
handover), Sentinel (incident escalation beyond sentinel-review),
KoreOrchestrator (workflow choreography), KoreAudit (finality
evidence retention), SovereignEscrow (contingent-release coupling)
and SettlementClearing (window-close crystallisation). It
operates under the Kore Society Sovereign DAO Cooperative's
finality mandate, with the Sovereign Operator accountable for
classification integrity, sentinel concurrence and
crystallisation discipline.
""",
}


# ---------------------------------------------------------------------------
# content/architecture.py ARCHITECTURE entries (per-module component lists)
# Each tuple: (component_name, one_line_role, 3-4 sentence detail)
# ---------------------------------------------------------------------------

ARCHITECTURE_B3: dict[str, list[tuple[str, str, str]]] = {
    "onofframp": [
        (
            "OnOffRampService",
            "Authoritative ramp orchestrator.",
            "Accepts fiat-in / fiat-out / digital-in / digital-out ramp "
            "requests, holds each leg under a deterministic UETR and "
            "advances the leg through the sovereign gate chain. Lives "
            "in `OnOffRamp.Module/Services/OnOffRampService.cs` and "
            "exposes its grpc surface through `OnOffRampGrpcService`.",
        ),
        (
            "SourceOfFundsGate",
            "Evidence-backed admission gate.",
            "Validates the source-of-funds envelope on every in-leg and "
            "the destination-of-funds envelope on every out-leg against "
            "KoreVault-retained evidence. A leg whose envelope is "
            "incomplete is held, never queued against the rail.",
        ),
        (
            "SanctionsScreen",
            "Sentinel-bound screening surface.",
            "Submits the counterparty identity, originator bank, "
            "beneficiary bank and corridor context to Sentinel's "
            "AML / sanctions screening; screens re-run on any refreshed "
            "sanctions list published by KoreOracle.",
        ),
        (
            "QuotaLimiter",
            "Corridor-scoped ramp-quota envelope.",
            "Maintains per-customer, per-corridor, per-day and "
            "per-month quota ledgers; ramp requests that would breach "
            "a live envelope are held and, where a grace ledger is "
            "defined, placed under a governance-review queue.",
        ),
        (
            "RampQuoter",
            "FX-aware ramp quotation engine.",
            "Composes a ramp quote by combining the KoreOracle mid, "
            "the corridor's sovereign rate envelope, any customer-"
            "tier rebate, and the Stablecoin peg oracle on digital-"
            "asset legs. Quotes carry a fixed validity window.",
        ),
        (
            "RampPoster",
            "KoreLedger posting composer.",
            "Composes the dual-entry posting for the ramp leg against "
            "the sovereign chart-of-accounts, hash-links the leg into "
            "the module's hash chain and submits the posting to "
            "KoreLedger under the UETR index.",
        ),
        (
            "StablecoinCoupler",
            "Digital-asset issuance / redemption link.",
            "On a digital-in ramp, triggers a Stablecoin redemption "
            "burn under the corridor's issuance ledger; on a digital-"
            "out ramp, triggers a Stablecoin mint against the "
            "corresponding fiat lock. Couplings are atomic with the "
            "ramp posting.",
        ),
        (
            "RailHandler",
            "RailSync fiat-leg handover.",
            "Hands the fiat leg to RailSync for UV plane management "
            "through its dependency staircase and receives finality "
            "signals when the rail surfaces settlement; finality "
            "propagates back to the ramp record.",
        ),
        (
            "OnOffRampUetrSearchService",
            "UETR-indexed ramp lookup.",
            "Exposes the authoritative UETR-indexed search surface "
            "implemented in "
            "`OnOffRamp.Module/Services/OnOffRampUetrSearchService.cs`; "
            "is the primary handle for OmniView and RegulatoryGateway "
            "when reviewing a historical ramp.",
        ),
        (
            "EvidenceRegistry",
            "Finality evidence retention.",
            "Retains the per-leg evidence envelope — source-of-funds "
            "pack, screening result, quota usage snapshot, quote, "
            "posting hash, rail-side receipt — for the retention class "
            "mandated by RegulatoryGateway, anchored on KoreChain.",
        ),
    ],
    "sovereignescrow": [
        (
            "SovereignEscrowService",
            "Authoritative escrow orchestrator.",
            "Admits lock requests, composes custody envelopes, holds "
            "value against conditions and drives the release or "
            "unwind flow. Lives in `SovereignEscrow.Module/Services/"
            "SovereignEscrowService.cs`.",
        ),
        (
            "LockComposer",
            "Custody envelope composer.",
            "Composes the lock envelope — participants, value, "
            "condition predicate, hold window, quorum policy — as "
            "canonical JSON, hashes the envelope and persists it "
            "against the originator's custody lattice.",
        ),
        (
            "WitnessRegistry",
            "Signed-witness attestation registry.",
            "Admits and verifies signed witness envelopes from "
            "external attesters — regulators, notaries, oracle "
            "feeds — each attestation bound to a KoreID signature "
            "and anchored on KoreChain on admission.",
        ),
        (
            "ConditionEvaluator",
            "Evidence-backed predicate evaluator.",
            "Evaluates the lock's predicate against the current "
            "evidence envelope — oracle prints, witness attestations, "
            "time windows, corridor posture. Evaluation is "
            "deterministic and reproducible from the evidence chain.",
        ),
        (
            "QuorumReleaseEnvelope",
            "Sovereign-quorum release envelope.",
            "Collects m-of-n signatures from the sovereign signer set "
            "when the condition predicate evaluates true, sealed by "
            "LICK HMAC-SHA256. A release cannot be issued without a "
            "complete quorum envelope.",
        ),
        (
            "UnwindController",
            "Hold-window expiry controller.",
            "On condition-false evaluation at hold-window close, "
            "composes the unwind envelope under quorum signature and "
            "returns value to the originator; the unwind is posted to "
            "KoreLedger as a single atomic reversal.",
        ),
        (
            "AtomicSettlementBinder",
            "Atomic-settlement hook.",
            "Binds release and unwind to the atomic-settlement "
            "primitive so both legs — the escrow value movement and "
            "the counterparty confirmation — crystallise together or "
            "neither does. Partial settlement is not a permissible "
            "state.",
        ),
        (
            "EscrowAuditor",
            "Deterministic replay surface.",
            "Exposes a replay surface that reconstructs the lock's "
            "state machine from the lock envelope plus the signed "
            "evidence chain; the replay output is itself hashable and "
            "anchorable for regulator review.",
        ),
        (
            "ChainAnchorRelay",
            "KoreChain anchor dispatcher.",
            "Anchors every state transition — lock, witness, "
            "release, unwind, reopen — to KoreChain within the "
            "configured anchor window, with BLS-threshold quorum "
            "over the anchor payload.",
        ),
    ],
    "rtgsconnector": [
        (
            "ChannelCatalogue",
            "Sovereign RTGS channel registry.",
            "Authoritative catalogue of central-bank RTGS channels — "
            "SAMOS, FedWire, TARGET2, CHAPS, BI-RTGS and the other "
            "sovereign corridors the platform admits. Each channel "
            "carries schedule, payload dialect, cut-off clock and "
            "authorised signer set.",
        ),
        (
            "LiquidityEnvelope",
            "Per-corridor liquidity governor.",
            "Maintains the position envelope per RTGS corridor and "
            "holds any submission that would breach the envelope "
            "before it reaches the central-bank endpoint. "
            "Envelope state is anchored on KoreChain at each "
            "window close.",
        ),
        (
            "PayloadComposer",
            "ISO 20022 payload composer.",
            "Composes pacs.009 / pacs.002 / camt payloads against the "
            "channel's dialect, deriving fields from the posting on "
            "KoreLedger and the UETR index on RailSync. Composition "
            "is deterministic and re-runnable from the source posting.",
        ),
        (
            "ScheduleDispatcher",
            "Window-bound submission dispatcher.",
            "Submits each payload at the correct point in the "
            "central-bank cut-off clock and holds any submission that "
            "arrives late for the current window until the next "
            "window opens; no post-window submissions are permitted.",
        ),
        (
            "ConfirmationHandler",
            "pacs.002 confirmation ingest.",
            "Ingests pacs.002 status confirmations, reconciles each "
            "confirmation to its UETR on the outbound payload and "
            "updates the finality surface for the corresponding "
            "posting on KoreLedger and RailSync.",
        ),
        (
            "NostroCoupler",
            "NostroManagement account binding.",
            "Binds each RTGS submission to the counterparty nostro "
            "account, updates the account's drift envelope and "
            "surfaces posture changes to NostroManagement and "
            "RegulatoryGateway.",
        ),
        (
            "ReconciliationSweeper",
            "Per-window reconciliation scheduler.",
            "At window close runs a per-corridor reconciliation sweep "
            "against the central bank's statement feed, opens a break "
            "workflow for any unmatched confirmation and escalates "
            "through Sentinel.",
        ),
        (
            "PostureBroadcaster",
            "Corridor posture publisher.",
            "Publishes per-corridor posture — RTGS availability, "
            "submission rate, confirmation latency, break count — to "
            "OmniView and CorridorManagement continuously.",
        ),
    ],
    "settlementclearing": [
        (
            "ClearingCycleAdmitter",
            "Netting-set admission gate.",
            "Admits a participant into the relevant netting set — "
            "bilateral or multilateral — validates its margin posting "
            "and anchors the admission on KoreChain. A cycle without "
            "an admitted participant is never run.",
        ),
        (
            "ObligationAccumulator",
            "Participant-obligation ledger.",
            "Accumulates participant obligations against the netting "
            "set window by window, maintains the running gross and "
            "net positions and fires KorePulse signals on material "
            "position changes.",
        ),
        (
            "ExposureEnvelope",
            "Running exposure governor.",
            "Tracks running exposure per participant against the "
            "participant's margin envelope; fires Sentinel escalation "
            "at the utilisation threshold and hard-stops at the "
            "ceiling until margin is refreshed.",
        ),
        (
            "NettingEngine",
            "Bilateral / multilateral netting solver.",
            "At each window close computes the net obligation matrix, "
            "attests gross-to-net compression and stamps a "
            "reproducible netting hash — the canonical finality "
            "record for the cycle.",
        ),
        (
            "SettlementDispatcher",
            "Rail-aware net-leg dispatcher.",
            "Dispatches each net leg to its settlement rail — "
            "RTGSConnector for central-bank settlement, "
            "SovereignEscrow for contingent settlement, KoreLedger "
            "for on-platform settlement — under the cycle's settlement-"
            "priority policy.",
        ),
        (
            "DefaulterPaysEngine",
            "Default-coverage enforcement.",
            "On participant default at window close closes the "
            "defaulter out against its pre-funded margin and "
            "allocates any residual loss through the clearing-fund "
            "allocation table. Socialisation is audit-anchored.",
        ),
        (
            "KmaUmaIntegrator",
            "Kore Mesh / Unified Mesh Account bridge.",
            "Binds clearing cycles to the Kore Mesh Account and "
            "Unified Mesh Account layers — "
            "`SettlementClearingKmaUmaIntegration` — so cycle-level "
            "finality flows back into the mesh aggregate surface.",
        ),
        (
            "CycleAuditor",
            "Replay and attestation surface.",
            "Publishes per-cycle audit envelopes (admission roster, "
            "obligation tape, netting hash, settlement receipts, "
            "default allocations) sealed by LICK and delivered to "
            "RegulatoryGateway.",
        ),
    ],
    "koreoracle": [
        (
            "IngestionFleet",
            "Upstream provider ingest.",
            "Connects to each upstream provider for each feed — at "
            "least five per feed — normalises per-provider tick "
            "schemas into the sovereign tick schema and fires "
            "KorePulse signals per ingest.",
        ),
        (
            "MedianOfMediansReducer",
            "Outlier-robust aggregator.",
            "Reduces provider-level ticks to a single aggregate tick "
            "by median-of-medians; preserves the per-provider "
            "contribution record for deterministic replay and for "
            "deviation-rejection audit.",
        ),
        (
            "DeviationGate",
            "Source-spread envelope gate.",
            "Rejects any tick whose source spread exceeds the feed's "
            "deviation envelope; fires a Sentinel escalation carrying "
            "the per-provider contributions and the rejected "
            "aggregate.",
        ),
        (
            "QuorumSigner",
            "BLS-threshold publication quorum.",
            "Collects the BLS-threshold signature from the sovereign "
            "oracle validator set; a tick without a complete quorum "
            "signature is never published to a consumer lens.",
        ),
        (
            "LensEntitlementService",
            "Per-consumer subscription surface.",
            "Enforces consumer entitlements per feed (FX mid, "
            "sanctions list, supply attestation, peg oracle, "
            "regulator publication lens); each lens delivers the "
            "subset of tick fields the consumer is authorised to see.",
        ),
        (
            "PublicationAnchor",
            "KoreChain publication anchor.",
            "Anchors every published tick on KoreChain within the "
            "configured anchor window; the anchor hash is the "
            "consumer-facing finality handle.",
        ),
        (
            "OracleDataService",
            "Historical tick archive.",
            "Implemented in `KoreOracle.Module/Services/"
            "OracleDataService.cs`; retains historical ticks under the "
            "reference-data retention class and powers replay / "
            "back-test surfaces for governance.",
        ),
        (
            "FeedHealthMonitor",
            "Upstream liveness surface.",
            "Monitors per-provider liveness and quality (tick rate, "
            "spread, outlier frequency, disconnect count) and demotes "
            "providers below the feed-health floor pending Sentinel "
            "review.",
        ),
    ],
    "moneysupply": [
        (
            "PostingIngestor",
            "KoreLedger posting stream consumer.",
            "Subscribes to KoreLedger's posting stream and filters "
            "to the M-aggregate-relevant postings — sovereign reserve "
            "moves, stablecoin issuance / redemption, term-deposit "
            "open / close.",
        ),
        (
            "MClassTaxonomy",
            "Sovereign M-class classifier.",
            "Classifies each ingested posting against the sovereign "
            "M-class taxonomy — M0 reserve / currency-in-issue, M1 "
            "demand-payable, M2 term ≤ 90 days, M3 term > 90 days — "
            "with the classification record anchored alongside the "
            "aggregate.",
        ),
        (
            "AggregateRoller",
            "Continuous-aggregate state machine.",
            "Rolls each aggregate forward on every relevant posting, "
            "keeps per-corridor and per-currency slices, and surfaces "
            "the aggregate to KorePulse on each roll.",
        ),
        (
            "VelocitySurface",
            "On-ledger velocity surface.",
            "Derives velocity without a GDP denominator, by dividing "
            "aggregate turnover per reporting window by the "
            "aggregate's running mean; velocity is published as a "
            "ratio per M-class per corridor.",
        ),
        (
            "QuotaGovernor",
            "Per-corridor quota envelope.",
            "Holds a request against the live aggregate — Stablecoin "
            "issuance, Stablecoin redemption, OnOffRamp leg — that "
            "would breach the corridor's M1 ceiling, M0 reserve floor "
            "or ramp-volume envelope.",
        ),
        (
            "DisclosureComposer",
            "Regulator disclosure pack composer.",
            "At each disclosure window composes an attested "
            "aggregate pack — canonical hash, LICK seal, KoreChain "
            "anchor — and hands it to RegulatoryGateway for delivery "
            "to the authorised regulator channel.",
        ),
        (
            "AggregateHistorian",
            "Historical aggregate archive.",
            "Retains a time-series of every published aggregate; "
            "supports regulator / governance replay and acts as the "
            "ground truth for independent audit of historical M "
            "aggregates.",
        ),
    ],
    "fx": [
        (
            "FXService",
            "Authoritative FX engine.",
            "Accepts quote and order requests, composes quotes, "
            "routes matches and drives settlement. Lives in "
            "`FX.Module/Services/FXService.cs` with grpc surface via "
            "`FXGrpcService`.",
        ),
        (
            "RateEnvelopeEngine",
            "Sovereign rate-band governor.",
            "Applies the sovereign rate envelope around the KoreOracle "
            "mid per corridor; a quote outside the envelope is "
            "rejected and the attempt logged for governance review.",
        ),
        (
            "MatchingEngine",
            "Opposite-side obligation matcher.",
            "Matches a request against book obligations, scheduled "
            "corridor flows, correspondent coverage and hedge-venue "
            "liquidity — in that priority — before release.",
        ),
        (
            "HedgeLedger",
            "Net-open position ledger.",
            "Records hedge legs, exposes the net open position per "
            "corridor and per currency pair continuously, and holds "
            "any further match that would breach the net-open "
            "envelope.",
        ),
        (
            "AtomicSettlementBinder",
            "Atomic-settlement primitive hook.",
            "Couples buy and sell legs to the atomic-settlement "
            "primitive so both legs crystallise or neither does; a "
            "partial crystallisation is escalated as a sovereign "
            "incident.",
        ),
        (
            "CorrespondentCoverage",
            "NostroManagement coverage binder.",
            "Validates correspondent-side coverage for each out-leg "
            "against NostroManagement, holds any leg without coverage "
            "and flags the gap to Sentinel.",
        ),
        (
            "FxUetrSearchService",
            "UETR-indexed FX lookup.",
            "Implemented in `FX.Module/Services/FXUetrSearchService.cs`; "
            "exposes cross-leg UETR search so an operator can trace a "
            "paired-currency flow end to end.",
        ),
        (
            "PositionAttestor",
            "Governance posture publisher.",
            "Publishes net-open position, realised and unrealised P&L, "
            "envelope utilisation and hedge coverage to governance "
            "dashboards and to RegulatoryGateway's FX lens.",
        ),
    ],
    "paymentfinality": [
        (
            "PaymentFinalityService",
            "Authoritative finality orchestrator.",
            "Admits payments to the finality pipeline, drives the "
            "pipeline state machine and publishes the crystallised-"
            "payment record. Lives in "
            "`PaymentFinality.Module/Services/PaymentFinalityService.cs`.",
        ),
        (
            "BookingClassificationService",
            "Sovereign booking taxonomy classifier.",
            "Classifies each admitted payment against the sovereign "
            "booking taxonomy (`BookingClassificationService.cs`); a "
            "payment whose booking class is ambiguous is held, never "
            "posted on a guess.",
        ),
        (
            "ParallelFinalityProcessorService",
            "Concurrent finality stage driver.",
            "Drives posting, posting-sentinel review, settlement, "
            "settlement-sentinel review and reconciliation "
            "concurrently per payment "
            "(`ParallelFinalityProcessorService.cs`); crystallisation "
            "only on every stage returning clean.",
        ),
        (
            "PostingSentinelService",
            "Posting dual-review surface.",
            "Independent review of every posting before crystallisation "
            "(`PostingSentinelService.cs`); a posting without posting-"
            "sentinel concurrence cannot advance to settlement.",
        ),
        (
            "SettlementSentinelService",
            "Settlement dual-review surface.",
            "Independent review of every settlement before finality "
            "(`SettlementSentinelService.cs`); a settlement without "
            "settlement-sentinel concurrence cannot crystallise.",
        ),
        (
            "ReconciliationEngineService",
            "Layer-by-layer finality reconciliation.",
            "Runs a layered reconciliation on every payment — core, "
            "Kore, chain, mirror, UV — "
            "(`ReconciliationEngineService.cs`); any non-zero drift "
            "opens a break before crystallisation.",
        ),
        (
            "PaymentFinalityUetrSearchService",
            "UETR-indexed finality lookup.",
            "Cross-module authoritative lookup for finality state by "
            "UETR "
            "(`PaymentFinalityUetrSearchService.cs`); primary handle "
            "for OmniView, regulator review and operator audit.",
        ),
        (
            "CrystallisationAnchor",
            "KoreChain crystallisation anchor.",
            "Anchors the crystallised-payment record on KoreChain "
            "within the anchor window; once anchored, the payment is "
            "not subject to reversal under any normal control path.",
        ),
        (
            "FinalityHistorian",
            "Crystallised-payment archive.",
            "Retains the crystallised record, its booking class, its "
            "sentinel concurrences and its reconciliation evidence "
            "under the finality retention class, available to "
            "RegulatoryGateway and to KoreAudit.",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/security.py SECURITY entries
# ---------------------------------------------------------------------------

SECURITY_B3: dict[str, dict] = {
    "onofframp": {
        "threats": [
            (
                "Spoofing",
                "Fabricated counterparty identity on a ramp-in",
                "Every counterparty is bound to a KoreID signer; the source-of-funds envelope is verified against KoreVault-retained proofs before admission.",
            ),
            (
                "Tampering",
                "Altered ramp quote in flight",
                "Quotes carry a canonical hash signed by the RampQuoter; mismatch at acceptance voids the leg.",
            ),
            (
                "Repudiation",
                "Customer denies an executed ramp leg",
                "Every leg carries a UETR, an evidence envelope and a KoreChain anchor; repudiation requires producing an alternative anchored record, which does not exist.",
            ),
            (
                "Information Disclosure",
                "Leak of source-of-funds evidence",
                "Evidence is sealed by LICK HMAC-SHA256 and scoped to the ramp's retention class; access is lens-controlled and logged.",
            ),
            (
                "Denial of Service",
                "Flood of ramp-quote requests",
                "Quote engine is scaled by KEDA on request depth; quota limiter holds requests over per-customer per-minute ceiling.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to ramp outside a registered corridor",
                "Ramp corridor set is quorum-provisioned through CorridorManagement; out-of-corridor requests fail pre-flight.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on ramp evidence packs",
            "KoreID-bound originator and beneficiary signatures on every leg",
            "SHA-256 canonical hash on the ramp leg anchored on KoreChain",
            "TLS 1.3 with mutual authentication between OnOffRamp and every external ramp provider",
        ],
        "regulatory": [
            (
                "FATF R.10, R.16",
                "Customer due diligence and wire-transfer transparency",
            ),
            ("POPIA / GDPR Art. 5", "Lawfulness, fairness, minimisation of processing"),
            ("CPMI-IOSCO PFMI Principle 10", "Physical and settlement integrity"),
            ("SARB Directive NPS 1 / 2", "Domestic and cross-border payment integrity"),
            ("ISO 27001 A.9 / A.13", "Access control and communications security"),
        ],
    },
    "sovereignescrow": {
        "threats": [
            (
                "Tampering",
                "Alteration of lock envelope after admission",
                "Lock envelope is hashed and anchored on KoreChain at admission; any alteration produces a different hash and fails replay.",
            ),
            (
                "Spoofing",
                "Forged witness attestation",
                "Witness attestations are KoreID-bound with channel-scoped keying; unbound attestations fail the WitnessRegistry admission check.",
            ),
            (
                "Information Disclosure",
                "Leak of condition predicate to counterparty",
                "Predicate material is sealed per participant lens; cross-lens reads are denied by KoreVault scope.",
            ),
            (
                "Repudiation",
                "Counterparty denies a quorum-signed release",
                "Release envelope is m-of-n signed, LICK-sealed and KoreChain-anchored; repudiation requires breaking BLS threshold, which the quorum policy prevents.",
            ),
            (
                "Elevation of Privilege",
                "Attempted release without quorum",
                "QuorumReleaseEnvelope fails closed on any incomplete signer set; the underlying settlement primitive refuses a partial-quorum release.",
            ),
            (
                "Denial of Service",
                "Spam of witness attestations",
                "WitnessRegistry enforces per-witness rate limits and per-lock attestation caps; excess traffic is shed before signature verification.",
            ),
        ],
        "crypto": [
            "BLS threshold signatures on sovereign quorum release envelopes",
            "HMAC-SHA256 LICK envelopes on lock, release and unwind packs",
            "SHA-256 canonical hash on every state transition anchored on KoreChain",
            "Vault-backed key custody for participant signing material (KoreVault)",
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 8", "Settlement finality"),
            (
                "UNCITRAL Model Law on Secured Transactions",
                "Custody of intangible assets",
            ),
            ("SOC 2 Type II", "Custody controls and evidence retention"),
            ("ISO 27001 A.10 / A.18", "Cryptography and compliance"),
            (
                "POPIA / GDPR Art. 6(1)(c)",
                "Processing for compliance with legal obligations",
            ),
        ],
    },
    "rtgsconnector": {
        "threats": [
            (
                "Spoofing",
                "Forged pacs.002 confirmation",
                "Confirmations are validated against the central bank's quorum-provisioned keying material on the ChannelCatalogue before ingestion.",
            ),
            (
                "Tampering",
                "Altered pacs.009 in flight",
                "Payloads are signed under mutual-TLS to the central-bank endpoint; the signed payload hash is reproducible from KoreLedger.",
            ),
            (
                "Information Disclosure",
                "Leak of liquidity envelope state",
                "Envelope state is sealed at rest and visible only through the CorridorManagement lens entitled for treasury review.",
            ),
            (
                "Repudiation",
                "Central bank denies receipt",
                "Every submission carries a timestamped envelope hash anchored on KoreChain; confirmation envelopes are retained alongside and independently verifiable.",
            ),
            (
                "Elevation of Privilege",
                "Submission outside cut-off window",
                "ScheduleDispatcher refuses any submission outside the channel's active window; late submissions roll to the next window.",
            ),
            (
                "Denial of Service",
                "Saturation of pacs.002 confirmation handler",
                "ConfirmationHandler is KEDA-scaled on ingest depth; overflow is persisted and replayed post-surge without confirmation loss.",
            ),
        ],
        "crypto": [
            "Mutual-TLS 1.3 with central-bank-issued certificates on every RTGS endpoint",
            "SHA-256 canonical hash on every pacs.009 submission anchored on KoreChain",
            "BLS threshold signatures on ChannelCatalogue channel-provisioning envelopes",
            "HMAC-SHA256 LICK seals on corridor posture broadcasts",
        ],
        "regulatory": [
            (
                "CPMI-IOSCO PFMI Principle 8 / 9",
                "Settlement finality and money settlements",
            ),
            ("SWIFT ISO 20022 pacs / camt", "Payload integrity requirements"),
            (
                "SARB SAMOS / Federal Reserve FedWire / ECB TARGET2 operational guidelines",
                "Per-corridor operational compliance",
            ),
            ("SOC 2 Type II", "Channel-integrity and confidentiality"),
            ("ISO 27001 A.13", "Communications security"),
        ],
    },
    "settlementclearing": {
        "threats": [
            (
                "Tampering",
                "Altered netting tape",
                "Obligation tape is hashed incrementally; any alteration breaks the hash chain and fails attestation at cycle close.",
            ),
            (
                "Repudiation",
                "Participant denies an attested net leg",
                "Net legs carry the cycle's netting hash and are KoreChain-anchored at window close; participant attestation is bound to a KoreID-signed receipt.",
            ),
            (
                "Spoofing",
                "Fabricated participant admission",
                "Admissions require a quorum-signed admission envelope; unbound admissions fail ClearingCycleAdmitter checks before any obligation is accumulated.",
            ),
            (
                "Information Disclosure",
                "Leak of intra-cycle exposure state",
                "Exposure state is lens-scoped to the participant and to sovereign oversight; cross-participant reads are denied.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised override of defaulter-pays table",
                "DefaulterPaysEngine consumes a LICK-sealed allocation table; overrides are refused unless countersigned by a sovereign quorum.",
            ),
            (
                "Denial of Service",
                "Overload of cycle close at window",
                "Cycle close is bulkheaded per netting set; overloaded sets escalate through Sentinel and hold-close until the set drains.",
            ),
        ],
        "crypto": [
            "BLS threshold signatures on clearing-cycle admission and allocation envelopes",
            "SHA-256 canonical hash on every cycle's netting tape and netting hash",
            "HMAC-SHA256 LICK seals on settlement dispatch envelopes",
            "TLS 1.3 mutual authentication across every participant-facing surface",
        ],
        "regulatory": [
            (
                "CPMI-IOSCO PFMI Principle 4 / 5 / 6 / 7",
                "Credit, collateral, margin and liquidity risk",
            ),
            (
                "CPMI-IOSCO PFMI Principle 13",
                "Participant-default rules and procedures",
            ),
            ("Basel III LCR / NSFR", "Liquidity coverage and stable funding"),
            ("SOC 2 Type II", "Clearing-cycle integrity"),
            ("ISO 27001 A.12 / A.14", "Operations and secure development"),
        ],
    },
    "koreoracle": {
        "threats": [
            (
                "Spoofing",
                "Upstream provider impersonation",
                "Every provider connection is bound to a provisioned certificate; impersonation fails ingest at the transport layer.",
            ),
            (
                "Tampering",
                "Coordinated outlier injection from multiple upstreams",
                "Median-of-medians reduction plus the deviation gate reject coordinated outliers; affected feed is escalated through Sentinel.",
            ),
            (
                "Information Disclosure",
                "Unentitled consumer receives a paid feed",
                "LensEntitlementService rejects any tick delivery to an un-entitled consumer; entitlements are quorum-signed on provisioning.",
            ),
            (
                "Repudiation",
                "Consumer denies consuming a tick",
                "Tick delivery is logged with the consumer's KoreID attestation and the tick's anchor hash; repudiation requires forging both.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to publish without full quorum",
                "QuorumSigner fails closed on any incomplete BLS-threshold set; partial-quorum ticks do not leave the publisher.",
            ),
            (
                "Denial of Service",
                "Upstream flood on a single feed",
                "FeedHealthMonitor demotes flooding providers below the health floor and reduces feed weight; aggregate stays alive on the remaining healthy subset.",
            ),
        ],
        "crypto": [
            "BLS threshold signatures on every published tick",
            "SHA-256 canonical hash on the tick record anchored on KoreChain",
            "TLS 1.3 mutual authentication on every upstream provider connection",
            "HMAC-SHA256 LICK seals on channel provisioning envelopes",
        ],
        "regulatory": [
            (
                "IOSCO Principles for Financial Benchmarks",
                "Governance, quality and accountability",
            ),
            (
                "EU Benchmark Regulation (BMR)",
                "Critical and non-critical benchmark rules",
            ),
            ("CPMI-IOSCO PFMI Principle 17", "Operational risk"),
            ("SOC 2 Type II", "Data-integrity and availability"),
            ("ISO 27001 A.14", "System acquisition, development and maintenance"),
        ],
    },
    "moneysupply": {
        "threats": [
            (
                "Tampering",
                "Altered M-aggregate publication",
                "Publications are hashed, LICK-sealed and anchored on KoreChain; mismatch at regulator receipt is immediately verifiable.",
            ),
            (
                "Repudiation",
                "Governance denies an earlier disclosed aggregate",
                "Disclosure envelopes are quorum-signed and retained under the disclosure retention class; the chain-anchored hash is the single source of truth.",
            ),
            (
                "Information Disclosure",
                "Leak of intra-window aggregates",
                "Intra-window aggregates are lens-scoped to sovereign governance; regulator and public consumers see only window-close disclosures.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised override of quota envelope",
                "QuotaGovernor consumes quorum-signed envelopes; overrides refused unless countersigned by a sovereign quorum and audit-anchored.",
            ),
            (
                "Spoofing",
                "Forged regulator consumer of a disclosure pack",
                "Delivery is via RegulatoryGateway's provisioned channel; un-provisioned destinations fail pre-flight.",
            ),
            (
                "Denial of Service",
                "Posting-stream flood on ingest",
                "PostingIngestor is backpressured from KoreLedger; excess load shifts onto durable stream storage without aggregate loss.",
            ),
        ],
        "crypto": [
            "BLS threshold signatures on disclosure envelopes",
            "SHA-256 canonical hash on every published aggregate anchored on KoreChain",
            "HMAC-SHA256 LICK seals on quota-envelope updates",
            "TLS 1.3 mutual authentication on the RegulatoryGateway delivery channel",
        ],
        "regulatory": [
            (
                "IMF SRF / SDDS Plus",
                "Special data dissemination standard for monetary aggregates",
            ),
            (
                "BIS Monetary and Financial Statistics",
                "Aggregate definitions and compilation",
            ),
            (
                "CPMI-IOSCO PFMI Principle 23",
                "Disclosure of rules, key procedures and market data",
            ),
            ("SOC 2 Type II", "Reporting-channel integrity"),
            ("ISO 27001 A.18", "Compliance with legal and contractual requirements"),
        ],
    },
    "fx": {
        "threats": [
            (
                "Tampering",
                "Altered quote in flight",
                "Quotes carry a canonical hash bound to the KoreOracle mid, the corridor envelope and the customer tier; mismatch at acceptance voids the quote.",
            ),
            (
                "Spoofing",
                "Fabricated counterparty match",
                "Matches are bound to KoreID-signed book obligations or hedge-venue fills; unsigned matches are refused by MatchingEngine.",
            ),
            (
                "Information Disclosure",
                "Leak of net-open position to market participant",
                "Net-open state is lens-scoped to treasury / governance; market-participant lenses show only executed prints.",
            ),
            (
                "Repudiation",
                "Counterparty denies a filled leg",
                "Every fill carries the pair-wise UETR, the canonical fill hash and the atomic-settlement anchor; reversal requires breaking the anchored record.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to quote outside rate envelope",
                "RateEnvelopeEngine refuses any quote outside the sovereign band; attempts are logged for governance review.",
            ),
            (
                "Denial of Service",
                "Order-book flood from a single counterparty",
                "MatchingEngine enforces per-counterparty admission limits; sustained flood escalates through Sentinel.",
            ),
        ],
        "crypto": [
            "KoreID signatures on every order and fill record",
            "SHA-256 canonical hash on every fill anchored on KoreChain",
            "HMAC-SHA256 LICK seals on corridor rate-envelope publications",
            "TLS 1.3 mutual authentication on every hedge-venue connection",
        ],
        "regulatory": [
            (
                "FX Global Code",
                "Principles of good practice in the wholesale FX market",
            ),
            (
                "CPMI-IOSCO PFMI Principle 8 / 9",
                "Settlement finality and money settlements",
            ),
            ("MiFID II / MiFIR", "Transaction reporting and best execution"),
            ("SOC 2 Type II", "Trading-surface integrity"),
            ("ISO 27001 A.12 / A.13", "Operations and communications"),
        ],
    },
    "paymentfinality": {
        "threats": [
            (
                "Tampering",
                "Altered booking class after classification",
                "Booking classes are immutable once classified; reclassification requires a quorum-signed re-admission envelope and opens a new finality record.",
            ),
            (
                "Repudiation",
                "Counterparty denies a crystallised payment",
                "Crystallised record carries booking class, both sentinel concurrences, reconciliation evidence and the KoreChain anchor; repudiation is mechanically impossible under the anchored record.",
            ),
            (
                "Spoofing",
                "Sentinel-concurrence forgery",
                "PostingSentinelService and SettlementSentinelService run under quorum-signed sentinel keys; unbound concurrences fail the review check.",
            ),
            (
                "Information Disclosure",
                "Leak of intermediate finality state",
                "Intermediate state is lens-scoped to payment parties and sovereign oversight; public consumers see only the crystallised record.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to crystallise without dual-review",
                "ParallelFinalityProcessorService hard-fails if either sentinel concurrence is absent or negative; no crystallisation without both.",
            ),
            (
                "Denial of Service",
                "Finality-pipeline saturation",
                "Pipeline is bulkheaded per booking class; saturation in one class does not block others. Saturated class escalates through Sentinel.",
            ),
        ],
        "crypto": [
            "BLS threshold signatures on sentinel-review envelopes",
            "SHA-256 canonical hash on every crystallised payment anchored on KoreChain",
            "HMAC-SHA256 LICK seals on booking-classification decisions",
            "TLS 1.3 mutual authentication on every sentinel service endpoint",
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 8", "Settlement finality"),
            ("SWIFT CSP + GPI", "End-to-end payment transparency and security"),
            ("BCBS 239", "Risk-data aggregation and reporting"),
            ("SOC 2 Type II", "Finality-pipeline integrity"),
            ("ISO 27001 A.12 / A.14", "Operations and secure development"),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/operations.py OPERATIONS entries
# ---------------------------------------------------------------------------

OPERATIONS_B3: dict[str, dict] = {
    "onofframp": {
        "slo": [
            ("Ramp finality p95", "≤ 90 s", "customer submit → value available"),
            ("Source-of-funds hit-rate", "100%", "every leg gated"),
            ("Reversal rate", "≤ 0.02%", "post-finality reversals"),
            ("Screening latency p95", "≤ 2 s", "sanctions round-trip"),
            ("Quota-breach hold-rate", "100%", "envelope-breach requests held"),
        ],
        "runbooks": [
            (
                "Sanctions hit",
                "Sentinel screen returns a match; ramp leg is held; compliance review opens; regulator disclosure composed through RegulatoryGateway if match is confirmed; leg resumed or cancelled by compliance decision.",
            ),
            (
                "Quote stale",
                "Quote window lapses before acceptance; leg re-quotes against the refreshed KoreOracle tick; any rate movement outside the customer's tolerance voids the leg.",
            ),
            (
                "Rail-side rejection",
                "Fiat leg is rejected by the rail; ramp record held; counterparty notified; RailSync reversal path engaged; digital-leg Stablecoin mint not issued.",
            ),
            (
                "Quota near ceiling",
                "Corridor daily / monthly envelope hits 90% utilisation; KorePulse alert fires; governance review opens to decide between envelope hold, lift or corridor split.",
            ),
        ],
        "observability": [
            "KorePulse signals: `ramp.leg.admitted`, `ramp.leg.screened`, `ramp.leg.quoted`, `ramp.leg.posted`, `ramp.leg.final`, `ramp.leg.reversed`.",
            "Metrics: `finality_latency_ms`, `screen_latency_ms`, `quote_refresh_count`, `quota_utilisation_pct`, `reversal_rate`.",
            "Traces: intake → screen → quote → post → stablecoin-couple → rail-handover → final.",
            "Dashboards: Ramp Funnel, Corridor Quota Utilisation, Screening Health, Finality Latency.",
            "Per-leg UETR in structured logs across intake, screen, post, rail, final.",
        ],
        "evidence": [
            ("Per-leg source-of-funds pack", "KoreVault-retained proof envelope"),
            ("Per-leg screening result", "Sentinel screening envelope"),
            ("Per-leg quote hash", "Canonical quote record"),
            ("Per-leg posting hash", "KoreChain anchor"),
        ],
    },
    "sovereignescrow": {
        "slo": [
            ("Release latency p99", "≤ 12 s", "quorum-seal to settlement"),
            ("Quorum success", "≥ 99.97%", "first-pass quorum collection"),
            ("Escrow drift", "0", "no silent value change in lock"),
            ("Unwind latency p95", "≤ 30 s", "hold-window close to return"),
            ("Replay determinism", "100%", "lock replay produces identical state"),
        ],
        "runbooks": [
            (
                "Quorum incomplete",
                "One or more quorum signers fail to submit; signer refresh paged; QuorumReleaseEnvelope holds open until threshold is met or the hold window expires.",
            ),
            (
                "Condition-evidence gap",
                "Oracle feed or witness attestation missing at evaluation; ConditionEvaluator returns `EVIDENCE_GAP`; evaluation re-runs on the next refresh; hold-window extends if policy permits.",
            ),
            (
                "Atomic-settlement partial",
                "One leg of an atomic release / unwind partially settles; sovereign incident opens; state rewound to the pre-release anchor; release recomposed after remediation.",
            ),
            (
                "Participant withdrawal",
                "Participant requests mid-lock withdrawal; quorum-signed unwind issued on condition-mutual; value returned; lock retired.",
            ),
        ],
        "observability": [
            "KorePulse signals: `escrow.locked`, `escrow.witness.admitted`, `escrow.condition.true`, `escrow.condition.false`, `escrow.released`, `escrow.unwound`.",
            "Metrics: `release_latency_ms`, `quorum_completion_rate`, `witness_attestation_count`, `hold_window_utilisation`.",
            "Traces: lock → witness → evaluate → seal → release (or unwind) → anchor.",
            "Dashboards: Escrow Lifecycle, Quorum Health, Condition Health, Anchor Backlog.",
            "Per-lock hash and participant KoreIDs in structured logs.",
        ],
        "evidence": [
            ("Per-lock envelope hash", "Immutable lock record"),
            ("Per-witness attestation", "KoreID-bound external evidence"),
            ("Per-release quorum envelope", "m-of-n sovereign-quorum seal"),
            ("Per-transition KoreChain anchor", "Anchored lifecycle chain"),
        ],
    },
    "rtgsconnector": {
        "slo": [
            ("Submit latency p99", "≤ 400 ms", "payload-ready to rail accept"),
            ("RTGS accept rate", "≥ 99.95%", "first-attempt central-bank accept"),
            ("Cut-off adherence", "100%", "no post-window submissions"),
            (
                "Reconciliation break rate",
                "≤ 0.05%",
                "of submissions unmatched at window close",
            ),
            ("Confirmation latency p95", "≤ 15 s", "submit to pacs.002"),
        ],
        "runbooks": [
            (
                "Central-bank endpoint degraded",
                "Mutual-TLS or response latency degraded; LiquidityEnvelope throttles submission rate; Sentinel alert opens; operator pages central-bank liaison.",
            ),
            (
                "Cut-off miss",
                "Submission ready after window close; ScheduleDispatcher rolls submission to the next window; originator notified; corridor posture updated.",
            ),
            (
                "pacs.002 missing",
                "No confirmation after the channel's confirmation SLA; ConfirmationHandler escalates; reconciliation engine requests central-bank statement feed.",
            ),
            (
                "Liquidity breach",
                "Submission would breach corridor liquidity envelope; held pending liquidity refresh from KoreTreasury; operator escalation after hold grace window.",
            ),
        ],
        "observability": [
            "KorePulse signals: `rtgs.prepared`, `rtgs.submitted`, `rtgs.confirmed`, `rtgs.rejected`, `rtgs.reconciled`, `rtgs.liquidity.breach`.",
            "Metrics: `submit_latency_ms`, `confirm_latency_s`, `liquidity_utilisation_pct`, `break_count_per_window`, `cutoff_adherence_pct`.",
            "Traces: prepare → submit → confirm → reconcile → anchor.",
            "Dashboards: RTGS Corridor Health, Liquidity Utilisation, Cut-off Adherence, Reconciliation Break Backlog.",
            "Per-submission UETR + corridor + window-id in structured logs.",
        ],
        "evidence": [
            ("Per-submission payload hash", "Canonical pacs.009 record"),
            (
                "Per-confirmation envelope",
                "pacs.002 ingested with central-bank signature",
            ),
            ("Per-window reconciliation pack", "Break-closure attestation"),
            ("Per-channel provisioning envelope", "Sovereign-quorum channel anchor"),
        ],
    },
    "settlementclearing": {
        "slo": [
            ("Window close latency p99", "≤ 2 s", "window-cut to finality"),
            ("Net-zero accuracy", "100%", "netting equation balances"),
            ("Default coverage", "≥ 110%", "pre-funded margin vs peak exposure"),
            ("Cycle replay determinism", "100%", "same tape → same hash"),
            ("Exposure-breach hold-rate", "100%", "breaching obligations held"),
        ],
        "runbooks": [
            (
                "Exposure near ceiling",
                "Participant utilisation crosses escalation threshold; ExposureEnvelope emits KorePulse alert; margin top-up request dispatched; obligation queue throttled pending top-up.",
            ),
            (
                "Participant default at window close",
                "Participant cannot fund net obligation; DefaulterPaysEngine closes out against pre-funded margin; residual — if any — socialised per the allocation table; regulator disclosure composed.",
            ),
            (
                "Netting hash mismatch",
                "NettingEngine hash mismatches tape replay; cycle close held; tape integrity review opens; resolved or cycle voided under sovereign approval.",
            ),
            (
                "Settlement dispatch failure",
                "A net leg fails dispatch to its rail; SettlementDispatcher routes to fallback rail per policy; incident tracked to resolution; cycle finality held until every leg is dispatched.",
            ),
        ],
        "observability": [
            "KorePulse signals: `clearing.admitted`, `clearing.obligation`, `clearing.exposure.alert`, `clearing.window.closing`, `clearing.netted`, `clearing.settled`, `clearing.default`.",
            "Metrics: `netting_latency_ms`, `gross_to_net_ratio`, `exposure_utilisation_pct`, `default_coverage_pct`, `break_count_per_cycle`.",
            "Traces: admit → accumulate → net → settle → attest → anchor.",
            "Dashboards: Clearing Cycle Health, Exposure Heatmap, Default Coverage, Settlement Dispatch Health.",
            "Per-cycle id + netting hash + participant id in structured logs.",
        ],
        "evidence": [
            ("Per-cycle obligation tape", "Hash-chained obligation record"),
            ("Per-cycle netting hash", "Gross-to-net attestation"),
            ("Per-participant margin posting", "Pre-funded default cover"),
            ("Per-cycle KoreChain anchor", "Anchored cycle envelope"),
        ],
    },
    "koreoracle": {
        "slo": [
            ("Tick latency p99", "≤ 250 ms", "upstream print to consumer tick"),
            ("Deviation-rejection rate", "≤ 0.5%", "of ticks rejected for spread"),
            ("Publication integrity", "100%", "every tick quorum-signed"),
            (
                "Provider availability floor",
                "≥ 95%",
                "per feed across the healthy subset",
            ),
            ("Replay determinism", "100%", "same providers → same aggregate"),
        ],
        "runbooks": [
            (
                "Provider demotion",
                "FeedHealthMonitor demotes a provider below the floor; feed continues on the remaining healthy subset; provider re-admission requires signed remediation envelope.",
            ),
            (
                "Deviation flood",
                "Deviation-rejection rate crosses the escalation threshold for a feed; Sentinel alert opens; feed held for review; governance decides between narrowing the envelope, adding providers or suspending the feed.",
            ),
            (
                "Quorum shortfall",
                "Fewer than threshold validators present at publication; tick held; validator-set refresh paged; publication resumes once quorum restored.",
            ),
            (
                "Anchor backlog",
                "PublicationAnchor falls behind the anchor window; anchor-dispatch fleet scaled; backlog drained; window SLA restored.",
            ),
        ],
        "observability": [
            "KorePulse signals: `oracle.tick.ingested`, `oracle.tick.aggregated`, `oracle.tick.rejected`, `oracle.tick.published`, `oracle.tick.anchored`.",
            "Metrics: `tick_latency_ms`, `deviation_rejection_rate`, `quorum_completion_rate`, `anchor_backlog_count`, `provider_health_score`.",
            "Traces: ingest → aggregate → deviation-check → quorum-sign → publish → anchor.",
            "Dashboards: Feed Health, Tick Latency, Deviation Rejection, Anchor Backlog, Validator Quorum.",
            "Per-tick feed + aggregator + quorum-height in structured logs.",
        ],
        "evidence": [
            ("Per-tick provider contribution record", "Deterministic replay input"),
            ("Per-tick aggregate hash", "Canonical aggregate record"),
            ("Per-tick quorum signature", "BLS-threshold validator seal"),
            ("Per-tick KoreChain anchor", "Anchored publication receipt"),
        ],
    },
    "moneysupply": {
        "slo": [
            ("Aggregate freshness", "≤ 60 s", "ledger print → aggregate surface"),
            ("Quota-gate hit-rate", "100%", "no un-gated issuance / redemption"),
            ("Disclosure integrity", "100%", "every aggregate quorum-signed"),
            ("Classification accuracy", "≥ 99.95%", "automatic vs sovereign-verified"),
            ("Publication SLA adherence", "100%", "within disclosure-window"),
        ],
        "runbooks": [
            (
                "Ambiguous booking class",
                "A posting's M-class is ambiguous; MClassTaxonomy raises; governance review opens; aggregate refresh holds for the posting until classification is confirmed.",
            ),
            (
                "Quota near ceiling",
                "Corridor M1 ceiling, M0 floor or ramp envelope at 90% utilisation; KorePulse alert; governance review opens for the corridor.",
            ),
            (
                "Disclosure-pack composer fail",
                "DisclosureComposer fails; window close held; signing-quorum refresh paged; disclosure re-dispatched through RegulatoryGateway.",
            ),
            (
                "Upstream stream backpressure",
                "KoreLedger posting stream backpressures; PostingIngestor shifts to durable buffer; aggregate re-catches up without data loss.",
            ),
        ],
        "observability": [
            "KorePulse signals: `ms.ingested`, `ms.classified`, `ms.aggregate.rolled`, `ms.quota.hit`, `ms.disclosure.composed`, `ms.disclosure.delivered`.",
            "Metrics: `aggregate_freshness_s`, `quota_utilisation_pct`, `classification_accuracy_pct`, `disclosure_latency_s`.",
            "Traces: ingest → classify → roll → publish → anchor → disclose.",
            "Dashboards: M-Aggregate Health, Corridor Quota Utilisation, Disclosure SLA.",
            "Per-posting M-class + aggregate-id in structured logs.",
        ],
        "evidence": [
            ("Per-posting classification record", "Taxonomy decision envelope"),
            ("Per-roll aggregate hash", "Incremental aggregate record"),
            ("Per-window disclosure pack", "Quorum-signed regulator pack"),
            ("Per-publication KoreChain anchor", "Anchored aggregate record"),
        ],
    },
    "fx": {
        "slo": [
            ("Quote latency p99", "≤ 90 ms", "request to quote"),
            ("Match ratio", "≥ 99.8%", "fills with opposite-side coverage"),
            ("Net-open drift", "≤ 0.1%", "vs sovereign position envelope"),
            (
                "Envelope violation rate",
                "0",
                "fills outside the sovereign rate envelope",
            ),
            ("Settlement-atomicity rate", "100%", "both legs crystallise or neither"),
        ],
        "runbooks": [
            (
                "Oracle mid freshness gap",
                "KoreOracle tick stale beyond the feed SLA; RateEnvelopeEngine widens the held-quote window and Sentinel alert opens; quoting resumes on mid refresh.",
            ),
            (
                "Hedge coverage gap",
                "A leg cannot find opposite-side coverage; MatchingEngine routes to hedge-venue; if venue is unavailable, leg held and Sentinel alert fires.",
            ),
            (
                "Net-open envelope breach attempt",
                "Match would breach net-open envelope; MatchingEngine rejects; governance notified if the envelope is persistently constrained.",
            ),
            (
                "Atomic-settlement partial",
                "One leg fails crystallisation; sovereign incident; paired leg reversed; root cause investigated through PaymentFinality's reconciliation record.",
            ),
        ],
        "observability": [
            "KorePulse signals: `fx.quoted`, `fx.matched`, `fx.hedged`, `fx.settled`, `fx.envelope.violation`, `fx.atomic.partial`.",
            "Metrics: `quote_latency_ms`, `match_ratio`, `net_open_utilisation_pct`, `hedge_coverage_ratio`, `atomic_settlement_success_rate`.",
            "Traces: quote → match → hedge → settle → attest → anchor.",
            "Dashboards: FX Net-Open Heatmap, Match Ratio, Rate Envelope Adherence, Hedge Coverage.",
            "Per-leg pair-UETR + corridor + net-open slice in structured logs.",
        ],
        "evidence": [
            ("Per-quote canonical hash", "Deterministic quote record"),
            ("Per-fill KoreID-bound receipt", "Counterparty attestation"),
            ("Per-fill atomic-settlement anchor", "Dual-leg KoreChain anchor"),
            ("Per-corridor envelope record", "Sovereign rate-band disclosure"),
        ],
    },
    "paymentfinality": {
        "slo": [
            ("Crystallisation latency p99", "≤ 800 ms", "accept to crystallise"),
            ("Sentinel concurrence", "100%", "dual-review on every posting"),
            ("Finality reversal", "0", "crystallised payments never reversed"),
            ("Reconciliation break closure", "≤ 30 min p95", "break open to resolve"),
            ("Classification accuracy", "≥ 99.99%", "automatic vs sovereign-verified"),
        ],
        "runbooks": [
            (
                "Classification hold",
                "BookingClassificationService returns ambiguous; payment held; governance review opens; downstream stages do not start until class is confirmed.",
            ),
            (
                "Sentinel concurrence missing",
                "PostingSentinel or SettlementSentinel returns negative or absent; finality pipeline fails-closed; remediation — rollback, re-post or cancellation — follows the pipeline's recovery plan.",
            ),
            (
                "Reconciliation break",
                "Layer reconciliation reports non-zero drift; crystallisation held; KoreReconcile break workflow opens; finality resumes on break closure.",
            ),
            (
                "UETR-search miss",
                "PaymentFinalityUetrSearchService cannot resolve a queried UETR; indexing lag investigated; crystallised-record replay engaged if persistent.",
            ),
        ],
        "observability": [
            "KorePulse signals: `pf.admitted`, `pf.classified`, `pf.posted`, `pf.posting.sentinel`, `pf.settled`, `pf.settlement.sentinel`, `pf.reconciled`, `pf.crystallised`.",
            "Metrics: `crystallisation_latency_ms`, `sentinel_concurrence_rate`, `reconciliation_break_count`, `classification_accuracy_pct`, `uetr_search_p95_ms`.",
            "Traces: accept → classify → post + post-sentinel → settle + settlement-sentinel → reconcile → crystallise → anchor.",
            "Dashboards: Finality Funnel, Sentinel Concurrence, Reconciliation Break Backlog, Crystallisation SLA.",
            "Per-payment UETR + booking class + sentinel attestations in structured logs.",
        ],
        "evidence": [
            ("Per-payment classification record", "Booking-taxonomy decision"),
            ("Per-payment dual-sentinel record", "Posting + settlement concurrence"),
            ("Per-payment reconciliation record", "Layer-by-layer closure"),
            ("Per-payment crystallisation anchor", "KoreChain finality anchor"),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/interfaces.py INTERFACES entries
# Each tuple: (title, language_hint, code_block)
# ---------------------------------------------------------------------------

INTERFACES_B3: dict[str, list[tuple[str, str, str]]] = {
    "onofframp": [
        (
            "Submit a ramp leg (gRPC)",
            "proto",
            """rpc SubmitRampLeg(RampRequest) returns (RampReceipt);

message RampRequest {
  string uetr = 1;                  // 36-char alphanumeric
  RampLegKind kind = 2;             // FIAT_IN | FIAT_OUT | DIGITAL_IN | DIGITAL_OUT
  string corridor = 3;              // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-aed-ae | kn-sgd-sg | kn-jpy-jp
  string customer_kid = 4;          // KoreID of the counterparty
  Money amount = 5;
  string source_of_funds_ref = 6;   // KoreVault evidence handle
  string quote_id = 7;
}

message RampReceipt {
  string uetr = 1;
  RampLegState state = 2;           // ADMITTED | SCREENING | QUOTED | POSTING | FINAL | REVERSED
  string anchor_block = 3;
  google.protobuf.Timestamp final_at = 4;
}
""",
        ),
        (
            "Source-of-funds envelope (JSON)",
            "json",
            """POST /v1/onofframp/envelope
Authorization: Bearer <koreid-counterparty-token>

{
  "counterparty_kid": "kid:za_ret_a0f31c8b9d4a",
  "corridor": "kn-zar-za",
  "evidence_class": "PAYSLIP+BANK_STATEMENT_90D",
  "vault_handle": "kv://korevault/za/ret/a0f31c8b9d4a/sof/2026q1",
  "attestor_kid": "kid:za_compliance_officer_1",
  "retention_class": "REGULATORY_7Y"
}
""",
        ),
        (
            "Ramp lookup by UETR (CLI)",
            "bash",
            """onofframp search-uetr \\
    --uetr 6f0b4a9b8c2d1e4f5a6b7c8d9e0f1a2b3c4d \\
    --include-evidence \\
    --report /var/evidence/onofframp/ramp-lookup.json
""",
        ),
    ],
    "sovereignescrow": [
        (
            "Compose a sovereign lock (gRPC)",
            "proto",
            """rpc OpenLock(LockRequest) returns (LockReceipt);

message LockRequest {
  string lock_id = 1;
  repeated Participant parties = 2;    // originator / beneficiary / guarantor
  Money value = 3;
  string condition_predicate = 4;      // canonical JSON
  google.protobuf.Timestamp hold_until = 5;
  QuorumPolicy release_quorum = 6;     // m-of-n sovereign signer set
}

message LockReceipt {
  string lock_id = 1;
  string envelope_hash = 2;
  string anchor_block = 3;
  google.protobuf.Timestamp locked_at = 4;
}
""",
        ),
        (
            "Release on condition-true (JSON)",
            "json",
            """POST /v1/sovereignescrow/release
Authorization: Bearer <governance-quorum-token>

{
  "lock_id": "se_2026q2_7a0c1e8b2f34",
  "condition_evidence": [
    {"kind": "ORACLE_TICK", "handle": "oracle://FX/ZAR-USD/2026-04-19T13:45:00Z", "hash": "0x8f3c..."},
    {"kind": "WITNESS", "attestor_kid": "kid:za_notary_1", "hash": "0x22ab..."}
  ],
  "quorum_signatures": [
    {"signer_kid": "kid:treasury_a", "sig": "bls:0x4b8c..."},
    {"signer_kid": "kid:treasury_b", "sig": "bls:0x90d4..."},
    {"signer_kid": "kid:operations_a", "sig": "bls:0xfe0a..."}
  ]
}
""",
        ),
        (
            "Replay lock lifecycle (CLI)",
            "bash",
            """sovescrow replay \\
    --lock se_2026q2_7a0c1e8b2f34 \\
    --from-anchor 0x4c9b... \\
    --report /var/evidence/sovescrow/replay.json
""",
        ),
    ],
    "rtgsconnector": [
        (
            "Submit pacs.009 to a central-bank rail (gRPC)",
            "proto",
            """rpc SubmitPacs009(Pacs009Request) returns (SubmitReceipt);

message Pacs009Request {
  string uetr = 1;
  string channel = 2;              // SAMOS | FEDWIRE | TARGET2 | CHAPS | BI-RTGS
  string settlement_date = 3;      // ISO-8601 date
  bytes pacs009_envelope = 4;      // signed ISO 20022 payload
  string nostro_account = 5;
  Money amount = 6;
}

message SubmitReceipt {
  string uetr = 1;
  string channel = 2;
  string window_id = 3;
  string anchor_block = 4;
  google.protobuf.Timestamp submitted_at = 5;
}
""",
        ),
        (
            "Channel provisioning (JSON)",
            "json",
            """POST /v1/rtgs/channel
Authorization: Bearer <koreid-governance-token>

{
  "channel": "SAMOS",
  "endpoint": "https://samos.resbank.co.za/intake",
  "certificate_fingerprint": "sha256:4d9c8e2a1f5b3c67d89e0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d",
  "schedule": {"open_utc": "07:00", "close_utc": "15:30", "grace_min": 5},
  "dialect": "SWIFT-ISO20022-PACS",
  "quorum_signers": ["kid:rtgs_a", "kid:rtgs_b", "kid:rtgs_c"]
}
""",
        ),
        (
            "Reconciliation sweep (CLI)",
            "bash",
            """rtgsconnector reconcile \\
    --channel SAMOS \\
    --window 2026-04-19 \\
    --await-statement \\
    --report /var/evidence/rtgs/samos-2026-04-19.json
""",
        ),
    ],
    "settlementclearing": [
        (
            "Admit a participant (gRPC)",
            "proto",
            """rpc AdmitParticipant(AdmissionRequest) returns (AdmissionReceipt);

message AdmissionRequest {
  string netting_set = 1;          // bilateral / multilateral set id
  string participant_kid = 2;
  Money margin_posting = 3;
  string margin_account = 4;       // KoreTreasury handle
  QuorumPolicy admission_quorum = 5;
}

message AdmissionReceipt {
  string netting_set = 1;
  string participant_kid = 2;
  string admission_hash = 3;
  string anchor_block = 4;
  google.protobuf.Timestamp admitted_at = 5;
}
""",
        ),
        (
            "Window-close cycle envelope (JSON)",
            "json",
            """POST /v1/clearing/window/close
Authorization: Bearer <clearing-cycle-token>

{
  "netting_set": "mns.za.gbcc.batch.2026q2",
  "window_id": "2026-04-19T15:00:00Z",
  "gross_to_net_ratio": 0.1183,
  "netting_hash": "0x7e4a9c1b3d5f8a2c6e1b4f7d0c9a3e5b2c8d7f0a1e4c9b8d5a3f6e0c2b1d4a7f",
  "default_allocation_table": "ref://defaultallocation/kn-zar-za-2026q2",
  "quorum_signatures": [
    {"signer_kid": "kid:cch_ops_a", "sig": "bls:0x2a8f..."},
    {"signer_kid": "kid:cch_ops_b", "sig": "bls:0x7c1d..."}
  ]
}
""",
        ),
        (
            "Cycle audit pack (CLI)",
            "bash",
            """settlementclearing audit-pack \\
    --netting-set mns.za.gbcc.batch.2026q2 \\
    --window 2026-04-19T15:00:00Z \\
    --report /var/evidence/clearing/pack.json
""",
        ),
    ],
    "koreoracle": [
        (
            "Subscribe to a published feed (gRPC)",
            "proto",
            """rpc Subscribe(FeedSubscription) returns (stream FeedTick);

message FeedSubscription {
  string feed_id = 1;              // fx.zarusd.mid | sanctions.ofac.full | peg.koreusd
  string consumer_kid = 2;
  string lens = 3;                 // MID | FULL | REGULATOR_LENS
}

message FeedTick {
  string feed_id = 1;
  string tick_id = 2;
  google.protobuf.Timestamp ts = 3;
  double value = 4;                // mid / rate / hash-index
  string aggregate_hash = 5;
  string quorum_signature = 6;     // BLS-threshold signature
  string anchor_block = 7;
}
""",
        ),
        (
            "Provider admission (JSON)",
            "json",
            """POST /v1/oracle/provider
Authorization: Bearer <koreid-governance-token>

{
  "provider_id": "bloomberg-fxcross-za",
  "feeds": ["fx.zarusd.mid", "fx.zareur.mid", "fx.zargbp.mid"],
  "endpoint": "https://feed.bloomberg.com/ngx/providers/korecollective",
  "certificate_fingerprint": "sha256:89e1c4a2b3d5f7609e1c2b3a4f5d6c7b8a9e0d1c2b3a4f5d6c7b8a9e0d1c2b3a",
  "health_floor": {"tick_rate_per_min": 30, "max_spread_bps": 25},
  "quorum_signers": ["kid:oracle_gov_a", "kid:oracle_gov_b"]
}
""",
        ),
        (
            "Replay a published tick (CLI)",
            "bash",
            """koreoracle replay-tick \\
    --feed fx.zarusd.mid \\
    --tick 2026-04-19T13:45:00.123Z \\
    --include-contributions \\
    --report /var/evidence/oracle/replay.json
""",
        ),
    ],
    "moneysupply": [
        (
            "Read current aggregates (gRPC)",
            "proto",
            """rpc GetAggregate(AggregateRequest) returns (AggregateResponse);

message AggregateRequest {
  string corridor = 1;             // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk | kn-aed-ae | kn-sgd-sg | kn-jpy-jp
  string currency = 2;             // ZAR | USD | EUR | GBP | AED | SGD | JPY
  string mclass = 3;               // M0 | M1 | M2 | M3
  google.protobuf.Timestamp as_of = 4;
}

message AggregateResponse {
  Money value = 1;
  double velocity_ratio = 2;
  string aggregate_hash = 3;
  string anchor_block = 4;
}
""",
        ),
        (
            "Disclosure-pack delivery (JSON)",
            "json",
            """POST /v1/moneysupply/disclose
Authorization: Bearer <governance-quorum-token>

{
  "window": "2026-Q1",
  "corridors": ["kn-zar-za", "kn-usd-us", "kn-eur-eu"],
  "mclasses": ["M0", "M1", "M2", "M3"],
  "regulator_channels": ["SARB.MonetaryStatistics", "IMF.SRF"],
  "pack_hash": "0x5b3d7f8a2c9e1b4d6f8a0c2e5b7d9f1a3c5e7b9d1f3a5c7e9b1d3f5a7c9e1b3d",
  "quorum_signatures": [
    {"signer_kid": "kid:ms_gov_a", "sig": "bls:0x40b1..."},
    {"signer_kid": "kid:ms_gov_b", "sig": "bls:0xb7ae..."}
  ]
}
""",
        ),
        (
            "Quota query (CLI)",
            "bash",
            """moneysupply quota \\
    --corridor kn-zar-za \\
    --currency ZAR \\
    --mclass M1 \\
    --report /var/evidence/moneysupply/quota.json
""",
        ),
    ],
    "fx": [
        (
            "Quote and match (gRPC)",
            "proto",
            """rpc Quote(QuoteRequest) returns (QuoteReceipt);
rpc Match(MatchRequest) returns (MatchReceipt);

message QuoteRequest {
  string pair = 1;                 // ZAR/USD | USD/EUR | EUR/GBP | USD/AED | SGD/USD | USD/JPY
  double notional = 2;
  string side = 3;                 // BUY | SELL
  string corridor = 4;
  string customer_kid = 5;
}

message QuoteReceipt {
  string quote_id = 1;
  double rate = 2;
  google.protobuf.Timestamp valid_until = 3;
  string envelope_hash = 4;
}

message MatchRequest {
  string quote_id = 1;
  string counterparty_uetr = 2;
}

message MatchReceipt {
  string pair_uetr = 1;
  string hedge_venue = 2;          // BOOK | KOREEXCHANGE | KOREDEX | NOSTRO
  string atomic_anchor = 3;
}
""",
        ),
        (
            "Sovereign rate envelope update (JSON)",
            "json",
            """POST /v1/fx/envelope
Authorization: Bearer <governance-quorum-token>

{
  "corridor": "kn-zar-za",
  "pair": "ZAR/USD",
  "mid_source": "oracle:fx.zarusd.mid",
  "band_bps": 25,
  "effective_from": "2026-04-19T12:00:00Z",
  "quorum_signatures": [
    {"signer_kid": "kid:fx_gov_a", "sig": "bls:0x2ec3..."},
    {"signer_kid": "kid:fx_gov_b", "sig": "bls:0xb9a4..."}
  ]
}
""",
        ),
        (
            "FX UETR lookup (CLI)",
            "bash",
            """fx search-uetr \\
    --uetr 8e1c3a7f0b2d4e6a9c1b3d5f7a0e2c4b6d8f \\
    --include-hedge-leg \\
    --report /var/evidence/fx/lookup.json
""",
        ),
    ],
    "paymentfinality": [
        (
            "Admit a payment to the finality pipeline (gRPC)",
            "proto",
            """rpc AdmitPayment(PaymentRequest) returns (AdmissionReceipt);
rpc GetCrystallisedRecord(UetrRequest) returns (CrystallisedRecord);

message PaymentRequest {
  string uetr = 1;
  string originator_kid = 2;
  string beneficiary_kid = 3;
  Money amount = 4;
  string booking_hint = 5;         // optional — classifier makes the final call
  repeated string scope = 6;       // corridor / rail / cycle hints
}

message CrystallisedRecord {
  string uetr = 1;
  string booking_class = 2;
  string posting_sentinel_attest = 3;
  string settlement_sentinel_attest = 4;
  string reconciliation_hash = 5;
  string anchor_block = 6;
  google.protobuf.Timestamp crystallised_at = 7;
}
""",
        ),
        (
            "Posting-sentinel concurrence (JSON)",
            "json",
            """POST /v1/finality/sentinel/posting
Authorization: Bearer <posting-sentinel-token>

{
  "uetr": "2a7c5f9b1d3e0a4c6b8d2f5a7c9e1b3d5f7a",
  "posting_hash": "0x9a4e7c1b2d8f3a5c6e0b9d4a7f1c3e5b8d0a2f4e6c1b9d3f5a7e0c2b4d6f8a1e",
  "reviewer_kid": "kid:posting_sentinel_a",
  "decision": "CONCUR",
  "evidence_ref": "ledger://korenet/posting/2a7c5f9b1d3e0a4c6b8d2f5a7c9e1b3d5f7a",
  "signature": "bls:0x4b1c..."
}
""",
        ),
        (
            "Crystallised-record lookup (CLI)",
            "bash",
            """paymentfinality search-uetr \\
    --uetr 2a7c5f9b1d3e0a4c6b8d2f5a7c9e1b3d5f7a \\
    --include-sentinel \\
    --include-reconciliation \\
    --report /var/evidence/finality/record.json
""",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/appendices.py ADJACENCY entries
# ---------------------------------------------------------------------------

ADJACENCY_B3: dict[str, dict[str, list[tuple[str, str]]]] = {
    "onofframp": {
        "upstream": [
            ("koreid", "Counterparty identity + KYC bind"),
            ("korevault", "Source-of-funds evidence retention"),
            ("sentinel", "AML / sanctions screening"),
            ("koreoracle", "Sanctions list + FX mid feed"),
            ("fx", "Cross-currency ramp quote"),
            ("stablecoin", "Digital-asset issuance / redemption leg"),
            ("corridormanagement", "Corridor quota + posture"),
        ],
        "downstream": [
            ("koreledger", "Ramp posting"),
            ("railsync", "Fiat-leg UV plane"),
            ("koreaudit", "Ramp evidence retention"),
            ("korechain", "Leg anchor"),
            ("regulatorygateway", "Sanctions-confirmed disclosure"),
        ],
    },
    "sovereignescrow": {
        "upstream": [
            ("koreid", "Participant + quorum-signer identity"),
            ("korevault", "Key custody + evidence retention"),
            ("koreoracle", "Condition-predicate evidence (price / rate / list)"),
            ("sentinel", "Incident escalation on partial-settlement"),
            ("lick", "Release / unwind envelope sealing"),
        ],
        "downstream": [
            ("koreledger", "Lock / release / unwind posting"),
            ("korechain", "Lifecycle anchoring"),
            ("paymentfinality", "Crystallisation coupling"),
            ("regulatorygateway", "Regulator disclosure on sovereign-escrow events"),
            ("omniview", "Sovereign-escrow lifecycle badges"),
        ],
    },
    "rtgsconnector": {
        "upstream": [
            ("koreiso20022", "pacs.009 / pacs.002 / camt payload composition"),
            ("koreledger", "Source posting + UETR anchor"),
            ("koretreasury", "Liquidity envelope funding"),
            ("corridormanagement", "Corridor schedule + posture"),
            ("nostromanagement", "Counterparty nostro coverage"),
        ],
        "downstream": [
            ("railsync", "UV plane handover on submission / confirmation"),
            ("koreledger", "Finality posting on confirmation"),
            ("omniview", "RTGS corridor badges"),
            ("regulatorygateway", "Central-bank disclosure lens"),
            ("sentinel", "Incident escalation on cut-off / break / liquidity"),
        ],
    },
    "settlementclearing": {
        "upstream": [
            ("koreid", "Participant + signer identity"),
            ("koretreasury", "Margin account funding"),
            ("koreexchange", "Instrument-level obligation feed"),
            ("koreoracle", "Mark-to-market price feed"),
            ("corridormanagement", "Corridor-scoped cycle definitions"),
        ],
        "downstream": [
            ("koreledger", "Net-leg posting"),
            ("rtgsconnector", "Central-bank net settlement"),
            ("sovereignescrow", "Contingent settlement"),
            ("paymentfinality", "Finality crystallisation"),
            ("korereconcile", "Cycle-close break resolution"),
            ("regulatorygateway", "Window-close disclosure"),
        ],
    },
    "koreoracle": {
        "upstream": [
            ("koreid", "Provider + validator identity"),
            ("korevault", "Validator key custody"),
            ("lick", "Channel provisioning + publication seal"),
        ],
        "downstream": [
            ("korepulse", "Tick signal bus"),
            ("koreledger", "Publication record"),
            ("fx", "FX mid consumer"),
            ("koreexchange", "Instrument price consumer"),
            ("koredex", "DEX price consumer"),
            ("stablecoin", "Peg oracle consumer"),
            ("moneysupply", "Peer-aggregate benchmark consumer"),
            ("regulatorygateway", "Regulator publication lens"),
            ("sentinel", "Deviation / demotion escalation"),
        ],
    },
    "moneysupply": {
        "upstream": [
            ("koreledger", "Posting stream ingest"),
            ("stablecoin", "Issuance / redemption coupling"),
            ("koretreasury", "Sovereign-reserve accounts"),
            ("nostromanagement", "Correspondent-held aggregates"),
            ("koreoracle", "Peer-aggregate benchmarks"),
            ("corridormanagement", "Corridor quota scope"),
        ],
        "downstream": [
            ("omniview", "Aggregate + velocity dashboards"),
            ("regulatorygateway", "Monetary-statistics disclosure pack"),
            ("koreaudit", "Publication evidence retention"),
            ("korechain", "Publication anchor"),
            ("sentinel", "Quota-breach escalation"),
        ],
    },
    "fx": {
        "upstream": [
            ("koreoracle", "Sovereign mid + corridor envelope feed"),
            ("koreid", "Counterparty identity"),
            ("nostromanagement", "Correspondent coverage"),
            ("corridormanagement", "Corridor scope + schedule"),
            ("koretreasury", "Settlement-account funding"),
        ],
        "downstream": [
            ("koreledger", "Match posting"),
            ("koreexchange", "Hedge venue"),
            ("koredex", "DEX hedge venue"),
            ("stablecoin", "Settlement tokens"),
            ("paymentfinality", "Finality crystallisation"),
            ("sentinel", "Partial-settlement escalation"),
            ("regulatorygateway", "FX reporting lens"),
        ],
    },
    "paymentfinality": {
        "upstream": [
            ("koreledger", "Posting substrate"),
            ("korereconcile", "Layer-by-layer reconciliation"),
            ("railsync", "UV plane input"),
            ("koreid", "Sentinel-reviewer identity"),
            ("lick", "Sentinel envelope sealing"),
        ],
        "downstream": [
            ("koreaudit", "Crystallisation evidence retention"),
            ("korechain", "Crystallised-record anchor"),
            ("sovereignescrow", "Contingent-release crystallisation"),
            ("settlementclearing", "Cycle-close crystallisation"),
            ("omniview", "Finality badges"),
            ("regulatorygateway", "Finality-disclosure lens"),
            ("sentinel", "Breach-of-concurrence incident"),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/appendices.py DEPLOYMENT entries
# ---------------------------------------------------------------------------

DEPLOYMENT_B3: dict[str, dict[str, str]] = {
    "onofframp": {
        "target": "AKS cluster `akskoreneet` — onofframp namespace",
        "namespace": "onofframp-prod",
        "runtime": ".NET 10 (`OnOffRamp.Module.csproj`) + gRPC",
        "image": "kmsacr.azurecr.io/onofframp:v1.0.0-ge337fa30a5a4",
        "replicas": "6 intake / 4 screen / 4 quote / 4 post / 2 uetr-search",
        "resources": "2 vCPU / 4Gi per replica; elevated memory for quote engine",
    },
    "sovereignescrow": {
        "target": "AKS cluster `akskoreneet` — sovereignescrow namespace",
        "namespace": "sovereignescrow-prod",
        "runtime": ".NET 10 (`SovereignEscrow.Module.csproj`)",
        "image": "kmsacr.azurecr.io/sovereignescrow:v1.0.0-g407942e17046",
        "replicas": "4 lock / 4 witness / 4 evaluator / 2 release / 2 unwind",
        "resources": "4 vCPU / 8Gi per replica; HSM-backed pod for quorum signing",
    },
    "rtgsconnector": {
        "target": "AKS cluster `akskoreneet` — rtgsconnector namespace",
        "namespace": "rtgsconnector-prod",
        "runtime": ".NET 10 (`RTGSConnector.Module.csproj`) + ISO 20022 adapters",
        "image": "kmsacr.azurecr.io/rtgsconnector:v1.0.0-gae9c2169f981",
        "replicas": "per-corridor (SAMOS / FEDWIRE / TARGET2 / CHAPS / BI-RTGS): 2 submit / 2 confirm / 1 reconcile",
        "resources": "2 vCPU / 4Gi per replica; dedicated mutual-TLS egress per central-bank endpoint",
    },
    "settlementclearing": {
        "target": "AKS cluster `akskoreneet` — settlementclearing namespace",
        "namespace": "settlementclearing-prod",
        "runtime": ".NET 10 (`SettlementClearing.Module.csproj`) + KMA/UMA integration",
        "image": "kmsacr.azurecr.io/settlementclearing:v1.0.0-g2c595962866f",
        "replicas": "6 accumulator / 4 netting / 4 dispatcher / 2 defaulter-pays / 2 audit",
        "resources": "4 vCPU / 8Gi per netting replica; NVMe-backed persistent volume for obligation tape",
    },
    "koreoracle": {
        "target": "AKS cluster `akskoreneet` — koreoracle namespace",
        "namespace": "koreoracle-prod",
        "runtime": ".NET 10 (`KoreOracle.Module.csproj`) + gRPC streaming",
        "image": "kmsacr.azurecr.io/koreoracle:v1.0.0-g478eddd43306",
        "replicas": "12 ingest / 6 aggregate / 4 deviation / 4 quorum-sign / 2 data-archive",
        "resources": "2 vCPU / 4Gi per ingest replica; high-memory pods for archival and back-test",
    },
    "moneysupply": {
        "target": "AKS cluster `akskoreneet` — moneysupply namespace",
        "namespace": "moneysupply-prod",
        "runtime": ".NET 10 (`MoneySupply.Module.csproj`) + gRPC",
        "image": "kmsacr.azurecr.io/moneysupply:v1.0.0-gbb6a57f1f9cc",
        "replicas": "4 ingest / 4 classify / 4 aggregate / 2 disclose / 2 quota",
        "resources": "2 vCPU / 4Gi per replica; elevated memory for aggregate roll",
    },
    "fx": {
        "target": "AKS cluster `akskoreneet` — fx namespace",
        "namespace": "fx-prod",
        "runtime": ".NET 10 (`FX.Module.csproj`) + gRPC",
        "image": "kmsacr.azurecr.io/fx:v1.0.0-g6956e1dffd68",
        "replicas": "8 quote / 6 match / 4 hedge / 4 settle / 2 uetr-search",
        "resources": "4 vCPU / 8Gi per match replica; HPA on request depth",
    },
    "paymentfinality": {
        "target": "AKS cluster `akskoreneet` — paymentfinality namespace",
        "namespace": "paymentfinality-prod",
        "runtime": ".NET 10 (`PaymentFinality.Module.csproj`) + parallel finality pipeline",
        "image": "kmsacr.azurecr.io/paymentfinality:v1.0.0-g1e066f07be29",
        "replicas": "8 admit / 8 classify / 12 parallel-processor / 6 posting-sentinel / 6 settlement-sentinel / 6 reconcile / 2 uetr-search",
        "resources": "4 vCPU / 8Gi per processor replica; NVMe-backed PV for finality index",
    },
}


# ---------------------------------------------------------------------------
# content/appendices.py RISK_REGISTER entries
# Each tuple: (risk_id, description, inherent_rating, residual_control)
# ---------------------------------------------------------------------------

RISK_REGISTER_B3: dict[str, list[tuple[str, str, str, str]]] = {
    "onofframp": [
        (
            "RR-OOR-01",
            "Counterparty sanctions breach on a ramp-in",
            "Catastrophic",
            "KoreID identity + Sentinel screening + regulator disclosure path; residual Low.",
        ),
        (
            "RR-OOR-02",
            "Source-of-funds fabrication",
            "High",
            "KoreVault-backed evidence + attestor KoreID bind + independent audit replay; residual Low.",
        ),
        (
            "RR-OOR-03",
            "Quota ceiling breach during surge",
            "High",
            "QuotaLimiter hard-stop + governance-review queue for lift; residual Medium.",
        ),
        (
            "RR-OOR-04",
            "Rail rejection after customer notification",
            "Medium",
            "RailSync reversal path + Stablecoin mint gating on rail-side finality; residual Low.",
        ),
        (
            "RR-OOR-05",
            "FX-leg stale-quote risk",
            "Medium",
            "RampQuoter validity window + re-quote on stale + customer-tolerance gate; residual Low.",
        ),
    ],
    "sovereignescrow": [
        (
            "RR-SES-01",
            "Quorum compromise of signer set",
            "Catastrophic",
            "BLS threshold + signer-set rotation + KoreVault custody + Sentinel posture; residual Low.",
        ),
        (
            "RR-SES-02",
            "Condition-evidence forgery",
            "High",
            "WitnessRegistry KoreID bind + oracle anchor + deterministic replay; residual Low.",
        ),
        (
            "RR-SES-03",
            "Hold-window misconfiguration",
            "High",
            "Governance-approved hold-window policy + default-unwind envelope; residual Medium.",
        ),
        (
            "RR-SES-04",
            "Atomic-settlement partial on release",
            "High",
            "AtomicSettlementBinder + incident escalation + rollback anchor; residual Medium.",
        ),
        (
            "RR-SES-05",
            "Participant-withdrawal dispute",
            "Medium",
            "Condition-mutual unwind + audit replay + regulator disclosure; residual Low.",
        ),
    ],
    "rtgsconnector": [
        (
            "RR-RTG-01",
            "Central-bank endpoint breach",
            "Catastrophic",
            "Mutual-TLS 1.3 + per-endpoint certificate rotation + Sentinel posture; residual Low.",
        ),
        (
            "RR-RTG-02",
            "Liquidity envelope under-fund",
            "High",
            "KoreTreasury top-up workflow + LiquidityEnvelope hard-stop + governance escalation; residual Medium.",
        ),
        (
            "RR-RTG-03",
            "Post-window submission attempt",
            "High",
            "ScheduleDispatcher refuses post-window + automatic roll to next window; residual Low.",
        ),
        (
            "RR-RTG-04",
            "pacs.002 loss leading to unreconciled leg",
            "High",
            "Reconciliation sweep + central-bank statement feed + Sentinel escalation; residual Medium.",
        ),
        (
            "RR-RTG-05",
            "Channel provisioning error",
            "Medium",
            "Quorum-signed ChannelCatalogue + anchored rotation envelopes; residual Low.",
        ),
    ],
    "settlementclearing": [
        (
            "RR-SCL-01",
            "Participant default greater than pre-funded margin",
            "Catastrophic",
            "Defaulter-pays allocation table + sovereign-clearing-fund top-up + regulator disclosure; residual Medium.",
        ),
        (
            "RR-SCL-02",
            "Netting hash mismatch at close",
            "High",
            "Hash-chained obligation tape + deterministic replay + cycle-hold until reconciled; residual Low.",
        ),
        (
            "RR-SCL-03",
            "Exposure-envelope breach",
            "High",
            "ExposureEnvelope hard-stop + margin top-up workflow + Sentinel escalation; residual Low.",
        ),
        (
            "RR-SCL-04",
            "Settlement-dispatch to wrong rail",
            "High",
            "SettlementDispatcher rail-policy table + per-leg confirmation; residual Low.",
        ),
        (
            "RR-SCL-05",
            "Corridor-scope misconfiguration",
            "Medium",
            "CorridorManagement quorum-signed scope + cycle admission gate; residual Low.",
        ),
    ],
    "koreoracle": [
        (
            "RR-ORC-01",
            "Coordinated outlier attack across upstreams",
            "High",
            "Median-of-medians + deviation gate + FeedHealthMonitor demotion; residual Low.",
        ),
        (
            "RR-ORC-02",
            "Validator quorum compromise",
            "Catastrophic",
            "BLS threshold + validator-set rotation + KoreVault custody; residual Low.",
        ),
        (
            "RR-ORC-03",
            "Unauthorised feed consumer",
            "High",
            "LensEntitlementService per-consumer scope + KoreID bind on subscription; residual Low.",
        ),
        (
            "RR-ORC-04",
            "Anchor-window overrun",
            "Medium",
            "Anchor-dispatch fleet scaling + Sentinel escalation on backlog; residual Low.",
        ),
        (
            "RR-ORC-05",
            "Provider impersonation",
            "High",
            "Provisioned certificate + mutual-TLS 1.3; residual Low.",
        ),
    ],
    "moneysupply": [
        (
            "RR-MSP-01",
            "Misclassified posting skews aggregate",
            "High",
            "MClassTaxonomy confidence floor + governance review on ambiguous; residual Low.",
        ),
        (
            "RR-MSP-02",
            "Unauthorised quota override",
            "High",
            "Quorum-signed override envelope + KoreChain anchor; residual Low.",
        ),
        (
            "RR-MSP-03",
            "Disclosure composer failure",
            "Medium",
            "Composer retry + signing-quorum refresh + RegulatoryGateway redelivery; residual Low.",
        ),
        (
            "RR-MSP-04",
            "Aggregate drift vs peer benchmarks",
            "Medium",
            "Peer-benchmark comparison + governance review; residual Medium.",
        ),
        (
            "RR-MSP-05",
            "Ingest-stream backpressure",
            "Medium",
            "Durable stream buffer + PostingIngestor replay; residual Low.",
        ),
    ],
    "fx": [
        (
            "RR-FX-01",
            "Quote outside sovereign rate envelope",
            "High",
            "RateEnvelopeEngine hard-reject + governance-review logging; residual Low.",
        ),
        (
            "RR-FX-02",
            "Atomic-settlement partial on a fill",
            "Catastrophic",
            "AtomicSettlementBinder + sovereign-incident path + paired reversal; residual Medium.",
        ),
        (
            "RR-FX-03",
            "Net-open envelope breach",
            "High",
            "HedgeLedger continuous surface + MatchingEngine hard-stop; residual Low.",
        ),
        (
            "RR-FX-04",
            "Correspondent coverage gap",
            "Medium",
            "NostroManagement coverage validation + Sentinel escalation; residual Low.",
        ),
        (
            "RR-FX-05",
            "Counterparty match forgery",
            "High",
            "KoreID signer bind on every book obligation + unsigned-match refusal; residual Low.",
        ),
    ],
    "paymentfinality": [
        (
            "RR-PF-01",
            "Finality without sentinel concurrence",
            "Catastrophic",
            "Parallel finality processor hard-fails on missing concurrence; residual Low.",
        ),
        (
            "RR-PF-02",
            "Ambiguous booking classification",
            "High",
            "Classifier confidence floor + governance review on ambiguous; residual Low.",
        ),
        (
            "RR-PF-03",
            "Reconciliation break blocking crystallisation",
            "Medium",
            "KoreReconcile break workflow + break-MTTR SLO + incident escalation; residual Low.",
        ),
        (
            "RR-PF-04",
            "Sentinel-key compromise",
            "High",
            "Sentinel key rotation + quorum-signed key-material envelope + Sentinel posture; residual Low.",
        ),
        (
            "RR-PF-05",
            "UETR index lag beyond SLO",
            "Medium",
            "Index replay + search-fleet scaling + monitoring; residual Low.",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/appendices.py REFERENCES entries
# ---------------------------------------------------------------------------

REFERENCES_B3: dict[str, list[str]] = {
    "onofframp": [
        "FATF Recommendations 10, 16 — Customer due diligence and wire-transfer transparency",
        "POPIA / GDPR Article 5 — Lawfulness, fairness and minimisation of processing",
        "CPMI-IOSCO PFMI Principle 10 — Physical settlement integrity",
        "SARB Directive NPS 1 / 2 — Domestic and cross-border payment integrity",
        "ISO 27001 Annex A.9 / A.13 — Access control and communications security",
        "SOC 2 Type II — Operational controls",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `OnOffRamp.Module/Services/*` (OnOffRampService, OnOffRampGrpcService, OnOffRampUetrSearchService)",
        "KoreNet internal: `CorridorManagement.Module` — corridor quota envelopes",
    ],
    "sovereignescrow": [
        "CPMI-IOSCO PFMI Principle 8 — Settlement finality",
        "UNCITRAL Model Law on Secured Transactions",
        "SOC 2 Type II — Custody controls and evidence retention",
        "ISO 27001 Annex A.10 / A.18 — Cryptography and compliance",
        "POPIA / GDPR Article 6(1)(c) — Processing for legal obligations",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "NIST SP 800-57 — Key management",
        "KoreNet internal: `SovereignEscrow.Module/Services/SovereignEscrowService.cs`",
        "KoreNet internal: `KoreVault.Module` — key custody + evidence retention",
    ],
    "rtgsconnector": [
        "CPMI-IOSCO PFMI Principle 8 / 9 — Settlement finality and money settlements",
        "SWIFT ISO 20022 pacs / camt message definitions",
        "SARB SAMOS operating guidelines",
        "Federal Reserve FedWire operating guidelines",
        "ECB TARGET2 operating guidelines",
        "Bank of England CHAPS operating guidelines",
        "Bank Indonesia BI-RTGS operating guidelines",
        "SOC 2 Type II — Channel integrity and confidentiality",
        "ISO 27001 Annex A.13 — Communications security",
        "KoreNet internal: `RTGSConnector.Module` — central-bank RTGS connector",
    ],
    "settlementclearing": [
        "CPMI-IOSCO PFMI Principle 4 / 5 / 6 / 7 — Credit, collateral, margin and liquidity risk",
        "CPMI-IOSCO PFMI Principle 13 — Participant-default rules and procedures",
        "Basel III LCR / NSFR — Liquidity coverage and net stable funding",
        "SOC 2 Type II — Clearing-cycle integrity",
        "ISO 27001 Annex A.12 / A.14 — Operations and secure development",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `SettlementClearing.Module/Services/*` (SettlementClearingService, SettlementClearingKmaUmaIntegration)",
        "KoreNet internal: `KMA / UMA` — Kore Mesh Account / Unified Mesh Account",
    ],
    "koreoracle": [
        "IOSCO Principles for Financial Benchmarks",
        "EU Benchmark Regulation (BMR)",
        "CPMI-IOSCO PFMI Principle 17 — Operational risk",
        "SOC 2 Type II — Data integrity and availability",
        "ISO 27001 Annex A.14 — System acquisition, development and maintenance",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `KoreOracle.Module/Services/*` (KoreOracleService, KoreOracleGrpcService, OracleDataService)",
        "KoreNet internal: `KorePulse.Module` — tick signal bus",
    ],
    "moneysupply": [
        "IMF SRF / SDDS Plus — Special data dissemination standard",
        "BIS Monetary and Financial Statistics",
        "CPMI-IOSCO PFMI Principle 23 — Disclosure of rules, key procedures and market data",
        "SOC 2 Type II — Reporting-channel integrity",
        "ISO 27001 Annex A.18 — Compliance with legal and contractual requirements",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `MoneySupply.Module/Services/*` (MoneySupplyService, MoneySupplyGrpcService)",
        "KoreNet internal: `KoreLedger.Module` — posting ingest stream",
    ],
    "fx": [
        "FX Global Code — Wholesale FX market conduct principles",
        "CPMI-IOSCO PFMI Principle 8 / 9 — Settlement finality and money settlements",
        "MiFID II / MiFIR — Transaction reporting and best execution",
        "SOC 2 Type II — Trading-surface integrity",
        "ISO 27001 Annex A.12 / A.13 — Operations and communications",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `FX.Module/Services/*` (FXService, FXGrpcService, FXUetrSearchService)",
        "KoreNet internal: `KoreOracle.Module` — sovereign mid and envelope feeds",
    ],
    "paymentfinality": [
        "CPMI-IOSCO PFMI Principle 8 — Settlement finality",
        "SWIFT CSP + GPI — End-to-end payment transparency and security",
        "BCBS 239 — Risk-data aggregation and reporting",
        "SOC 2 Type II — Finality-pipeline integrity",
        "ISO 27001 Annex A.12 / A.14 — Operations and secure development",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `PaymentFinality.Module/Services/*` (PaymentFinalityService, BookingClassificationService, ParallelFinalityProcessorService, PostingSentinelService, SettlementSentinelService, ReconciliationEngineService, PaymentFinalityUetrSearchService)",
        "KoreNet internal: `KoreLedger.Module` / `KoreReconcile.Module` — posting + reconciliation substrates",
    ],
}
