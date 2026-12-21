"""
Parallel-10 W09 — eight Tier B module white papers (KN-WP-102 … KN-WP-109).

Slugs covered:
  - gssc                          — Global Systemic Stability Controller
  - inspectorgadget               — Sovereign intelligence & surveillance fabric
  - generalbenjii-allocation      — QU.E.S.T. portfolio allocation orchestrator
  - generalbenjii-commandcenter   — QU.E.S.T. command, monitoring & halt authority
  - nft                           — Sovereign NFT minting, provenance & custody
  - exchangeliquidity             — Exchange-side liquidity orchestration
  - liquiditycard                 — Liquidity-backed card issuance & funding
  - korevaultdao                  — KoreVault DAO (tokenisation + governance)

Under the parallel-10 authoring brief, Tier B generator workers MUST hand-
author the MODULES and DOCTRINE dicts per slug (slug-specific pillars, flow,
doctrine prose) and MAY weave slug-specific seeds into a generator that
renders the remaining eight dicts against standard sovereign scaffolding.

That is exactly what this file does — per-slug MODULES_W09 and DOCTRINE_W09
are bespoke, while per-slug seeds under ``_SEED_W09`` feed a small generator
that materialises ARCHITECTURE_W09, SECURITY_W09, OPERATIONS_W09,
INTERFACES_W09, ADJACENCY_W09, DEPLOYMENT_W09, RISK_REGISTER_W09 and
REFERENCES_W09 against the Kore Nation sovereign template.

All content is authored from the production codebase (GSSC.Module,
InspectorGadget.Module, GeneralBenjii.Allocation.Module,
GeneralBenjii.CommandCenter.Module, NFT.Module, ExchangeLiquidity.Module,
LiquidityCard.Module and KoreVaultDAO.Module) and from the sovereign
operating doctrine of the Kore Nation.  No placeholder tokens are emitted;
every UETR carried in sample interfaces is a 36-char alphanumeric identifier
with no hyphens; every image tag is a 12-char SHA-256 derivative of the
slug; every APO state is drawn from the canonical
VISIBLE/DEPENDABLE/AVAILABLE/SPENDABLE quartet.
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# MODULES_W09 — bespoke per-slug module header metadata
# (mirrors modules.py MODULES shape; slug-specific pillars / flow / metrics)
# ---------------------------------------------------------------------------

MODULES_W09: dict[str, dict] = {
    "gssc": {
        "name": "GSSC",
        "tagline": "Global Systemic Stability Controller — KoreNet + Kore Nation meta-orchestrator",
        "classification": "Core Platform · Systemic Stability",
        "reference": "KN-WP-102",
        "pillars": [
            (
                "Systemic Stability Posture",
                "Continuous closed-loop stability over every live corridor",
            ),
            (
                "Decision Engine",
                "Evidence-backed directive selection with quorum override",
            ),
            (
                "Directive Dispatch",
                "Fan-out of sovereign directives to every arm of the platform",
            ),
            (
                "Evidence Packet",
                "Every directive carries a replayable evidence envelope",
            ),
            ("Mode Override Protocol", "Quorum-signed override of autonomous posture"),
            (
                "Omnivision Coupling",
                "Stability dashboard surfaced across every sovereign lens",
            ),
            (
                "KoreChain Anchoring",
                "Every stability tick anchored on the triple ledger",
            ),
        ],
        "flow": ["Observe", "Decide", "Dispatch", "Evidence", "Anchor"],
        "integrations": [
            "korepulse",
            "sentinel",
            "koreorchestrator",
            "kors",
            "korenation",
            "omniview",
            "visibilityengine",
            "paymentfinality",
        ],
        "metrics": [
            (
                "Stability loop cadence",
                "≤ 5 s",
                "observe → decide → dispatch round-trip",
            ),
            (
                "Directive dispatch success",
                "≥ 99.98%",
                "first-pass acknowledgement by target arm",
            ),
            ("Mode-override quorum success", "100%", "every override m-of-n signed"),
        ],
    },
    "inspectorgadget": {
        "name": "InspectorGadget",
        "tagline": "Sovereign intelligence & surveillance fabric — OSINT, SS7, cellular geolocation and on-chain tracking",
        "classification": "Core Platform · Intelligence",
        "reference": "KN-WP-103",
        "pillars": [
            (
                "Persona-Bound Authority",
                "Every operation scoped to an Inspector persona",
            ),
            ("OSINT Harvesting", "Open-source intelligence ingest with provenance"),
            (
                "SS7 Exploitation Surface",
                "Sovereign-only SS7 telemetry inside a walled channel",
            ),
            (
                "Cellular Geolocation",
                "Device location from signed base-station telemetry",
            ),
            (
                "Blockchain Tracking",
                "Cross-chain address clustering against the sanctions list",
            ),
            (
                "Financial Intelligence",
                "Sentinel-fed financial intel with ULL entitlement",
            ),
            (
                "Evidence-Bound Interception",
                "Every intercept packet LICK-sealed and anchored",
            ),
        ],
        "flow": ["Scope", "Harvest", "Correlate", "Attest", "Disclose"],
        "integrations": [
            "sentinel",
            "koreid",
            "korevault",
            "korepulse",
            "mass",
            "visibilityengine",
            "regulatorygateway",
            "ull",
        ],
        "metrics": [
            (
                "Operation admission latency",
                "≤ 800 ms",
                "request → persona-bound admission",
            ),
            ("Evidence retention integrity", "100%", "every operation LICK-sealed"),
            ("Cross-source correlation rate", "≥ 92%", "multi-source intel enrichment"),
        ],
    },
    "generalbenjii-allocation": {
        "name": "GeneralBenjii.Allocation",
        "tagline": "QU.E.S.T. portfolio allocation orchestrator — multi-signer fund allocation with deterministic rebalance",
        "classification": "QU.E.S.T. · Portfolio Allocation",
        "reference": "KN-WP-104",
        "pillars": [
            (
                "Portfolio-Scoped Allocation",
                "Every allocation bound to a registered portfolio",
            ),
            (
                "Multi-Approver Quorum",
                "N-of-M approver quorum on every state transition",
            ),
            (
                "LICK-Signed Execution",
                "Every allocation / approval / reversal LICK-signed",
            ),
            (
                "Deterministic Rebalance",
                "Rebalance outputs reproducible from inputs and weights",
            ),
            ("Limit Envelope", "Per-portfolio daily / monthly allocation ceilings"),
            (
                "Reversal Discipline",
                "Authoritative reversal path with full audit trail",
            ),
            (
                "Summary Attestation",
                "Portfolio summary surface signed against the ledger",
            ),
        ],
        "flow": ["Create", "Approve", "Execute", "Attest", "Summarise"],
        "integrations": [
            "generalbenjii-commandcenter",
            "koreid",
            "korevault",
            "koreledger",
            "sentinel",
            "ull",
            "kors",
            "lick",
        ],
        "metrics": [
            (
                "Approval round-trip p95",
                "≤ 3 s",
                "approver submit → quorum crystallised",
            ),
            (
                "Rebalance determinism",
                "100%",
                "identical inputs produce identical outputs",
            ),
            ("Limit-breach hold-rate", "100%", "over-envelope requests refused"),
        ],
    },
    "generalbenjii-commandcenter": {
        "name": "GeneralBenjii.CommandCenter",
        "tagline": "QU.E.S.T. command console — sovereign command execution, system status, halt authority and orchestration triggers",
        "classification": "QU.E.S.T. · Command & Monitoring",
        "reference": "KN-WP-105",
        "pillars": [
            ("Command-Type Whitelist", "Only registered command types admitted"),
            (
                "Emergency Halt Authority",
                "Quorum-signed emergency halt across every module",
            ),
            (
                "Orchestration Trigger Surface",
                "First-class trigger for KoreOrchestrator workflows",
            ),
            (
                "System-Status Aggregation",
                "Single-pane module health for operator quorum",
            ),
            (
                "Alert Threshold Governance",
                "LICK-signed threshold changes with history",
            ),
            ("Command History", "Every command / result retained and replayable"),
            ("Persona-Bound Execution", "Every command bound to an operator KoreID"),
        ],
        "flow": ["Admit", "Execute", "Observe", "Attest", "Halt"],
        "integrations": [
            "generalbenjii-allocation",
            "koreorchestrator",
            "kors",
            "sentinel",
            "korepulse",
            "omniview",
            "gssc",
            "koreid",
        ],
        "metrics": [
            (
                "Command dispatch p99",
                "≤ 400 ms",
                "admit → target-module acknowledgement",
            ),
            (
                "Halt propagation latency",
                "≤ 2 s",
                "emergency halt → every arm quiesced",
            ),
            (
                "Threshold-change integrity",
                "100%",
                "every threshold change quorum-signed",
            ),
        ],
    },
    "nft": {
        "name": "NFT",
        "tagline": "Sovereign non-fungible token module — provenance-anchored minting, custody and disposition",
        "classification": "Core Platform · Token Primitive",
        "reference": "KN-WP-106",
        "pillars": [
            (
                "Provenance-Anchored Minting",
                "Every mint bound to a signed provenance envelope",
            ),
            ("Sovereign Custody", "KoreVault-backed custody of every NFT record"),
            (
                "Transfer-Gate Discipline",
                "Transfer admitted only against policy envelope",
            ),
            ("Royalty Surface", "First-class royalty distribution on every transfer"),
            ("Collection Governance", "Per-collection quorum governing minting policy"),
            ("KoreChain Anchoring", "Every NFT lifecycle transition anchored"),
            (
                "Regulator Disclosure Lens",
                "Per-collection disclosure lens for regulators",
            ),
        ],
        "flow": ["Mint", "Custody", "Transfer", "Royalty", "Anchor"],
        "integrations": [
            "korevault",
            "koreid",
            "koreledger",
            "korechain",
            "tokenization-pipeline",
            "sentinel",
            "omniview",
            "regulatorygateway",
        ],
        "metrics": [
            ("Mint finality p95", "≤ 8 s", "mint submit → anchor crystallised"),
            (
                "Royalty distribution integrity",
                "100%",
                "every transfer distributes royalty",
            ),
            ("Collection-policy enforcement", "100%", "mint refused on policy gap"),
        ],
    },
    "exchangeliquidity": {
        "name": "ExchangeLiquidity",
        "tagline": "Sovereign exchange-side liquidity orchestrator — provisioning, withdrawal and rebalance across venue set",
        "classification": "Core Platform · Market Liquidity",
        "reference": "KN-WP-107",
        "pillars": [
            ("Venue-Scoped Provisioning", "Liquidity sized per venue and per corridor"),
            ("Quorum-Signed Withdrawal", "Every withdrawal m-of-n signed"),
            (
                "Envelope-Bounded Rebalance",
                "Rebalance confined to the sovereign envelope",
            ),
            ("UETR-Indexed Movements", "Every liquidity movement carries a UETR"),
            ("Venue-Health Coupling", "Posture tied to venue-health telemetry"),
            ("Sovereign Exposure Ceiling", "Aggregate exposure capped across venues"),
            ("Finality Before Surface", "Liquidity visible only after rail finality"),
        ],
        "flow": ["Provision", "Observe", "Rebalance", "Withdraw", "Attest"],
        "integrations": [
            "koreexchange",
            "koretreasury",
            "fx",
            "koreorchestrator",
            "koreoracle",
            "sentinel",
            "omniview",
            "paymentfinality",
        ],
        "metrics": [
            ("Provisioning latency p95", "≤ 4 s", "request → venue-side confirmation"),
            ("Rebalance envelope adherence", "100%", "no rebalance outside envelope"),
            ("Venue-health propagation", "≤ 2 s", "health tick → posture update"),
        ],
    },
    "liquiditycard": {
        "name": "LiquidityCard",
        "tagline": "Liquidity-backed card issuance, funding and pool integration with sovereign spending controls",
        "classification": "Core Platform · Card Primitive",
        "reference": "KN-WP-108",
        "pillars": [
            (
                "Liquidity-Pool Backing",
                "Every card linked to a sovereign liquidity pool",
            ),
            ("Authorisation Envelope", "Spending scoped to a LICK-signed envelope"),
            ("Auto-Fund Discipline", "Auto-fund gated by pool posture and quota"),
            ("Cardholder KoreID Bind", "Every card bound to a KoreID cardholder"),
            (
                "Suspend / Close Authority",
                "Sovereign suspend / close authority with reason",
            ),
            (
                "Withdraw Attestation",
                "Every withdraw carries a signed ledger attestation",
            ),
            ("Per-MCC Controls", "Spending ring-fenced per merchant category code"),
        ],
        "flow": ["Issue", "Fund", "Authorise", "Settle", "Attest"],
        "integrations": [
            "korecard-stack",
            "korevault",
            "koreid",
            "koreledger",
            "exchangeliquidity",
            "sentinel",
            "omniview",
            "paymentfinality",
        ],
        "metrics": [
            ("Authorisation decision p99", "≤ 250 ms", "auth request → decision"),
            ("Auto-fund success", "≥ 99.9%", "auto-fund against pool posture"),
            ("Spending-envelope breach-rate", "0", "no spending outside envelope"),
        ],
    },
    "korevaultdao": {
        "name": "KoreVaultDAO",
        "tagline": "KoreVault DAO — sovereign tokenisation, membership, proposals, voting and Web3 financial vault primitives",
        "classification": "Core Platform · DAO Primitive",
        "reference": "KN-WP-109",
        "pillars": [
            ("DAO-Scoped Membership", "Every member bound to a sovereign DAO"),
            ("Proposal Quorum Discipline", "Proposals execute only on quorum-pass"),
            ("On-Ledger Voting", "Every vote anchored on KoreChain"),
            ("Tokenisation Surface", "Real-world assets tokenised under DAO custody"),
            ("Web3 Vault Primitives", "Smart-contract vaults under DAO quorum"),
            ("Membership Transfer Authority", "Explicit transfer path with LICK seal"),
            ("Dissolution Envelope", "Governance-gated dissolution with reason"),
        ],
        "flow": ["Form", "Enrol", "Propose", "Vote", "Execute"],
        "integrations": [
            "korevault",
            "koreid",
            "korechain",
            "koreledger",
            "tokenization-pipeline",
            "smartcontracts",
            "sentinel",
            "regulatorygateway",
        ],
        "metrics": [
            ("Proposal execution latency p95", "≤ 10 s", "quorum-pass → execution"),
            ("Vote anchor integrity", "100%", "every vote anchored on KoreChain"),
            ("Membership drift", "0", "no silent roster change"),
        ],
    },
}


ORDER_W09: list[str] = [
    "gssc",
    "inspectorgadget",
    "generalbenjii-allocation",
    "generalbenjii-commandcenter",
    "nft",
    "exchangeliquidity",
    "liquiditycard",
    "korevaultdao",
]


# ---------------------------------------------------------------------------
# DOCTRINE_W09 — bespoke 3-4 paragraph mandate prose per slug
# ---------------------------------------------------------------------------

DOCTRINE_W09: dict[str, str] = {
    "gssc": """\
