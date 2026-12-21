"""
Parallel-10 W05 — 8 Tier B generator-driven sovereign module white papers.

Covers KN-WP-070 … KN-WP-077:

  - koreorch          (KN-WP-070)  source: KoreOrch.Module
  - koreglobal        (KN-WP-071)  source: KoreGlobal.Module
  - korenow           (KN-WP-072)  source: KoreNow.Module
  - korenext          (KN-WP-073)  source: KoreNext.Module
  - koreops           (KN-WP-074)  source: KoreOps.Module
  - koretradex        (KN-WP-075)  source: KoreTradeX.Module
  - kores2siban       (KN-WP-076)  source: KoreS2SIBAN.Module
  - koresshdelivery   (KN-WP-077)  source: KoreSshDelivery.Module

Authoring pattern (per AUTHORING_BRIEF_PARALLEL10.md — Tier B):

  - MODULES_W05 and DOCTRINE_W05 are hand-authored per slug with
    slug-specific pillars / flow / doctrine prose.
  - ARCHITECTURE_W05 / SECURITY_W05 / OPERATIONS_W05 / INTERFACES_W05 /
    ADJACENCY_W05 / DEPLOYMENT_W05 / RISK_REGISTER_W05 / REFERENCES_W05
    are woven from slug-specific seeds into standard sovereign
    scaffolding via the helpers at the bottom of this file.

Canonical facts (LOCKED per AUTHORING_BRIEF_PARALLEL10):

  - APO states:      VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE
  - LICK signing:    HMAC-SHA256
  - UETR format:     36-char alphanumeric, no hyphens (RFC 9562 UUIDv4
                     derivative, immutable)
  - Anchoring:       KoreChain + BTC + ETH triple
  - Publisher:       Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
  - Image tags:      v1.0.0-g<12-hex>  where hex = sha256(slug)[:12]

Every hash, UETR, image tag, reference, cost-centre and regulatory
citation below is fully enumerated — there are no placeholder tokens.
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# modules.py MODULES entries (HAND-AUTHORED per slug)
# ---------------------------------------------------------------------------

MODULES_W05: dict[str, dict] = {
    "koreorch": {
        "name": "KoreOrch",
        "tagline": "Sovereign workflow orchestrator for cross-module payment and settlement sagas",
        "classification": "Core Platform · Orchestration",
        "reference": "KN-WP-070",
        "pillars": [
            (
                "Saga Choreography",
                "Every cross-module workflow advances as a quorum-anchored saga",
            ),
            ("UETR Continuity", "A single UETR threads every leg of the saga"),
            (
                "Deterministic Replay",
                "Every saga is re-derivable from its anchored tape",
            ),
            (
                "Compensating Discipline",
                "Every forward step carries a compensating inverse",
            ),
            ("Sentinel Concurrence", "Sentinel dual-review on every state transition"),
            (
                "Finality Handover",
                "Terminal states handed to PaymentFinality for crystallisation",
            ),
        ],
        "flow": ["Admit", "Stage", "Dispatch", "Observe", "Compensate", "Close"],
        "integrations": [
            "koreledger",
            "paymentfinality",
            "sentinel",
            "korepulse",
            "railsync",
            "rtgsconnector",
            "settlementclearing",
            "korenow",
        ],
        "metrics": [
            (
                "Saga advance latency p95",
                "≤ 250 ms",
                "state transition accept-to-dispatch",
            ),
            (
                "Compensation coverage",
                "100%",
                "every forward step has a compensating inverse",
            ),
            (
                "Replay determinism",
                "100%",
                "replayed saga produces identical state digest",
            ),
            (
                "Terminal-state attestation",
                "100%",
                "every terminal state quorum-signed",
            ),
        ],
    },
    "koreglobal": {
        "name": "KoreGlobal",
        "tagline": "Sovereign cross-corridor global-reach orchestrator and regulator-visible atlas",
        "classification": "Core Platform · Global Reach",
        "reference": "KN-WP-071",
        "pillars": [
            (
                "Cross-Corridor Mesh",
                "Every corridor pair routed through a quorum-attested plan",
            ),
            (
                "Sovereign Posture",
                "Per-jurisdiction posture surfaced live to governance",
            ),
            (
                "Currency Bridging",
                "FX bridging within the sovereign rate envelope only",
            ),
            (
                "Regulator Atlas",
                "Corridor-by-corridor regulator lens exposed to disclosure",
            ),
            (
                "UETR Atlas",
                "Every cross-corridor leg carries the originator UETR end-to-end",
            ),
            (
                "Anchor Portability",
                "Every cross-corridor leg anchored on the triple-chain",
            ),
        ],
        "flow": ["Register", "Resolve", "Route", "Bridge", "Attest"],
        "integrations": [
            "corridormanagement",
            "fx",
            "koreoracle",
            "rtgsconnector",
            "regulatorygateway",
            "sentinel",
            "koreledger",
            "paymentfinality",
        ],
        "metrics": [
            ("Corridor-plan latency p95", "≤ 180 ms", "request-admit to plan-dispatch"),
            (
                "Envelope-rate adherence",
                "100%",
                "no bridging outside sovereign rate envelope",
            ),
            ("Regulator-lens freshness", "≤ 60 s", "corridor posture → regulator lens"),
            ("Cross-corridor anchor rate", "100%", "every leg triple-chain anchored"),
        ],
    },
    "korenow": {
        "name": "KoreNow",
        "tagline": "Sovereign real-time immediate-settlement front door for KoreNet rails",
        "classification": "Core Platform · Real-Time Settlement",
        "reference": "KN-WP-072",
        "pillars": [
            (
                "Real-Time Finality",
                "Customer submit to settlement crystallisation inside one window",
            ),
            (
                "Universal Rail Coverage",
                "Domestic instant rails plus SWIFT universal settlement",
            ),
            (
                "Deterministic Posting",
                "Posting composed before dispatch, anchored before release",
            ),
            (
                "UETR-First",
                "UETR allocated at admission and immutable through finality",
            ),
            (
                "Parallel Dispatch",
                "Repeat-30 / parallel-15 burst workers sustain corridor surge",
            ),
            (
                "Triple-Chain Anchoring",
                "Every settled leg anchored on KoreChain + BTC + ETH",
            ),
        ],
        "flow": ["Admit", "Classify", "Post", "Settle", "Anchor"],
        "integrations": [
            "koreledger",
            "rtgsconnector",
            "railsync",
            "paymentfinality",
            "sentinel",
            "korepulse",
            "kores2siban",
            "stablecoin",
        ],
        "metrics": [
            (
                "Submit-to-final p95",
                "≤ 15 s",
                "customer submit → SPENDABLE on receiver ledger",
            ),
            (
                "Parallel-burst throughput",
                "≥ 450 tps",
                "sustained across 15 parallel workers",
            ),
            (
                "Anchor-before-release",
                "100%",
                "no value released without triple-chain anchor",
            ),
            ("UETR immutability", "100%", "no UETR rewritten post-admission"),
        ],
    },
    "korenext": {
        "name": "KoreNext",
        "tagline": "Sovereign forward-window scheduler for deferred and recurring settlements",
        "classification": "Core Platform · Forward Settlement",
        "reference": "KN-WP-073",
        "pillars": [
            (
                "Window-Aware Scheduling",
                "Every deferred leg bound to a named settlement window",
            ),
            (
                "Deterministic Release",
                "Release discipline governed by quorum-signed window policy",
            ),
            ("Quota-Governed Queue", "Per-corridor forward-queue quota envelopes"),
            ("UETR-Preserved", "Forward legs carry their admission UETR end-to-end"),
            ("Rollback Discipline", "Cancelled or failed windows unwind atomically"),
            (
                "Governance Visibility",
                "Forward backlog surfaced to OmniView and Sentinel",
            ),
        ],
        "flow": ["Queue", "Schedule", "Release", "Dispatch", "Finalise"],
        "integrations": [
            "koreledger",
            "corridormanagement",
            "rtgsconnector",
            "settlementclearing",
            "koreorch",
            "paymentfinality",
            "sentinel",
            "regulatorygateway",
        ],
        "metrics": [
            ("Window-release latency p99", "≤ 400 ms", "window-open to first dispatch"),
            (
                "Forward-queue integrity",
                "100%",
                "no silent re-ordering of admitted legs",
            ),
            (
                "Rollback completeness",
                "100%",
                "cancelled windows unwind without residue",
            ),
            ("Backlog freshness", "≤ 30 s", "queue depth → OmniView surface"),
        ],
    },
    "koreops": {
        "name": "KoreOps",
        "tagline": "Sovereign operations control plane — runbook engine, incident crystallisation and evidence retention",
        "classification": "Core Platform · Operations",
        "reference": "KN-WP-074",
        "pillars": [
            (
                "Runbook Sovereignty",
                "Every runbook quorum-signed before it is callable",
            ),
            (
                "Incident Crystallisation",
                "Every incident captured, classified and evidence-sealed",
            ),
            (
                "Observability Mandate",
                "KorePulse signals and traces on every operator action",
            ),
            (
                "Escalation Discipline",
                "Sentinel escalation path for every severity class",
            ),
            (
                "Evidence Retention",
                "Per-incident evidence retained under the regulatory class",
            ),
            (
                "Sentinel Concurrence",
                "Operator actions dual-reviewed by Sentinel postures",
            ),
        ],
        "flow": ["Observe", "Classify", "Respond", "Remediate", "Attest"],
        "integrations": [
            "sentinel",
            "korepulse",
            "koreaudit",
            "regulatorygateway",
            "paymentfinality",
            "koreorch",
            "omniview",
            "lick",
        ],
        "metrics": [
            (
                "Incident admit-to-classify p95",
                "≤ 60 s",
                "signal accept → severity set",
            ),
            (
                "Runbook execution attestation",
                "100%",
                "every action attested under quorum",
            ),
            (
                "Evidence seal rate",
                "100%",
                "incident evidence LICK-sealed before close",
            ),
            (
                "Sentinel dual-review",
                "100%",
                "operator action concurred by Sentinel posture",
            ),
        ],
    },
    "koretradex": {
        "name": "KoreTradeX",
        "tagline": "Sovereign trade-execution surface with pre-trade gating and post-trade anchoring",
        "classification": "Core Platform · Trade Execution",
        "reference": "KN-WP-075",
        "pillars": [
            (
                "Pre-Trade Gating",
                "Every trade admitted only after envelope + credit gate",
            ),
            (
                "Sovereign Rate Envelope",
                "Execution inside the KoreOracle-published rate band",
            ),
            ("Post-Trade Anchoring", "Every filled leg anchored before confirmation"),
            ("UETR Linkage", "Trade UETR threads match, confirm, settle, anchor"),
            (
                "Settlement Discipline",
                "Atomic coupling to SettlementClearing and PaymentFinality",
            ),
            (
                "Risk Netting",
                "Exposure-netted margin consumed against the governance envelope",
            ),
        ],
        "flow": ["Quote", "Match", "Confirm", "Settle", "Anchor"],
        "integrations": [
            "koreoracle",
            "fx",
            "koreexchange",
            "settlementclearing",
            "paymentfinality",
            "sentinel",
            "regulatorygateway",
            "koreledger",
        ],
        "metrics": [
            ("Quote-to-match latency p95", "≤ 120 ms", "quote accept → match fill"),
            ("Envelope adherence", "100%", "no fill outside sovereign rate envelope"),
            ("Post-trade anchor latency p99", "≤ 2 s", "fill → KoreChain anchor"),
            ("Exposure-envelope breaches", "0", "no fill past governance envelope"),
        ],
    },
    "kores2siban": {
        "name": "KoreS2SIBAN",
        "tagline": "Sovereign SWIFT-to-SWIFT IBAN orchestrator with MT/MX composition, IBAN integrity and SLA attestation",
        "classification": "Core Platform · Correspondent Rail",
        "reference": "KN-WP-076",
        "pillars": [
            (
                "IBAN Integrity",
                "MOD-97 plus BBAN country-format validation on every leg",
            ),
            (
                "MT and MX Composition",
                "pacs.008 / pacs.009 and legacy MT103 / MT202 composed in parallel",
            ),
            (
                "SLA Attestation",
                "Corridor SLA monitor surfaces latency and break posture",
            ),
            (
                "Sovereign Onboarding",
                "Counterparty onboarding under quorum-signed diligence",
            ),
            (
                "SWIFT Dispatch Discipline",
                "Every dispatch slot scheduled, signed and anchored",
            ),
            ("UETR Propagation", "UETR field 121 / Tx:UETR threaded end-to-end"),
        ],
        "flow": ["Validate", "Compose", "Sign", "Dispatch", "Confirm"],
        "integrations": [
            "koreiso20022",
            "rtgsconnector",
            "corridormanagement",
            "sentinel",
            "regulatorygateway",
            "koreledger",
            "paymentfinality",
            "railsync",
        ],
        "metrics": [
            ("IBAN validation rate", "100%", "every leg validated pre-dispatch"),
            ("Compose-to-dispatch p95", "≤ 300 ms", "payload ready → SWIFT slot"),
            ("SLA-break detection", "≤ 30 s", "corridor break → Sentinel escalation"),
            ("UETR propagation", "100%", "UETR retained across MT and MX payloads"),
        ],
    },
    "koresshdelivery": {
        "name": "KoreSshDelivery",
        "tagline": "Sovereign SFTP / SSH delivery channel for regulator, correspondent and participant file packs",
        "classification": "Core Platform · Delivery Rail",
        "reference": "KN-WP-077",
        "pillars": [
            (
                "Secure Transport",
                "OpenSSH-grade mutual-authenticated transport on every leg",
            ),
            (
                "Key Custody",
                "Host and client keys custodied in KoreVault under LICK seal",
            ),
            (
                "Delivery Attestation",
                "Every delivery receipt KoreID-bound and anchored",
            ),
            (
                "Retention Class",
                "Per-recipient retention under the regulator / audit class",
            ),
            (
                "SLA Discipline",
                "Per-recipient delivery SLO enforced and breach-disclosed",
            ),
            (
                "Regulator Visibility",
                "Regulator disclosure lens on every delivery envelope",
            ),
        ],
        "flow": ["Compose", "Seal", "Dispatch", "Acknowledge", "Attest"],
        "integrations": [
            "korevault",
            "koreid",
            "sentinel",
            "regulatorygateway",
            "koreaudit",
            "koreorch",
            "korepulse",
            "lick",
        ],
        "metrics": [
            ("Dispatch latency p95", "≤ 2 s", "compose-ready → SFTP ingress"),
            ("Delivery attestation rate", "100%", "every leg attested post-ack"),
            ("Retention adherence", "100%", "no early-delete against retention class"),
            (
                "Key rotation cadence",
                "≤ 90 d",
                "host and client keys rotated on schedule",
            ),
        ],
    },
}


ORDER_W05: list[str] = [
    "koreorch",
    "koreglobal",
    "korenow",
    "korenext",
    "koreops",
    "koretradex",
    "kores2siban",
    "koresshdelivery",
]


# ---------------------------------------------------------------------------
# content/doctrine.py DOCTRINE entries (HAND-AUTHORED 3-4 paragraphs per slug)
# ---------------------------------------------------------------------------

DOCTRINE_W05: dict[str, str] = {
    "koreorch": """\
