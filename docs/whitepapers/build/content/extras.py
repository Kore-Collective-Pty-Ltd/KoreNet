"""
Extra per-module white-paper content beyond the original 26-module pack.

Each of the dicts below mirrors the shape of the equivalent dict in the
sibling content/ files (doctrine.py, architecture.py, security.py,
operations.py, interfaces.py, appendices.py) and in ../modules.py. At
import time, expand.py merges these into the main dictionaries so the
existing rendering pipeline can produce a sovereign-grade paper for each
additional module with zero bespoke changes to the rendering code itself.

All content is authored from the production codebase:
  - KoreLedger.Module / KoreReconcile.Module / RailSync.Module
  - Stablecoin.Module / KoreSwiftNet.Module / KoreExchange.Module
  - DeadManSwitch.Module / BlockchainMonitor.Module
  - KoreISO20022.Module / KoreAudit.Module
and the sovereign operating doctrine of the Kore Nation.
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# modules.py MODULES entries
# ---------------------------------------------------------------------------

MODULES_EXTRA: dict[str, dict] = {
    "koreledger": {
        "name": "KoreLedger",
        "tagline": "Sovereign authoritative ledger with dual-entry discipline and forward-chained postings",
        "classification": "Core Platform · Ledger Stack",
        "reference": "KN-WP-027",
        "pillars": [
            ("Kore-Authoritative", "Balance of record for every posting"),
            ("Dual-Entry Discipline", "Debit and credit paired by transfer"),
            ("Forward-Chained", "SHA-256 hash-link across every posting"),
            ("KoreChain-Anchored", "Every leaf anchored within finality window"),
            ("UETR-Indexed", "Deterministic lookup by UETR / PID / KoreID"),
            ("Deterministic Replay", "Replay from genesis on demand"),
        ],
        "flow": ["Accept", "Post", "Hash-Link", "Anchor", "Attest"],
        "integrations": [
            "korenet-api",
            "korevault",
            "korechain",
            "koreorchestrator",
            "omniview",
            "sentinel",
            "lick",
        ],
        "metrics": [
            ("Posting latency", "≤ 250 ms p99", "accept-to-anchor"),
            ("Hash-chain integrity", "100%", "every leaf forward-linked"),
            ("Replay time", "≤ 4 h", "from genesis to current epoch"),
        ],
    },
    "korereconcile": {
        "name": "KoreReconcile",
        "tagline": "Five-layer reconciliation engine with drift scoring and break workflow",
        "classification": "Core Platform · Reconciliation",
        "reference": "KN-WP-028",
        "pillars": [
            ("Five-Layer Compare", "Core · Kore · Chain · Mirror · UV"),
            ("Drift Score", "Continuous divergence metric per corridor"),
            ("Break Workflow", "Structured exception lifecycle"),
            ("Match Engine", "UETR · amount · value-date · correspondent"),
            ("Evidence Envelope", "Every break backed by signed proof"),
            ("KoreChain-Anchored Closure", "Every resolved break anchored"),
        ],
        "flow": ["Extract", "Match", "Score", "Resolve", "Anchor"],
        "integrations": [
            "koreledger",
            "korechain",
            "omniview",
            "sentinel",
            "korepulse",
            "korevault",
        ],
        "metrics": [
            ("Drift tolerance", "≤ 0.05%", "steady-state layer divergence"),
            ("Break MTTR", "≤ 30 min p95", "auto-resolvable classes"),
            ("Match rate", "≥ 99.8%", "straight-through reconciliation"),
        ],
    },
    "railsync": {
        "name": "RailSync",
        "tagline": "Universal Visibility plane and APO state-machine driver for cross-rail liquidity",
        "classification": "Core Platform · Visibility Engine",
        "reference": "KN-WP-029",
        "pillars": [
            ("APO Pipeline", "VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE"),
            ("Universal Visibility", "Normalised state across every rail"),
            ("Reversal Engine", "Safe back-out of advanced states"),
            ("Restriction Overrides", "Quorum-signed exceptions"),
            ("UETR Sync", "Canonical identifier propagation"),
            ("Break Workflow", "Controlled exception progression"),
        ],
        "flow": ["Observe", "Normalise", "Advance", "Evidence", "Anchor"],
        "integrations": [
            "korenet-api",
            "korevault",
            "koreledger",
            "omniview",
            "sentinel",
            "korechain",
            "lick",
        ],
        "metrics": [
            ("APO states", "4", "VISIBLE · DEPENDABLE · AVAILABLE · SPENDABLE"),
            ("State-advance latency", "≤ 400 ms p99", "observe-to-evidence"),
            ("Reversal safety", "0 silent", "every reversal signed and anchored"),
        ],
    },
    "stablecoin": {
        "name": "Stablecoin",
        "tagline": "Sovereign stablecoin issuance, redemption and reserves attestation",
        "classification": "Core Platform · Tokenised Liquidity",
        "reference": "KN-WP-030",
        "pillars": [
            ("Reserves-Anchored", "1:1 reserve attestation every epoch"),
            ("Multi-Chain Mint", "Ethereum · TRON · KoreChain native"),
            ("Quorum-Signed Mint/Burn", "No unilateral supply change"),
            ("Redemption Corridor", "Fiat redemption through KoreVault"),
            ("Sanctions Gate", "Pre-transfer screening on every event"),
            ("Omnivision Anchored", "Supply and float visible on UV plane"),
        ],
        "flow": ["Authorise", "Mint", "Circulate", "Redeem", "Attest"],
        "integrations": [
            "korevault",
            "korechain",
            "korebridge",
            "sentinel",
            "omniview",
            "lick",
            "regulatorygateway",
        ],
        "metrics": [
            ("Reserve ratio", "≥ 100.00%", "attested every epoch"),
            ("Mint/Burn latency", "≤ 60 s", "quorum-to-chain confirm"),
            ("Sanctions pass-rate", "≥ 99.9%", "pre-transfer screening"),
        ],
    },
    "koreswiftnet": {
        "name": "KoreSwiftNet",
        "tagline": "Sovereign SWIFT Alliance corridor connector with MT and CBPR+ translation",
        "classification": "Core Platform · SWIFT Gateway",
        "reference": "KN-WP-031",
        "pillars": [
            ("Alliance Lite2 Channel", "Sovereign SWIFTNet attachment"),
            ("MT ⇄ MX Translation", "ISO 20022 CBPR+ canonical shapes"),
            ("LAU Enforcement", "Local Authentication Unit signatures"),
            ("UETR Propagation", "Canonical identifier on every message"),
            ("RMA Gate", "Counterparty authorisation verified"),
            ("Universal Orchestration", "Pairs with KoreOrchestrator sagas"),
        ],
        "flow": ["Accept", "Translate", "Sign (LAU)", "Transmit", "Evidence"],
        "integrations": [
            "koreorchestrator",
            "koresettlement",
            "stablecoin",
            "gbcc",
            "koreiso20022",
            "sentinel",
            "korechain",
        ],
        "metrics": [
            ("MT/MX fidelity", "100%", "round-trip lossless"),
            ("LAU verify", "100%", "inbound and outbound"),
            ("Corridor availability", "99.95%", "per SWIFTNet attachment"),
        ],
    },
    "koreexchange": {
        "name": "KoreExchange",
        "tagline": "Institutional internal exchange with quorum-governed price discovery",
        "classification": "Core Platform · Venue",
        "reference": "KN-WP-032",
        "pillars": [
            ("Central Limit Order Book", "Institutional depth and governance"),
            ("UETR-Bound Orders", "Every order traceable end-to-end"),
            ("Corridor-Scoped Books", "One book per sovereign corridor"),
            ("Quorum Clearing", "Multi-party settlement authority"),
            ("Surveillance Hook", "Feeds Sentinel for market integrity"),
            ("Omnivision Drift", "Book state reconciled to ledger"),
        ],
        "flow": ["Enrol", "Quote", "Match", "Clear", "Anchor"],
        "integrations": [
            "korevault",
            "korechain",
            "koresettlement",
            "sentinel",
            "omniview",
            "korebridge",
            "koreid",
        ],
        "metrics": [
            ("Match latency", "≤ 5 ms p99", "in-book matching"),
            ("Clearing finality", "≤ 30 s", "match-to-anchor"),
            ("Integrity events", "0 silent", "every breach raised"),
        ],
    },
    "deadmanswitch": {
        "name": "DeadManSwitch",
        "tagline": "Sovereign safety termination — unattended quiescence and forced freeze",
        "classification": "Core Platform · Safety Control",
        "reference": "KN-WP-033",
        "pillars": [
            ("Heartbeat Window", "Operator-defined quiescence threshold"),
            ("Tiered Quiescence", "Warn · Throttle · Freeze · Seize"),
            ("Quorum Override", "Two-key quorum required to re-arm"),
            ("Evidence Trail", "Every tick and trigger anchored"),
            ("Withdrawal Guard", "Blocks extraction during Freeze"),
            ("Fail-Dark Posture", "Defaults to Freeze on signal loss"),
        ],
        "flow": ["Register", "Heartbeat", "Tier", "Trigger", "Anchor"],
        "integrations": [
            "korenet-api",
            "korevault",
            "sentinel",
            "korechain",
            "quest",
            "lick",
        ],
        "metrics": [
            ("Heartbeat cadence", "≤ 60 s", "default operator tick"),
            ("Tier transition", "≤ 5 s", "from threshold breach"),
            ("Re-arm quorum", "≥ 2 of 3", "sovereign operators"),
        ],
    },
    "blockchainmonitor": {
        "name": "BlockchainMonitor",
        "tagline": "Sovereign multi-chain watcher with credit-processor and inclusion proofs",
        "classification": "Core Platform · Chain Observation",
        "reference": "KN-WP-034",
        "pillars": [
            ("Multi-Chain Scanner", "BTC · ETH · TRON · KoreChain native"),
            ("Credit Processor", "Inbound confirmations credited through APO"),
            ("Inclusion Proofs", "Merkle proof emitted per credit"),
            ("Reorg Guard", "Confirmation depth policy per chain"),
            ("Mempool Watchdog", "Pre-confirm surveillance"),
            ("Sentinel Feed", "Anomalies raised in real time"),
        ],
        "flow": ["Scan", "Classify", "Prove", "Credit", "Anchor"],
        "integrations": [
            "korechain",
            "korevault",
            "stablecoin",
            "sentinel",
            "korepulse",
            "omniview",
        ],
        "metrics": [
            ("Chains observed", "4+", "BTC · ETH · TRON · KoreChain"),
            ("Credit latency p95", "≤ 6 blocks", "per chain policy"),
            ("Reorg tolerance", "≥ 6 BTC / 12 ETH", "confirmation depth"),
        ],
    },
    "koreiso20022": {
        "name": "KoreISO20022",
        "tagline": "Canonical ISO 20022 rendering, validation and MT/MX equivalence",
        "classification": "Core Platform · Wire Format Core",
        "reference": "KN-WP-035",
        "pillars": [
            ("CBPR+ Canon", "pacs / pain / camt shapes as authoritative"),
            ("MT/MX Equivalence", "Lossless round-trip attestation"),
            ("Schema Validation", "Strict pre-dispatch validator"),
            ("Business Rule Engine", "Purpose code · LEI · regulatory annex"),
            ("UETR Binding", "Every message carries a sovereign UETR"),
            ("Evidence Renderer", "Machine- and human-readable packs"),
        ],
        "flow": ["Compose", "Validate", "Render", "Sign", "Dispatch"],
        "integrations": [
            "koreswiftnet",
            "koresettlement",
            "gbcc",
            "korebridge",
            "sentinel",
            "korechain",
        ],
        "metrics": [
            ("Schema pass-rate", "100%", "pre-dispatch"),
            ("MT/MX fidelity", "100%", "equivalence attestation"),
            ("Render latency p95", "≤ 80 ms", "per message"),
        ],
    },
    "koreaudit": {
        "name": "KoreAudit",
        "tagline": "Sovereign audit subsystem — hash-forward evidence, regulator handover",
        "classification": "Core Platform · Audit Core",
        "reference": "KN-WP-036",
        "pillars": [
            ("Forward-Chained Records", "SHA-256 hash-link across every event"),
            ("Regulator Handover", "Signed, sealed, timestamped packs"),
            ("Query Interface", "UETR · KoreID · corridor · time-window"),
            ("Retention Policy", "Sovereign retention schedules per class"),
            ("Evidence Envelope", "ISO 27037-aligned chain-of-custody"),
            ("Anchor Verification", "Every record provable on KoreChain"),
        ],
        "flow": ["Collect", "Hash-Link", "Retain", "Anchor", "Deliver"],
        "integrations": [
            "korechain",
            "korepulse",
            "sentinel",
            "koreid",
            "regulatorygateway",
            "lick",
        ],
        "metrics": [
            ("Record-link integrity", "100%", "forward chain unbroken"),
            ("Retention compliance", "100%", "per regulatory class"),
            ("Handover SLA", "≤ 72 h", "regulator request"),
        ],
    },
    "koredex": {
        "name": "KoreDex",
        "tagline": "Sovereign decentralised exchange with quorum-governed on-chain matching",
        "classification": "Core Platform · Sovereign Venue",
        "reference": "KN-WP-037",
        "pillars": [
            ("Quorum-Governed Pools", "No unilateral pool creation"),
            ("On-Chain Match", "KoreChain-native deterministic matching"),
            ("Sanctions Gate", "Sentinel clearance on every order"),
            ("UETR-Bound Orders", "Every order traceable end-to-end"),
            ("Mirror to Ledger", "Every fill posts to KoreLedger"),
            ("Omnivision Anchored", "Pool depth visible on UV plane"),
        ],
        "flow": ["Enrol", "Quote", "Match", "Fill", "Mirror"],
        "integrations": [
            "korechain",
            "korevault",
            "koreledger",
            "sentinel",
            "omniview",
            "koreid",
            "lick",
        ],
        "metrics": [
            ("Match latency", "≤ 2 s p99", "block-finality bound"),
            ("Pool creation quorum", "≥ 4-of-6", "governance signers"),
            ("Sanctions pass-rate", "≥ 99.9%", "pre-fill screening"),
        ],
    },
    "nostromanagement": {
        "name": "NostroManagement",
        "tagline": "Sovereign nostro / vostro governance with drift tolerance and quorum funding",
        "classification": "Core Platform · Treasury Ops",
        "reference": "KN-WP-038",
        "pillars": [
            ("Per-Correspondent Ledger", "One slice per nostro / vostro pair"),
            ("Drift Envelope", "Tolerance bands per corridor and currency"),
            ("Quorum Funding", "No unilateral top-up or sweep"),
            ("MT-900/910 Reconciliation", "Deterministic match against SWIFT"),
            ("Forecast Engine", "Intraday liquidity projection"),
            ("KoreChain Anchored", "Every funding event anchored"),
        ],
        "flow": ["Observe", "Forecast", "Authorise", "Fund", "Reconcile"],
        "integrations": [
            "koreledger",
            "koreswiftnet",
            "korevault",
            "railsync",
            "sentinel",
            "omniview",
            "korereconcile",
        ],
        "metrics": [
            ("Drift tolerance", "≤ 0.25%", "per currency / corridor"),
            ("Forecast accuracy", "≥ 97%", "24-hour horizon"),
            ("Reconciliation match", "≥ 99.9%", "MT-900/910 vs ledger"),
        ],
    },
    "corridormanagement": {
        "name": "CorridorManagement",
        "tagline": "Sovereign corridor lifecycle — admission, quorum, posture, retirement",
        "classification": "Core Platform · Corridor Governance",
        "reference": "KN-WP-039",
        "pillars": [
            ("Corridor Charter", "Quorum-signed charter per corridor"),
            ("Capability Matrix", "Rails, currencies, hours, limits"),
            ("Posture Gate", "Normal · Throttled · Paused · Retired"),
            ("Sentinel Binding", "Corridor-scoped escalation ladders"),
            ("Kore Society Cooperative", "Governance decisions land on-chain"),
            ("Attestation Pack", "Per-corridor regulator handover"),
        ],
        "flow": ["Charter", "Admit", "Operate", "Re-attest", "Retire"],
        "integrations": [
            "korenation",
            "koreid",
            "sentinel",
            "regulatorygateway",
            "korenet-api",
            "koreaudit",
            "lick",
        ],
        "metrics": [
            ("Corridor admission quorum", "≥ 5-of-7", "sovereign signers"),
            ("Re-attestation cadence", "≤ 180 days", "per corridor"),
            ("Posture-change latency", "≤ 30 s", "from signal to effect"),
        ],
    },
    "unifiedaccountview": {
        "name": "UnifiedAccountView",
        "tagline": "Cross-rail account aggregation with canonical APO posture",
        "classification": "Core Platform · Visibility",
        "reference": "KN-WP-040",
        "pillars": [
            ("Cross-Rail Aggregation", "One view across every rail"),
            ("APO-Posture Overlay", "Every slice carries APO state"),
            ("UETR-Linked History", "Full posting lineage per slice"),
            ("Entitlement-Scoped Reads", "KoreID-gated access"),
            ("Regulator Lens", "Counterparty redaction overlays"),
            ("Drift Badge", "Live drift indicator per slice"),
        ],
        "flow": ["Assemble", "Overlay", "Redact", "Serve", "Attest"],
        "integrations": [
            "korevault",
            "koreledger",
            "railsync",
            "omniview",
            "koreid",
            "sentinel",
            "regulatorygateway",
        ],
        "metrics": [
            ("Read latency p99", "≤ 150 ms", "assembled view"),
            ("Posture freshness", "≤ 2 s", "from UV plane"),
            ("Entitlement hit-rate", "100%", "no ungated read"),
        ],
    },
    "regulatorygateway": {
        "name": "RegulatoryGateway",
        "tagline": "Regulator handover — signed, sealed, timestamped packs on entitled channels",
        "classification": "Core Platform · Regulator Interface",
        "reference": "KN-WP-041",
        "pillars": [
            ("Entitled Channels", "Regulator-scoped, quorum-provisioned"),
            ("Pack Composer", "Canonical ISO 27037 evidence envelope"),
            ("LICK Seal", "Every pack signed by sovereign quorum"),
            ("KoreChain Proof", "Every handover anchored on-chain"),
            ("Watermarked Delivery", "Per-regulator watermark overlay"),
            ("Receipt of Record", "Regulator-acknowledgement receipt"),
        ],
        "flow": ["Request", "Compose", "Seal", "Deliver", "Receipt"],
        "integrations": [
            "koreaudit",
            "korereconcile",
            "koreledger",
            "korechain",
            "koreid",
            "sentinel",
            "lick",
        ],
        "metrics": [
            ("Handover SLA p95", "≤ 72 h", "from request to delivery"),
            ("Pack integrity", "100%", "canonical hash reproducible"),
            ("Receipt collection", "≥ 99.5%", "within 30 days"),
        ],
    },
}


# Order in which the new modules appear in rendering output.
ORDER_EXTRA: list[str] = [
    "koreledger",
    "korereconcile",
    "railsync",
    "koreiso20022",
    "koreswiftnet",
    "stablecoin",
    "koreexchange",
    "blockchainmonitor",
    "deadmanswitch",
    "koreaudit",
    # Tier A batch 2
    "koredex",
    "nostromanagement",
    "corridormanagement",
    "unifiedaccountview",
    "regulatorygateway",
]


# ---------------------------------------------------------------------------
# content/doctrine.py DOCTRINE entries (3-4 paragraph mandate prose)
# ---------------------------------------------------------------------------

DOCTRINE_EXTRA: dict[str, str] = {
    "koreledger": """\
KoreLedger is the sovereign authoritative ledger of the Kore Nation. It
holds the balance-of-record for every movement of value that the platform
is prepared to call final, and it is the ledger against which every other
view in the ecosystem — KoreVault account slices, KoreChain anchor
records, PayLockX trace packs, OmniView Universal Visibility tallies,
regulator handover packs — is expected to reconcile. Every posting it
accepts carries a canonical UETR, a PID / KoreID pair identifying the
originating parties, a corridor classification and a LICK-signed envelope;
postings that arrive without that minimum attestation surface are rejected
at the gateway by `KoreLedgerService` before ever reaching the write path.

The doctrinal discipline of KoreLedger is triple: *dual-entry*, so every
posting pairs a debit and a credit across accounts that together must sum
to zero in the corridor's settlement currency; *forward-chained*, so each
accepted posting carries a SHA-256 hash linking it to its predecessor in
the same account slice, forming an append-only cryptographic chain that
can be replayed from genesis; and *externally anchored*, so every
committed batch is mirrored onto KoreChain inside the sovereign quorum
finality window and further attested onto Bitcoin and Ethereum at the
public-anchor cadence. A posting that cannot be proven through all three
mechanisms is not considered material by the rest of the platform.

KoreLedger does not adjudicate business intent — that is the role of
KoreOrchestrator, KoreVault and the rail-specific modules — but it is the
single source of truth against which intent is measured once value has
moved. Its read surface is a gRPC façade (`KoreLedgerGrpcService`) plus
a UETR search index (`KoreLedgerUetrSearchService`) that lets any
authorised module, auditor or regulator resolve a posting by UETR, PID,
KoreID, corridor or time-window; its write surface is quorum-gated and
LICK-enforced, with no administrative bypass path. In operational terms
KoreLedger is the first module to accept a posting during a settlement
cycle and the last to hand off finality evidence; its uptime is
functionally equivalent to the platform's settlement uptime.
""",
    "korereconcile": """\
KoreReconcile is the standing reconciliation engine of the Kore Nation.
Its mandate is to detect, score and resolve any divergence between the
five ledger layers the platform keeps — *Core* (counterparty book of
record), *Kore* (internal KoreVault position), *Chain* (KoreChain
anchor record), *Mirror* (rail-dispatch mirror maintained by KorePulse
and KoreSettlement) and *Universal Visibility* (Omnivision drift plane)
— and to keep their inter-layer drift below the sovereign tolerance band
at all times. Every corridor, every counterparty and every currency
slice carries a continuously updated *drift score*; any score outside
its envelope raises a structured break that is worked end-to-end by the
module's break workflow.

The doctrine embedded in the module is *drift is observable before it is
material*. KoreReconcile is therefore architected to surface divergence
proactively: it performs scheduled matches at intraday cadence, ad-hoc
matches on demand, and event-driven matches triggered by anomalies
reported by Sentinel, KorePulse or OmniView. The match engine keys on
UETR as the primary identifier, falling back to the composite of
amount / value-date / correspondent / purpose when UETR propagation has
been lost across a rail. Every match pass emits a signed reconciliation
manifest, anchored on KoreChain, that the regulator handover pack can
replay without access to the live ledgers.

Break workflow is not a manual afterthought — it is a first-class
lifecycle. A break moves through `OPEN → TRIAGE → ASSIGN → RESOLVE →
ANCHOR`; each transition requires LICK-signed evidence and, for
escalations above the auto-resolvable class, a second operator
signature. Resolutions that close a break produce the compensating
posting through KoreOrchestrator (never directly) and re-run the match
engine to prove the drift has cleared. KoreReconcile never writes a
compensating entry of its own authority; it is the arbiter, not the
actor. In that capacity it is the only module in the Kore Nation with
authority to declare two layers *in agreement*.
""",
    "railsync": """\
RailSync is the Universal Visibility plane and APO state-machine driver
for the Kore Nation. It owns the canonical advancement of every
in-flight payment through the four sovereign availability states —
`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE` — as defined in
`RailSync.Module/Services/UniversalVisibilityService.cs` and enforced
by `UniversalVisibilityService.ApoState`. No payment is considered
final by KoreVault, KoreLedger or any settlement pathway until RailSync
has asserted the `SPENDABLE` transition with a signed evidence
envelope. No rail, correspondent, scheme or ramp is permitted to
advance a payment's APO state by writing into KoreVault or
KoreLedger directly; every advance must come through this plane.

The module's doctrinal posture is *one canonical observable per UETR*.
Whether a payment originates through KoreSwiftNet, KoreBridge, BankServ,
the card stack, a crypto ramp or an internal exchange match, the
observable state the rest of the platform sees comes through RailSync's
UniversalVisibility service. Rail-specific idioms (`PACS.002.15`,
`ISO8583 100/110`, `BTC mined depth`, `ETH block confirmation`) are
normalised at ingress into APO states by rail-specific matchers and the
`UetrSyncService`. Drift between rail-native state and APO state is
surfaced as a `universal_visibility.drift` signal on KorePulse and worked
by KoreReconcile; it is never silently reconciled.

RailSync also owns the controlled-reversal surface through its
`ReversalService` and `RestrictionOverrideService`. A payment that has
advanced to `DEPENDABLE` or `AVAILABLE` can only be reversed by a
quorum-signed reversal envelope bearing two operator signatures, a
Sentinel clearance, and a compensating KoreVault posting through
KoreOrchestrator. Restrictions lifted outside this path do not take
effect — `InvisibleForceValidator` blocks any downstream posting whose
restriction state does not match RailSync's canonical record. In that
sense RailSync is the most frequently referenced module in the sovereign
operating loop: every other major module — KoreVault, KoreLedger,
KoreChain, OmniView, Sentinel — asks RailSync, not itself, what a
payment currently is.
""",
    "stablecoin": """\
The Stablecoin module is the Kore Nation's sovereign-grade tokenised
liquidity instrument. It issues, redeems and attests a fiat-reserved
digital unit that circulates across KoreChain-native, Ethereum, TRON
and (by contract) further sovereign chains, with a strict 1:1 reserve
attestation cadence and a quorum-signed mint/burn discipline enforced
in `Stablecoin.Module/Services/StablecoinService.cs`. Every mint
requires an authorising KoreVault reserve posting and a LICK-signed
operator quorum; every burn requires a redemption instruction validated
by Sentinel and a corresponding compensating posting on the reserve
account. Unilateral mint, uncollateralised circulation, and
off-ledger supply are architectural impossibilities.

Doctrinally the Stablecoin is governed as a *bearer instrument of the
sovereign*, not as a corporate product. Its reserves are held in
KoreVault accounts that sit under Kore Collective's regulated
balance-sheet discipline; reserve attestations are emitted every epoch
as signed, KoreChain-anchored reports; and its supply is audited
against KoreLedger postings by KoreReconcile on a rolling basis.
Redemption paths are exposed through KoreNet.API and arbitrated through
KoreOrchestrator; no counterparty can obtain redemption outside this
signed channel, and no operator can obstruct a lawful redemption inside
it.

Cross-chain movement of the Stablecoin is mediated by KoreBridge with
KoreChain as the authoritative source of truth for the token's
canonical ledger; a unit of Stablecoin on Ethereum exists because, and
only because, its minting was anchored on KoreChain and its reserve
counterpart is held at KoreVault. Sanctions screening is performed at
every hand — before the mint, before each transfer into a new
counterparty wallet, and before redemption — via the Sentinel pre-flight
policy gate. The Stablecoin's posture is *fail-closed on any sanctions
uncertainty*: if Sentinel cannot positively clear a counterparty, the
transfer is deferred rather than risked.
""",
    "koreswiftnet": """\
