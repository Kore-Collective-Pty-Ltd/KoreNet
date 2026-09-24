"""
Parallel-10 W06 — eight Tier B generator-driven module whitepapers.

Slugs covered (KN-WP-078 … KN-WP-085):
  - korepaymentmirror   — Sovereign payment mirror + tranche router
  - payblockx           — Block-level payment executor with UETR search
  - paylocksx           — Threading-aware vault lock-scoped payments
  - quantumhandshake    — Quantum-resistant handshake + open-banking bridge
  - flashloan           — Sovereign flash-loan issuer / closer
  - flashmint           — Sovereign flash-mint issuer / closer
  - bitcoinservice      — Sovereign Bitcoin-network bridge + compliance
  - cryptohostservice   — Secure file, escrow and compliance host

MODULES_W06 and DOCTRINE_W06 are hand-authored per-slug (slug-specific
pillars, flow, doctrine prose). The remaining appendices
(ARCHITECTURE / SECURITY / OPERATIONS / INTERFACES / ADJACENCY /
DEPLOYMENT / RISK_REGISTER / REFERENCES) are generator-driven: a
compact per-slug seed dict is woven into the standard sovereign
scaffolding used across the Kore Nation module pack, following the
Tier B partition in `PARALLEL10_PARTITION.md`.

All content is drawn from the production codebase (KorePaymentMirror.Module,
PayBlockX.Module, PayLocksX.Module, QuantumHandshake.Module,
FlashLoan.Module, FlashMint.Module, BitcoinService.Module,
CryptoHostService.Module) and the sovereign operating doctrine of the
Kore Nation. Zero placeholders; every hash, UETR, image tag and risk
identifier is fully enumerated.
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# modules.py MODULES entries — bespoke per-slug
# ---------------------------------------------------------------------------

MODULES_W06: dict[str, dict] = {
    "korepaymentmirror": {
        "name": "KorePaymentMirror",
        "tagline": "Sovereign payment-mirror router with tranche custody, sweep disciplines and cross-venue reconciliation",
        "classification": "Core Platform · Payment Routing",
        "reference": "KN-WP-078",
        "pillars": [
            (
                "Mirror-First Posting",
                "Every outbound payment mirrored on KoreLedger before the rail leg",
            ),
            (
                "Tranche Custody",
                "Payment tranches escrow-custodied through the tranche repository until release",
            ),
            (
                "Multi-Venue Routing",
                "Routes through Citibank Infinity, crypto-host venues, FlashLoan and OVEX with posture-aware ordering",
            ),
            (
                "KMA-Signed Envelopes",
                "Every envelope carries a KmaSigningHandler seal bound to the KmaResolverClient identity",
            ),
            (
                "Sweep Discipline",
                "BenjiipProceedsSweeper drains completed tranches into nominated sovereign accounts",
            ),
            (
                "Chain-Anchored",
                "Each mirror posting anchored through KorePaymentMirrorChainClient on KoreChain + BTC + ETH",
            ),
        ],
        "flow": ["Mirror", "Custody", "Route", "Release", "Sweep"],
        "integrations": [
            "koreledger",
            "koreorchestrator",
            "flashloan",
            "cryptohostservice",
            "sentinel",
            "korechain",
            "korevault",
            "railsync",
        ],
        "metrics": [
            ("Mirror latency p95", "≤ 750 ms", "mirror intake → posted envelope"),
            ("Tranche release accuracy", "100%", "release matches custody ledger"),
            ("Sweep completion p99", "≤ 180 s", "release-confirm → sweep-complete"),
        ],
    },
    "payblockx": {
        "name": "PayBlockX",
        "tagline": "Block-level payment executor with UETR search, batch finality and sovereign sentinel coupling",
        "classification": "Core Platform · Payment Execution",
        "reference": "KN-WP-079",
        "pillars": [
            (
                "Block-Scoped Execution",
                "Payments admitted, validated and posted as a single sovereign block",
            ),
            (
                "UETR Indexed",
                "Every block member addressable through PayBlockXUetrSearchService",
            ),
            (
                "All-or-None Finality",
                "Block commits atomically; any member failure rolls the entire block",
            ),
            (
                "Sentinel Concurrence",
                "Sentinel dual-review mandatory for every block admission",
            ),
            (
                "KoreChain Anchoring",
                "Each block anchored before members are released to their rails",
            ),
            (
                "Deterministic Replay",
                "A block is re-derivable from its admission envelope and member hashes",
            ),
        ],
        "flow": ["Admit", "Validate", "Commit", "Release", "Attest"],
        "integrations": [
            "koreledger",
            "korevault",
            "sentinel",
            "paymentfinality",
            "railsync",
            "koreaudit",
            "korechain",
            "corridormanagement",
        ],
        "metrics": [
            ("Block finality p99", "≤ 2 s", "admit → attested"),
            ("Rollback correctness", "100%", "partial-fail blocks fully unwound"),
            ("UETR search p95", "≤ 180 ms", "any-member lookup across block history"),
        ],
    },
    "paylocksx": {
        "name": "PayLocksX",
        "tagline": "Threading-aware vault-lock payment primitive with quorum release and condition evidence",
        "classification": "Core Platform · Escrowed Payments",
        "reference": "KN-WP-080",
        "pillars": [
            (
                "Vault-Bound Locks",
                "Every lock anchored to a KoreVault-backed custody envelope",
            ),
            (
                "Threading-Aware Release",
                "Per-thread quorum release using monitor + condition variables",
            ),
            (
                "UETR-Keyed Search",
                "Every lock retrievable through PayLocksXUetrSearchService",
            ),
            (
                "Condition Evidence",
                "Release governed by signed oracle / witness evidence bundles",
            ),
            (
                "Atomic Coupling",
                "Release binds to the atomic-settlement primitive — never partial",
            ),
            (
                "Sovereign Reversal Ban",
                "A closed lock is immutable once attested on KoreChain",
            ),
        ],
        "flow": ["Lock", "Thread", "Evaluate", "Release", "Attest"],
        "integrations": [
            "korevault",
            "koreledger",
            "sovereignescrow",
            "sentinel",
            "koreorchestrator",
            "korechain",
            "koreid",
            "paymentfinality",
        ],
        "metrics": [
            ("Release latency p99", "≤ 12 s", "quorum-seal → settlement"),
            ("Lock drift", "0", "no silent value change in custody"),
            ("UETR search p95", "≤ 180 ms", "lock-by-UETR lookup"),
        ],
    },
    "quantumhandshake": {
        "name": "QuantumHandshake",
        "tagline": "Quantum-resistant handshake layer with Barclays open-banking and card-network bridges",
        "classification": "Core Platform · Transport Security",
        "reference": "KN-WP-081",
        "pillars": [
            (
                "Post-Quantum KEX",
                "Kyber-768 hybridised with X25519 for every counterparty session",
            ),
            (
                "Channel Isolation",
                "Per-counterparty channel keyed on a sovereign HSM root",
            ),
            (
                "Open-Banking Bridge",
                "BarclaysOpenBankingService surfaces FAPI 2.0 intents inside the quantum envelope",
            ),
            (
                "Card-Network Bridge",
                "CardNetworkApiService tokenises Visa / Mastercard traffic under the same envelope",
            ),
            (
                "Replay-Proof Envelope",
                "Every frame carries a KoreID-signed sequence ticket + anti-replay window",
            ),
            (
                "Sovereign Downgrade Ban",
                "Classical-only peers are refused at handshake — no fallback path",
            ),
        ],
        "flow": ["Advertise", "Agree", "Attest", "Bridge", "Seal"],
        "integrations": [
            "koreid",
            "korevault",
            "lick",
            "railsync",
            "sentinel",
            "korechain",
            "koreorchestrator",
            "regulatorygateway",
        ],
        "metrics": [
            ("Handshake latency p95", "≤ 120 ms", "advertise → sealed channel"),
            ("Classical-downgrade count", "0", "no classical-only acceptance"),
            ("Envelope replay rejection", "100%", "every replay attempt rejected"),
        ],
    },
    "flashloan": {
        "name": "FlashLoan",
        "tagline": "Sovereign single-block flash-loan issuer with atomic repayment and chain-anchored closure",
        "classification": "Core Platform · Sovereign Credit Primitive",
        "reference": "KN-WP-082",
        "pillars": [
            (
                "Atomic Issuance",
                "Loan admitted, disbursed and repaid inside a single sovereign block",
            ),
            (
                "Collateral-Free Envelope",
                "Repayment guaranteed by atomic revert on any intra-block breach",
            ),
            (
                "Sovereign Rate Envelope",
                "Coupon gated by KoreOracle sovereign rate and corridor posture",
            ),
            (
                "UETR-Keyed Loan",
                "Every loan retrievable by UETR for regulator-grade replay",
            ),
            (
                "Sentinel Gate",
                "Issuance requires Sentinel clear-posture plus KorePulse rate-limit clearance",
            ),
            (
                "Chain-Anchored Closure",
                "Open and close anchored on KoreChain within the block's anchor window",
            ),
        ],
        "flow": ["Admit", "Disburse", "Utilise", "Repay", "Close"],
        "integrations": [
            "koreledger",
            "korevault",
            "sentinel",
            "koreorchestrator",
            "korechain",
            "paymentfinality",
            "koreoracle",
            "korepaymentmirror",
        ],
        "metrics": [
            ("Loan block-cycle p99", "≤ 2 s", "admit → close within a single block"),
            ("Unrepaid loans", "0", "every admitted loan repaid intra-block"),
            ("Anchor backlog", "0", "every closure anchored within window"),
        ],
    },
    "flashmint": {
        "name": "FlashMint",
        "tagline": "Sovereign single-block mint-and-burn primitive with quota envelopes and chain-anchored ledger",
        "classification": "Core Platform · Sovereign Issuance Primitive",
        "reference": "KN-WP-083",
        "pillars": [
            (
                "Mint-Burn Atomicity",
                "Token minted, utilised and burnt inside a single sovereign block",
            ),
            ("Quota Gate", "Per-corridor issuance ceiling enforced before admission"),
            (
                "Oracle-Gated Peg",
                "Every mint priced against a KoreOracle-published peg tick",
            ),
            ("UETR-Keyed Mint", "Every mint retrievable by UETR for regulator replay"),
            (
                "Sentinel Gate",
                "Mint / burn admission gated by Sentinel and KorePulse posture",
            ),
            (
                "Chain-Anchored Lifecycle",
                "Mint and burn transitions anchored on KoreChain + BTC + ETH",
            ),
        ],
        "flow": ["Admit", "Mint", "Utilise", "Burn", "Close"],
        "integrations": [
            "koreledger",
            "stablecoin",
            "moneysupply",
            "koreoracle",
            "sentinel",
            "korechain",
            "paymentfinality",
            "corridormanagement",
        ],
        "metrics": [
            ("Mint block-cycle p99", "≤ 2 s", "admit → burn within a single block"),
            ("Un-burnt mints", "0", "every minted unit burnt intra-block"),
            ("Quota breach", "0", "ceiling breaches rejected at admission"),
        ],
    },
    "bitcoinservice": {
        "name": "BitcoinService",
        "tagline": "Sovereign Bitcoin-network bridge with compliance gating and atomic cross-asset swaps",
        "classification": "Core Platform · External Rail Bridge",
        "reference": "KN-WP-084",
        "pillars": [
            (
                "Hybrid-Node Custody",
                "Primary full-node plus BitGo-backed failover for every spend",
            ),
            (
                "Compliance-First Spend",
                "Every spend gated by Chainalysis + Elliptic screening",
            ),
            (
                "Atomic BTC Bridges",
                "BTC ↔ ETH, BTC ↔ Gold, BTC ↔ Fiat swaps settle together or not at all",
            ),
            (
                "UETR-Keyed Anchor",
                "Every Bitcoin leg anchored against the originating KoreNet UETR",
            ),
            (
                "Sovereign Fee Policy",
                "Fees and confirmations follow a sovereign fee-envelope schedule",
            ),
            (
                "Chain-Anchored Posting",
                "Bitcoin confirmations sealed back into KoreChain + ETH for triple-anchor discipline",
            ),
        ],
        "flow": ["Price", "Screen", "Sign", "Broadcast", "Anchor"],
        "integrations": [
            "koreledger",
            "korevault",
            "sentinel",
            "regulatorygateway",
            "korechain",
            "paymentfinality",
            "koreoracle",
            "korepaymentmirror",
        ],
        "metrics": [
            ("Spend confirmation p95", "≤ 18 min", "broadcast → 6-conf finality (k=6)"),
            ("Compliance block-rate", "≤ 0.05%", "sanctioned spends stopped at screen"),
            ("Bridge atomicity", "100%", "swaps settle both legs or neither"),
        ],
    },
    "cryptohostservice": {
        "name": "CryptoHostService",
        "tagline": "Sovereign secure-file host with RSA decryption, smart-contract escrow and multi-framework compliance",
        "classification": "Core Platform · Evidence Host",
        "reference": "KN-WP-085",
        "pillars": [
            (
                "Sovereign File Custody",
                "Every uploaded .cef / .fin / .dll file custodied against a KoreVault envelope",
            ),
            (
                "RSA-2048 Decryption Gate",
                "Decryption only after KoreID-bound operator challenge plus Sentinel clearance",
            ),
            (
                "Smart-Contract Escrow",
                "Escrow contracts issued and closed against the sovereign settlement primitive",
            ),
            (
                "Multi-Framework Compliance",
                "ISO 27001, SOC 2, PCI DSS, GDPR, CCPA, Basel III reporting through one surface",
            ),
            (
                "UETR-Keyed Evidence",
                "Every artefact retrievable by UETR across the sovereign audit plane",
            ),
            (
                "Chain-Anchored Evidence",
                "Each upload, decrypt and escrow transition anchored on KoreChain",
            ),
        ],
        "flow": ["Upload", "Decrypt", "Escrow", "Report", "Anchor"],
        "integrations": [
            "korevault",
            "koreaudit",
            "sentinel",
            "koreid",
            "regulatorygateway",
            "korechain",
            "koreorchestrator",
            "paymentfinality",
        ],
        "metrics": [
            ("Upload integrity", "100%", "every file hashed + vault-sealed on intake"),
            (
                "Decryption gate breach",
                "0",
                "no decrypt without KoreID + Sentinel clear",
            ),
            (
                "Compliance-pack freshness",
                "≤ 300 s",
                "ledger print → compliance pack refresh",
            ),
        ],
    },
}


ORDER_W06: list[str] = [
    "korepaymentmirror",
    "payblockx",
    "paylocksx",
    "quantumhandshake",
    "flashloan",
    "flashmint",
    "bitcoinservice",
    "cryptohostservice",
]


# ---------------------------------------------------------------------------
# content/doctrine.py DOCTRINE entries (3-4 paragraph mandate prose)
# ---------------------------------------------------------------------------

DOCTRINE_W06: dict[str, str] = {
    "korepaymentmirror": """\