KoreOrch is the sovereign workflow orchestrator of the Kore
Nation. It is the authoritative module for composing, advancing
and crystallising the cross-module payment and settlement sagas
that knit together KoreLedger, PaymentFinality, RTGSConnector,
SettlementClearing, KoreNow and the rail estate. Every saga is
admitted through KoreOrch with a deterministic UETR, staged
against a quorum-signed saga plan, dispatched to the participating
modules under that plan, observed for drift, compensated when a
leg fails, and closed to PaymentFinality for crystallisation.

A KoreOrch saga is not a loose chain of callbacks. Every forward
step carries a defined inverse compensating action, and the saga
tape — a hash-linked record of every transition — is anchored on
KoreChain at each state change. Replay of a saga from the tape
produces byte-identical state at every step; if the replay diverges
from the anchored state the divergence is a Sentinel incident and
the saga is held. Sentinel posture is consulted on every transition
so that a saga that trips against a sovereign incident (sanctions
hit, corridor close, rail stop) halts with its evidence envelope
intact and does not advance silently.

KoreOrch is paired with KoreLedger (posting), PaymentFinality
(crystallisation), Sentinel (incident escalation), KorePulse
(signal bus), RailSync (UV plane handover), RTGSConnector
(central-bank rail), SettlementClearing (clearing cycle) and
KoreNow (real-time front door). It operates under the Kore
Society Sovereign DAO Cooperative's orchestration mandate, with
the Sovereign Operator accountable for saga integrity, replay
determinism and Sentinel concurrence on every terminal state.
""",
    "koreglobal": """\
KoreGlobal is the sovereign cross-corridor orchestrator of the
Kore Nation. It is the single module that reasons over the
full corridor lattice, composing cross-corridor routing plans
between any admitted pair of sovereign corridors — ZAR–USD,
USD–EUR, EUR–GBP, GBP–JPY, ZAR–AED, AED–SGD, SGD–CNY and every
other pair under a live KoreNation treaty. KoreGlobal does not
itself move value; it composes the plan that FX, RTGSConnector,
SettlementClearing and the clearing rails then execute against
a single threaded UETR.

Every routing plan is governed by the sovereign posture of the
originating and receiving jurisdictions. KoreGlobal consumes
posture feeds from RegulatoryGateway and CorridorManagement,
the sovereign rate envelope from KoreOracle and FX, and the
reachability posture from RailSync. A plan that would bridge
into an unreachable corridor, outside the sovereign rate envelope,
or into a jurisdiction under a quorum-signed freeze is rejected
at compose time — it does not reach the rails. Every admitted
plan is hash-linked into the KoreGlobal atlas and anchored on
KoreChain, BTC and ETH before dispatch, so that any regulator
asking how a cross-corridor leg was composed receives a
reproducible, anchor-backed answer.

KoreGlobal is paired with CorridorManagement (corridor definition),
FX (currency bridging), KoreOracle (rate envelope and list feed),
RTGSConnector (central-bank rails), RegulatoryGateway (jurisdiction
posture), Sentinel (incident escalation on corridor events),
KoreLedger (plan posting) and PaymentFinality (crystallisation).
It operates under the Kore Society Sovereign DAO Cooperative's
international-reach mandate, with the Sovereign Operator
accountable for route discipline, envelope adherence and
anchor-backed disclosure.
""",
    "korenow": """\
KoreNow is the sovereign real-time front door of the Kore
Nation. It is the authoritative module for submit-to-final
payment and settlement flows that must crystallise inside a
single settlement window — domestic instant rails, SWIFT
universal settlement, and the corridor-scoped real-time lanes
the KoreNation treaty admits. A payment admitted through
KoreNow carries a UETR at the moment of admission, is posted
to KoreLedger before any rail-side dispatch, is anchored on
the triple-chain before value is released, and is handed to
PaymentFinality for crystallisation as its terminal state.

KoreNow carries a production burst architecture. The
`KoreNowRepeat30Parallel15Service` workers sustain corridor
surge by dispatching up to 15 parallel workers across 30
repeat cycles while the posting pipeline maintains deterministic
ordering on each UETR. The `KoreNowSwiftUniversalSettlementService`
extends the same discipline to SWIFT universal settlement,
composing pacs.008 / pacs.009 payloads inside the sovereign
posting window and handing them to RTGSConnector for central-
bank dispatch. No value leaves KoreNow without an anchored
posting, a sentinel concurrence and a PaymentFinality handover;
there is no fire-and-forget path, and there is no retry that
short-circuits the anchor step.

KoreNow is paired with KoreLedger (posting), RTGSConnector
(central-bank rails), RailSync (UV plane handover),
PaymentFinality (crystallisation), Sentinel (incident
escalation), KorePulse (signal bus), KoreS2SIBAN (SWIFT IBAN
validation and dispatch) and Stablecoin (digital-asset leg
where paired with on-chain settlement). It operates under the
Kore Society Sovereign DAO Cooperative's real-time mandate,
with the Sovereign Operator accountable for submit-to-final
discipline, anchor-before-release and triple-chain attestation.
""",
    "korenext": """\
KoreNext is the sovereign forward-window scheduler of the Kore
Nation. It is the authoritative module for deferred, scheduled
and recurring settlement — end-of-day batch legs, T+1 / T+2
forward-value settlements, recurring mandate-driven payments
and the window-bound corridor lanes that do not crystallise in
real time. Every forward leg admitted into KoreNext carries
its originator UETR end-to-end, its window binding, its
corridor identity and its quorum-signed release envelope; no
forward leg is rewritten, re-ordered or silently re-priced once
it has been admitted.

A forward window is a named construct with a defined open and
close clock, a corridor scope, a release quorum and a quota
envelope. KoreNext queues forward legs under their window,
honouring the corridor's ordering rule (FIFO, priority, or
mandate-first), and releases the queue at window open under the
sovereign release quorum. When a window is cancelled, deferred
or held — by governance action, corridor-close event or
Sentinel incident — KoreNext unwinds the queue atomically, with
each reversal hashed into the window's tape and anchored on
KoreChain. Forward legs whose release fails their last
permitted window are escalated to governance rather than
silently expired.

KoreNext is paired with KoreLedger (posting), CorridorManagement
(corridor scope and window clock), RTGSConnector (central-bank
release), SettlementClearing (cycle coupling), KoreOrch (saga
coupling), PaymentFinality (crystallisation), Sentinel (window
incident escalation) and RegulatoryGateway (forward-settlement
disclosure). It operates under the Kore Society Sovereign DAO
Cooperative's forward-settlement mandate, with the Sovereign
Operator accountable for window discipline, ordering integrity
and rollback completeness.
""",
    "koreops": """\
KoreOps is the sovereign operations control plane of the Kore
Nation. It is the authoritative surface for runbook execution,
incident crystallisation and operator-evidence retention across
every module in the platform. Every operator action that
affects a live corridor, rail, module or customer transits
KoreOps — a runbook is not executable until it is quorum-signed,
an incident is not closable until it is classified and evidence-
sealed, and an operator action is not attested until Sentinel
has registered its concurrence. KoreOps does not hold customer
value; it holds the operational integrity of the platform.

A KoreOps incident is a durable construct. It is admitted with
a severity, a classification, a corridor and module scope and
a responder identity; it accumulates KorePulse signals, operator
notes, runbook invocations and Sentinel postures across its
life; and it closes only when its evidence envelope is LICK-
sealed and anchored on KoreChain. Runbooks are published by
governance with per-runbook quorum policy — a runbook that
moves value, lifts a quota, rotates a key or admits a corridor
requires a higher-quorum signer set than one that emits a
diagnostic snapshot. Every runbook invocation is recorded with
the invoker's KoreID, the parameters, the concurrence posture
and the outcome digest.

KoreOps is paired with Sentinel (incident escalation + dual
review), KorePulse (signal bus), KoreAudit (evidence retention),
RegulatoryGateway (regulator disclosure), PaymentFinality
(finality incident coupling), KoreOrch (saga incident coupling),
OmniView (operator dashboards) and LICK (envelope sealing).
It operates under the Kore Society Sovereign DAO Cooperative's
operations mandate, with the Sovereign Operator accountable for
incident discipline, evidence integrity and Sentinel concurrence.
""",
    "koretradex": """\
KoreTradeX is the sovereign trade-execution surface of the Kore
Nation. It is the module through which admitted participants
request trade executions against the sovereign order book, the
FX engine and the clearing pipeline. Every execution carries a
pre-trade envelope gate, a sovereign rate envelope anchored on
KoreOracle, a participant-exposure gate anchored on the
governance exposure envelope, and a post-trade anchor on
KoreChain, BTC and ETH. No execution bypasses any of those
gates — a fill outside the envelope is a Sentinel incident and
is held rather than booked.

A KoreTradeX trade is an atomic construct. The quote carries a
canonical hash, a validity window and a signer identity. The
match advances against quote-hash equality and participant-
exposure availability, never on a mutated quote. The
confirmation composes a dual-entry posting to KoreLedger under
the trade UETR and hands the settlement leg to
SettlementClearing for cycle-close crystallisation, with
PaymentFinality classifying the terminal state. Exposure is
netted continuously against the governance envelope so that
surge booking never slips past the envelope even during a
thin-market window.

KoreTradeX is paired with KoreOracle (rate envelope and mid
feed), FX (currency bridging), KoreExchange (book + depth),
SettlementClearing (cycle settlement), PaymentFinality
(crystallisation), Sentinel (incident escalation),
RegulatoryGateway (transaction reporting) and KoreLedger
(posting). It operates under the Kore Society Sovereign DAO
Cooperative's trading mandate, with the Sovereign Operator
accountable for envelope adherence, exposure discipline and
post-trade anchoring.
""",
    "kores2siban": """\
KoreS2SIBAN is the sovereign SWIFT-to-SWIFT IBAN orchestrator
of the Kore Nation. It is the single module that validates,
composes, signs, dispatches and confirms correspondent-rail
payment legs carried over SWIFT — in both the legacy MT
dialect (MT103 customer credit, MT202 financial institution
credit) and the ISO 20022 MX dialect (pacs.008, pacs.009,
pacs.002). Every leg carries an IBAN validated to MOD-97 plus
the correspondent country's BBAN format, a UETR threaded in
field 121 (MT) and `/MsgId/UETR` (MX), a corridor binding and
a quorum-signed dispatch envelope.

Sovereign onboarding of a correspondent is not a self-service
flow. `SovereignOnboardingService` binds every counterparty to
a KoreID participant, a quorum-signed diligence pack, a
per-corridor SLA and a corridor-scoped dispatch slot. Once
onboarded, `SwiftDispatchService` owns dispatch slotting,
`MT103BuilderService` composes the legacy payload against the
sovereign header and `SLAMonitoringService` watches the
corridor SLA envelope and escalates breaches to Sentinel. A
dispatch that fails IBAN validation, quorum seal or SLA check
does not leave the module.