KoreSwiftNet is the Kore Nation's sovereign attachment to the SWIFT
network. It operates the platform's Alliance Lite2 connectivity,
maintains its RMA relationships with correspondent counterparties, and
provides the canonical MT ⇄ MX translation surface for inbound and
outbound messages. The module holds the platform's Local Authentication
Unit (LAU) signing discipline and ensures that every outbound message
leaves with a valid LAU signature, a sovereign UETR, and a correspondent
RMA authorisation on record. Inbound messages are LAU-verified and
UETR-normalised before the rest of the platform sees them.

The doctrinal posture of KoreSwiftNet is *SWIFT is a transit plane, not
a truth plane*. Business state arriving on an `MT103`, an `MT202COV` or
a `pacs.008` is lifted immediately into KoreNet's canonical
representation (driven by `KoreISO20022` and RailSync) and written into
KoreOrchestrator sagas from there. Conversely, outbound dispatch is
composed entirely from KoreNet's canonical state and rendered through
the CBPR+ pipeline before KoreSwiftNet signs and transmits. No module
downstream of the SWIFT surface ever reads raw SWIFT messages as
authority.

KoreSwiftNet is operationally paired with KoreISO20022 (wire-format
core), KoreOrchestrator (saga orchestration),
KoreSettlement (finality declaration) and GBCC (correspondent
relationship management). Its availability is the availability of the
SWIFT corridor for the platform: during a KoreSwiftNet outage,
KoreOrchestrator is architected to route alternate corridors
(KoreBridge, BankServ, card rails) where the commercial envelope
permits, and to hold-and-retry where it does not. The module never
falls back from MX to MT, or from MT to a legacy format, without a
signed equivalence attestation emitted by `KoreISO20022`'s
`MxMtEquivalenceAttestor`.
""",
    "koreexchange": """\
KoreExchange is the Kore Nation's institutional internal exchange — a
central limit order book venue for corridor-scoped books in which every
order is UETR-bound, every counterparty is KoreID-attested, and every
match clears through a sovereign quorum rather than a single-operator
clearing authority. Books are partitioned by corridor and currency
pair; a book only exists for a corridor once the corridor has been
admitted to the venue by signed governance and the underlying asset's
KoreVault reserve posture is in steady state.

The module's doctrinal posture is *price discovery is a sovereign act*.
Orders are admitted only from parties who carry a venue-valid KoreID
entitlement; every order carries a LICK envelope signing the intent to
trade, the price and the size; every match emits an evidence record
that is UETR-keyed on both legs and published to KoreLedger, KoreChain
and OmniView simultaneously. Market integrity is not an afterthought
but an architectural requirement: Sentinel subscribes live to the
match stream through `KrptEngine` and raises anomalies (layering,
spoofing, wash-trading, quote-stuffing) in real time; the venue can be
quorum-paused by the Sovereign Operator Kore Society Sovereign DAO
Cooperative without operator intervention.

Clearing is executed by KoreSettlement through KoreOrchestrator sagas.
On a match, KoreExchange emits a `match.confirmed` event that drives a
two-leg settlement — typically a delivery-versus-payment across
KoreVault slices on one side and KoreChain-attested tokenised value on
the other — with Sentinel clearance on each leg before KoreLedger
posts finality. No leg of a match is considered cleared until both legs
have been posted and the combined envelope has been anchored on
KoreChain within the finality window.
""",
    "deadmanswitch": """\
DeadManSwitch is the sovereign safety-termination plane of the Kore
Nation. It exists to enforce the principle that *nothing material in the
platform survives unattended*: critical operator-owned surfaces (a
KORS.GoLive arming seat, a Sovereign Operator Kore Society Sovereign DAO
Cooperative quorum session, an active PayLockX forced-credit ceremony,
an inflight Genesis activation, a regulator handover session) must
receive periodic operator attestations within a registered heartbeat
window, and on breach the module must tier the affected surface through
Warn → Throttle → Freeze → Seize postures without human intervention.
The module is implemented in
`DeadManSwitch.Module/Services/DeadManSwitchService.cs` and driven by
`DeadManSwitchMonitorWorker`.

Doctrinally the module defaults to the freeze state on signal loss,
hardware failure, clock skew beyond tolerance, or any missing heartbeat
that cannot be attributed to a known quiescence event. Re-arming a
surface that has been tiered requires a two-of-three sovereign operator
quorum signing a fresh arming envelope with a time-bound authorisation,
Sentinel clearance, and a LICK-signed state-change envelope. The module
never auto-recovers a frozen surface from its own authority; it is
strictly a termination authority, not a reinstatement authority.

DeadManSwitch is paired with KoreVault (to block extractions from
frozen surfaces), Sentinel (to raise `CRIT-1` posture on Seize
transitions), KoreChain (to anchor every tier transition for audit
replay), and Quest (to fire rehearsal drills against every registered
surface on a rolling cadence). Its availability requirement is near-
absolute: the module itself runs active-active across AKS nodes, with a
cross-region DR sibling that takes over within the heartbeat envelope
if the primary is itself observed to be silent.
""",
    "blockchainmonitor": """\
BlockchainMonitor is the Kore Nation's sovereign multi-chain observer.
It watches the public chains that carry Stablecoin, KoreBridge-settled
swaps, inbound crypto ramps and external anchor attestations — Bitcoin,
Ethereum, TRON and KoreChain itself — and translates chain-native
events into canonical KoreNet facts: inbound credits to be advanced
through APO, confirmations for in-flight outbound dispatches,
inclusion proofs for anchored records, and anomalies to be surfaced to
Sentinel. The module is implemented in
`BlockchainMonitor.Module/Services/BlockchainScannerService.cs`,
`CreditProcessorService.cs` and the `BlockchainMonitoringService.cs`
worker.

Doctrinally the module is *reorg-safe by default*. A credit observed on
an inbound transaction does not advance to `DEPENDABLE` until the
chain-specific confirmation depth has been met (six blocks on Bitcoin,
twelve on Ethereum, twenty on TRON, two on KoreChain under sovereign
quorum). An anchor attestation written by KoreChain is not considered
externally notarised until its inclusion proof on the target public
chain has matched the same confirmation envelope. The module never
advances an APO state on behalf of a chain; it emits a signed
observation and RailSync advances.

BlockchainMonitor is operationally paired with KoreChain (source of
the anchor attestation stream), KoreVault (receiver of credits
observed on Stablecoin-bearing chains), Sentinel (receiver of
anomaly signals — mempool poisoning, double-spend attempts, unexpected
reorg depth), and OmniView (receiver of chain-state drift for cross-
layer reconciliation). Its posture under a chain-side incident
(mempool flood, 51% attack warning, client consensus split) is to
freeze advancement rather than dispatch degraded evidence.
""",
    "koreiso20022": """\
KoreISO20022 is the canonical wire-format core of the Kore Nation for
ISO 20022 messaging. It owns the CBPR+ migration discipline across
customer, interbank and reporting message families, the bidirectional
MT ⇄ MX equivalence attestation pipeline, and the schema-and-business-
rule validation gate through which every outbound message must pass
before any transport module (KoreSwiftNet, GBCC, KoreBridge) is
permitted to dispatch it. The module is the only authority in the
platform empowered to declare that a given CBPR+ envelope and its
legacy MT equivalent represent the same financial instruction.

Doctrinally the module is *schema-strict on ingress, schema-strict on
egress*. There is no leniency mode, no graceful-downgrade path that
weakens validation to achieve dispatch. A message that fails schema or
business-rule validation is rejected back to its origin saga through
KoreOrchestrator with a structured diagnostic; it is never transmitted
with warnings. The CBPR+ canonical representation KoreISO20022 emits
is the one the rest of the platform is expected to reason about;
KoreSwiftNet translates outward from that canon, KoreBridge translates
outward from that canon, and KoreSettlement draws its finality evidence
from that canon.

KoreISO20022 is paired with KoreSwiftNet (SWIFT attachment),
KoreBridge (bridge-native rail adapters), KoreSettlement (finality
declaration), Sentinel (business-rule anomaly surveillance) and
KoreChain (equivalence attestation anchoring). The module's
availability is a precondition of every outbound ISO 20022 dispatch:
when KoreISO20022 is unavailable, KoreOrchestrator holds the saga at
the validation gate rather than dispatching unvalidated traffic.
""",
    "koreaudit": """\
KoreAudit is the sovereign audit subsystem of the Kore Nation. Its
mandate is to collect every audit-material event produced anywhere in
the platform — ingress authentications, APO advances, KoreVault
postings, KoreChain anchors, Sentinel decisions, KORS.GoLive
transitions, PayLockX forced-credit ceremonies, DeadManSwitch tiers,
regulator handovers — forward-chain them with SHA-256 links,
retain them under sovereign retention schedules, anchor their digest
on KoreChain, and render them to regulators through a signed,
hash-matched handover pack on demand. It is implemented against the
evidence envelopes emitted by every other core module.

The module's doctrinal posture is *evidence is a first-class deliverable,
not a by-product*. Every event KoreAudit accepts is persisted
immediately to an append-only hash-linked store; no subsequent write
can alter a past record, and every record's predecessor hash is
verified on ingest. Retention is classed by event type (financial
postings, identity events, sovereign actions, incident records) and
applied strictly — regulator handover packs include the retention
metadata so the receiving authority can independently verify the
pack's completeness against its retention schedule.

KoreAudit is paired with KorePulse (signal fan-in), KoreChain (digest
anchoring), KoreID (signer attestation for handover packs), Sentinel
(incident record handoff), and RegulatoryGateway (external delivery
surface). Its availability requirement is absolute: a platform event
that cannot be recorded by KoreAudit is, by policy, an event that must
be rolled back or held. No module is permitted to proceed past an
audit-write failure.
""",
    "koredex": """\
KoreDex is the sovereign decentralised exchange of the Kore Nation. It
is the on-chain venue where sovereign-grade counterparties quote, match
and settle digital-asset trades against the same ledger and the same
governance discipline that every other module in the ecosystem is held
to. It is explicitly not a permissionless exchange: every pool is
created under a quorum-signed charter recorded on KoreChain, every
counterparty is entitlement-attested by KoreID, every order passes a
Sentinel sanctions gate before it is eligible to fill, and every fill
mirrors to KoreLedger as a dual-entry posting the instant the block
containing the match is final.

The match engine is KoreChain-native. Orders are submitted as signed
transactions to the validator mesh, matched deterministically by the
protocol's priority rules, and the resulting fills are recorded in the
same block as the corresponding pool-state transitions. Because the
mesh is quorum-governed and the protocol is deterministic, the
match-evidence a counterparty receives is reproducible by any
authorised observer from the anchored block alone — the trade record
and the settlement record are the same record. KoreDex does not
custody assets; the pools are on-chain positions backed by KoreVault
slices whose APO state is a pre-condition for order eligibility, so a
counterparty that advances past DEPENDABLE into SPENDABLE is the
counterparty whose order is legal to fill.

KoreDex interacts with KoreVault (collateral posture), KoreLedger
(post-fill dual-entry posting), Sentinel (sanctions and surveillance
gates), OmniView (pool-depth publication on the UV plane),
KoreNation (corridor governance for pool admission) and KoreID
(counterparty attestation). The venue is explicitly positioned under
Kore Society Sovereign DAO Cooperative governance — pool creation,
parameter changes and emergency halts all require a sovereign quorum
— so operational control of the venue is structurally distinct from
the counterparties who trade on it.
""",
    "nostromanagement": """\
NostroManagement is the sovereign nostro and vostro governance module
of the Kore Nation. For every correspondent relationship the platform
maintains — every nostro (our account with them), every vostro (their
account with us) — NostroManagement holds the per-pair ledger slice,
the drift envelope that that pair is expected to remain within, the
quorum-signed authority required to fund or sweep the slice, and the
intraday liquidity forecast that drives the funding schedule. It is
the module that translates the platform's corridor-level liquidity
doctrine into per-correspondent operational actions, and it is the
module against which every MT-900, MT-910 and camt.054 notification
from a correspondent is reconciled.

No nostro slice can be funded or swept by a unilateral operator
action. Funding envelopes are quorum-signed, they carry a canonical
UETR that will appear both on the outbound payment instruction and on
the corresponding posting in KoreLedger, and they are subject to the
same Sentinel clearance gate that any other platform-outbound payment
must pass. The forecast engine projects the next 24 hours of required
liquidity per currency per correspondent from the orchestrator's
commitment book, the reconciliation engine's break-linked compensations
and the corridor's expected inbound credits, and that projection is
what the funding envelope authorises against — there is no ad-hoc
funding path.

NostroManagement is paired with KoreLedger (authoritative slice),
KoreSwiftNet (MT-900/910 ingest), KoreVault (APO posture on nostro
slices), RailSync (UV-layer parity between correspondent statements
and ledger), Sentinel (funding-gate clearance) and KoreReconcile
(break workflow on drift-envelope breaches). Its operational SLOs are
keyed to drift tolerance, forecast accuracy and match rate — the
three metrics a correspondent relationship is judged on.
""",
    "corridormanagement": """\
CorridorManagement is the sovereign corridor-lifecycle module of the
Kore Nation. A corridor is the platform's canonical unit of cross-
border capability: it names the currencies involved, the rails
permitted (SWIFT, RTGS, on-chain, card), the operating hours, the
per-transaction and per-day limits, the Sentinel escalation ladder
that applies, the regulatory footing on each side and the charter of
sovereign signers under which the corridor operates.
CorridorManagement holds the charter, the posture (Normal · Throttled
· Paused · Retired), the capability matrix and the re-attestation
cadence for every corridor the platform serves.

No corridor exists outside a quorum-signed charter. Admission of a
new corridor requires a sovereign multi-signer envelope recorded on
KoreChain, with every sovereign signer's KoreID, Bond of Honour
posture and governance role explicit in the envelope. Posture
transitions — from Normal to Throttled on a rising Sentinel signal,
from Throttled to Paused on a regulator instruction, from Paused to
Retired on a sovereign decision — are likewise quorum-signed and
anchored, so there is never an ambiguous period in which a corridor's
operational posture is unclear. Re-attestation is required at least
every 180 days; corridors that lapse their re-attestation window auto-
throttle until the window is refreshed.

CorridorManagement is paired with KoreNation (Kore Society Sovereign
DAO Cooperative governance), KoreID (signer attestation),
RegulatoryGateway (regulator-facing posture disclosure), Sentinel
(posture signals), KoreAudit (per-corridor evidence envelopes),
KoreNet.API (corridor-scoped ingress control) and LICK (envelope
signing). Its authority is architectural: a module operating outside
a corridor's current posture is, by contract, not allowed to route
traffic through that corridor, and the ingress layer enforces the
constraint before the request ever reaches orchestration.
""",
    "unifiedaccountview": """\
UnifiedAccountView is the sovereign cross-rail account-aggregation
module of the Kore Nation. For every account-holder the platform
serves — retail, institutional, sovereign operator, correspondent —
UnifiedAccountView produces a single consolidated view of every
balance that holder is entitled to see, across every rail, with a
canonical APO posture overlay per slice and a UETR-linked lineage
from the view back to every posting that produced the current state.
It is the visibility surface the application layer consumes; it is
explicitly not an authoritative balance — authority still resides
with KoreLedger.

Every read through UnifiedAccountView is KoreID-entitlement gated.
Counterparty redaction overlays are applied per corridor and per
regulator lens, so the same underlying posting can be served to the
account-holder with full detail, to a correspondent with partial
redaction, and to a regulator with the mandated transparency — all
from the same anchored source. The APO posture overlay is taken
directly from the RailSync Universal Visibility plane with sub-two-
second freshness, and a slice that is not in a posting-eligible state
is displayed with a drift badge that reflects the exact reason
(awaiting anchor confirmation, Sentinel hold, corridor throttle,
pending reconciliation resolution).

UnifiedAccountView is paired with KoreVault (slice catalogue),
KoreLedger (authoritative balance source), RailSync (APO overlay),
OmniView (UV plane), KoreID (entitlement), Sentinel (clearance
posture) and RegulatoryGateway (regulator-lens composition). The
module is read-only by design; it can surface a break, it can
escalate a clearance anomaly, but it cannot post, hold or release
— those authorities remain with the modules that own them.
""",
    "regulatorygateway": """\
RegulatoryGateway is the sovereign regulator-interface module of the
Kore Nation. It is the single channel through which the platform
delivers regulator-requested evidence packs, sanctions attestations,
corridor posture disclosures, supply attestations and incident
records. Every regulator — national central bank, prudential
supervisor, financial-intelligence unit, cross-border
memorandum-of-understanding counterpart — operates on an entitled
channel that is quorum-provisioned, that is scoped to the exact
evidence classes the regulator is authorised to receive, and that
carries a per-regulator watermark the pack will render under.

No evidence leaves the platform except through a RegulatoryGateway
pack. A pack is composed by the Pack Composer from the underlying
source modules (KoreAudit for event records, KoreReconcile for
break-resolution attestations, KoreLedger for posting evidence,
Stablecoin for supply attestations, CorridorManagement for posture
disclosures), it is sealed by a sovereign quorum envelope, its hash
is anchored on KoreChain and its delivery record — including the
regulator-acknowledgement receipt when one is returned — is retained
by KoreAudit under the regulatory-class retention schedule. A pack
that cannot be delivered within its SLA window escalates
automatically, with the platform's position surfaced to governance
before the window lapses.