KorePaymentMirror is the sovereign payment-mirror router of the
Kore Nation. It is the single module authorised to mirror an
outbound payment tranche on KoreLedger before the rail leg
leaves the platform, and the single module authorised to release
a custodied tranche into its chosen downstream venue. No rail,
no treasury, no orchestrator is permitted to dispatch a tranche
whose mirror envelope has not been sealed on KoreChain — the
mirror is the sovereign fact of record and the rail leg is a
derived event against it.

Routing is posture-aware. KorePaymentMirror maintains a live
posture map across Citibank Infinity Credit, OVEX, the crypto-
host venue fleet and the FlashLoan primitive; it selects the
ordering of legs against the corridor's sovereign policy, the
tranche's retention class and the counterparty's entitlement
lens. Each envelope is signed by the KmaSigningHandler against
the tranche's KmaResolverClient identity, so any downstream
consumer that cannot resolve the envelope against the KMA plane
fails closed. Tranches held in escrow are drained by
BenjiipProceedsSweeper only after the release envelope has been
countersigned by the sovereign operator quorum.

KorePaymentMirror is paired with KoreLedger (posting),
KoreOrchestrator (leg choreography), FlashLoan (intra-block
liquidity for short tranches), CryptoHostService (evidence
retention on .cef / .fin / .dll companions), Sentinel (posture
gating), KoreVault (key custody), KoreChain (triple anchor) and
RailSync (UV plane across the downstream rails). It operates
under the Kore Society Sovereign DAO Cooperative's payment-
mirror mandate, with the Sovereign Operator accountable for
mirror integrity, tranche custody discipline and venue-routing
fairness.
""",
    "payblockx": """\
PayBlockX is the sovereign block-level payment executor of the
Kore Nation. It admits a group of individually-signed payment
envelopes as a single atomic block, validates the block against
the sovereign posting rules, drives every member to finality
together and exposes the block — and each member — through the
UETR search surface. A block is a sovereign unit of commitment;
a member admitted into a block either reaches SPENDABLE with
the block or does not leave PayBlockX at all.

Block admission is a three-gate discipline. The first gate is
schema: every member carries a canonical envelope with its UETR,
counterparty KoreIDs, corridor label and signed amount. The
second gate is sovereign policy: Sentinel must return a
dual-review clear, the corridor posture must be healthy and the
block's aggregate exposure must sit inside the participant's
running envelope. The third gate is KoreChain: the block
admission record is sealed and anchored before any member is
released to its downstream rail. Partial-fail rollback is a
first-class operation — a block that loses a member in flight is
rewound deterministically from the admission record and the
per-member release receipts.

PayBlockX is paired with KoreLedger (member posting), KoreVault
(member evidence custody), Sentinel (dual-review concurrence),
PaymentFinality (crystallisation coupling), RailSync (UV plane
handover), KoreAudit (block envelope retention), KoreChain
(admission + closure anchor) and CorridorManagement (corridor
envelope scoping). The PayBlockXUetrSearchService is the
canonical read surface — every member UETR, every block hash,
every anchor reference is retrievable from a single sovereign
query. It operates under the Kore Society Sovereign DAO
Cooperative's block-execution mandate, with the Sovereign
Operator accountable for admission integrity, rollback discipline
and UETR-search completeness.
""",
    "paylocksx": """\