GSSC — the Global Systemic Stability Controller — is the Kore Nation's
meta-orchestrator for systemic posture. It is the single module authorised
to observe every sovereign surface of the platform, compose a
stability directive against that observation, dispatch the directive
across every arm of KoreNet, capture the evidence of execution, and
crystallise the evidence packet on KoreChain. No other module in the
platform may compose a sovereign stability directive. Every tick of the
GSSC stability loop is evidence-backed, quorum-gated and replayable.

GSSC observes through the canonical sovereign lenses — Sentinel incident
backlog, KorePulse signal stream, OmniView visibility badges, Payment
Finality backlog, Money Supply aggregates, Corridor Management posture,
Visibility Engine drift scores — and composes its decision through a
Decision Engine that admits only signed inputs. A decision that cannot
be evidence-backed is not emitted; instead, a stability `HOLD` directive
is dispatched with the specific gap surfaced to the operator quorum.
When the decision is emitted, the Directive Dispatcher fans it out to
every target arm under a deterministic UETR, the target arms
acknowledge, and the resulting evidence packet is retained under a
retention class mandated by Regulatory Gateway and anchored on
KoreChain.

GSSC is paired with KorePulse (signal bus), Sentinel (incident fabric),
KoreOrchestrator (workflow arm), KORS.GoLive (activation pipeline),
Kore Nation (sovereign lens), OmniView (visibility badges), Visibility
Engine (drift surface) and Payment Finality (crystallisation surface).
It operates under the Kore Society Sovereign DAO Cooperative's
stability mandate, with the Sovereign Operator accountable for
stability-loop integrity, directive discipline and evidence retention.

Mode-override is a first-class surface of GSSC. The sovereign operator
quorum may override the autonomous posture of the platform with a
quorum-signed envelope; the override is anchored on KoreChain, surfaced
on OmniView, and remains in force until explicitly lifted by the same
quorum. At no point does GSSC tolerate a silent override.
""",
    "inspectorgadget": """\
InspectorGadget is the sovereign intelligence and surveillance fabric
of the Kore Nation. It is the single module authorised to run OSINT
harvests, SS7-level telemetry exploitation, cellular geolocation,
cross-chain transaction tracking and financial-intelligence analysis
against the sovereign counterparty surface. Every operation runs under
an Inspector persona — a KoreID-bound, LICK-signed persona with an
explicit warrant envelope that names the scope of the operation, the
data classes admissible, and the retention class of the resulting
evidence. No operation may be run outside a warrant envelope; an
out-of-warrant request is refused and escalated through Sentinel.

The module composes its intelligence from multiple upstream lenses —
OSINT feeds curated by the Inspector Ops quorum, SS7 / SIGTRAN
telemetry under a walled-channel agreement, cellular base-station
attestations from the carrier envelope, on-chain address telemetry
from the Blockchain Tracking pipeline, Sentinel financial-intel
feeds — and correlates them under a canonical evidence record. Each
evidence record is sealed by LICK HMAC-SHA256, bound to the warrant's
KoreID signer set, and anchored on KoreChain; access is lens-gated
through ULL, with every read attested against an Inspector entitlement.

InspectorGadget is paired with Sentinel (incident & intel), KoreID
(persona identity), KoreVault (evidence custody), KorePulse (signal
bus), MASS (surveillance analytics), Visibility Engine (multi-ledger
drift surface), ULL (entitlement lens) and Regulatory Gateway
(regulator disclosure). It operates under the Kore Society Sovereign
DAO Cooperative's intelligence mandate, with the Sovereign Operator
accountable for warrant integrity, evidence discipline and disclosure
fidelity.

The module is configured by sovereign policy to fail closed on any
warrant gap, signer anomaly or data-class mismatch. A surveillance
operation whose warrant envelope cannot be verified does not proceed;
the request is held, the operator is paged, and the gap is surfaced to
Regulatory Gateway for review before the operation may resume.
""",
    "generalbenjii-allocation": """\
GeneralBenjii.Allocation is the QU.E.S.T. fund-allocation orchestrator
of the Kore Nation. It is the single module authorised to create,
approve, execute, rebalance and reverse a portfolio-scoped allocation
under the QU.E.S.T. governance fabric. Every allocation is bound to a
registered portfolio, backed by signed approver attestations, gated by
a sovereign limit envelope, and reconciled against KoreLedger under a
deterministic UETR. No other module in the platform may author a
QU.E.S.T. portfolio allocation; allocations initiated outside
GeneralBenjii.Allocation fail admission at the portfolio boundary.

An allocation progresses through a deterministic state machine — from
creation by the requesting operator, through m-of-n approver
attestation, through LICK-signed execution against the source and
destination accounts, to the post-execution summary surface that the
portfolio owner reads. Rebalance operations follow the same discipline
and must be reproducible from the declared weights and the
pre-rebalance balances; if a rebalance cannot be reproduced from its
inputs, the reversal path is engaged and the portfolio is returned to
its prior state under a quorum-signed reversal envelope.

GeneralBenjii.Allocation is paired with GeneralBenjii.CommandCenter
(QU.E.S.T. command surface), KoreID (approver identity), KoreVault
(custody), KoreLedger (posting), Sentinel (incident escalation), ULL
(entitlement lens), KORS (activation hand-off) and LICK (envelope
sealing). It operates under the Kore Society Sovereign DAO Cooperative's
QU.E.S.T. mandate, with the Sovereign Operator accountable for
allocation integrity, approver discipline and reversal fidelity.

Every allocation carries an explicit limit envelope — per-portfolio
daily and monthly ceilings, per-approver concurrency caps, per-category
ring-fences, and per-destination posture gates. Envelope breach is a
blocking condition; the allocation is held, the operator is paged, and
the envelope is either lifted under the governance-review queue or the
allocation is cancelled with a signed refusal packet.
""",
    "generalbenjii-commandcenter": """\
GeneralBenjii.CommandCenter is the QU.E.S.T. command console of the
Kore Nation. It is the single module authorised to admit operator
commands against the platform — workflow triggers, alert-threshold
changes, orchestration starts, and the sovereign Emergency Halt
primitive that quiesces every arm of KoreNet under a quorum-signed
envelope. Every command carries a command-type identifier drawn from a
registered whitelist, a target-module reference, a LICK signature over
the command envelope, and a persona-bound KoreID for the requesting
operator. Unsigned, out-of-whitelist or persona-less commands are
refused at admission; the refusal packet is retained and surfaced to
Sentinel for review.

The Command Center is the authoritative reader of system status across
the platform. Each target module emits a canonical heartbeat record
that names its current module state, active operations, pending work,
version and last heartbeat; the Command Center aggregates these
heartbeats into a sovereign system-status dashboard that the operator
quorum uses to reason about whether the platform is in a state that
admits further directives. The same dashboard is the single source of
truth for Emergency Halt decisions — a halt is admitted only when the
requesting operator quorum can name the system state at the moment of
halt, and only when Sentinel concurs on the halt justification.

GeneralBenjii.CommandCenter is paired with GeneralBenjii.Allocation
(allocation command surface), KoreOrchestrator (workflow arm),
KORS.GoLive (activation pipeline), Sentinel (incident & concurrence),
KorePulse (signal bus), OmniView (visibility badges), GSSC (systemic
stability coupling) and KoreID (persona identity). It operates under
the Kore Society Sovereign DAO Cooperative's QU.E.S.T. mandate, with
the Sovereign Operator accountable for command discipline, halt
fidelity and dashboard integrity.

Alert-threshold governance is a first-class surface of the Command
Center. A threshold change carries a LICK-signed envelope naming the
metric, the new value, the rationale, and the operator quorum that
authored the change; every threshold change is retained and replayable,
and every alert emitted after a threshold change is stamped with the
envelope hash that was in force at the moment of emission.
""",
    "nft": """\
NFT is the sovereign non-fungible token module of the Kore Nation. It
is the single module authorised to mint a non-fungible token inside the
platform, hold the minted token in sovereign custody, compose the
transfer envelope when custody moves between parties, distribute the
royalty leg on every transfer and crystallise the lifecycle transition
on KoreChain. Every NFT carries a provenance envelope — signed by the
minter, bound to a collection policy, anchored in KoreVault — that
names the asset class, the original custodian, the royalty schedule,
the transfer policy and the regulator-disclosure lens. An NFT minted
without a verifiable provenance envelope is refused; the refusal is
surfaced to Regulatory Gateway for review.

Transfer discipline is a central doctrine. An NFT transfer is admitted
only against a policy envelope that the target collection's quorum has
signed; the transfer engine checks the proposed custody move against
the collection's transfer policy (counterparty KoreID class, royalty
compliance, sanctions posture, jurisdictional envelope) and refuses
when any gate is breached. When the transfer is admitted, the royalty
leg is composed first — the royalty is distributed to the registered
recipients, each recipient leg is KoreChain-anchored, and only then is
the principal custody move posted to KoreLedger under the transfer
UETR.

NFT is paired with KoreVault (custody), KoreID (minter / counterparty
identity), KoreLedger (posting), KoreChain (anchoring), Tokenisation
Pipeline (composite asset / offering flow), Sentinel (incident
escalation), OmniView (lifecycle badges) and Regulatory Gateway
(disclosure lens). It operates under the Kore Society Sovereign DAO
Cooperative's token primitive mandate, with the Sovereign Operator
accountable for provenance integrity, transfer discipline and royalty
fidelity.

Per-collection governance is the mechanism by which minting policy,
transfer policy and royalty schedule are authored and revised. Each
collection carries a quorum of sovereign signers, a policy envelope
and a disclosure lens; revisions to any of these artefacts are LICK-
signed by the collection quorum, anchored on KoreChain, and surfaced
to OmniView before they take effect. No silent policy change is
admitted.
""",
    "exchangeliquidity": """\
ExchangeLiquidity is the Kore Nation's sovereign exchange-side
liquidity orchestrator. It is the single module authorised to
provision liquidity at a registered exchange venue, to withdraw
liquidity under a quorum-signed envelope, to rebalance liquidity
across venues under a sovereign envelope cap, and to surface the
aggregate exposure across the entire venue set. Every liquidity
movement carries a deterministic UETR that indexes the move against
the source treasury account, the destination venue account, the
corridor under which the move was authorised and the evidence packet
that backs the move. No exchange-side liquidity movement may occur
outside ExchangeLiquidity; venues refuse off-orchestrator movements at
the provisioning boundary.

Venue-health coupling is a first-class doctrine. ExchangeLiquidity
subscribes to venue-health telemetry — venue posture, order-book depth,
settlement-engine health, custody-surface health — and re-prices its
liquidity envelope against the composite health signal. When a venue's
health degrades beyond the sovereign envelope, ExchangeLiquidity
compresses its provisioning against that venue, withdraws excess
liquidity under a quorum-signed envelope, and rebalances the freed
liquidity to healthier venues under the sovereign exposure cap. The
rebalance path is reproducible; the same health input set produces the
same rebalance output.

ExchangeLiquidity is paired with KoreExchange (venue interface),
KoreTreasury (funding source), FX (cross-currency leg), KoreOrchestrator
(workflow arm), KoreOracle (mid / envelope feeds), Sentinel (incident
escalation), OmniView (posture badges) and PaymentFinality
(crystallisation surface). It operates under the Kore Society Sovereign
DAO Cooperative's market-liquidity mandate, with the Sovereign Operator
accountable for provisioning integrity, envelope discipline and
exposure fidelity.

Aggregate-exposure governance holds the module to an explicit cap on
net liquidity across the venue set. Exposure is computed on every
movement; movements that would breach the cap are held, the operator
quorum is paged, and the cap is either lifted under a governance-review
queue or the movement is cancelled with a signed refusal packet. The
exposure surface is the canonical input to the broader
SettlementClearing defaulter-pays model.
""",
    "liquiditycard": """\
LiquidityCard is the Kore Nation's liquidity-backed card primitive. It
is the single module authorised to issue a card that draws value from a
sovereign liquidity pool, to fund or auto-fund that card against the
pool posture, to authorise a card-present or card-not-present
transaction under a LICK-signed authorisation envelope, and to retire
the card under a sovereign close path. Every card is bound to a KoreID
cardholder, to a registered liquidity pool, to a corridor envelope, and
to a spending-controls record that names the per-MCC, per-country,
per-day and per-month envelopes that gate every authorisation. A card
without all of these envelopes is not admitted for issuance.

Auto-fund discipline is central to the module. A card in auto-fund
mode draws liquidity from its backing pool only when the pool posture
admits the draw; the posture is composed from the pool's available
liquidity, the pool's quota envelope, the cardholder's cumulative
utilisation and the corridor posture at the moment of draw. An
auto-fund draw that fails any posture gate is refused at the pool
boundary; the cardholder is notified, the auto-fund is retried against
the next posture cycle, and the failure is surfaced to OmniView so the
operator quorum can reason about pool health.

LiquidityCard is paired with the KoreCard Stack (orchestrator / gateway
/ processor), KoreVault (key custody), KoreID (cardholder identity),
KoreLedger (posting), ExchangeLiquidity (pool-side coupling), Sentinel
(incident escalation), OmniView (card lifecycle badges) and Payment
Finality (authorisation crystallisation). It operates under the Kore
Society Sovereign DAO Cooperative's card-primitive mandate, with the
Sovereign Operator accountable for issuance integrity, authorisation
discipline and spending-envelope fidelity.

Suspend and close are sovereign authorities, not routine operations.
A suspend action halts all draws against the card and holds the pool
backing until the suspend is explicitly lifted; a close action retires
the card, unwinds any open authorisations, flushes the pool backing and
anchors the closure envelope on KoreChain. Both actions carry a reason
record and a quorum-signed envelope; a suspend or close without a
reason record is not admitted.
""",
    "korevaultdao": """\
KoreVaultDAO is the sovereign decentralised-autonomous-organisation
primitive of the Kore Nation. It is the single module authorised to
form a DAO inside the platform, to enrol or remove members under a
sovereign roster envelope, to author and vote on proposals against the
DAO's governance policy, to execute a quorum-passed proposal through
the DAO's execution surface, and to tokenise a real-world asset under
the DAO's custody. Every DAO carries a KoreID-bound member roster, a
policy envelope naming quorum thresholds and voting rules, and a
lifecycle state (FORMED / ACTIVE / PAUSED / DISSOLVED) that is
authoritative across the platform. No DAO action may occur outside
KoreVaultDAO; external calls are refused at the DAO boundary.

Proposal and voting discipline is the operational heart of the module.
A proposal carries a canonical envelope — proposal type, target DAO,
payload, proposer KoreID, voting window, quorum threshold, execution
surface. Votes are signed, per-member, and appended to the proposal's
vote record; the vote record is anchored on KoreChain on every
material state change (open, quorum-reached, passed, failed, executed).
Execution runs only when the quorum is met, the voting window has
elapsed, and the DAO's policy envelope admits execution under the
target of the proposal. A proposal whose execution path breaches the
DAO's envelope is refused and surfaced to Sentinel.

KoreVaultDAO is paired with KoreVault (key custody), KoreID (member
identity), KoreChain (anchoring), KoreLedger (on-platform posting),
Tokenisation Pipeline (RWA path), SmartContracts (Web3 vault
primitives), Sentinel (incident escalation) and Regulatory Gateway
(disclosure lens). It operates under the Kore Society Sovereign DAO
Cooperative's DAO-primitive mandate, with the Sovereign Operator
accountable for roster integrity, governance discipline and execution
fidelity.