RegulatoryGateway is paired with KoreAudit (primary source),
KoreReconcile (reconciliation evidence), KoreLedger (posting
evidence), KoreChain (anchor proof), KoreID (quorum-signer identity),
Sentinel (incident escalation) and LICK (envelope sealing). It is
operated under the Kore Society Sovereign DAO Cooperative's
regulator-relations mandate, with the Sovereign Operator accountable
for pack integrity and delivery SLAs.
""",
}


# ---------------------------------------------------------------------------
# content/architecture.py ARCHITECTURE entries (per-module component lists)
# Each tuple: (component_name, one_line_role, 3-4 sentence detail)
# ---------------------------------------------------------------------------

ARCHITECTURE_EXTRA: dict[str, list[tuple[str, str, str]]] = {
    "koreledger": [
        (
            "KoreLedgerService",
            "Authoritative posting-acceptance surface.",
            "Entry point for every dual-entry posting flowing into the "
            "ledger. Validates the LICK envelope, the UETR binding, the "
            "dual-entry invariant (debit + credit = 0 in the corridor's "
            "settlement currency) and the account slice's policy posture "
            "before invoking the write path. Rejects with a structured "
            "diagnostic on any failure and emits `ledger.posting.denied` "
            "on KorePulse.",
        ),
        (
            "KoreLedgerGrpcService",
            "gRPC façade for downstream modules and operator tooling.",
            "Exposes `Accept`, `Query`, `Prove`, and `Replay` RPCs over "
            "mTLS. All queries are KoreID-entitlement gated; replay is "
            "quorum-signed and Sentinel-cleared. The façade is the "
            "canonical read surface for KoreReconcile, OmniView, PayLockX "
            "trace-pack composition and regulator handover packs.",
        ),
        (
            "KoreLedgerUetrSearchService",
            "Deterministic UETR / PID / KoreID index.",
            "Indexes every posting by UETR, PID, KoreID and corridor "
            "timestamp so that any authorised query can resolve a "
            "posting in sub-50ms across the full platform history. The "
            "index is rebuildable from the hash-linked posting store "
            "without external state — a design requirement for "
            "disaster-recovery replay.",
        ),
        (
            "HashLinkWriter",
            "Forward-chain cryptographic writer.",
            "Computes the SHA-256 link between each incoming posting and "
            "its predecessor in the same account slice and persists the "
            "combined record to the ledger store. Rejects any write that "
            "would break the chain (missing predecessor, duplicate "
            "sequence, clock skew outside tolerance).",
        ),
        (
            "QuorumAnchorDispatcher",
            "KoreChain batch-anchor emitter.",
            "Accumulates committed postings into finality-window batches "
            "and hands them to KoreChain's validator-mesh anchor "
            "pipeline. Every batch is signed by a LICK quorum and "
            "assigned a `ChainAnchorId` that KoreLedger retains against "
            "each posting for independent proof.",
        ),
        (
            "ReplayEngine",
            "Genesis-to-epoch deterministic replay.",
            "Rebuilds the ledger state from genesis by re-executing the "
            "hash-linked posting log. Used for disaster recovery, for "
            "regulator independent-verification exercises and for "
            "provenance attestations. Replay invariant: every "
            "intermediate hash must reproduce exactly.",
        ),
        (
            "AccountSlicePolicyGuard",
            "Per-slice posture enforcement.",
            "Consults KoreVault for the target slice's ApoState, "
            "restriction posture and Sentinel clearance before the "
            "posting is committed. A slice that is not in a posting-"
            "eligible state causes the write to be held and surfaced "
            "to KoreReconcile as a structured break.",
        ),
        (
            "EvidenceEnvelopeRenderer",
            "Posting-evidence pack composer.",
            "For every committed posting produces a signed evidence "
            "envelope — canonical CBOR body plus LICK signature plus "
            "ChainAnchorId plus human-readable PDF companion — for use "
            "by PayLockX trace packs, KoreAudit handovers and "
            "counterparty statements.",
        ),
        (
            "InvisibleForceValidator Hook",
            "Cross-module sovereign override gate.",
            "Blocks any posting that would violate an active sovereign "
            "override (DeadManSwitch Seize, Sentinel CRIT-1 freeze, "
            "KORS.GoLive quiescence). The hook is architectural, not "
            "optional; bypass is impossible from inside the posting "
            "path.",
        ),
        (
            "DriftEmitter",
            "OmniView drift-score feeder.",
            "Publishes per-slice balance and hash-chain state to the "
            "Universal Visibility plane on a sub-second cadence. Enables "
            "OmniView to compute the cross-layer drift score between "
            "Core, Kore, Chain, Mirror and UV without polling KoreLedger "
            "directly.",
        ),
    ],
    "korereconcile": [
        (
            "KoreReconcileService",
            "Orchestration surface for match and break cycles.",
            "Coordinates scheduled, ad-hoc and event-driven match cycles "
            "across the five ledger layers. Every cycle produces a "
            "signed manifest that is anchored on KoreChain; every "
            "divergence surfaces a structured `Break` record that moves "
            "through the module's break workflow.",
        ),
        (
            "KoreReconcileUetrSearchService",
            "UETR-keyed cross-layer lookup.",
            "Resolves a UETR to its five-layer state fingerprint "
            "(Core / Kore / Chain / Mirror / UV) in a single call, "
            "returning per-layer timestamps, amounts, states and the "
            "hash of the supporting evidence. Used by operator tooling, "
            "auditor consoles and regulator handover composers.",
        ),
        (
            "FiveLayerMatcher",
            "Core · Kore · Chain · Mirror · UV compare engine.",
            "Computes per-UETR agreement across the five layers with a "
            "deterministic matching contract — amount, value-date, "
            "corridor, purpose, counterparty, APO state. Emits a match "
            "hash per UETR; mismatches become `Break` records.",
        ),
        (
            "DriftScoreComputer",
            "Continuous divergence scoring.",
            "Computes a rolling drift score per corridor and counterparty "
            "from the match rate, the unresolved-break count and the "
            "weighted materiality of each open break. Scores outside "
            "envelope raise a KorePulse signal graded by size.",
        ),
        (
            "BreakWorkflow",
            "Structured exception lifecycle.",
            "Every break moves through `OPEN → TRIAGE → ASSIGN → "
            "RESOLVE → ANCHOR`, with LICK-signed evidence required on "
            "each transition and a second operator signature required "
            "for breaks above the auto-resolvable materiality band. "
            "Resolutions drive compensating postings through "
            "KoreOrchestrator, never directly.",
        ),
        (
            "MatchManifestRenderer",
            "Signed per-cycle reconciliation evidence.",
            "Produces a signed, KoreChain-anchored manifest summarising "
            "every match pass — UETRs checked, agreement hashes, "
            "breaks surfaced, scores emitted. The manifest is the "
            "canonical replayable artefact for independent auditor "
            "verification of reconciliation discipline.",
        ),
        (
            "SentinelEscalator",
            "Break-class-to-Sentinel tier bridge.",
            "Maps break materiality onto Sentinel posture — Low → "
            "`TIER_0_OBSERVATION`, Medium → `TIER_1_TECH_NUDGE`, "
            "High → `TIER_2_OPERATIONAL_REVIEW`, Catastrophic → "
            "`CRIT-1` freeze. Every escalation carries the break id "
            "and the supporting five-layer snapshot.",
        ),
        (
            "RetryAndBackoffScheduler",
            "Cadence controller for auto-resolvable breaks.",
            "Manages the exponential-backoff retry loop for auto-"
            "resolvable classes (rail-side delay, late mirror write, "
            "chain-reorg absorption), moving the break through "
            "`TRIAGE → ASSIGN` without operator attention while the "
            "auto-resolution envelope remains open.",
        ),
        (
            "AuditPackEmitter",
            "Regulator-grade reconciliation pack.",
            "Composes the regulator handover pack for a requested "
            "window: every match manifest, every break's full lifecycle "
            "with signatures, the anchor proofs, the drift-score "
            "trajectory, and a canonical summary. ISO 27037-aligned.",
        ),
    ],
    "railsync": [
        (
            "UniversalVisibilityService",
            "Canonical APO state authority.",
            "Implements `UniversalVisibilityService.ApoState` — the "
            "authoritative enum `VISIBLE → DEPENDABLE → AVAILABLE → "
            "SPENDABLE` used by every downstream module. Holds the "
            "advancement invariant: a state may only advance on a "
            "signed observation that meets the rail's confirmation "
            "envelope.",
        ),
        (
            "UetrSyncService",
            "Cross-rail UETR propagation and recovery.",
            "Ensures every in-flight payment carries a canonical UETR "
            "across every rail and every intermediary. Detects loss "
            "through rail-specific idioms (SWIFT Trace+, ISO 8583 "
            "RRN, on-chain txid) and re-establishes the UETR binding "
            "from the composite key before RailSync will advance.",
        ),
        (
            "ReversalService",
            "Quorum-signed controlled reversal.",
            "Owns the only lawful path to reverse a `DEPENDABLE` or "
            "`AVAILABLE` state. Requires a two-operator quorum LICK "
            "envelope, a Sentinel clearance, and a compensating "
            "posting through KoreOrchestrator. No other module is "
            "permitted to write a reverse state.",
        ),
        (
            "RestrictionOverrideService",
            "Sovereign-override restriction lifecycle.",
            "Manages the narrow, governance-signed path for lifting "
            "or applying restrictions on a payment or slice — "
            "sanctions holds, legal-hold equivalents, operator-"
            "requested freezes. Every state change is KoreChain-"
            "anchored and visible on OmniView.",
        ),
        (
            "BreakWorkflowService",
            "Controlled exception progression.",
            "Formalises the progression of a payment that cannot "
            "advance cleanly through APO (e.g. missing rail ACK, "
            "partial funds, corridor freeze). Drives the payment into "
            "break workflow rather than leaving it silently stuck; "
            "integrates tightly with KoreReconcile's break engine.",
        ),
        (
            "LickService",
            "RailSync-side LICK envelope binding.",
            "Every APO advance emitted by RailSync is signed with a "
            "LICK envelope binding the UETR, the pre/post APO states, "
            "the evidence source and the observer identity. This "
            "envelope is what downstream modules verify before they "
            "accept the advance as authoritative.",
        ),
        (
            "EvidenceCollectors",
            "Rail-specific matchers and translators.",
            "Per-rail components that translate rail-native state into "
            "canonical APO observations — SWIFT status reports, ISO "
            "8583 authorisation responses, BTC/ETH/TRON confirmation "
            "depths, scheme clearing files. Each matcher is governed "
            "by a per-rail policy envelope.",
        ),
        (
            "MatchingEngine",
            "Corridor-scoped UETR matching.",
            "Pairs inbound and outbound observations across a corridor "
            "to derive the canonical APO advance. Uses UETR as the "
            "primary key; falls back to the composite amount / "
            "value-date / correspondent / purpose tuple when UETR "
            "has been lost.",
        ),
        (
            "DriftEmitter",
            "UV-plane drift surface.",
            "Publishes per-UETR and per-corridor drift between RailSync "
            "observed state and each downstream module's cached state "
            "(KoreVault slice posture, KoreLedger posting chain, "
            "KoreChain anchor, Mirror snapshot). Fundamental input to "
            "the cross-layer drift score.",
        ),
        (
            "SentinelFeed",
            "Real-time signal fan-out to Sentinel.",
            "Streams APO advances, reversals, restriction changes and "
            "break transitions to Sentinel with policy metadata. "
            "Sentinel reacts in-band, raising escalation postures on "
            "behaviour outside policy envelopes.",
        ),
        (
            "AnchorPublisher",
            "KoreChain finality commitment.",
            "Batches and anchors RailSync's signed APO-advance stream "
            "onto KoreChain within the quorum finality window, "
            "providing the externally verifiable trail that a payment "
            "moved through the canonical sovereign pipeline.",
        ),
    ],
    "stablecoin": [
        (
            "StablecoinService",
            "Authoritative mint / burn / transfer surface.",
            "Sole entry point for every state change affecting "
            "Stablecoin supply. Validates the LICK quorum envelope, "
            "the reserve precondition (KoreVault posting present and "
            "cleared), and the sanctions posture before dispatching "
            "the on-chain action through KoreBridge.",
        ),
        (
            "ReserveLedger",
            "KoreVault-backed reserve book.",
            "Maintains the 1:1 reserve posture — every mint is paired "
            "with a reserve deposit posting, every burn with a "
            "compensating release. The reserve book is reconciled to "
            "KoreLedger by KoreReconcile on a continuous cadence.",
        ),
        (
            "QuorumAuthoriser",
            "Operator-quorum gate for supply changes.",
            "Requires a governance-defined quorum of LICK-signed "
            "operator envelopes for every mint above the de-minimis "
            "threshold and for every burn that releases reserve. "
            "Unilateral supply change is impossible.",
        ),
        (
            "MultiChainDispatcher",
            "Chain-native mint/burn transport.",
            "Dispatches on-chain mint, burn and transfer actions "
            "through KoreBridge to KoreChain, Ethereum, TRON (and any "
            "further sovereign chain admitted by governance). Each "
            "dispatch carries a per-chain inclusion proof envelope "
            "on return.",
        ),
        (
            "SanctionsScreener",
            "Pre-transfer OFAC / EU / UN screening.",
            "Screens counterparties at every mint, redemption and "
            "inter-chain transfer through Sentinel's live sanctions "
            "feed. A non-clear screen halts the action rather than "
            "risks a prohibited transfer; operators cannot override.",
        ),
        (
            "RedemptionCorridor",
            "Fiat-redemption dispatch.",
            "Exposes a redemption path to counterparties through "
            "KoreNet.API. Validates redemption entitlement, reserve "
            "availability and corridor posture; drives the burn and "
            "the compensating KoreVault outbound posting through "
            "KoreOrchestrator.",
        ),
        (
            "ReserveAttestor",
            "Per-epoch attested reserve report.",
            "Emits a signed, KoreChain-anchored reserve attestation "
            "every epoch: total circulating supply, total reserve "
            "balance, per-chain circulating breakdown, corridor "
            "exposures. The attestation is the canonical artefact "
            "for regulator reporting.",
        ),
        (
            "SupplyReconciler",
            "Circulating-supply independence check.",
            "Reconciles on-chain circulating supply against the "
            "authorised mint / burn record. Any divergence — "
            "unauthorised mint, unaccounted burn — raises a "
            "Sentinel CRIT-2 posture and halts further supply "
            "changes.",
        ),
        (
            "StablecoinUetrSearchService",
            "UETR-keyed supply-event lookup.",
            "Deterministic lookup across every mint / burn / "
            "transfer by UETR or KoreID counterparty. Used for "
            "regulator queries, for counterparty statements and "
            "for KoreReconcile's layer compare.",
        ),
    ],
    "koreswiftnet": [
        (
            "SwiftNetGatewayService",
            "Alliance Lite2 connectivity surface.",
            "Maintains the platform's SWIFTNet attachment, the session "
            "lifecycle, the reconnect discipline and the per-"
            "counterparty RMA state. Every outbound message leaves "
            "through this gateway; every inbound message is captured "
            "here before KoreISO20022 normalisation.",
        ),
        (
            "SwiftAllianceLite2Service",
            "Alliance Lite2 client orchestration.",
            "Drives the Alliance Lite2 runtime — LAU signing session, "
            "HSM key usage, IPsec tunnel health — and exposes a "
            "well-typed .NET surface to the rest of the module. "
            "Isolates the rest of KoreNet from Alliance Lite2 version "
            "drift.",
        ),
        (
            "UniversalOrchestrationService",
            "Saga bridge to KoreOrchestrator.",
            "Translates inbound SWIFT events into saga steps that "
            "KoreOrchestrator can advance, and composes outbound saga "
            "decisions into MX / MT dispatches. Runs with the "
            "corridor's purpose code and regulatory posture in "
            "scope.",
        ),
        (
            "StablecoinInteractionService",
            "SWIFT ⇄ Stablecoin corridor bridge.",
            "Couples SWIFT-rail finality events with Stablecoin mint / "
            "burn actions when a corridor's settlement envelope "
            "requires it (e.g. tokenised deposit corridor into a "
            "regulated counterparty). Preserves the SWIFT-side UETR "
            "through to the on-chain action.",
        ),
        (
            "KoreSwiftNetUetrSearchService",
            "SWIFT-message UETR index.",
            "UETR-keyed index over every SWIFT message the platform "
            "has processed, with inbound and outbound pointers into "
            "KoreOrchestrator saga ids. Used by regulator handover "
            "packs and by KoreReconcile for SWIFT-leg provenance.",
        ),
        (
            "MtMxTranslator",
            "Lossless MT ⇄ MX translation.",
            "Executes bidirectional translation between MT (MT103, "
            "MT202, MT202COV, MT900/910, MT940/950) and the CBPR+ "
            "MX envelopes, using KoreISO20022's canonical schemas. "
            "Round-trip equivalence is attested and anchored.",
        ),
        (
            "LauSigner",
            "Local Authentication Unit signer.",
            "Signs every outbound message with the platform's LAU "
            "key held in Azure Dedicated HSM and verifies every "
            "inbound message's LAU signature. A verification "
            "failure halts processing at ingress.",
        ),
        (
            "RmaGate",
            "Correspondent authorisation gate.",
            "Verifies the active RMA relationship with each "
            "counterparty BIC before dispatch and on every inbound "
            "message. Inserts into a sovereign-governed RMA "
            "register anchored on KoreChain.",
        ),
        (
            "CbprPlusValidator",
            "ISO 20022 CBPR+ schema gate.",
            "Validates outbound MX envelopes against CBPR+ schema "
            "and business-rule constraints through KoreISO20022 "
            "before SwiftNetGatewayService will dispatch. No "
            "validation bypass path exists.",
        ),
    ],
    "koreexchange": [
        (
            "ExchangeService",
            "Order / book / match surface.",
            "Accepts orders, maintains the central limit order book "
            "per corridor-currency pair, and runs the match engine. "
            "Every order is LICK-signed and KoreID-attested; every "
            "match emits a signed evidence record.",
        ),
        (
            "CorridorBook",
            "Per-corridor central limit order book.",
            "In-memory order book sharded by corridor-currency pair "
            "with a persistent mirror to the sovereign event store. "
            "Holds bid / ask depth, last trade, cancelled orders and "
            "the rolling integrity surveillance state.",
        ),
        (
            "MatchEngine",
            "Deterministic price-time priority matcher.",
            "Matches crossing orders on price-time priority with "
            "sub-5ms p99 latency. Deterministic replay is supported "
            "from the event store for post-hoc surveillance and "
            "regulator queries.",
        ),
        (
            "ClearingCoordinator",
            "KoreOrchestrator saga driver for settlement.",
            "On a confirmed match, composes a two-leg saga and hands "
            "it to KoreOrchestrator. Both legs must be cleared — "
            "typically DvP across KoreVault slices on one leg and "
            "KoreChain-attested tokenised value on the other — before "
            "the match moves to final.",
        ),
        (
            "IntegritySurveillanceHook",
            "Sentinel live-feed for market abuse.",
            "Streams order book events, order lifecycles and match "
            "outcomes to Sentinel's `KrptEngine` for layering, "
            "spoofing, wash-trading and quote-stuffing detection. "
            "Sentinel postures can pause the venue.",
        ),
        (
            "KoreExchangeUetrSearchService",
            "UETR-keyed trade lookup.",
            "Resolves every order, cancel, amend and match by UETR "
            "or KoreID counterparty within sub-50ms across the "
            "platform history. Supports regulator queries and "
            "counterparty statements.",
        ),
        (
            "QuorumPauseGate",
            "Governance-level venue pause control.",
            "Permits the Sovereign Operator Kore Society Sovereign "
            "DAO Cooperative to pause a book (or the entire venue) "
            "under quorum signature, halting further matches without "
            "operator intervention. Pause state is KoreChain-anchored.",
        ),
        (
            "OmniViewFeed",
            "Book-state drift publication.",
            "Publishes the per-book position state to the UV plane "
            "on a rolling cadence so that OmniView can reconcile "
            "book state against KoreVault and KoreLedger without "
            "polling the match engine directly.",
        ),
    ],
    "deadmanswitch": [
        (
            "DeadManSwitchService",
            "Surface registration and heartbeat acceptance.",
            "Registers critical operator-owned surfaces with their "
            "heartbeat envelope, tier thresholds and re-arm quorum. "
            "Accepts and validates every heartbeat tick; a tick that "
            "fails validation is treated as a missed heartbeat.",
        ),
        (
            "DeadManSwitchMonitorWorker",
            "Quiescence tier driver.",
            "Background worker that evaluates every registered "
            "surface against its heartbeat envelope and advances "
            "the tier — Warn → Throttle → Freeze → Seize — "
            "according to policy. Every transition emits a "
            "`deadman.transition` KorePulse signal.",
        ),
        (
            "DeadManSwitchWithdrawalService",
            "Extraction guard during Freeze / Seize.",
            "Blocks any KoreVault withdrawal originating from a "
            "frozen or seized surface, regardless of operator "
            "entitlement. Integrates with KoreVault's "
            "InvisibleForceValidator; the bypass path does not "
            "exist.",
        ),
        (
            "DeadManSwitchController",
            "Operator console surface.",
            "Exposes heartbeat, arming, re-arming and status "
            "endpoints over KoreNet.API behind KoreID entitlements. "
            "Every administrative call is LICK-signed and anchored; "
            "there is no silent administrative path.",
        ),
        (
            "HeartbeatValidator",
            "Envelope-bound tick validation.",
            "Validates a heartbeat against the registered envelope: "
            "operator identity, signer certificate, clock skew, "
            "sequence and LICK signature. Ticks outside envelope "
            "are rejected and counted as missed.",
        ),
        (
            "TierTransitionLog",
            "KoreChain-anchored transition evidence.",
            "Persists every tier transition — with cause (missed "
            "heartbeat, operator signal loss, policy escalation, "
            "explicit trigger), before/after tier, evidence hash — "
            "and batches the log for KoreChain anchoring inside the "
            "sovereign finality window.",
        ),
        (
            "QuorumReArmService",
            "Two-of-three operator re-arm surface.",
            "The sole lawful path to move a surface out of Freeze "
            "or Seize. Requires a fresh, time-bound, Sentinel-"
            "cleared, LICK-quorum-signed envelope. No auto-recovery "
            "exists.",
        ),
        (
            "DrIdentityMirror",
            "Cross-region fail-dark sibling.",
            "A DR peer of the module runs in the secondary region; "
            "on heartbeat loss from the primary it takes over tier "
            "evaluation so that a DeadManSwitch outage cannot "
            "silently release a frozen surface.",
        ),
        (
            "SentinelEscalator",
            "Sentinel posture integration.",
            "Raises Sentinel postures in step with tier transitions "
            "— Warn → `TIER_1_TECH_NUDGE`, Throttle → "
            "`TIER_2_OPERATIONAL_REVIEW`, Freeze → `CRIT-1` freeze, "
            "Seize → `CRIT-2` lock-down. Every posture is anchored.",
        ),
    ],
    "blockchainmonitor": [
        (
            "BlockchainMonitoringService",
            "Multi-chain monitor orchestrator.",
            "Coordinates scanners across BTC, ETH, TRON and "
            "KoreChain native chains. Holds per-chain depth and "
            "reorg policy, dispatches scanners on schedule and on "
            "notification, and aggregates the canonical observation "
            "stream.",
        ),
        (
            "BlockchainScannerService",
            "Per-chain scanner runtime.",
            "Implements the per-chain scanner contract — node "
            "client, depth tracking, mempool observation, "
            "confirmation counting, inclusion-proof construction. "
            "Backed by redundant node clients per chain to survive "
            "a single-client incident.",
        ),
        (
            "CreditProcessorService",
            "Inbound-credit dispatcher.",
            "Translates observed inbound transactions meeting the "
            "chain's confirmation envelope into `credit.observed` "
            "signals carried to RailSync for APO advancement. Does "
            "not write ledger state; signals observations.",
        ),
        (
            "BlockchainMonitorService",
            "Canonical observation surface.",
            "Exposes the canonical observation stream, the per-UETR "
            "history and the anchor-proof retrieval API. Consumers: "
            "RailSync, KoreVault, KoreAudit, Sentinel, OmniView.",
        ),
        (
            "BlockchainMonitorGrpcService",
            "gRPC façade.",
            "mTLS-authenticated RPC surface for authorised consumer "
            "modules. Provides `Observe`, `Prove`, `Replay` RPCs "
            "and streaming subscriptions for low-latency consumers "
            "such as Sentinel.",
        ),
        (
            "ReorgGuard",
            "Depth-and-reorg policy enforcer.",
            "Enforces the chain-specific confirmation depth before "
            "advancing an observation. Holds the rolling reorg "
            "tolerance envelope; on reorg past tolerance it retracts "
            "prior observations through RailSync's controlled "
            "reversal path.",
        ),
        (
            "MempoolWatchdog",
            "Pre-confirmation surveillance.",
            "Observes the mempool for high-value inbound "
            "transactions targeting platform addresses and raises "
            "early signals so operators can prepare for the "
            "post-confirmation advance. Mempool signals are never "
            "accepted as finality evidence.",
        ),
        (
            "AnchorProofVerifier",
            "KoreChain-anchor inclusion proof verifier.",
            "For every KoreChain anchor attestation that targets a "
            "public chain, verifies the inclusion proof on that "
            "public chain within the attestation envelope. A "
            "verification failure halts further anchor reliance for "
            "the affected batch.",
        ),
        (
            "SentinelAnomalyFeed",
            "Anomaly signal surface.",
            "Raises signals for mempool poisoning, suspected "
            "double-spends, unexpected reorg depths and client "
            "consensus splits. Sentinel acts on posture; "
            "BlockchainMonitor itself does not write state.",
        ),
    ],
    "koreiso20022": [
        (
            "CanonicalSchemaStore",
            "Authoritative ISO 20022 schema repository.",
            "Holds the platform's canonical ISO 20022 schema set — "
            "pacs, pain, camt, admi — at the CBPR+ migration "
            "revision. Every outbound message is validated against "
            "this store; no other store is authoritative.",
        ),
        (
            "MessageComposer",
            "CBPR+-canonical message builder.",
            "Composes outbound ISO 20022 messages from the "
            "platform's canonical saga state, applying purpose "
            "codes, LEI and regulatory annexes per corridor policy. "
            "Emits fully signed envelopes for transport modules "
            "to dispatch.",
        ),
        (
            "SchemaValidator",
            "Strict schema gate.",
            "Validates every outbound message against its schema "
            "and business-rule set before any transport module is "
            "permitted to dispatch. No leniency mode, no "
            "graceful-downgrade path.",
        ),
        (
            "BusinessRuleEngine",
            "Purpose-code · LEI · annex engine.",
            "Applies the regulatory business rules that schema "
            "alone does not enforce: purpose-code appropriateness "
            "for corridor and counterparty, LEI resolution, "
            "regulator annex completeness. Violations are "
            "surfaced as structured diagnostics.",
        ),
        (
            "MxMtEquivalenceAttestor",
            "MT ⇄ MX round-trip attestation.",
            "Attests bidirectional lossless translation between MT "
            "and MX for every corridor that requires both formats. "
            "The attestation is the only authority by which the "
            "platform is permitted to fall back from MX to MT.",
        ),
        (
            "UetrBinder",
            "Canonical UETR attachment.",
            "Ensures every outbound message carries a canonical "
            "UETR and every inbound message has its UETR captured "
            "before hand-off. The binder is the UETR source of "
            "truth for SWIFT-side traffic.",
        ),
        (
            "EvidenceRenderer",
            "Machine + human evidence pack composer.",
            "For every message produces a machine-readable "
            "canonical envelope and a human-readable PDF companion. "
            "Used by regulator handover packs and counterparty "
            "statements.",
        ),
        (
            "LegacyFormatBridge",
            "Hold-and-translate bridge for non-CBPR+ corridors.",
            "Manages corridors still on legacy MT or older MX "
            "revisions with a hold-and-translate discipline: no "
            "traffic leaves the platform without a canonical CBPR+ "
            "representation alongside.",
        ),
    ],
    "koreaudit": [
        (
            "AuditCollectorService",
            "Event fan-in surface.",
            "Receives audit-material events from every core module "
            "through KorePulse subscriptions and direct evidence "
            "envelopes. Validates the LICK envelope on every event "
            "before accepting; rejects unsigned events.",
        ),
        (
            "HashLinkStore",
            "Append-only forward-chained evidence store.",
            "Persists every accepted event as a hash-linked record "
            "keyed by event type, actor, UETR and timestamp. The "
            "predecessor hash is verified on ingest; the store "
            "does not support update or delete.",
        ),
        (
            "RetentionEngine",
            "Sovereign retention schedule enforcer.",
            "Classifies every event by regulatory class — "
            "financial posting, identity event, sovereign action, "
            "incident record — and enforces the retention schedule "
            "per class. Retention metadata accompanies every "
            "handover pack.",
        ),
        (
            "AnchorDigestPublisher",
            "KoreChain digest-anchoring.",
            "Rolls up every accepted event window into a Merkle "
            "digest and anchors the root on KoreChain. Every "
            "individual record can be independently proven against "
            "the anchored root by path proof.",
        ),
        (
            "HandoverPackComposer",
            "Regulator-grade signed pack builder.",
            "Composes handover packs on regulator request: the "
            "selected event window, the hash-chain proof, the "
            "anchor root, the retention metadata, and a canonical "
            "summary. Signed with a sovereign operator quorum and "
            "delivered through RegulatoryGateway.",
        ),
        (
            "AuditQueryService",
            "Multi-dimensional query surface.",
            "Answers authorised queries over UETR, KoreID, actor, "
            "corridor and time-window. All queries are LICK-"
            "enforced and entitlement-gated; query surfaces are "
            "themselves audit-material and recorded.",
        ),
        (
            "ChainOfCustodyVerifier",
            "ISO 27037-aligned integrity check.",
            "On every query and every handover, independently "
            "verifies the hash chain from the first returned event "
            "to the anchoring digest and back to the KoreChain "
            "anchor, reproducing the integrity guarantee for the "
            "consuming regulator.",
        ),
        (
            "SentinelIncidentMirror",
            "Incident-record capture.",
            "Captures Sentinel incident records — tier transitions, "
            "CRIT raisings, resolutions — with the full evidence "
            "envelope so that regulator packs can reproduce the "
            "platform's incident response without requiring live "
            "Sentinel access.",
        ),
        (
            "DrMirror",
            "Cross-region replica with independent anchor feed.",
            "A geographically separate replica of the store keeps "
            "its own independent anchor feed on KoreChain so that "
            "a primary-region incident cannot erase or delay "
            "audit-material evidence.",
        ),
    ],
    "koredex": [
        (
            "PoolCharterRegistry",
            "Quorum-signed pool charter store.",
            "Every trading pool is admitted through a sovereign "
            "multi-signer charter recorded here and anchored on "
            "KoreChain. Pool parameters (fee band, sanctions tier, "
            "eligibility filter, allowed corridors) are fields of the "
            "charter — a change requires a new envelope, never an "
            "in-place edit.",
        ),
        (
            "OrderAttestor",
            "Pre-fill eligibility and signature attestor.",
            "Validates the LICK envelope on every order, resolves the "
            "counterparty's KoreID entitlement for the pool, confirms "
            "APO-slice eligibility from the RailSync UV plane and "
            "stamps the order with a pre-fill attestation that the "
            "match engine will accept.",
        ),
        (
            "MatchEngine",
            "KoreChain-native deterministic matcher.",
            "Matches orders on the validator mesh using the protocol's "
            "deterministic priority rules. Match output and the "
            "resulting pool-state transition are committed in the same "
            "block; match evidence is reproducible by any authorised "
            "observer from the anchored block alone.",
        ),
        (
            "SanctionsGate",
            "Pre-fill Sentinel clearance binding.",
            "Injects a Sentinel clearance token into every order "
            "before it is eligible to fill. The token is time-bound "
            "and tier-bound; a token that expires or degrades between "
            "submission and fill halts the order at the match engine.",
        ),
        (
            "FillMirror",
            "Post-fill KoreLedger posting dispatcher.",
            "Mirrors every fill to KoreLedger as a dual-entry posting "
            "the instant the block carrying the match is final. The "
            "posting carries the block hash, the order hash and the "
            "fill hash as evidence; a fill that cannot be posted halts "
            "further matching in the affected pool.",
        ),
        (
            "DepthPublisher",
            "OmniView UV-plane pool-depth feed.",
            "Publishes per-pool depth, last-fill and drift observation "
            "to the Universal Visibility plane at sub-second cadence "
            "so OmniView, UnifiedAccountView and regulator lenses can "
            "present a consistent view without polling the chain.",
        ),
        (
            "GovernanceHook",
            "Kore Society DAO parameter-change surface.",
            "Accepts quorum-signed parameter changes (fee bands, "
            "halts, pool retirement) and applies them in the next "
            "block. Emergency halts land within one block; routine "
            "changes land at the scheduled epoch boundary.",
        ),
    ],
    "nostromanagement": [
        (
            "NostroSliceCatalog",
            "Per-correspondent slice catalogue.",
            "Holds one KoreLedger slice per nostro/vostro pair, one "
            "per currency, with the correspondent's BIC/LEI, the "
            "drift envelope, the contractual floor/ceiling and the "
            "rebalancing preference. The catalogue is the authoritative "
            "surface for every correspondent relationship.",
        ),
        (
            "DriftMonitor",
            "Continuous drift-against-envelope monitor.",
            "Computes drift against the envelope on every posting and "
            "every MT-900/910/camt.054 ingest. A breach opens a "
            "structured break in KoreReconcile and drives a Sentinel "
            "posture escalation bound to the corridor the slice "
            "serves.",
        ),
        (
            "FundingEnvelopeOrchestrator",
            "Quorum-signed funding / sweep authority.",
            "Composes the funding or sweep instruction, collects the "
            "quorum envelope, binds the UETR that will ride both the "
            "outbound payment instruction and the ledger posting, and "
            "dispatches through KoreOrchestrator under Sentinel "
            "clearance.",
        ),
        (
            "ForecastEngine",
            "Intraday liquidity forecaster.",
            "Projects the next 24 hours of required liquidity per "
            "correspondent per currency from the orchestrator's "
            "commitment book, reconciliation compensations and the "
            "corridor's expected inbound credits. Forecasts are "
            "refreshed every 15 minutes and per funding-envelope "
            "dispatch.",
        ),
        (
            "StatementReconciler",
            "MT-900/910/camt.054 ingest and match.",
            "Receives per-correspondent notifications, deterministically "
            "matches against the slice's posting stream and escalates "
            "breaks — missing notification, unexpected notification, "
            "amount or value-date mismatch — to the break workflow.",
        ),
        (
            "AnchorPublisher",
            "Per-slice daily attestation anchor.",
            "Anchors a signed digest of each slice's daily state on "
            "KoreChain so that the correspondent and any authorised "
            "observer can independently verify the platform's view of "
            "the relationship from an external root.",
        ),
    ],
    "corridormanagement": [
        (
            "CorridorCharter",
            "Quorum-signed corridor charter.",
            "The authoritative definition of a corridor: currencies, "
            "rails, hours, limits, Sentinel ladder, regulatory footing "
            "and sovereign signers. Every charter is anchored on "
            "KoreChain at admission and at every re-attestation.",
        ),
        (
            "CapabilityMatrix",
            "Per-corridor capability surface.",
            "The live machine-readable capability matrix (rails "
            "enabled, currencies routed, per-transaction limits, "
            "per-day caps, operating hours, Sentinel clearance tier "
            "required) that the ingress layer consults on every "
            "inbound request.",
        ),
        (
            "PostureController",
            "Posture state machine — Normal → Retired.",
            "Accepts quorum-signed posture transitions (Normal, "
            "Throttled, Paused, Retired), publishes the new posture "
            "to all dependent modules within 30 seconds and retains "
            "the transition envelope for audit and regulator "
            "handover.",
        ),
        (
            "ReattestationScheduler",
            "180-day re-attestation driver.",
            "Tracks the re-attestation window for every corridor and "
            "auto-throttles corridors whose window has lapsed. A "
            "refreshed charter resumes the corridor to its prior "
            "posture without requiring a full re-admission.",
        ),
        (
            "IngressBinding",
            "KoreNet.API corridor-scope enforcer.",
            "Binds ingress requests to the corridor's current posture "
            "and capability matrix before orchestration accepts them. "
            "A request mis-matching the corridor's posture is rejected "
            "with a structured diagnostic at the gateway — no module "
            "downstream sees mis-postured traffic.",
        ),
        (
            "GovernanceGate",
            "Kore Society DAO admission / retirement surface.",
            "The sovereign governance surface where corridor admission, "
            "retirement and exceptional posture transitions are "
            "decided. Every decision is recorded as a LICK-quorum "
            "envelope and anchored on KoreChain.",
        ),
    ],
    "unifiedaccountview": [
        (
            "ViewComposer",
            "Per-request consolidated view composer.",
            "On every authorised read, resolves the account-holder's "
            "slice set from KoreVault, pulls the authoritative balance "
            "from KoreLedger, overlays APO posture from RailSync and "
            "stitches the response under the caller's entitlement "
            "scope.",
        ),
        (
            "EntitlementGate",
            "KoreID entitlement enforcer.",
            "Resolves the caller's KoreID, entitlements and active "
            "lens (holder, counterparty, regulator) and enforces the "
            "scope on every field returned. An unscoped field is, by "
            "contract, never serialised.",
        ),
        (
            "RedactionOverlay",
            "Per-lens redaction composer.",
            "Applies the lens-specific redaction policy (counterparty "
            "amount bucketing, regulator transparency window, holder "
            "full detail) at serialisation time so the same backing "
            "posting can be rendered differently for different callers "
            "without maintaining duplicate state.",
        ),
        (
            "LineageResolver",
            "UETR-linked posting-lineage resolver.",
            "For a slice balance, walks the UETR-linked posting "
            "lineage back to its anchored source — genesis anchor, "
            "corridor charter, correspondent funding, reconciliation "
            "compensation — so a caller can prove the balance from "
            "the root chain of evidence.",
        ),
        (
            "PostureFreshnessMonitor",
            "UV-plane freshness enforcer.",
            "Tracks the RailSync UV feed's freshness and degrades the "
            "view to a drift-badge state (not stale-balance) whenever "
            "freshness exceeds the two-second envelope. Callers never "
            "see a balance they cannot rely on without the drift "
            "badge.",
        ),
        (
            "RegulatorLens",
            "Regulator-scoped view composer.",
            "Composes the regulator-lens view from the same backing "
            "data with the mandated transparency window, watermarks "
            "the render with the regulator's channel watermark and "
            "hands the composition to RegulatoryGateway for delivery.",
        ),
    ],
    "regulatorygateway": [
        (
            "ChannelRegistry",
            "Entitled-channel catalogue.",
            "The authoritative catalogue of regulator channels: "
            "regulator identity, evidence classes authorised, delivery "
            "endpoint, watermark scheme, retention class and the "
            "quorum signers who provisioned the channel. Every "
            "channel is anchored on KoreChain at provisioning.",
        ),
        (
            "PackComposer",
            "Canonical evidence-pack composer.",
            "Composes evidence packs from KoreAudit (events), "
            "KoreReconcile (break-resolution), KoreLedger (posting "
            "evidence), Stablecoin (supply attestations) and "
            "CorridorManagement (posture disclosure). The pack is "
            "deterministic — the same inputs produce the same "
            "canonical hash.",
        ),
        (
            "LickSealer",
            "Quorum-envelope sealer.",
            "Collects the sovereign quorum envelope over the pack's "
            "canonical hash. An unsealed pack cannot be delivered; a "
            "pack whose seal fails quorum replay is not eligible for "
            "delivery.",
        ),
        (
            "WatermarkRenderer",
            "Per-regulator watermark overlay.",
            "Applies the regulator channel's watermark scheme to the "
            "human-readable render of the pack. Watermarks are "
            "channel-bound — a pack rendered for one regulator "
            "cannot be structurally mistaken for a pack rendered for "
            "another.",
        ),
        (
            "DeliveryOrchestrator",
            "Channel-specific delivery dispatcher.",
            "Dispatches the sealed pack through the regulator's "
            "channel (TLS endpoint, SFTP drop, sovereign mail-pouch), "
            "retries under channel-specific policy and captures the "
            "regulator-acknowledgement receipt when one is returned.",
        ),
        (
            "ReceiptRegistry",
            "Delivery and acknowledgement ledger.",
            "Retains the delivery record — pack hash, channel, "
            "dispatch time, receipt if any — under the regulatory "
            "retention class managed by KoreAudit. The registry is "
            "the authoritative surface for internal compliance "
            "review and for downstream regulator queries.",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/security.py SECURITY entries
# ---------------------------------------------------------------------------

SECURITY_EXTRA: dict[str, dict] = {
    "koreledger": {
        "threats": [
            (
                "Tampering",
                "Post-commit alteration of a posting",
                "Forward-chained SHA-256 links + KoreChain anchor + external BTC/ETH attestation; any alteration breaks the chain and the next query fails verification.",
            ),
            (
                "Tampering",
                "Dual-entry invariant violation",
                "Write path enforces debit + credit = 0 in the corridor settlement currency; violation rejected pre-commit with structured diagnostic.",
            ),
            (
                "Repudiation",
                "Signer denies authorising a posting",
                "LICK envelope preserves signer KoreID, cert hash and canonical body hash on every accepted posting; forward-chained record prevents later denial.",
            ),
            (
                "Elevation of Privilege",
                "Administrative bypass to insert an unsigned posting",
                "No administrative write path exists; writes are only possible through KoreLedgerService, which enforces LICK and entitlement unconditionally.",
            ),
            (
                "Information Disclosure",
                "Leakage of posting details through search index",
                "KoreLedgerUetrSearchService enforces KoreID entitlement on every query; counterparty redaction applied at serialisation per corridor policy.",
            ),
            (
                "Denial of Service",
                "Posting surge saturating the write pipeline",
                "Per-corridor token-bucket + KEDA scale on queue depth + graceful degradation to held-state break workflow rather than rejection.",
            ),
            (
                "Spoofing",
                "Forged posting from a compromised downstream module",
                "mTLS + module-identity entitlement + LICK envelope binding; a compromised module still cannot present a valid envelope without the real signer's material.",
            ),
            (
                "Information Disclosure",
                "Replay exposing historical posting stream",
                "Replay is quorum-signed and Sentinel-cleared; replay output is delivered only to the authorised destination with a time-bound envelope.",
            ),
        ],
        "crypto": [
            "SHA-256 forward-chain on every posting",
            "BLS threshold signatures for KoreChain anchor batches",
            "HMAC-SHA256 LICK envelopes on every acceptance",
            "X.509 signer certificates from KoreID PKI, 15-minute validity",
            "mTLS TLS 1.3 between modules (ECDHE-ECDSA-AES128-GCM-SHA256)",
        ],
        "regulatory": [
            ("Basel III", "Regulatory capital postings and reporting"),
            ("IFRS 9", "Expected credit loss postings"),
            ("ISO 20022 camt.053", "Account statement composition from postings"),
            ("SOC 2 Type II", "Controls around ledger integrity"),
            ("FIPS 140-3 L3", "HSM-backed key material for LICK and anchor signatures"),
        ],
    },
    "korereconcile": {
        "threats": [
            (
                "Tampering",
                "Forged match manifest",
                "Manifests are LICK-quorum-signed and KoreChain-anchored; any tampering invalidates the anchor verification.",
            ),
            (
                "Repudiation",
                "Operator denies having resolved a break",
                "Break workflow transitions are all LICK-signed; second-operator signature required above the auto-resolvable materiality band.",
            ),
            (
                "Elevation of Privilege",
                "Direct compensating write bypassing workflow",
                "KoreReconcile has no write authority on KoreLedger; all compensations flow through KoreOrchestrator, which enforces the break-linked authorisation.",
            ),
            (
                "Denial of Service",
                "Flood of synthetic breaks",
                "Deduplication by break fingerprint + per-corridor break cap + Sentinel anomaly escalation on rate anomalies.",
            ),
            (
                "Information Disclosure",
                "Sensitive reconciliation pack leakage",
                "Handover packs are entitlement-gated, watermarked and delivered only through RegulatoryGateway channels.",
            ),
            (
                "Tampering",
                "Drift-score manipulation",
                "DriftScoreComputer is deterministic from five-layer inputs; scores are independently recomputable by auditors from the anchored manifests.",
            ),
            (
                "Spoofing",
                "Inbound break from a spoofed source",
                "Every break source carries a LICK envelope; unsigned break inputs are discarded at ingress.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK signatures on every workflow transition",
            "BLS threshold signatures on per-cycle manifests",
            "SHA-256 hash chain on break evidence envelopes",
            "KoreChain anchoring on every manifest and every resolved break",
        ],
        "regulatory": [
            ("BCBS 239", "Risk data aggregation and reporting discipline"),
            ("SOX Section 404", "Internal control over financial reporting"),
            ("ISO 27037", "Digital evidence chain of custody"),
            (
                "FATF Rec. 10",
                "Customer due diligence continuity across reconciliation breaks",
            ),
        ],
    },
    "railsync": {
        "threats": [
            (
                "Elevation of Privilege",
                "Direct APO state write bypassing RailSync",
                "Architectural — InvisibleForceValidator rejects any downstream posting whose APO state does not match RailSync's canonical record.",
            ),
            (
                "Tampering",
                "Forged APO advance observation",
                "Every advance requires a LICK-signed rail-specific evidence envelope; unsigned or mismatched envelopes are rejected at UniversalVisibilityService.",
            ),
            (
                "Repudiation",
                "Operator denies signing a reversal",
                "ReversalService requires a two-operator quorum LICK envelope and Sentinel clearance; the evidence is KoreChain-anchored.",
            ),
            (
                "Denial of Service",
                "Advance-stream saturation",
                "Per-rail ingress rate limits + priority queues per corridor criticality + fail-closed rather than fail-open on queue exhaustion.",
            ),
            (
                "Information Disclosure",
                "UETR exposure across rails",
                "UetrSyncService propagates UETR only to authorised rail adapters with entitlement-bound contracts.",
            ),
            (
                "Spoofing",
                "Restriction lift from a spoofed governance signal",
                "RestrictionOverrideService accepts only governance-quorum-signed envelopes; no single operator can lift a restriction.",
            ),
            (
                "Tampering",
                "Silent drift between RailSync state and KoreVault slice",
                "DriftEmitter publishes state continuously; OmniView raises drift-score alerts that Sentinel escalates through tier postures.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on every APO advance and reversal",
            "BLS threshold signatures for KoreChain anchor batches",
            "SHA-256 hash-chain on the advance-evidence stream",
            "mTLS TLS 1.3 between rail adapters and the UV plane",
        ],
        "regulatory": [
            ("ISO 20022 pacs.002", "Status-report mapping to APO advancement"),
            (
                "FATF Rec. 16",
                "Wire transfer accompanying information preserved through APO",
            ),
            ("PSD2 / SEPA Instant", "Finality and irrevocability discipline"),
            (
                "Basel III LCR",
                "Available vs dependable liquidity classification through APO",
            ),
        ],
    },
    "stablecoin": {
        "threats": [
            (
                "Elevation of Privilege",
                "Unauthorised mint bypassing quorum",
                "QuorumAuthoriser refuses any mint without a governance-quorum LICK envelope; de-minimis threshold is explicit per corridor.",
            ),
            (
                "Tampering",
                "Reserve book divergence from circulating supply",
                "SupplyReconciler halts further supply changes on divergence and raises Sentinel CRIT-2 posture; attestation is emitted every epoch.",
            ),
            (
                "Spoofing",
                "Redemption request from a spoofed counterparty",
                "Redemption accepts only KoreID-attested envelopes through KoreNet.API; counterparty identity is re-verified at every redemption.",
            ),
            (
                "Information Disclosure",
                "Reserve composition leakage",
                "Per-epoch attestations expose aggregate totals only; detailed reserve allocations are disclosed only to governance quorum and regulator on request.",
            ),
            (
                "Denial of Service",
                "Redemption-queue saturation",
                "Queue-depth + per-counterparty cap + fail-closed on breach; redemptions held rather than dispatched on degraded evidence.",
            ),
            (
                "Tampering",
                "Sanctions bypass on mint or transfer",
                "SanctionsScreener gate is architectural; the dispatcher has no path past a non-clear screen.",
            ),
            (
                "Repudiation",
                "Operator denies authorising a burn",
                "Every burn carries a LICK quorum envelope with signer KoreIDs; the record is KoreChain-anchored within the finality window.",
            ),
        ],
        "crypto": [
            "LICK quorum signatures on every mint and burn",
            "On-chain signatures native to the target chain (BTC / ETH / TRON / KoreChain)",
            "BLS threshold signatures on reserve attestations",
            "SHA-256 forward-chain on supply-event evidence",
        ],
        "regulatory": [
            ("MiCA (EU)", "Asset-referenced / e-money token issuance discipline"),
            ("FATF Rec. 15", "Virtual asset service provider controls"),
            ("OFAC 31 CFR", "Sanctions screening at issuance, transfer and redemption"),
            (
                "FATF Travel Rule",
                "Counterparty data accompanying virtual-asset transfers",
            ),
            ("IFRS 9", "Reserve accounting discipline"),
        ],
    },
    "koreswiftnet": {
        "threats": [
            (
                "Spoofing",
                "Inbound message without valid LAU signature",
                "LauSigner rejects inbound messages with invalid or missing LAU signatures; rejection is logged and escalated to Sentinel.",
            ),
            (
                "Tampering",
                "In-transit message modification",
                "LAU signatures cover the canonical message body; tampering invalidates the signature and halts processing.",
            ),
            (
                "Repudiation",
                "Counterparty denies sending an inbound message",
                "SWIFT's own attestation + LAU verification + KoreChain-anchored inbound record prevents repudiation.",
            ),
            (
                "Elevation of Privilege",
                "Dispatch without CBPR+ validation",
                "CbprPlusValidator sits architecturally between composition and transmission; no dispatch path bypasses validation.",
            ),
            (
                "Denial of Service",
                "SWIFTNet attachment flooding",
                "Per-session backpressure + reconnect discipline + alternate-corridor routing through KoreOrchestrator when feasible.",
            ),
            (
                "Information Disclosure",
                "Message content leakage in operator tooling",
                "Operator consoles redact PII and amount above sovereign thresholds; full content requires entitlement + LICK-signed access request.",
            ),
            (
                "Spoofing",
                "Fake RMA authorisation claim",
                "RmaGate maintains the authoritative RMA register anchored on KoreChain; unregistered counterparties are rejected regardless of claim.",
            ),
        ],
        "crypto": [
            "LAU signatures on every inbound and outbound message (SWIFT-native)",
            "HMAC-SHA256 LICK envelopes within KoreNet",
            "IPsec tunnels between KoreSwiftNet and the Alliance Lite2 runtime",
            "HSM-backed key material for LAU signing (Azure Dedicated HSM)",
        ],
        "regulatory": [
            ("SWIFT CSP / CSCF 2025", "Customer Security Controls Framework"),
            ("ISO 20022 CBPR+", "pacs / pain / camt canonical shapes"),
            ("Wolfsberg Correspondent Banking Principles", "Correspondent governance"),
            ("FATF Rec. 16", "Wire transfer accompanying information"),
        ],
    },
    "koreexchange": {
        "threats": [
            (
                "Tampering",
                "Order-book manipulation (layering / spoofing)",
                "IntegritySurveillanceHook streams live to Sentinel KrptEngine; detections raise postures up to venue pause.",
            ),
            (
                "Elevation of Privilege",
                "Trade entry without KoreID entitlement",
                "Order entry gate is KoreID-entitlement bound; unentitled parties cannot reach the book.",
            ),
            (
                "Denial of Service",
                "Order flooding",
                "Per-identity rate limits + fair-queueing + Sentinel anomaly escalation on burst rates outside envelope.",
            ),
            (
                "Tampering",
                "Match-engine determinism breach",
                "Match engine is deterministic-replayable from the event store; discrepancies between live and replay raise CRIT-2.",
            ),
            (
                "Repudiation",
                "Counterparty denies an order",
                "Every order carries a LICK envelope binding signer KoreID, price, size and intent; anchored on KoreChain.",
            ),
            (
                "Information Disclosure",
                "Pre-trade order leakage",
                "Order book visibility is entitlement-graded; L2/L3 depth is restricted by corridor policy.",
            ),
            (
                "Elevation of Privilege",
                "Venue control operations outside governance",
                "QuorumPauseGate requires a sovereign operator quorum; no single operator can pause or resume a book.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK signatures on every order and every match record",
            "BLS threshold signatures on venue-level pause / resume envelopes",
            "SHA-256 event-store hash chain",
            "mTLS between entry gates and the match engine",
        ],
        "regulatory": [
            ("MiFID II", "Market integrity, pre-and-post-trade transparency"),
            ("EMIR", "Trade reporting where applicable to corridor scope"),
            ("IOSCO Principles", "Fair and orderly markets discipline"),
            ("ISO 27037", "Evidence chain of custody for surveillance"),
        ],
    },
    "deadmanswitch": {
        "threats": [
            (
                "Denial of Service",
                "Heartbeat channel flooding to mask a genuine miss",
                "Channel is per-identity rate-limited and signature-validated; unsigned or out-of-envelope ticks count as misses.",
            ),
            (
                "Spoofing",
                "Forged heartbeat from a compromised identity",
                "HeartbeatValidator requires LICK envelope with fresh signer certificate + sequence; replayed ticks are discarded.",
            ),
            (
                "Tampering",
                "Registered envelope mutation without governance",
                "Envelope changes require the same quorum that arms the surface; the register is KoreChain-anchored.",
            ),
            (
                "Elevation of Privilege",
                "Re-arm without fresh quorum",
                "QuorumReArmService requires a fresh, time-bound, Sentinel-cleared LICK-quorum envelope; no cached authorisation accepted.",
            ),
            (
                "Denial of Service",
                "Monitor outage to delay tier transitions",
                "Active-active + DR sibling with independent heartbeat envelope + KorePulse self-monitor; monitor silence itself triggers tier posture.",
            ),
            (
                "Information Disclosure",
                "Surface-state leakage through status endpoint",
                "Status is entitlement-gated; counterparties outside the governance quorum see only coarse-grained posture.",
            ),
            (
                "Elevation of Privilege",
                "Withdrawal path bypassing withdrawal guard",
                "Architectural — DeadManSwitchWithdrawalService is invoked by InvisibleForceValidator on every KoreVault extract; no alternate path exists.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on every heartbeat, tier transition and re-arm",
            "X.509 signer certificates from KoreID PKI with short validity",
            "SHA-256 hash chain on the tier-transition log",
            "BLS threshold signatures on re-arm envelopes",
        ],
        "regulatory": [
            ("ISO 22301", "Business continuity management"),
            ("NIST SP 800-34", "Contingency planning"),
            ("SOC 2 Type II", "Availability and security controls"),
            ("ISO 27001", "Information security management system"),
        ],
    },
    "blockchainmonitor": {
        "threats": [
            (
                "Tampering",
                "False inbound credit observation",
                "ReorgGuard holds advance until confirmation depth; evidence is hashed against the canonical chain header set.",
            ),
            (
                "Denial of Service",
                "Node-client outage",
                "Redundant node clients per chain; observations require majority agreement before advance.",
            ),
            (
                "Spoofing",
                "Mempool poisoning masquerading as confirmed",
                "Mempool signals are never accepted as finality; MempoolWatchdog emits advisory only.",
            ),
            (
                "Tampering",
                "Anchor-proof forgery",
                "AnchorProofVerifier verifies inclusion on the target public chain independently of the attestation source.",
            ),
            (
                "Elevation of Privilege",
                "Credit write without RailSync advance",
                "BlockchainMonitor holds no write authority — advances flow through RailSync's UniversalVisibilityService only.",
            ),
            (
                "Information Disclosure",
                "Counterparty address leakage",
                "Observation stream redacts counterparty addresses below the governance-defined materiality threshold.",
            ),
            (
                "Denial of Service",
                "Reorg past tolerance",
                "Retraction through RailSync controlled-reversal; posture escalates through Sentinel.",
            ),
        ],
        "crypto": [
            "SHA-256 for transaction and block header hashing (native to chains)",
            "BLS threshold signatures for KoreChain anchors referenced by the verifier",
            "HMAC-SHA256 LICK envelopes on observation packets",
            "Merkle inclusion proofs for every anchored record",
        ],
        "regulatory": [
            ("FATF Rec. 15", "Virtual asset service provider observation"),
            ("FATF Travel Rule", "Counterparty data continuity through chain events"),
            ("OFAC 31 CFR", "Sanctioned-address screening at observation"),
            ("ISO 27037", "Evidence chain of custody for on-chain observations"),
        ],
    },
    "koreiso20022": {
        "threats": [
            (
                "Tampering",
                "Schema mutation outside governance",
                "CanonicalSchemaStore changes require governance-quorum LICK envelope + KoreChain anchor; tests replay prior messages against new schema before activation.",
            ),
            (
                "Elevation of Privilege",
                "Dispatch without validation",
                "SchemaValidator is architecturally required; dispatch modules reject messages not carrying a validation attestation.",
            ),
            (
                "Tampering",
                "Business-rule regression",
                "BusinessRuleEngine versioned with signed release manifests; prior-version replay protects against silent regressions.",
            ),
            (
                "Repudiation",
                "Denial of equivalence attestation",
                "MxMtEquivalenceAttestor produces LICK-signed, KoreChain-anchored attestations; no downstream fallback is possible without one.",
            ),
            (
                "Information Disclosure",
                "PII in human-readable evidence pack",
                "EvidenceRenderer redacts PII per corridor policy; full unredacted pack available only to entitlement-cleared auditors.",
            ),
            (
                "Denial of Service",
                "Validation saturation",
                "Per-corridor queue + priority by materiality + fail-closed rather than fail-open on saturation.",
            ),
        ],
        "crypto": [
            "SHA-256 hashing on canonical message envelopes",
            "HMAC-SHA256 LICK envelopes on equivalence attestations",
            "X.509 signer certificates from KoreID PKI",
            "BLS threshold signatures on schema-release manifests",
        ],
        "regulatory": [
            ("ISO 20022 CBPR+", "pacs / pain / camt canonical shapes"),
            ("FATF Rec. 16", "Wire transfer accompanying information"),
            ("SWIFT CBPR+ migration plan", "2025–2026 compatibility discipline"),
            ("ISO 20022 Message Definition Report v2", "Schema authority"),
        ],
    },
    "koreaudit": {
        "threats": [
            (
                "Tampering",
                "Post-hoc record alteration",
                "Append-only store + forward hash-chain + KoreChain digest anchor; alteration breaks the chain and fails verification.",
            ),
            (
                "Repudiation",
                "Denial of an audit-material event",
                "Collection is signature-validated at ingest; unsigned events are refused and refusal itself is audit-material.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised query of restricted record class",
                "AuditQueryService enforces KoreID entitlement on every query; queries are themselves audit-material.",
            ),
            (
                "Information Disclosure",
                "Sensitive content leakage through handover",
                "Handover packs are entitlement-gated, watermarked and delivered only through RegulatoryGateway channels.",
            ),
            (
                "Denial of Service",
                "Event-ingress saturation blocking audit writes",
                "Fail-closed posture — platform events hold when AuditCollectorService cannot accept; no event is permitted to proceed past a failed audit write.",
            ),
            (
                "Tampering",
                "Retention metadata mutation",
                "RetentionEngine class assignments are governance-signed; changes require quorum and are themselves hash-chained.",
            ),
        ],
        "crypto": [
            "SHA-256 forward hash chain on the append-only store",
            "BLS threshold signatures on KoreChain digest anchors",
            "HMAC-SHA256 LICK envelopes on every accepted event",
            "SHA-256 path proofs for individual record verification",
        ],
        "regulatory": [
            (
                "ISO 27037",
                "Identification, collection, acquisition and preservation of digital evidence",
            ),
            ("SOC 2 Type II", "Logging, monitoring, retention discipline"),
            ("GDPR / POPIA Art. 5", "Retention and erasure obligations"),
            ("FATF Rec. 11", "Record keeping (five-year minimum)"),
            ("SOX Section 404", "Internal control evidence"),
        ],
    },
    "koredex": {
        "threats": [
            (
                "Tampering",
                "Unauthorised pool parameter change",
                "Pool parameters live only in the quorum-signed charter and are anchored on KoreChain; an out-of-band change fails signature replay at admission.",
            ),
            (
                "Spoofing",
                "Forged order from an unentitled counterparty",
                "LICK envelope + KoreID entitlement resolved by OrderAttestor; unsigned or mis-entitled orders rejected pre-match.",
            ),
            (
                "Information Disclosure",
                "Pre-trade depth leakage to unentitled callers",
                "DepthPublisher feeds are scoped on the UV plane by lens; counterparty views are aggregated, regulator views full.",
            ),
            (
                "Denial of Service",
                "Order-flood targeting a pool",
                "Per-counterparty token-bucket at the attestor, per-pool rate limit at the match engine, Sentinel throttle on sustained abuse.",
            ),
            (
                "Elevation of Privilege",
                "Administrative match bypass",
                "Architectural — matches are produced only by the KoreChain-native protocol; there is no administrative match path.",
            ),
            (
                "Repudiation",
                "Counterparty denies placing a filled order",
                "LICK-signed order and block-anchored fill preserve signer identity, cert hash and canonical body hash indefinitely.",
            ),
            (
                "Tampering",
                "Post-fill posting suppression",
                "FillMirror halts further matching in a pool where a fill cannot be posted; no match can outrun its ledger posting.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on every order and charter envelope",
            "BLS threshold signatures on sovereign-quorum parameter changes",
            "SHA-256 block anchors on KoreChain carrying match and pool-state transitions",
            "X.509 counterparty certificates from KoreID PKI with short validity",
        ],
        "regulatory": [
            ("MiCA Art. 68-70", "Trading-platform authorisation and governance"),
            ("IOSCO PFMI", "Principles for financial market infrastructures"),
            ("FATF R.15", "Virtual asset service provider obligations"),
            ("ESMA MiFID II RTS 7", "Organisational requirements for trading venues"),
            ("ISO 20022", "Post-trade posting messages"),
        ],
    },
    "nostromanagement": {
        "threats": [
            (
                "Tampering",
                "Unauthorised funding or sweep",
                "Funding envelopes are quorum-signed, UETR-bound and Sentinel-cleared; no unilateral actor path exists.",
            ),
            (
                "Information Disclosure",
                "Leakage of correspondent balance detail",
                "Per-correspondent entitlement at read; counterparty redaction applied by lens; regulator lens composed only via RegulatoryGateway.",
            ),
            (
                "Spoofing",
                "Forged MT-900/910 notification",
                "StatementReconciler validates SWIFT RMA/MRA relationships and BIC-origin before match; unexpected origins open a structured break.",
            ),
            (
                "Denial of Service",
                "Forecast engine overload during intraday stress",
                "Forecast is computed on a dedicated scale-set with per-corridor partitioning; degradation falls back to the last committed forecast rather than rejection.",
            ),
            (
                "Repudiation",
                "Operator denies approving a funding envelope",
                "LICK envelopes preserve every signer's KoreID, cert hash and canonical body hash; quorum replay is anchored on KoreChain.",
            ),
            (
                "Tampering",
                "Drift-envelope tolerance alteration",
                "Drift envelopes are governance-signed fields on the slice; changes require quorum, themselves hash-chained and anchored.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on funding, sweep and drift-envelope changes",
            "SHA-256 hash chain on the per-slice posting stream",
            "BLS threshold signatures on quorum-signed sovereign funding decisions",
            "TLS 1.3 with mutual authentication on the correspondent reconciliation channel",
        ],
        "regulatory": [
            ("Basel III LCR", "Liquidity coverage ratio and HQLA posture"),
            ("Basel III NSFR", "Net stable funding ratio"),
            ("CPMI-IOSCO PFMI Principle 7", "Liquidity risk in payment systems"),
            ("FATF R.16", "Wire-transfer originator and beneficiary information"),
            ("ISO 20022 camt.054", "Bank-to-customer debit/credit notification"),
        ],
    },
    "corridormanagement": {
        "threats": [
            (
                "Tampering",
                "Out-of-charter corridor operation",
                "IngressBinding enforces the live capability matrix at the gateway; out-of-charter traffic is rejected before orchestration.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised posture transition",
                "PostureController accepts only quorum-signed transitions; no operator path exists.",
            ),
            (
                "Denial of Service",
                "Signal-storm forcing posture thrash",
                "Posture transitions carry a hysteresis window and a per-corridor minimum dwell time; Sentinel coordinates signal aggregation.",
            ),
            (
                "Repudiation",
                "Signer denies authorising a posture change",
                "LICK envelopes preserve signer KoreID, cert hash and canonical body hash; every transition is anchored on KoreChain.",
            ),
            (
                "Information Disclosure",
                "Leakage of regulator-confidential posture detail",
                "Per-regulator channel scope enforced by RegulatoryGateway; corridor posture disclosed at the transparency window mandated by the channel charter.",
            ),
            (
                "Tampering",
                "Lapsed corridor continuing to route",
                "ReattestationScheduler auto-throttles corridors whose 180-day window lapses; routing is blocked at ingress until a refreshed charter lands.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on charter admission and posture transitions",
            "BLS threshold signatures on sovereign-quorum admission and retirement decisions",
            "SHA-256 anchors on KoreChain carrying charter, re-attestation and posture envelopes",
            "TLS 1.3 with mutual authentication on the KoreNet.API ingress channel",
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 2", "Governance arrangements"),
            ("FATF R.16", "Cross-border wire-transfer obligations"),
            ("Basel III Principle 14", "Cross-border exposure management"),
            ("EU PSD2", "Authorisation and operational conduct"),
            ("ISO 22301", "Business-continuity and operational resilience"),
        ],
    },
    "unifiedaccountview": {
        "threats": [
            (
                "Information Disclosure",
                "Balance leakage to an unentitled caller",
                "EntitlementGate resolves KoreID on every read; unscoped fields are never serialised; redaction overlay applies at the serialiser.",
            ),
            (
                "Tampering",
                "Stale balance passed off as live",
                "PostureFreshnessMonitor attaches a drift badge when the UV feed exceeds the two-second envelope; callers cannot mistake stale data for live.",
            ),
            (
                "Spoofing",
                "Forged bearer on a view request",
                "KoreID attestation + mTLS on every request; bearer tokens are short-lived and anchored to the caller's KoreID.",
            ),
            (
                "Elevation of Privilege",
                "Writes attempted through the view surface",
                "Architectural — the module is read-only; there is no write path at runtime.",
            ),
            (
                "Denial of Service",
                "View saturation during market open",
                "Per-caller rate limit + read-through cache scoped by entitlement + KEDA scaling on queue depth; caches are lens-bound.",
            ),
            (
                "Repudiation",
                "Caller denies having received a balance view",
                "Every rendered view is hashed and recorded against the caller's KoreID in KoreAudit under the view-evidence retention class.",
            ),
        ],
        "crypto": [
            "TLS 1.3 with mutual authentication on every read",
            "JWT access tokens signed by KoreID with short validity and entitlement claims",
            "HMAC-SHA256 LICK envelopes on every rendered view hash recorded to KoreAudit",
            "SHA-256 canonical hash of the rendered view pinned to the caller's KoreID",
        ],
        "regulatory": [
            ("GDPR / POPIA Art. 5", "Data minimisation and purpose limitation"),
            ("PCI DSS v4.0 Req. 3", "Protect stored account data"),
            ("SOC 2 Type II", "Access-control and monitoring discipline"),
            ("ISO 27001 A.9", "Access control"),
            ("FATF R.16", "Beneficiary information completeness on regulator views"),
        ],
    },
    "regulatorygateway": {
        "threats": [
            (
                "Tampering",
                "Pack alteration in transit",
                "Packs are canonical-hashed, LICK-sealed and KoreChain-anchored; a hash mismatch at the receiving end is immediately verifiable.",
            ),
            (
                "Spoofing",
                "Forged regulator-acknowledgement receipt",
                "Receipts are bound to the channel's quorum-provisioned keying material and validated against the ChannelRegistry before ingestion.",
            ),
            (
                "Information Disclosure",
                "Evidence delivered to the wrong regulator channel",
                "ChannelRegistry scopes every pack to its authorised evidence classes; per-channel watermark prevents cross-channel confusion even if a pack leaks.",
            ),
            (
                "Repudiation",
                "Regulator denies receipt of a pack",
                "Delivery record carries dispatch hash, channel, timestamp and, where returned, the regulator-acknowledgement receipt; all anchored on KoreChain.",
            ),
            (
                "Elevation of Privilege",
                "Out-of-channel delivery attempt",
                "Delivery orchestrator accepts only channels present in the registry with valid quorum provisioning; out-of-registry channels fail pre-flight.",
            ),
            (
                "Denial of Service",
                "Pack composer saturation during an incident surge",
                "Composer is scaled by KEDA on pack-queue depth, packs are prioritised by regulatory SLA and escalation fires before the SLA window lapses.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on every pack seal",
            "BLS threshold signatures on sovereign-quorum channel provisioning",
            "SHA-256 canonical hash on the composed pack anchored on KoreChain",
            "TLS 1.3 with mutual authentication on every regulator channel endpoint",
        ],
        "regulatory": [
            (
                "FATF R.9-11",
                "Record keeping and information sharing with competent authorities",
            ),
            (
                "GDPR / POPIA Art. 6(1)(c)",
                "Processing for compliance with legal obligations",
            ),
            (
                "CPMI-IOSCO PFMI Principle 23",
                "Disclosure of rules, key procedures and market data",
            ),
            ("SOC 2 Type II", "Reporting-channel integrity"),
            ("ISO 27001 A.18", "Compliance with legal and contractual requirements"),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/operations.py OPERATIONS entries
# ---------------------------------------------------------------------------

OPERATIONS_EXTRA: dict[str, dict] = {
    "koreledger": {
        "slo": [
            ("Posting acceptance latency p99", "≤ 250 ms", "accept-to-commit"),
            ("KoreChain anchor commit p99", "≤ 60 s", "commit-to-anchor"),
            ("UETR search latency p99", "≤ 50 ms", "search index"),
            ("Hash-chain integrity", "100%", "no broken link tolerated"),
            ("Replay correctness", "100%", "genesis-to-epoch determinism"),
            ("Write-path availability", "≥ 99.99%", "rolling 30-day"),
        ],
        "runbooks": [
            (
                "Hash-chain break detected",
                "Halt write path for affected slice; dispatch Sentinel CRIT-2; replay from last valid anchor; quorum-sign repair envelope; resume after two clean cycles.",
            ),
            (
                "Anchor commit delay > 60s",
                "Check KoreChain validator mesh health; scale anchor dispatcher if queue-bound; escalate to KORS operations if validator quorum degraded.",
            ),
            (
                "Posting-rate surge",
                "Confirm KEDA scale-out on the write pool; if pipeline saturated, engage per-corridor backpressure; inform Sovereign Operator Kore Society Sovereign DAO Cooperative.",
            ),
            (
                "Slice ApoState mismatch on posting",
                "Hold posting; surface to KoreReconcile as structured break; drive resolution through KoreOrchestrator compensating saga.",
            ),
            (
                "Replay divergence from anchored digest",
                "Invoke CRIT-1 posture; freeze ledger writes; regulator-grade incident pack composed within 2h; governance quorum convened.",
            ),
        ],
        "observability": [
            "KorePulse signals: `ledger.posting.accepted`, `ledger.posting.denied`, `ledger.hashchain.break`, `ledger.anchor.committed`.",
            "Prometheus metrics: `posting_latency_seconds`, `anchor_queue_depth`, `hashchain_verifications_total`, `replay_duration_seconds`.",
            "Structured JSON logs with UETR, slice id, LICK signer hash, anchor id; debug-level disabled in production.",
            "OpenTelemetry spans from ingress through commit and anchor; federated in Azure Monitor + Grafana.",
            "Dashboards: Ledger Health, Anchor Lag, Drift Summary (OmniView feed).",
        ],
        "evidence": [
            (
                "Per-posting signed envelope",
                "LICK envelope + anchor id; persisted to append-only store",
            ),
            (
                "Per-batch KoreChain anchor record",
                "Validator-mesh quorum signature + batch id",
            ),
            (
                "Per-slice daily state attestation",
                "KoreChain-anchored digest of slice head",
            ),
            ("Replay logs", "Per-epoch NDJSON with predecessor-hash chain"),
            ("Regulator handover pack", "Composed via KoreAudit on request"),
        ],
    },
    "korereconcile": {
        "slo": [
            ("Drift score", "≤ 0.05%", "steady-state per corridor"),
            ("Auto-resolvable break MTTR p95", "≤ 30 min", "open-to-resolve"),
            ("Straight-through match rate", "≥ 99.8%", "per cycle"),
            ("Manifest anchor p99", "≤ 60 s", "post-cycle"),
            ("Cycle cadence", "intraday + event-driven", "per corridor"),
            ("Availability", "≥ 99.95%", "rolling 30-day"),
        ],
        "runbooks": [
            (
                "Drift score out of envelope",
                "Surface to Sentinel at graded posture; pause affected corridor's outbound traffic if posture reaches CRIT-1; compose incident pack.",
            ),
            (
                "Auto-resolution loop exhausted",
                "Escalate break to operator review with the five-layer snapshot; require second-operator signature on resolution.",
            ),
            (
                "Manifest anchor fail",
                "Hold next cycle; re-attempt anchor via DR sibling; escalate if two consecutive cycles fail to anchor.",
            ),
            (
                "Match-engine determinism breach",
                "Halt further cycles; replay from anchored manifest; dispatch CRIT-2 if replay does not reproduce.",
            ),
            (
                "Break backlog growth",
                "Scale break workflow workers; engage supervisor quorum if backlog exceeds policy cap.",
            ),
        ],
        "observability": [
            "KorePulse signals: `reconcile.cycle.started`, `reconcile.break.opened`, `reconcile.break.resolved`, `reconcile.drift.alert`.",
            "Metrics: `match_rate`, `break_open_count`, `break_mttr_seconds`, `drift_score`.",
            "Per-cycle manifest summary in structured logs with counts and anchors.",
            "Traces: cycle spans with per-layer child spans.",
            "Dashboards: Reconciliation Health, Drift Trajectory, Break Backlog.",
        ],
        "evidence": [
            ("Per-cycle signed manifest", "KoreChain-anchored"),
            (
                "Per-break lifecycle record",
                "Signatures on each transition persisted to KoreAudit",
            ),
            (
                "Per-resolution compensating posting",
                "Evidence via KoreOrchestrator saga",
            ),
            (
                "Regulator handover pack",
                "Composed on request, signed by governance quorum",
            ),
        ],
    },
    "railsync": {
        "slo": [
            ("APO advance latency p99", "≤ 400 ms", "observe-to-evidence"),
            ("UETR sync recovery p95", "≤ 2 s", "rail-loss-to-rebind"),
            ("Reversal dispatch p99", "≤ 5 s", "post-quorum"),
            ("UV publish cadence", "≤ 1 s", "per-UETR"),
            ("Availability", "≥ 99.99%", "rolling 30-day"),
        ],
        "runbooks": [
            (
                "Rail adapter outage",
                "Fail over to secondary adapter; hold advance for affected UETRs; surface to KoreOrchestrator for alternate-corridor evaluation.",
            ),
            (
                "APO state stuck in VISIBLE",
                "Check rail evidence matcher; run diagnostic via UetrSyncService; escalate to corridor operations if > 4× SLA.",
            ),
            (
                "Silent reversal attempt",
                "InvisibleForceValidator rejects; log and raise Sentinel CRIT-1; review operator signature chain for compromise.",
            ),
            (
                "Restriction override request",
                "Confirm governance-quorum LICK envelope + Sentinel clearance; if any element missing, refuse and anchor refusal.",
            ),
            (
                "Drift-score alarm on a corridor",
                "Hold new advances in affected direction; replay from last anchor; engage KoreReconcile break workflow.",
            ),
        ],
        "observability": [
            "KorePulse signals: `railsync.apo.advanced`, `railsync.apo.reversed`, `railsync.restriction.changed`, `universal_visibility.drift`.",
            "Metrics: `apo_advance_latency_ms`, `reversal_count`, `uetr_sync_latency_ms`, `drift_score_per_corridor`.",
            "Per-advance LICK envelope summary + evidence source in structured logs.",
            "Traces: end-to-end from rail observation to anchor commit.",
            "Dashboards: APO Lifecycle, Reversal Trail, UV Drift.",
        ],
        "evidence": [
            ("Per-advance signed envelope", "Rail evidence source + LICK envelope"),
            (
                "Per-reversal quorum envelope",
                "Two-of-N operator signatures + Sentinel clearance",
            ),
            (
                "Per-corridor UV publication log",
                "Published continuously, anchored hourly",
            ),
            ("Anchor batches on KoreChain", "Advance and reversal streams"),
        ],
    },
    "stablecoin": {
        "slo": [
            ("Mint latency p99", "≤ 60 s", "quorum-to-chain confirm"),
            ("Burn latency p99", "≤ 60 s", "instruction-to-chain confirm"),
            ("Reserve attestation cadence", "≤ 1 h", "every epoch"),
            ("Reserve ratio", "≥ 100.00%", "at every attestation"),
            ("Sanctions pre-transfer pass-rate", "≥ 99.9%", "per cycle"),
            ("Availability", "≥ 99.99%", "rolling 30-day"),
        ],
        "runbooks": [
            (
                "Reserve ratio drift",
                "Halt further mint; alert Sovereign Operator quorum; reconcile via KoreReconcile five-layer compare; reserve top-up through KoreVault.",
            ),
            (
                "Mint quorum failure",
                "Refuse mint; log incident; escalate to governance; no retry without fresh quorum envelope.",
            ),
            (
                "On-chain mint confirmation miss",
                "ReorgGuard holds advance; re-dispatch at next confirmation window; escalate after 3× SLA.",
            ),
            (
                "Sanctions screen degraded",
                "Fail-closed on transfers; hold redemptions; alert Sentinel; restore from DR feed.",
            ),
            (
                "Supply divergence from authorised record",
                "SupplyReconciler halts supply changes; Sentinel CRIT-2; governance-quorum investigation pack composed.",
            ),
        ],
        "observability": [
            "KorePulse signals: `stablecoin.mint.authorised`, `stablecoin.burn.authorised`, `stablecoin.redemption.started`, `stablecoin.reserve.attested`.",
            "Metrics: `reserve_ratio`, `mint_latency_seconds`, `burn_latency_seconds`, `sanctions_pass_rate`.",
            "Per-event LICK quorum signature set + anchor id in structured logs.",
            "Traces: mint / burn sagas end-to-end across chains.",
            "Dashboards: Reserve Posture, Supply Delta, Redemption Queue.",
        ],
        "evidence": [
            (
                "Per-mint / per-burn LICK quorum envelope",
                "Chain inclusion proof + anchor id",
            ),
            ("Per-epoch reserve attestation", "KoreChain-anchored; regulator-facing"),
            ("Per-redemption saga evidence", "Via KoreOrchestrator"),
            ("Regulator reserve-attestation handover pack", "Governance-quorum signed"),
        ],
    },
    "koreswiftnet": {
        "slo": [
            ("Inbound LAU verify p99", "≤ 50 ms", "per message"),
            ("Outbound LAU sign p99", "≤ 80 ms", "per message"),
            ("Translation round-trip p99", "≤ 120 ms", "MT/MX per message"),
            ("Corridor availability", "≥ 99.95%", "per SWIFTNet attachment"),
            ("UETR outbound propagation", "100%", "per dispatch"),
        ],
        "runbooks": [
            (
                "SWIFTNet attachment outage",
                "Reconnect via Alliance Lite2 failover session; hold outbound queue; alert GBCC to inform correspondents; evaluate alternate corridor.",
            ),
            (
                "LAU verify failure",
                "Reject inbound; escalate to Sentinel; contact counterparty bank for re-send with corrected LAU.",
            ),
            (
                "CBPR+ validation failure",
                "Return diagnostic to KoreOrchestrator saga; do not dispatch; surface to corridor operations if pattern.",
            ),
            (
                "MX→MT fallback request",
                "Verify MxMtEquivalenceAttestor clearance; refuse without; anchor refusal.",
            ),
            (
                "RMA register update",
                "Require governance quorum; anchor the register change on KoreChain; propagate to RmaGate.",
            ),
        ],
        "observability": [
            "KorePulse signals: `swift.inbound.received`, `swift.outbound.dispatched`, `swift.lau.failure`, `swift.cbpr.validation.failure`.",
            "Metrics: `lau_verify_latency_ms`, `lau_sign_latency_ms`, `translation_latency_ms`, `corridor_availability`.",
            "Per-message UETR, LAU status, translation attestation, dispatch id in structured logs.",
            "Traces: ingress-to-dispatch spans.",
            "Dashboards: SWIFT Corridor Health, LAU Status, CBPR+ Validation.",
        ],
        "evidence": [
            ("Per-message LAU signature record", "Persisted with message body hash"),
            (
                "Per-message MT/MX equivalence attestation",
                "Where applicable, KoreChain-anchored",
            ),
            ("Per-corridor RMA register", "Anchor history on KoreChain"),
            ("Regulator handover packs", "Composed from message store on request"),
        ],
    },
    "koreexchange": {
        "slo": [
            ("Match latency p99", "≤ 5 ms", "in-book"),
            ("Clearing finality", "≤ 30 s", "match-to-anchor"),
            ("Order acceptance p99", "≤ 20 ms", "entry gate"),
            ("Integrity-signal MTTR", "≤ 2 min", "post-Sentinel surface"),
            ("Availability", "≥ 99.99%", "rolling 30-day"),
        ],
        "runbooks": [
            (
                "Abuse pattern detected",
                "Sentinel raises posture; QuorumPauseGate pauses book on governance quorum; composes incident pack.",
            ),
            (
                "Clearing leg fail",
                "Retry via KoreOrchestrator saga; on second fail escalate to operations; compose break if third fail.",
            ),
            (
                "Book-state drift on OmniView",
                "Reconcile against event store; if discrepancy, replay from last anchor.",
            ),
            (
                "Entry-gate entitlement mismatch",
                "Reject order; require KoreID refresh; escalate to counterparty if recurring.",
            ),
            (
                "Match-engine latency breach",
                "Scale matching shard; engage DR sibling if p99 remains breached for > 5 min.",
            ),
        ],
        "observability": [
            "KorePulse signals: `exchange.order.accepted`, `exchange.match.confirmed`, `exchange.venue.paused`, `exchange.integrity.alert`.",
            "Metrics: `match_latency_us`, `clearing_latency_seconds`, `integrity_alert_count`, `book_depth`.",
            "Per-order LICK signature + KoreID + anchor id in structured logs; per-match evidence envelope.",
            "Traces: match → saga → clearing → anchor.",
            "Dashboards: Venue Health, Match Latency, Integrity Alerts.",
        ],
        "evidence": [
            ("Per-order signed envelope", "LICK envelope + KoreID + intent hash"),
            (
                "Per-match signed evidence record",
                "KoreChain anchored within finality window",
            ),
            ("Per-venue-pause governance envelope", "Quorum signers + reason"),
            (
                "Per-surveillance-alert incident pack",
                "Anchored + entitlement-delivered",
            ),
        ],
    },
    "deadmanswitch": {
        "slo": [
            ("Heartbeat acceptance p99", "≤ 50 ms", "per tick"),
            ("Tier transition", "≤ 5 s", "post-threshold breach"),
            ("Re-arm path", "≤ 60 s", "quorum-to-arm confirm"),
            ("DR failover", "≤ one heartbeat envelope", "primary silence"),
            ("Availability", "≥ 99.99%", "rolling 30-day"),
        ],
        "runbooks": [
            (
                "Missed heartbeat",
                "Advance to next tier per registered envelope; emit `deadman.transition`; alert operator and Sentinel.",
            ),
            (
                "Extraction attempt from frozen surface",
                "WithdrawalService blocks; log as audit-material; escalate Sentinel CRIT-1.",
            ),
            (
                "Primary monitor silence",
                "DR sibling takes over evaluation within envelope; governance-quorum investigation pack composed.",
            ),
            (
                "Re-arm request",
                "Validate quorum + Sentinel clearance + time-bound envelope; refuse without; anchor refusal.",
            ),
            (
                "Clock-skew alarm",
                "Sync against sovereign time source; ticks outside envelope counted as misses; escalate if sustained.",
            ),
        ],
        "observability": [
            "KorePulse signals: `deadman.tick.received`, `deadman.tick.missed`, `deadman.transition`, `deadman.rearm.completed`.",
            "Metrics: `heartbeat_latency_ms`, `tier_transition_count`, `rearm_latency_seconds`, `dr_failover_events`.",
            "Per-tick LICK envelope summary; per-transition cause and evidence in structured logs.",
            "Traces: tick → validate → tier-evaluate → emit.",
            "Dashboards: Surface Posture, Tier Transitions, Re-arm Trail.",
        ],
        "evidence": [
            ("Per-tick LICK envelope", "Persisted with sequence and cert thumbprint"),
            ("Per-transition signed record", "KoreChain anchored"),
            ("Per-re-arm quorum envelope", "Sentinel clearance id + time-bound expiry"),
            ("DR-failover operational log", "Cross-region replication attested"),
        ],
    },
    "blockchainmonitor": {
        "slo": [
            (
                "Observation-to-advance",
                "≤ chain envelope",
                "per-chain confirmation policy",
            ),
            ("Anchor-proof verification p99", "≤ 30 s", "per anchor batch"),
            (
                "Reorg tolerance",
                "≥ 6 BTC / 12 ETH / 20 TRON / 2 KoreChain",
                "governance policy",
            ),
            ("Mempool watch latency p95", "≤ 3 s", "per target address"),
            ("Availability", "≥ 99.95%", "per chain"),
        ],
        "runbooks": [
            (
                "Reorg past tolerance",
                "Retract prior observations through RailSync controlled-reversal; raise Sentinel posture; compose incident pack.",
            ),
            (
                "Node-client outage",
                "Redirect to redundant client; if majority lost, pause chain observations until restored.",
            ),
            (
                "Anchor-proof verification fail",
                "Halt anchor reliance for affected batch; escalate to KoreChain operations; re-verify after re-anchoring.",
            ),
            (
                "Mempool poisoning pattern",
                "Sentinel raises TIER_2; tighten pre-confirmation thresholds; compose advisory pack.",
            ),
            (
                "Credit-processor backlog",
                "Scale credit processor; evaluate per-chain policy for depth adjustment.",
            ),
        ],
        "observability": [
            "KorePulse signals: `chain.observation`, `chain.credit.observed`, `chain.reorg.detected`, `chain.anchor.verified`.",
            "Metrics: `observation_latency_seconds`, `credit_queue_depth`, `reorg_depth`, `anchor_verify_latency_ms`.",
            "Per-observation txid, depth, client, LICK envelope in structured logs.",
            "Traces: observe → classify → prove → signal.",
            "Dashboards: Per-Chain Depth, Credit Queue, Anchor Verification.",
        ],
        "evidence": [
            ("Per-observation signed envelope", "Observer KoreID + LICK"),
            ("Per-credit inclusion proof envelope", "Merkle path + header set"),
            ("Per-anchor verification record", "KoreChain + public-chain inclusion"),
            ("Per-reorg retraction trail", "Via RailSync controlled-reversal"),
        ],
    },
    "koreiso20022": {
        "slo": [
            ("Schema validation p99", "≤ 60 ms", "per message"),
            ("Business-rule evaluation p99", "≤ 40 ms", "per message"),
            ("Equivalence attestation p99", "≤ 200 ms", "per MT/MX pair"),
            ("Render latency p95", "≤ 80 ms", "per evidence pack"),
            ("Availability", "≥ 99.99%", "rolling 30-day"),
        ],
        "runbooks": [
            (
                "Schema release",
                "Governance quorum + regression replay + anchor activation; old schema retained for replay fidelity.",
            ),
            (
                "Validation spike",
                "Diagnose upstream saga producing malformed messages; fail-closed rather than fail-open.",
            ),
            (
                "Equivalence attestor disagreement",
                "Halt fallback; hold traffic at MX; escalate to KoreISO20022 operations.",
            ),
            (
                "Business-rule regression report",
                "Version manifest with LICK signature + KoreChain anchor; activate only after regression suite passes.",
            ),
            (
                "Render-pipeline outage",
                "Fail-closed on evidence pack emission; downstream consumers hold until restored.",
            ),
        ],
        "observability": [
            "KorePulse signals: `iso20022.message.validated`, `iso20022.message.rejected`, `iso20022.equivalence.attested`.",
            "Metrics: `validation_latency_ms`, `business_rule_latency_ms`, `attestation_latency_ms`, `render_latency_ms`.",
            "Per-message UETR + schema + decision in structured logs.",
            "Traces: compose → validate → business-rule → render.",
            "Dashboards: Validation Health, Schema Activity, Equivalence Posture.",
        ],
        "evidence": [
            ("Per-message validation attestation", "LICK envelope + canonical hash"),
            (
                "Per-message equivalence attestation",
                "Where applicable, KoreChain-anchored",
            ),
            ("Per-release schema manifest", "Governance-quorum signed + anchored"),
            ("Regulator handover packs", "Drawn from message store on request"),
        ],
    },
    "koreaudit": {
        "slo": [
            ("Event ingest p99", "≤ 100 ms", "per event"),
            ("Hash-chain verification p99", "≤ 200 ms", "on query"),
            ("Anchor digest cadence", "≤ 5 min", "per event window"),
            ("Handover SLA", "≤ 72 h", "per regulator request"),
            ("Record-link integrity", "100%", "no broken link tolerated"),
        ],
        "runbooks": [
            (
                "Event-ingest saturation",
                "Scale collector; fail-closed on failure — platform events hold; compose incident pack.",
            ),
            (
                "Hash-chain verification failure",
                "Sentinel CRIT-1; halt query responses for affected record class; replay from anchor.",
            ),
            (
                "Handover request",
                "Compose pack with retention metadata + integrity proof; governance-quorum-sign; deliver through RegulatoryGateway.",
            ),
            (
                "Retention schedule update",
                "Governance-quorum LICK envelope + anchor; apply forward; legacy retention unchanged.",
            ),
            (
                "DR mirror lag",
                "Alert if lag exceeds envelope; pause primary anchor emission until lag recovers.",
            ),
        ],
        "observability": [
            "KorePulse signals: `audit.event.accepted`, `audit.event.denied`, `audit.anchor.committed`, `audit.handover.composed`.",
            "Metrics: `ingest_latency_ms`, `verification_latency_ms`, `anchor_cadence_seconds`, `handover_time_hours`.",
            "Per-event id + class + hash-link verification state in structured logs.",
            "Traces: ingest → hash-link → anchor.",
            "Dashboards: Audit Health, Anchor Cadence, Handover Activity.",
        ],
        "evidence": [
            ("Per-event signed record", "Predecessor hash + LICK envelope"),
            ("Per-window anchor digest", "KoreChain Merkle root"),
            ("Per-handover signed pack", "Retention metadata + integrity proof"),
            (
                "DR mirror integrity attestations",
                "Cross-region independent anchor feed",
            ),
        ],
    },
    "koredex": {
        "slo": [
            ("Order acceptance p99", "≤ 150 ms", "submit-to-attestor"),
            ("Match latency p99", "≤ 2 s", "block-finality bound"),
            ("Fill-to-posting latency p99", "≤ 1 s", "fill-to-KoreLedger"),
            ("Sanctions pass-rate", "≥ 99.9%", "pre-fill clearance success"),
            ("Pool availability", "99.95%", "trading hours"),
        ],
        "runbooks": [
            (
                "Pool halt on CRIT signal",
                "PostureController halts the pool within one block; depth feed flags HALTED; counterparty notifications dispatched via OmniView.",
            ),
            (
                "Match engine lag",
                "Scale validator-adjacent attestor pods, drain the matcher queue, pause order acceptance if the 2s p99 budget is breached for more than 60s.",
            ),
            (
                "Charter parameter change",
                "Collect quorum envelope, anchor on KoreChain, publish to the matcher at the next epoch boundary; emergency halts land within one block.",
            ),
            (
                "Sanctions clearance outage",
                "Pool halts automatically via SanctionsGate fail-closed; orders in flight are rolled back; resumption requires Sentinel green signal.",
            ),
        ],
        "observability": [
            "KorePulse signals: `dex.order.accepted`, `dex.order.denied`, `dex.match.committed`, `dex.fill.mirrored`, `dex.pool.halted`.",
            "Metrics: `order_attest_latency_ms`, `match_latency_ms`, `fill_post_latency_ms`, `pool_depth_usd`, `sanctions_pass_rate`.",
            "Per-order UETR + counterparty KoreID + charter id in structured logs.",
            "Traces: submit → attest → match → fill → mirror.",
            "Dashboards: DEX Health, Pool Depth, Match Latency, Sanctions Pass-Rate.",
        ],
        "evidence": [
            ("Per-order LICK envelope", "Counterparty signature + entitlement proof"),
            ("Per-fill block anchor", "KoreChain block hash + fill hash"),
            ("Per-pool charter envelope", "Quorum signers + parameter set"),
            ("Per-halt posture transition", "LICK-sealed governance envelope"),
        ],
    },
    "nostromanagement": {
        "slo": [
            ("Funding dispatch p99", "≤ 5 min", "envelope-to-rail"),
            ("Statement match rate", "≥ 99.5%", "MT-900/910/camt.054 auto-match"),
            ("Drift breach detection p99", "≤ 30 s", "breach-to-break"),
            ("Forecast refresh cadence", "≤ 15 min", "intraday projection"),
            ("Slice availability", "99.95%", "correspondent-hour window"),
        ],
        "runbooks": [
            (
                "Drift-envelope breach",
                "DriftMonitor opens a break in KoreReconcile, Sentinel posture on the corridor steps up, FundingEnvelopeOrchestrator drafts a corrective envelope for quorum approval.",
            ),
            (
                "Missing correspondent notification",
                "StatementReconciler flags the gap after the expected-arrival window lapses; corridor operator is paged; fallback is MT-199 enquiry to the correspondent.",
            ),
            (
                "Forecast divergence",
                "Divergence above the configured threshold pauses auto-funding and escalates to governance; manual envelope composition remains available under quorum.",
            ),
            (
                "Nostro anchor failure",
                "Per-slice daily anchor failure escalates to KoreChain operations; slice continues under extended audit scrutiny until anchor recovers.",
            ),
        ],
        "observability": [
            "KorePulse signals: `nostro.funding.dispatched`, `nostro.statement.matched`, `nostro.drift.breached`, `nostro.forecast.refreshed`.",
            "Metrics: `funding_latency_ms`, `statement_match_rate`, `drift_bps`, `forecast_err_bps`.",
            "Per-slice BIC + LEI + currency + corridor in structured logs.",
            "Traces: envelope → Sentinel → rail → statement → reconcile.",
            "Dashboards: Nostro Health, Drift Posture, Forecast Accuracy, Statement Match.",
        ],
        "evidence": [
            ("Per-funding quorum envelope", "Signers + UETR + Sentinel clearance"),
            ("Per-slice daily anchor", "KoreChain-anchored state digest"),
            ("Per-break resolution", "KoreReconcile compensation posting"),
            ("Per-corridor drift report", "Regulatory delivery via RegulatoryGateway"),
        ],
    },
    "corridormanagement": {
        "slo": [
            ("Posture propagation p99", "≤ 30 s", "transition-to-ingress"),
            ("Capability matrix freshness", "≤ 5 s", "matrix-at-ingress"),
            ("Re-attestation detection", "≤ 1 day", "lapsed window to auto-throttle"),
            (
                "Charter admission throughput",
                "≥ 1 corridor / hour",
                "sovereign-quorum cadence",
            ),
            ("Corridor availability", "99.99%", "Normal-posture window"),
        ],
        "runbooks": [
            (
                "Emergency posture transition",
                "PostureController accepts the quorum envelope, publishes within one block, updates the live capability matrix and notifies downstream modules within the 30s budget.",
            ),
            (
                "Lapsed re-attestation",
                "ReattestationScheduler auto-throttles the corridor; governance is paged; a refreshed charter envelope restores the prior posture on admission.",
            ),
            (
                "Regulator posture disclosure",
                "PackComposer produces a corridor-posture pack through RegulatoryGateway on the regulator's entitled channel within the disclosure SLA.",
            ),
            (
                "Charter retirement",
                "PostureController transitions Normal → Retired through an intermediate Paused window; ingress is blocked at Retired; residual obligations drain through the orchestrator's corridor runoff path.",
            ),
        ],
        "observability": [
            "KorePulse signals: `corridor.charter.admitted`, `corridor.posture.transitioned`, `corridor.reattestation.refreshed`, `corridor.ingress.rejected`.",
            "Metrics: `posture_propagation_ms`, `matrix_freshness_ms`, `reattestation_lag_days`, `ingress_reject_rate`.",
            "Per-corridor id + currency pair + posture in structured logs.",
            "Traces: charter → anchor → matrix → ingress.",
            "Dashboards: Corridor Posture, Re-attestation Window, Ingress Rejection, Governance Queue.",
        ],
        "evidence": [
            ("Per-charter quorum envelope", "Sovereign signers + parameter set"),
            ("Per-transition LICK envelope", "Signer identity + transition reason"),
            ("Per-corridor anchor digest", "KoreChain charter + re-attestation hash"),
            ("Per-regulator posture pack", "Delivered via RegulatoryGateway"),
        ],
    },
    "unifiedaccountview": {
        "slo": [
            ("View compose p99", "≤ 250 ms", "request-to-render"),
            ("UV freshness p99", "≤ 2 s", "posting-to-view"),
            (
                "Entitlement-enforcement integrity",
                "100%",
                "no unscoped field serialised",
            ),
            ("Lineage resolve p95", "≤ 500 ms", "slice-to-root"),
            ("View availability", "99.95%", "read window"),
        ],
        "runbooks": [
            (
                "UV-plane staleness",
                "PostureFreshnessMonitor attaches a drift badge; entitled operators see the underlying RailSync health; callers continue to receive views with the badge until freshness recovers.",
            ),
            (
                "Entitlement resolver outage",
                "ViewComposer fails closed; callers receive a structured diagnostic; no partial views are served. KoreID operations is paged.",
            ),
            (
                "Read-saturation event",
                "Per-caller token-bucket tightens; the lens-scoped cache is extended; read-side KEDA scaling lifts composer replicas.",
            ),
            (
                "Regulator lens composition",
                "RegulatorLens composes the lens-scoped render, watermarks by channel and hands off to RegulatoryGateway; the hash of the rendered view is anchored for the caller's audit.",
            ),
        ],
        "observability": [
            "KorePulse signals: `uav.view.rendered`, `uav.view.denied`, `uav.freshness.degraded`, `uav.lineage.resolved`.",
            "Metrics: `compose_latency_ms`, `uv_freshness_ms`, `cache_hit_rate`, `lineage_depth`.",
            "Per-call KoreID + lens + account-slice scope in structured logs.",
            "Traces: request → entitlement → compose → redact → serialise.",
            "Dashboards: View Health, UV Freshness, Entitlement Denials, Lens Coverage.",
        ],
        "evidence": [
            ("Per-view rendered-hash record", "KoreID + lens + canonical hash"),
            ("Per-denial structured record", "Entitlement gap + policy reason"),
            (
                "Per-regulator-lens render",
                "Watermarked and delivered via RegulatoryGateway",
            ),
            ("Per-lineage resolve trace", "UETR-walk anchored to root"),
        ],
    },
    "regulatorygateway": {
        "slo": [
            ("Pack compose p99", "≤ 10 min", "trigger-to-seal"),
            ("Delivery-success rate", "≥ 99.9%", "sealed packs delivered"),
            ("Regulator acknowledgement latency p95", "≤ 24 h", "dispatch-to-receipt"),
            ("Receipt-registry integrity", "100%", "no lost receipt"),
            ("Channel availability", "99.99%", "entitled channel uptime"),
        ],
        "runbooks": [
            (
                "SLA-window escalation",
                "A pack that cannot be delivered within its SLA escalates to governance; the regulator is notified of the delay; remediation proceeds under the channel's exception protocol.",
            ),
            (
                "Sealing failure",
                "LickSealer fails closed; pack is held; signing-quorum refresh is paged; delivery is only resumed once a clean seal lands.",
            ),
            (
                "Channel provisioning / rotation",
                "ChannelRegistry admits a quorum-signed channel envelope, rotates keying material without break, anchors the new channel on KoreChain.",
            ),
            (
                "Rejected acknowledgement",
                "A regulator-rejected acknowledgement opens an incident; the pack is recomposed from source modules and re-delivered; the rejection envelope is preserved in the registry.",
            ),
        ],
        "observability": [
            "KorePulse signals: `reg.pack.composed`, `reg.pack.sealed`, `reg.pack.delivered`, `reg.pack.acknowledged`, `reg.pack.rejected`.",
            "Metrics: `compose_latency_ms`, `seal_latency_ms`, `delivery_latency_ms`, `ack_latency_s`, `ack_success_rate`.",
            "Per-pack channel id + pack hash + regulator id in structured logs.",
            "Traces: source-modules → compose → seal → render → dispatch → ack.",
            "Dashboards: Regulator SLA Window, Delivery Health, Channel Posture, Receipt Registry.",
        ],
        "evidence": [
            ("Per-pack canonical hash", "Deterministic composition record"),
            ("Per-pack LICK seal", "Sovereign-quorum envelope"),
            (
                "Per-channel provisioning envelope",
                "Regulator identity + key material anchor",
            ),
            ("Per-delivery receipt", "Dispatch hash + regulator acknowledgement"),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/interfaces.py INTERFACES entries
# Each tuple: (title, language_hint, code_block)
# ---------------------------------------------------------------------------

INTERFACES_EXTRA: dict[str, list[tuple[str, str, str]]] = {
    "koreledger": [
        (
            "Posting acceptance (gRPC)",
            "proto",
            """rpc AcceptPosting(PostingEnvelope) returns (PostingReceipt);