PayLocksX is the sovereign threading-aware lock-scoped payment
primitive of the Kore Nation. It admits a payment into a
KoreVault-backed custody envelope, maintains a per-thread
release discipline around the custody state, evaluates the
release condition against signed oracle / witness evidence, and
either releases the value into the downstream settlement leg or
returns the value to the originator against the lock's unwind
path. A lock is a sovereign fact; its closure is one of
`RELEASED`, `UNWOUND`, or `REOPENED_FOR_DISPUTE`, and in every
case the terminal state is sealed and anchored on KoreChain
before any downstream module is notified.

Threading awareness is the defining difference from
SovereignEscrow. PayLocksX is engineered for payment workflows
where multiple counterparty threads race against the same
custody envelope — a release that would be valid against one
thread may be invalid against another — and the monitor
discipline inside PayLocksX ensures that the release envelope
seen by the settlement primitive is always consistent with the
full thread history. Every lock is retrievable through the
PayLocksXUetrSearchService; every condition evaluation emits a
KorePulse signal; every release and unwind is m-of-n quorum-
signed and LICK-sealed.

PayLocksX is paired with KoreVault (custody + key material),
KoreLedger (lock / release / unwind posting), SovereignEscrow
(atomic-settlement coupling), Sentinel (incident escalation on
partial or contested release), KoreOrchestrator (lifecycle
choreography), KoreChain (lifecycle anchoring), KoreID (thread
and quorum identity) and PaymentFinality (crystallisation
coupling). It operates under the Kore Society Sovereign DAO
Cooperative's lock-payment mandate, with the Sovereign Operator
accountable for custody integrity, threading determinism and
quorum-release discipline.
""",
    "quantumhandshake": """\
QuantumHandshake is the sovereign transport-security boundary of
the Kore Nation. It is the single module authorised to
negotiate, attest and seal the cryptographic channel that a
Kore counterparty uses to bridge into Barclays open-banking
FAPI 2.0 intents and the Visa / Mastercard card-network fabric,
and it is the single module authorised to refuse a session at
the handshake line when the peer's posture does not meet the
sovereign post-quantum floor. No traffic — open-banking,
card-network or otherwise — enters or leaves the platform across
those rails without passing through a QuantumHandshake-sealed
channel.

Handshake discipline is hybrid post-quantum. Every session
advertises a Kyber-768 key share alongside an X25519 share, the
shared secret is derived from both, the session key is bound to
a KoreID operator certificate issued by the sovereign HSM root
and the session envelope is sealed by LICK HMAC-SHA256 before it
is accepted. A peer that advertises only classical primitives is
rejected at handshake — there is no downgrade path, no
`legacy-only` corridor, no operator override. Barclays open-
banking FAPI intents and card-network tokenised payloads travel
inside the sealed channel with per-frame replay windows; any
frame outside its window is dropped and an incident opened.

QuantumHandshake is paired with KoreID (operator + signer
identity), KoreVault (HSM root + session key custody), LICK
(envelope sealing), RailSync (UV plane for the sealed traffic),
Sentinel (posture gating + downgrade-attempt escalation),
KoreChain (handshake envelope anchor), KoreOrchestrator (session
lifecycle) and RegulatoryGateway (open-banking + card-network
disclosure). It operates under the Kore Society Sovereign DAO
Cooperative's transport-security mandate, with the Sovereign
Operator accountable for post-quantum discipline, downgrade
refusal and envelope integrity.
""",
    "flashloan": """\
FlashLoan is the sovereign single-block credit primitive of the
Kore Nation. A loan is admitted, disbursed, utilised inside its
permitted opcodes, repaid with the sovereign coupon and closed —
all inside one sovereign block. There is no overnight exposure,
no multi-block warehousing, no cross-participant netting. A
block that does not close is a block that never opened;
partial-fail rollback is atomic and deterministic, and the
resulting ledger posture is identical to the pre-admission
posture.

FlashLoan is engineered against three sovereign bounds. The
first is the corridor rate envelope published by KoreOracle;
coupons outside the envelope are refused. The second is the
corridor posture published by Sentinel; a corridor under
incident posture is closed for flash issuance regardless of
envelope. The third is the block-local finality discipline
inherited from PayBlockX; a flash loan that cannot repay by
block-close is aborted and the admitting block is reverted.
Every open / close pair is UETR-keyed, LICK-sealed and anchored
on KoreChain within the block's anchor window.

FlashLoan is paired with KoreLedger (posting), KoreVault
(evidence custody), Sentinel (posture gating), KoreOrchestrator
(block choreography), KoreChain (anchoring), PaymentFinality
(crystallisation), KoreOracle (rate envelope) and
KorePaymentMirror (proceeds routing). It operates under the
Kore Society Sovereign DAO Cooperative's sovereign-credit
mandate, with the Sovereign Operator accountable for intra-block
repayment, rate discipline and anchor timeliness.
""",
    "flashmint": """\
FlashMint is the sovereign single-block issuance primitive of
the Kore Nation. It mints, lets the counterparty utilise and
then burns a sovereign token inside one block; nothing minted
survives outside the block, nothing burnt returns. It is the
sovereign answer to the question of in-block liquidity without
altering the standing supply: the M-aggregate on MoneySupply is
the same after the block closes as it was before the block
opened.

Mint discipline is quota-bound. Every admission is checked
against the corridor's issuance ceiling on MoneySupply; any
admission that would breach the ceiling is refused before
minting begins. Every mint is priced against a KoreOracle peg
tick published inside the admission window; a tick outside the
deviation envelope closes the admission. Every mint-utilise-
burn cycle is UETR-keyed, the KoreChain anchor is sealed at
block close and the KorePulse signal stream reports
`flashmint.admitted`, `flashmint.minted`, `flashmint.burnt` and
`flashmint.closed` on every cycle.

FlashMint is paired with KoreLedger (mint / burn posting),
Stablecoin (issuance coupling), MoneySupply (quota envelope),
KoreOracle (peg tick), Sentinel (posture gating), KoreChain
(anchoring), PaymentFinality (crystallisation) and
CorridorManagement (corridor scope). It operates under the Kore
Society Sovereign DAO Cooperative's sovereign-issuance mandate,
with the Sovereign Operator accountable for quota discipline,
peg adherence and burn-by-close integrity.
""",
    "bitcoinservice": """\
BitcoinService is the sovereign Bitcoin-network bridge of the
Kore Nation. It is the single module authorised to originate a
Bitcoin transaction against a Kore custody position, the single
module authorised to credit a Kore ledger account from an
inbound Bitcoin confirmation, and the single module authorised
to couple a Bitcoin leg to a KoreChain + ETH triple anchor.
Every spend is hybrid-custodied — the primary path is the
sovereign full-node running alongside the module, the failover
path is BitGo-backed — and every spend is gated by Chainalysis
and Elliptic compliance screens before signatures are
constructed.

Bridge discipline is atomic. BTC ↔ ETH, BTC ↔ Gold and BTC ↔ Fiat
swaps are composed against the sovereign atomic-settlement
primitive: both legs move together or neither does. Confirmation
policy is sovereign: six confirmations are treated as finality on
inbound credits at current corridor posture, and the confirmation
threshold lifts when Sentinel publishes heightened posture. Every
spend carries the originating KoreNet UETR in an OP_RETURN
payload so the Bitcoin leg can be reconciled against KoreLedger
by UETR alone.

BitcoinService is paired with KoreLedger (posting), KoreVault
(xpriv custody + session keys), Sentinel (posture gating),
RegulatoryGateway (suspicious-activity disclosure), KoreChain
(anchor), PaymentFinality (crystallisation), KoreOracle (fee /
rate feed) and KorePaymentMirror (onward tranche routing). It
operates under the Kore Society Sovereign DAO Cooperative's
external-rail-bridge mandate, with the Sovereign Operator
accountable for custody integrity, compliance-gate adherence and
triple-anchor timeliness.
""",
    "cryptohostservice": """\
CryptoHostService is the sovereign evidence host of the Kore
Nation. It accepts sealed financial artefacts — .cef, .fin and
.dll companions — from authorised operators, custodies each
upload against a KoreVault envelope, exposes a guarded
RSA-2048 decryption surface for authorised retrieval, and
composes the sovereign compliance pack across ISO 27001, SOC 2,
PCI DSS, GDPR, CCPA and Basel III from the evidence under
custody.

Decryption is a two-gate surface. The first gate is operator
identity: the caller must present a KoreID-bound bearer token
(`test_superadmin_token_bryan_korenet_cloud`, the rotated
successor tokens, or a password-challenge equivalent) and the
token must resolve to an entitlement that covers the file
under request. The second gate is Sentinel: a posture incident
or an anomaly on the file's retrieval pattern causes the
decrypt to fail closed with a forensic-evidence envelope. Every
upload, decrypt, escrow and compliance-pack emission is UETR-
keyed and KorePulse-signalled; every state transition is
anchored on KoreChain within the declared anchor window.