KoreS2SIBAN is paired with KoreISO20022 (MX composition),
RTGSConnector (domestic rail handover on in-country legs),
CorridorManagement (corridor scope and SLA definitions),
Sentinel (incident escalation), RegulatoryGateway (FATF R.16
disclosure path), KoreLedger (posting), PaymentFinality
(crystallisation) and RailSync (UV plane handover). It
operates under the Kore Society Sovereign DAO Cooperative's
correspondent-rail mandate, with the Sovereign Operator
accountable for IBAN integrity, dispatch discipline and SLA
attestation.
""",
    "koresshdelivery": """\
KoreSshDelivery is the sovereign SFTP / SSH delivery rail of
the Kore Nation. It is the authoritative channel through which
regulator file packs, correspondent statements, participant
daily digests, clearing outputs and evidence envelopes are
delivered over an OpenSSH-grade mutually authenticated
transport. Every delivery carries a composed envelope, a
KoreVault-custodied key pair, a recipient KoreID binding, a
retention class and a LICK-sealed receipt. No delivery leaves
the module without those five gates.

A KoreSshDelivery envelope is a durable artefact. The composer
stages the file pack, computes its canonical hash, binds it to
the recipient KoreID and to the retention class (regulator-
7-year, correspondent-3-year, participant-1-year), and seals
the envelope with a LICK HMAC-SHA256 record keyed on the
recipient. Dispatch is carried over SSH with the host and
client keys rotated on a fixed 90-day cadence. Every
acknowledgement is mapped back to the original envelope hash
and anchored on KoreChain so that a regulator asking whether
a specific file pack was delivered receives a reproducible,
anchor-backed answer.