message PostingEnvelope {
  string uetr = 1;                 // canonical UETR
  string corridor_id = 2;
  repeated PostingLeg legs = 3;    // debit + credit, must sum to zero
  string settlement_currency = 4;
  LickEnvelope lick = 5;           // signer KoreID + signature
  int64  observed_at_utc_ms = 6;
}

message PostingLeg {
  string account_slice_id = 1;
  string side = 2;                 // "DEBIT" | "CREDIT"
  string amount = 3;               // minor units, fixed-point
  string purpose_code = 4;         // ISO 20022 purpose code
}

message PostingReceipt {
  string posting_id = 1;
  string predecessor_hash = 2;     // SHA-256 forward-chain link
  string this_hash = 3;
  string anchor_id = 4;            // KoreChain anchor batch id
  int64  committed_at_utc_ms = 5;
}
""",
        ),
        (
            "UETR search (JSON)",
            "json",
            """GET /v1/ledger/search?uetr=97ddef1a-57b5-4a3d-9e2b-9b0c4f8b7a11
Authorization: Bearer <koreid-token>
x-lick-signature: <hmac-sha256>

{
  "uetr": "97ddef1a-57b5-4a3d-9e2b-9b0c4f8b7a11",
  "corridor_id": "ZA-USD-CBPR",
  "postings": [
    {
      "posting_id": "pst_01HQY4X2Z0N6JQ4ZR0M9YX6V8K",
      "committed_at": "2026-04-19T09:12:41.223Z",
      "anchor_id": "kcn_0x4f9a...c1",
      "legs": [
        {"slice": "acct_za_nostro_usd", "side": "DEBIT",  "amount": "5000000000"},
        {"slice": "acct_za_corridor_usd_outbound", "side": "CREDIT", "amount": "5000000000"}
      ]
    }
  ]
}
""",
        ),
        (
            "Hash-chain integrity check",
            "bash",
            """# Verify the forward-chain integrity of a slice from genesis to head.