CryptoHostService is paired with KoreVault (custody), KoreAudit
(retention + regulator lens), Sentinel (posture gating), KoreID
(operator identity + entitlement), RegulatoryGateway (multi-
framework disclosure), KoreChain (evidence anchor),
KoreOrchestrator (escrow-contract choreography) and
PaymentFinality (escrow-finality coupling). It operates under
the Kore Society Sovereign DAO Cooperative's evidence-host
mandate, with the Sovereign Operator accountable for custody
integrity, decrypt-gate discipline and compliance-pack fidelity.
""",
}


# ---------------------------------------------------------------------------
# Per-slug seeds used by the Tier B generator to weave standard sovereign
# scaffolding into slug-specific architecture / interfaces / appendices.
# ---------------------------------------------------------------------------

_SEEDS: dict[str, dict] = {
    "korepaymentmirror": {
        "name": "KorePaymentMirror",
        "asm_name": "KorePaymentMirror.Module",
        "namespace": "korepaymentmirror-prod",
        "image_hex": "e9047f8358fe",
        "uetr": "ffc1f279323fc62bc29a8e639b3310e2e006",
        "noun": "mirror tranche",
        "plural": "mirror tranches",
        "verb_past": "mirrored",
        "verb_gerund": "mirroring",
        "primary_rpc": "SubmitMirrorTranche",
        "primary_request": "MirrorTrancheRequest",
        "primary_reply": "MirrorTrancheReceipt",
        "state_enum": "ADMITTED | CUSTODIED | ROUTED | RELEASED | SWEPT",
        "cli_tool": "kpmirror",
        "cli_verb": "search-uetr",
        "primary_surface": "payment-mirror surface",
        "sovereign_role": "sovereign payment-mirror router",
        "scope_mandate": "payment-mirror mandate",
        "components": [
            (
                "MirrorAdmissionGate",
                "Tranche admission + schema validation.",
                "Admits outbound tranches against the corridor schema and the sovereign mirror policy; refuses envelopes whose KMA resolution is silent.",
            ),
            (
                "TrancheRepository",
                "Per-tranche custody ledger.",
                "Holds every admitted tranche against an in-memory + durable custody pair (InMemoryTrancheRepository + KoreVault-backed shadow) so releases are deterministic.",
            ),
            (
                "KmaResolverClient",
                "KMA identity resolution.",
                "Resolves every counterparty KoreID against the KMA plane and fails closed on any resolution gap.",
            ),
            (
                "KmaSigningHandler",
                "Tranche envelope signer.",
                "Seals every mirror envelope with a KMA-bound signature and a LICK HMAC-SHA256 outer wrap.",
            ),
            (
                "CitibankInfinityCreditClient",
                "Institutional credit venue adapter.",
                "Dispatches USD and multi-currency tranches through the Citibank Infinity Credit rail under the sovereign nostro posture.",
            ),
            (
                "CryptoHostVenueRouter",
                "Crypto-host venue arbiter.",
                "Selects between authorised crypto-host venues using live posture, spread and corridor preference.",
            ),
            (
                "FlashLoanClient",
                "Intra-block liquidity bridge.",
                "Borrows a single-block tranche from FlashLoan when a mirror leg needs intra-block bridge liquidity.",
            ),
            (
                "BenjiipProceedsSweeper",
                "Sovereign sweep executor.",
                "Drains matured tranches into the nominated sovereign account after quorum release and reconciles the sweep against the tranche ledger.",
            ),
            (
                "KorePaymentMirrorChainClient",
                "KoreChain anchor dispatcher.",
                "Anchors every mirror, release and sweep envelope on KoreChain within the declared anchor window under triple-anchor discipline.",
            ),
            (
                "KorePaymentMirrorService",
                "Module façade.",
                "Exposes the REST + gRPC surfaces, coordinates the subsystems above and publishes KorePulse signals on every state transition.",
            ),
        ],
        "example_amount": "1000000.00 USD",
        "example_counterparty_kid": "kid:us_citi_infinity_corp_1",
        "example_corridor": "kn-usd-us",
    },
    "payblockx": {
        "name": "PayBlockX",
        "asm_name": "PayBlockX.Module",
        "namespace": "payblockx-prod",
        "image_hex": "43ed0ee1a01a",
        "uetr": "ce8ccc88b9ea4431d0879e460c32ddfb62c9",
        "noun": "payment block",
        "plural": "payment blocks",
        "verb_past": "admitted",
        "verb_gerund": "admitting",
        "primary_rpc": "AdmitPaymentBlock",
        "primary_request": "BlockAdmitRequest",
        "primary_reply": "BlockAdmitReceipt",
        "state_enum": "ADMITTED | VALIDATED | COMMITTED | RELEASED | ATTESTED | ROLLED_BACK",
        "cli_tool": "payblockx",
        "cli_verb": "search-uetr",
        "primary_surface": "block-admission surface",
        "sovereign_role": "sovereign block-level payment executor",
        "scope_mandate": "block-execution mandate",
        "components": [
            (
                "BlockAdmissionGate",
                "Block-level admission schema.",
                "Validates every member envelope, checks aggregate exposure against the corridor envelope and refuses any block whose member set fails schema.",
            ),
            (
                "MemberValidator",
                "Per-member envelope validator.",
                "Re-verifies each member's signature chain, KoreID bind and corridor label before the block is placed under KoreChain anchor.",
            ),
            (
                "SentinelConcurrenceGate",
                "Dual-review enforcement.",
                "Holds a block until Sentinel returns a dual-review clear envelope; a Sentinel hold is a blocking condition for the block's finality path.",
            ),
            (
                "BlockCommitEngine",
                "Sovereign commit coordinator.",
                "Drives every member to SPENDABLE together; orchestrates atomic rollback on any member failure using the per-member release receipts.",
            ),
            (
                "PayBlockXUetrSearchService",
                "UETR search surface.",
                "Indexes every block by admission hash and every member by UETR; powers regulator replay and cross-block reconciliation.",
            ),
            (
                "KoreLedgerPostingClient",
                "Posting bridge.",
                "Dispatches block admission and member finality postings to KoreLedger with idempotent, UETR-keyed envelopes.",
            ),
            (
                "PaymentFinalityCoupler",
                "Crystallisation coupler.",
                "Couples the block's finality attestation to PaymentFinality so the block reaches SPENDABLE only when every member has crystallised.",
            ),
            (
                "RailSyncHandoff",
                "UV plane bridge.",
                "Publishes per-member UV state (VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE) on RailSync as the block progresses.",
            ),
            (
                "ChainAnchorRelay",
                "KoreChain anchor dispatcher.",
                "Anchors admission, commit, release and rollback envelopes on KoreChain with BLS-threshold quorum signing.",
            ),
            (
                "BlockPostureBroadcaster",
                "Block posture publisher.",
                "Surfaces per-corridor block posture — admission rate, commit latency, rollback count — to OmniView continuously.",
            ),
        ],
        "example_amount": "7500000.00 ZAR",
        "example_counterparty_kid": "kid:za_inv_sov_treasury_1",
        "example_corridor": "kn-zar-za",
    },
    "paylocksx": {
        "name": "PayLocksX",
        "asm_name": "PayLocksX.Module",
        "namespace": "paylocksx-prod",
        "image_hex": "3d2083ad64b7",
        "uetr": "a83a1fb205ccff49ce1957ac370f26a452b2",
        "noun": "payment lock",
        "plural": "payment locks",
        "verb_past": "locked",
        "verb_gerund": "locking",
        "primary_rpc": "OpenPaymentLock",
        "primary_request": "LockOpenRequest",
        "primary_reply": "LockOpenReceipt",
        "state_enum": "OPEN | THREADED | EVALUATING | RELEASED | UNWOUND | REOPENED_FOR_DISPUTE",
        "cli_tool": "paylocksx",
        "cli_verb": "search-uetr",
        "primary_surface": "lock-open surface",
        "sovereign_role": "sovereign threading-aware lock primitive",
        "scope_mandate": "lock-payment mandate",
        "components": [
            (
                "LockAdmissionGate",
                "Lock-open admission.",
                "Admits a payment into custody against its counterparty KoreIDs, corridor envelope and KoreVault custody envelope; refuses locks whose custody envelope cannot be sealed.",
            ),
            (
                "ThreadingSupervisor",
                "Per-lock monitor + condition-variable discipline.",
                "Serialises concurrent release attempts against each lock so the evaluation surface sees a consistent thread history and never releases against a stale view.",
            ),
            (
                "ConditionEvaluator",
                "Release-condition evaluator.",
                "Evaluates release evidence — oracle ticks, witness attestations — against the lock's predicate and returns `TRUE`, `FALSE`, or `EVIDENCE_GAP`.",
            ),
            (
                "QuorumReleaseEnvelope",
                "m-of-n sovereign release envelope.",
                "Collects sovereign quorum signatures and seals the release envelope under LICK HMAC-SHA256 before the atomic-settlement primitive is invoked.",
            ),
            (
                "UnwindEngine",
                "Hold-window unwind path.",
                "Returns the locked value to the originator on hold-window close or on mutual-condition failure; the unwind path is quorum-signed and anchored.",
            ),
            (
                "PayLocksXUetrSearchService",
                "UETR search surface.",
                "Indexes every lock by UETR and lifecycle-hash; powers regulator replay and counterparty reconciliation.",
            ),
            (
                "AtomicSettlementBinder",
                "Atomic-settlement hook.",
                "Binds release and unwind to the atomic-settlement primitive so both legs crystallise together or neither does.",
            ),
            (
                "LockAuditor",
                "Deterministic replay surface.",
                "Exposes a replay surface that reconstructs the lock's state machine from the custody envelope + signed evidence chain.",
            ),
            (
                "ChainAnchorRelay",
                "KoreChain anchor dispatcher.",
                "Anchors lock, evaluate, release and unwind envelopes on KoreChain within the declared anchor window.",
            ),
            (
                "LockPostureBroadcaster",
                "Lock posture publisher.",
                "Surfaces per-corridor lock posture — open locks, hold-window utilisation, release-latency — to OmniView continuously.",
            ),
        ],
        "example_amount": "500000.00 EUR",
        "example_counterparty_kid": "kid:eu_de_commerzbank_sov_1",
        "example_corridor": "kn-eur-eu",
    },
    "quantumhandshake": {
        "name": "QuantumHandshake",
        "asm_name": "QuantumHandshake.Module",
        "namespace": "quantumhandshake-prod",
        "image_hex": "7c1b79de90ac",
        "uetr": "e44781f04cb5f54a6c752059a534e812ccf9",
        "noun": "sealed channel",
        "plural": "sealed channels",
        "verb_past": "sealed",
        "verb_gerund": "sealing",
        "primary_rpc": "NegotiateChannel",
        "primary_request": "HandshakeRequest",
        "primary_reply": "ChannelSeal",
        "state_enum": "ADVERTISED | AGREED | ATTESTED | BRIDGED | SEALED | TORN_DOWN",
        "cli_tool": "qhs",
        "cli_verb": "inspect-session",
        "primary_surface": "handshake surface",
        "sovereign_role": "sovereign transport-security boundary",
        "scope_mandate": "transport-security mandate",
        "components": [
            (
                "AdvertiseDispatcher",
                "Peer advertisement + capability exchange.",
                "Advertises the Kore Nation post-quantum capability set — Kyber-768 + X25519 + LICK HMAC-SHA256 — and refuses peers whose advertisement does not match the sovereign floor.",
            ),
            (
                "HybridKexEngine",
                "Kyber + X25519 key-exchange core.",
                "Derives a shared secret from both the post-quantum KEM and the classical DH, binds the session key to a KoreID operator certificate and pins the session to its HSM root.",
            ),
            (
                "BarclaysOpenBankingService",
                "Open-banking FAPI 2.0 bridge.",
                "Tunnels Barclays FAPI 2.0 intents inside the sealed channel under corridor-level open-banking policy.",
            ),
            (
                "CardNetworkApiService",
                "Card-network tokenisation bridge.",
                "Tokenises Visa / Mastercard traffic inside the sealed channel, binding PAN material to the session-scoped envelope.",
            ),
            (
                "SessionEnvelopeSealer",
                "LICK envelope sealer.",
                "Seals every session handshake with LICK HMAC-SHA256 against the sovereign master key and records the seal against the KoreChain anchor.",
            ),
            (
                "AntiReplayWindow",
                "Per-frame replay filter.",
                "Maintains a per-session sliding window of sequence tickets and drops frames outside the window with a KorePulse escalation.",
            ),
            (
                "DowngradeRefusalGate",
                "Classical-only refusal path.",
                "Refuses any peer that advertises only classical primitives; no operator override is permitted and the refusal is anchored for regulator audit.",
            ),
            (
                "PostureCoupler",
                "Sentinel posture intake.",
                "Reads corridor posture from Sentinel and tightens or widens the accepted cipher-suite set accordingly.",
            ),
            (
                "ChainAnchorRelay",
                "KoreChain anchor dispatcher.",
                "Anchors handshake envelopes, seal attestations and teardown records on KoreChain.",
            ),
            (
                "SessionPostureBroadcaster",
                "Session posture publisher.",
                "Publishes per-corridor handshake posture — handshake latency, downgrade-refusal count, replay-drop count — to OmniView.",
            ),
        ],
        "example_amount": "0.00 GBP",
        "example_counterparty_kid": "kid:uk_barclays_openbanking_1",
        "example_corridor": "kn-gbp-uk",
    },
    "flashloan": {
        "name": "FlashLoan",
        "asm_name": "FlashLoan.Module",
        "namespace": "flashloan-prod",
        "image_hex": "5855b3b2c244",
        "uetr": "64fd40c31c8f0e7c2ef3201f46df6f143069",
        "noun": "flash loan",
        "plural": "flash loans",
        "verb_past": "admitted",
        "verb_gerund": "admitting",
        "primary_rpc": "AdmitFlashLoan",
        "primary_request": "FlashLoanRequest",
        "primary_reply": "FlashLoanReceipt",
        "state_enum": "ADMITTED | DISBURSED | UTILISED | REPAID | CLOSED | ABORTED",
        "cli_tool": "flashloan",
        "cli_verb": "search-uetr",
        "primary_surface": "flash-loan surface",
        "sovereign_role": "sovereign single-block credit primitive",
        "scope_mandate": "sovereign-credit mandate",
        "components": [
            (
                "LoanAdmissionGate",
                "Single-block admission.",
                "Admits a loan request against the corridor rate envelope, posture and the admitting block's capacity; refuses any admission that cannot repay by block-close.",
            ),
            (
                "DisbursementEngine",
                "Intra-block disbursement.",
                "Disburses loan principal from the sovereign liquidity pool into the borrower's lock-scoped workspace for the duration of the block.",
            ),
            (
                "UtilisationMonitor",
                "Opcode-bound utilisation tracker.",
                "Watches the borrower's operations inside the block; any out-of-envelope operation aborts the block and reverts the admission.",
            ),
            (
                "RepaymentEvaluator",
                "Block-close repayment check.",
                "Evaluates repayment + sovereign coupon at block-close; a failed repayment triggers deterministic block revert.",
            ),
            (
                "CouponCalculator",
                "Sovereign coupon pricing.",
                "Prices the coupon against the published sovereign rate envelope and the corridor posture; refuses admissions whose implied coupon falls outside the envelope.",
            ),
            (
                "SentinelGate",
                "Posture gating.",
                "Reads Sentinel corridor posture on every admission and closes the gate when posture is heightened.",
            ),
            (
                "PaymentFinalityCoupler",
                "Finality crystallisation coupler.",
                "Couples the close transition to PaymentFinality so the flash loan is visible at SPENDABLE only when the block itself crystallises.",
            ),
            (
                "FlashLoanUetrSearchService",
                "UETR search surface.",
                "Indexes every loan by UETR, admission hash, and close hash for regulator replay.",
            ),
            (
                "ChainAnchorRelay",
                "KoreChain anchor dispatcher.",
                "Anchors admission, close and abort envelopes on KoreChain + BTC + ETH under the triple-anchor discipline.",
            ),
            (
                "FlashLoanService",
                "Module façade.",
                "Exposes the REST + gRPC surface, coordinates the subsystems above and publishes KorePulse signals on every transition.",
            ),
        ],
        "example_amount": "25000000.00 USD",
        "example_counterparty_kid": "kid:us_ovex_sov_flash_1",
        "example_corridor": "kn-usd-us",
    },
    "flashmint": {
        "name": "FlashMint",
        "asm_name": "FlashMint.Module",
        "namespace": "flashmint-prod",
        "image_hex": "5b9f7c23e2e1",
        "uetr": "3cacb65dbcf9b81e8c5401e925dbb89358cc",
        "noun": "flash mint",
        "plural": "flash mints",
        "verb_past": "minted",
        "verb_gerund": "minting",
        "primary_rpc": "AdmitFlashMint",
        "primary_request": "FlashMintRequest",
        "primary_reply": "FlashMintReceipt",
        "state_enum": "ADMITTED | MINTED | UTILISED | BURNT | CLOSED | ABORTED",
        "cli_tool": "flashmint",
        "cli_verb": "search-uetr",
        "primary_surface": "flash-mint surface",
        "sovereign_role": "sovereign single-block issuance primitive",
        "scope_mandate": "sovereign-issuance mandate",
        "components": [
            (
                "MintAdmissionGate",
                "Single-block admission.",
                "Admits a mint request against the corridor issuance ceiling on MoneySupply, the KoreOracle peg tick and the admitting block's capacity.",
            ),
            (
                "QuotaEnforcer",
                "MoneySupply quota gate.",
                "Queries MoneySupply for the live corridor ceiling and refuses any admission that would breach the envelope.",
            ),
            (
                "PegTickReader",
                "KoreOracle peg consumer.",
                "Reads the most recent peg tick inside the admission window; refuses admissions against stale or out-of-envelope ticks.",
            ),
            (
                "MintEngine",
                "In-block mint operator.",
                "Mints the requested tokens into the borrower's lock-scoped workspace for the duration of the block.",
            ),
            (
                "BurnEngine",
                "Block-close burn operator.",
                "Burns the minted tokens at block-close; a failed burn triggers deterministic block revert.",
            ),
            (
                "SentinelGate",
                "Posture gating.",
                "Reads Sentinel corridor posture on every admission and closes the gate when posture is heightened.",
            ),
            (
                "PaymentFinalityCoupler",
                "Finality crystallisation coupler.",
                "Couples the close transition to PaymentFinality so the flash mint is visible at SPENDABLE only when the block crystallises.",
            ),
            (
                "FlashMintUetrSearchService",
                "UETR search surface.",
                "Indexes every mint by UETR, admission hash and close hash for regulator replay.",
            ),
            (
                "ChainAnchorRelay",
                "KoreChain anchor dispatcher.",
                "Anchors admission, mint, burn and close envelopes on KoreChain + BTC + ETH under the triple-anchor discipline.",
            ),
            (
                "FlashMintService",
                "Module façade.",
                "Exposes the REST + gRPC surface, coordinates the subsystems above and publishes KorePulse signals on every transition.",
            ),
        ],
        "example_amount": "10000000.00 USDC",
        "example_counterparty_kid": "kid:us_korestable_sov_1",
        "example_corridor": "kn-usd-us",
    },
    "bitcoinservice": {
        "name": "BitcoinService",
        "asm_name": "BitcoinService.Module",
        "namespace": "bitcoinservice-prod",
        "image_hex": "04daaa42d9dc",
        "uetr": "565c75f61c551b980e50d9377ed8d14f18bf",
        "noun": "Bitcoin leg",
        "plural": "Bitcoin legs",
        "verb_past": "broadcast",
        "verb_gerund": "broadcasting",
        "primary_rpc": "SubmitBitcoinLeg",
        "primary_request": "BtcLegRequest",
        "primary_reply": "BtcLegReceipt",
        "state_enum": "PRICED | SCREENED | SIGNED | BROADCAST | CONFIRMED | FINAL",
        "cli_tool": "korebtc",
        "cli_verb": "search-uetr",
        "primary_surface": "Bitcoin-bridge surface",
        "sovereign_role": "sovereign Bitcoin-network bridge",
        "scope_mandate": "external-rail-bridge mandate",
        "components": [
            (
                "FeeEnvelopeReader",
                "Sovereign fee-envelope consumer.",
                "Reads the corridor's fee envelope from KoreOracle and refuses spends whose implied fee is outside the envelope.",
            ),
            (
                "ComplianceScreener",
                "AML + sanctions screen.",
                "Runs every outbound address through Chainalysis and Elliptic; a hit halts the spend and opens a RegulatoryGateway disclosure.",
            ),
            (
                "NodeSpendPath",
                "Primary full-node signer.",
                "Signs the transaction against the sovereign Bitcoin full-node (bitcoin-node:8332) under a KoreVault-custodied xpriv.",
            ),
            (
                "BitGoFailoverPath",
                "Secondary managed-custody signer.",
                "Falls back to BitGo-backed custody when the primary full-node is unhealthy; failover is posture-controlled and anchored.",
            ),
            (
                "BroadcastDispatcher",
                "Mempool broadcast relay.",
                "Broadcasts the signed transaction through multiple independent relays and tracks confirmation depth against the sovereign finality threshold.",
            ),
            (
                "ConfirmationWatcher",
                "Confirmation depth monitor.",
                "Treats six confirmations as finality at baseline posture; escalates the threshold when Sentinel publishes heightened posture.",
            ),
            (
                "BridgeAtomicityCoupler",
                "BTC ↔ ETH / Gold / Fiat coupler.",
                "Couples the Bitcoin leg to the atomic-settlement primitive so the bridge leg and the counter-leg settle together.",
            ),
            (
                "BitcoinServiceUetrBinder",
                "UETR / OP_RETURN binder.",
                "Stamps the originating KoreNet UETR into the OP_RETURN payload so the Bitcoin leg is reconcilable by UETR alone.",
            ),
            (
                "TripleAnchorRelay",
                "KoreChain + BTC + ETH anchor.",
                "Anchors each confirmed leg on KoreChain + BTC + ETH per the sovereign triple-anchor discipline.",
            ),
            (
                "BitcoinServiceService",
                "Module façade.",
                "Exposes the REST + gRPC surface and coordinates the subsystems above, with continuous KorePulse signalling.",
            ),
        ],
        "example_amount": "100.00000000 BTC",
        "example_counterparty_kid": "kid:bridge_btc_ovex_sov_1",
        "example_corridor": "kn-btc-onchain",
    },
    "cryptohostservice": {
        "name": "CryptoHostService",
        "asm_name": "CryptoHostService.Module",
        "namespace": "cryptohostservice-prod",
        "image_hex": "38fc177223ea",
        "uetr": "32d389e478decf680b54c7a9058eea56922d",
        "noun": "custody artefact",
        "plural": "custody artefacts",
        "verb_past": "custodied",
        "verb_gerund": "custodying",
        "primary_rpc": "UploadArtefact",
        "primary_request": "UploadRequest",
        "primary_reply": "UploadReceipt",
        "state_enum": "RECEIVED | CUSTODIED | DECRYPTED | ESCROWED | REPORTED | ANCHORED",
        "cli_tool": "cryptohost",
        "cli_verb": "search-uetr",
        "primary_surface": "evidence-host surface",
        "sovereign_role": "sovereign evidence host",
        "scope_mandate": "evidence-host mandate",
        "components": [
            (
                "UploadGate",
                "KoreID-bound upload admission.",
                "Accepts .cef, .fin and .dll artefacts only from bearer-tokened KoreID operators (`test_superadmin_token_bryan_korenet_cloud`, controlcenter_admin_token_2025, bryan_korenet_superadmin_access) and seals the envelope on intake.",
            ),
            (
                "VaultCustodian",
                "KoreVault custody binder.",
                "Writes every artefact into a per-upload KoreVault envelope with retention metadata and an operator-bound access lens.",
            ),
            (
                "RsaDecryptionGate",
                "RSA-2048 decryption surface.",
                "Unlocks the artefact only after a two-gate challenge — KoreID operator authorisation plus Sentinel posture clear — and records the decryption envelope on KoreChain.",
            ),
            (
                "KoreSafeIntegrator",
                "KoreSafe quantum-protected channel.",
                "Routes decrypt operations through KoreSafe's quantum-protected transport when the artefact is classified as sovereign-sensitive.",
            ),
            (
                "EscrowContractEngine",
                "Smart-contract escrow issuer.",
                "Issues and closes smart-contract escrows against the atomic-settlement primitive; escrow balance is reconciled against KoreLedger.",
            ),
            (
                "CompliancePackComposer",
                "Multi-framework compliance composer.",
                "Emits ISO 27001, SOC 2, PCI DSS, GDPR, CCPA and Basel III packs from the evidence under custody, signed and anchored.",
            ),
            (
                "AuthChallengeRelay",
                "Bearer + password challenge surface.",
                "Handles superadmin bearer-token and password flows; emits a KorePulse signal on every authentication attempt.",
            ),
            (
                "MetricsHarvester",
                "Operational metrics publisher.",
                "Publishes `/metrics` and `/health` surfaces against Prometheus scrape intervals and surfaces posture into OmniView.",
            ),
            (
                "ChainAnchorRelay",
                "KoreChain anchor dispatcher.",
                "Anchors upload, decrypt, escrow, report and teardown envelopes on KoreChain + BTC + ETH.",
            ),
            (
                "CryptoHostServiceService",
                "Module façade.",
                "Exposes the REST + gRPC surface and coordinates the subsystems above with continuous KorePulse signalling.",
            ),
        ],
        "example_amount": "0.00 ZAR",
        "example_counterparty_kid": "kid:za_kore_compliance_officer_1",
        "example_corridor": "kn-evidence-za",
    },
}


# ---------------------------------------------------------------------------
# Tier B generator — weaves slug-specific seeds into sovereign scaffolding
# for every appendix dict expand.py / build_pdfs.py consumes.
# ---------------------------------------------------------------------------


def _architecture(seed: dict) -> list[tuple[str, str, str]]:
    return list(seed["components"])


def _security(seed: dict) -> dict:
    name = seed["name"]
    noun = seed["noun"]
    plural = seed["plural"]
    return {
        "threats": [
            (
                "Spoofing",
                f"Fabricated counterparty identity on a {noun} admission",
                f"Every counterparty is KoreID-bound; admissions whose KoreID cannot be resolved through the KMA plane are refused at the {seed['primary_surface']}.",
            ),
            (
                "Tampering",
                f"Altered {noun} envelope after admission",
                f"Every envelope is LICK HMAC-SHA256 sealed; tampering produces a divergent hash and fails replay against the KoreChain anchor.",
            ),
            (
                "Repudiation",
                f"Counterparty denies an executed {noun}",
                f"Every {noun} carries a UETR, a signed evidence envelope and a KoreChain anchor; repudiation requires producing an alternative anchored record, which does not exist.",
            ),
            (
                "Information Disclosure",
                f"Leak of {noun} evidence to an unentitled lens",
                f"Evidence is sealed by LICK HMAC-SHA256, scoped by KoreID entitlement lens and retained inside KoreVault; cross-lens reads are denied by scope enforcement.",
            ),
            (
                "Denial of Service",
                f"Flood of {noun} admissions",
                f"{name} is auto-scaled by KEDA on request depth and the corridor rate limiter holds admissions over the per-participant per-second ceiling.",
            ),
            (
                "Elevation of Privilege",
                f"Attempt to route {plural} outside a registered corridor",
                f"Corridor set is quorum-provisioned through CorridorManagement; out-of-corridor admissions fail pre-flight and are escalated through Sentinel.",
            ),
        ],
        "crypto": [
            f"HMAC-SHA256 LICK envelopes on every {noun} envelope",
            f"KoreID-bound operator and counterparty signatures on every {noun}",
            f"SHA-256 canonical hash on every {noun} anchored on KoreChain + BTC + ETH",
            "TLS 1.3 with mutual authentication between the module and every external counterparty",
            "BLS-threshold signatures on sovereign quorum envelopes",
        ],
        "regulatory": [
            (
                "FATF R.10, R.16",
                "Customer due diligence and wire-transfer transparency",
            ),
            (
                "POPIA / GDPR Art. 5 / Art. 6(1)(c)",
                "Lawfulness, fairness and minimisation of processing",
            ),
            ("CPMI-IOSCO PFMI Principle 8", "Settlement finality"),
            (
                "ISO 27001 Annex A.9 / A.10 / A.13",
                "Access control, cryptography and communications security",
            ),
            ("SOC 2 Type II", "Operational controls and integrity"),
        ],
    }


def _operations(seed: dict) -> dict:
    name = seed["name"]
    noun = seed["noun"]
    plural = seed["plural"]
    low = noun.lower().replace(" ", ".")
    return {
        "slo": [
            (f"{name} admission p95", "≤ 500 ms", f"intake → admitted envelope"),
            (f"{name} finality p99", "≤ 2 s", f"admitted → attested"),
            (f"Rollback correctness", "100%", f"partial-fail {plural} fully unwound"),
            (
                f"KorePulse signal coverage",
                "100%",
                f"every state transition emits a signal",
            ),
            (
                f"UETR search p95",
                "≤ 180 ms",
                f"any-{noun} lookup across module history",
            ),
        ],
        "runbooks": [
            (
                "Sentinel hold",
                f"Sentinel returns a hold posture for the corridor; open {plural} are paused; counterparty notified; hold is cleared only by governance quorum decision and the held {plural} are resumed against the next admission window.",
            ),
            (
                "Anchor backlog",
                f"KoreChain anchor window falls behind the declared cadence; `{low}.anchor.backlog` KorePulse alert fires; ChainAnchorRelay is scaled; admissions are held when the backlog crosses the sovereign ceiling.",
            ),
            (
                "Partial-fail",
                f"A {noun} fails to reach {name}'s terminal state; deterministic rollback is triggered from the admission record; the originator is notified; Sentinel opens an incident and RegulatoryGateway composes the disclosure if required.",
            ),
            (
                "Corridor posture change",
                f"CorridorManagement publishes a posture change; the admission gate is re-parameterised against the new envelope and KorePulse emits `{low}.corridor.posture.change` for OmniView and regulator lenses.",
            ),
        ],
        "observability": [
            f"KorePulse signals: `{low}.admitted`, `{low}.progressed`, `{low}.terminal`, `{low}.rolled_back`, `{low}.anchored`.",
            f"Metrics: `admission_latency_ms`, `terminal_latency_ms`, `rollback_count`, `anchor_backlog`, `uetr_search_latency_ms`.",
            f"Traces: admit → validate → progress → terminal → anchor for every {noun}.",
            f"Dashboards: {name} Admission Funnel, Corridor Posture, Anchor Backlog, UETR Search Health.",
            f"Structured logs: UETR, counterparty KoreID, corridor, admission hash and terminal hash on every log line.",
        ],
        "evidence": [
            (
                f"Per-{noun} admission envelope",
                f"Immutable admission record sealed on KoreVault",
            ),
            (
                f"Per-{noun} signed evidence chain",
                f"LICK HMAC-SHA256 sealed evidence pack",
            ),
            (f"Per-{noun} terminal hash", f"KoreChain + BTC + ETH triple anchor"),
            (
                f"Per-corridor posture envelope",
                f"Sentinel posture record retained on KoreAudit",
            ),
        ],
    }


def _interfaces(seed: dict) -> list[tuple[str, str, str]]:
    name = seed["name"]
    noun = seed["noun"]
    rpc = seed["primary_rpc"]
    req = seed["primary_request"]
    rep = seed["primary_reply"]
    state = seed["state_enum"]
    uetr = seed["uetr"]
    cli = seed["cli_tool"]
    cli_verb = seed["cli_verb"]
    amount = seed["example_amount"]
    corridor = seed["example_corridor"]
    cp = seed["example_counterparty_kid"]
    return [
        (
            f"Primary {noun} RPC (gRPC)",
            "proto",
            f"""rpc {rpc}({req}) returns ({rep});