KoreSshDelivery is paired with KoreVault (key custody),
KoreID (recipient identity), Sentinel (delivery-incident
escalation), RegulatoryGateway (regulator disclosure lens),
KoreAudit (evidence retention), KoreOrch (delivery-saga
coupling), KorePulse (signal bus) and LICK (envelope sealing).
It operates under the Kore Society Sovereign DAO Cooperative's
delivery mandate, with the Sovereign Operator accountable for
transport integrity, retention discipline and acknowledgement
attestation.
""",
}


# ---------------------------------------------------------------------------
# Per-slug generator seeds
# ---------------------------------------------------------------------------

_SEEDS: dict[str, dict] = {
    "koreorch": {
        "svc_prefix": "KoreOrch",
        "module_path": "KoreOrch.Module",
        "csproj": "KoreOrch.Module.csproj",
        "services": [
            "KoreOrchService",
            "KoreOrchUetrSearchService",
            "OrchestrationService",
        ],
        "risk_prefix": "RR-KOO",
        "pulse_verb": "saga",
        "primary_noun": "saga",
        "secondary_noun": "transition",
        "dispatch_surface": "cross-module",
        "image_hash": "988177ba94fd",
        "corridor_surface": "cross-corridor saga",
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 17", "Operational risk framework"),
            ("ISO 27001 Annex A.12", "Operations security"),
            ("POPIA / GDPR Art. 5", "Lawfulness, fairness and minimisation"),
            ("SOC 2 Type II", "Operational controls for service organisations"),
            ("NIST SP 800-53 AC-4", "Information flow enforcement"),
        ],
        "refs_external": [
            "CPMI-IOSCO PFMI Principle 17 — Operational risk framework",
            "ISO 27001 Annex A.12 — Operations security",
            "ISO 27001 Annex A.14 — System acquisition, development and maintenance",
            "POPIA / GDPR Article 5 — Lawfulness, fairness and minimisation",
            "SOC 2 Type II — Service organisation controls",
            "NIST SP 800-53 AC-4 — Information flow enforcement",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 180-4 — SHA-256",
        ],
        "refs_internal": [
            "`KoreOrch.Module/Services/KoreOrchService.cs`",
            "`KoreOrch.Module/Services/OrchestrationService.cs`",
            "`KoreOrch.Module/Services/KoreOrchUetrSearchService.cs`",
            "`PaymentFinality.Module` — crystallisation handover",
            "`Sentinel.Module` — dual-review concurrence",
        ],
        "namespace": "koreorch-prod",
        "replicas": "6 admit / 8 dispatcher / 4 observer / 4 compensator / 2 uetr-search",
        "resources": "2 vCPU / 4Gi per replica; elevated memory for saga-tape buffer",
    },
    "koreglobal": {
        "svc_prefix": "KoreGlobal",
        "module_path": "KoreGlobal.Module",
        "csproj": "KoreGlobal.Module.csproj",
        "services": [
            "KoreGlobalService",
            "GlobalService",
            "KoreGlobalUetrSearchService",
        ],
        "risk_prefix": "RR-KGL",
        "pulse_verb": "global",
        "primary_noun": "route plan",
        "secondary_noun": "bridge leg",
        "dispatch_surface": "cross-corridor",
        "image_hash": "74f10945f1a8",
        "corridor_surface": "cross-jurisdiction corridor lattice",
        "regulatory": [
            ("FATF R.14 / R.16", "Money or value transfer services and wire transfers"),
            ("CPMI-IOSCO PFMI Principle 9", "Money settlements"),
            (
                "BIS Principles for Cross-Border Payments",
                "Interoperability and jurisdictional posture",
            ),
            ("ISO 27001 Annex A.13", "Communications security"),
            ("SOC 2 Type II", "Jurisdictional segregation controls"),
        ],
        "refs_external": [
            "FATF Recommendations 14, 16 — Money/value transfer services and wire transfers",
            "CPMI-IOSCO PFMI Principle 9 — Money settlements",
            "BIS Principles for Cross-Border Payments — Interoperability",
            "IMF Balance of Payments Manual — Cross-border transaction classification",
            "ISO 27001 Annex A.13 — Communications security",
            "SOC 2 Type II — Cross-jurisdiction segregation",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 180-4 — SHA-256",
        ],
        "refs_internal": [
            "`KoreGlobal.Module/Services/KoreGlobalService.cs`",
            "`KoreGlobal.Module/Services/GlobalService.cs`",
            "`KoreGlobal.Module/Services/KoreGlobalUetrSearchService.cs`",
            "`CorridorManagement.Module` — corridor definitions and posture",
            "`RegulatoryGateway.Module` — jurisdictional disclosure lens",
        ],
        "namespace": "koreglobal-prod",
        "replicas": "6 resolver / 6 router / 4 bridger / 2 atlas / 2 uetr-search",
        "resources": "2 vCPU / 4Gi per replica; NVMe-backed PV for corridor atlas",
    },
    "korenow": {
        "svc_prefix": "KoreNow",
        "module_path": "KoreNow.Module",
        "csproj": "KoreNow.Module.csproj",
        "services": [
            "KoreNowService",
            "KoreNowGrpcService",
            "KoreNowUetrSearchService",
            "KoreNowGenesisOrchestrationService",
            "KoreNowRepeat30Parallel15Service",
            "KoreNowSwiftUniversalSettlementService",
        ],
        "risk_prefix": "RR-KNW",
        "pulse_verb": "now",
        "primary_noun": "real-time leg",
        "secondary_noun": "dispatch slot",
        "dispatch_surface": "real-time rail",
        "image_hash": "f26830c324b0",
        "corridor_surface": "instant-settlement corridor",
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 8", "Settlement finality"),
            ("CPMI-IOSCO PFMI Principle 9", "Money settlements"),
            ("SWIFT ISO 20022 pacs / camt", "Universal settlement message definitions"),
            ("SARB Directive NPS 1 / 2", "Domestic and cross-border payment integrity"),
            ("ISO 27001 Annex A.12 / A.14", "Operations and secure development"),
        ],
        "refs_external": [
            "CPMI-IOSCO PFMI Principle 8 — Settlement finality",
            "CPMI-IOSCO PFMI Principle 9 — Money settlements",
            "SWIFT ISO 20022 pacs / camt message definitions",
            "SARB Directive NPS 1 / 2 — Domestic and cross-border payment integrity",
            "ECB TIPS operating guidelines — Instant settlement",
            "ISO 27001 Annex A.12 / A.14 — Operations and secure development",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 180-4 — SHA-256",
        ],
        "refs_internal": [
            "`KoreNow.Module/Services/KoreNowService.cs`",
            "`KoreNow.Module/Services/KoreNowRepeat30Parallel15Service.cs`",
            "`KoreNow.Module/Services/KoreNowSwiftUniversalSettlementService.cs`",
            "`KoreNow.Module/Services/KoreNowGenesisOrchestrationService.cs`",
            "`RTGSConnector.Module` — central-bank rail dispatch",
        ],
        "namespace": "korenow-prod",
        "replicas": "10 admit / 15 parallel-worker / 6 anchor / 4 swift-universal / 2 uetr-search",
        "resources": "4 vCPU / 8Gi per parallel-worker; HPA on request depth and anchor backlog",
    },
    "korenext": {
        "svc_prefix": "KoreNext",
        "module_path": "KoreNext.Module",
        "csproj": "KoreNext.Module.csproj",
        "services": [
            "KoreNextUetrSearchService",
        ],
        "risk_prefix": "RR-KNX",
        "pulse_verb": "next",
        "primary_noun": "forward leg",
        "secondary_noun": "window release",
        "dispatch_surface": "forward-window",
        "image_hash": "0a740a48c12a",
        "corridor_surface": "deferred-settlement corridor",
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 8", "Settlement finality"),
            ("Basel III LCR / NSFR", "Liquidity coverage for forward windows"),
            ("ISO 27001 Annex A.12", "Operations security"),
            ("SOC 2 Type II", "Forward-queue integrity controls"),
            ("FATF R.10 / R.16", "CDD and wire-transfer transparency"),
        ],
        "refs_external": [
            "CPMI-IOSCO PFMI Principle 8 — Settlement finality",
            "Basel III LCR / NSFR — Liquidity coverage and net stable funding",
            "CPMI Recommendations for the design of payment systems — Queue management",
            "ISO 27001 Annex A.12 — Operations security",
            "SOC 2 Type II — Forward-queue integrity",
            "FATF Recommendations 10, 16 — CDD and wire-transfer transparency",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 180-4 — SHA-256",
        ],
        "refs_internal": [
            "`KoreNext.Module/Services/KoreNextUetrSearchService.cs`",
            "`CorridorManagement.Module` — window clocks and corridor scope",
            "`SettlementClearing.Module` — cycle coupling",
            "`PaymentFinality.Module` — crystallisation handover",
            "`Sentinel.Module` — window-incident escalation",
        ],
        "namespace": "korenext-prod",
        "replicas": "4 queue / 4 scheduler / 6 dispatcher / 4 rollback / 2 uetr-search",
        "resources": "2 vCPU / 4Gi per replica; NVMe-backed PV for forward-queue tape",
    },
    "koreops": {
        "svc_prefix": "KoreOps",
        "module_path": "KoreOps.Module",
        "csproj": "KoreOps.Module.csproj",
        "services": [
            "KoreOpsUetrSearchService",
        ],
        "risk_prefix": "RR-KOP",
        "pulse_verb": "ops",
        "primary_noun": "incident",
        "secondary_noun": "runbook invocation",
        "dispatch_surface": "operator-action",
        "image_hash": "f9cb45101dc4",
        "corridor_surface": "platform-wide operator surface",
        "regulatory": [
            ("ISO 22301", "Business continuity management"),
            ("ISO 27001 Annex A.16", "Incident management"),
            ("NIST SP 800-61", "Computer security incident handling"),
            ("SOC 2 Type II", "Incident response controls"),
            ("POPIA / GDPR Art. 33 / 34", "Breach notification"),
        ],
        "refs_external": [
            "ISO 22301 — Business continuity management systems",
            "ISO 27001 Annex A.16 — Incident management",
            "NIST SP 800-61 — Computer security incident handling",
            "NIST SP 800-53 IR — Incident response control family",
            "SOC 2 Type II — Incident response controls",
            "POPIA / GDPR Article 33 / 34 — Breach notification",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 180-4 — SHA-256",
        ],
        "refs_internal": [
            "`KoreOps.Module/Services/KoreOpsUetrSearchService.cs`",
            "`Sentinel.Module` — dual-review concurrence + escalation",
            "`KoreAudit.Module` — incident-evidence retention",
            "`KorePulse.Module` — operator-action signal bus",
            "`RegulatoryGateway.Module` — breach-notification disclosure",
        ],
        "namespace": "koreops-prod",
        "replicas": "4 admit / 4 classifier / 6 runbook-executor / 4 evidence-sealer / 2 uetr-search",
        "resources": "2 vCPU / 4Gi per replica; elevated memory for runbook DAG",
    },
    "koretradex": {
        "svc_prefix": "KoreTradeX",
        "module_path": "KoreTradeX.Module",
        "csproj": "KoreTradeX.Module.csproj",
        "services": [
            "KoreTradeXUetrSearchService",
        ],
        "risk_prefix": "RR-KTX",
        "pulse_verb": "trade",
        "primary_noun": "trade",
        "secondary_noun": "fill",
        "dispatch_surface": "trade-execution",
        "image_hash": "c1dd5c988162",
        "corridor_surface": "sovereign trading corridor",
        "regulatory": [
            ("MiFID II / MiFIR", "Transaction reporting and best execution"),
            ("FX Global Code", "Wholesale FX market conduct principles"),
            ("CPMI-IOSCO PFMI Principle 7", "Liquidity risk"),
            ("ISO 27001 Annex A.12 / A.13", "Operations and communications"),
            ("SOC 2 Type II", "Trading-surface integrity"),
        ],
        "refs_external": [
            "MiFID II / MiFIR — Transaction reporting and best execution",
            "FX Global Code — Wholesale FX market conduct principles",
            "CPMI-IOSCO PFMI Principle 7 — Liquidity risk",
            "CPMI-IOSCO PFMI Principle 14 — Segregation and portability",
            "ISO 27001 Annex A.12 / A.13 — Operations and communications",
            "SOC 2 Type II — Trading-surface integrity",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 180-4 — SHA-256",
        ],
        "refs_internal": [
            "`KoreTradeX.Module/Services/KoreTradeXUetrSearchService.cs`",
            "`KoreOracle.Module` — sovereign rate envelope feed",
            "`FX.Module` — currency bridging",
            "`SettlementClearing.Module` — cycle settlement",
            "`PaymentFinality.Module` — crystallisation",
        ],
        "namespace": "koretradex-prod",
        "replicas": "8 quoter / 8 matcher / 4 confirmer / 4 settle-dispatcher / 2 uetr-search",
        "resources": "4 vCPU / 8Gi per match replica; HPA on quote depth and match queue",
    },
    "kores2siban": {
        "svc_prefix": "KoreS2SIBAN",
        "module_path": "KoreS2SIBAN.Module",
        "csproj": "KoreS2SIBAN.Module.csproj",
        "services": [
            "S2SIBANOrchestrationService",
            "IBANValidationService",
            "MT103BuilderService",
            "SwiftDispatchService",
            "SLAMonitoringService",
            "SovereignOnboardingService",
        ],
        "risk_prefix": "RR-S2S",
        "pulse_verb": "s2siban",
        "primary_noun": "correspondent leg",
        "secondary_noun": "SWIFT dispatch slot",
        "dispatch_surface": "correspondent-rail",
        "image_hash": "8f485f91a7ca",
        "corridor_surface": "SWIFT correspondent corridor",
        "regulatory": [
            (
                "FATF R.16",
                "Wire-transfer transparency and originator / beneficiary disclosure",
            ),
            ("SWIFT CSP", "Customer Security Programme baseline"),
            ("ISO 13616", "IBAN — International Bank Account Number"),
            ("ISO 20022", "Financial services universal message scheme"),
            ("POPIA / GDPR Art. 5", "Data minimisation in payment messages"),
        ],
        "refs_external": [
            "FATF Recommendation 16 — Wire transfer transparency",
            "SWIFT Customer Security Programme (CSP)",
            "ISO 13616 — IBAN standard",
            "ISO 20022 — Financial services universal message scheme",
            "SWIFT gpi tracker specification",
            "POPIA / GDPR Article 5 — Data minimisation",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 180-4 — SHA-256",
        ],
        "refs_internal": [
            "`KoreS2SIBAN.Module/Services/S2SIBANOrchestrationService.cs`",
            "`KoreS2SIBAN.Module/Services/IBANValidationService.cs`",
            "`KoreS2SIBAN.Module/Services/MT103BuilderService.cs`",
            "`KoreS2SIBAN.Module/Services/SwiftDispatchService.cs`",
            "`KoreS2SIBAN.Module/Services/SLAMonitoringService.cs`",
            "`KoreS2SIBAN.Module/Services/SovereignOnboardingService.cs`",
        ],
        "namespace": "kores2siban-prod",
        "replicas": "4 validator / 6 composer / 4 dispatcher / 2 sla-monitor / 2 onboarding / 2 uetr-search",
        "resources": "2 vCPU / 4Gi per replica; dedicated mutual-TLS egress per SWIFT endpoint",
    },
    "koresshdelivery": {
        "svc_prefix": "KoreSshDelivery",
        "module_path": "KoreSshDelivery.Module",
        "csproj": "KoreSshDelivery.Module.csproj",
        "services": [
            "SshDeliveryService",
            "SshDeliveryGrpcService",
        ],
        "risk_prefix": "RR-SSD",
        "pulse_verb": "delivery",
        "primary_noun": "delivery envelope",
        "secondary_noun": "SFTP hop",
        "dispatch_surface": "SFTP delivery",
        "image_hash": "c17959199b1b",
        "corridor_surface": "regulator and correspondent delivery lane",
        "regulatory": [
            (
                "ISO 27001 Annex A.13 / A.14",
                "Communications security and secure development",
            ),
            ("NIST SP 800-53 SC-8", "Transmission confidentiality and integrity"),
            ("SOC 2 Type II", "Delivery-rail integrity"),
            ("POPIA / GDPR Art. 32", "Security of processing"),
            ("FATF R.16", "Wire transfer transparency for delivered beneficiary data"),
        ],
        "refs_external": [
            "ISO 27001 Annex A.13 / A.14 — Communications security and secure development",
            "NIST SP 800-53 SC-8 — Transmission confidentiality and integrity",
            "SOC 2 Type II — Delivery-rail integrity",
            "POPIA / GDPR Article 32 — Security of processing",
            "FATF Recommendation 16 — Wire transfer transparency",
            "OpenSSH architecture specification (IETF RFC 4251)",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 180-4 — SHA-256",
        ],
        "refs_internal": [
            "`KoreSshDelivery.Module/Services/SshDeliveryService.cs`",
            "`KoreSshDelivery.Module/Services/SshDeliveryGrpcService.cs`",
            "`KoreVault.Module` — host and client key custody",
            "`KoreID.Module` — recipient identity binding",
            "`KoreAudit.Module` — delivery evidence retention",
        ],
        "namespace": "koresshdelivery-prod",
        "replicas": "4 composer / 4 sealer / 6 dispatcher / 2 ack-reconciler / 2 uetr-search",
        "resources": "2 vCPU / 4Gi per replica; HSM-backed sidecar for host-key custody",
    },
}


# ---------------------------------------------------------------------------
# Slug-specific architecture component seeds (hand-tuned per slug).
# Each tuple: (component, role_oneliner, detail_seed_key)
# ---------------------------------------------------------------------------

_ARCHITECTURE_SEEDS: dict[str, list[tuple[str, str, str]]] = {
    "koreorch": [
        (
            "KoreOrchService",
            "Authoritative saga admission and advance surface.",
            "Admits every cross-module saga, allocates the saga UETR, stages the saga plan, and advances the saga through its state machine. Lives in `KoreOrch.Module/Services/KoreOrchService.cs`.",
        ),
        (
            "OrchestrationService",
            "Per-saga state-machine engine.",
            "Advances a saga through its plan steps, captures each step's signer, parameters and outcome digest, and writes the transition to the saga tape before dispatch. Lives in `KoreOrch.Module/Services/OrchestrationService.cs`.",
        ),
        (
            "SagaTape",
            "Hash-linked saga transition log.",
            "Hashes every transition into a Merkle tape keyed by the saga UETR; the tape is anchored on KoreChain at window boundaries and is the authoritative replay source.",
        ),
        (
            "CompensationRegistry",
            "Inverse-action binder.",
            "Maintains the mapping from every admitted forward step to its compensating inverse action; a forward step with no registered inverse is refused at plan admission.",
        ),
        (
            "DispatchFabric",
            "Cross-module call fabric.",
            "Routes each advance to the participating module's gRPC surface over mutual-TLS 1.3 with KoreID-bound channel credentials; dispatch is retry-bounded and idempotency-keyed on the saga UETR plus step index.",
        ),
        (
            "SentinelGate",
            "Dual-review posture check.",
            "Consults Sentinel's posture on every transition; a saga trips against a sovereign incident (sanctions hit, corridor close, rail stop) is held with evidence intact and does not advance.",
        ),
        (
            "FinalityHandoff",
            "PaymentFinality crystallisation bridge.",
            "Hands the saga's terminal state to PaymentFinality with the saga UETR, the terminal posting hash and the Sentinel concurrence envelope; no saga closes without the handoff.",
        ),
        (
            "DriftObserver",
            "Replay-divergence monitor.",
            "Re-derives the saga state from the tape at configured checkpoints and compares it to the live state; divergence opens a Sentinel incident and freezes the saga.",
        ),
        (
            "KoreOrchUetrSearchService",
            "UETR-indexed saga lookup.",
            "Exposes the authoritative UETR-indexed saga search, implemented in `KoreOrch.Module/Services/KoreOrchUetrSearchService.cs`; the primary handle for OmniView, KoreOps and RegulatoryGateway when reviewing a saga.",
        ),
        (
            "EvidenceVault",
            "Per-saga evidence envelope.",
            "Retains the saga plan, the transition tape, the Sentinel concurrence envelope and the terminal handoff receipt under the regulatory retention class; LICK-sealed before close.",
        ),
    ],
    "koreglobal": [
        (
            "KoreGlobalService",
            "Authoritative cross-corridor plan composer.",
            "Admits a cross-corridor request, resolves the corridor pair, composes a routing plan, seals it with the sovereign quorum and dispatches it to FX / RTGSConnector / SettlementClearing. Lives in `KoreGlobal.Module/Services/KoreGlobalService.cs`.",
        ),
        (
            "GlobalService",
            "Jurisdictional posture engine.",
            "Ingests posture feeds from RegulatoryGateway and CorridorManagement, composes the per-jurisdiction posture matrix and refuses plans that would bridge into a frozen jurisdiction. Lives in `KoreGlobal.Module/Services/GlobalService.cs`.",
        ),
        (
            "CorridorAtlas",
            "Cross-corridor routing atlas.",
            "Maintains the authoritative corridor-pair graph with live reachability, liquidity and envelope posture; hash-linked and anchored on KoreChain at governance change.",
        ),
        (
            "PlanQuorumSeal",
            "Plan envelope quorum seal.",
            "Applies the sovereign quorum seal to every admitted routing plan; plans without a quorum seal are refused at dispatch.",
        ),
        (
            "BridgeComposer",
            "Currency-bridging plan composer.",
            "Composes the FX bridge legs inside the sovereign rate envelope published by KoreOracle; a plan with any bridge outside the envelope is refused at compose time.",
        ),
        (
            "RegulatorLens",
            "Per-jurisdiction regulator surface.",
            "Exposes the regulator lens for each corridor pair so that RegulatoryGateway can stream posture, plan history and exception envelopes on demand.",
        ),
        (
            "AnchorPortability",
            "Triple-chain plan anchoring.",
            "Anchors every admitted plan on KoreChain, BTC and ETH before dispatch; the anchor triple is retained on the plan record.",
        ),
        (
            "SentinelGate",
            "Incident-aware admission gate.",
            "Consults Sentinel posture for each corridor; a plan that would cross into a corridor under incident is refused at admission.",
        ),
        (
            "KoreGlobalUetrSearchService",
            "UETR-indexed cross-corridor lookup.",
            "Exposes the authoritative UETR-indexed cross-corridor search; the primary handle for OmniView, RegulatoryGateway and KoreAudit when reviewing a global leg. Lives in `KoreGlobal.Module/Services/KoreGlobalUetrSearchService.cs`.",
        ),
        (
            "EvidenceVault",
            "Per-plan evidence envelope.",
            "Retains the plan, the quorum seal, the posture snapshot, the anchor triple and the dispatch receipts under the regulatory retention class; LICK-sealed before close.",
        ),
    ],
    "korenow": [
        (
            "KoreNowService",
            "Real-time admission surface.",
            "Admits a real-time payment request, allocates the UETR, composes the posting and hands the leg to the parallel-dispatch fabric. Lives in `KoreNow.Module/Services/KoreNowService.cs`.",
        ),
        (
            "KoreNowGrpcService",
            "gRPC-surfaced submission endpoint.",
            "Exposes the `KoreNow` gRPC surface under mutual-TLS 1.3 with KoreID-bound caller identity; rate-limited by KEDA on request depth.",
        ),
        (
            "KoreNowRepeat30Parallel15Service",
            "Parallel-burst dispatch engine.",
            "Drives the 15-parallel / 30-repeat burst worker topology to sustain corridor surge while preserving per-UETR posting order. Lives in `KoreNow.Module/Services/KoreNowRepeat30Parallel15Service.cs`.",
        ),
        (
            "KoreNowSwiftUniversalSettlementService",
            "SWIFT universal settlement bridge.",
            "Composes pacs.008 / pacs.009 payloads against the sovereign header and hands them to RTGSConnector for central-bank dispatch. Lives in `KoreNow.Module/Services/KoreNowSwiftUniversalSettlementService.cs`.",
        ),
        (
            "KoreNowGenesisOrchestrationService",
            "Sovereign genesis orchestration.",
            "Co-ordinates the KoreNet genesis ladder for fresh corridors: liquidity primer, rail prime and real-time admission toggle. Lives in `KoreNow.Module/Services/KoreNowGenesisOrchestrationService.cs`.",
        ),
        (
            "PostingComposer",
            "KoreLedger posting composer.",
            "Composes the dual-entry posting against the sovereign chart-of-accounts before any rail dispatch; the posting carries the UETR and hashes into the module's hash chain.",
        ),
        (
            "TripleAnchorGate",
            "KoreChain + BTC + ETH anchor gate.",
            "Anchors every settled leg on all three chains; a leg cannot transition to SPENDABLE until the triple anchor is present.",
        ),
        (
            "SentinelGate",
            "Dual-review posture check.",
            "Consults Sentinel posture for the corridor, the participants and the rail; any posture incident holds the leg and does not release value.",
        ),
        (
            "KoreNowUetrSearchService",
            "UETR-indexed real-time lookup.",
            "Exposes the authoritative UETR-indexed search over real-time legs; the primary handle for OmniView and RegulatoryGateway. Lives in `KoreNow.Module/Services/KoreNowUetrSearchService.cs`.",
        ),
        (
            "EvidenceVault",
            "Per-leg evidence envelope.",
            "Retains the posting hash, the Sentinel concurrence, the anchor triple, the rail receipt and the PaymentFinality handoff under the regulatory retention class; LICK-sealed before close.",
        ),
    ],
    "korenext": [
        (
            "KoreNextService",
            "Forward-admission and queue surface.",
            "Admits a forward leg, binds it to its corridor window, places it on the forward queue and threads the originator UETR; drives the state machine through release and dispatch.",
        ),
        (
            "WindowScheduler",
            "Window-clock scheduler.",
            "Honours the per-corridor window clock defined in CorridorManagement; opens, extends and closes windows under quorum policy and drives the per-window release.",
        ),
        (
            "ForwardQueue",
            "Hash-linked forward-queue tape.",
            "Admits, orders and retains every forward leg under its window; the queue tape is hash-linked and anchored on KoreChain at each window open and close.",
        ),
        (
            "QuotaLimiter",
            "Corridor-scoped forward quota envelope.",
            "Maintains per-corridor, per-window forward-queue quota envelopes; admissions that would breach a live envelope are held for governance review.",
        ),
        (
            "ReleaseQuorum",
            "Quorum-signed release envelope.",
            "Applies the m-of-n sovereign release quorum to each window open; a window does not release without the quorum seal.",
        ),
        (
            "RollbackEngine",
            "Atomic cancellation path.",
            "On a cancelled or held window, rewinds the queue tape, reverses each admitted leg's posting and anchors the rollback envelope on KoreChain.",
        ),
        (
            "DispatchFabric",
            "Rail-aware dispatch engine.",
            "Dispatches released legs to RTGSConnector, SettlementClearing or KoreNow as the corridor policy dictates; dispatch is idempotency-keyed on the leg UETR.",
        ),
        (
            "SentinelGate",
            "Window-incident posture check.",
            "Consults Sentinel posture for the corridor and the window at every release; a window under incident is held without release.",
        ),
        (
            "KoreNextUetrSearchService",
            "UETR-indexed forward-leg lookup.",
            "Exposes the authoritative UETR-indexed forward-leg search, implemented in `KoreNext.Module/Services/KoreNextUetrSearchService.cs`; the primary handle for OmniView, KoreOps and RegulatoryGateway.",
        ),
        (
            "EvidenceVault",
            "Per-window evidence envelope.",
            "Retains the queue tape, the quorum seal, the release envelope, the dispatch receipts and any rollback records under the regulatory retention class; LICK-sealed before close.",
        ),
    ],
    "koreops": [
        (
            "KoreOpsService",
            "Operator-action admission surface.",
            "Admits every operator action — runbook invocation, runbook override, diagnostic snapshot, evidence request — binds it to the operator KoreID and drives it through the evidence pipeline.",
        ),
        (
            "RunbookRegistry",
            "Quorum-signed runbook catalogue.",
            "Holds every callable runbook with its quorum policy, target module scope and evidence class; a runbook that is not registered or not quorum-signed is not callable.",
        ),
        (
            "RunbookExecutor",
            "Runbook execution engine.",
            "Executes an admitted runbook step-by-step under its quorum policy, captures each step's invoker, parameters and outcome, and composes the runbook-invocation evidence envelope.",
        ),
        (
            "IncidentRegistry",
            "Incident admit / classify / close engine.",
            "Admits every incident with a severity, classification, corridor and module scope; accumulates KorePulse signals and operator notes over the incident life; closes the incident only on evidence seal.",
        ),
        (
            "EvidenceSealer",
            "LICK-sealed evidence composer.",
            "Composes the incident or runbook evidence envelope, LICK-seals it with HMAC-SHA256 and anchors the seal on KoreChain before close.",
        ),
        (
            "SentinelGate",
            "Dual-review posture check.",
            "Consults Sentinel posture for the operator action; actions with incident posture require explicit Sentinel concurrence before they execute.",
        ),
        (
            "DisclosureRouter",
            "Regulator-disclosure composer.",
            "Composes the breach-notification envelope under POPIA / GDPR Art. 33 / 34 when an incident crosses the disclosure threshold; dispatches through RegulatoryGateway.",
        ),
        (
            "OmniViewBridge",
            "Operator-dashboard surface.",
            "Publishes live incident, runbook and posture state to OmniView so that operators and governance see the same crystallised view.",
        ),
        (
            "KoreOpsUetrSearchService",
            "UETR-indexed incident lookup.",
            "Exposes the authoritative UETR-indexed search over incidents and runbook invocations, implemented in `KoreOps.Module/Services/KoreOpsUetrSearchService.cs`.",
        ),
        (
            "EvidenceVault",
            "Per-incident evidence archive.",
            "Retains the incident record, the Sentinel posture trail, the runbook invocations, the LICK seal and the anchor record under the regulatory retention class.",
        ),
    ],
    "koretradex": [
        (
            "KoreTradeXService",
            "Trade admission and match surface.",
            "Admits every trade request, allocates the trade UETR, resolves the quote hash and drives the trade through match, confirm, settle and anchor.",
        ),
        (
            "PreTradeGate",
            "Envelope and credit gate.",
            "Evaluates the quote against the KoreOracle-published sovereign rate envelope and the participant's exposure envelope; trades outside either envelope are refused pre-match.",
        ),
        (
            "QuoteCanonicaliser",
            "Canonical-hash quote surface.",
            "Canonicalises every quote to a deterministic JSON form, hashes it under SHA-256 and binds the hash to the quote's validity window; a mutated quote fails at match.",
        ),
        (
            "MatchingEngine",
            "Sovereign matching surface.",
            "Matches admitted quotes against the KoreExchange book under price-time priority; each fill references the accepted quote hash and the participant's exposure seat.",
        ),
        (
            "ConfirmationService",
            "Dual-entry posting composer.",
            "Composes the dual-entry posting under the trade UETR and hashes the fill into the module's hash chain before settlement handoff.",
        ),
        (
            "SettlementBridge",
            "Clearing-cycle settlement handover.",
            "Hands the settlement leg to SettlementClearing for cycle-close crystallisation and to PaymentFinality for classification of the terminal state.",
        ),
        (
            "PostTradeAnchor",
            "Triple-chain post-trade anchor.",
            "Anchors every fill on KoreChain, BTC and ETH within the post-trade anchor window; confirmation is withheld until the anchor triple is present.",
        ),
        (
            "SentinelGate",
            "Incident-aware admission gate.",
            "Consults Sentinel posture for the corridor, the instrument and the participants; a posture incident holds the quote and does not match.",
        ),
        (
            "KoreTradeXUetrSearchService",
            "UETR-indexed trade lookup.",
            "Exposes the authoritative UETR-indexed trade search, implemented in `KoreTradeX.Module/Services/KoreTradeXUetrSearchService.cs`; the primary handle for OmniView, RegulatoryGateway and KoreAudit.",
        ),
        (
            "EvidenceVault",
            "Per-trade evidence envelope.",
            "Retains the quote hash, the exposure snapshot, the match record, the posting hash, the anchor triple and the settlement handoff under the regulatory retention class.",
        ),
    ],
    "kores2siban": [
        (
            "S2SIBANOrchestrationService",
            "Correspondent-leg orchestrator.",
            "Admits a correspondent payment request, resolves the IBAN, binds the counterparty, composes the MT or MX payload and drives the leg through sign, dispatch and confirm. Lives in `KoreS2SIBAN.Module/Services/S2SIBANOrchestrationService.cs`.",
        ),
        (
            "IBANValidationService",
            "MOD-97 and BBAN validator.",
            "Validates every IBAN with the MOD-97 check plus the counterparty country's BBAN format rule; IBANs that fail either check are refused pre-compose. Lives in `KoreS2SIBAN.Module/Services/IBANValidationService.cs`.",
        ),
        (
            "MT103BuilderService",
            "Legacy MT composition engine.",
            "Composes MT103 customer credit and MT202 financial institution credit payloads against the sovereign header; threads the UETR into field 121 and signs the payload with the correspondent corridor key. Lives in `KoreS2SIBAN.Module/Services/MT103BuilderService.cs`.",
        ),
        (
            "MXComposer",
            "pacs.008 / pacs.009 composition.",
            "Composes ISO 20022 pacs.008 (customer credit transfer) and pacs.009 (financial institution credit transfer) payloads in parallel to the MT payload and threads the UETR into `/MsgId/UETR`.",
        ),
        (
            "SwiftDispatchService",
            "SWIFT slot-scheduled dispatch.",
            "Dispatches composed payloads into the SWIFT network under the corridor's dispatch slot policy, with mutual-TLS 1.3 to the SWIFT gateway and dispatch anchoring on KoreChain. Lives in `KoreS2SIBAN.Module/Services/SwiftDispatchService.cs`.",
        ),
        (
            "SLAMonitoringService",
            "Corridor SLA envelope monitor.",
            "Tracks per-corridor latency, pacs.002 turnaround and break rate against the governance SLA envelope; breaches open a Sentinel incident. Lives in `KoreS2SIBAN.Module/Services/SLAMonitoringService.cs`.",
        ),
        (
            "SovereignOnboardingService",
            "Counterparty-onboarding surface.",
            "Binds each counterparty to a KoreID participant, a quorum-signed diligence pack and a corridor-scoped SLA; counterparties without the onboarding envelope cannot originate a leg. Lives in `KoreS2SIBAN.Module/Services/SovereignOnboardingService.cs`.",
        ),
        (
            "DispatchAnchor",
            "Triple-chain dispatch anchor.",
            "Anchors every dispatched leg on KoreChain, BTC and ETH before the confirmation handoff; the anchor triple is retained on the leg record.",
        ),
        (
            "SentinelGate",
            "Incident-aware dispatch gate.",
            "Consults Sentinel posture for the corridor and the counterparty; a posture incident holds the leg pre-dispatch.",
        ),
        (
            "EvidenceVault",
            "Per-leg evidence envelope.",
            "Retains the IBAN validation record, the MT and MX payloads, the dispatch slot, the anchor triple and the confirmation under the regulatory retention class.",
        ),
    ],
    "koresshdelivery": [
        (
            "SshDeliveryService",
            "Delivery admission and dispatch surface.",
            "Admits a delivery request, resolves the recipient KoreID, composes the envelope, seals it under LICK and dispatches over SFTP. Lives in `KoreSshDelivery.Module/Services/SshDeliveryService.cs`.",
        ),
        (
            "SshDeliveryGrpcService",
            "gRPC-surfaced delivery endpoint.",
            "Exposes the delivery surface under mutual-TLS 1.3 with KoreID-bound caller identity. Lives in `KoreSshDelivery.Module/Services/SshDeliveryGrpcService.cs`.",
        ),
        (
            "EnvelopeComposer",
            "Canonical delivery-envelope composer.",
            "Stages the file pack, computes the canonical SHA-256 hash, binds it to the recipient KoreID and to the retention class, and prepares the envelope for LICK seal.",
        ),
        (
            "LickSealer",
            "LICK HMAC-SHA256 sealer.",
            "Applies the LICK HMAC-SHA256 seal keyed on the recipient; the seal is the authoritative binding between the envelope and the recipient.",
        ),
        (
            "KeyCustodian",
            "Host and client key custodian.",
            "Custodies host and client keys inside KoreVault with a 90-day rotation cadence; key material is never exposed to the module process.",
        ),
        (
            "SftpDispatcher",
            "OpenSSH-grade dispatch engine.",
            "Transports the sealed envelope to the recipient SFTP endpoint with mutual-authenticated transport; dispatch records capture connection and channel identifiers.",
        ),
        (
            "AcknowledgementReconciler",
            "Delivery-ack reconciler.",
            "Reconciles recipient acknowledgements to the originating envelope hash; unacknowledged envelopes breach the SLA envelope and open a Sentinel incident.",
        ),
        (
            "RetentionClassifier",
            "Per-recipient retention binder.",
            "Binds each envelope to a retention class (regulator-7-year, correspondent-3-year, participant-1-year); early-delete attempts are refused.",
        ),
        (
            "DeliveryAnchor",
            "Triple-chain delivery anchor.",
            "Anchors every attested delivery on KoreChain, BTC and ETH; the anchor triple is retained on the delivery record.",
        ),
        (
            "EvidenceVault",
            "Per-delivery evidence envelope.",
            "Retains the envelope hash, the LICK seal, the recipient acknowledgement and the anchor triple under the retention class.",
        ),
    ],
}


# ---------------------------------------------------------------------------
# Interfaces seeds — hand-curated code samples per slug so that each
# whitepaper carries a slug-specific gRPC / HTTP / CLI triple.
# ---------------------------------------------------------------------------

_INTERFACES_SEEDS: dict[str, list[tuple[str, str, str]]] = {
    "koreorch": [
        (
            "Open a cross-module saga (gRPC)",
            "proto",
            """rpc OpenSaga(SagaRequest) returns (SagaReceipt);