koreledger verify-slice \\
    --slice acct_za_nostro_usd \\
    --from genesis \\
    --to head \\
    --signer-manifest /etc/koreid/signers.yaml

# On success: '0 broken links across N postings; head hash: 0x...'
# On failure: exit 1 with break at posting_id and prior/expected hashes.
""",
        ),
        (
            "Replay (admin, quorum-signed)",
            "bash",
            """koreledger replay \\
    --from anchor kcn_0x4f9a...c1 \\
    --to head \\
    --output /var/evidence/replay/$(date +%s).ndjson \\
    --sentinel-clearance $(sentinel clearance --scope replay) \\
    --quorum-envelope @/tmp/quorum.jws
""",
        ),
    ],
    "korereconcile": [
        (
            "Match cycle manifest (canonical)",
            "json",
            """{
  "manifest_id": "rcm_01HQY5D1Z1AQKPE8H3V4M2B7WX",
  "cycle_at": "2026-04-19T08:00:00Z",
  "window": {"from": "2026-04-19T07:00:00Z", "to": "2026-04-19T08:00:00Z"},
  "corridor_id": "ZA-USD-CBPR",
  "layers_checked": ["core", "kore", "chain", "mirror", "uv"],
  "uetr_count": 18432,
  "agreement_hash": "0x61a8b2f0...c4",
  "breaks_opened": 3,
  "drift_score": 0.0012,
  "anchor_id": "kcn_0x5aa1...7d",
  "quorum_signers": ["kid:op_za_1", "kid:op_za_2", "kid:op_recon_primary"]
}
""",
        ),
        (
            "Break lifecycle (gRPC stream)",
            "proto",
            """service KoreReconcile {
  rpc StreamBreaks(StreamBreaksRequest) returns (stream BreakEvent);
  rpc ResolveBreak(BreakResolution) returns (BreakReceipt);
}