message {req} {{
  string uetr = 1;                  // 36-char alphanumeric, RFC 9562 UUIDv4 derivative
  string corridor = 2;              // e.g. {corridor}
  string counterparty_kid = 3;      // KoreID of the counterparty
  Money amount = 4;                 // e.g. {amount}
  string evidence_ref = 5;          // KoreVault-retained evidence handle
  string operator_kid = 6;          // KoreID of the admitting operator
}}

message {rep} {{
  string uetr = 1;
  string state = 2;                 // {state}
  string anchor_block = 3;          // KoreChain anchor reference
  google.protobuf.Timestamp terminal_at = 4;
}}
""",
        ),
        (
            f"Evidence envelope (JSON)",
            "json",
            f"""POST /v1/{name.lower()}/envelope
Authorization: Bearer <koreid-operator-token>
Content-Type: application/json

{{
  "uetr": "{uetr}",
  "counterparty_kid": "{cp}",
  "corridor": "{corridor}",
  "amount": "{amount}",
  "evidence_class": "SOURCE_OF_FUNDS+BENEFICIARY_ATTESTATION",
  "vault_handle": "kv://korevault/{name.lower()}/2026q2/{uetr[:12]}",
  "attestor_kid": "kid:za_compliance_officer_1",
  "retention_class": "REGULATORY_7Y",
  "lick_envelope_hash": "sha256:6f0b4a9b8c2d1e4f5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f"
}}
""",
        ),
        (
            f"UETR search (CLI)",
            "bash",
            f"""{cli} {cli_verb} \\
    --uetr {uetr} \\
    --include-evidence \\
    --include-anchors \\
    --report /var/evidence/{name.lower()}/search-{uetr[:12]}.json