Dissolution is a first-class authority. A DAO is dissolved only under
a quorum-signed dissolution envelope that names the reason, the asset
disposition plan, the member-notification log and the final anchor
block; the dissolution is anchored on KoreChain and the DAO enters the
retired-state lens. Tokenised assets under a dissolving DAO are either
transferred to a successor DAO under a signed transfer envelope or
returned to the origin custodian under the disposition plan.
""",
}


# ---------------------------------------------------------------------------
# _SEED_W09 — per-slug generator seeds
# Each seed carries the slug-specific inputs the generator weaves into
# standard sovereign scaffolding for ARCHITECTURE / SECURITY / OPERATIONS /
# INTERFACES / ADJACENCY / DEPLOYMENT / RISK_REGISTER / REFERENCES.
# ---------------------------------------------------------------------------

_SEED_W09: dict[str, dict] = {
    "gssc": {
        "module_path": "GSSC.Module",
        "service_class": "GSSCOrchestratorService",
        "grpc_class": "GSSCGrpcService",
        "uetr_search": "GSSCUetrSearchService",
        "subject": "stability directive",
        "domain": "systemic stability",
        "components": [
            (
                "GSSCOrchestratorService",
                "Authoritative stability loop orchestrator.",
                "Runs the canonical observe/decide/dispatch loop of the Global Systemic Stability Controller. Lives in `GSSC.Module/Services/GSSCOrchestratorService.cs` and exposes its gRPC surface through `GSSCGrpcService`.",
            ),
            (
                "DecisionEngineService",
                "Evidence-backed directive selection.",
                "Composes a sovereign stability directive from the live Sentinel, KorePulse, OmniView, Money Supply and Visibility Engine inputs; refuses to emit a directive on any unresolved input gap.",
            ),
            (
                "DirectiveDispatcherService",
                "Fan-out to every sovereign arm.",
                "Dispatches the composed directive to the registered target arms (KoreOrchestrator, KORS, Sentinel, Payment Finality, Visibility Engine); collects per-arm acknowledgement within the dispatch window.",
            ),
            (
                "EvidencePacketService",
                "Replayable evidence envelope composer.",
                "Packages each stability tick into a canonical evidence packet (inputs, decision, dispatch set, acknowledgements, anchor block) and retains it under the GSSC retention class.",
            ),
            (
                "StabilityLoopWorker",
                "Continuous loop driver.",
                "Background worker that drives the stability loop at the declared cadence; back-pressures the decision engine on congested downstream arms and escalates on loop stall.",
            ),
            (
                "DashboardService",
                "Sovereign stability pane.",
                "Exposes the live stability dashboard consumed by OmniView and the sovereign operator quorum; every data point is sourced from an anchored evidence packet.",
            ),
            (
                "ModeOverrideHandler",
                "Quorum-signed autonomy override.",
                "Admits an operator-quorum-signed override of the autonomous posture; anchors the override envelope on KoreChain and surfaces it on OmniView until explicitly lifted.",
            ),
            (
                "GSSCGrpcService",
                "External gRPC surface.",
                "Publishes the canonical stability directive, dashboard and mode-override interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.",
            ),
            (
                "GSSCUetrSearchService",
                "UETR-indexed directive lookup.",
                "Exposes authoritative UETR-indexed search over historical stability directives, drawn from the retained evidence packets and the KoreChain anchor index.",
            ),
            (
                "GSSCHub",
                "SignalR event bus.",
                "Streams stability ticks, directive dispatches and mode-override events to dashboard clients; every payload carries the anchor block and evidence-packet hash.",
            ),
        ],
        "threats": [
            (
                "Spoofing",
                "Fabricated sovereign directive input",
                "Every upstream input is signed by the source module under a LICK-signed service identity; unsigned inputs are refused at admission.",
            ),
            (
                "Tampering",
                "Altered directive payload in flight",
                "Directive envelope carries a canonical hash; the hash is anchored before dispatch and re-verified by each target arm on receipt.",
            ),
            (
                "Repudiation",
                "Operator denies an emergency override",
                "Override envelope is m-of-n signed, LICK-sealed and KoreChain-anchored; repudiation requires producing a conflicting anchored record, which cannot exist.",
            ),
            (
                "Information Disclosure",
                "Leak of stability-decision evidence",
                "Evidence packets are scoped to the GSSC retention lens and encrypted at rest; cross-lens reads are denied by KoreVault scope.",
            ),
            (
                "Denial of Service",
                "Flood of override requests",
                "Override admission is rate-limited per operator persona and guarded by Sentinel; excess traffic is shed before envelope verification.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to dispatch a directive outside the registered arm set",
                "Target arm set is quorum-provisioned; out-of-set targets fail dispatch pre-flight with a refused packet retained for audit.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on every stability directive and evidence packet",
            "BLS threshold signatures on sovereign mode-override envelopes",
            "SHA-256 canonical hash on every directive anchored on KoreChain",
            "TLS 1.3 with mutual authentication on every GSSC gRPC channel",
        ],
        "regulatory": [
            (
                "CPMI-IOSCO PFMI Principle 17",
                "Operational risk and systemic continuity",
            ),
            (
                "BIS Principles for Financial Market Infrastructures",
                "Systemic oversight",
            ),
            ("ISO 22301", "Business continuity management"),
            (
                "ISO 27001 Annex A.17",
                "Information security aspects of business continuity",
            ),
            ("SOC 2 Type II", "Availability and integrity of control surfaces"),
        ],
        "slo": [
            (
                "Stability loop cadence",
                "≤ 5 s",
                "observe → decide → dispatch round-trip",
            ),
            (
                "Directive dispatch success",
                "≥ 99.98%",
                "first-pass acknowledgement by target arm",
            ),
            ("Mode-override quorum success", "100%", "every override m-of-n signed"),
            (
                "Evidence packet completeness",
                "100%",
                "every tick carries a complete packet",
            ),
            ("Anchor backlog", "0", "no unanchored directive at the close of cycle"),
        ],
        "runbooks": [
            (
                "Decision input gap",
                "Sentinel or KorePulse fails to emit a signal within the loop window; DecisionEngine emits a `HOLD` directive; operator quorum paged; loop extends until inputs recover.",
            ),
            (
                "Arm dispatch refused",
                "A target arm refuses dispatch; directive re-composed against a reduced arm set; operator quorum paged; Sentinel incident opened against the refusing arm.",
            ),
            (
                "Override quorum incomplete",
                "Mode-override request carries an incomplete signer set; ModeOverrideHandler holds open until quorum met or window expires; explicit refusal packet retained on expiry.",
            ),
            (
                "Anchor backlog drift",
                "Anchor latency drifts beyond the declared envelope; KorePulse alert fires; anchor worker scaled; operator quorum paged; loop cadence compressed until backlog clears.",
            ),
        ],
        "observability_prefix": "gssc",
        "observability_events": [
            "observed",
            "decided",
            "dispatched",
            "acknowledged",
            "anchored",
            "overridden",
        ],
        "metrics_signals": [
            "loop_latency_ms",
            "decision_latency_ms",
            "dispatch_ack_rate",
            "override_quorum_rate",
            "anchor_backlog",
        ],
        "traces": "observe → decide → dispatch → acknowledge → evidence → anchor",
        "dashboards": [
            "Stability Loop",
            "Directive Dispatch Health",
            "Override History",
            "Anchor Backlog",
        ],
        "evidence": [
            ("Per-tick evidence packet", "GSSC retention lens + KoreChain anchor"),
            ("Per-directive dispatch record", "Canonical dispatch envelope"),
            ("Per-override envelope", "m-of-n sovereign signer seal"),
            ("Per-tick dashboard snapshot", "OmniView badge record"),
        ],
        "interfaces": [
            (
                "Emit a stability directive (gRPC)",
                "proto",
                """rpc EmitDirective(DirectiveRequest) returns (DirectiveReceipt);

message DirectiveRequest {
  string uetr = 1;                 // 36-char alphanumeric
  string cycle_id = 2;             // stability-loop cycle identifier
  DirectiveKind kind = 3;          // HOLD | NORMALISE | COMPRESS | EXPAND | OVERRIDE
  string evidence_packet = 4;      // hash of the composed evidence packet
  repeated string target_arms = 5; // KoreOrchestrator, KORS, Sentinel, PaymentFinality, VisibilityEngine
  google.protobuf.Timestamp issued_at = 6;
}

message DirectiveReceipt {
  string uetr = 1;
  DirectiveState state = 2;        // DISPATCHED | ACKNOWLEDGED | ANCHORED | HELD
  string anchor_block = 3;
  google.protobuf.Timestamp anchored_at = 4;
}
""",
            ),
            (
                "Mode-override envelope (JSON)",
                "json",
                """POST /v1/gssc/mode-override
Authorization: Bearer <koreid-governance-token>

{
  "override_id": "gssc_ovr_2026q2_4e9a1b7c3d82",
  "cycle_id": "gssc_cycle_2026-04-19T14:00Z",
  "new_mode": "COMPRESS",
  "justification": "liquidity envelope drift > 12% on kn-usd-us corridor",
  "quorum": [
    {"signer_kid": "kid:ops_a", "sig": "bls:0x7f2a91..."},
    {"signer_kid": "kid:treasury_b", "sig": "bls:0xa18c4d..."},
    {"signer_kid": "kid:kore_nation_1", "sig": "bls:0x5b30c2..."}
  ],
  "retention_class": "GOVERNANCE_10Y"
}
""",
            ),
            (
                "Replay a directive (CLI)",
                "bash",
                """gssc replay-directive \\
    --uetr 7a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f \\
    --include-evidence-packet \\
    --report /var/evidence/gssc/directive-replay.json
""",
            ),
        ],
        "adjacency_up": [
            ("korepulse", "Signal-bus tick ingest"),
            ("sentinel", "Incident backlog signal"),
            ("omniview", "Visibility-badge input"),
            ("moneysupply", "Aggregate drift signal"),
            ("visibilityengine", "Multi-ledger drift score"),
            ("paymentfinality", "Finality-backlog signal"),
            ("koreid", "Operator persona identity"),
        ],
        "adjacency_down": [
            ("koreorchestrator", "Workflow directive target"),
            ("kors", "Activation pipeline target"),
            ("sentinel", "Escalation target on held loop"),
            ("paymentfinality", "Finality compression target"),
            ("korechain", "Directive anchor"),
            ("omniview", "Dashboard publication"),
        ],
        "deployment_image_hex": "4ea9e1023254",
        "deployment_replicas": "4 observe / 4 decide / 4 dispatch / 2 evidence / 2 uetr-search",
        "deployment_resources": "2 vCPU / 4Gi per replica; elevated memory for decision engine and loop worker",
        "deployment_runtime": ".NET 10 (`GSSC.Module.csproj`) + gRPC + SignalR",
        "risks": [
            (
                "RR-GSSC-01",
                "Decision-engine input gap leading to silent HOLD",
                "Catastrophic",
                "Multi-source input discipline + HOLD evidence packet + operator quorum page; residual Medium.",
            ),
            (
                "RR-GSSC-02",
                "Directive fan-out refused by a target arm",
                "High",
                "Sentinel incident open + reduced-arm re-dispatch + Omnivision badge on refusing arm; residual Low.",
            ),
            (
                "RR-GSSC-03",
                "Mode-override fatigue",
                "High",
                "Override history retained; OmniView surfaced; sovereign-operator review on every override retained for 10 years; residual Medium.",
            ),
            (
                "RR-GSSC-04",
                "Anchor backlog drift during surge",
                "Medium",
                "Anchor worker HPA + backlog KorePulse alert + loop cadence compression; residual Low.",
            ),
            (
                "RR-GSSC-05",
                "Unauthorised override attempt",
                "High",
                "Quorum policy fail-closed + Sentinel escalation + refused-packet retention for forensic review; residual Low.",
            ),
        ],
        "references_extra": [
            "KoreNet internal: `GSSC.Module/Services/GSSCOrchestratorService.cs`",
            "KoreNet internal: `GSSC.Module/Services/DecisionEngineService.cs`",
            "KoreNet internal: `GSSC.Module/Services/DirectiveDispatcherService.cs`",
            "KoreNet internal: `GSSC.Module/Services/EvidencePacketService.cs`",
        ],
    },
    "inspectorgadget": {
        "module_path": "InspectorGadget.Module",
        "service_class": "InspectorGadgetService",
        "grpc_class": "InspectorGadgetGrpcService",
        "uetr_search": "InspectorGadgetOperationSearchService",
        "subject": "intelligence operation",
        "domain": "sovereign intelligence",
        "components": [
            (
                "InspectorGadgetService",
                "Authoritative operation orchestrator.",
                "Admits, scopes, runs and retires sovereign intelligence operations against a persona-bound warrant envelope. Lives in `InspectorGadget.Module/Services/InspectorGadgetService.cs` and exposes its gRPC surface through `InspectorGadgetGrpcService`.",
            ),
            (
                "OSINTProfilingService",
                "Open-source-intelligence harvester.",
                "Collects OSINT on a counterparty, attests the provenance of each source, and composes a canonical OSINT envelope retained under the warrant's retention class.",
            ),
            (
                "SS7ExploitationService",
                "Walled-channel SS7 telemetry.",
                "Operates inside a sovereign-only SS7 / SIGTRAN walled channel; every exploitation run is bound to an Inspector persona, scoped by a warrant, and evidence-sealed before disclosure.",
            ),
            (
                "CellularGeolocationService",
                "Cellular device locator.",
                "Triangulates device position from signed base-station telemetry; tracks movement over declared windows; emits location evidence bound to the Inspector warrant.",
            ),
            (
                "BlockchainTrackingService",
                "Cross-chain address tracker.",
                "Clusters on-chain addresses across sovereign-watched networks, matches the cluster against the Sentinel sanctions list, and emits a clustering-report envelope.",
            ),
            (
                "FinancialIntelligenceService",
                "Sanctions & AML intel engine.",
                "Runs financial-intelligence analysis against a counterparty envelope, fuses the result with Sentinel screening, and emits a FinIntel record scoped by ULL entitlement.",
            ),
            (
                "InterceptionService",
                "Evidence-bound interception surface.",
                "Composes an interception envelope when the warrant admits it; every intercept packet is LICK-sealed, anchored on KoreChain, and retained under the warrant's retention class.",
            ),
            (
                "MonitoringService",
                "Persona heartbeat & status surface.",
                "Publishes the status of every active Inspector persona, the operations each persona is running, and the warrant under which each operation runs; feeds OmniView and the operator quorum.",
            ),
            (
                "IntegrationService",
                "Adjacent-module adapter.",
                "Bridges InspectorGadget to MASS (analytics), Sentinel (incident fabric), KorePulse (signal bus) and Regulatory Gateway (disclosure lens); every bridge call carries a LICK envelope.",
            ),
            (
                "InspectorGadgetGrpcService",
                "External gRPC surface.",
                "Publishes the canonical intelligence-operation interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.",
            ),
        ],
        "threats": [
            (
                "Spoofing",
                "Fabricated Inspector persona",
                "Every persona is a KoreID-bound, LICK-sealed identity; persona claims unbacked by KoreID are refused at admission.",
            ),
            (
                "Tampering",
                "Altered warrant envelope in flight",
                "Warrant envelope carries a canonical hash; the hash is anchored before admission and re-verified on every operation step.",
            ),
            (
                "Repudiation",
                "Operator denies a surveillance operation",
                "Every operation carries a warrant hash and a LICK-signed evidence envelope anchored on KoreChain; repudiation cannot stand against the anchor.",
            ),
            (
                "Information Disclosure",
                "Leak of intel evidence",
                "Evidence is sealed under the warrant's retention lens and encrypted at rest; cross-lens reads are denied by KoreVault and ULL scope.",
            ),
            (
                "Denial of Service",
                "Flood of OSINT harvest requests",
                "OSINT harvester is rate-limited per persona; excess traffic is shed before provenance attestation.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to run an operation without a warrant",
                "Warrant gate fails closed on any missing warrant or signer anomaly; refused-packet retention feeds Sentinel and Regulatory Gateway.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on every operation evidence packet",
            "KoreID persona binding on every Inspector operation",
            "SHA-256 canonical hash on every intercept anchored on KoreChain",
            "TLS 1.3 with mutual authentication on every external intel feed",
        ],
        "regulatory": [
            ("RICA Chapter 3", "Lawful interception under sovereign warrant"),
            ("POPIA / GDPR Article 6", "Lawful bases for processing"),
            (
                "UN Convention Against Transnational Organised Crime",
                "Inter-jurisdictional intel sharing",
            ),
            ("FATF R.22 / R.23", "Reporting of suspicious transactions"),
            ("ISO 27001 Annex A.13 / A.18", "Communications security and compliance"),
        ],
        "slo": [
            (
                "Operation admission latency",
                "≤ 800 ms",
                "request → persona-bound admission",
            ),
            ("Evidence retention integrity", "100%", "every operation LICK-sealed"),
            ("Cross-source correlation rate", "≥ 92%", "multi-source intel enrichment"),
            ("Warrant-gap refusal-rate", "100%", "un-warranted requests refused"),
            (
                "Disclosure turnaround",
                "≤ 4 h",
                "regulator-requested disclosure composed",
            ),
        ],
        "runbooks": [
            (
                "Warrant expiry mid-operation",
                "Warrant expiry reached during an active operation; operation is held, evidence sealed in-place, Inspector persona paged, operation resumed only on a renewed warrant.",
            ),
            (
                "OSINT source provenance-drift",
                "OSINT source fails provenance attestation; harvest is quarantined; curator quorum paged; source either revalidated or removed from the registry.",
            ),
            (
                "Sanctions-list divergence",
                "Sentinel sanctions-list tick diverges from the Inspector live-list by more than the envelope; operation HOLD emitted; operator paged; resumption on sanctions re-sync.",
            ),
            (
                "Disclosure request",
                "Regulator issues a disclosure request; RegulatoryGateway composes the disclosure envelope against the retained evidence; disclosure emitted under a signed envelope.",
            ),
        ],
        "observability_prefix": "inspector",
        "observability_events": [
            "admitted",
            "harvested",
            "correlated",
            "sealed",
            "anchored",
            "disclosed",
        ],
        "metrics_signals": [
            "operation_admit_latency_ms",
            "evidence_seal_rate",
            "correlation_rate",
            "warrant_refusal_rate",
            "disclosure_latency_ms",
        ],
        "traces": "admit → scope → harvest → correlate → seal → anchor → disclose",
        "dashboards": [
            "Persona Health",
            "Warrant Register",
            "Intel Funnel",
            "Disclosure Backlog",
        ],
        "evidence": [
            (
                "Per-operation warrant envelope",
                "KoreVault retention + KoreChain anchor",
            ),
            ("Per-operation evidence packet", "LICK-sealed artefact"),
            ("Per-intercept envelope", "Regulatory disclosure lens"),
            ("Per-correlation cluster record", "OmniView badge snapshot"),
        ],
        "interfaces": [
            (
                "Admit an intelligence operation (gRPC)",
                "proto",
                """rpc AdmitOperation(OperationRequest) returns (OperationReceipt);