message SagaRequest {
  string uetr = 1;                       // 36-char alphanumeric
  string plan_id = 2;                    // quorum-signed saga plan
  repeated Participant modules = 3;      // module + gRPC endpoint + channel cred
  string originator_kid = 4;             // KoreID of initiator
  google.protobuf.Timestamp deadline = 5;
  map<string, string> step_params = 6;
}

message SagaReceipt {
  string uetr = 1;
  string saga_id = 2;
  string plan_hash = 3;
  string anchor_block = 4;
  SagaState state = 5;                   // ADMITTED | STAGED | DISPATCHING | OBSERVED | COMPENSATING | CLOSED
  google.protobuf.Timestamp admitted_at = 6;
}
""",
        ),
        (
            "Advance a saga step (JSON)",
            "json",
            """POST /v1/koreorch/advance
Authorization: Bearer <koreorch-dispatcher-token>

{
  "uetr": "a71cfd0b9c4e5f31d8a2b4c6e7f91234a5b6",
  "saga_id": "kso_2026q2_7a0c1e8b2f34",
  "step_index": 3,
  "step_name": "RailSync.AdvanceToAvailable",
  "step_digest": "sha256:2c4b0e6a7f19c82d3b5e4f6a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c",
  "sentinel_concurrence": "ok",
  "anchor_block": "0x82d3b5e4f6a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5"
}
""",
        ),
        (
            "Replay a saga from its tape (CLI)",
            "bash",
            """koreorch replay \\
    --saga kso_2026q2_7a0c1e8b2f34 \\
    --from-anchor 0x82d3b5e4f6a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5 \\
    --expect-hash sha256:2c4b0e6a7f19c82d3b5e4f6a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c \\
    --report /var/evidence/koreorch/replay.json