message BreakEvent {
  string break_id = 1;
  string uetr = 2;
  string stage = 3;                // OPEN | TRIAGE | ASSIGN | RESOLVE | ANCHOR
  FiveLayerSnapshot snapshot = 4;
  LickEnvelope lick = 5;
  int64  emitted_at_utc_ms = 6;
}

message BreakResolution {
  string break_id = 1;
  string compensating_saga_id = 2; // KoreOrchestrator saga driving compensation
  LickEnvelope operator_a = 3;
  LickEnvelope operator_b = 4;     // required above auto-resolvable band
  string sentinel_clearance_id = 5;
}
""",
        ),
        (
            "Drift alert (KorePulse)",
            "yaml",
            """event: reconcile.drift.alert
emitted_at: 2026-04-19T08:05:14Z
corridor_id: ZA-USD-CBPR
drift_score: 0.0121
envelope:
  steady_state_max: 0.0050
  posture_threshold: 0.0100
  emergency_threshold: 0.0200
sentinel_posture: TIER_2_OPERATIONAL_REVIEW
supporting_manifest: rcm_01HQY5D1Z1AQKPE8H3V4M2B7WX
""",
        ),
    ],
    "railsync": [
        (
            "APO advance (gRPC)",
            "proto",
            """rpc AdvanceApo(ApoAdvanceRequest) returns (ApoAdvanceReceipt);

enum ApoState {
  APO_UNSPECIFIED = 0;
  VISIBLE         = 1;
  DEPENDABLE      = 2;
  AVAILABLE       = 3;
  SPENDABLE       = 4;
}

message ApoAdvanceRequest {
  string uetr = 1;
  ApoState from_state = 2;
  ApoState to_state = 3;
  string rail_evidence_source = 4;   // e.g. "swift:pacs.002", "btc:txid:depth"
  bytes  rail_evidence_digest = 5;   // SHA-256 of canonical rail evidence
  LickEnvelope observer_lick = 6;
}
""",
        ),
        (
            "Controlled reversal (JSON)",
            "json",
            """POST /v1/railsync/reversals
Authorization: Bearer <koreid-governance-token>

{
  "uetr": "97ddef1a-57b5-4a3d-9e2b-9b0c4f8b7a11",
  "from_state": "AVAILABLE",
  "to_state": "VISIBLE",
  "cause": "misrouted_credit_returned",
  "operators": ["kid:op_za_1", "kid:op_za_2"],
  "sentinel_clearance_id": "sen_01HQY...",
  "compensating_saga_request": {
    "saga_kind": "koreorchestrator.compensation",
    "evidence_envelope_id": "env_01HQY..."
  }
}
""",
        ),
        (
            "UV drift signal (KorePulse)",
            "yaml",
            """event: universal_visibility.drift
emitted_at: 2026-04-19T08:41:03Z
uetr: 97ddef1a-57b5-4a3d-9e2b-9b0c4f8b7a11
corridor_id: ZA-USD-CBPR
observed_by: railsync
observed_state: DEPENDABLE
korevault_state: VISIBLE
koreledger_state: DEPENDABLE
mirror_state: DEPENDABLE
""",
        ),
    ],
    "stablecoin": [
        (
            "Mint (gRPC, quorum)",
            "proto",
            """rpc MintStablecoin(MintRequest) returns (MintReceipt);

message MintRequest {
  string instrument_id = 1;             // e.g. "KCS-USD"
  string target_chain = 2;              // "ethereum" | "tron" | "korechain"
  string target_address = 3;
  string amount_minor = 4;
  string reserve_posting_id = 5;        // KoreLedger posting evidencing reserve
  repeated LickEnvelope quorum = 6;     // governance-quorum signatures
  string sentinel_clearance_id = 7;
}
""",
        ),
        (
            "Reserve attestation (JSON)",
            "json",
            """{
  "instrument_id": "KCS-USD",
  "epoch_start": "2026-04-19T00:00:00Z",
  "epoch_end": "2026-04-19T01:00:00Z",
  "circulating_supply_minor": "218400000000000",
  "reserve_balance_minor":   "218410000000000",
  "reserve_ratio": "1.00005",
  "per_chain": {
    "korechain": "120000000000000",
    "ethereum":  "72400000000000",
    "tron":      "26000000000000"
  },
  "quorum_signers": ["kid:treasury_a", "kid:treasury_b", "kid:compliance_a"],
  "anchor_id": "kcn_0x8c12...11"
}
""",
        ),
        (
            "Redemption (JSON)",
            "json",
            """POST /v1/stablecoin/redemptions
Authorization: Bearer <koreid-token>
x-lick-signature: <hmac-sha256>

{
  "instrument_id": "KCS-USD",
  "counterparty_koreid": "kid:ctp_acme_capital_za",
  "amount_minor": "5000000000",
  "redemption_currency": "USD",
  "redemption_account": "ZA-USD-CTP-ACME-01",
  "memo": "Q2 2026 redemption tranche"
}
""",
        ),
    ],
    "koreswiftnet": [
        (
            "Outbound MT103 dispatch (internal)",
            "json",
            """POST /v1/swift/dispatch
Authorization: Bearer <koreid-token>

{
  "uetr": "97ddef1a-57b5-4a3d-9e2b-9b0c4f8b7a11",
  "corridor_id": "ZA-USD-CBPR",
  "format": "MT103",
  "sender_bic": "KOREZAJJXXX",
  "receiver_bic": "CHASUS33XXX",
  "amount": {"currency": "USD", "minor_units": "5000000000"},
  "value_date": "2026-04-19",
  "purpose_code": "SUPP",
  "cbpr_equivalence_attestation_id": "att_01HQY...",
  "beneficiary": {
    "account": "GB82WEST12345698765432",
    "name": "Counterparty A"
  }
}
""",
        ),
        (
            "Inbound pacs.008 handoff (CBPR+)",
            "xml",
            """<FIToFICstmrCdtTrf>
  <GrpHdr>
    <MsgId>PACS008-97ddef1a57b54a3d9e2b9b0c4f8b7a11</MsgId>
    <CreDtTm>2026-04-19T08:00:12Z</CreDtTm>
    <NbOfTxs>1</NbOfTxs>
    <SttlmInf><SttlmMtd>CLRG</SttlmMtd></SttlmInf>
  </GrpHdr>
  <CdtTrfTxInf>
    <PmtId>
      <UETR>97ddef1a-57b5-4a3d-9e2b-9b0c4f8b7a11</UETR>
      <InstrId>INST-ZA-0419-0001</InstrId>
    </PmtId>
    <IntrBkSttlmAmt Ccy="USD">50000.00</IntrBkSttlmAmt>
    <IntrBkSttlmDt>2026-04-19</IntrBkSttlmDt>
  </CdtTrfTxInf>
</FIToFICstmrCdtTrf>
""",
        ),
        (
            "LAU verification failure (KorePulse)",
            "yaml",
            """event: swift.lau.failure
emitted_at: 2026-04-19T08:01:42Z
message_id: PACS008-97ddef1a57b54a3d9e2b9b0c4f8b7a11
direction: inbound
reason: signature_invalid
lau_certificate_thumbprint: 0x7f12...9a
sender_bic: CHASUS33XXX
""",
        ),
    ],
    "koreexchange": [
        (
            "Order submission (JSON)",
            "json",
            """POST /v1/exchange/orders
Authorization: Bearer <koreid-token>
x-lick-signature: <hmac-sha256>

{
  "order_id": "ord_01HQY7AM...",
  "corridor_id": "KCS-USD/KCS-ZAR",
  "side": "BUY",
  "type": "LIMIT",
  "price": "18.4200",
  "size": "250000000",
  "time_in_force": "GTC",
  "koreid_counterparty": "kid:ctp_acme_capital_za"
}
""",
        ),
        (
            "Match confirmed (event)",
            "yaml",
            """event: exchange.match.confirmed
emitted_at: 2026-04-19T09:04:18.221Z
match_id: mtc_01HQY7C8...
corridor_book: KCS-USD/KCS-ZAR
price: '18.4200'
size: '250000000'
buy_order: ord_01HQY7AM...
sell_order: ord_01HQY7AK...
clearing_saga_id: sag_01HQY7CA...
anchor_id: kcn_0x92af...e4
""",
        ),
        (
            "Venue pause (governance)",
            "json",
            """POST /v1/exchange/venue/pause
Authorization: Bearer <koreid-governance-token>

{
  "scope": "book",
  "corridor_book": "KCS-USD/KCS-ZAR",
  "reason": "integrity_review_layering_pattern",
  "quorum_signers": ["kid:gov_a", "kid:gov_b", "kid:gov_c"],
  "sentinel_clearance_id": "sen_01HQY7CD..."
}
""",
        ),
    ],
    "deadmanswitch": [
        (
            "Heartbeat tick (JSON)",
            "json",
            """POST /v1/deadman/heartbeat
Authorization: Bearer <koreid-token>
x-lick-signature: <hmac-sha256>

{
  "surface_id": "kors_golive_primary_seat",
  "operator_koreid": "kid:op_za_1",
  "sequence": 48123,
  "emitted_at": "2026-04-19T09:12:00.412Z",
  "signer_certificate_thumbprint": "0x4a19...c2"
}
""",
        ),
        (
            "Tier transition (KorePulse)",
            "yaml",
            """event: deadman.transition
emitted_at: 2026-04-19T09:14:30Z
surface_id: kors_golive_primary_seat
from_tier: WARN
to_tier: THROTTLE
cause: missed_heartbeats_consecutive
missed_count: 2
sentinel_posture: TIER_2_OPERATIONAL_REVIEW
anchor_id: kcn_0xb9a1...8f
""",
        ),
        (
            "Re-arm (quorum envelope)",
            "json",
            """POST /v1/deadman/rearm