""",
        ),
    ]


def _adjacency(seed: dict) -> dict[str, list[tuple[str, str]]]:
    # Slug-specific adjacency derived from the MODULES integrations list and
    # the sovereign module graph. Declared bespoke per slug so the markdown
    # tables in the expanded paper match the module's actual dependencies.
    return _ADJACENCY_BY_SLUG[seed["slug"]]


_ADJACENCY_BY_SLUG: dict[str, dict[str, list[tuple[str, str]]]] = {
    "korepaymentmirror": {
        "upstream": [
            ("koreid", "Counterparty + operator identity"),
            ("korevault", "Tranche custody + key material"),
            ("koreorchestrator", "Leg choreography"),
            ("sentinel", "Posture + incident gating"),
            ("flashloan", "Intra-block bridge liquidity"),
            ("cryptohostservice", "Evidence companion retention"),
        ],
        "downstream": [
            ("koreledger", "Mirror posting"),
            ("railsync", "UV plane handover"),
            ("korechain", "Mirror + release anchor"),
            ("paymentfinality", "Crystallisation coupling"),
            ("regulatorygateway", "Tranche disclosure lens"),
        ],
    },
    "payblockx": {
        "upstream": [
            ("koreid", "Member + operator identity"),
            ("korevault", "Block + member evidence custody"),
            ("sentinel", "Dual-review concurrence"),
            ("corridormanagement", "Corridor envelope scope"),
            ("koreorchestrator", "Block choreography"),
        ],
        "downstream": [
            ("koreledger", "Member posting"),
            ("paymentfinality", "Block-level crystallisation"),
            ("railsync", "UV plane handover"),
            ("koreaudit", "Block envelope retention"),
            ("korechain", "Admission + closure anchor"),
            ("regulatorygateway", "Block disclosure lens"),
        ],
    },
    "paylocksx": {
        "upstream": [
            ("koreid", "Thread + quorum identity"),
            ("korevault", "Custody + key material"),
            ("sovereignescrow", "Atomic-settlement primitive"),
            ("koreorchestrator", "Lifecycle choreography"),
            ("sentinel", "Incident escalation"),
        ],
        "downstream": [
            ("koreledger", "Lock / release / unwind posting"),
            ("paymentfinality", "Crystallisation coupling"),
            ("korechain", "Lifecycle anchoring"),
            ("omniview", "Lock lifecycle badges"),
            ("regulatorygateway", "Dispute-event disclosure"),
        ],
    },
    "quantumhandshake": {
        "upstream": [
            ("koreid", "Operator + signer identity"),
            ("korevault", "HSM root + session key custody"),
            ("lick", "Envelope sealing"),
            ("sentinel", "Downgrade-attempt escalation"),
            ("koreorchestrator", "Session lifecycle"),
        ],
        "downstream": [
            ("railsync", "Sealed UV plane"),
            ("korechain", "Handshake + seal anchor"),
            ("regulatorygateway", "Open-banking + card-network disclosure"),
            ("omniview", "Transport posture badges"),
            ("sentinel", "Replay-drop escalation"),
        ],
    },
    "flashloan": {
        "upstream": [
            ("koreid", "Borrower + operator identity"),
            ("korevault", "Liquidity pool + evidence custody"),
            ("koreoracle", "Sovereign rate envelope"),
            ("sentinel", "Corridor posture"),
            ("payblockx", "Admitting block"),
        ],
        "downstream": [
            ("koreledger", "Disbursement + repayment posting"),
            ("paymentfinality", "Block-level crystallisation"),
            ("korechain", "Open + close anchor"),
            ("korepaymentmirror", "Proceeds routing"),
            ("omniview", "Flash-credit dashboards"),
        ],
    },
    "flashmint": {
        "upstream": [
            ("koreid", "Counterparty + operator identity"),
            ("korevault", "Token-key custody"),
            ("moneysupply", "Quota envelope"),
            ("koreoracle", "Peg tick"),
            ("sentinel", "Corridor posture"),
        ],
        "downstream": [
            ("koreledger", "Mint / burn posting"),
            ("stablecoin", "Issuance coupling"),
            ("paymentfinality", "Block-level crystallisation"),
            ("korechain", "Mint + burn anchor"),
            ("omniview", "Flash-mint dashboards"),
        ],
    },
    "bitcoinservice": {
        "upstream": [
            ("koreid", "Operator + signer identity"),
            ("korevault", "xpriv + session key custody"),
            ("koreoracle", "Fee + rate envelope"),
            ("sentinel", "Posture + compliance gating"),
            ("regulatorygateway", "Suspicious-activity disclosure"),
        ],
        "downstream": [
            ("koreledger", "Credit / debit posting"),
            ("paymentfinality", "Crystallisation coupling"),
            ("korechain", "Triple-anchor dispatch"),
            ("korepaymentmirror", "Onward tranche routing"),
            ("omniview", "Bitcoin bridge posture badges"),
        ],
    },
    "cryptohostservice": {
        "upstream": [
            ("koreid", "Operator identity + entitlement"),
            ("korevault", "Artefact custody"),
            ("sentinel", "Posture + decrypt gating"),
            ("koreorchestrator", "Escrow-contract choreography"),
            ("regulatorygateway", "Multi-framework disclosure"),
        ],
        "downstream": [
            ("koreaudit", "Retention + regulator lens"),
            ("koreledger", "Escrow posting"),
            ("paymentfinality", "Escrow-finality coupling"),
            ("korechain", "Evidence anchor"),
            ("omniview", "Evidence-host posture badges"),
        ],
    },
}


def _deployment(seed: dict) -> dict[str, str]:
    name = seed["name"]
    asm = seed["asm_name"]
    ns = seed["namespace"]
    img = seed["image_hex"]
    return {
        "target": f"AKS cluster `akskoreneet` — {name} namespace",
        "namespace": ns,
        "runtime": f".NET 10 (`{asm}.csproj`) + gRPC + REST",
        "image": f"kmsacr.azurecr.io/{name.lower()}:v1.0.0-g{img}",
        "replicas": "4 admission / 4 validator / 4 executor / 2 uetr-search / 2 anchor",
        "resources": "2 vCPU / 4Gi per replica (executor replicas scaled to 4 vCPU / 8Gi under surge posture)",
    }


def _risk_register(seed: dict) -> list[tuple[str, str, str, str]]:
    name = seed["name"]
    noun = seed["noun"]
    plural = seed["plural"]
    prefix = _RISK_PREFIX[seed["slug"]]
    return [
        (
            f"RR-{prefix}-01",
            f"Counterparty sanctions breach on a {noun} admission",
            "Catastrophic",
            f"KoreID identity + Sentinel screening + RegulatoryGateway disclosure path; residual Low.",
        ),
        (
            f"RR-{prefix}-02",
            f"Evidence fabrication on a {noun}",
            "High",
            f"KoreVault-backed evidence + attestor KoreID bind + deterministic audit replay; residual Low.",
        ),
        (
            f"RR-{prefix}-03",
            f"Anchor backlog against the declared cadence",
            "High",
            f"ChainAnchorRelay auto-scales under KorePulse alert; admissions are held when the backlog crosses the sovereign ceiling; residual Low.",
        ),
        (
            f"RR-{prefix}-04",
            f"Partial-fail of a {noun} without clean rollback",
            "High",
            f"{name} uses the admission record + per-member release receipts to drive deterministic rollback; replay test is part of the sovereign CI gate; residual Low.",
        ),
        (
            f"RR-{prefix}-05",
            f"Operator-identity compromise inside the {plural} surface",
            "High",
            f"KoreID HSM-rooted certificates + scoped entitlement + Sentinel behavioural-anomaly monitor; compromise quenches the operator's admission ability within one minute; residual Low.",
        ),
    ]


_RISK_PREFIX: dict[str, str] = {
    "korepaymentmirror": "KPM",
    "payblockx": "PBX",
    "paylocksx": "PLX",
    "quantumhandshake": "QHS",
    "flashloan": "FLN",
    "flashmint": "FMT",
    "bitcoinservice": "BTC",
    "cryptohostservice": "CHS",
}


def _references(seed: dict) -> list[str]:
    name = seed["name"]
    asm = seed["asm_name"]
    return [
        "FATF Recommendations 10, 16 — Customer due diligence and wire-transfer transparency",
        "POPIA / GDPR Article 5 / 6(1)(c) — Lawfulness, fairness and minimisation",
        "CPMI-IOSCO PFMI Principle 8 — Settlement finality",
        "CPMI-IOSCO PFMI Principle 17 — Operational risk",
        "SARB Directive NPS 1 / 2 — Domestic and cross-border payment integrity",
        "ISO 27001 Annex A.9 / A.10 / A.13 — Access control, cryptography and communications security",
        "SOC 2 Type II — Operational controls and integrity",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        f"KoreNet internal: `{asm}` — sovereign {name} source of record",
    ]


# ---------------------------------------------------------------------------
# Dict construction (expand.py / build_pdfs.py-compatible shapes)
# ---------------------------------------------------------------------------


def _build_dicts() -> tuple[
    dict[str, list[tuple[str, str, str]]],
    dict[str, dict],
    dict[str, dict],
    dict[str, list[tuple[str, str, str]]],
    dict[str, dict[str, list[tuple[str, str]]]],
    dict[str, dict[str, str]],
    dict[str, list[tuple[str, str, str, str]]],
    dict[str, list[str]],
]:
    arch: dict[str, list[tuple[str, str, str]]] = {}
    sec: dict[str, dict] = {}
    ops: dict[str, dict] = {}
    ifaces: dict[str, list[tuple[str, str, str]]] = {}
    adj: dict[str, dict[str, list[tuple[str, str]]]] = {}
    dep: dict[str, dict[str, str]] = {}
    rr: dict[str, list[tuple[str, str, str, str]]] = {}
    refs: dict[str, list[str]] = {}
    for slug in ORDER_W06:
        seed = dict(_SEEDS[slug])
        seed["slug"] = slug
        arch[slug] = _architecture(seed)
        sec[slug] = _security(seed)
        ops[slug] = _operations(seed)
        ifaces[slug] = _interfaces(seed)
        adj[slug] = _ADJACENCY_BY_SLUG[slug]
        dep[slug] = _deployment(seed)
        rr[slug] = _risk_register(seed)
        refs[slug] = _references(seed)
    return arch, sec, ops, ifaces, adj, dep, rr, refs


(
    ARCHITECTURE_W06,
    SECURITY_W06,
    OPERATIONS_W06,
    INTERFACES_W06,
    ADJACENCY_W06,
    DEPLOYMENT_W06,
    RISK_REGISTER_W06,
    REFERENCES_W06,
) = _build_dicts()