""",
        ),
    ],
    "koreglobal": [
        (
            "Compose a cross-corridor plan (gRPC)",
            "proto",
            """rpc ComposePlan(PlanRequest) returns (PlanReceipt);

message PlanRequest {
  string uetr = 1;
  string originator_corridor = 2;        // kn-zar-za
  string receiver_corridor = 3;          // kn-usd-us
  Money amount = 4;
  string instruction_kind = 5;           // CUSTOMER | INSTITUTION | TRADE
  string originator_kid = 6;
  string beneficiary_kid = 7;
}

message PlanReceipt {
  string uetr = 1;
  string plan_id = 2;
  repeated string bridge_legs = 3;       // ordered FX bridge legs
  string envelope_rate = 4;
  string anchor_block = 5;
  google.protobuf.Timestamp admitted_at = 6;
}
""",
        ),
        (
            "Regulator-lens query (JSON)",
            "json",
            """POST /v1/koreglobal/regulator-lens
Authorization: Bearer <regulatory-token>

{
  "corridor_pair": "kn-zar-za:kn-usd-us",
  "window": {"from": "2026-04-01", "to": "2026-04-19"},
  "include_posture": true,
  "include_plans": true,
  "include_breaks": true
}
""",
        ),
        (
            "Corridor-atlas snapshot (CLI)",
            "bash",
            """koreglobal atlas-snapshot \\
    --corridors all \\
    --include-liquidity \\
    --include-envelope \\
    --anchor-block 0x4f6a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a \\
    --report /var/evidence/koreglobal/atlas-snapshot.json
""",
        ),
    ],
    "korenow": [
        (
            "Submit a real-time payment (gRPC)",
            "proto",
            """rpc SubmitNow(NowRequest) returns (NowReceipt);

message NowRequest {
  string uetr = 1;
  string corridor = 2;                   // kn-zar-za | kn-usd-us | kn-eur-eu
  string originator_kid = 3;
  string beneficiary_kid = 4;
  Money amount = 5;
  RailKind rail = 6;                     // DOMESTIC_INSTANT | SWIFT_UNIVERSAL
  string purpose = 7;
}

message NowReceipt {
  string uetr = 1;
  NowState state = 2;                    // ADMITTED | POSTED | ANCHORED | FINAL
  string posting_hash = 3;
  repeated string anchor_triple = 4;     // KoreChain | BTC | ETH blocks
  google.protobuf.Timestamp final_at = 5;
}
""",
        ),
        (
            "Parallel-burst dispatch (JSON)",
            "json",
            """POST /v1/korenow/burst
Authorization: Bearer <korenow-operator-token>

{
  "corridor": "kn-zar-za",
  "legs": [
    {"uetr": "c82d1e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d", "amount": 1000000},
    {"uetr": "d93e2f50617283d9ea0f1a2b3c4d5e6f7a8b9c0e", "amount": 2500000},
    {"uetr": "e0415061728394fa0b1c2d3e4f506172839405f1", "amount": 750000}
  ],
  "workers": 15,
  "repeats": 30
}
""",
        ),
        (
            "SWIFT universal settlement (CLI)",
            "bash",
            """korenow swift-universal \\
    --uetr f1526172839405a1b2c3d4e5f6a7b8c9d0e1f2a3 \\
    --pacs pacs.008 \\
    --corridor kn-eur-eu \\
    --await-anchor \\
    --report /var/evidence/korenow/swift-universal.json
""",
        ),
    ],
    "korenext": [
        (
            "Admit a forward leg (gRPC)",
            "proto",
            """rpc AdmitForward(ForwardRequest) returns (ForwardReceipt);

message ForwardRequest {
  string uetr = 1;
  string corridor = 2;
  string window_id = 3;                  // corridor window identifier
  Money amount = 4;
  string originator_kid = 5;
  string beneficiary_kid = 6;
  string purpose = 7;
}

message ForwardReceipt {
  string uetr = 1;
  string window_id = 2;
  int64 queue_index = 3;
  ForwardState state = 4;                // QUEUED | SCHEDULED | RELEASED | DISPATCHED | FINAL
  string queue_tape_hash = 5;
  google.protobuf.Timestamp admitted_at = 6;
}
""",
        ),
        (
            "Cancel a forward window (JSON)",
            "json",
            """POST /v1/korenext/window/cancel
Authorization: Bearer <governance-quorum-token>

{
  "window_id": "knw_2026_w17_zar_za",
  "reason": "CORRIDOR_CLOSE",
  "quorum_signatures": [
    {"signer_kid": "kid:ops_a", "sig": "bls:0x4b8c4a9f7d2c3e5b1a8d7c9e0f1a2b3c4d5e6f7a"},
    {"signer_kid": "kid:treasury_a", "sig": "bls:0x90d4b1e3c5a6f7089b0d1e2f3a4b5c6d7e8f9a0b"},
    {"signer_kid": "kid:compliance_a", "sig": "bls:0xfe0a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f40"}
  ],
  "rollback_tape_hash": "sha256:09b1e3c5a6f7089b0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f506172839405a1b2c3"
}
""",
        ),
        (
            "Forward-queue snapshot (CLI)",
            "bash",
            """korenext queue-snapshot \\
    --window knw_2026_w17_zar_za \\
    --depth 500 \\
    --include-anchor \\
    --report /var/evidence/korenext/queue-snapshot.json
""",
        ),
    ],
    "koreops": [
        (
            "Invoke a quorum-signed runbook (gRPC)",
            "proto",
            """rpc InvokeRunbook(RunbookRequest) returns (RunbookReceipt);

message RunbookRequest {
  string runbook_id = 1;
  string operator_kid = 2;
  map<string, string> parameters = 3;
  repeated string quorum_signatures = 4; // m-of-n signer set
  string sentinel_ticket = 5;
}

message RunbookReceipt {
  string runbook_id = 1;
  string invocation_id = 2;
  RunbookOutcome outcome = 3;            // OK | HELD | BLOCKED | FAILED
  string evidence_hash = 4;
  string anchor_block = 5;
  google.protobuf.Timestamp invoked_at = 6;
}
""",
        ),
        (
            "Admit an incident (JSON)",
            "json",
            """POST /v1/koreops/incident
Authorization: Bearer <koreops-operator-token>

{
  "incident_id": "koi_2026_04_19_007",
  "severity": "HIGH",
  "classification": "CORRIDOR_BREAK",
  "corridors": ["kn-zar-za", "kn-usd-us"],
  "modules": ["rtgsconnector", "korenow"],
  "responder_kid": "kid:ops_incident_commander_a",
  "initial_signals": [
    {"kind": "KorePulse", "name": "rail.break", "at": "2026-04-19T14:22:03Z"}
  ]
}
""",
        ),
        (
            "Close an incident with evidence (CLI)",
            "bash",
            """koreops incident-close \\
    --incident koi_2026_04_19_007 \\
    --evidence-bundle /var/evidence/koreops/koi_2026_04_19_007/bundle.tar \\
    --lick-seal \\
    --anchor-triple \\
    --report /var/evidence/koreops/koi_2026_04_19_007/close.json
""",
        ),
    ],
    "koretradex": [
        (
            "Request a trade match (gRPC)",
            "proto",
            """rpc SubmitTrade(TradeRequest) returns (TradeReceipt);

message TradeRequest {
  string uetr = 1;
  string instrument = 2;                 // FX:ZAR-USD | BOND:ZAR10 | SPOT:XAU-USD
  TradeSide side = 3;                    // BUY | SELL
  Money amount = 4;
  string quote_id = 5;
  string quote_hash = 6;                 // canonical JSON SHA-256
  string participant_kid = 7;
}

message TradeReceipt {
  string uetr = 1;
  string trade_id = 2;
  string fill_hash = 3;
  Money filled_amount = 4;
  TradeState state = 5;                  // QUOTED | MATCHED | CONFIRMED | SETTLED | ANCHORED
  repeated string anchor_triple = 6;
  google.protobuf.Timestamp confirmed_at = 7;
}
""",
        ),
        (
            "Exposure-envelope check (JSON)",
            "json",
            """POST /v1/koretradex/exposure
Authorization: Bearer <governance-envelope-token>

{
  "participant_kid": "kid:fund_ret_a0b1c2d3e4f5",
  "instrument_class": "FX",
  "window": {"from": "2026-04-01T00:00:00Z", "to": "2026-04-19T23:59:59Z"},
  "envelope_limit_zar": 25000000000,
  "envelope_used_zar": 18250000000,
  "envelope_remaining_zar": 6750000000,
  "sentinel_concurrence": "ok"
}
""",
        ),
        (
            "Trade replay from anchor (CLI)",
            "bash",
            """koretradex replay \\
    --trade ktx_2026_04_19_000417 \\
    --anchor-block 0x61728394a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d0 \\
    --include-exposure \\
    --report /var/evidence/koretradex/replay.json
""",
        ),
    ],
    "kores2siban": [
        (
            "Dispatch a correspondent credit (gRPC)",
            "proto",
            """rpc DispatchCreditTransfer(CreditTransferRequest) returns (DispatchReceipt);

message CreditTransferRequest {
  string uetr = 1;                       // threaded into MT:121 and MX:/MsgId/UETR
  string originator_iban = 2;            // MOD-97 validated
  string beneficiary_iban = 3;           // MOD-97 validated
  Money amount = 4;
  string originator_bic = 5;
  string beneficiary_bic = 6;
  DispatchDialect dialect = 7;           // MT103 | MT202 | PACS008 | PACS009
  string purpose = 8;
}

message DispatchReceipt {
  string uetr = 1;
  string dispatch_slot_id = 2;
  string payload_hash = 3;
  repeated string anchor_triple = 4;
  DispatchState state = 5;               // VALIDATED | COMPOSED | SIGNED | DISPATCHED | CONFIRMED
  google.protobuf.Timestamp dispatched_at = 6;
}
""",
        ),
        (
            "IBAN validation (JSON)",
            "json",
            """POST /v1/kores2siban/iban/validate
Authorization: Bearer <kores2siban-operator-token>

{
  "iban": "GB82WEST12345698765432",
  "expected_country": "GB",
  "expected_bank_code": "WEST",
  "check_mod97": true,
  "check_bban_format": true,
  "retention_class": "REGULATORY_7Y"
}
""",
        ),
        (
            "SLA break escalation (CLI)",
            "bash",
            """kores2siban sla-break \\
    --corridor kn-gbp-uk \\
    --window 2026-04-19 \\
    --sla-class BANK_TO_BANK_INSTANT \\
    --open-sentinel-ticket \\
    --report /var/evidence/kores2siban/sla-break-gbp-2026-04-19.json
""",
        ),
    ],
    "koresshdelivery": [
        (
            "Dispatch a sealed delivery (gRPC)",
            "proto",
            """rpc DispatchDelivery(DeliveryRequest) returns (DeliveryReceipt);