Authorization: Bearer <koreid-governance-token>

{
  "surface_id": "kors_golive_primary_seat",
  "target_tier": "ARMED",
  "quorum_signers": ["kid:op_za_1", "kid:op_za_2", "kid:gov_primary"],
  "sentinel_clearance_id": "sen_01HQY7D5...",
  "time_bound_expires_at": "2026-04-19T10:14:30Z"
}
""",
        ),
    ],
    "blockchainmonitor": [
        (
            "Credit observation (gRPC)",
            "proto",
            """rpc StreamCredits(StreamCreditsRequest) returns (stream CreditObservation);

message CreditObservation {
  string chain = 1;                    // "btc" | "eth" | "tron" | "korechain"
  string txid = 2;
  uint32 confirmation_depth = 3;
  string target_address = 4;
  string amount_minor = 5;
  string detected_uetr = 6;            // if UETR recoverable from on-chain memo
  bytes  inclusion_proof = 7;          // Merkle path + header set
  LickEnvelope observer_lick = 8;
  int64  observed_at_utc_ms = 9;
}
""",
        ),
        (
            "Reorg retraction (event)",
            "yaml",
            """event: chain.reorg.detected
emitted_at: 2026-04-19T09:30:22Z
chain: ethereum
prior_head: 0xabcd...1234
new_head:   0xdead...beef
reorg_depth: 14
policy_tolerance: 12
retracted_observations: 8
railsync_reversal_batch_id: rsv_01HQY7F2...
""",
        ),
        (
            "Anchor-proof verification (JSON)",
            "json",
            """{
  "anchor_id": "kcn_0x4f9a...c1",
  "target_chain": "bitcoin",
  "target_txid": "0x7b12e4...",
  "confirmation_depth": 7,
  "merkle_path_hashes": ["0x...", "0x...", "0x..."],
  "verified_at": "2026-04-19T09:32:11Z",
  "result": "verified"
}
""",
        ),
    ],
    "koreiso20022": [
        (
            "Schema validation (internal)",
            "proto",
            """rpc Validate(MessageEnvelope) returns (ValidationReceipt);

message ValidationReceipt {
  bool   accepted = 1;
  string schema_id = 2;               // e.g. "pacs.008.001.10"
  repeated BusinessRuleOutcome rules = 3;
  string canonical_hash = 4;          // SHA-256 of canonical body
  string validation_id = 5;
}

message BusinessRuleOutcome {
  string rule_id = 1;
  string verdict = 2;                  // "PASS" | "FAIL" | "N/A"
  string reason = 3;
}
""",
        ),
        (
            "MT/MX equivalence attestation (JSON)",
            "json",
            """{
  "attestation_id": "att_01HQY7H8...",
  "mt_message_id": "MT103-01HQY7H7...",
  "mx_message_id": "PACS008-01HQY7H7...",
  "round_trip_verified": true,
  "fields_compared": 42,
  "anchor_id": "kcn_0x8c31...22",
  "signers": ["kid:iso_a", "kid:iso_b"]
}
""",
        ),
        (
            "Evidence pack rendering (CLI)",
            "bash",
            """koreiso20022 render-pack \\
    --uetr 97ddef1a-57b5-4a3d-9e2b-9b0c4f8b7a11 \\
    --format both \\
    --output /var/evidence/iso20022/97ddef1a.pack \\
    --signer-manifest /etc/koreid/signers.yaml
""",
        ),
    ],
    "koreaudit": [
        (
            "Event ingest (gRPC)",
            "proto",
            """rpc AcceptEvent(AuditEvent) returns (AuditReceipt);

message AuditEvent {
  string event_id = 1;
  string event_class = 2;        // "posting" | "apo" | "anchor" | "sentinel" | ...
  string actor_koreid = 3;
  string uetr = 4;                // optional
  string corridor_id = 5;         // optional
  bytes  canonical_body = 6;      // CBOR-encoded canonical form
  LickEnvelope lick = 7;
  int64  observed_at_utc_ms = 8;
}

message AuditReceipt {
  string record_id = 1;
  string predecessor_hash = 2;
  string this_hash = 3;
  string anchor_digest_id = 4;    // KoreChain anchor digest id
}
""",
        ),
        (
            "Handover pack composition (JSON)",
            "json",
            """POST /v1/audit/handover
Authorization: Bearer <koreid-governance-token>

{
  "handover_id": "han_01HQY7K2...",
  "requested_by": "regulator:SARB",
  "window": {"from": "2026-04-01T00:00:00Z", "to": "2026-04-19T00:00:00Z"},
  "scope": {"event_classes": ["posting", "apo", "anchor", "sentinel"]},
  "quorum_signers": ["kid:gov_a", "kid:gov_b", "kid:gov_c"],
  "delivery_channel": "regulatorygateway:SARB"
}
""",
        ),
        (
            "Chain-of-custody verification (CLI)",
            "bash",
            """koreaudit verify-chain \\
    --handover han_01HQY7K2... \\
    --anchor-source korechain \\
    --report /var/evidence/audit/han_01HQY7K2.report.json

# Verifies every record in the handover window forward-links to its
# predecessor and that the window's root digest matches the anchored
# digest on KoreChain.
""",
        ),
    ],
    "koredex": [
        (
            "Order submission (gRPC)",
            "proto",
            """rpc SubmitOrder(OrderEnvelope) returns (OrderReceipt);

message OrderEnvelope {
  string uetr = 1;              // canonical UETR
  string pool_id = 2;           // charter-admitted pool
  string side = 3;              // BID | ASK
  string quantity = 4;
  string limit_price = 5;
  string counterparty_koreid = 6;
  bytes  lick_envelope = 7;     // HMAC-SHA256 signature
}

message OrderReceipt {
  string order_hash = 1;
  google.protobuf.Timestamp accepted_at = 2;
  string sanctions_token = 3;   // Sentinel clearance, time-bound
}
""",
        ),
        (
            "Pool-depth subscription (JSON over KorePulse)",
            "json",
            """{
  "signal": "dex.depth.snapshot",
  "pool_id": "pool_ZAR_KRC",
  "depth": {
    "bids": [["1.0421", "250000"], ["1.0420", "180000"]],
    "asks": [["1.0425", "140000"], ["1.0426", "220000"]]
  },
  "anchored_block": "0x7f2a1c8b4e6d9f0a3c5b7e2d4f6a8b1c5e9d0f7a2b4c6e8d1f3a5b7c9e0d2f4",
  "observed_at": "2026-04-19T13:30:00Z"
}
""",
        ),
        (
            "Pool halt (quorum CLI)",
            "bash",
            """koredex halt-pool \\
    --pool pool_ZAR_KRC \\
    --reason "sanctions-feed-degraded" \\
    --quorum @/etc/kore/dao/quorum.yaml \\
    --anchor korechain
""",
        ),
    ],
    "nostromanagement": [
        (
            "Funding envelope dispatch (gRPC)",
            "proto",
            """rpc DispatchFundingEnvelope(FundingEnvelope) returns (FundingReceipt);

message FundingEnvelope {
  string uetr = 1;
  string slice_id = 2;          // nostro/vostro slice
  string correspondent_bic = 3;
  string currency = 4;
  string amount = 5;            // ISO 20022 decimal
  string direction = 6;         // FUND | SWEEP
  repeated Signer signers = 7;  // quorum signers
  bytes  lick_envelope = 8;
}
""",
        ),
        (
            "Statement ingest (camt.054 over AS2)",
            "json",
            """{
  "ingest_channel": "camt.054",
  "sender_bic": "DEUTDEFFXXX",
  "receiver_bic": "KOREZAJJXXX",
  "slice_id": "slice_nostro_DEUT_EUR",
  "statement_ref": "S2026041912345",
  "entries": [
    {"booking_dt": "2026-04-19", "amount": "250000.00", "ccy": "EUR",
     "debit_credit": "CRDT", "uetr": "4d7f1c8b3e5a4f9db2c68a1e4f7d3b5ca9f2", "remittance": "VOL ZAR funding"}
  ]
}
""",
        ),
        (
            "Drift report (CLI)",
            "bash",
            """nostromgmt drift-report \\
    --slice slice_nostro_DEUT_EUR \\
    --window 24h \\
    --out /var/evidence/nostro/drift-20260419.json
""",
        ),
    ],
    "corridormanagement": [
        (
            "Corridor posture transition (gRPC)",
            "proto",
            """rpc TransitionPosture(PostureTransition) returns (PostureReceipt);

message PostureTransition {
  string corridor_id = 1;
  string from_posture = 2;      // NORMAL | THROTTLED | PAUSED | RETIRED
  string to_posture = 3;
  string reason = 4;
  repeated Signer quorum = 5;
  bytes  lick_envelope = 6;
}
""",
        ),
        (
            "Capability matrix lookup (JSON)",
            "json",
            """GET /v1/corridor/{corridor_id}/capability
Authorization: Bearer <koreid-ingress-token>

{
  "corridor_id": "ZAR-EUR",
  "posture": "NORMAL",
  "rails_enabled": ["swift", "rtgs", "korechain"],
  "per_tx_limit_ccy": "EUR", "per_tx_limit_amt": "1000000.00",
  "per_day_limit_amt": "25000000.00",
  "sentinel_tier_required": "T2",
  "operating_hours": "05:00-22:00 UTC",
  "reattestation_due": "2026-09-17T00:00:00Z"
}
""",
        ),
        (
            "Charter admission (quorum CLI)",
            "bash",
            """corridormgmt admit-charter \\
    --file /etc/kore/charters/ZAR-EUR.yaml \\
    --quorum @/etc/kore/dao/sovereign-quorum.yaml \\
    --anchor korechain
""",
        ),
    ],
    "unifiedaccountview": [
        (
            "View compose (gRPC)",
            "proto",
            """rpc ComposeView(ViewRequest) returns (ViewResponse);

message ViewRequest {
  string koreid = 1;
  string lens = 2;              // HOLDER | COUNTERPARTY | REGULATOR
  string account_id = 3;
  google.protobuf.Timestamp as_of = 4;
  repeated string scope = 5;    // slice-ids requested
}

message ViewResponse {
  repeated SliceView slices = 1;
  string uv_freshness = 2;      // millis
  bytes  view_hash = 3;         // canonical render hash
  string drift_badge = 4;       // OK | DEGRADED | HELD
}
""",
        ),
        (
            "Regulator-lens render (JSON)",
            "json",
            """POST /v1/view/regulator
Authorization: Bearer <koreid-regulator-token>

{
  "regulator_channel": "SARB.SupervisoryReporting",
  "account_id": "acct_01HQY7K2...",
  "transparency_window": "P90D",
  "watermark": "SARB-FSCA-2026-Q2"
}
""",
        ),
        (
            "Lineage resolve (CLI)",
            "bash",
            """uav resolve-lineage \\
    --slice slice_01HQY7K2... \\
    --uetr 4d7f1c... \\
    --out /var/evidence/uav/lineage.json
""",
        ),
    ],
    "regulatorygateway": [
        (
            "Evidence pack compose (gRPC)",
            "proto",
            """rpc ComposeEvidencePack(PackRequest) returns (PackReceipt);

message PackRequest {
  string channel_id = 1;
  string regulator_id = 2;
  string pack_class = 3;        // POSTING | SANCTIONS | SUPPLY | POSTURE | INCIDENT
  google.protobuf.Timestamp window_from = 4;
  google.protobuf.Timestamp window_to = 5;
  repeated string scope = 6;    // corridor / slice / module filters
  repeated Signer quorum = 7;
}

message PackReceipt {
  string pack_hash = 1;
  string sealed_at = 2;
  string anchor_block = 3;      // KoreChain block carrying the pack anchor
}
""",
        ),
        (
            "Channel provisioning (JSON)",
            "json",
            """POST /v1/regulator/channel
Authorization: Bearer <koreid-governance-token>

{
  "regulator_id": "SARB",
  "channel_kind": "TLS-MUTUAL-AUTH",
  "endpoint": "https://reg.sarb.gov.za/intake",
  "evidence_classes": ["POSTING", "SANCTIONS", "POSTURE"],
  "watermark_scheme": "SARB-FSCA-2026",
  "retention_class": "REGULATORY_7Y",
  "quorum_signers": ["kid:gov_a", "kid:gov_b", "kid:gov_c"]
}
""",
        ),
        (
            "Pack delivery (CLI)",
            "bash",
            """reggateway deliver-pack \\
    --pack-hash 0x4c9b... \\
    --channel SARB.SupervisoryReporting \\
    --await-ack 24h \\
    --report /var/evidence/reggateway/delivery.json