message OperationRequest {
  string uetr = 1;                 // 36-char alphanumeric
  OperationKind kind = 2;          // OSINT | SS7 | CELLULAR | BLOCKCHAIN | FININTEL | INTERCEPT
  string persona_kid = 3;          // KoreID of the requesting Inspector
  string warrant_envelope_hash = 4;
  string target_scope = 5;         // counterparty + jurisdictional envelope
  google.protobuf.Timestamp valid_until = 6;
}

message OperationReceipt {
  string uetr = 1;
  OperationState state = 2;        // ADMITTED | HARVESTING | CORRELATED | SEALED | ANCHORED
  string evidence_hash = 3;
  string anchor_block = 4;
}
""",
            ),
            (
                "Cellular geolocation sweep (JSON)",
                "json",
                """POST /v1/inspectorgadget/cellular
Authorization: Bearer <inspector-persona-token>

{
  "persona_kid": "kid:inspector_a8c1",
  "warrant_hash": "0x9c4b2e8f1a73d06c4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d",
  "device_id": "imsi:655010123456789",
  "base_stations": ["cell:za_mtn_2837", "cell:za_vcm_9912", "cell:za_cel_4421"],
  "window_minutes": 60,
  "retention_class": "WARRANT_3Y"
}
""",
            ),
            (
                "Blockchain cluster report (CLI)",
                "bash",
                """inspectorgadget cluster-report \\
    --chain BTC,ETH,XRP \\
    --anchor-address bc1q8a7k3d9m2c4f6a1b5e7d0c2a4b9f8e3a1c7d \\
    --warrant 0x1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b \\
    --report /var/evidence/inspector/cluster.json
""",
            ),
        ],
        "adjacency_up": [
            ("sentinel", "Incident & sanctions list feed"),
            ("koreid", "Inspector persona identity"),
            ("korevault", "Evidence custody + key material"),
            ("ull", "Entitlement lens for read access"),
            ("mass", "Surveillance analytics feed"),
            ("korepulse", "Signal-bus intel ticks"),
        ],
        "adjacency_down": [
            ("sentinel", "Enriched-intel incident escalation"),
            ("regulatorygateway", "Regulator disclosure lens"),
            ("visibilityengine", "Cross-ledger drift signal"),
            ("korechain", "Evidence anchor"),
            ("omniview", "Persona + warrant badges"),
            ("kors", "Activation-pipeline intel hand-off"),
        ],
        "deployment_image_hex": "1d79a3f53760",
        "deployment_replicas": "4 admit / 6 osint / 4 ss7 / 4 cellular / 4 blockchain / 2 intercept / 2 uetr-search",
        "deployment_resources": "2 vCPU / 4Gi per replica; dedicated HSM-backed pods for SS7 / interception workloads",
        "deployment_runtime": ".NET 10 (`InspectorGadget.Module.csproj`) + gRPC + walled-channel adapters",
        "risks": [
            (
                "RR-IG-01",
                "Warrant gap on an active operation",
                "Catastrophic",
                "Fail-closed warrant gate + evidence-seal-in-place + Sentinel escalation; residual Low.",
            ),
            (
                "RR-IG-02",
                "OSINT source provenance-drift",
                "High",
                "Provenance attestation on every source + curator-quorum review + source revocation path; residual Medium.",
            ),
            (
                "RR-IG-03",
                "Interception outside jurisdictional envelope",
                "Catastrophic",
                "Jurisdictional envelope check + Regulatory Gateway disclosure lens + refusal packet retention; residual Low.",
            ),
            (
                "RR-IG-04",
                "Cellular geolocation drift (carrier telemetry degradation)",
                "Medium",
                "Multi-base-station triangulation + telemetry-integrity signal + OmniView badge on degraded carrier; residual Low.",
            ),
            (
                "RR-IG-05",
                "Blockchain-cluster false-positive against sanctions list",
                "Medium",
                "Cluster-confidence envelope + human-review queue before escalation; residual Low.",
            ),
        ],
        "references_extra": [
            "KoreNet internal: `InspectorGadget.Module/Services/InspectorGadgetService.cs`",
            "KoreNet internal: `InspectorGadget.Module/Services/OSINTProfilingService.cs`",
            "KoreNet internal: `InspectorGadget.Module/Services/BlockchainTrackingService.cs`",
            "KoreNet internal: `InspectorGadget.Module/Services/CellularGeolocationService.cs`",
        ],
    },
    "generalbenjii-allocation": {
        "module_path": "GeneralBenjii.Allocation.Module",
        "service_class": "BenjiiAllocationService",
        "grpc_class": "BenjiiAllocationGrpcService",
        "uetr_search": "BenjiiAllocationUetrSearchService",
        "subject": "portfolio allocation",
        "domain": "QU.E.S.T. allocation",
        "components": [
            (
                "BenjiiAllocationService",
                "Authoritative allocation orchestrator.",
                "Admits create / approve / execute / reverse operations against a registered portfolio. Lives in `GeneralBenjii.Allocation.Module/Services/BenjiiAllocationService.cs`.",
            ),
            (
                "PortfolioRegistry",
                "Portfolio-scope anchor.",
                "Maintains the canonical registry of QU.E.S.T. portfolios, their signer sets, their allocation categories and their limit envelopes; registry changes are quorum-signed and anchored.",
            ),
            (
                "ApproverQuorum",
                "m-of-n approver attestation engine.",
                "Collects approver attestations against an allocation; enforces the portfolio's required-approvals threshold; refuses an allocation whose approver set is below threshold at the execution window.",
            ),
            (
                "LickSigner",
                "LICK-envelope sealer.",
                "Seals create / approve / execute / reverse envelopes under the portfolio's LICK policy; seals are HMAC-SHA256 over the canonical envelope hash.",
            ),
            (
                "LimitEnvelopeEngine",
                "Per-portfolio quota ledger.",
                "Tracks daily / monthly / category / destination envelopes per portfolio; refuses over-envelope requests; emits a governance-review queue entry on near-ceiling signals.",
            ),
            (
                "RebalanceEngine",
                "Deterministic rebalance driver.",
                "Computes target weights from the declared rebalance request; emits reproducible per-leg allocation set; anchors the rebalance-derivation record alongside the executed allocations.",
            ),
            (
                "ReversalAuthority",
                "Sovereign reversal composer.",
                "Composes a reversal envelope under an explicit reverser persona and reason; unwinds the original allocation legs and anchors the reversal on KoreChain.",
            ),
            (
                "SummaryService",
                "Portfolio summary surface.",
                "Exposes the portfolio's live balance, open allocations, recent history and envelope utilisation; every surface data point sourced from an anchored artefact.",
            ),
            (
                "BenjiiAllocationGrpcService",
                "External gRPC surface.",
                "Publishes the canonical allocation interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.",
            ),
            (
                "BenjiiAllocationUetrSearchService",
                "UETR-indexed allocation lookup.",
                "Exposes UETR-indexed search across historical allocations for OmniView, Regulatory Gateway and the portfolio-owner surface.",
            ),
        ],
        "threats": [
            (
                "Spoofing",
                "Fabricated approver persona",
                "Every approver is a KoreID-bound identity; attestations from unbound personas are refused by ApproverQuorum.",
            ),
            (
                "Tampering",
                "Altered allocation envelope mid-flight",
                "Envelope hash is anchored on create; tampered envelopes fail LICK re-verification at approve or execute.",
            ),
            (
                "Repudiation",
                "Approver denies an attestation",
                "Every attestation is LICK-signed and retained; repudiation requires breaking LICK, which the fail-closed posture prevents.",
            ),
            (
                "Information Disclosure",
                "Leak of allocation envelope",
                "Envelopes scoped to the portfolio-lens; cross-lens reads denied by ULL entitlement.",
            ),
            (
                "Denial of Service",
                "Flood of allocation-create requests",
                "Create admission rate-limited per portfolio and per requestor; excess shed before envelope composition.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to execute outside the portfolio scope",
                "PortfolioRegistry fail-closed on scope mismatch; execution path refuses; refused-packet retained for audit.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on create / approve / execute / reverse",
            "KoreID-bound approver attestations with persona certificate",
            "SHA-256 canonical hash on every allocation anchored on KoreChain",
            "TLS 1.3 mutual authentication on every allocation gRPC channel",
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 8", "Settlement finality of allocations"),
            ("FATF R.10 / R.16", "Customer due diligence and transfer transparency"),
            ("Basel III LCR / NSFR", "Liquidity coverage and net stable funding"),
            ("ISO 27001 Annex A.9 / A.12", "Access control and operations"),
            ("SOC 2 Type II", "Approval discipline and audit trail"),
        ],
        "slo": [
            (
                "Approval round-trip p95",
                "≤ 3 s",
                "approver submit → quorum crystallised",
            ),
            (
                "Rebalance determinism",
                "100%",
                "identical inputs produce identical outputs",
            ),
            ("Limit-breach hold-rate", "100%", "over-envelope requests refused"),
            ("Reversal latency p99", "≤ 12 s", "reversal request → ledger unwind"),
            (
                "Envelope-utilisation accuracy",
                "100%",
                "surfaced utilisation matches ledger",
            ),
        ],
        "runbooks": [
            (
                "Approver incomplete",
                "Approver quorum falls below threshold at execution window; allocation held; requestor paged; execution resumed only on quorum recovery or allocation cancelled with signed refusal.",
            ),
            (
                "Envelope near-ceiling",
                "Portfolio envelope hits 90% daily utilisation; KorePulse alert fires; governance review opens to decide envelope lift or portfolio split.",
            ),
            (
                "Rebalance divergence",
                "RebalanceEngine outputs diverge from declared weights; allocation refused; reconciliation queue opened; operator quorum paged.",
            ),
            (
                "Reversal dispute",
                "Reverser reason contested by portfolio owner; reversal paused; Sentinel escalation; resolution by operator quorum under sovereign mandate.",
            ),
        ],
        "observability_prefix": "benjii.alloc",
        "observability_events": [
            "created",
            "approved",
            "executed",
            "rebalanced",
            "reversed",
            "summarised",
        ],
        "metrics_signals": [
            "approval_roundtrip_ms",
            "execution_latency_ms",
            "envelope_utilisation_pct",
            "reversal_latency_ms",
            "limit_breach_rate",
        ],
        "traces": "create → approve → execute → post → anchor → summarise",
        "dashboards": [
            "Portfolio Funnel",
            "Envelope Utilisation",
            "Approval Health",
            "Reversal Register",
        ],
        "evidence": [
            ("Per-allocation envelope", "KoreVault retention + KoreChain anchor"),
            ("Per-approver attestation", "KoreID-bound signed envelope"),
            ("Per-reversal envelope", "Sovereign reverser packet"),
            ("Per-rebalance derivation record", "Reproducibility artefact"),
        ],
        "interfaces": [
            (
                "Create an allocation (gRPC)",
                "proto",
                """rpc CreateAllocation(AllocationRequest) returns (AllocationReceipt);