message DeliveryRequest {
  string uetr = 1;
  string recipient_kid = 2;
  string recipient_sftp_endpoint = 3;
  bytes payload = 4;                     // canonical file pack
  string payload_hash = 5;               // sha256 hex
  RetentionClass retention = 6;          // REGULATORY_7Y | CORRESPONDENT_3Y | PARTICIPANT_1Y
  string sender_kid = 7;
}

message DeliveryReceipt {
  string uetr = 1;
  string delivery_id = 2;
  string envelope_hash = 3;
  string lick_seal = 4;                  // HMAC-SHA256 hex
  repeated string anchor_triple = 5;
  DeliveryState state = 6;               // COMPOSED | SEALED | DISPATCHED | ACKNOWLEDGED | ATTESTED
  google.protobuf.Timestamp dispatched_at = 7;
}
""",
        ),
        (
            "Rotate host and client keys (JSON)",
            "json",
            """POST /v1/koresshdelivery/keys/rotate
Authorization: Bearer <governance-key-rotation-token>

{
  "scope": "ALL_HOSTS",
  "cadence_days": 90,
  "previous_host_fingerprint": "sha256:1a2b3c4d5e6f7089a0b1c2d3e4f506172839405a6b7c8d9e0f1a2b3c4d5e6f70",
  "new_host_fingerprint": "sha256:2b3c4d5e6f7089a0b1c2d3e4f506172839405a6b7c8d9e0f1a2b3c4d5e6f7081",
  "quorum_signatures": [
    {"signer_kid": "kid:vault_a", "sig": "bls:0x5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e2f3a4b"},
    {"signer_kid": "kid:vault_b", "sig": "bls:0xa0b1c2d3e4f5061728394a5b6c7d8e9f0a1b2c3d"},
    {"signer_kid": "kid:sovops_a", "sig": "bls:0xe1f2a3b4c5d6e7f8a9b0c1d2e3f405061728394a"}
  ]
}
""",
        ),
        (
            "Delivery replay (CLI)",
            "bash",
            """koresshdelivery replay \\
    --delivery ksd_2026_04_19_008214 \\
    --envelope-hash sha256:4d5e6f7089a0b1c2d3e4f506172839405a6b7c8d9e0f1a2b3c4d5e6f7089a0b1 \\
    --verify-lick \\
    --expect-anchor-triple \\
    --report /var/evidence/koresshdelivery/replay.json