""",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/appendices.py ADJACENCY entries
# ---------------------------------------------------------------------------

ADJACENCY_EXTRA: dict[str, dict[str, list[tuple[str, str]]]] = {
    "koreledger": {
        "upstream": [
            ("korenet-api", "Posting instructions from sovereign ingress"),
            ("koreorchestrator", "Saga-driven posting dispatch"),
            ("korevault", "APO advance pre-conditions"),
            ("lick", "LICK envelope verification on every posting"),
            ("railsync", "Canonical APO state authority for slice eligibility"),
        ],
        "downstream": [
            ("korechain", "Batched anchor commits per finality window"),
            ("korereconcile", "Five-layer compare input"),
            ("omniview", "UV drift plane feed"),
            ("koreaudit", "Audit-material event ingest"),
            ("sentinel", "Posting-decision signals"),
        ],
    },
    "korereconcile": {
        "upstream": [
            ("koreledger", "Kore-layer posting stream"),
            ("korechain", "Chain-layer anchor records"),
            ("korevault", "Kore-layer account slices (core / kore)"),
            ("korepulse", "Mirror-layer dispatch signals"),
            ("omniview", "UV-layer snapshots"),
        ],
        "downstream": [
            ("sentinel", "Break-class-to-tier escalation"),
            ("koreorchestrator", "Compensating posting dispatch"),
            ("koreaudit", "Per-cycle manifest + break lifecycle evidence"),
            ("regulatorygateway", "Regulator reconciliation packs"),
            ("quest", "Operator break-workflow surface"),
        ],
    },
    "railsync": {
        "upstream": [
            ("korenet-api", "Saga instruction UETR anchoring"),
            ("koreswiftnet", "SWIFT-rail observations"),
            ("korebridge", "Bridge/crypto-rail observations"),
            ("blockchainmonitor", "On-chain credit observations"),
            ("korecard", "Card-rail authorisation outcomes"),
            ("koreorchestrator", "Saga-step completion signals"),
        ],
        "downstream": [
            ("korevault", "APO advance driving slice posture"),
            ("koreledger", "Posting eligibility gate"),
            ("korechain", "Advance-stream anchor feed"),
            ("omniview", "Canonical UV plane publication"),
            ("sentinel", "APO-stream surveillance"),
            ("koreaudit", "APO transition evidence"),
        ],
    },
    "stablecoin": {
        "upstream": [
            ("korevault", "Reserve account posture"),
            ("koreid", "Counterparty identity attestation"),
            ("sentinel", "Sanctions clearance on every event"),
            ("lick", "Governance quorum signatures"),
            ("korenet-api", "Redemption ingress"),
        ],
        "downstream": [
            ("korebridge", "On-chain mint / burn dispatch"),
            ("korechain", "Supply-event anchor feed"),
            ("blockchainmonitor", "Circulating-supply observations"),
            ("omniview", "Supply drift publication"),
            ("regulatorygateway", "Reserve attestation delivery"),
            ("koreaudit", "Supply-event evidence ingest"),
        ],
    },
    "koreswiftnet": {
        "upstream": [
            ("koreorchestrator", "Saga dispatch of outbound instructions"),
            ("koreiso20022", "CBPR+ canonical composition"),
            ("gbcc", "Correspondent RMA and counterparty state"),
            ("sentinel", "Pre-dispatch clearance"),
            ("lick", "LAU key material + LICK envelope binding"),
        ],
        "downstream": [
            ("koreorchestrator", "Inbound-to-saga translation"),
            ("koresettlement", "Finality-evidence hand-off"),
            ("railsync", "APO observations from SWIFT status reports"),
            ("koreaudit", "Per-message evidence envelope"),
            ("stablecoin", "SWIFT ⇄ stablecoin corridor bridge"),
        ],
    },
    "koreexchange": {
        "upstream": [
            ("koreid", "Entitlement-attested order entry"),
            ("korevault", "Pre-trade collateral posture"),
            ("sentinel", "Pre-trade risk clearance"),
            ("lick", "Per-order LICK envelope"),
            ("korenation", "Corridor governance posture"),
        ],
        "downstream": [
            ("koreorchestrator", "Two-leg clearing sagas"),
            ("koresettlement", "Leg-settlement dispatch"),
            ("korechain", "Match-evidence anchor"),
            ("sentinel", "Live surveillance feed"),
            ("omniview", "Book-state drift publication"),
            ("koreaudit", "Order / match evidence"),
        ],
    },
    "deadmanswitch": {
        "upstream": [
            ("koreid", "Operator identity on every heartbeat"),
            ("lick", "LICK envelope on ticks and re-arm"),
            ("sentinel", "Clearance on every re-arm"),
            ("korenet-api", "Operator console surface"),
            ("quest", "Rehearsal drill dispatch"),
        ],
        "downstream": [
            ("korevault", "Extraction guard under Freeze / Seize"),
            ("sentinel", "Tier-to-posture escalation"),
            ("korechain", "Transition-log anchor"),
            ("koreaudit", "Per-transition evidence"),
            ("omniview", "Surface-posture publication"),
        ],
    },
    "blockchainmonitor": {
        "upstream": [
            ("korechain", "Anchor attestations for proof verification"),
            ("stablecoin", "Supply-event targets for observation"),
            ("korebridge", "Bridge-corridor addresses"),
            ("sentinel", "Sanctioned-address feed"),
        ],
        "downstream": [
            ("railsync", "Credit observations for APO advance"),
            ("korevault", "Credit signal for slice update"),
            ("sentinel", "Anomaly / mempool signal"),
            ("omniview", "Chain-state drift publication"),
            ("koreaudit", "Per-observation evidence"),
        ],
    },
    "koreiso20022": {
        "upstream": [
            ("koreorchestrator", "Saga state for composition"),
            ("korenation", "Corridor regulatory annex policy"),
            ("koreid", "Signer entitlement for schema release"),
            ("lick", "LICK envelope on attestations"),
        ],
        "downstream": [
            ("koreswiftnet", "CBPR+ canonical outbound"),
            ("korebridge", "Bridge-adapter message shapes"),
            ("koresettlement", "Finality-evidence composition"),
            ("sentinel", "Business-rule anomaly signals"),
            ("koreaudit", "Per-message evidence envelope"),
            ("korechain", "Equivalence-attestation anchor"),
        ],
    },
    "koreaudit": {
        "upstream": [
            ("all modules", "Audit-material event fan-in via KorePulse"),
            ("korepulse", "Signal subscription surface"),
            ("korechain", "Digest-anchor commit"),
            ("lick", "LICK envelope validation"),
            ("koreid", "Signer identity for handover packs"),
        ],
        "downstream": [
            ("regulatorygateway", "Handover pack delivery"),
            ("sentinel", "Incident-record mirror"),
            ("omniview", "Record-class counters"),
            ("quest", "Operator audit-query surface"),
        ],
    },
    "koredex": {
        "upstream": [
            ("korechain", "Validator mesh carries orders and matches"),
            ("korevault", "APO slice posture for order eligibility"),
            ("koreid", "Counterparty entitlement and signature attestation"),
            ("sentinel", "Sanctions + surveillance pre-fill gate"),
            ("lick", "LICK envelope signing and verification"),
            ("korenation", "DAO admission of pool charters"),
        ],
        "downstream": [
            ("koreledger", "Post-fill dual-entry posting"),
            ("omniview", "UV-plane depth publication"),
            ("unifiedaccountview", "Holder-lens fill rendering"),
            ("regulatorygateway", "Pool-activity disclosure"),
            ("koreaudit", "Order, fill and halt evidence"),
        ],
    },
    "nostromanagement": {
        "upstream": [
            ("koreledger", "Authoritative per-slice balance"),
            ("koreswiftnet", "MT-900/910 ingest"),
            ("koreiso20022", "camt.054 ingest"),
            ("koreorchestrator", "Commitment book for forecast input"),
            ("koreid", "Quorum signer attestation"),
            ("korenet-api", "Operator entry surface"),
        ],
        "downstream": [
            ("korereconcile", "Drift-breach break workflow"),
            ("sentinel", "Corridor-bound posture escalation"),
            ("railsync", "UV-parity of correspondent statements"),
            ("regulatorygateway", "Nostro-exposure regulator disclosure"),
            ("koreaudit", "Funding and drift evidence"),
        ],
    },
    "corridormanagement": {
        "upstream": [
            ("korenation", "DAO admission decisions"),
            ("koreid", "Sovereign-signer identity"),
            ("sentinel", "Signal aggregation driving posture"),
            ("lick", "Envelope sealing for charters and transitions"),
            ("korechain", "Charter and transition anchors"),
        ],
        "downstream": [
            ("korenet-api", "Ingress binding and posture enforcement"),
            ("koreorchestrator", "Saga-scope constrained by live matrix"),
            ("regulatorygateway", "Corridor-posture disclosure"),
            ("railsync", "Corridor-scoped APO visibility"),
            ("koreaudit", "Charter / transition / re-attestation evidence"),
        ],
    },
    "unifiedaccountview": {
        "upstream": [
            ("koreledger", "Authoritative balance"),
            ("korevault", "Slice catalogue"),
            ("railsync", "APO posture overlay"),
            ("koreid", "Entitlement and lens resolution"),
            ("sentinel", "Clearance-posture flags"),
            ("koreaudit", "View-evidence retention"),
        ],
        "downstream": [
            ("omniview", "Cross-platform composite views"),
            ("koredex", "Counterparty eligibility rendering"),
            ("regulatorygateway", "Regulator-lens pack composition"),
            ("korenet-api", "Authenticated read surface"),
        ],
    },
    "regulatorygateway": {
        "upstream": [
            ("koreaudit", "Primary evidence source"),
            ("korereconcile", "Reconciliation attestation"),
            ("koreledger", "Posting evidence"),
            ("stablecoin", "Supply attestations"),
            ("corridormanagement", "Posture disclosure"),
            ("koreid", "Quorum-signer attestation"),
            ("lick", "Pack seal"),
        ],
        "downstream": [
            ("sentinel", "Incident escalation when SLA windows lapse"),
            ("omniview", "Regulator-pack disclosure badges"),
            ("koreaudit", "Delivery and receipt record retention"),
            ("korechain", "Pack-hash anchor"),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/appendices.py DEPLOYMENT entries
# ---------------------------------------------------------------------------

DEPLOYMENT_EXTRA: dict[str, dict[str, str]] = {
    "koreledger": {
        "target": "AKS cluster `akskoreneet` — koreledger namespace",
        "namespace": "koreledger-prod",
        "runtime": ".NET 10 (`KoreLedger.Module.csproj`) + gRPC",
        "image": "kmsacr.azurecr.io/koreledger:v1.0.0-g732e2ae82f1e",
        "replicas": "12 write / 8 search / 4 anchor-dispatch / 2 replay",
        "resources": "4 vCPU / 8Gi per write replica; persistent volume for hash store",
    },
    "korereconcile": {
        "target": "AKS cluster `akskoreneet` — korereconcile namespace",
        "namespace": "korereconcile-prod",
        "runtime": ".NET 10 + Fabric.Data + Azure Service Bus",
        "image": "kmsacr.azurecr.io/korereconcile:v1.0.0-gd4bcbd2055e4",
        "replicas": "6 match / 4 break-workflow / 2 manifest / 2 handover",
        "resources": "2 vCPU / 4Gi per replica; elevated memory for match engine",
    },
    "railsync": {
        "target": "AKS cluster `akskoreneet` — railsync namespace",
        "namespace": "railsync-prod",
        "runtime": ".NET 10 (`RailSync.Module.csproj`) + rail adapters",
        "image": "kmsacr.azurecr.io/railsync:v1.0.0-gd8768977831f",
        "replicas": "12 UV / 8 matcher / 4 reversal / 4 UETR-sync",
        "resources": "2 vCPU / 4Gi per replica; HPA on advance throughput",
    },
    "stablecoin": {
        "target": "AKS cluster `akskoreneet` — stablecoin namespace",
        "namespace": "stablecoin-prod",
        "runtime": ".NET 10 (`Stablecoin.Module.csproj`) + chain clients",
        "image": "kmsacr.azurecr.io/stablecoin:v1.0.0-gbd4969fd3b1d",
        "replicas": "4 issuer / 4 redeemer / 2 attestor / 2 reconciler",
        "resources": "2 vCPU / 4Gi per replica; HSM session affinity for quorum signing",
    },
    "koreswiftnet": {
        "target": "AKS cluster `akskoreneet` — koreswiftnet namespace",
        "namespace": "koreswiftnet-prod",
        "runtime": ".NET 10 + Alliance Lite2 client + HSM-backed LAU",
        "image": "kmsacr.azurecr.io/koreswiftnet:v1.0.0-g4add0191cc42",
        "replicas": "6 gateway / 4 translator / 2 LAU / 2 RMA",
        "resources": "2 vCPU / 4Gi per replica; dedicated IPsec tunnel",
    },
    "koreexchange": {
        "target": "AKS cluster `akskoreneet` — koreexchange namespace",
        "namespace": "koreexchange-prod",
        "runtime": ".NET 10 + deterministic match engine + persistent event store",
        "image": "kmsacr.azurecr.io/koreexchange:v1.0.0-g298878391ca4",
        "replicas": "4 entry / 6 match-shard / 4 clearing / 2 surveillance-feeder",
        "resources": "4 vCPU / 8Gi per match-shard; elevated memory for book state",
    },
    "deadmanswitch": {
        "target": "AKS cluster `akskoreneet` — deadmanswitch namespace (+ DR in secondary region)",
        "namespace": "deadmanswitch-prod",
        "runtime": ".NET 10 (`DeadManSwitch.Module.csproj`) + background worker",
        "image": "kmsacr.azurecr.io/deadmanswitch:v1.0.0-g05a5e6865123",
        "replicas": "4 primary + 4 DR + 2 tier-monitor + 2 console",
        "resources": "2 vCPU / 4Gi per replica; cross-region active-active",
    },
    "blockchainmonitor": {
        "target": "AKS cluster `akskoreneet` — blockchainmonitor namespace",
        "namespace": "blockchainmonitor-prod",
        "runtime": ".NET 10 + per-chain node clients + Merkle verifiers",
        "image": "kmsacr.azurecr.io/blockchainmonitor:v1.0.0-ge47609166ab6",
        "replicas": "redundant scanner pair per chain + 4 credit-processor + 2 mempool",
        "resources": "4 vCPU / 8Gi per scanner; persistent volume for header state",
    },
    "koreiso20022": {
        "target": "AKS cluster `akskoreneet` — koreiso20022 namespace",
        "namespace": "koreiso20022-prod",
        "runtime": ".NET 10 + CBPR+ schema store + business-rule engine",
        "image": "kmsacr.azurecr.io/koreiso20022:v1.0.0-gfca9ca4eea76",
        "replicas": "8 validator / 4 composer / 4 attestor / 4 renderer",
        "resources": "2 vCPU / 4Gi per replica; HPA on validation throughput",
    },
    "koreaudit": {
        "target": "AKS cluster `akskoreneet` — koreaudit namespace (+ DR in secondary region)",
        "namespace": "koreaudit-prod",
        "runtime": ".NET 10 + append-only hash store + Merkle anchoring",
        "image": "kmsacr.azurecr.io/koreaudit:v1.0.0-g436b8598e249",
        "replicas": "8 collector / 8 store / 4 anchor / 4 handover",
        "resources": "4 vCPU / 8Gi per store replica; persistent volume per shard",
    },
    "koredex": {
        "target": "AKS cluster `akskoreneet` — koredex namespace",
        "namespace": "koredex-prod",
        "runtime": ".NET 10 (`KoreDex.Module.csproj`) + KoreChain validator-adjacent sidecar",
        "image": "kmsacr.azurecr.io/koredex:v1.0.0-gb98231c1d03e",
        "replicas": "6 attestor / 6 matcher-adjacent / 4 mirror / 4 depth-publisher",
        "resources": "4 vCPU / 8Gi per attestor; 8 vCPU / 16Gi per matcher-adjacent replica",
    },
    "nostromanagement": {
        "target": "AKS cluster `akskoreneet` — nostromanagement namespace",
        "namespace": "nostromgmt-prod",
        "runtime": ".NET 10 (`KoreNet.NostroManagement.Module.csproj`)",
        "image": "kmsacr.azurecr.io/nostromanagement:v1.0.0-gfea3605df55a",
        "replicas": "4 orchestrator / 4 drift / 4 forecast / 4 reconciler / 2 anchor",
        "resources": "2 vCPU / 4Gi per replica; dedicated scale-set for forecast engine",
    },
    "corridormanagement": {
        "target": "AKS cluster `akskoreneet` — corridormanagement namespace",
        "namespace": "corridormgmt-prod",
        "runtime": ".NET 10 (`KoreNet.CorridorManagement.Module.csproj`)",
        "image": "kmsacr.azurecr.io/corridormanagement:v1.0.0-ge1544d384c42",
        "replicas": "4 posture-controller / 4 matrix / 2 reattestation / 2 governance-hook",
        "resources": "2 vCPU / 4Gi per replica; matrix replica uses read-through cache of 16Gi",
    },
    "unifiedaccountview": {
        "target": "AKS cluster `akskoreneet` — unifiedaccountview namespace",
        "namespace": "uav-prod",
        "runtime": ".NET 10 (`KoreNet.UnifiedAccountView.Module.csproj`) + gRPC",
        "image": "kmsacr.azurecr.io/unifiedaccountview:v1.0.0-gab418eda9d5e",
        "replicas": "8 composer / 4 entitlement-gate / 4 lineage-resolver / 4 regulator-lens",
        "resources": "4 vCPU / 8Gi per composer; lens replicas provisioned with regulator-scope quota",
    },
    "regulatorygateway": {
        "target": "AKS cluster `akskoreneet` — regulatorygateway namespace",
        "namespace": "reggateway-prod",
        "runtime": ".NET 10 (`KoreNet.RegulatoryGateway.Module.csproj`)",
        "image": "kmsacr.azurecr.io/regulatorygateway:v1.0.0-g7cb9ba0a2097",
        "replicas": "4 composer / 4 sealer / 4 delivery / 2 receipt / 2 channel-registry",
        "resources": "4 vCPU / 8Gi per composer; dedicated HSM-backed pod for sealer",
    },
}


# ---------------------------------------------------------------------------
# content/appendices.py RISK_REGISTER entries
# Each tuple: (risk_id, description, inherent_rating, residual_control)
# ---------------------------------------------------------------------------

RISK_REGISTER_EXTRA: dict[str, list[tuple[str, str, str, str]]] = {
    "koreledger": [
        (
            "RR-LDG-01",
            "Silent hash-chain break",
            "Catastrophic",
            "Forward-chain verification on every write + KoreChain anchor proof; residual Low.",
        ),
        (
            "RR-LDG-02",
            "Dual-entry invariant breach",
            "Catastrophic",
            "Acceptance-time validator + write-path contract; residual Low.",
        ),
        (
            "RR-LDG-03",
            "Anchor-dispatch lag",
            "High",
            "HPA + DR sibling + manual escalation envelope; residual Medium.",
        ),
        (
            "RR-LDG-04",
            "Replay determinism drift",
            "High",
            "Deterministic contracts + replay regression suite pre-release; residual Low.",
        ),
        (
            "RR-LDG-05",
            "UETR-index inconsistency",
            "Medium",
            "Index rebuildable from hash store; periodic cross-check; residual Low.",
        ),
    ],
    "korereconcile": [
        (
            "RR-REC-01",
            "Unresolved break backlog",
            "High",
            "Supervisor quorum + priority queue + Sentinel escalation; residual Low.",
        ),
        (
            "RR-REC-02",
            "Drift-score manipulation",
            "High",
            "Deterministic computation from anchored inputs; independent replay; residual Low.",
        ),
        (
            "RR-REC-03",
            "Direct compensating write",
            "Catastrophic",
            "No ledger write authority; compensations only via KoreOrchestrator; residual Low.",
        ),
        (
            "RR-REC-04",
            "Manifest anchor fail",
            "High",
            "Retry via DR sibling + cycle-hold on two consecutive fails; residual Low.",
        ),
        (
            "RR-REC-05",
            "Break-class misclassification",
            "Medium",
            "Materiality engine governance-signed + audited; residual Low.",
        ),
    ],
    "railsync": [
        (
            "RR-RS-01",
            "Silent APO advance by downstream module",
            "Catastrophic",
            "InvisibleForceValidator architectural gate; residual Low.",
        ),
        (
            "RR-RS-02",
            "Reversal without quorum",
            "Catastrophic",
            "ReversalService quorum + Sentinel clearance required; residual Low.",
        ),
        (
            "RR-RS-03",
            "Rail-adapter evidence mismatch",
            "High",
            "Per-adapter matcher + UETR recovery + drift surfacing; residual Medium.",
        ),
        (
            "RR-RS-04",
            "Restriction override without governance",
            "Catastrophic",
            "RestrictionOverrideService quorum-gated; residual Low.",
        ),
        (
            "RR-RS-05",
            "UV drift undetected",
            "High",
            "Continuous publish + OmniView computation + Sentinel escalation; residual Low.",
        ),
    ],
    "stablecoin": [
        (
            "RR-STC-01",
            "Unauthorised mint",
            "Catastrophic",
            "QuorumAuthoriser required; reserve precondition gated; residual Low.",
        ),
        (
            "RR-STC-02",
            "Reserve divergence",
            "Catastrophic",
            "SupplyReconciler halts supply changes; governance investigation; residual Low.",
        ),
        (
            "RR-STC-03",
            "Sanctioned-counterparty transfer",
            "Catastrophic",
            "Pre-transfer screen architectural; fail-closed; residual Low.",
        ),
        (
            "RR-STC-04",
            "On-chain mint reorg beyond tolerance",
            "High",
            "ReorgGuard + RailSync reversal; residual Medium.",
        ),
        (
            "RR-STC-05",
            "Redemption-queue abuse",
            "Medium",
            "Entitlement + counterparty cap + Sentinel anomaly; residual Low.",
        ),
    ],
    "koreswiftnet": [
        (
            "RR-SNET-01",
            "LAU signature failure on outbound",
            "Catastrophic",
            "LauSigner required before transmit; HSM session affinity; residual Low.",
        ),
        (
            "RR-SNET-02",
            "RMA gap with counterparty",
            "High",
            "RmaGate + register anchor; corridor-level alerting; residual Low.",
        ),
        (
            "RR-SNET-03",
            "CBPR+ validation bypass",
            "Catastrophic",
            "CbprPlusValidator architectural; no bypass path; residual Low.",
        ),
        (
            "RR-SNET-04",
            "Fallback to MT without attestation",
            "High",
            "MxMtEquivalenceAttestor gates fallback; residual Low.",
        ),
        (
            "RR-SNET-05",
            "Alliance Lite2 outage",
            "High",
            "Reconnect discipline + alternate corridor evaluation; residual Medium.",
        ),
    ],
    "koreexchange": [
        (
            "RR-EX-01",
            "Market abuse undetected",
            "High",
            "IntegritySurveillanceHook live + Sentinel KrptEngine; residual Low.",
        ),
        (
            "RR-EX-02",
            "Match-engine determinism breach",
            "Catastrophic",
            "Deterministic replay required; halt on mismatch; residual Low.",
        ),
        (
            "RR-EX-03",
            "Venue control without governance",
            "Catastrophic",
            "QuorumPauseGate sole control path; residual Low.",
        ),
        (
            "RR-EX-04",
            "Clearing-leg fail",
            "High",
            "Saga-retry + break workflow + supervisor escalation; residual Medium.",
        ),
        (
            "RR-EX-05",
            "Pre-trade data leakage",
            "Medium",
            "Entitlement-graded book visibility; residual Low.",
        ),
    ],
    "deadmanswitch": [
        (
            "RR-DMS-01",
            "Silent re-arm without quorum",
            "Catastrophic",
            "QuorumReArmService required; residual Low.",
        ),
        (
            "RR-DMS-02",
            "Extraction from frozen surface",
            "Catastrophic",
            "WithdrawalService architectural guard; residual Low.",
        ),
        (
            "RR-DMS-03",
            "Primary-monitor silence",
            "High",
            "DR sibling + self-monitor + heartbeat escalation; residual Low.",
        ),
        (
            "RR-DMS-04",
            "Spoofed heartbeat acceptance",
            "High",
            "HeartbeatValidator envelope + sequence + LICK; residual Low.",
        ),
        (
            "RR-DMS-05",
            "Clock-skew manipulation",
            "Medium",
            "Sovereign time source + skew envelope; residual Low.",
        ),
    ],
    "blockchainmonitor": [
        (
            "RR-BCM-01",
            "Reorg beyond tolerance",
            "Catastrophic",
            "RailSync-mediated retraction + Sentinel posture; residual Low.",
        ),
        (
            "RR-BCM-02",
            "Node-client outage",
            "High",
            "Redundant clients per chain + majority contract; residual Medium.",
        ),
        (
            "RR-BCM-03",
            "Mempool poisoning acted on as confirmed",
            "Catastrophic",
            "Mempool signals advisory only; architectural; residual Low.",
        ),
        (
            "RR-BCM-04",
            "Anchor-proof forgery",
            "Catastrophic",
            "Independent verification on target chain; residual Low.",
        ),
        (
            "RR-BCM-05",
            "Credit write without RailSync advance",
            "Catastrophic",
            "BlockchainMonitor has no write authority; residual Low.",
        ),
    ],
    "koreiso20022": [
        (
            "RR-ISO-01",
            "Dispatch without validation",
            "Catastrophic",
            "SchemaValidator architectural; dispatch modules verify attestation; residual Low.",
        ),
        (
            "RR-ISO-02",
            "Silent MT/MX fallback",
            "High",
            "Attestor gate; fallback refused without attestation; residual Low.",
        ),
        (
            "RR-ISO-03",
            "Schema regression",
            "High",
            "Regression replay pre-activation; signed release manifests; residual Low.",
        ),
        (
            "RR-ISO-04",
            "Business-rule misclassification",
            "Medium",
            "Governance-signed rule manifests + operator review; residual Low.",
        ),
        (
            "RR-ISO-05",
            "Evidence-pack PII leakage",
            "Medium",
            "Redaction policy + entitlement-gated full-pack release; residual Low.",
        ),
    ],
    "koreaudit": [
        (
            "RR-AUD-01",
            "Post-hoc record alteration",
            "Catastrophic",
            "Append-only + forward-chain + anchor; architectural; residual Low.",
        ),
        (
            "RR-AUD-02",
            "Event-ingest saturation",
            "High",
            "Fail-closed posture + scale-out + DR mirror; residual Medium.",
        ),
        (
            "RR-AUD-03",
            "Retention-schedule drift",
            "High",
            "Governance-signed manifests + anchor; residual Low.",
        ),
        (
            "RR-AUD-04",
            "Handover-pack tampering",
            "Catastrophic",
            "Quorum-sign + integrity-proof + delivery-channel audit; residual Low.",
        ),
        (
            "RR-AUD-05",
            "DR-mirror lag",
            "Medium",
            "Lag-envelope alert + primary pause on breach; residual Low.",
        ),
    ],
    "koredex": [
        (
            "RR-DEX-01",
            "Unauthorised pool parameter change",
            "Catastrophic",
            "Parameters bound only to quorum-signed charter anchored on KoreChain; residual Low.",
        ),
        (
            "RR-DEX-02",
            "Sanctions-clearance bypass at match",
            "Catastrophic",
            "SanctionsGate fail-closed; per-order token bound at fill; residual Low.",
        ),
        (
            "RR-DEX-03",
            "Match-engine lag breaching 2s p99",
            "High",
            "Validator-adjacent scale-set + Sentinel throttle on sustained breach; residual Medium.",
        ),
        (
            "RR-DEX-04",
            "Post-fill posting failure leaving fills unmirrored",
            "High",
            "FillMirror halts pool matching until KoreLedger posting recovers; residual Low.",
        ),
        (
            "RR-DEX-05",
            "Pool-depth leakage to unentitled caller",
            "Medium",
            "UV-plane lens scoping + counterparty aggregation; residual Low.",
        ),
    ],
    "nostromanagement": [
        (
            "RR-NST-01",
            "Unauthorised funding or sweep",
            "Catastrophic",
            "Quorum-envelope + UETR binding + Sentinel clearance; residual Low.",
        ),
        (
            "RR-NST-02",
            "Drift-envelope silent drift",
            "High",
            "Continuous DriftMonitor + KoreReconcile break on breach; residual Low.",
        ),
        (
            "RR-NST-03",
            "Missing MT-900/910 reconciliation",
            "High",
            "Expected-arrival window + MT-199 enquiry fallback; residual Medium.",
        ),
        (
            "RR-NST-04",
            "Intraday forecast divergence",
            "Medium",
            "Auto-pause on threshold + governance escalation; residual Low.",
        ),
        (
            "RR-NST-05",
            "Nostro daily-anchor failure",
            "Medium",
            "Escalation to KoreChain operations + extended audit posture; residual Low.",
        ),
    ],
    "corridormanagement": [
        (
            "RR-COR-01",
            "Out-of-charter traffic at ingress",
            "Catastrophic",
            "IngressBinding enforces live matrix at gateway; residual Low.",
        ),
        (
            "RR-COR-02",
            "Lapsed re-attestation operating in Normal",
            "High",
            "ReattestationScheduler auto-throttles at window lapse; residual Low.",
        ),
        (
            "RR-COR-03",
            "Posture-transition storm under signal flood",
            "High",
            "Hysteresis window + per-corridor minimum dwell time; residual Medium.",
        ),
        (
            "RR-COR-04",
            "Unauthorised posture transition",
            "Catastrophic",
            "Architectural — PostureController accepts only quorum-signed transitions; residual Low.",
        ),
        (
            "RR-COR-05",
            "Charter-retirement residual obligation leak",
            "Medium",
            "Paused intermediate state + corridor runoff path via orchestrator; residual Low.",
        ),
    ],
    "unifiedaccountview": [
        (
            "RR-UAV-01",
            "Balance leakage to unentitled caller",
            "Catastrophic",
            "EntitlementGate + per-lens serialiser redaction; residual Low.",
        ),
        (
            "RR-UAV-02",
            "Stale balance served without drift badge",
            "High",
            "PostureFreshnessMonitor pinned to 2s envelope; residual Low.",
        ),
        (
            "RR-UAV-03",
            "Read saturation during market open",
            "Medium",
            "Per-caller token-bucket + lens-bound cache + KEDA scale; residual Low.",
        ),
        (
            "RR-UAV-04",
            "Regulator-lens mis-scope to another regulator",
            "High",
            "RegulatorLens channel-binding + RegulatoryGateway scope check; residual Low.",
        ),
        (
            "RR-UAV-05",
            "View-evidence retention gap",
            "Medium",
            "Rendered-view hash anchored to KoreID in KoreAudit; residual Low.",
        ),
    ],
    "regulatorygateway": [
        (
            "RR-RGW-01",
            "Evidence delivered on wrong channel",
            "Catastrophic",
            "ChannelRegistry per-channel evidence-class scope + watermark; residual Low.",
        ),
        (
            "RR-RGW-02",
            "SLA-window lapse on regulator pack",
            "High",
            "SLA-bound escalation before window close + governance notification; residual Medium.",
        ),
        (
            "RR-RGW-03",
            "Seal failure on composed pack",
            "High",
            "LickSealer fail-closed + signing-quorum refresh path; residual Low.",
        ),
        (
            "RR-RGW-04",
            "Regulator acknowledgement rejection",
            "High",
            "Automatic pack recomposition + regulator liaison workflow; residual Medium.",
        ),
        (
            "RR-RGW-05",
            "Channel-key rotation error",
            "Medium",
            "Quorum-signed rotation envelope + KoreChain anchor; residual Low.",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/appendices.py REFERENCES entries
# ---------------------------------------------------------------------------

REFERENCES_EXTRA: dict[str, list[str]] = {
    "koreledger": [
        "IFRS 9 — Financial Instruments (ECL measurement)",
        "Basel III — Regulatory capital framework",
        "BCBS 239 — Principles for effective risk data aggregation",
        "SOC 2 Type II — Controls over ledger integrity",
        "ISO 20022 camt.053.001.10 — Account statement composition",
        "NIST FIPS 180-4 — SHA-256",
        "IETF RFC 9380 — BLS signatures",
        "ISO 27037 — Digital evidence chain of custody",
        "KoreNet internal: `KoreLedger.Module/Services/KoreLedgerService.cs`, `KoreLedgerGrpcService.cs`, `KoreLedgerUetrSearchService.cs`",
    ],
    "korereconcile": [
        "BCBS 239 — Risk data aggregation principles",
        "SOX Section 404 — Internal control over financial reporting",
        "ISO 27037 — Evidence chain of custody",
        "FATF Recommendation 10 — CDD continuity across reconciliation",
        "ISO 20022 camt.053 / camt.054 — Statement and notification",
        "IETF RFC 6234 — SHA-based hashing",
        "KoreNet internal: `KoreReconcile.Module/Services/KoreReconcileUetrSearchService.cs`",
    ],
    "railsync": [
        "ISO 20022 pacs.002.001.10 — Status reports driving APO",
        "FATF Recommendation 16 — Wire transfer accompanying information",
        "PSD2 / SEPA Instant — Finality and irrevocability discipline",
        "Basel III LCR — Available vs dependable liquidity classification",
        "IETF RFC 9562 — UUID v4 / UETR discipline",
        "KoreNet internal: `RailSync.Module/Services/UniversalVisibilityService.cs`, `UetrSyncService.cs`, `ReversalService.cs`, `RestrictionOverrideService.cs`, `BreakWorkflowService.cs`, `LickService.cs`",
    ],
    "stablecoin": [
        "MiCA (EU) — Markets in Crypto-Assets Regulation",
        "FATF Recommendation 15 — Virtual asset service providers",
        "FATF Travel Rule (Recommendation 16 guidance)",
        "OFAC 31 CFR — Sanctions screening",
        "IFRS 9 — Reserve accounting",
        "EIP-20 / TRC-20 — Token standards on Ethereum / TRON",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `Stablecoin.Module/Services/StablecoinService.cs`, `StablecoinGrpcService.cs`, `StablecoinUetrSearchService.cs`",
    ],
    "koreswiftnet": [
        "SWIFT Customer Security Programme (CSP) CSCF 2025",
        "ISO 20022 CBPR+ migration plan (2025–2026)",
        "Wolfsberg Group — Correspondent Banking Principles",
        "FATF Recommendation 16 — Wire transfer accompanying information",
        "SWIFT Alliance Lite2 Security Guidance",
        "FIPS 140-3 Level 3 — HSM requirements",
        "KoreNet internal: `KoreSwiftNet.Module/Services/SwiftNetGatewayService.cs`, `UniversalOrchestrationService.cs`, `StablecoinInteractionService.cs`, `SwiftAllianceLite2Service.cs`, `KoreSwiftNetUetrSearchService.cs`",
    ],
    "koreexchange": [
        "MiFID II — Markets in Financial Instruments Directive",
        "EMIR — European Market Infrastructure Regulation (where applicable)",
        "IOSCO Principles for Financial Market Infrastructures",
        "ISO 27037 — Digital evidence chain of custody",
        "FIX Protocol 5.0 SP2 — Order routing reference",
        "KoreNet internal: `KoreExchange.Module/Services/IExchangeService.cs`, `KoreExchangeUetrSearchService.cs`",
    ],
    "deadmanswitch": [
        "ISO 22301 — Business continuity management",
        "NIST SP 800-34 — Contingency planning",
        "SOC 2 Type II — Availability controls",
        "ISO 27001 — Information security management",
        "IETF RFC 2104 — HMAC",
        "KoreNet internal: `DeadManSwitch.Module/Services/DeadManSwitchService.cs`, `DeadManSwitchWithdrawalService.cs`, `Workers/DeadManSwitchMonitorWorker.cs`, `Controllers/DeadManSwitchController.cs`",
    ],
    "blockchainmonitor": [
        "FATF Recommendation 15 — VASP controls",
        "FATF Travel Rule (Recommendation 16 guidance)",
        "OFAC 31 CFR — Sanctions screening",
        "ISO 27037 — Evidence chain of custody",
        "BIP-34 / BIP-66 — Bitcoin transaction format",
        "EIP-1559 — Ethereum fee market",
        "KoreNet internal: `BlockchainMonitor.Module/Services/BlockchainMonitoringService.cs`, `BlockchainScannerService.cs`, `CreditProcessorService.cs`, `BlockchainMonitorGrpcService.cs`",
    ],
    "koreiso20022": [
        "ISO 20022 Message Definition Report v2",
        "ISO 20022 CBPR+ migration plan (2025–2026)",
        "SWIFT MT / MX equivalence guidance",
        "FATF Recommendation 16 — Wire transfer accompanying information",
        "IETF RFC 9562 — UUID v4 / UETR discipline",
        "KoreNet internal: `KoreISO20022.Module/*` (composer, validator, rule engine, attestor, renderer)",
    ],
    "koreaudit": [
        "ISO 27037 — Identification, collection, acquisition, preservation of digital evidence",
        "SOC 2 Type II — Logging, monitoring, retention",
        "GDPR / POPIA Article 5 — Retention and erasure principles",
        "FATF Recommendation 11 — Record keeping",
        "SOX Section 404 — Internal control evidence",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `KoreAudit.Module/*` (collector, hash-store, retention, anchor-publisher, handover composer)",
    ],
    "koredex": [
        "MiCA Regulation (EU) 2023/1114 Articles 68-70 — Trading-platform authorisation",
        "IOSCO Principles for Financial Market Infrastructures (PFMI)",
        "FATF Recommendation 15 — Virtual asset service providers",
        "ESMA MiFID II RTS 7 — Organisational requirements for trading venues",
        "ISO 20022 pacs.002.001.14 — Financial institution credit-transfer status",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `KoreDex.Module/*` (attestor, match-sidecar, fill-mirror, depth-publisher, governance hook)",
        "KoreNet internal: `KoreLedger.Module/Services/KoreLedgerService.cs` — post-fill dual-entry posting",
    ],
    "nostromanagement": [
        "Basel III — Liquidity Coverage Ratio",
        "Basel III — Net Stable Funding Ratio",
        "CPMI-IOSCO PFMI Principle 7 — Liquidity risk",
        "FATF Recommendation 16 — Wire transfers",
        "ISO 20022 camt.053.001.10 — Account statement",
        "ISO 20022 camt.054.001.10 — Bank-to-customer debit/credit notification",
        "SWIFT MT-900 — Debit confirmation",
        "SWIFT MT-910 — Credit confirmation",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `KoreNet.NostroManagement.Module/*` (orchestrator, drift-monitor, forecast, reconciler, anchor)",
    ],
    "corridormanagement": [
        "CPMI-IOSCO PFMI Principle 2 — Governance",
        "CPMI-IOSCO PFMI Principle 3 — Framework for comprehensive management of risks",
        "FATF Recommendation 16 — Wire-transfer originator / beneficiary information",
        "Basel III Principle 14 — Cross-border exposure management",
        "EU PSD2 Directive (EU) 2015/2366 — Authorisation and operational conduct",
        "ISO 22301 — Business continuity and operational resilience",
        "NIST FIPS 180-4 — SHA-256",
        "IETF RFC 9380 — BLS signatures",
        "KoreNet internal: `KoreNet.CorridorManagement.Module/*` (posture-controller, matrix, reattestation, governance-hook)",
        "KoreNet internal: `KoreNet.API/*` — corridor-scoped ingress binding",
    ],
    "unifiedaccountview": [
        "GDPR Article 5 — Principles relating to processing of personal data",
        "POPIA (RSA) Condition 3 — Purpose specification",
        "PCI DSS v4.0 Requirement 3 — Protect stored account data",
        "SOC 2 Type II — Access-control and monitoring discipline",
        "ISO 27001 Annex A.9 — Access control",
        "FATF Recommendation 16 — Beneficiary information on regulator views",
        "IETF RFC 9562 — Universally unique identifiers (UUIDv4, UETR)",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `KoreNet.UnifiedAccountView.Module/*` (composer, entitlement-gate, lineage-resolver, regulator-lens, posture-monitor)",
        "KoreNet internal: `RailSync.Module/*` — Universal Visibility plane",
    ],
    "regulatorygateway": [
        "FATF Recommendations 9-11 — Record keeping and information sharing",
        "GDPR Article 6(1)(c) — Processing for compliance with legal obligations",
        "CPMI-IOSCO PFMI Principle 23 — Disclosure of rules, key procedures and market data",
        "SOC 2 Type II — Reporting-channel integrity",
        "ISO 27001 Annex A.18 — Compliance with legal and contractual requirements",
        "SWIFT FIN Security Guidelines — Regulator channel provisioning",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `KoreNet.RegulatoryGateway.Module/*` (channel-registry, pack-composer, lick-sealer, watermark-renderer, delivery-orchestrator, receipt-registry)",
        "KoreNet internal: `KoreAudit.Module/*` — primary evidence source for pack composition",
    ],
}