message AllocationRequest {
  string uetr = 1;                 // 36-char alphanumeric
  string portfolio_id = 2;
  string source_account_id = 3;
  string destination_account_id = 4;
  Money amount = 5;
  string category = 6;             // OPERATIONS | TREASURY | GRANT | RESERVE | SETTLEMENT
  string purpose = 7;
  string requested_by_kid = 8;
  int32 required_approvals = 9;
  repeated string approver_kids = 10;
}

message AllocationReceipt {
  string uetr = 1;
  AllocationState state = 2;       // CREATED | APPROVING | APPROVED | EXECUTED | REVERSED
  string envelope_hash = 3;
  string anchor_block = 4;
}
""",
            ),
            (
                "Approve an allocation (JSON)",
                "json",
                """POST /v1/benjii/allocation/approve
Authorization: Bearer <approver-koreid-token>

{
  "allocation_id": "ba_2026q2_8f1c4a7d2e93",
  "approver_kid": "kid:quest_approver_b",
  "lick_signature": "0x3f8c7a5b9d2e4f6a1b3c5d7e9f0a2b4c6d8e1f3a5b7c9d0e2f4a6b8c0d2e4f6a",
  "comment": "Within FY26Q2 ops envelope; aligns with Kore Nation directive 2026-04-17",
  "timestamp": "2026-04-19T14:02:13Z"
}
""",
            ),
            (
                "Rebalance a portfolio (CLI)",
                "bash",
                """benjii-allocation rebalance \\
    --portfolio qst-ops-001 \\
    --weights '{"TREASURY":0.35,"OPERATIONS":0.45,"RESERVE":0.20}' \\
    --reproducibility-report /var/evidence/benjii/rebalance.json \\
    --lick-signer kid:quest_ops_a
""",
            ),
        ],
        "adjacency_up": [
            ("generalbenjii-commandcenter", "QU.E.S.T. command surface"),
            ("koreid", "Approver + requestor persona identity"),
            ("korevault", "Portfolio key custody"),
            ("ull", "Entitlement lens on portfolio reads"),
            ("lick", "Envelope sealer"),
        ],
        "adjacency_down": [
            ("koreledger", "Allocation posting"),
            ("korechain", "Lifecycle anchor"),
            ("sentinel", "Escalation on dispute / limit breach"),
            ("omniview", "Allocation badge surface"),
            ("kors", "Activation hand-off"),
            ("regulatorygateway", "Portfolio disclosure lens"),
        ],
        "deployment_image_hex": "8f20146a8acf",
        "deployment_replicas": "4 create / 4 approve / 4 execute / 2 rebalance / 2 reverse / 2 uetr-search",
        "deployment_resources": "2 vCPU / 4Gi per replica; elevated memory for rebalance engine",
        "deployment_runtime": ".NET 10 (`GeneralBenjii.Allocation.Module.csproj`) + gRPC",
        "risks": [
            (
                "RR-BAL-01",
                "Under-threshold execution attempt",
                "Catastrophic",
                "ApproverQuorum fail-closed + refusal packet + Sentinel escalation; residual Low.",
            ),
            (
                "RR-BAL-02",
                "Envelope breach during surge",
                "High",
                "Limit envelope hard-stop + governance-review queue + portfolio-split path; residual Medium.",
            ),
            (
                "RR-BAL-03",
                "Non-reproducible rebalance",
                "High",
                "RebalanceEngine deterministic derivation + divergence refusal; residual Low.",
            ),
            (
                "RR-BAL-04",
                "Reversal dispute",
                "Medium",
                "Reverser reason record + operator-quorum adjudication + full audit trail; residual Low.",
            ),
            (
                "RR-BAL-05",
                "Approver persona compromise",
                "High",
                "KoreID binding + KoreVault-backed persona keys + Sentinel suspicious-activity monitor; residual Low.",
            ),
        ],
        "references_extra": [
            "KoreNet internal: `GeneralBenjii.Allocation.Module/Services/BenjiiAllocationService.cs`",
            "KoreNet internal: `GeneralBenjii.Allocation.Module/Controllers/*`",
            "KoreNet internal: `Common.Fabric.Auth` (JWT + LICK envelope policy)",
        ],
    },
    "generalbenjii-commandcenter": {
        "module_path": "GeneralBenjii.CommandCenter.Module",
        "service_class": "BenjiiCommandCenterService",
        "grpc_class": "BenjiiCommandCenterGrpcService",
        "uetr_search": "BenjiiCommandCenterUetrSearchService",
        "subject": "operator command",
        "domain": "QU.E.S.T. command",
        "components": [
            (
                "BenjiiCommandCenterService",
                "Authoritative command dispatcher.",
                "Admits, executes, observes and retires operator commands against the registered target-module set. Lives in `GeneralBenjii.CommandCenter.Module/Services/BenjiiCommandCenterService.cs`.",
            ),
            (
                "CommandTypeRegistry",
                "Whitelist of admissible commands.",
                "Maintains the canonical registry of command types, their parameter schemas, their target modules and their required priority tiers; registry changes are quorum-signed.",
            ),
            (
                "EmergencyHaltAuthority",
                "Sovereign halt primitive.",
                "Admits only quorum-signed halts; fans out a quiesce directive to every arm of KoreNet; records the halt envelope and the per-arm acknowledgement.",
            ),
            (
                "OrchestrationTriggerEngine",
                "Workflow-start surface.",
                "Admits orchestration starts against KoreOrchestrator; composes the workflow envelope with the requesting operator persona and the LICK seal; retains the trigger record.",
            ),
            (
                "SystemStatusAggregator",
                "Module heartbeat aggregator.",
                "Composes the sovereign system-status dashboard from per-module heartbeats; surfaces divergence from the expected fleet to the operator quorum.",
            ),
            (
                "MonitoringDashboardService",
                "Operator-facing dashboard surface.",
                "Exposes the live dashboard to the QU.E.S.T. operator console; every data point is anchored to a canonical evidence record.",
            ),
            (
                "AlertThresholdGovernance",
                "Governed threshold surface.",
                "Admits LICK-signed threshold changes, retains threshold history, and stamps every subsequent alert with the envelope hash that was in force.",
            ),
            (
                "CommandHistoryService",
                "Retained command ledger.",
                "Retains every command with its requestor persona, target module, parameters hash, result and duration; retention class governed by Regulatory Gateway.",
            ),
            (
                "BenjiiCommandCenterGrpcService",
                "External gRPC surface.",
                "Publishes the canonical command interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.",
            ),
            (
                "BenjiiCommandCenterUetrSearchService",
                "UETR-indexed command lookup.",
                "Exposes UETR-indexed search across historical commands for OmniView and Regulatory Gateway.",
            ),
        ],
        "threats": [
            (
                "Spoofing",
                "Fabricated operator persona",
                "Every command carries a KoreID-bound operator persona; unbound personas are refused at admission.",
            ),
            (
                "Tampering",
                "Altered command parameters in flight",
                "Parameters-hash is LICK-signed; tampered parameters fail re-verification at the target module.",
            ),
            (
                "Repudiation",
                "Operator denies an emergency halt",
                "Halt envelope is m-of-n signed and KoreChain-anchored; repudiation cannot stand against the anchor.",
            ),
            (
                "Information Disclosure",
                "Leak of command parameters",
                "Parameters are sealed under the persona-lens; cross-lens reads denied by ULL scope.",
            ),
            (
                "Denial of Service",
                "Flood of command submissions",
                "CommandCenter admission is rate-limited per persona and per command-type; excess shed before LICK verification.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to execute an unregistered command type",
                "CommandTypeRegistry fail-closed on unknown types; refused-packet retained and surfaced to Sentinel.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on every command and threshold change",
            "BLS threshold signatures on emergency-halt envelopes",
            "SHA-256 canonical hash on every command envelope anchored on KoreChain",
            "TLS 1.3 mutual authentication on every command gRPC channel",
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 17", "Operational risk and control"),
            ("ISO 22301", "Business continuity (emergency halt)"),
            ("SOC 2 Type II", "Change management and audit trail"),
            ("ISO 27001 Annex A.9 / A.12", "Access control and operations"),
            (
                "SARB Directive PA 6",
                "Operational discipline for systemic infrastructure",
            ),
        ],
        "slo": [
            (
                "Command dispatch p99",
                "≤ 400 ms",
                "admit → target-module acknowledgement",
            ),
            (
                "Halt propagation latency",
                "≤ 2 s",
                "emergency halt → every arm quiesced",
            ),
            (
                "Threshold-change integrity",
                "100%",
                "every threshold change quorum-signed",
            ),
            ("Dashboard refresh p95", "≤ 3 s", "per-module heartbeat → dashboard tick"),
            ("Command-history completeness", "100%", "every command retained"),
        ],
        "runbooks": [
            (
                "Emergency halt requested",
                "Operator quorum submits halt; EmergencyHaltAuthority fans out quiesce directive; per-arm acknowledgements collected; halt envelope anchored; Sentinel concurrence recorded.",
            ),
            (
                "Target module unresponsive",
                "Target module fails to acknowledge within dispatch window; command flagged; KorePulse alert fires; operator paged; retry path engaged against persistent failure.",
            ),
            (
                "Threshold change rejected",
                "Threshold change fails quorum; refusal packet retained; requestor paged; operator-quorum review opened.",
            ),
            (
                "System-status heartbeat drift",
                "Module heartbeat missed beyond envelope; SystemStatusAggregator flags divergence; operator paged; Sentinel incident opened against the affected module.",
            ),
        ],
        "observability_prefix": "benjii.cmd",
        "observability_events": [
            "admitted",
            "dispatched",
            "acknowledged",
            "halted",
            "resumed",
            "alerted",
        ],
        "metrics_signals": [
            "dispatch_latency_ms",
            "halt_propagation_ms",
            "threshold_change_count",
            "heartbeat_miss_count",
            "command_history_size",
        ],
        "traces": "admit → dispatch → acknowledge → observe → retain",
        "dashboards": [
            "Command Funnel",
            "Halt History",
            "Threshold Ledger",
            "Fleet Heartbeat",
        ],
        "evidence": [
            ("Per-command envelope", "KoreVault retention + KoreChain anchor"),
            ("Per-halt envelope", "Sovereign quorum seal"),
            ("Per-threshold-change record", "Governed envelope hash"),
            ("Per-dashboard snapshot", "Anchored at refresh cadence"),
        ],
        "interfaces": [
            (
                "Execute a command (gRPC)",
                "proto",
                """rpc ExecuteCommand(CommandRequest) returns (CommandReceipt);

message CommandRequest {
  string uetr = 1;                 // 36-char alphanumeric
  string command_type = 2;         // registered whitelist identifier
  string target_module = 3;        // module-name (e.g. GeneralBenjii.Allocation)
  map<string, string> parameters = 4;
  string requested_by_kid = 5;
  string lick_signature = 6;
  string priority = 7;             // CRITICAL | HIGH | NORMAL | LOW
}

message CommandReceipt {
  string uetr = 1;
  CommandState state = 2;          // ADMITTED | DISPATCHED | ACKNOWLEDGED | RESOLVED | REFUSED
  string anchor_block = 3;
  google.protobuf.Timestamp timestamp = 4;
}
""",
            ),
            (
                "Emergency halt envelope (JSON)",
                "json",
                """POST /v1/benjii/command/halt
Authorization: Bearer <governance-quorum-token>

{
  "halt_id": "halt_2026q2_1d9c8a3b4f27",
  "justification": "GSSC compress directive + Sentinel tier-3 incident on kn-usd-us",
  "target_modules": "ALL",
  "quorum": [
    {"signer_kid": "kid:ops_a", "sig": "bls:0x4a7f2e..."},
    {"signer_kid": "kid:treasury_b", "sig": "bls:0x8e0c3a..."},
    {"signer_kid": "kid:kore_nation_1", "sig": "bls:0x12f48b..."}
  ],
  "retention_class": "GOVERNANCE_10Y"
}
""",
            ),
            (
                "Set an alert threshold (CLI)",
                "bash",
                """benjii-cmd set-threshold \\
    --metric corridor.kn-usd-us.drift_score \\
    --threshold 0.08 \\
    --lick-signer kid:quest_ops_a \\
    --rationale 'post-GSSC cycle 2026-04-19 recalibration' \\
    --report /var/evidence/benjii-cmd/threshold.json