""",
        ),
    ],
}


# ---------------------------------------------------------------------------
# Slug-specific risk seeds (5 per slug, hand-tuned).
# Each tuple: (ordinal, description, inherent_rating, residual_control).
# ---------------------------------------------------------------------------

_RISK_SEEDS: dict[str, list[tuple[int, str, str, str]]] = {
    "koreorch": [
        (
            1,
            "Saga replay divergence from tape",
            "High",
            "DriftObserver re-derives state at checkpoints; divergence freezes the saga and opens a Sentinel incident; residual Low.",
        ),
        (
            2,
            "Compensating inverse missing for an admitted step",
            "High",
            "CompensationRegistry refuses plans with any step lacking a registered inverse; plan admission is quorum-gated; residual Low.",
        ),
        (
            3,
            "Cross-module dispatch storm after backlog",
            "Medium",
            "DispatchFabric retry-bounded and KEDA-scaled on saga queue depth; Sentinel posture enforces corridor-level throttles; residual Low.",
        ),
        (
            4,
            "Sentinel concurrence bypass by runbook override",
            "High",
            "Runbook override requires a higher quorum and Sentinel ticket; override events are evidence-sealed and anchored; residual Low.",
        ),
        (
            5,
            "Terminal-state handoff to PaymentFinality dropped",
            "High",
            "FinalityHandoff is idempotency-keyed on saga UETR and retried under exponential backoff; unhanded terminal states page governance; residual Low.",
        ),
    ],
    "koreglobal": [
        (
            1,
            "Plan composed outside sovereign rate envelope",
            "Catastrophic",
            "BridgeComposer validates every bridge leg against the KoreOracle envelope; out-of-envelope plans refused pre-seal; residual Low.",
        ),
        (
            2,
            "Cross-jurisdiction freeze not honoured",
            "Catastrophic",
            "GlobalService ingests posture on a 60-second cadence; frozen jurisdictions refused at compose; Sentinel escalation on any admission attempt; residual Low.",
        ),
        (
            3,
            "Corridor atlas staleness",
            "High",
            "CorridorAtlas anchored on each governance change and re-synced every 5 minutes; stale atlas fails the admission heartbeat; residual Low.",
        ),
        (
            4,
            "Regulator lens data-leak across jurisdictions",
            "High",
            "RegulatorLens is jurisdiction-scoped with KoreVault-sealed access; cross-lens reads denied at source; residual Low.",
        ),
        (
            5,
            "Plan quorum under-seal",
            "High",
            "PlanQuorumSeal enforces m-of-n threshold before dispatch; under-sealed plans refused; residual Low.",
        ),
    ],
    "korenow": [
        (
            1,
            "Value released before triple-chain anchor",
            "Catastrophic",
            "TripleAnchorGate blocks SPENDABLE transition until KoreChain + BTC + ETH anchor is present; residual Low.",
        ),
        (
            2,
            "Parallel burst breaks per-UETR posting order",
            "High",
            "Parallel-15 workers partitioned by UETR prefix so that per-UETR ordering is preserved; posting composer serialises on UETR; residual Low.",
        ),
        (
            3,
            "SWIFT universal payload rejected by correspondent",
            "High",
            "KoreNowSwiftUniversalSettlementService retries under RTGSConnector handoff with pacs.002 monitoring; unrecoverable rejections escalate to Sentinel; residual Medium.",
        ),
        (
            4,
            "Rail-side surge exceeds corridor window",
            "High",
            "Corridor window guard refuses admission past window close; overflow routed to KoreNext forward window; residual Low.",
        ),
        (
            5,
            "Real-time genesis misconfiguration on fresh corridor",
            "Medium",
            "KoreNowGenesisOrchestrationService applies the liquidity-prime + rail-prime ladder under governance quorum; admission toggle refuses until ladder complete; residual Low.",
        ),
    ],
    "korenext": [
        (
            1,
            "Window release without quorum seal",
            "Catastrophic",
            "ReleaseQuorum refuses release without m-of-n seal; Sentinel escalation on any bypass attempt; residual Low.",
        ),
        (
            2,
            "Forward queue silently re-ordered",
            "Catastrophic",
            "ForwardQueue tape hash-linked and anchored; re-ordering produces a divergent hash and holds the window; residual Low.",
        ),
        (
            3,
            "Cancelled window leaves residual postings",
            "High",
            "RollbackEngine rewinds the queue tape and reverses each admitted posting atomically; residuals page governance; residual Low.",
        ),
        (
            4,
            "Forward quota envelope breach during surge",
            "High",
            "QuotaLimiter hard-stop on envelope breach; governance-review queue for lift; residual Medium.",
        ),
        (
            5,
            "Window-clock drift against corridor policy",
            "Medium",
            "WindowScheduler ties open / close to the NTP-anchored corridor clock; drift beyond tolerance holds the window; residual Low.",
        ),
    ],
    "koreops": [
        (
            1,
            "Runbook invoked without quorum signature set",
            "Catastrophic",
            "RunbookRegistry refuses invocation without a complete quorum envelope; invocation attempts anchored; residual Low.",
        ),
        (
            2,
            "Incident closed without evidence seal",
            "High",
            "IncidentRegistry refuses close without EvidenceSealer completion; audit replay flags any close-without-seal; residual Low.",
        ),
        (
            3,
            "Operator identity binding mismatch",
            "High",
            "Caller KoreID validated against the runbook's authorised signer set; mismatched invocations refused; residual Low.",
        ),
        (
            4,
            "Breach-notification deadline missed",
            "High",
            "DisclosureRouter enforces POPIA / GDPR Art. 33 72-hour clock; deadline approach pages governance; residual Low.",
        ),
        (
            5,
            "Sentinel concurrence stale at runbook invoke",
            "Medium",
            "SentinelGate refreshes posture on invoke and blocks stale posture beyond 30 seconds; residual Low.",
        ),
    ],
    "koretradex": [
        (
            1,
            "Fill outside sovereign rate envelope",
            "Catastrophic",
            "PreTradeGate refuses quotes outside envelope; MatchingEngine references the same envelope at fill; residual Low.",
        ),
        (
            2,
            "Exposure-envelope breach during thin market",
            "Catastrophic",
            "Participant exposure netted continuously; envelope hard-stop at fill; Sentinel escalation on any breach; residual Low.",
        ),
        (
            3,
            "Mutated quote accepted at match",
            "High",
            "QuoteCanonicaliser binds every match to the quote hash; mutated quotes produce a different hash and fail; residual Low.",
        ),
        (
            4,
            "Post-trade anchor lag beyond SLO",
            "High",
            "PostTradeAnchor backlog metric paged on SLO breach; anchor replayable from fill journal; residual Low.",
        ),
        (
            5,
            "MiFID II transaction reporting drift",
            "Medium",
            "RegulatoryGateway composes the post-trade report against the fill journal; reconciliation audit runs daily; residual Low.",
        ),
    ],
    "kores2siban": [
        (
            1,
            "Invalid IBAN dispatched to SWIFT",
            "Catastrophic",
            "IBANValidationService applies MOD-97 and BBAN country format; invalid IBANs refused pre-compose; residual Low.",
        ),
        (
            2,
            "Counterparty onboarding diligence bypass",
            "High",
            "SovereignOnboardingService enforces quorum-signed diligence pack; counterparties without the pack cannot originate; residual Low.",
        ),
        (
            3,
            "UETR lost across MT and MX composition",
            "High",
            "MT103BuilderService threads UETR into field 121; MXComposer threads it into `/MsgId/UETR`; composer refuses payloads without UETR; residual Low.",
        ),
        (
            4,
            "SWIFT dispatch outside scheduled slot",
            "High",
            "SwiftDispatchService refuses dispatch outside the corridor slot; late dispatches roll to the next slot; residual Low.",
        ),
        (
            5,
            "SLA break undetected on thin traffic",
            "Medium",
            "SLAMonitoringService samples at corridor heartbeat cadence and opens a Sentinel ticket on threshold breach; residual Low.",
        ),
    ],
    "koresshdelivery": [
        (
            1,
            "Host key compromise through rotation gap",
            "Catastrophic",
            "KeyCustodian rotates host keys every 90 days under KoreVault custody; emergency rotation path on any compromise signal; residual Low.",
        ),
        (
            2,
            "Delivery acknowledgement forged",
            "High",
            "AcknowledgementReconciler binds each ack to the envelope hash and to the recipient KoreID; forged acks fail the binding; residual Low.",
        ),
        (
            3,
            "Envelope delivered outside retention class",
            "High",
            "RetentionClassifier binds the envelope at compose; early-delete and mis-class moves refused; residual Low.",
        ),
        (
            4,
            "SFTP transport downgrade attempt",
            "High",
            "SftpDispatcher enforces OpenSSH KEX and cipher policy; downgrade attempts refused and logged; residual Low.",
        ),
        (
            5,
            "LICK seal replay across recipients",
            "Medium",
            "LickSealer keys the HMAC on the recipient KoreID; cross-recipient replay produces a different seal and fails; residual Low.",
        ),
    ],
}


# ---------------------------------------------------------------------------
# Slug-specific adjacency seeds (upstream + downstream with reasons).
# ---------------------------------------------------------------------------

_ADJACENCY_SEEDS: dict[str, dict[str, list[tuple[str, str]]]] = {
    "koreorch": {
        "upstream": [
            ("koreid", "Initiator + signer identity"),
            ("lick", "Plan and terminal envelope sealing"),
            ("sentinel", "Posture concurrence on every transition"),
            ("corridormanagement", "Corridor-scope definitions"),
            ("koreoracle", "Reference data for saga conditions"),
        ],
        "downstream": [
            ("koreledger", "Saga step posting"),
            ("paymentfinality", "Terminal-state crystallisation"),
            ("railsync", "UV plane handover on rail legs"),
            ("rtgsconnector", "Central-bank leg dispatch"),
            ("settlementclearing", "Cycle coupling"),
            ("koreaudit", "Saga evidence retention"),
            ("omniview", "Saga-lifecycle dashboards"),
            ("regulatorygateway", "Regulator disclosure on terminal states"),
        ],
    },
    "koreglobal": {
        "upstream": [
            ("koreid", "Participant + signer identity"),
            ("corridormanagement", "Corridor pair definitions"),
            ("koreoracle", "Sovereign rate envelope feed"),
            ("regulatorygateway", "Jurisdictional posture feed"),
            ("sentinel", "Corridor-incident posture"),
        ],
        "downstream": [
            ("fx", "Currency bridging execution"),
            ("rtgsconnector", "Central-bank rail dispatch"),
            ("settlementclearing", "Cross-corridor cycle coupling"),
            ("koreledger", "Plan posting"),
            ("paymentfinality", "Crystallisation handoff"),
            ("omniview", "Corridor atlas dashboards"),
            ("regulatorygateway", "Cross-jurisdiction disclosure lens"),
            ("koreaudit", "Plan evidence retention"),
        ],
    },
    "korenow": {
        "upstream": [
            ("koreid", "Originator + beneficiary identity"),
            ("corridormanagement", "Corridor window + policy"),
            ("koreoracle", "Reference data on composition"),
            ("sentinel", "Posture concurrence on every admission"),
            ("lick", "Envelope sealing on anchored legs"),
        ],
        "downstream": [
            ("koreledger", "Real-time posting"),
            ("rtgsconnector", "SWIFT universal dispatch"),
            ("railsync", "UV plane handover"),
            ("paymentfinality", "Crystallisation handoff"),
            ("korechain", "Triple-chain anchor (KoreChain leg)"),
            ("omniview", "Real-time rail dashboards"),
            ("regulatorygateway", "Regulator disclosure lens"),
            ("sentinel", "Rail-incident escalation"),
        ],
    },
    "korenext": {
        "upstream": [
            ("koreid", "Originator + beneficiary identity"),
            ("corridormanagement", "Window clocks and queue policy"),
            ("lick", "Release envelope sealing"),
            ("sentinel", "Window-incident posture"),
            ("koreoracle", "Forward-rate reference on linked FX legs"),
        ],
        "downstream": [
            ("koreledger", "Release posting"),
            ("rtgsconnector", "Central-bank release dispatch"),
            ("settlementclearing", "Cycle coupling on batch windows"),
            ("paymentfinality", "Crystallisation handoff"),
            ("koreorch", "Saga coupling"),
            ("regulatorygateway", "Forward-settlement disclosure lens"),
            ("omniview", "Forward-queue dashboards"),
            ("koreaudit", "Window evidence retention"),
        ],
    },
    "koreops": {
        "upstream": [
            ("koreid", "Operator + runbook signer identity"),
            ("korepulse", "Signal ingest for incident admission"),
            ("lick", "Runbook and incident envelope sealing"),
            ("sentinel", "Dual-review concurrence on every action"),
            ("corridormanagement", "Corridor scope on incidents"),
        ],
        "downstream": [
            ("koreaudit", "Incident-evidence retention"),
            ("regulatorygateway", "Breach-notification disclosure"),
            ("paymentfinality", "Finality-incident coupling"),
            ("koreorch", "Saga-incident coupling"),
            ("omniview", "Operator dashboards and incident surfaces"),
            ("korechain", "Incident-seal anchor"),
            ("sentinel", "Post-action posture update"),
        ],
    },
    "koretradex": {
        "upstream": [
            ("koreid", "Participant + signer identity"),
            ("koreoracle", "Sovereign rate envelope feed"),
            ("koreexchange", "Order book + depth"),
            ("fx", "Currency-bridge execution on FX fills"),
            ("sentinel", "Incident posture on corridor and instrument"),
        ],
        "downstream": [
            ("koreledger", "Trade posting"),
            ("settlementclearing", "Cycle-close settlement"),
            ("paymentfinality", "Crystallisation handoff"),
            ("korechain", "Post-trade anchor (KoreChain leg)"),
            ("regulatorygateway", "MiFID II / MiFIR transaction reporting"),
            ("omniview", "Trading dashboards"),
            ("koreaudit", "Trade-evidence retention"),
        ],
    },
    "kores2siban": {
        "upstream": [
            ("koreid", "Counterparty + operator identity"),
            ("koreiso20022", "MX composition"),
            ("corridormanagement", "Corridor + SLA definitions"),
            ("sentinel", "Corridor-incident posture"),
            ("lick", "Payload seal on dispatch"),
        ],
        "downstream": [
            ("rtgsconnector", "In-country rail handover on linked RTGS legs"),
            ("railsync", "UV plane handover on confirmation"),
            ("koreledger", "Leg posting"),
            ("paymentfinality", "Crystallisation handoff"),
            ("regulatorygateway", "FATF R.16 disclosure lens"),
            ("omniview", "Correspondent-rail dashboards"),
            ("koreaudit", "Leg-evidence retention"),
        ],
    },
    "koresshdelivery": {
        "upstream": [
            ("koreid", "Recipient + sender identity"),
            ("korevault", "Host and client key custody"),
            ("lick", "Envelope sealing"),
            ("sentinel", "Delivery-incident posture"),
            ("corridormanagement", "Recipient corridor scope"),
        ],
        "downstream": [
            ("koreaudit", "Delivery-evidence retention"),
            ("regulatorygateway", "Regulator-delivery disclosure lens"),
            ("koreorch", "Delivery-saga coupling"),
            ("omniview", "Delivery dashboards"),
            ("korechain", "Delivery anchor (KoreChain leg)"),
            ("korepulse", "Delivery signal bus"),
        ],
    },
}


# ---------------------------------------------------------------------------
# Generator helpers — weave slug-specific seeds into sovereign scaffolding
# ---------------------------------------------------------------------------


def _fmt_services_list(services: list[str], prefix: str) -> str:
    return ", ".join(f"`{prefix}.Module/Services/{s}.cs`" for s in services[:4])


def _build_architecture(slug: str) -> list[tuple[str, str, str]]:
    """Every slug already carries a 10-entry, slug-specific
    architecture in _ARCHITECTURE_SEEDS; this helper just returns it
    so the merge at module level is uniform with the hand-authored
    b3 / extras dicts."""
    return _ARCHITECTURE_SEEDS[slug]


def _build_security(slug: str) -> dict:
    seeds = _SEEDS[slug]
    name = MODULES_W05[slug]["name"]
    primary = seeds["primary_noun"]
    dispatch = seeds["dispatch_surface"]
    corridor = seeds["corridor_surface"]
    threats = [
        (
            "Spoofing",
            f"Fabricated caller identity on the {dispatch} surface",
            f"Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the {name} admission gate and logged with the attempted identity.",
        ),
        (
            "Tampering",
            f"Altered {primary} payload in flight",
            f"Every {primary} carries a canonical SHA-256 hash; the {name} gate refuses payloads whose hash does not match the signed envelope.",
        ),
        (
            "Repudiation",
            f"Counterparty denies a completed {primary}",
            f"Every {primary} is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist.",
        ),
        (
            "Information Disclosure",
            f"Leak of {primary} evidence",
            f"{name} envelopes are sealed by LICK HMAC-SHA256 and scoped to the corridor's retention lens; KoreVault enforces scope and every access is logged.",
        ),
        (
            "Denial of Service",
            f"Flood against the {dispatch} surface",
            f"The {name} admission gate is KEDA-scaled on queue depth; per-corridor and per-caller rate envelopes hold requests past ceiling and escalate to Sentinel on sustained surge.",
        ),
        (
            "Elevation of Privilege",
            f"Attempt to act outside the authorised {corridor} scope",
            f"Corridor, runbook and envelope scope is quorum-provisioned through CorridorManagement and RegulatoryGateway; out-of-scope requests fail pre-flight at the {name} gate.",
        ),
    ]
    crypto = [
        f"LICK HMAC-SHA256 seal on every {primary} envelope",
        "KoreID-bound mutual-TLS 1.3 between the module and every caller, callee and rail endpoint",
        "SHA-256 canonical hash on every payload, anchored on KoreChain + BTC + ETH",
        "Ed25519 signer identities across the quorum signer set (RFC 8032)",
        "BLS threshold signatures on quorum-released envelopes (IETF RFC 9380)",
    ]
    return {
        "threats": threats,
        "crypto": crypto,
        "regulatory": seeds["regulatory"],
    }


def _build_operations(slug: str) -> dict:
    seeds = _SEEDS[slug]
    name = MODULES_W05[slug]["name"]
    primary = seeds["primary_noun"]
    secondary = seeds["secondary_noun"]
    verb = seeds["pulse_verb"]
    metrics = MODULES_W05[slug]["metrics"]
    slo = list(metrics) + [
        (
            f"{name} evidence-seal rate",
            "100%",
            "every terminal state LICK-sealed before close",
        ),
        (
            f"{name} anchor-before-release",
            "100%",
            "no value released without the triple-chain anchor",
        ),
    ]
    runbooks = [
        (
            f"{name} {secondary} stall",
            f"A {secondary} fails to advance within its SLO; the {name} gate holds the {primary}, emits a `{verb}.stall` KorePulse signal and pages the responding operator; the stall is classified and either retried, compensated or escalated.",
        ),
        (
            f"{name} sovereign-incident hold",
            f"Sentinel raises a posture incident on the corridor or participant; the {name} gate holds admission, the {primary} is frozen with evidence intact, and governance clears the posture before resumption.",
        ),
        (
            f"{name} triple-chain anchor lag",
            f"The KoreChain + BTC + ETH anchor backlog exceeds its SLO; the {name} anchor gate blocks release, the anchor pipeline is replayed from the fill journal, and Sentinel opens a ticket if the backlog persists beyond two windows.",
        ),
        (
            f"{name} evidence-seal failure",
            f"The LICK sealer fails to seal a {primary} at close; the {primary} is held open, the LICK secret rotation is checked, and the seal is replayed under a governance-signed override if the root cause is a transient transport fault.",
        ),
    ]
    observability = [
        f"KorePulse signals: `{verb}.admitted`, `{verb}.advanced`, `{verb}.held`, `{verb}.released`, `{verb}.anchored`, `{verb}.closed`.",
        f"Metrics: `{verb}_admit_latency_ms`, `{verb}_advance_latency_ms`, `{verb}_anchor_latency_ms`, `{verb}_hold_count`, `{verb}_close_count`.",
        f"Traces: admit → classify → advance → anchor → close, with the {primary} UETR as the span key.",
        f"Dashboards: {name} Funnel, {name} Corridor Posture, {name} Anchor Health, {name} Evidence Integrity.",
        f"Per-{primary} UETR in structured logs across admission, advance, anchor and close.",
    ]
    evidence = [
        (f"Per-{primary} envelope hash", "Canonical SHA-256 retained on close"),
        (f"Per-{primary} LICK seal", "HMAC-SHA256 seal keyed on the corridor"),
        (f"Per-{primary} anchor triple", "KoreChain + BTC + ETH block heights"),
        (f"Per-{primary} Sentinel concurrence", "Posture snapshot at terminal state"),
    ]
    return {
        "slo": slo,
        "runbooks": runbooks,
        "observability": observability,
        "evidence": evidence,
    }


def _build_interfaces(slug: str) -> list[tuple[str, str, str]]:
    """Hand-curated per-slug; returned straight through so the merge is
    uniform with b3 / extras."""
    return _INTERFACES_SEEDS[slug]


def _build_adjacency(slug: str) -> dict[str, list[tuple[str, str]]]:
    return _ADJACENCY_SEEDS[slug]


def _build_deployment(slug: str) -> dict[str, str]:
    seeds = _SEEDS[slug]
    return {
        "target": f"AKS cluster `akskoreneet` — {slug} namespace",
        "namespace": seeds["namespace"],
        "runtime": f".NET 10 (`{seeds['csproj']}`) + gRPC",
        "image": f"kmsacr.azurecr.io/{slug}:v1.0.0-g{seeds['image_hash']}",
        "replicas": seeds["replicas"],
        "resources": seeds["resources"],
    }


def _build_risk_register(slug: str) -> list[tuple[str, str, str, str]]:
    seeds = _SEEDS[slug]
    prefix = seeds["risk_prefix"]
    rows: list[tuple[str, str, str, str]] = []
    for idx, desc, rating, control in _RISK_SEEDS[slug]:
        rid = f"{prefix}-{idx:02d}"
        rows.append((rid, desc, rating, control))
    return rows


def _build_references(slug: str) -> list[str]:
    seeds = _SEEDS[slug]
    return list(seeds["refs_external"]) + [
        f"KoreNet internal: {r}" for r in seeds["refs_internal"]
    ]


# ---------------------------------------------------------------------------
# Compose the exported W05 dicts by running every slug through the helpers
# ---------------------------------------------------------------------------

ARCHITECTURE_W05: dict[str, list[tuple[str, str, str]]] = {
    slug: _build_architecture(slug) for slug in ORDER_W05
}
SECURITY_W05: dict[str, dict] = {slug: _build_security(slug) for slug in ORDER_W05}
OPERATIONS_W05: dict[str, dict] = {slug: _build_operations(slug) for slug in ORDER_W05}
INTERFACES_W05: dict[str, list[tuple[str, str, str]]] = {
    slug: _build_interfaces(slug) for slug in ORDER_W05
}
ADJACENCY_W05: dict[str, dict[str, list[tuple[str, str]]]] = {
    slug: _build_adjacency(slug) for slug in ORDER_W05
}
DEPLOYMENT_W05: dict[str, dict[str, str]] = {
    slug: _build_deployment(slug) for slug in ORDER_W05
}
RISK_REGISTER_W05: dict[str, list[tuple[str, str, str, str]]] = {
    slug: _build_risk_register(slug) for slug in ORDER_W05
}
REFERENCES_W05: dict[str, list[str]] = {
    slug: _build_references(slug) for slug in ORDER_W05
}