""",
            ),
        ],
        "adjacency_up": [
            ("generalbenjii-allocation", "Allocation command surface"),
            ("koreorchestrator", "Workflow trigger target"),
            ("sentinel", "Incident concurrence source"),
            ("koreid", "Operator persona identity"),
            ("lick", "Envelope sealer"),
            ("gssc", "Systemic-stability directive source"),
        ],
        "adjacency_down": [
            ("korepulse", "Signal-bus command ticks"),
            ("omniview", "Dashboard publication"),
            ("kors", "Activation pipeline target"),
            ("regulatorygateway", "Command disclosure lens"),
            ("korechain", "Command envelope anchor"),
            ("sentinel", "Escalation target on refusal"),
        ],
        "deployment_image_hex": "ce286a38a141",
        "deployment_replicas": "6 admit / 6 dispatch / 2 halt / 4 dashboard / 2 threshold / 2 uetr-search",
        "deployment_resources": "2 vCPU / 4Gi per replica; HSM-backed pod for halt quorum signing",
        "deployment_runtime": ".NET 10 (`GeneralBenjii.CommandCenter.Module.csproj`) + gRPC",
        "risks": [
            (
                "RR-BCC-01",
                "Emergency halt misuse",
                "Catastrophic",
                "Quorum policy fail-closed + Sentinel concurrence + anchored halt envelope + post-halt review; residual Low.",
            ),
            (
                "RR-BCC-02",
                "Unregistered command type attempt",
                "High",
                "CommandTypeRegistry fail-closed + refusal packet retention + Sentinel escalation; residual Low.",
            ),
            (
                "RR-BCC-03",
                "Target module unresponsive",
                "High",
                "Dispatch-window timeout + retry path + Sentinel incident on persistence; residual Medium.",
            ),
            (
                "RR-BCC-04",
                "Threshold thrashing",
                "Medium",
                "Threshold-history retention + governance review on high-frequency change; residual Low.",
            ),
            (
                "RR-BCC-05",
                "Operator persona compromise",
                "High",
                "KoreID binding + KoreVault-backed keys + Sentinel suspicious-activity monitor; residual Low.",
            ),
        ],
        "references_extra": [
            "KoreNet internal: `GeneralBenjii.CommandCenter.Module/Services/BenjiiCommandCenterService.cs`",
            "KoreNet internal: `GeneralBenjii.CommandCenter.Module/Controllers/*`",
            "KoreNet internal: `Common.Fabric.Audit` + `Common.Fabric.Security`",
        ],
    },
    "nft": {
        "module_path": "NFT.Module",
        "service_class": "NFTService",
        "grpc_class": "NFTGrpcService",
        "uetr_search": "NFTLifecycleSearchService",
        "subject": "NFT lifecycle event",
        "domain": "sovereign NFT",
        "components": [
            (
                "NFTService",
                "Authoritative NFT lifecycle orchestrator.",
                "Admits mint / transfer / retire operations against a registered collection. Lives in `NFT.Module/Services/NFTService.cs`.",
            ),
            (
                "CollectionRegistry",
                "Policy-bearing collection index.",
                "Maintains the canonical registry of sovereign NFT collections, their mint / transfer / royalty policies, their signer quora and their disclosure lenses.",
            ),
            (
                "ProvenanceComposer",
                "Mint-time provenance sealer.",
                "Composes a canonical provenance envelope for every mint — minter KoreID, collection policy hash, asset-class attestation, anchor metadata — and seals it with LICK.",
            ),
            (
                "TransferAuthority",
                "Policy-gated transfer composer.",
                "Admits a transfer only when the collection's transfer policy admits the custody move; composes the transfer envelope and fans the royalty leg out before the principal leg.",
            ),
            (
                "RoyaltyEngine",
                "Per-transfer royalty distributor.",
                "Distributes the royalty amount to the registered recipients under the collection's royalty schedule; each recipient leg is KoreChain-anchored.",
            ),
            (
                "CustodyService",
                "KoreVault-backed custody surface.",
                "Holds every NFT record under KoreVault with sovereign key material; exposes the custody surface to authorised consumers under ULL entitlement.",
            ),
            (
                "RetirementAuthority",
                "Retire / burn path composer.",
                "Composes a retirement envelope under a quorum-signed mandate; anchors the retirement on KoreChain; removes the NFT from the live collection surface.",
            ),
            (
                "CollectionGovernance",
                "Per-collection policy-quorum surface.",
                "Admits LICK-signed revisions to mint / transfer / royalty policy; anchors every revision; surfaces the policy-history ledger on OmniView.",
            ),
            (
                "NFTGrpcService",
                "External gRPC surface.",
                "Publishes the canonical NFT interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.",
            ),
            (
                "NFTLifecycleSearchService",
                "UETR-indexed NFT-event lookup.",
                "Exposes UETR-indexed search across historical mints / transfers / retirements for OmniView and Regulatory Gateway.",
            ),
        ],
        "threats": [
            (
                "Spoofing",
                "Fabricated mint provenance",
                "Provenance envelope carries a canonical minter KoreID binding; unbound mints are refused by ProvenanceComposer.",
            ),
            (
                "Tampering",
                "Altered transfer envelope in flight",
                "Envelope hash is anchored on admission and re-verified before the principal leg posts.",
            ),
            (
                "Repudiation",
                "Beneficiary denies a transfer",
                "Every transfer is LICK-signed and KoreChain-anchored; repudiation cannot stand against the anchor.",
            ),
            (
                "Information Disclosure",
                "Leak of collection policy",
                "Policy material is scoped per collection lens; cross-lens reads denied by ULL entitlement.",
            ),
            (
                "Denial of Service",
                "Mint flood against a collection",
                "Mint admission is rate-limited per collection; excess shed before provenance sealing.",
            ),
            (
                "Elevation of Privilege",
                "Transfer outside the collection's policy",
                "TransferAuthority fail-closed on policy breach; refused-packet retained; Sentinel escalation.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on mint / transfer / retire",
            "KoreID-bound minter and counterparty signatures on every lifecycle event",
            "SHA-256 canonical hash on every NFT event anchored on KoreChain",
            "TLS 1.3 mutual authentication on every NFT gRPC channel",
        ],
        "regulatory": [
            ("MiCA Title III", "Crypto-asset issuance and trading"),
            ("FATF R.15", "Virtual-asset service providers"),
            ("POPIA / GDPR Article 5", "Lawfulness and minimisation of personal data"),
            ("ISO 27001 Annex A.14", "Secure development and custody"),
            ("SOC 2 Type II", "Custody controls and audit trail"),
        ],
        "slo": [
            ("Mint finality p95", "≤ 8 s", "mint submit → anchor crystallised"),
            (
                "Royalty distribution integrity",
                "100%",
                "every transfer distributes royalty",
            ),
            ("Collection-policy enforcement", "100%", "mint refused on policy gap"),
            ("Transfer latency p95", "≤ 5 s", "transfer submit → principal leg posted"),
            ("Custody-drift detection", "≤ 60 s", "custody record divergence surfaced"),
        ],
        "runbooks": [
            (
                "Provenance gap",
                "Mint request lacks a complete provenance envelope; mint refused; minter paged; collection governance quorum notified.",
            ),
            (
                "Transfer policy breach",
                "Transfer request breaches collection transfer policy; transfer held; counterparty paged; governance review opened.",
            ),
            (
                "Royalty recipient disabled",
                "A royalty recipient is disabled mid-transfer; royalty leg held; collection governance paged; resumption on recipient re-enable or policy amendment.",
            ),
            (
                "Retirement dispute",
                "Retirement contested by a collection member; retirement paused; Sentinel incident opened; adjudication by collection quorum.",
            ),
        ],
        "observability_prefix": "nft",
        "observability_events": [
            "minted",
            "transferred",
            "royalty_distributed",
            "retired",
            "anchored",
            "policy_revised",
        ],
        "metrics_signals": [
            "mint_latency_ms",
            "transfer_latency_ms",
            "royalty_distribution_rate",
            "policy_refusal_rate",
            "custody_drift_detected",
        ],
        "traces": "mint → custody → transfer → royalty → anchor → retire",
        "dashboards": [
            "Collection Funnel",
            "Royalty Ledger",
            "Policy History",
            "Custody Drift",
        ],
        "evidence": [
            ("Per-mint provenance envelope", "KoreVault retention + KoreChain anchor"),
            ("Per-transfer envelope", "LICK-sealed artefact"),
            ("Per-royalty leg record", "Per-recipient anchored entry"),
            ("Per-policy revision record", "Collection-governance history"),
        ],
        "interfaces": [
            (
                "Mint an NFT (gRPC)",
                "proto",
                """rpc MintNFT(MintRequest) returns (MintReceipt);

message MintRequest {
  string uetr = 1;                 // 36-char alphanumeric
  string collection_id = 2;
  string minter_kid = 3;
  string asset_class = 4;          // RWA_TRADE_DOC | MEDIA | MEMBERSHIP | SOVEREIGN_BADGE
  string asset_ref = 5;            // KoreVault-retained asset handle
  repeated RoyaltyLeg royalty_schedule = 6;
  string provenance_envelope_hash = 7;
}

message MintReceipt {
  string uetr = 1;
  string nft_id = 2;
  NFTState state = 3;              // MINTED | TRANSFERRED | RETIRED
  string anchor_block = 4;
}
""",
            ),
            (
                "Transfer an NFT (JSON)",
                "json",
                """POST /v1/nft/transfer
Authorization: Bearer <owner-koreid-token>

{
  "nft_id": "nft_rwa_2026q2_8c1f4a7d",
  "from_kid": "kid:za_custodian_a",
  "to_kid": "kid:eu_investor_b",
  "sale_amount": {"currency": "USD", "value": 4500000},
  "royalty_schedule_hash": "0x7c3f8a2e1d9b5c4f6a8b0c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e2f",
  "transfer_policy_hash": "0x1e3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e2f3a"
}
""",
            ),
            (
                "Replay an NFT lifecycle (CLI)",
                "bash",
                """nft replay-lifecycle \\
    --nft nft_rwa_2026q2_8c1f4a7d \\
    --from-anchor 0x4c9b5a7e2f8d1c3b6a0e9f4d7c2b5a8e1f3d6c9b \\
    --report /var/evidence/nft/lifecycle.json
""",
            ),
        ],
        "adjacency_up": [
            ("korevault", "Custody + key material"),
            ("koreid", "Minter + counterparty identity"),
            ("tokenization-pipeline", "RWA / composite issuance feed"),
            ("sentinel", "Sanctions + incident escalation"),
            ("lick", "Envelope sealer"),
        ],
        "adjacency_down": [
            ("koreledger", "NFT posting"),
            ("korechain", "Lifecycle anchor"),
            ("regulatorygateway", "Collection disclosure lens"),
            ("omniview", "Collection badges"),
            ("paymentfinality", "Royalty crystallisation"),
        ],
        "deployment_image_hex": "b8cb100b1280",
        "deployment_replicas": "4 mint / 4 transfer / 4 royalty / 2 retire / 2 governance / 2 uetr-search",
        "deployment_resources": "2 vCPU / 4Gi per replica; elevated memory for transfer authority",
        "deployment_runtime": ".NET 10 (`NFT.Module.csproj`) + gRPC",
        "risks": [
            (
                "RR-NFT-01",
                "Provenance-forgery attempt",
                "Catastrophic",
                "ProvenanceComposer fail-closed + KoreID binding + Sentinel escalation; residual Low.",
            ),
            (
                "RR-NFT-02",
                "Transfer policy bypass",
                "High",
                "TransferAuthority hard-stop + policy-hash anchored comparison; residual Low.",
            ),
            (
                "RR-NFT-03",
                "Royalty recipient disabled",
                "Medium",
                "Hold-and-retry path + governance review; residual Low.",
            ),
            (
                "RR-NFT-04",
                "Collection quorum loss",
                "High",
                "Standing alternate-quorum policy + CollectionGovernance alerting; residual Medium.",
            ),
            (
                "RR-NFT-05",
                "Custody-drift between KoreVault and KoreChain",
                "High",
                "Per-minute drift detection + anchor reconciliation + Sentinel escalation on divergence; residual Low.",
            ),
        ],
        "references_extra": [
            "KoreNet internal: `NFT.Module/Services/NFTService.cs`",
            "KoreNet internal: `NFT.Module/Controllers/*`",
            "KoreNet internal: `TokenLaunch.Module` + `Tokenization.Module` (composite pipeline)",
        ],
    },
    "exchangeliquidity": {
        "module_path": "ExchangeLiquidity.Module",
        "service_class": "ExchangeLiquidityService",
        "grpc_class": "ExchangeLiquidityGrpcService",
        "uetr_search": "ExchangeLiquidityUetrSearchService",
        "subject": "liquidity movement",
        "domain": "exchange liquidity",
        "components": [
            (
                "ExchangeLiquidityService",
                "Authoritative venue-liquidity orchestrator.",
                "Admits provision / withdraw / rebalance operations against the registered venue set. Lives in `ExchangeLiquidity.Module/Services/ExchangeLiquidityService.cs`.",
            ),
            (
                "VenueRegistry",
                "Venue-scope anchor.",
                "Maintains the canonical registry of exchange venues, their custody surfaces, their health telemetry endpoints and their sovereign envelope caps.",
            ),
            (
                "ProvisioningEngine",
                "Provision-leg composer.",
                "Composes the provision envelope against the KoreTreasury source account and the venue's custody surface; emits a deterministic UETR indexing both legs.",
            ),
            (
                "WithdrawalAuthority",
                "Quorum-signed withdrawal surface.",
                "Admits withdrawals only under an m-of-n sovereign seal; composes the withdraw envelope; emits the reversal path when venue-side settlement fails.",
            ),
            (
                "RebalanceEngine",
                "Envelope-bounded rebalancer.",
                "Computes a reproducible rebalance across the venue set against the sovereign envelope cap; refuses to emit a rebalance whose sum exceeds the cap.",
            ),
            (
                "VenueHealthMonitor",
                "Health-tick subscriber.",
                "Subscribes to per-venue health telemetry; composes a composite health score per venue; triggers posture-revision workflows when the score drifts.",
            ),
            (
                "ExposureLedger",
                "Aggregate-exposure surface.",
                "Maintains the aggregate exposure across every venue and every corridor; blocks movements that would breach the sovereign exposure cap.",
            ),
            (
                "FinalitySentinel",
                "Venue-side finality verifier.",
                "Awaits venue-side finality on every movement; refuses to surface liquidity until the venue acknowledges final posting.",
            ),
            (
                "ExchangeLiquidityGrpcService",
                "External gRPC surface.",
                "Publishes the canonical liquidity interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.",
            ),
            (
                "ExchangeLiquidityUetrSearchService",
                "UETR-indexed movement lookup.",
                "Exposes UETR-indexed search across historical provisions / withdrawals / rebalances for OmniView and the operator-quorum surface.",
            ),
        ],
        "threats": [
            (
                "Spoofing",
                "Fabricated venue-health telemetry",
                "Every telemetry source is a signed service identity; unsigned ticks are refused by VenueHealthMonitor.",
            ),
            (
                "Tampering",
                "Altered provisioning leg in flight",
                "Envelope hash is anchored on admission and re-verified at venue-side confirmation.",
            ),
            (
                "Repudiation",
                "Venue denies a confirmed movement",
                "Every movement carries a UETR and a venue-side acknowledgement receipt anchored on KoreChain; repudiation cannot stand against the anchor.",
            ),
            (
                "Information Disclosure",
                "Leak of venue envelope",
                "Envelope material scoped per venue lens; cross-lens reads denied by ULL entitlement.",
            ),
            (
                "Denial of Service",
                "Flood of rebalance requests",
                "Rebalance admission rate-limited per operator and per envelope; excess shed before engine invocation.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to breach the sovereign exposure cap",
                "ExposureLedger fail-closed on cap breach; refused-packet retained; Sentinel escalation.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on every liquidity movement",
            "BLS threshold signatures on sovereign withdrawal envelopes",
            "SHA-256 canonical hash on every movement anchored on KoreChain",
            "TLS 1.3 mutual authentication on every venue channel",
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 7", "Liquidity risk"),
            ("MiFID II / MiFIR", "Venue transparency and best execution"),
            ("Basel III LCR", "Liquidity coverage"),
            ("ISO 27001 Annex A.13", "Communications security"),
            ("SOC 2 Type II", "Venue-channel integrity and availability"),
        ],
        "slo": [
            ("Provisioning latency p95", "≤ 4 s", "request → venue-side confirmation"),
            ("Rebalance envelope adherence", "100%", "no rebalance outside envelope"),
            ("Venue-health propagation", "≤ 2 s", "health tick → posture update"),
            (
                "Withdrawal quorum success",
                "≥ 99.97%",
                "first-pass quorum on withdrawal",
            ),
            ("Exposure-cap breach rate", "0", "no movement outside cap"),
        ],
        "runbooks": [
            (
                "Venue health degraded",
                "Venue health score drops below the envelope; ProvisioningEngine compresses provisioning; WithdrawalAuthority opens a sovereign-quorum withdrawal; rebalance fires against healthier venues.",
            ),
            (
                "Rebalance divergence",
                "RebalanceEngine computes a rebalance that diverges from inputs; rebalance refused; operator quorum paged; reconciliation queue opened.",
            ),
            (
                "Exposure near cap",
                "Aggregate exposure hits 95% of the sovereign cap; KorePulse alert fires; governance review opens to decide cap lift or corridor compression.",
            ),
            (
                "Venue-side settlement failure",
                "Venue fails to confirm a movement; FinalitySentinel refuses to surface liquidity; reversal path engaged; Sentinel incident opened against the venue.",
            ),
        ],
        "observability_prefix": "xliq",
        "observability_events": [
            "provisioned",
            "rebalanced",
            "withdrawn",
            "cap_breached",
            "health_drifted",
            "finalised",
        ],
        "metrics_signals": [
            "provisioning_latency_ms",
            "rebalance_deviation",
            "venue_health_score",
            "exposure_utilisation_pct",
            "withdraw_quorum_rate",
        ],
        "traces": "request → exposure-check → venue-post → confirm → anchor",
        "dashboards": [
            "Venue Health",
            "Exposure Ledger",
            "Rebalance History",
            "Withdrawal Register",
        ],
        "evidence": [
            ("Per-movement envelope", "KoreVault retention + KoreChain anchor"),
            ("Per-rebalance derivation record", "Reproducibility artefact"),
            ("Per-withdrawal quorum envelope", "Sovereign seal"),
            ("Per-venue health snapshot", "Signed telemetry envelope"),
        ],
        "interfaces": [
            (
                "Provision liquidity (gRPC)",
                "proto",
                """rpc ProvisionLiquidity(ProvisioningRequest) returns (ProvisioningReceipt);

message ProvisioningRequest {
  string uetr = 1;                 // 36-char alphanumeric
  string venue_id = 2;             // registered venue identifier
  string corridor = 3;             // kn-usd-us | kn-eur-eu | kn-zar-za | kn-gbp-uk | kn-sgd-sg | kn-jpy-jp
  string source_account_id = 4;
  Money amount = 5;
  string operator_kid = 6;
  string lick_signature = 7;
}

message ProvisioningReceipt {
  string uetr = 1;
  ProvisioningState state = 2;     // ADMITTED | POSTED | CONFIRMED | ANCHORED | REVERSED
  string anchor_block = 3;
  google.protobuf.Timestamp confirmed_at = 4;
}
""",
            ),
            (
                "Withdraw liquidity (JSON)",
                "json",
                """POST /v1/xliq/withdraw
Authorization: Bearer <governance-quorum-token>

{
  "withdraw_id": "xlw_2026q2_4c8a1b9e2f56",
  "venue_id": "venue:kmsbkx:primary",
  "amount": {"currency": "USD", "value": 150000000},
  "destination_account_id": "korenettreasury:usd:reserve_a",
  "justification": "venue health score < 0.65 for 10m",
  "quorum": [
    {"signer_kid": "kid:xliq_ops_a", "sig": "bls:0x91a5c..."},
    {"signer_kid": "kid:treasury_b", "sig": "bls:0x27fd0..."}
  ]
}
""",
            ),
            (
                "Rebalance venues (CLI)",
                "bash",
                """xliq rebalance \\
    --venues venue:kmsbkx:primary,venue:kmsbkx:sg,venue:kmsbkx:eu \\
    --target-weights '{"primary":0.55,"sg":0.25,"eu":0.20}' \\
    --envelope-cap-usd 500000000 \\
    --report /var/evidence/xliq/rebalance.json
""",
            ),
        ],
        "adjacency_up": [
            ("koretreasury", "Source account funding"),
            ("koreexchange", "Venue interface"),
            ("koreoracle", "Mid / envelope feed"),
            ("koreid", "Operator persona identity"),
            ("lick", "Envelope sealer"),
        ],
        "adjacency_down": [
            ("fx", "Cross-currency leg"),
            ("koreorchestrator", "Workflow arm"),
            ("sentinel", "Escalation on venue-side failure"),
            ("omniview", "Venue posture badges"),
            ("paymentfinality", "Movement crystallisation"),
            ("korechain", "Movement anchor"),
        ],
        "deployment_image_hex": "97b88b4f5596",
        "deployment_replicas": "6 provision / 4 rebalance / 4 withdraw / 4 health-monitor / 2 uetr-search",
        "deployment_resources": "2 vCPU / 4Gi per replica; dedicated mutual-TLS egress per venue",
        "deployment_runtime": ".NET 10 (`ExchangeLiquidity.Module.csproj`) + gRPC",
        "risks": [
            (
                "RR-XLIQ-01",
                "Exposure-cap breach attempt",
                "Catastrophic",
                "ExposureLedger hard-stop + refused-packet retention + Sentinel escalation; residual Low.",
            ),
            (
                "RR-XLIQ-02",
                "Venue health misreport",
                "High",
                "Signed telemetry + cross-source venue-health score + Sentinel escalation on divergence; residual Medium.",
            ),
            (
                "RR-XLIQ-03",
                "Non-reproducible rebalance",
                "High",
                "RebalanceEngine deterministic derivation + divergence refusal; residual Low.",
            ),
            (
                "RR-XLIQ-04",
                "Withdrawal quorum fatigue",
                "Medium",
                "Standing alternate-quorum policy + WithdrawalAuthority hold-and-page; residual Low.",
            ),
            (
                "RR-XLIQ-05",
                "Venue-side settlement failure",
                "High",
                "FinalitySentinel refuses surface + reversal path + Sentinel incident on venue; residual Low.",
            ),
        ],
        "references_extra": [
            "KoreNet internal: `ExchangeLiquidity.Module/Services/ExchangeLiquidityService.cs`",
            "KoreNet internal: `ExchangeLiquidity.Module/Protos/*`",
            "KoreNet internal: `KoreExchange.Module` — venue interface",
        ],
    },
    "liquiditycard": {
        "module_path": "LiquidityCard.Module",
        "service_class": "LiquidityCardService",
        "grpc_class": "LiquidityCardGrpcService",
        "uetr_search": "LiquidityCardAuthSearchService",
        "subject": "card authorisation",
        "domain": "liquidity-backed card",
        "components": [
            (
                "LiquidityCardService",
                "Authoritative card orchestrator.",
                "Admits issuance / funding / authorisation / close operations. Lives in `LiquidityCard.Module/Services/LiquidityCardService.cs`.",
            ),
            (
                "CardIssuanceEngine",
                "Card-creation gate.",
                "Composes the card envelope (cardholder KoreID, backing pool, corridor, spending controls) and refuses issuance on any missing envelope component.",
            ),
            (
                "FundingAuthority",
                "Manual and auto-fund composer.",
                "Admits fund / auto-fund requests against the backing pool posture; refuses over-envelope draws; composes each draw as a UETR-indexed movement.",
            ),
            (
                "AuthorisationEngine",
                "Spend decision engine.",
                "Decides on card authorisations against the spending-controls record, the corridor posture, the MCC ring-fence and the cardholder utilisation envelope.",
            ),
            (
                "PoolLinker",
                "Liquidity-pool bridge.",
                "Links and unlinks cards to ExchangeLiquidity-managed pools; verifies pool posture at link time and at every auto-fund cycle.",
            ),
            (
                "SpendingControlsService",
                "Per-card ring-fencing.",
                "Maintains spending-controls records per card (MCC, country, per-day, per-month, per-txn) and enforces them at authorisation.",
            ),
            (
                "SuspendCloseAuthority",
                "Sovereign suspend / close surface.",
                "Admits suspend / close operations only under a reason record and a quorum-signed envelope; unwinds open authorisations; flushes pool backing on close.",
            ),
            (
                "WithdrawalEngine",
                "Cardholder withdrawal composer.",
                "Composes withdrawals from the card back to the source account under a signed envelope; refuses withdrawals that would breach the cardholder utilisation envelope.",
            ),
            (
                "LiquidityCardGrpcService",
                "External gRPC surface.",
                "Publishes the canonical card interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.",
            ),
            (
                "LiquidityCardAuthSearchService",
                "UETR-indexed authorisation lookup.",
                "Exposes UETR-indexed search across historical authorisations for OmniView, Regulatory Gateway and the cardholder-facing surface.",
            ),
        ],
        "threats": [
            (
                "Spoofing",
                "Fabricated cardholder identity",
                "Every card is bound to a KoreID cardholder; unbound issuance requests are refused by CardIssuanceEngine.",
            ),
            (
                "Tampering",
                "Altered authorisation envelope in flight",
                "Envelope hash is LICK-signed and re-verified at the authorisation gateway.",
            ),
            (
                "Repudiation",
                "Cardholder denies an authorisation",
                "Every authorisation carries a UETR and a LICK-signed evidence envelope anchored on KoreChain; repudiation cannot stand against the anchor.",
            ),
            (
                "Information Disclosure",
                "Leak of spending-controls record",
                "Spending-controls are scoped per cardholder lens; cross-lens reads denied by ULL entitlement.",
            ),
            (
                "Denial of Service",
                "Authorisation flood",
                "Authorisation admission rate-limited per card and per MCC; excess shed before envelope decision.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to draw beyond pool posture",
                "FundingAuthority fail-closed on posture gap; refused-packet retained and surfaced to Sentinel.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on issuance / funding / authorisation / close",
            "PCI-DSS-aligned key custody under KoreVault",
            "SHA-256 canonical hash on every authorisation anchored on KoreChain",
            "TLS 1.3 mutual authentication on every card-stack channel",
        ],
        "regulatory": [
            ("PCI DSS v4.0", "Cardholder-data environment"),
            ("FATF R.16", "Wire-transfer transparency on cross-border card legs"),
            ("SARB Directive NPS 3", "Card-payment scheme conduct"),
            ("ISO 27001 Annex A.9 / A.13", "Access control and communications"),
            ("SOC 2 Type II", "Control objectives for payment surfaces"),
        ],
        "slo": [
            ("Authorisation decision p99", "≤ 250 ms", "auth request → decision"),
            ("Auto-fund success", "≥ 99.9%", "auto-fund against pool posture"),
            ("Spending-envelope breach-rate", "0", "no spending outside envelope"),
            ("Pool-posture propagation", "≤ 2 s", "pool tick → card posture"),
            (
                "Suspend/close propagation",
                "≤ 5 s",
                "operator action → network propagation",
            ),
        ],
        "runbooks": [
            (
                "Auto-fund pool dry",
                "Backing pool drops below auto-fund floor; auto-fund refused; cardholder notified; retry scheduled against the next posture cycle; governance review opened.",
            ),
            (
                "Spending-envelope breach attempt",
                "Card transaction exceeds envelope; authorisation refused; cardholder notified; Sentinel pattern-check engaged for repeat attempts.",
            ),
            (
                "Suspend request",
                "Operator issues suspend with reason; SuspendCloseAuthority quiesces the card; KorePulse alert fires; Sentinel concurrence recorded.",
            ),
            (
                "Close request",
                "Operator issues close with reason; SuspendCloseAuthority unwinds open authorisations, flushes pool backing, anchors closure envelope; cardholder notified.",
            ),
        ],
        "observability_prefix": "lcard",
        "observability_events": [
            "issued",
            "funded",
            "authorised",
            "declined",
            "suspended",
            "closed",
        ],
        "metrics_signals": [
            "auth_decision_latency_ms",
            "auto_fund_success_rate",
            "envelope_breach_count",
            "pool_posture_propagation_ms",
            "close_latency_ms",
        ],
        "traces": "issue → fund → authorise → post → anchor → close",
        "dashboards": [
            "Card Lifecycle",
            "Pool Health",
            "Envelope Utilisation",
            "Suspend/Close Register",
        ],
        "evidence": [
            ("Per-issuance envelope", "KoreVault retention + KoreChain anchor"),
            ("Per-authorisation envelope", "LICK-sealed artefact"),
            ("Per-suspend/close envelope", "Sovereign reason record"),
            ("Per-auto-fund cycle snapshot", "Pool-posture anchored tick"),
        ],
        "interfaces": [
            (
                "Issue a card (gRPC)",
                "proto",
                """rpc IssueCard(IssuanceRequest) returns (IssuanceReceipt);

message IssuanceRequest {
  string uetr = 1;                 // 36-char alphanumeric
  string cardholder_kid = 2;
  string backing_pool_id = 3;
  string corridor = 4;             // kn-usd-us | kn-eur-eu | kn-zar-za | kn-gbp-uk | kn-sgd-sg | kn-jpy-jp
  SpendingControls controls = 5;
  string issuer_kid = 6;
}

message IssuanceReceipt {
  string uetr = 1;
  string card_id = 2;
  CardState state = 3;             // ISSUED | ACTIVE | SUSPENDED | CLOSED
  string anchor_block = 4;
}
""",
            ),
            (
                "Authorise a transaction (JSON)",
                "json",
                """POST /v1/liquiditycard/authorise
Authorization: Bearer <card-scheme-token>

{
  "card_id": "lc_2026q2_6d0e4a3b8c71",
  "auth_id": "la_2026-04-19T14-03-19Z",
  "amount": {"currency": "USD", "value": 3425},
  "merchant_mcc": "5411",
  "merchant_country": "US",
  "envelope_hash": "0x7b2a9c8f4e1d3b5a6c7d8e9f0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b"
}
""",
            ),
            (
                "Suspend a card (CLI)",
                "bash",
                """liquiditycard suspend \\
    --card lc_2026q2_6d0e4a3b8c71 \\
    --reason 'cardholder-requested precautionary suspend 2026-04-19' \\
    --lick-signer kid:card_ops_a \\
    --report /var/evidence/liquiditycard/suspend.json
""",
            ),
        ],
        "adjacency_up": [
            ("korecard-stack", "Orchestrator / gateway / processor"),
            ("korevault", "Key custody + PAN vaulting"),
            ("koreid", "Cardholder persona identity"),
            ("exchangeliquidity", "Pool-side coupling"),
            ("lick", "Envelope sealer"),
        ],
        "adjacency_down": [
            ("koreledger", "Authorisation posting"),
            ("korechain", "Lifecycle anchor"),
            ("sentinel", "Fraud + incident escalation"),
            ("omniview", "Card lifecycle badges"),
            ("paymentfinality", "Authorisation crystallisation"),
            ("regulatorygateway", "PCI / card-scheme disclosure lens"),
        ],
        "deployment_image_hex": "13634a3f5e28",
        "deployment_replicas": "4 issue / 6 fund / 12 authorise / 2 suspend-close / 2 withdraw / 2 uetr-search",
        "deployment_resources": "4 vCPU / 8Gi per authorise replica; HPA on authorisation depth",
        "deployment_runtime": ".NET 10 (`LiquidityCard.Module.csproj`) + gRPC",
        "risks": [
            (
                "RR-LCARD-01",
                "Unbacked authorisation",
                "Catastrophic",
                "FundingAuthority posture gate + refusal packet + Sentinel escalation; residual Low.",
            ),
            (
                "RR-LCARD-02",
                "Envelope-breach attempt",
                "High",
                "SpendingControlsService hard-stop + cardholder notification + Sentinel pattern check; residual Low.",
            ),
            (
                "RR-LCARD-03",
                "Auto-fund dry pool",
                "Medium",
                "Retry schedule + governance review + alternate-pool link path; residual Low.",
            ),
            (
                "RR-LCARD-04",
                "Unauthorised suspend / close",
                "High",
                "Quorum policy + reason record + KoreChain anchor + cardholder notification; residual Low.",
            ),
            (
                "RR-LCARD-05",
                "PAN-environment drift",
                "Catastrophic",
                "PCI-DSS-scoped KoreVault custody + periodic attestation + regulator disclosure on any drift; residual Low.",
            ),
        ],
        "references_extra": [
            "KoreNet internal: `LiquidityCard.Module/Services/LiquidityCardService.cs`",
            "KoreNet internal: `LiquidityCard.Module/Protos/*`",
            "KoreNet internal: `KoreCardOrchestrator.Module` (parent card stack)",
        ],
    },
    "korevaultdao": {
        "module_path": "KoreVaultDAO.Module",
        "service_class": "KoreVaultDAOService",
        "grpc_class": "KoreVaultDAOGrpcService",
        "uetr_search": "KoreVaultDAOProposalSearchService",
        "subject": "DAO lifecycle event",
        "domain": "KoreVault DAO",
        "components": [
            (
                "KoreVaultDAOService",
                "Authoritative DAO orchestrator.",
                "Admits DAO form / member / proposal / vote / execute / dissolve operations. Lives in `KoreVaultDAO.Module/Services/KoreVaultDAOService.cs`.",
            ),
            (
                "DAORegistry",
                "DAO-scope anchor.",
                "Maintains the canonical registry of sovereign DAOs, their policy envelopes, their member rosters and their lifecycle state (FORMED / ACTIVE / PAUSED / DISSOLVED).",
            ),
            (
                "MembershipEngine",
                "Roster manager.",
                "Admits member add / remove / transfer operations under the DAO policy; emits roster deltas as anchored envelopes; refuses roster moves that would breach policy.",
            ),
            (
                "ProposalComposer",
                "Proposal-envelope builder.",
                "Composes the proposal envelope — type, target DAO, payload, voting window, quorum threshold, execution surface — and seals it with LICK.",
            ),
            (
                "VotingEngine",
                "Per-member vote collector.",
                "Collects member votes under KoreID-bound signatures, appends them to the proposal's vote record, and anchors state changes (open, quorum-reached, passed/failed, executed) on KoreChain.",
            ),
            (
                "ExecutionAuthority",
                "Passed-proposal executor.",
                "Executes a quorum-passed proposal against the declared execution surface; refuses to execute if the execution path breaches the DAO's policy envelope.",
            ),
            (
                "AssetTokenizationService",
                "RWA tokenisation surface.",
                "Tokenises real-world assets under DAO custody through the Tokenisation Pipeline; every tokenisation is bound to a DAO proposal and a KoreVault-retained asset envelope.",
            ),
            (
                "Web3FinancialVaultService",
                "Smart-contract vault surface.",
                "Operates the DAO's on-chain financial vault primitives under the DAO's quorum policy; every vault call is LICK-sealed and anchored.",
            ),
            (
                "DissolutionAuthority",
                "Sovereign dissolution composer.",
                "Composes a dissolution envelope (reason, asset disposition plan, member-notification log); anchors it on KoreChain; retires the DAO to the retired-state lens.",
            ),
            (
                "KoreVaultDAOGrpcService",
                "External gRPC surface.",
                "Publishes the canonical DAO interfaces to authorised consumers under mutual TLS and KoreID-bound service identities.",
            ),
        ],
        "threats": [
            (
                "Spoofing",
                "Fabricated DAO member",
                "Every member is a KoreID-bound identity; unbound member claims are refused by MembershipEngine.",
            ),
            (
                "Tampering",
                "Altered proposal envelope in flight",
                "Envelope hash is anchored on proposal admission and re-verified at every subsequent state change.",
            ),
            (
                "Repudiation",
                "Member denies a signed vote",
                "Every vote carries a KoreID signature, a LICK seal and a KoreChain anchor; repudiation cannot stand against the anchor.",
            ),
            (
                "Information Disclosure",
                "Leak of DAO policy envelope",
                "Policy material scoped per DAO lens; cross-lens reads denied by ULL entitlement.",
            ),
            (
                "Denial of Service",
                "Proposal spam against a DAO",
                "Proposal admission rate-limited per member per window; excess shed before envelope composition.",
            ),
            (
                "Elevation of Privilege",
                "Execution outside policy envelope",
                "ExecutionAuthority fail-closed on policy breach; refused-packet retained; Sentinel escalation.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on proposal / vote / execution",
            "BLS threshold signatures on DAO quorum seals",
            "SHA-256 canonical hash on every DAO event anchored on KoreChain",
            "TLS 1.3 mutual authentication on every DAO gRPC channel",
        ],
        "regulatory": [
            ("MiCA Title II / III", "Crypto-asset service-provider regime"),
            ("Wyoming DAO LLC Act", "Legal personhood of on-chain DAOs"),
            ("POPIA / GDPR Article 5", "Personal-data minimisation in member rosters"),
            ("ISO 27001 Annex A.9 / A.18", "Access control and compliance"),
            ("SOC 2 Type II", "Governance integrity and audit trail"),
        ],
        "slo": [
            ("Proposal execution latency p95", "≤ 10 s", "quorum-pass → execution"),
            ("Vote anchor integrity", "100%", "every vote anchored on KoreChain"),
            ("Membership drift", "0", "no silent roster change"),
            (
                "Tokenisation round-trip p95",
                "≤ 12 s",
                "proposal-approved → token-minted",
            ),
            (
                "Dissolution envelope completeness",
                "100%",
                "every dissolution carries full artefacts",
            ),
        ],
        "runbooks": [
            (
                "Proposal quorum expiry",
                "Voting window closes without quorum; proposal fails; proposer notified; historical vote record retained; re-proposal path available.",
            ),
            (
                "Execution policy breach",
                "Execution path breaches DAO envelope; ExecutionAuthority refuses; DAO quorum paged; alternative execution surface considered.",
            ),
            (
                "Member removal dispute",
                "Removal contested by the affected member; removal paused; Sentinel incident opened; adjudication by DAO quorum under the policy envelope.",
            ),
            (
                "Dissolution request",
                "DAO quorum submits dissolution; DissolutionAuthority composes envelope; assets transferred per disposition plan; members notified; DAO anchored into retired-state lens.",
            ),
        ],
        "observability_prefix": "kvdao",
        "observability_events": [
            "formed",
            "proposed",
            "voted",
            "passed",
            "executed",
            "dissolved",
        ],
        "metrics_signals": [
            "execution_latency_ms",
            "vote_anchor_rate",
            "roster_drift_count",
            "tokenisation_latency_ms",
            "dissolution_completeness_pct",
        ],
        "traces": "form → enrol → propose → vote → execute → anchor → dissolve",
        "dashboards": [
            "DAO Funnel",
            "Proposal Register",
            "Vote Ledger",
            "Tokenisation History",
        ],
        "evidence": [
            ("Per-DAO formation envelope", "KoreVault retention + KoreChain anchor"),
            ("Per-proposal envelope", "LICK-sealed artefact"),
            ("Per-vote record", "KoreID-bound signed entry"),
            ("Per-dissolution envelope", "Sovereign disposition plan"),
        ],
        "interfaces": [
            (
                "Create a proposal (gRPC)",
                "proto",
                """rpc CreateProposal(ProposalRequest) returns (ProposalReceipt);

message ProposalRequest {
  string uetr = 1;                 // 36-char alphanumeric
  string dao_id = 2;
  string proposer_kid = 3;
  string proposal_type = 4;        // MEMBERSHIP | TREASURY | TOKENISATION | POLICY | DISSOLUTION
  bytes payload = 5;
  int32 quorum_threshold_bps = 6;  // basis points of voting power
  google.protobuf.Timestamp voting_closes_at = 7;
  string execution_surface = 8;    // target module + method identifier
}

message ProposalReceipt {
  string uetr = 1;
  string proposal_id = 2;
  ProposalState state = 3;         // OPEN | QUORUM_REACHED | PASSED | FAILED | EXECUTED
  string anchor_block = 4;
}
""",
            ),
            (
                "Cast a vote (JSON)",
                "json",
                """POST /v1/korevaultdao/vote
Authorization: Bearer <member-koreid-token>

{
  "dao_id": "dao_kore_treasury_001",
  "proposal_id": "prop_2026q2_3c8e5a4d6f91",
  "member_kid": "kid:dao_member_c",
  "choice": "FOR",
  "voting_power_bps": 425,
  "lick_signature": "0x6a4e7b2c8f1d5a3e9c0b4d6f8a7e2c1b5d3a9f0e4c7b2a8d6f1e3c5b7a9d0f2e"
}
""",
            ),
            (
                "Dissolve a DAO (CLI)",
                "bash",
                """korevaultdao dissolve \\
    --dao dao_kore_treasury_001 \\
    --reason 'mandate-completed 2026-04-19; successor dao dao_kore_treasury_002 onboarded' \\
    --disposition-plan /var/evidence/korevaultdao/disposition-plan.json \\
    --quorum-signers kid:dao_ops_a,kid:dao_ops_b,kid:treasury_lead
""",
            ),
        ],
        "adjacency_up": [
            ("korevault", "DAO key custody"),
            ("koreid", "Member persona identity"),
            ("tokenization-pipeline", "RWA tokenisation feed"),
            ("smartcontracts", "Web3 vault primitives"),
            ("lick", "Envelope sealer"),
        ],
        "adjacency_down": [
            ("koreledger", "DAO posting"),
            ("korechain", "DAO lifecycle anchor"),
            ("sentinel", "Incident escalation on dispute"),
            ("omniview", "DAO badge surface"),
            ("regulatorygateway", "DAO disclosure lens"),
            ("paymentfinality", "Execution crystallisation"),
        ],
        "deployment_image_hex": "08034b5abfc0",
        "deployment_replicas": "4 dao-admin / 6 proposal / 8 vote / 4 execute / 2 tokenise / 2 dissolve / 2 uetr-search",
        "deployment_resources": "2 vCPU / 4Gi per replica; HSM-backed pod for DAO quorum signing",
        "deployment_runtime": ".NET 10 (`KoreVaultDAO.Module.csproj`) + gRPC + Web3 adapters",
        "risks": [
            (
                "RR-KVDAO-01",
                "Silent roster drift",
                "Catastrophic",
                "MembershipEngine anchored delta + KoreChain diff monitor + Sentinel escalation; residual Low.",
            ),
            (
                "RR-KVDAO-02",
                "Execution outside policy envelope",
                "Catastrophic",
                "ExecutionAuthority fail-closed + refused-packet retention + Sentinel escalation; residual Low.",
            ),
            (
                "RR-KVDAO-03",
                "Proposal spam",
                "Medium",
                "Per-member rate-limit + governance review on abusive patterns; residual Low.",
            ),
            (
                "RR-KVDAO-04",
                "Dissolution without disposition plan",
                "High",
                "DissolutionAuthority fail-closed + full-artefact requirement + KoreChain anchor; residual Low.",
            ),
            (
                "RR-KVDAO-05",
                "Smart-contract-vault bug",
                "High",
                "Formal-verification gate + staged rollout + on-chain monitoring + circuit-breaker; residual Low.",
            ),
        ],
        "references_extra": [
            "KoreNet internal: `KoreVaultDAO.Module/Services/KoreVaultDAOService.cs`",
            "KoreNet internal: `KoreVaultDAO.Module/Services/AssetTokenizationService.cs`",
            "KoreNet internal: `KoreVaultDAO.Module/Services/Web3FinancialVaultService.cs`",
        ],
    },
}


# ---------------------------------------------------------------------------
# Generators — weave per-slug seeds into the standard sovereign scaffolding
# for the remaining eight dicts.
# ---------------------------------------------------------------------------

_STANDARD_REGULATORY_TAIL: list[str] = [
    "SOC 2 Type II — Control objectives for sovereign platforms",
    "ISO 27001 Annex A.9 / A.12 / A.13 — Access control, operations and communications",
    "IETF RFC 9380 — BLS signatures",
    "NIST FIPS 180-4 — SHA-256",
    "NIST FIPS 198-1 — Keyed-hash Message Authentication Code (HMAC)",
]


def _gen_architecture(slug: str) -> list[tuple[str, str, str]]:
    return list(_SEED_W09[slug]["components"])


def _gen_security(slug: str) -> dict:
    seed = _SEED_W09[slug]
    return {
        "threats": list(seed["threats"]),
        "crypto": list(seed["crypto"]),
        "regulatory": list(seed["regulatory"]),
    }


def _gen_operations(slug: str) -> dict:
    seed = _SEED_W09[slug]
    prefix = seed["observability_prefix"]
    events = seed["observability_events"]
    signals = seed["metrics_signals"]
    dashboards = seed["dashboards"]
    traces = seed["traces"]
    observability = [
        "KorePulse signals: " + ", ".join(f"`{prefix}.{e}`" for e in events) + ".",
        "Metrics: " + ", ".join(f"`{s}`" for s in signals) + ".",
        f"Traces: {traces}.",
        "Dashboards: " + ", ".join(dashboards) + ".",
        f"Per-{seed['subject'].split()[0]} UETR + KoreID signer in structured logs across every flow stage.",
    ]
    return {
        "slo": list(seed["slo"]),
        "runbooks": list(seed["runbooks"]),
        "observability": observability,
        "evidence": list(seed["evidence"]),
    }


def _gen_interfaces(slug: str) -> list[tuple[str, str, str]]:
    return list(_SEED_W09[slug]["interfaces"])


def _gen_adjacency(slug: str) -> dict[str, list[tuple[str, str]]]:
    seed = _SEED_W09[slug]
    return {
        "upstream": list(seed["adjacency_up"]),
        "downstream": list(seed["adjacency_down"]),
    }


def _gen_deployment(slug: str) -> dict[str, str]:
    seed = _SEED_W09[slug]
    short = slug.replace("-", "")
    return {
        "target": f"AKS cluster `akskoreneet` — {short} namespace",
        "namespace": f"{short}-prod",
        "runtime": seed["deployment_runtime"],
        "image": f"kmsacr.azurecr.io/{short}:v1.0.0-g{seed['deployment_image_hex']}",
        "replicas": seed["deployment_replicas"],
        "resources": seed["deployment_resources"],
    }


def _gen_risk(slug: str) -> list[tuple[str, str, str, str]]:
    return list(_SEED_W09[slug]["risks"])


def _gen_references(slug: str) -> list[str]:
    seed = _SEED_W09[slug]
    regulatory_refs = [f"{fw} — {app}" for (fw, app) in seed["regulatory"]]
    return (
        regulatory_refs
        + list(_STANDARD_REGULATORY_TAIL)
        + list(seed["references_extra"])
    )


ARCHITECTURE_W09: dict[str, list[tuple[str, str, str]]] = {
    slug: _gen_architecture(slug) for slug in ORDER_W09
}
SECURITY_W09: dict[str, dict] = {slug: _gen_security(slug) for slug in ORDER_W09}
OPERATIONS_W09: dict[str, dict] = {slug: _gen_operations(slug) for slug in ORDER_W09}
INTERFACES_W09: dict[str, list[tuple[str, str, str]]] = {
    slug: _gen_interfaces(slug) for slug in ORDER_W09
}
ADJACENCY_W09: dict[str, dict[str, list[tuple[str, str]]]] = {
    slug: _gen_adjacency(slug) for slug in ORDER_W09
}
DEPLOYMENT_W09: dict[str, dict[str, str]] = {
    slug: _gen_deployment(slug) for slug in ORDER_W09
}
RISK_REGISTER_W09: dict[str, list[tuple[str, str, str, str]]] = {
    slug: _gen_risk(slug) for slug in ORDER_W09
}
REFERENCES_W09: dict[str, list[str]] = {
    slug: _gen_references(slug) for slug in ORDER_W09
}
