"""
Parallel-10 worker W10 — seven Tier B sovereign module white papers.

Modules covered (KN-WP-110 through KN-WP-116):
  - KoreVirtualCardManager   (source: `KoreVirtualCardManager.Module`)
  - EnterpriseOrchestration  (source: `Enterprise.Orchestration.Module`)
  - PaymentDiagnostics       (source: `PaymentDiagnostics.Module`)
  - PaymentReconciliation    (source: `PaymentReconciliation.Module`)
  - MessagingRailAdapters    (source: `MessagingRail.Adapters.Module`)
  - Rails                    (source: `Rails.Module`)
  - KoreChainOrchestration   (source: `KoreChain.Orchestration.Module`)

MODULES and DOCTRINE dicts below are hand-authored with slug-specific
pillars, flow and doctrine prose per the Parallel-10 authoring brief
(Tier B rule: MODULES + DOCTRINE bespoke; remaining sections may be
generator-driven from slug-specific seeds woven into standard
sovereign scaffolding).

The generator helpers at the bottom of the file emit the
ARCHITECTURE / SECURITY / OPERATIONS / INTERFACES / ADJACENCY /
DEPLOYMENT / RISK_REGISTER / REFERENCES dicts in the same shape as
`extras_b3.py` so `expand.py` and `build_pdfs.py` can merge them
into the single collision-safe pipeline.
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# modules.py MODULES entries  (bespoke per Tier B rule)
# ---------------------------------------------------------------------------

MODULES_W10: dict[str, dict] = {
    "korevirtualcardmanager": {
        "name": "KoreVirtualCardManager",
        "tagline": "Sovereign virtual-card lifecycle manager with KoreID-bound issuance, tokenised PAN custody and spend-envelope governance",
        "classification": "Core Platform · Card Issuance",
        "reference": "KN-WP-110",
        "pillars": [
            (
                "KoreID-Bound Issuance",
                "Every virtual card bound to a KoreID persona or service identity",
            ),
            (
                "Tokenised PAN Custody",
                "PAN never leaves the CardTokenVault; all downstream surfaces see tokens",
            ),
            (
                "Spend Envelope",
                "Per-card daily / monthly / merchant-category spend ceiling",
            ),
            (
                "Lifecycle Attestation",
                "Issue / activate / suspend / reissue / retire anchored on KoreChain",
            ),
            (
                "Network-Agnostic",
                "Visa / Mastercard / UPI / Discover acceptance from a single token mint",
            ),
            (
                "Fail-Closed Authorisation",
                "Auth denied on any envelope breach, Sentinel freeze, or token drift",
            ),
        ],
        "flow": ["Provision", "Issue", "Activate", "Authorise", "Retire"],
        "integrations": [
            "koreid",
            "korevault",
            "cardtokenvault",
            "korecardorchestrator",
            "korecardgateway",
            "cardprocessor",
            "koreledger",
            "sentinel",
            "corridormanagement",
            "paymentfinality",
        ],
        "metrics": [
            ("Issuance latency p99", "≤ 900 ms", "request to token mint"),
            ("Authorisation decision p99", "≤ 120 ms", "auth request to decision"),
            ("Envelope-breach hit-rate", "100%", "every breach caught at the edge"),
            ("Token leak incidents", "0", "PAN never crosses the vault boundary"),
        ],
    },
    "enterprise-orchestration": {
        "name": "EnterpriseOrchestration",
        "tagline": "Sovereign cross-module workflow engine with LICK-bound step execution, deterministic replay and quorum-gated promotion",
        "classification": "Core Platform · Orchestration",
        "reference": "KN-WP-111",
        "pillars": [
            (
                "Workflow as Signed Artefact",
                "Every workflow definition LICK-sealed and KoreChain-anchored",
            ),
            (
                "Step-Level Evidence",
                "Per-step input / output envelope, KoreID-bound executor attestation",
            ),
            (
                "Deterministic Replay",
                "Given the evidence tape, the workflow is byte-exact reproducible",
            ),
            (
                "Quorum-Gated Promotion",
                "Shadow → active promotion requires operator quorum",
            ),
            (
                "Cross-Module Scope",
                "Orchestrates across KoreNet, CardManagement, Rails and SA modules",
            ),
            (
                "Fail-Closed Propagation",
                "Step failure halts the workflow and escalates through Sentinel",
            ),
        ],
        "flow": ["Model", "Admit", "Schedule", "Execute", "Attest"],
        "integrations": [
            "koreledger",
            "koreorchestrator",
            "sentinel",
            "lick",
            "koreid",
            "paymentfinality",
            "corridormanagement",
            "rails",
            "messagingrail-adapters",
            "korechain-orchestration",
        ],
        "metrics": [
            ("Step dispatch p99", "≤ 80 ms", "ready-queue to executor"),
            ("Workflow success-rate", "≥ 99.95%", "non-incident workflow runs"),
            ("Replay determinism", "100%", "evidence-tape re-run matches anchor"),
            ("Shadow-mode coverage", "100%", "no production promotion without shadow"),
        ],
    },
    "paymentdiagnostics": {
        "name": "PaymentDiagnostics",
        "tagline": "Sovereign payment-flow diagnostics fabric with UETR-indexed trace reconstruction, rail-break triage and anomaly classification",
        "classification": "Core Platform · Diagnostics",
        "reference": "KN-WP-112",
        "pillars": [
            (
                "UETR-Indexed Trace",
                "Every payment observable by its immutable 36-char UETR",
            ),
            (
                "Cross-Rail Reconstruction",
                "Posting + rail + nostro + sentinel layers stitched into one view",
            ),
            ("Anomaly Classification", "Breaks typed against a sovereign taxonomy"),
            (
                "Sentinel-Bound Triage",
                "Every high-severity anomaly opens a Sentinel incident",
            ),
            (
                "Non-Mutative Inspection",
                "Diagnostics is read-only; never issues a posting",
            ),
            (
                "Sovereign Retention",
                "Trace envelopes retained under the sovereign retention class",
            ),
        ],
        "flow": ["Capture", "Stitch", "Classify", "Triage", "Disclose"],
        "integrations": [
            "koreledger",
            "korereconcile",
            "railsync",
            "sentinel",
            "koreaudit",
            "paymentfinality",
            "paymentreconciliation",
            "rails",
            "messagingrail-adapters",
            "omniview",
        ],
        "metrics": [
            ("Trace stitch p95", "≤ 2 s", "UETR lookup to full trace"),
            ("Classification agreement", "≥ 99.7%", "triage-agent vs sovereign rubric"),
            ("Incident MTTR assist", "≥ 35%", "reduction vs manual triage"),
            ("Read-only compliance", "100%", "no posting issued by diagnostics"),
        ],
    },
    "paymentreconciliation": {
        "name": "PaymentReconciliation",
        "tagline": "Sovereign multi-layer reconciliation with hash-chained obligation tapes, break workflow and UETR search surface",
        "classification": "Core Platform · Reconciliation",
        "reference": "KN-WP-113",
        "pillars": [
            (
                "Five-Layer Reconciliation",
                "Posting · rail · nostro · counterparty · statement",
            ),
            (
                "Hash-Chained Tape",
                "Per-layer obligation tape hash-chained and anchored",
            ),
            ("Break Workflow", "Every break a first-class workflow with owner and SLO"),
            ("UETR Search", "Any reconciliation state lookup by UETR"),
            (
                "Sovereign Disclosure",
                "Per-window disclosure pack for regulator and counterparty",
            ),
            ("Fail-Closed Crystallisation", "Finality blocked until layers agree"),
        ],
        "flow": ["Ingest", "Align", "Compare", "Break", "Close"],
        "integrations": [
            "koreledger",
            "railsync",
            "nostromanagement",
            "settlementclearing",
            "paymentfinality",
            "sentinel",
            "koreaudit",
            "regulatorygateway",
            "omniview",
            "korereconcile",
        ],
        "metrics": [
            ("Per-window close p99", "≤ 3 s", "layer-ready to tape-close"),
            ("Break MTTR p95", "≤ 20 min", "break open to close"),
            ("False-break rate", "≤ 0.3%", "breaks later reclassified as clean"),
            ("Hash-tape determinism", "100%", "same tape same hash"),
        ],
    },
    "messagingrail-adapters": {
        "name": "MessagingRailAdapters",
        "tagline": "Sovereign rail-adapter fleet with canonical message abstraction, signed payload envelopes and per-rail dialect enforcement",
        "classification": "Core Platform · Rail Adapters",
        "reference": "KN-WP-114",
        "pillars": [
            (
                "Canonical Message",
                "Single internal message crystallised to each rail's dialect",
            ),
            ("Adapter-per-Rail", "ACH · RTGS · FIX · FpML · CardSettlement · PASA"),
            (
                "Dialect Enforcement",
                "Payload schema-validated against the rail's published dialect",
            ),
            (
                "Signed Envelope",
                "Every outbound payload LICK-sealed and KoreChain-anchored",
            ),
            ("Idempotent Dispatch", "UETR-keyed dispatch; retries are safe"),
            (
                "Sovereign Admission",
                "No adapter live without quorum-signed provisioning envelope",
            ),
        ],
        "flow": ["Normalise", "Adapt", "Dispatch", "Confirm", "Reconcile"],
        "integrations": [
            "rails",
            "koreledger",
            "railsync",
            "nostromanagement",
            "paymentfinality",
            "paymentreconciliation",
            "sentinel",
            "corridormanagement",
            "koreiso20022",
            "koreorchestrator",
        ],
        "metrics": [
            ("Adapter dispatch p99", "≤ 200 ms", "canonical to wire"),
            ("Schema-validation hit-rate", "100%", "no payload leaves unvalidated"),
            ("Idempotent retry safety", "100%", "same UETR same final effect"),
            ("Unprovisioned adapter live", "0", "quorum-signed admission only"),
        ],
    },
    "rails": {
        "name": "Rails",
        "tagline": "Sovereign rail registry and dispatch engine with corridor-bound routing, posture surfaces and atomic fan-out",
        "classification": "Core Platform · Rail Dispatch",
        "reference": "KN-WP-115",
        "pillars": [
            (
                "Sovereign Rail Registry",
                "Authoritative catalogue of admitted rails and corridors",
            ),
            (
                "Corridor-Bound Routing",
                "Every dispatch bound to a quorum-signed corridor scope",
            ),
            (
                "Posture Broadcast",
                "Per-rail posture — OPEN / DEGRADED / FROZEN / QUARANTINED — live",
            ),
            ("Atomic Fan-Out", "Multi-leg dispatch settles as one or none"),
            ("UETR Propagation", "Outbound UETR carried end-to-end across every rail"),
            (
                "Sovereign Admission",
                "No rail admitted without quorum-signed provisioning envelope",
            ),
        ],
        "flow": ["Register", "Route", "Dispatch", "Confirm", "Attest"],
        "integrations": [
            "messagingrail-adapters",
            "koreledger",
            "railsync",
            "paymentfinality",
            "paymentreconciliation",
            "sentinel",
            "corridormanagement",
            "koreorchestrator",
            "nostromanagement",
            "enterprise-orchestration",
        ],
        "metrics": [
            ("Route decision p99", "≤ 40 ms", "admit to adapter-selected"),
            ("Posture freshness", "≤ 5 s", "rail-signal to posture surface"),
            ("Atomic fan-out integrity", "100%", "all legs or none"),
            ("Un-admitted rail live", "0", "quorum admission only"),
        ],
    },
    "korechain-orchestration": {
        "name": "KoreChainOrchestration",
        "tagline": "Sovereign cross-chain anchoring orchestrator with triple-chain dispatch (KoreChain + Bitcoin + Ethereum), batched quorum-sealing and verifiable inclusion proofs",
        "classification": "Core Platform · Chain Orchestration",
        "reference": "KN-WP-116",
        "pillars": [
            (
                "Triple-Chain Anchoring",
                "Every envelope anchored on KoreChain + Bitcoin + Ethereum",
            ),
            (
                "Batch Merkle Roots",
                "Sovereign Merkle root per anchor batch, signed by validator quorum",
            ),
            (
                "Inclusion Proofs",
                "Verifiable inclusion proof per envelope on every chain",
            ),
            (
                "Deterministic Re-Anchor",
                "Lost anchors re-submitted with stable Merkle root",
            ),
            ("BLS Validator Quorum", "BLS-threshold signature over every batch"),
            (
                "Fail-Closed on Drift",
                "Anchor missed on any chain halts the batch pipeline",
            ),
        ],
        "flow": ["Queue", "Batch", "Seal", "Anchor", "Verify"],
        "integrations": [
            "korechain",
            "koreledger",
            "koreaudit",
            "sentinel",
            "lick",
            "paymentfinality",
            "sovereignescrow",
            "settlementclearing",
            "koreoracle",
            "enterprise-orchestration",
        ],
        "metrics": [
            ("Batch seal p99", "≤ 800 ms", "queue-close to quorum-sealed"),
            ("Triple-chain anchor p99", "≤ 20 min", "seal to last-chain inclusion"),
            ("Anchor completeness", "100%", "every envelope anchored all three chains"),
            (
                "Inclusion-proof integrity",
                "100%",
                "every proof verifies against public chain",
            ),
        ],
    },
}


ORDER_W10: list[str] = [
    "korevirtualcardmanager",
    "enterprise-orchestration",
    "paymentdiagnostics",
    "paymentreconciliation",
    "messagingrail-adapters",
    "rails",
    "korechain-orchestration",
]


# ---------------------------------------------------------------------------
# content/doctrine.py DOCTRINE entries  (bespoke per Tier B rule)
# ---------------------------------------------------------------------------

DOCTRINE_W10: dict[str, str] = {
    "korevirtualcardmanager": """\
KoreVirtualCardManager is the sovereign issuer of virtual-card
instruments inside the Kore Nation. Every card it mints is bound
to a KoreID persona or service identity at the moment of issuance
— there is no such thing as an un-bound virtual card in the
platform — and every PAN it custodians is held inside the
CardTokenVault, with all downstream surfaces (CardProcessor,
CardSettlementAdapter, merchant acquirers) trafficking in tokens
rather than raw PANs. The boundary between PAN and token is a
cryptographic boundary, not a policy boundary, and crossing it in
the wrong direction is a fail-closed event.

Every card carries a sovereign spend envelope — per-transaction,
per-day, per-month, per-merchant-category — that is evaluated at
authorisation time by the module and enforced before any card
network is contacted. The envelope is itself a LICK-sealed object
anchored on KoreChain, and a breach does not produce a decline on
the edge alone; it produces a KorePulse `card.envelope.breach`
signal, a Sentinel incident against the corridor, and an evidence
envelope written to the sovereign retention class.

KoreVirtualCardManager is paired with KoreID (persona binding),
CardTokenVault (PAN custody), KoreCardOrchestrator (network
routing), KoreCardGateway (acquirer interface), CardProcessor
(authorisation clearing) and Sentinel (escalation). It operates
under the Kore Society Sovereign DAO Cooperative's card-issuance
mandate, with the Sovereign Operator accountable for envelope
integrity, persona-binding discipline and token-boundary
enforcement.
""",
    "enterprise-orchestration": """\
EnterpriseOrchestration is the sovereign workflow engine of the
Kore Nation estate. It is the single module authorised to compose
multi-step, cross-module workflows that span KoreNet, Rails,
MessagingRailAdapters, KoreCard, the Sovereign Activation (SA)
modules and the KoreChain orchestration fabric. A workflow, in
this module, is not a script — it is a signed, versioned,
anchored artefact whose every step carries its own evidence
envelope, and whose execution tape is sufficient to reproduce the
workflow byte-exact on a cold replica.

Every workflow step is LICK-sealed at dispatch, KoreID-attested
at execution, and KoreChain-anchored at completion. A step that
returns a non-success terminal does not silently continue the
workflow — the engine halts forward motion, emits a KorePulse
signal, and escalates through Sentinel, with compensation
semantics declared in the workflow model rather than inferred at
run-time. Promotion from shadow to active requires sovereign
operator quorum, and shadow-mode observation is a pre-condition
of every new workflow, not an option.

EnterpriseOrchestration is paired with KoreLedger (posting
substrate), KoreOrchestrator (primary orchestration fabric),
Rails + MessagingRailAdapters (rail surface), Sentinel
(escalation), LICK (step sealing), KoreID (executor attestation),
CorridorManagement (corridor scope) and KoreChainOrchestration
(anchor orchestration). It operates under the Kore Society
Sovereign DAO Cooperative's workflow-governance mandate.
""",
    "paymentdiagnostics": """\
PaymentDiagnostics is the sovereign diagnostics fabric of the
Kore Nation's payment estate. It is the read-only surface
through which an operator, an auditor, a regulator or an agent
in the QU.E.S.T. command console reconstructs the lifecycle of
any payment from its UETR alone: the posting on KoreLedger, the
rail submission on Rails, the adapter hand-off on
MessagingRailAdapters, the nostro movement on NostroManagement,
the reconciliation layers on PaymentReconciliation, and the
finality crystallisation on PaymentFinality are all stitched
into a single deterministic trace.

Diagnostics in this module is explicitly non-mutative. The
module does not issue postings, does not alter rail submissions,
does not change reconciliation state — any such attempt is
refused at the edge by policy, and attempts are themselves
recorded as sovereign-severity events. The module also
classifies anomalies against a published sovereign taxonomy so
that an operator's triage decision is comparable across
corridors and across time; unclassifiable anomalies are routed
to Sentinel for sovereign-quorum review rather than silently
dropped into an `OTHER` bucket.

PaymentDiagnostics is paired with KoreLedger, RailSync,
PaymentReconciliation, PaymentFinality, Sentinel, KoreAudit,
OmniView and the MessagingRailAdapters fleet. It operates under
the Kore Society Sovereign DAO Cooperative's diagnostics
mandate, with the Sovereign Operator accountable for read-only
discipline, classification fidelity and evidence retention.
""",
    "paymentreconciliation": """\
PaymentReconciliation is the sovereign reconciliation engine of
the Kore Nation. It maintains five authoritative layers for
every payment — the posting layer on KoreLedger, the rail layer
on RailSync, the nostro layer on NostroManagement, the
counterparty layer held by the corresponding bank or clearing
house, and the statement layer delivered by the upstream
central-bank or rail operator. The module's job is to prove, per
window, that the five layers agree, and to open a first-class
break workflow the moment they do not.

The per-layer obligation tape is hash-chained at ingest; the
per-window close crystallises a Merkle root over all five
layers; both the tape and the root are LICK-sealed and anchored
on KoreChain. PaymentFinality consumes the crystallised root and
will not crystallise a payment whose five-layer agreement is not
reached; a break therefore does not merely produce an
operational alert but directly blocks finality until the break
is closed. UETR is the canonical search key across every layer,
every tape, every break and every disclosure pack.

PaymentReconciliation is paired with KoreLedger, RailSync,
NostroManagement, SettlementClearing, PaymentFinality, Sentinel,
KoreAudit, RegulatoryGateway, OmniView and KoreReconcile. It
operates under the Kore Society Sovereign DAO Cooperative's
reconciliation mandate.
""",
    "messagingrail-adapters": """\
MessagingRailAdapters is the sovereign rail-adapter fleet of the
Kore Nation. It presents a single canonical internal message
shape to the rest of the platform and crystallises that message
into the dialect of each admitted rail — the NACHA file for ACH,
the ISO 20022 pacs.008 / pacs.009 for RTGS, the FIX 4.4 / 5.0 SP2
session for capital-markets trades, the FpML envelope for
derivative confirmations, the ISO 8583 message for
card-settlement, the PASA file for the South African ACH /
wholesale corridor. There is one canonical message upstream and
one rail-specific payload downstream; no drift is allowed between
the two.

Every outbound payload is schema-validated against the admitted
rail's published dialect, LICK-sealed, bound to the payment's
UETR and anchored on KoreChain as part of the submission
envelope. Dispatch is idempotent on UETR: retries produce the
same final effect, and a retry whose UETR has already
crystallised on the rail is treated as a confirmation lookup
rather than a double submission. No adapter goes live without a
quorum-signed provisioning envelope that names its dialect,
schedule, mutual-TLS certificate fingerprints and sovereign
escalation path.

MessagingRailAdapters is paired with Rails (dispatch
orchestrator), KoreLedger (posting substrate), RailSync (UV
plane), NostroManagement (account binding), PaymentFinality
(finality coupling), PaymentReconciliation (layer feed), Sentinel
(escalation), CorridorManagement (corridor scope) and
KoreISO20022 (ISO library). It operates under the Kore Society
Sovereign DAO Cooperative's rail-adapter mandate.
""",
    "rails": """\
Rails is the sovereign rail registry and dispatch engine of the
Kore Nation. It holds the authoritative catalogue of admitted
rails and corridors — every ACH, RTGS, card, capital-markets,
derivative-settlement, ISO 20022 and PASA corridor in active use
on the platform — and routes every outbound obligation to the
correct adapter inside MessagingRailAdapters, bound to a
quorum-signed corridor scope, with per-rail posture surfaced
live to OmniView and KorePulse.

Rails does not itself speak any single rail's dialect — that is
the adapters' responsibility — but it owns routing, admission,
posture, corridor binding, UETR propagation and atomic fan-out
for multi-leg dispatches. A dispatch across two rails (for
example a fiat leg on PASA and a settlement-token leg on the
internal stablecoin corridor) either settles as one or unwinds
as one, with the atomic coupling provided by the AtomicSettlement
primitive and the evidence anchored on KoreChain under a single
envelope. An un-admitted rail never reaches the adapter fleet;
the registry refuses the dispatch at the edge.

Rails is paired with MessagingRailAdapters (dialect fleet),
KoreLedger (posting), RailSync (UV plane), PaymentFinality and
PaymentReconciliation (downstream reconciliation), Sentinel
(escalation), CorridorManagement (scope), KoreOrchestrator
(primary orchestrator), NostroManagement (account binding) and
EnterpriseOrchestration (workflow engine). It operates under the
Kore Society Sovereign DAO Cooperative's rail-governance mandate.
""",
    "korechain-orchestration": """\
KoreChainOrchestration is the sovereign anchoring orchestrator of
the Kore Nation. It takes the continuous stream of evidence
envelopes emitted by every module across the platform — LICK
seals, KoreID attestations, UETR-keyed receipts, policy
bindings, finality crystallisations, corridor scopes, reconcile
tapes — and anchors every one of them on the sovereign triple:
KoreChain (internal sovereign L1), Bitcoin (public anchor) and
Ethereum (public anchor). An envelope is not considered
sovereign-evidenced until it appears on all three chains with a
valid inclusion proof.

Envelopes are batched into Merkle trees on a bounded cadence;
the Merkle root is signed by the validator quorum using a BLS
threshold signature; the root plus each envelope's inclusion
proof are then dispatched to each of the three chains. Lost or
reorg'd anchors are re-submitted with a stable Merkle root so
the inclusion proof does not change. A batch whose anchor fails
on any of the three chains halts the orchestration pipeline at
the last-known-good batch and escalates through Sentinel rather
than silently dropping the envelope off the triple.

KoreChainOrchestration is paired with KoreChain (sovereign L1
node operators), KoreLedger (evidence source), KoreAudit
(retention), Sentinel (escalation), LICK (envelope sealing),
PaymentFinality, SovereignEscrow, SettlementClearing,
KoreOracle and EnterpriseOrchestration. It operates under the
Kore Society Sovereign DAO Cooperative's anchoring-governance
mandate.
""",
}


# ---------------------------------------------------------------------------
# Per-slug seeds for the generator-driven sections.
# Each seed names module-specific components, verbs, regulatory anchors and
# dialect-specific details that the generator weaves into standard sovereign
# scaffolding.  MODULES + DOCTRINE above remain hand-authored (Tier B rule).
# ---------------------------------------------------------------------------

_SEEDS_W10: dict[str, dict] = {
    "korevirtualcardmanager": {
        "hex": "c7e93e1873f9",
        "components": [
            (
                "CardProvisioner",
                "Persona-bound provisioning entrypoint",
                "Admits an issuance request, binds the card-to-be to a KoreID persona or service identity, checks the issuance quota for the corridor and writes a provisioning envelope on KoreChain before a token is minted.",
            ),
            (
                "TokenMinter",
                "Token-vault interface",
                "Mints a card token inside the CardTokenVault, never seeing the underlying PAN in memory outside the vault, and returns the token handle plus a hash commitment that downstream surfaces can reference.",
            ),
            (
                "EnvelopeAuthoriser",
                "Authorisation-time gate",
                "Evaluates the card's sovereign spend envelope at every authorisation request — per-transaction, per-day, per-month, per-merchant-category — and refuses the authorisation before a card network is contacted if any bound is breached.",
            ),
            (
                "NetworkRouter",
                "Card-network dispatcher",
                "Routes the authorisation to Visa, Mastercard, UPI or Discover via KoreCardOrchestrator, applies the per-network token translation and carries the UETR forward to the acquirer.",
            ),
            (
                "LifecycleConductor",
                "State-machine driver",
                "Drives the card's lifecycle state machine — `PROVISIONED`, `ACTIVE`, `SUSPENDED`, `REISSUED`, `RETIRED` — with every transition signed, anchored and KoreID-attested by the operator making the change.",
            ),
            (
                "FreezeHandler",
                "Sentinel-freeze ingress",
                "Accepts a Sentinel-originated freeze, transitions the card to `SUSPENDED` within the declared freeze SLO, and refuses all subsequent authorisations until the freeze is lifted by quorum.",
            ),
            (
                "SpendLedger",
                "Per-card evidence ledger",
                "Maintains a per-card ledger of authorised, cleared and reversed amounts, hash-chained and anchored, so an envelope check at authorisation time is deterministic and replayable.",
            ),
            (
                "CustomerDisclosure",
                "KoreID-scoped statement surface",
                "Publishes a KoreID-scoped statement surface (monthly, on-demand) with token identifiers only, preserving the PAN-vault boundary end-to-end.",
            ),
            (
                "NetworkReconciler",
                "Network-statement matcher",
                "Matches inbound network statements to the SpendLedger, opens a break for any divergence, and flags corridor-level pattern drift to Sentinel.",
            ),
            (
                "SovereignAuditor",
                "Replayable lifecycle inspector",
                "Exposes a non-mutative inspection surface that reconstructs any card's lifecycle from the envelope chain; output is itself hashable and anchorable for regulator review.",
            ),
        ],
        "threats": [
            (
                "Tampering",
                "Altered spend envelope",
                "Envelopes are LICK-sealed and anchored on KoreChain; any diff between the live envelope and the anchored hash is a fail-closed event for every subsequent authorisation.",
            ),
            (
                "Information Disclosure",
                "PAN leakage via logs or traces",
                "PAN never crosses the CardTokenVault boundary; all surfaces receive tokens only; log / trace redaction is applied at the sink and attested.",
            ),
            (
                "Spoofing",
                "Forged issuance-request originator",
                "Issuance is bound to a KoreID persona or service identity with a live attestation; unsigned or unattested requests are refused before any provisioning occurs.",
            ),
            (
                "Elevation of Privilege",
                "Unauthorised envelope raise",
                "Envelope raises consume a quorum-signed governance envelope; a one-operator raise is structurally impossible.",
            ),
            (
                "Repudiation",
                "Cardholder denies an authorisation",
                "Per-authorisation evidence envelope carries the KoreID-bound authentication assertion (or service-identity attestation), anchored on KoreChain and retained under the sovereign retention class.",
            ),
            (
                "Denial of Service",
                "Flood of authorisation requests",
                "NetworkRouter rate-limits per card and per corridor; excess shifts onto durable stream storage; EnvelopeAuthoriser back-pressure refuses beyond posture limits.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK seals on issuance, activation, suspension, reissuance and retirement envelopes",
            "AES-256-GCM wrapping of PAN inside the CardTokenVault (HSM-bound KEK)",
            "SHA-256 canonical hash on per-card SpendLedger records anchored on KoreChain",
            "TLS 1.3 mutual authentication on every card-network egress path",
            "BLS threshold signatures on envelope raises and issuance-quota updates",
        ],
        "regulatory": [
            ("PCI DSS v4.0", "Payment-card industry data security"),
            ("EMVCo Payment Tokenisation", "Token provisioning and lifecycle"),
            ("POPIA / GDPR Article 5", "Lawfulness and minimisation of processing"),
            ("SARB Directive NPS 1 / 2", "Domestic and cross-border payment integrity"),
            ("CPMI-IOSCO PFMI Principle 17", "Operational risk"),
            ("SOC 2 Type II", "Operational controls on card issuance and custody"),
            ("ISO 27001 Annex A.10 / A.13", "Cryptography and communications security"),
        ],
        "slo": [
            ("Issuance latency p99", "≤ 900 ms", "request to token mint"),
            ("Authorisation decision p99", "≤ 120 ms", "auth request to decision"),
            ("Envelope-breach hit-rate", "100%", "every breach caught at the edge"),
            (
                "Network reconciliation break MTTR p95",
                "≤ 30 min",
                "break open to close",
            ),
            ("Freeze SLO", "≤ 3 s", "Sentinel freeze to card SUSPENDED"),
        ],
        "runbooks": [
            (
                "Envelope near breach",
                "Per-card envelope utilisation crosses the warning threshold; KorePulse signal published; cardholder notified via the disclosure surface; no authorisation impact until breach.",
            ),
            (
                "Token-vault degraded",
                "CardTokenVault latency / availability degraded; TokenMinter enters queued-issuance mode; Sentinel alert opens; existing authorisations unaffected.",
            ),
            (
                "Network reconciliation break",
                "NetworkReconciler surfaces a statement-vs-ledger diff; break workflow opens with the card-network liaison as owner; hold on reissuance for the card until closed.",
            ),
            (
                "Sentinel-originated freeze",
                "Sentinel publishes a freeze signal for the card; FreezeHandler transitions the card to SUSPENDED; cardholder notified; un-freeze requires quorum approval.",
            ),
            (
                "Network-routing degradation",
                "NetworkRouter observes elevated decline rates for a specific network; KoreCardOrchestrator re-routes admissible authorisations to the alternate network; liaison engaged.",
            ),
        ],
        "observability_extras": [
            "KorePulse signals: `card.provisioned`, `card.issued`, `card.activated`, `card.authorised`, `card.declined`, `card.envelope.breach`, `card.frozen`, `card.retired`.",
            "Metrics: `issuance_latency_ms`, `auth_decision_ms`, `envelope_utilisation_pct`, `freeze_to_suspend_ms`, `network_break_count`, `token_boundary_violations` (must be 0).",
            "Traces: provision → mint → activate → authorise → settle → reconcile → retire.",
            "Dashboards: Virtual-Card Lifecycle, Envelope Utilisation, Network Decline Posture, Token-Boundary Integrity.",
            "Per-card token handle (never PAN) + KoreID subject + corridor in structured logs.",
        ],
        "evidence": [
            ("Per-card provisioning envelope", "KoreID-bound issuance anchor"),
            ("Per-authorisation evidence envelope", "Decision + envelope snapshot"),
            ("Per-window network reconciliation pack", "Ledger-vs-statement match"),
            ("Per-transition lifecycle anchor", "State-machine KoreChain anchor"),
        ],
        "runtime": ".NET 10 (`KoreVirtualCardManager.Module.csproj`) + gRPC",
        "replicas": "6 provisioner / 8 authoriser / 4 lifecycle / 4 reconciler / 2 auditor",
        "resources": "2 vCPU / 4Gi per replica; HSM-bound pods for TokenMinter",
        "risks": [
            (
                "RR-KVC-01",
                "PAN boundary violation via misconfigured surface",
                "Catastrophic",
                "Schema-enforced token-only contract + gateway redaction + boundary-integrity metric must be 0; residual Low.",
            ),
            (
                "RR-KVC-02",
                "Envelope raise by a single operator",
                "High",
                "Quorum-signed governance envelope on every raise; single-operator path structurally absent; residual Low.",
            ),
            (
                "RR-KVC-03",
                "Network-side dispute without matching evidence",
                "High",
                "Per-authorisation evidence envelope + KoreID attestation + KoreChain anchor; residual Low.",
            ),
            (
                "RR-KVC-04",
                "Delayed Sentinel-originated freeze propagation",
                "Medium",
                "Freeze SLO monitored; propagation path redundant; residual Low.",
            ),
            (
                "RR-KVC-05",
                "Issuance-quota misconfiguration for a new corridor",
                "Medium",
                "CorridorManagement quorum-signed quota + admission gate; residual Low.",
            ),
        ],
        "references": [
            "PCI DSS v4.0 — Payment-card industry data security standard",
            "EMVCo Payment Tokenisation Specification",
            "POPIA / GDPR Article 5 — Principles relating to processing of personal data",
            "SARB Directive NPS 1 / 2 — Domestic and cross-border payment integrity",
            "CPMI-IOSCO PFMI Principle 17 — Operational risk",
            "SOC 2 Type II — Card issuance and custody controls",
            "ISO 27001 Annex A.10 / A.13 — Cryptography and communications security",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 140-3 Level 3 — HSM requirements for CardTokenVault",
            "KoreNet internal: `KoreVirtualCardManager.Module/Services/VirtualCardService.cs`",
            "KoreNet internal: `CardTokenVault.Module` — PAN custody boundary",
        ],
    },
    "enterprise-orchestration": {
        "hex": "bdac549698d4",
        "components": [
            (
                "WorkflowRegistry",
                "Authoritative workflow catalogue",
                "Stores every admitted workflow definition as a LICK-sealed, versioned artefact with a KoreChain anchor on admission and on every revision; an unregistered workflow never reaches the scheduler.",
            ),
            (
                "ShadowPromoter",
                "Shadow-to-active promotion gate",
                "Enforces shadow-mode observation on every new workflow or revision before live promotion, records the shadow tape on KoreChain and refuses promotion until operator quorum signs the promotion envelope.",
            ),
            (
                "StepScheduler",
                "Ready-queue dispatcher",
                "Picks ready steps off the per-workflow ready queue, binds each step to an executor, fires a KorePulse `workflow.step.dispatched` and starts the step-timeout clock under the workflow's declared SLO.",
            ),
            (
                "StepExecutor",
                "KoreID-attested runtime",
                "Runs the step under a service-identity KoreID attestation, captures structured input / output, signs the step envelope with LICK and emits the result to the next-step gate.",
            ),
            (
                "CompensationEngine",
                "Declarative rollback runtime",
                "On a non-success terminal, runs the compensation chain declared in the workflow model, each compensation step itself a first-class signed step with evidence; never invents compensation logic at run-time.",
            ),
            (
                "ReplayReconstructor",
                "Deterministic replay surface",
                "Given the workflow's evidence tape, reconstructs the state machine byte-exact on a cold replica; the reconstruction hash must match the anchored tape hash or the replay is declared unsound.",
            ),
            (
                "WorkflowAuditor",
                "Non-mutative inspection surface",
                "Exposes a read-only inspection API that walks the tape, returns per-step envelopes, and emits a regulator-ready disclosure pack for any completed or live workflow.",
            ),
            (
                "PolicyBinder",
                "Corridor + persona entitlement",
                "Evaluates the policy binding held by the workflow's initiator and the per-step executor against the corridor scope; steps that fail the binding check are refused at admission, not at execution.",
            ),
            (
                "PostureBroadcaster",
                "Engine health publisher",
                "Publishes per-workflow-class posture — backlog, error-rate, shadow coverage, promotion queue — to OmniView and KorePulse continuously.",
            ),
            (
                "ChainAnchorRelay",
                "Workflow-anchor dispatcher",
                "Anchors every workflow admission, step completion, compensation and terminal state on KoreChain within the declared anchor window, with BLS-threshold quorum on the anchor batch.",
            ),
        ],
        "threats": [
            (
                "Tampering",
                "Workflow-model tamper",
                "Models are LICK-sealed on admission and on revision; any diff between the live model and the anchored hash halts admission and opens a Sentinel incident.",
            ),
            (
                "Elevation of Privilege",
                "Un-quorum'd promotion to active",
                "ShadowPromoter refuses promotion without a quorum-signed envelope; the refusal itself is anchored and audit-visible.",
            ),
            (
                "Spoofing",
                "Forged step-executor identity",
                "Steps run under a KoreID-attested service identity with a live attestation; un-attested executors are refused by PolicyBinder at admission time.",
            ),
            (
                "Information Disclosure",
                "Leakage of step input / output across corridors",
                "Per-step evidence envelopes are corridor-scoped and encrypted at rest; cross-corridor read requires a quorum-signed lens.",
            ),
            (
                "Repudiation",
                "Executor denies running a step",
                "Step envelopes carry the executor KoreID attestation + LICK seal + KoreChain anchor; denial requires forging all three.",
            ),
            (
                "Denial of Service",
                "Flood of low-value workflow submissions",
                "Admission rate-limit per-corridor and per-initiator; excess queued on durable storage; PostureBroadcaster flags backlog.",
            ),
        ],
        "crypto": [
            "LICK HMAC-SHA256 seals on workflow-model admission, revisions, step envelopes and promotion envelopes",
            "BLS threshold signatures on anchor batches and shadow-to-active promotion envelopes",
            "SHA-256 canonical hash on the per-workflow evidence tape, anchored on KoreChain",
            "TLS 1.3 mutual authentication on every step-executor ingress and egress path",
            "X.509 service-identity certificates bound to KoreID attestations for executors",
        ],
        "regulatory": [
            (
                "ISO 27001 Annex A.12 / A.14",
                "Operations security and secure development",
            ),
            ("SOC 2 Type II", "Change-management and operational controls"),
            ("CPMI-IOSCO PFMI Principle 17", "Operational risk"),
            (
                "POPIA / GDPR Article 5",
                "Minimisation of personal data in workflow payloads",
            ),
            (
                "NIST SP 800-53 CM / CA families",
                "Configuration and assessment controls",
            ),
            ("EU DORA", "Digital operational resilience"),
        ],
        "slo": [
            ("Step dispatch p99", "≤ 80 ms", "ready-queue to executor"),
            ("Workflow success-rate", "≥ 99.95%", "non-incident workflow runs"),
            ("Replay determinism", "100%", "evidence tape re-run matches anchor"),
            (
                "Shadow-coverage ratio",
                "100%",
                "shadow observation on every new workflow",
            ),
            (
                "Compensation completion p95",
                "≤ 10 s",
                "terminal-fail to compensation-final",
            ),
        ],
        "runbooks": [
            (
                "Workflow admission spike",
                "Admission queue above warn threshold; admission rate-limited per corridor; backlog drained; KorePulse signal emitted; operator paged on sustained breach.",
            ),
            (
                "Step executor degraded",
                "Per-class executor latency breaches SLO; StepScheduler re-binds to healthy pool; Sentinel alert opens; workflow paused if healthy pool saturates.",
            ),
            (
                "Compensation chain failure",
                "A compensation step terminates non-success; workflow enters `COMPENSATION_HELD`; sovereign incident opens; manual compensation authorised only under quorum envelope.",
            ),
            (
                "Replay determinism drift",
                "ReplayReconstructor's hash diverges from the anchored tape hash; replay declared unsound; sovereign incident opens; workflow class frozen pending root-cause.",
            ),
            (
                "Promotion request without shadow coverage",
                "ShadowPromoter refuses promotion; refusal anchored; initiator guided to the shadow-coverage dashboard; promotion blocked until coverage met.",
            ),
        ],
        "observability_extras": [
            "KorePulse signals: `workflow.admitted`, `workflow.shadow.started`, `workflow.promoted`, `workflow.step.dispatched`, `workflow.step.completed`, `workflow.compensation.run`, `workflow.terminal`, `workflow.replay.diverged`.",
            "Metrics: `step_dispatch_ms`, `workflow_success_rate_pct`, `shadow_coverage_pct`, `compensation_completion_ms`, `replay_determinism_pct`.",
            "Traces: admit → shadow → promote → schedule → execute → (compensate?) → terminal → anchor.",
            "Dashboards: Workflow Admission, Shadow Coverage, Step Latency, Compensation Health, Replay Integrity.",
            "Per-workflow UETR (workflow-UETR) + corridor + initiator KoreID in structured logs.",
        ],
        "evidence": [
            ("Per-workflow admission envelope", "Model + version + signer anchor"),
            ("Per-step evidence envelope", "Input / output / executor attestation"),
            ("Per-workflow evidence tape", "Hash-chained step sequence"),
            ("Per-promotion envelope", "Shadow-coverage + operator quorum seal"),
        ],
        "runtime": ".NET 10 (`Enterprise.Orchestration.Module.csproj`) + gRPC",
        "replicas": "6 scheduler / 12 executor / 4 compensation / 4 auditor / 2 posture",
        "resources": "4 vCPU / 8Gi per scheduler/executor replica; NVMe-backed PV for evidence tape",
        "risks": [
            (
                "RR-EOR-01",
                "Un-shadowed workflow promoted to active",
                "Catastrophic",
                "ShadowPromoter hard-refuses; promotion envelope requires shadow-tape reference; structurally absent path; residual Low.",
            ),
            (
                "RR-EOR-02",
                "Step-executor identity compromise",
                "High",
                "Live KoreID attestation + X.509 rotation + Sentinel posture; residual Low.",
            ),
            (
                "RR-EOR-03",
                "Compensation logic invented at run-time",
                "High",
                "Declarative-only compensation; absence of compensation model refuses admission; residual Low.",
            ),
            (
                "RR-EOR-04",
                "Replay determinism drift on schema evolution",
                "Medium",
                "Versioned models + replay-harness pre-promotion + ratification window; residual Low.",
            ),
            (
                "RR-EOR-05",
                "Cross-corridor data leak via shared evidence store",
                "Medium",
                "Corridor-scoped keys + lens-scoped read + quorum-signed cross-corridor access; residual Low.",
            ),
        ],
        "references": [
            "ISO 27001 Annex A.12 / A.14 — Operations security and secure development",
            "SOC 2 Type II — Change-management and operational controls",
            "CPMI-IOSCO PFMI Principle 17 — Operational risk",
            "EU DORA — Digital Operational Resilience Act",
            "NIST SP 800-53 CM / CA control families",
            "POPIA / GDPR Article 5 — Minimisation and purpose limitation",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 180-4 — SHA-256",
            "KoreNet internal: `Enterprise.Orchestration.Module/Services/*`",
            "KoreNet internal: `KoreOrchestrator.Module` — primary orchestration fabric",
        ],
    },
    "paymentdiagnostics": {
        "hex": "8472c545b803",
        "components": [
            (
                "UetrResolver",
                "UETR ingress point",
                "Resolves any presented UETR against the platform's authoritative UETR index and returns the set of evidence sources that must be consulted to stitch the trace; unknown UETRs are refused with a typed `UNKNOWN_UETR` response rather than a silent empty trace.",
            ),
            (
                "PostingInspector",
                "KoreLedger read-only probe",
                "Reads the posting record for the UETR from KoreLedger, validates the posting hash against the anchored hash, and emits a structured posting-layer fragment for the stitcher.",
            ),
            (
                "RailInspector",
                "RailSync read-only probe",
                "Reads the rail-layer observations for the UETR from RailSync, including adapter dispatch time, confirmation receipt and posture at the window, and emits a structured rail-layer fragment.",
            ),
            (
                "NostroInspector",
                "Nostro / correspondent probe",
                "Reads the corresponding nostro movement from NostroManagement, matches the rail confirmation to the statement, and emits a structured nostro-layer fragment.",
            ),
            (
                "TraceStitcher",
                "Multi-layer fragment merger",
                "Merges posting, rail, nostro, reconciliation and finality fragments into a single UETR-keyed trace with monotonic ordering, deterministic hashing and explicit gap markers for any missing fragment.",
            ),
            (
                "AnomalyClassifier",
                "Taxonomy-driven classifier",
                "Evaluates the stitched trace against the sovereign anomaly taxonomy, returning a classification code plus a confidence score; unclassifiable traces are routed to Sentinel rather than assigned a catch-all code.",
            ),
            (
                "TriageBinder",
                "Sentinel incident binder",
                "Opens a Sentinel incident for any high-severity classification, binds the incident to the UETR and the classification receipt, and tracks the incident through to close.",
            ),
            (
                "DisclosureComposer",
                "Regulator / auditor pack composer",
                "Composes a regulator-ready disclosure pack containing the stitched trace, the classification receipt, the anchors and the redaction profile appropriate to the consumer.",
            ),
            (
                "ReadOnlyGuard",
                "Mutation-refusal barrier",
                "Refuses every mutation attempt at the module boundary and records the attempt as a sovereign-severity event; the module has no posting authority by construction.",
            ),
            (
                "ChainAnchorRelay",
                "Classification-anchor dispatcher",
                "Anchors every classification receipt and disclosure pack hash on KoreChain within the declared anchor window, with BLS-threshold quorum on the anchor batch.",
            ),
        ],
        "threats": [
            (
                "Tampering",
                "Altered trace fragment in transit",
                "Fragments carry per-source LICK seals and source-hash commitments; stitched trace hash fails to anchor if any fragment hash drifts.",
            ),
            (
                "Information Disclosure",
                "Regulator pack leaks PII across jurisdictions",
                "DisclosureComposer applies a jurisdiction-scoped redaction profile; lens-scoped read enforced at the edge.",
            ),
            (
                "Spoofing",
                "Forged disclosure consumer",
                "Disclosure packs delivered via RegulatoryGateway provisioned channel; un-provisioned destinations refused pre-flight.",
            ),
            (
                "Repudiation",
                "Operator denies having issued a classification",
                "Classification receipts are KoreID-signed by the classifying agent and LICK-sealed; anchored on KoreChain.",
            ),
            (
                "Elevation of Privilege",
                "Mutation attempt via admin override",
                "ReadOnlyGuard refuses at the boundary; admin override path structurally absent; attempts logged as sovereign-severity events.",
            ),
            (
                "Denial of Service",
                "Trace-storm across corridors",
                "Per-UETR and per-initiator rate-limits; durable-stream backpressure; classification backlog surfaced to operators.",
            ),
        ],
        "crypto": [
            "LICK HMAC-SHA256 seals on per-source trace fragments and stitched traces",
            "BLS threshold signatures on classification receipts and disclosure-pack hashes",
            "SHA-256 canonical hash on the stitched trace, anchored on KoreChain",
            "TLS 1.3 mutual authentication on every evidence-source read channel and disclosure egress",
            "HMAC-SHA256 over the redaction profile applied to each disclosure consumer",
        ],
        "regulatory": [
            (
                "CPMI-IOSCO PFMI Principle 23",
                "Disclosure of rules, key procedures and market data",
            ),
            ("POPIA / GDPR Article 5", "Data minimisation in diagnostic surfaces"),
            (
                "ISO 27001 Annex A.12 / A.16",
                "Operations security and incident management",
            ),
            ("SOC 2 Type II", "Incident-response and diagnostic-pipeline controls"),
            ("FATF R.16", "Wire-transfer transparency for cross-border diagnostics"),
            ("NYDFS Part 500.09", "Risk assessment and audit trail"),
        ],
        "slo": [
            ("Trace stitch p95", "≤ 2 s", "UETR lookup to stitched trace"),
            ("Classification agreement", "≥ 99.7%", "triage-agent vs sovereign rubric"),
            ("Incident MTTR assist", "≥ 35%", "reduction vs manual triage baseline"),
            ("Read-only compliance", "100%", "no posting issued by diagnostics"),
            ("Disclosure-pack build p99", "≤ 5 s", "stitch to signed pack"),
        ],
        "runbooks": [
            (
                "Trace stitch timeout",
                "Per-UETR stitch exceeds SLO due to a slow source; TraceStitcher emits a partial trace with explicit gap markers; operator paged; no classification issued on partial.",
            ),
            (
                "Classification divergence",
                "AnomalyClassifier confidence below the sovereign floor; trace routed to Sentinel for quorum review; no auto-close.",
            ),
            (
                "Mutation attempt from an authorised persona",
                "ReadOnlyGuard refuses; sovereign-severity event opened; persona's policy binding reviewed for scope creep.",
            ),
            (
                "Evidence-source regression",
                "A source (RailSync / NostroManagement / etc) reports corrupt fragments; inspector flags the source; stitch blocked for affected UETRs until source is declared healthy.",
            ),
            (
                "Disclosure-channel outage",
                "RegulatoryGateway channel degraded; packs queued on durable storage; consumer notified; delivery resumes on channel restore.",
            ),
        ],
        "observability_extras": [
            "KorePulse signals: `diag.trace.requested`, `diag.trace.stitched`, `diag.classified`, `diag.triage.opened`, `diag.disclosure.issued`, `diag.mutation.refused`.",
            "Metrics: `stitch_latency_ms`, `classification_confidence`, `triage_mttr_assist_pct`, `mutation_refusal_count`, `disclosure_build_ms`.",
            "Traces: resolve → posting → rail → nostro → reconcile → finality → stitch → classify → (triage?) → disclose.",
            "Dashboards: UETR Trace Health, Classification Accuracy, Triage Incident Queue, Read-Only Integrity.",
            "Per-UETR + classification code + initiator KoreID in structured logs.",
        ],
        "evidence": [
            ("Per-trace stitched envelope", "Multi-source trace with hash"),
            ("Per-classification receipt", "KoreID-signed classification"),
            ("Per-incident binding envelope", "Sentinel incident cross-ref"),
            ("Per-disclosure pack hash", "Consumer-scoped disclosure anchor"),
        ],
        "runtime": ".NET 10 (`PaymentDiagnostics.Module.csproj`) + gRPC",
        "replicas": "4 resolver / 6 inspector / 4 stitcher / 4 classifier / 2 disclosure",
        "resources": "2 vCPU / 4Gi per replica; elevated memory for stitcher and classifier",
        "risks": [
            (
                "RR-PDG-01",
                "Unauthorised mutation via the diagnostics surface",
                "Catastrophic",
                "ReadOnlyGuard at module boundary + structural absence of posting authority; residual Low.",
            ),
            (
                "RR-PDG-02",
                "Classification drift across model refresh",
                "High",
                "Per-refresh A/B shadow + agreement floor + quorum-approved rollout; residual Low.",
            ),
            (
                "RR-PDG-03",
                "Evidence-source regression undetected",
                "High",
                "Per-source health probe + stitch block on degraded source; residual Low.",
            ),
            (
                "RR-PDG-04",
                "Redaction profile mis-applied for a consumer",
                "High",
                "Consumer-scoped profile + post-build redaction hash check + quorum-signed profile rotation; residual Low.",
            ),
            (
                "RR-PDG-05",
                "Trace-storm degrading platform",
                "Medium",
                "Per-UETR and per-initiator rate limits + durable backpressure; residual Low.",
            ),
        ],
        "references": [
            "CPMI-IOSCO PFMI Principle 23 — Disclosure of rules, key procedures and market data",
            "POPIA / GDPR Article 5 — Minimisation and purpose limitation",
            "ISO 27001 Annex A.12 / A.16 — Operations security and incident management",
            "SOC 2 Type II — Incident-response controls",
            "FATF Recommendation 16 — Wire-transfer transparency",
            "NYDFS 23 NYCRR Part 500.09 — Risk assessment and audit trail",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 180-4 — SHA-256",
            "KoreNet internal: `PaymentDiagnostics.Module/Controllers/DiagnosticsController.cs`",
            "KoreNet internal: `RailSync.Module` / `KoreReconcile.Module` — diagnostic evidence sources",
        ],
    },
    "paymentreconciliation": {
        "hex": "6bcc4f83857b",
        "components": [
            (
                "LayerIngestor",
                "Five-layer ingest fabric",
                "Ingests per-window obligations from the five authoritative layers (posting · rail · nostro · counterparty · statement), canonicalises each obligation into the sovereign schema and writes the hash-chained tape.",
            ),
            (
                "TapeHasher",
                "Hash-chained obligation recorder",
                "Hashes each obligation into the per-layer tape so that the tape hash at window close depends on every prior obligation in order; any re-ordering is structurally detectable.",
            ),
            (
                "WindowAligner",
                "Per-window alignment engine",
                "Aligns the five tapes on the window key (corridor, window-id, cycle-id) so the compare phase sees a consistent slice across layers.",
            ),
            (
                "LayerComparator",
                "Five-way obligation comparator",
                "Compares the aligned tapes obligation-by-obligation and produces a per-obligation match or break record with typed divergence codes.",
            ),
            (
                "BreakWorkflow",
                "First-class break lifecycle",
                "Opens a workflow for every break with a designated owner, SLO clock, evidence chain and close gate; a reconciliation window does not close until every break in that window is closed or quarantined.",
            ),
            (
                "UetrSearchService",
                "Reconciliation lookup by UETR",
                "Exposes a UETR-keyed search across every layer's tape and every break so the current reconciliation state of any payment is obtainable in O(1) time.",
            ),
            (
                "DisclosureComposer",
                "Per-window disclosure pack builder",
                "Builds the regulator / counterparty disclosure pack at each window close, containing the per-layer tape hashes, the Merkle root of the five-layer agreement and the break-closure evidence.",
            ),
            (
                "FinalityCoupler",
                "PaymentFinality gate",
                "Publishes the five-layer-agreement Merkle root to PaymentFinality; finality crystallisation refuses to run on an un-reconciled window.",
            ),
            (
                "PostureBroadcaster",
                "Reconciliation-health publisher",
                "Publishes per-corridor reconciliation posture — break count, open-break age, layer latencies, hash-tape integrity — to OmniView and KorePulse continuously.",
            ),
            (
                "ChainAnchorRelay",
                "Tape-and-root anchor dispatcher",
                "Anchors every per-layer tape hash, every window Merkle root and every break-closure envelope on KoreChain within the declared anchor window, with BLS-threshold quorum on the anchor batch.",
            ),
        ],
        "threats": [
            (
                "Tampering",
                "Obligation re-ordering in a tape",
                "TapeHasher binds every obligation's hash to the prior; re-ordering produces a tape-hash mismatch that fails the compare phase closed.",
            ),
            (
                "Spoofing",
                "Forged counterparty layer input",
                "Counterparty ingress is KoreID-bound and mutual-TLS-authenticated; un-authenticated layers rejected pre-ingest.",
            ),
            (
                "Elevation of Privilege",
                "Un-quorum'd break force-close",
                "Force-close consumes a quorum-signed envelope; the envelope itself is anchored; single-operator path structurally absent.",
            ),
            (
                "Repudiation",
                "Operator denies closing a break",
                "Break-close envelopes carry the operator KoreID attestation + LICK seal + KoreChain anchor; denial requires forging all three.",
            ),
            (
                "Information Disclosure",
                "Leak of intra-window tape fragments",
                "Tape fragments are lens-scoped and encrypted at rest; cross-corridor read requires a quorum-signed lens.",
            ),
            (
                "Denial of Service",
                "Layer-flood at ingest",
                "LayerIngestor back-pressured from upstream; excess shifts onto durable stream storage without tape loss.",
            ),
        ],
        "crypto": [
            "LICK HMAC-SHA256 seals on per-layer tapes, window roots and break-close envelopes",
            "BLS threshold signatures on per-window Merkle roots and anchor batches",
            "SHA-256 canonical hash on every obligation record, chained into the per-layer tape",
            "TLS 1.3 mutual authentication on every counterparty and statement ingress channel",
            "Merkle tree (SHA-256) over the five-layer agreement per window",
        ],
        "regulatory": [
            (
                "CPMI-IOSCO PFMI Principle 8 / 9",
                "Settlement finality and money settlements",
            ),
            (
                "Basel III LCR / NSFR",
                "Liquidity and funding against reconciled balances",
            ),
            ("SOC 2 Type II", "Reconciliation-pipeline integrity controls"),
            ("ISO 27001 Annex A.12 / A.18", "Operations and compliance"),
            (
                "POPIA / GDPR Article 5",
                "Minimisation in counterparty obligation payloads",
            ),
            ("NIST SP 800-57", "Key management for tape-signing keys"),
        ],
        "slo": [
            ("Per-window close p99", "≤ 3 s", "layer-ready to tape-close"),
            ("Break MTTR p95", "≤ 20 min", "break open to close"),
            ("False-break rate", "≤ 0.3%", "breaks later reclassified as clean"),
            ("Hash-tape determinism", "100%", "same tape same hash"),
            ("UETR search p95", "≤ 150 ms", "search request to response"),
        ],
        "runbooks": [
            (
                "Late layer",
                "One of the five layers fails to present at window-aligner cut-off; WindowAligner holds the window; Sentinel alert opens; layer-owner paged; window extension by quorum envelope only.",
            ),
            (
                "Tape-hash mismatch",
                "TapeHasher detects a hash mismatch against the anchored prior-tape hash; ingest for the affected layer halts; sovereign incident opens; root-cause required before resume.",
            ),
            (
                "Break owner non-response",
                "Break SLO clock crosses the warn threshold; secondary owner paged; escalation to Sentinel at breach.",
            ),
            (
                "Force-close requested",
                "Operator requests break force-close; quorum envelope required; force-close anchored and visible in the per-window disclosure pack.",
            ),
            (
                "Counterparty layer drift",
                "Counterparty-layer divergence rate crosses the warn threshold; liaison paged; corridor posture surfaced; admission of new obligations from that counterparty held pending review.",
            ),
        ],
        "observability_extras": [
            "KorePulse signals: `recon.layer.ingested`, `recon.window.aligned`, `recon.compared`, `recon.break.opened`, `recon.break.closed`, `recon.window.closed`, `recon.anchor.missed`.",
            "Metrics: `window_close_ms`, `break_open_count`, `break_mttr_min`, `false_break_rate_pct`, `tape_hash_mismatch_count` (must be 0), `uetr_search_ms`.",
            "Traces: ingest → hash → align → compare → (break?) → close → finality-couple → anchor.",
            "Dashboards: Reconciliation Health, Break Queue, Layer Latency, Tape-Hash Integrity.",
            "Per-window corridor-id + window-id + per-UETR + break-id in structured logs.",
        ],
        "evidence": [
            ("Per-layer tape hash", "Hash-chained per-layer obligation record"),
            ("Per-window Merkle root", "Five-layer agreement anchor"),
            ("Per-break close envelope", "Owner attestation + evidence"),
            ("Per-window disclosure pack", "Regulator / counterparty-scoped pack"),
        ],
        "runtime": ".NET 10 (`PaymentReconciliation.Module.csproj`) + gRPC",
        "replicas": "5 ingestor / 3 aligner / 4 comparator / 4 break / 2 search / 2 disclosure",
        "resources": "4 vCPU / 8Gi per comparator replica; NVMe-backed PV for obligation tapes",
        "risks": [
            (
                "RR-PRC-01",
                "Un-reconciled window crystallised by finality",
                "Catastrophic",
                "FinalityCoupler hard-refuses without Merkle root; structural absence of bypass path; residual Low.",
            ),
            (
                "RR-PRC-02",
                "Counterparty-layer forgery",
                "High",
                "KoreID-bound mutual-TLS ingress + schema validation; residual Low.",
            ),
            (
                "RR-PRC-03",
                "Tape-hash mismatch from storage corruption",
                "High",
                "Hash-chained tape + per-chunk verification + quorum-signed restore; residual Low.",
            ),
            (
                "RR-PRC-04",
                "Break force-close abuse",
                "High",
                "Quorum envelope + disclosure-pack visibility + audit retention; residual Low.",
            ),
            (
                "RR-PRC-05",
                "Classification drift of divergence codes across refreshes",
                "Medium",
                "Versioned taxonomy + shadow evaluation + quorum promotion; residual Low.",
            ),
        ],
        "references": [
            "CPMI-IOSCO PFMI Principle 8 / 9 — Settlement finality and money settlements",
            "Basel III LCR / NSFR — Liquidity coverage and net stable funding",
            "SOC 2 Type II — Reconciliation controls and evidence retention",
            "ISO 27001 Annex A.12 / A.18 — Operations and compliance",
            "POPIA / GDPR Article 5 — Minimisation and purpose limitation",
            "NIST SP 800-57 — Key management",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 180-4 — SHA-256",
            "KoreNet internal: `PaymentReconciliation.Module/Services/*` (PaymentReconciliationService, PaymentReconciliationUetrSearchService)",
            "KoreNet internal: `KoreReconcile.Module` — layer-break workflow support",
        ],
    },
    "messagingrail-adapters": {
        "hex": "b9929211071c",
        "components": [
            (
                "CanonicalMessageFacade",
                "Single internal message surface",
                "Presents a single canonical internal message shape to the rest of the platform, schema-versioned and LICK-sealed, so the adapter fleet is the only surface that deals with rail-specific dialects.",
            ),
            (
                "ACHAdapter",
                "NACHA / domestic ACH adapter",
                "Crystallises the canonical message into the NACHA file format for domestic ACH, manages batch cut-offs, returns acknowledgement / non-acknowledgement per file and maintains the per-corridor posture.",
            ),
            (
                "RTGSAdapter",
                "ISO 20022 pacs / camt adapter",
                "Crystallises the canonical message into pacs.008 / pacs.009 / pacs.002 / camt messages for RTGS corridors (SAMOS / FedWire / TARGET2 / CHAPS / BI-RTGS) and handles the per-corridor cut-off clock.",
            ),
            (
                "FIXAdapter",
                "FIX 4.4 / 5.0 SP2 adapter",
                "Maintains the FIX session with the capital-markets counterparty, translates canonical messages into NewOrderSingle / ExecutionReport / OrderCancelRequest and re-establishes the session on drop per FIX session-layer rules.",
            ),
            (
                "FpMLAdapter",
                "FpML derivative-confirmation adapter",
                "Translates canonical messages into FpML confirmation envelopes for derivative trades, signs the envelope under the derivative-confirmation key and routes via the agreed FpML transport.",
            ),
            (
                "CardSettlementAdapter",
                "ISO 8583 card-settlement adapter",
                "Crystallises the canonical message into ISO 8583 card-settlement records, interacts with the card-network settlement endpoint and reconciles settlement totals per cycle.",
            ),
            (
                "PASAAdapter",
                "South-African PASA adapter",
                "Crystallises the canonical message into the PASA-compliant ACH / wholesale file, manages the PASA cut-off and returns PASA acknowledgements on the agreed timetable.",
            ),
            (
                "EnvelopeSigner",
                "Outbound payload sealer",
                "LICK-seals every outbound payload, binds the payload to its UETR, signs the envelope under the adapter's KoreID service identity and writes the submission envelope to the anchor queue.",
            ),
            (
                "ConfirmationHandler",
                "Inbound confirmation ingest",
                "Ingests per-rail confirmations (pacs.002 / ACH-ACK / FIX-Exec / FpML-Ack / ISO 8583 response / PASA-ACK), reconciles each to its UETR and updates the finality surface for the corresponding posting.",
            ),
            (
                "ChannelCatalogue",
                "Provisioned-channel registry",
                "Holds the quorum-signed provisioning envelope for every live adapter channel, including dialect, schedule, mutual-TLS fingerprints and sovereign escalation path; un-provisioned channels never dispatch.",
            ),
        ],
        "threats": [
            (
                "Tampering",
                "Altered canonical-to-dialect translation",
                "Per-adapter translation is schema-validated against the rail's published dialect; failures fail closed; adapter image is LICK-sealed and KoreChain-anchored.",
            ),
            (
                "Spoofing",
                "Forged confirmation from a spoofed source",
                "Confirmation channels are mutual-TLS authenticated and per-source signature-verified; un-authenticated confirmations refused pre-match.",
            ),
            (
                "Information Disclosure",
                "Leak of payment payload across corridors",
                "Corridor-scoped keys + per-adapter namespace isolation; cross-corridor read requires a quorum-signed lens.",
            ),
            (
                "Elevation of Privilege",
                "Un-provisioned adapter brought live",
                "ChannelCatalogue refuses dispatch without a quorum-signed provisioning envelope; structurally absent path.",
            ),
            (
                "Repudiation",
                "Counterparty denies a dispatched payload",
                "Submission envelopes carry the adapter KoreID attestation + LICK seal + KoreChain anchor; denial requires forging all three.",
            ),
            (
                "Denial of Service",
                "Upstream canonical-message flood",
                "CanonicalMessageFacade rate-limits per corridor and per originator; excess shifts onto durable stream storage; PostureBroadcaster flags backlog.",
            ),
        ],
        "crypto": [
            "LICK HMAC-SHA256 seals on every outbound submission envelope",
            "BLS threshold signatures on channel-provisioning envelopes",
            "SHA-256 canonical hash on every canonical message and every rail-specific payload, anchored on KoreChain",
            "TLS 1.3 mutual authentication on every adapter egress and ingress channel",
            "Per-adapter signing keys for rail-specific payloads (e.g. PKI for FIX session, dedicated key for FpML confirmations)",
        ],
        "regulatory": [
            (
                "SWIFT ISO 20022 pacs / camt",
                "Dialect for RTGS and cross-border corridors",
            ),
            ("NACHA Operating Rules", "Domestic ACH batch and file integrity"),
            ("FIX Protocol Ltd FIX 4.4 / 5.0 SP2", "Capital-markets session rules"),
            ("FpML 5.x", "Derivative-confirmation envelopes"),
            ("ISO 8583", "Card-settlement message format"),
            ("PASA Code of Practice", "South-African ACH / wholesale corridor"),
            ("SOC 2 Type II", "Adapter pipeline integrity controls"),
            ("ISO 27001 Annex A.13 / A.14", "Communications and development security"),
        ],
        "slo": [
            ("Adapter dispatch p99", "≤ 200 ms", "canonical to wire"),
            ("Schema-validation hit-rate", "100%", "no payload leaves unvalidated"),
            ("Idempotent retry safety", "100%", "same UETR same final effect"),
            ("Un-provisioned adapter live", "0", "quorum-signed admission only"),
            (
                "Confirmation stitch p95",
                "≤ 10 s",
                "rail-confirmation to finality-coupled",
            ),
        ],
        "runbooks": [
            (
                "Adapter egress degraded",
                "Per-rail egress latency breaches SLO; EnvelopeSigner queues submissions; Sentinel alert opens; corridor-liaison paged.",
            ),
            (
                "Schema-validation failure",
                "Canonical-to-dialect translation fails the rail's published schema; dispatch refused; sovereign incident opens; root-cause required before retry.",
            ),
            (
                "Missing confirmation",
                "No confirmation after the rail's confirmation SLA; ConfirmationHandler escalates; reconciliation engine requests the statement feed for the window.",
            ),
            (
                "Un-provisioned adapter dispatch attempt",
                "ChannelCatalogue refuses; attempt logged; originator persona reviewed for scope creep.",
            ),
            (
                "Per-adapter key rotation",
                "Per-adapter key rotation executed by quorum-signed envelope; zero-downtime overlap; prior key retained for signature verification for the declared overlap window.",
            ),
        ],
        "observability_extras": [
            "KorePulse signals: `adapter.dispatched`, `adapter.confirmed`, `adapter.failed`, `adapter.schema.violation`, `adapter.provisioning.refused`, `adapter.session.reset`.",
            "Metrics: `dispatch_latency_ms`, `schema_violation_count` (must be 0), `confirmation_latency_s`, `session_reset_count`, `un_provisioned_attempt_count`.",
            "Traces: canonical → adapt → sign → dispatch → confirm → reconcile → anchor.",
            "Dashboards: Adapter Fleet Health, Per-Rail Posture, Schema-Validation Integrity, Confirmation Queue.",
            "Per-adapter id + rail + corridor + UETR + session-id in structured logs.",
        ],
        "evidence": [
            ("Per-submission payload hash", "Canonical + dialect record"),
            ("Per-confirmation envelope", "Rail-signed confirmation"),
            ("Per-channel provisioning envelope", "Quorum-signed admission anchor"),
            ("Per-key rotation envelope", "Quorum-signed rotation anchor"),
        ],
        "runtime": ".NET 10 (`MessagingRail.Adapters.Module.csproj`) + per-rail dialect libraries",
        "replicas": "per-rail (ACH / RTGS / FIX / FpML / CardSettlement / PASA): 2 dispatch / 2 confirm / 1 session-manager",
        "resources": "2 vCPU / 4Gi per replica; dedicated mutual-TLS egress per rail endpoint",
        "risks": [
            (
                "RR-MRA-01",
                "Un-provisioned adapter brought live",
                "Catastrophic",
                "ChannelCatalogue hard-refuses + quorum-signed admission only; structurally absent path; residual Low.",
            ),
            (
                "RR-MRA-02",
                "Dialect-schema drift after rail upgrade",
                "High",
                "Per-refresh shadow + schema-validation integrity metric + quorum-approved promotion; residual Low.",
            ),
            (
                "RR-MRA-03",
                "Idempotency breach on retry",
                "High",
                "UETR-keyed idempotency + rail-side confirmation lookup; residual Low.",
            ),
            (
                "RR-MRA-04",
                "Per-adapter key compromise",
                "High",
                "Quorum-signed rotation + overlap retention + Sentinel posture; residual Low.",
            ),
            (
                "RR-MRA-05",
                "Cross-rail data leak via shared storage",
                "Medium",
                "Corridor-scoped keys + per-adapter namespace isolation; residual Low.",
            ),
        ],
        "references": [
            "SWIFT ISO 20022 pacs / camt message definitions",
            "NACHA Operating Rules",
            "FIX Protocol Ltd FIX 4.4 / 5.0 SP2 specifications",
            "FpML 5.x specifications",
            "ISO 8583 — Financial transaction card originated messages",
            "PASA Code of Practice — South African ACH / wholesale",
            "SOC 2 Type II — Adapter-pipeline integrity controls",
            "ISO 27001 Annex A.13 / A.14 — Communications and development security",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 180-4 — SHA-256",
            "KoreNet internal: `MessagingRail.Adapters.Module/Adapters/*`",
            "KoreNet internal: `Rails.Module` — dispatch orchestrator",
        ],
    },
    "rails": {
        "hex": "2e1d590be7f9",
        "components": [
            (
                "RailRegistry",
                "Authoritative rail catalogue",
                "Holds the authoritative registry of admitted rails and corridors; every rail carries a quorum-signed provisioning envelope covering dialect, schedule, adapter binding and sovereign escalation path.",
            ),
            (
                "CorridorBinder",
                "Corridor-scope enforcer",
                "Evaluates every dispatch request against the initiator's corridor policy binding and the corridor's current scope envelope; out-of-scope dispatches are refused at admission, not at execution.",
            ),
            (
                "RouteDecisioner",
                "Adapter-selection engine",
                "Selects the target adapter inside MessagingRailAdapters based on the corridor, dialect, counterparty and cut-off clock; selection is deterministic and re-runnable from the canonical message plus posture snapshot.",
            ),
            (
                "AtomicFanOut",
                "Multi-leg coordination primitive",
                "Coordinates multi-leg dispatches so that either all legs crystallise or all unwind, under the AtomicSettlement primitive, with the atomic-bind envelope anchored on KoreChain.",
            ),
            (
                "UetrPropagator",
                "UETR plumbing layer",
                "Propagates the inbound UETR across every outbound leg, ensuring no leg loses the end-to-end identifier and no leg invents a new one; an outbound leg without a UETR never dispatches.",
            ),
            (
                "PostureBroadcaster",
                "Per-rail posture publisher",
                "Publishes `OPEN`, `DEGRADED`, `FROZEN`, `QUARANTINED` posture for every admitted rail on a tight cadence to OmniView and KorePulse; a rail whose posture is not `OPEN` refuses new admissions.",
            ),
            (
                "AdmissionGate",
                "Provisioning-envelope verifier",
                "Verifies the quorum-signed provisioning envelope of every rail at admission time; un-provisioned rails never reach the decisioner.",
            ),
            (
                "Scheduler",
                "Window-bound dispatch planner",
                "Plans dispatch against the rail's cut-off clock; dispatches ready before cut-off are dispatched immediately; dispatches ready after cut-off are held for the next window.",
            ),
            (
                "EvidenceEmitter",
                "Per-dispatch evidence writer",
                "Emits a dispatch-envelope per leg, bound to the UETR and the corridor, LICK-sealed and queued for KoreChain anchoring.",
            ),
            (
                "ChainAnchorRelay",
                "Dispatch-anchor dispatcher",
                "Anchors every dispatch envelope and posture transition on KoreChain within the declared anchor window, with BLS-threshold quorum on the anchor batch.",
            ),
        ],
        "threats": [
            (
                "Tampering",
                "Altered rail-catalogue entry",
                "RailRegistry entries are LICK-sealed and KoreChain-anchored; any diff between the live entry and the anchored hash halts dispatch and opens a Sentinel incident.",
            ),
            (
                "Spoofing",
                "Forged corridor-scope credential",
                "CorridorBinder validates the initiator's policy binding live against the corridor's current scope envelope; forged credentials fail verification.",
            ),
            (
                "Information Disclosure",
                "Leak of dispatch metadata across rails",
                "Corridor-scoped keys + per-rail namespace isolation; cross-rail read requires a quorum-signed lens.",
            ),
            (
                "Elevation of Privilege",
                "Un-admitted rail brought live",
                "AdmissionGate refuses without a quorum-signed provisioning envelope; structurally absent path.",
            ),
            (
                "Repudiation",
                "Initiator denies requesting a dispatch",
                "Dispatch envelopes carry the initiator KoreID attestation + LICK seal + KoreChain anchor; denial requires forging all three.",
            ),
            (
                "Denial of Service",
                "Dispatch-flood into a saturated rail",
                "Scheduler enforces per-rail throughput envelopes; excess shifts onto durable stream storage; PostureBroadcaster flags degradation.",
            ),
        ],
        "crypto": [
            "LICK HMAC-SHA256 seals on rail-registry entries, admission envelopes and dispatch envelopes",
            "BLS threshold signatures on provisioning envelopes and anchor batches",
            "SHA-256 canonical hash on every dispatch envelope and posture transition, anchored on KoreChain",
            "TLS 1.3 mutual authentication on every adapter-binding and orchestrator ingress channel",
            "Merkle tree (SHA-256) over per-window dispatch batches for reconciliation",
        ],
        "regulatory": [
            (
                "CPMI-IOSCO PFMI Principle 8 / 9",
                "Settlement finality and money settlements",
            ),
            ("FATF R.16", "Wire-transfer transparency"),
            ("SOC 2 Type II", "Dispatch pipeline integrity controls"),
            ("ISO 27001 Annex A.13 / A.14", "Communications and development security"),
            ("POPIA / GDPR Article 5", "Minimisation in dispatch payload metadata"),
            ("SARB Directive NPS 1 / 2", "Payment integrity for ZAR corridors"),
        ],
        "slo": [
            ("Route decision p99", "≤ 40 ms", "admit to adapter-selected"),
            ("Posture freshness", "≤ 5 s", "rail-signal to posture surface"),
            ("Atomic fan-out integrity", "100%", "all legs or none"),
            ("Un-admitted rail live", "0", "quorum admission only"),
            ("Cut-off adherence", "100%", "no post-window dispatches"),
        ],
        "runbooks": [
            (
                "Rail posture degraded",
                "Per-rail posture transitions to `DEGRADED`; CorridorBinder refuses new dispatches into the rail; Sentinel alert opens; liaison paged; posture surfaced to OmniView.",
            ),
            (
                "Atomic fan-out partial",
                "One leg of a multi-leg dispatch partially settles; sovereign incident opens; AtomicFanOut triggers unwind of the remaining legs; incident visible in per-window disclosure pack.",
            ),
            (
                "Un-admitted-rail attempt",
                "Dispatch request targets an un-admitted rail; AdmissionGate refuses; attempt logged; initiator persona reviewed for scope creep.",
            ),
            (
                "Cut-off breach attempt",
                "Dispatch ready after cut-off; Scheduler holds for next window; originator notified; corridor posture updated.",
            ),
            (
                "Registry-tamper detection",
                "RailRegistry entry hash mismatch against anchor; Sentinel incident opens; rail frozen pending sovereign review.",
            ),
        ],
        "observability_extras": [
            "KorePulse signals: `rail.admitted`, `rail.dispatched`, `rail.posture.changed`, `rail.fanout.unwound`, `rail.admission.refused`, `rail.cutoff.rolled`.",
            "Metrics: `route_decision_ms`, `posture_freshness_ms`, `fanout_integrity_pct`, `un_admitted_attempt_count`, `cutoff_adherence_pct`.",
            "Traces: admit → bind → route → fan-out → dispatch → confirm → anchor.",
            "Dashboards: Rail Registry Health, Per-Rail Posture, Atomic Fan-Out Integrity, Cut-off Adherence.",
            "Per-rail id + corridor + UETR + leg-id in structured logs.",
        ],
        "evidence": [
            ("Per-rail provisioning envelope", "Sovereign-quorum admission anchor"),
            ("Per-dispatch envelope", "Corridor + UETR + leg binding"),
            ("Per-posture transition", "Posture-change KoreChain anchor"),
            ("Per-atomic-bind envelope", "Fan-out coherence anchor"),
        ],
        "runtime": ".NET 10 (`Rails.Module.csproj`) + gRPC",
        "replicas": "6 decisioner / 4 binder / 4 scheduler / 4 evidence / 2 posture",
        "resources": "2 vCPU / 4Gi per replica; elevated memory for decisioner under peak",
        "risks": [
            (
                "RR-RAL-01",
                "Un-admitted rail brought live",
                "Catastrophic",
                "AdmissionGate hard-refuses without quorum envelope; structurally absent path; residual Low.",
            ),
            (
                "RR-RAL-02",
                "Corridor-scope bypass",
                "High",
                "CorridorBinder live scope check + quorum-signed scope envelope + refusal audit; residual Low.",
            ),
            (
                "RR-RAL-03",
                "Atomic fan-out partial undetected",
                "Catastrophic",
                "AtomicFanOut hard coupling + unwind chain + Sentinel incident on any partial; residual Low.",
            ),
            (
                "RR-RAL-04",
                "Registry-entry tampering",
                "High",
                "LICK seal + KoreChain anchor + startup-hash verification; residual Low.",
            ),
            (
                "RR-RAL-05",
                "Cut-off adherence drift",
                "Medium",
                "Scheduler cut-off clock + hold-and-roll behaviour + per-window evidence; residual Low.",
            ),
        ],
        "references": [
            "CPMI-IOSCO PFMI Principle 8 / 9 — Settlement finality and money settlements",
            "FATF Recommendation 16 — Wire-transfer transparency",
            "SOC 2 Type II — Dispatch-pipeline integrity controls",
            "ISO 27001 Annex A.13 / A.14 — Communications and development security",
            "POPIA / GDPR Article 5 — Minimisation and purpose limitation",
            "SARB Directive NPS 1 / 2 — Payment integrity for ZAR corridors",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 180-4 — SHA-256",
            "KoreNet internal: `Rails.Module/Services/RailsService.cs`",
            "KoreNet internal: `MessagingRail.Adapters.Module` — dialect fleet binding",
        ],
    },
    "korechain-orchestration": {
        "hex": "d07779fa575a",
        "components": [
            (
                "EnvelopeQueue",
                "Continuous envelope ingress",
                "Ingests the continuous stream of evidence envelopes emitted by every module across the platform, canonicalises each envelope into the anchoring schema and holds it in a durable queue until batched.",
            ),
            (
                "BatchBuilder",
                "Bounded-cadence batcher",
                "Builds anchor batches on a bounded cadence (by envelope count or time-bound, whichever reaches the bound first), computes the Merkle root over the batch and emits the batch-ready signal.",
            ),
            (
                "ValidatorQuorum",
                "BLS-threshold signer set",
                "Signs the Merkle root of every batch under a BLS-threshold signature; a root without a complete threshold never leaves the orchestrator.",
            ),
            (
                "KoreChainDispatcher",
                "Sovereign L1 anchor dispatcher",
                "Submits the signed root to the KoreChain sovereign L1 node operators, monitors inclusion and surfaces an inclusion-proof envelope per anchored envelope.",
            ),
            (
                "BitcoinDispatcher",
                "Public Bitcoin anchor",
                "Anchors the signed root on the Bitcoin chain via a dedicated anchoring account, monitors confirmations to the sovereign confirmation depth and surfaces a Bitcoin-inclusion-proof envelope.",
            ),
            (
                "EthereumDispatcher",
                "Public Ethereum anchor",
                "Anchors the signed root on the Ethereum chain via a dedicated anchoring account, monitors confirmations to the sovereign confirmation depth and surfaces an Ethereum-inclusion-proof envelope.",
            ),
            (
                "InclusionProofAssembler",
                "Triple-chain proof composer",
                "Assembles the per-envelope inclusion proof across KoreChain + Bitcoin + Ethereum into a single sovereign inclusion proof; an envelope without a complete triple is held as `PENDING_TRIPLE`.",
            ),
            (
                "ReanchorController",
                "Reorg / loss recovery engine",
                "Re-submits any anchor lost to a chain reorganisation or network regression with a stable Merkle root so inclusion proofs remain valid; escalates via Sentinel on sustained loss.",
            ),
            (
                "PostureBroadcaster",
                "Anchoring-health publisher",
                "Publishes per-chain posture — lag, backlog, confirmation latency, reorg rate — to OmniView and KorePulse continuously.",
            ),
            (
                "SovereignAuditor",
                "Envelope-to-triple inspector",
                "Exposes a non-mutative inspection surface that, given an envelope, returns its triple inclusion proof; regulator and auditor use this surface directly.",
            ),
        ],
        "threats": [
            (
                "Tampering",
                "Altered envelope in the queue",
                "EnvelopeQueue records each envelope's LICK seal + source-hash commitment; batch builder recomputes and rejects mismatches.",
            ),
            (
                "Spoofing",
                "Forged validator-quorum signature",
                "BLS threshold signatures require validator-set participation; partial-quorum signatures structurally insufficient; validator set rotated under quorum envelope.",
            ),
            (
                "Information Disclosure",
                "Leak of pre-anchor envelope contents",
                "Envelope contents are hash-committed rather than published; only the hash reaches the public chains; payload stays in the sovereign evidence store.",
            ),
            (
                "Elevation of Privilege",
                "Un-quorum'd anchor emission",
                "KoreChainDispatcher / BitcoinDispatcher / EthereumDispatcher refuse to dispatch a root without a complete threshold signature.",
            ),
            (
                "Repudiation",
                "Operator denies having admitted an envelope",
                "Admission is a LICK-sealed, KoreID-attested act; anchored on KoreChain; denial requires forging all three.",
            ),
            (
                "Denial of Service",
                "Public-chain fee spike",
                "Per-chain dispatchers consume a sovereign fee envelope; dispatch held if envelope breached; operator escalation after hold grace window.",
            ),
        ],
        "crypto": [
            "BLS threshold signatures on every batch Merkle root",
            "LICK HMAC-SHA256 seals on admission envelopes, batch-build envelopes and posture transitions",
            "SHA-256 canonical hash on every evidence envelope and every batch Merkle root",
            "TLS 1.3 mutual authentication on every sovereign-L1 node and public-chain anchoring account path",
            "Hardware-custodied keys (FIPS 140-3 Level 3) for the Bitcoin and Ethereum anchoring accounts",
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 17", "Operational risk"),
            ("SOC 2 Type II", "Anchoring-pipeline integrity controls"),
            ("ISO 27001 Annex A.10 / A.12", "Cryptography and operations"),
            ("NIST SP 800-57", "Key management for anchoring keys"),
            (
                "FATF VASP Guidance",
                "Anchoring on public chains from a regulated entity",
            ),
            ("EU MiCA", "Crypto-asset custody and operational resilience"),
        ],
        "slo": [
            ("Batch seal p99", "≤ 800 ms", "queue-close to quorum-sealed"),
            ("Triple-chain anchor p99", "≤ 20 min", "seal to last-chain inclusion"),
            ("Anchor completeness", "100%", "every envelope anchored all three chains"),
            (
                "Inclusion-proof integrity",
                "100%",
                "every proof verifies against public chain",
            ),
            ("Reanchor-on-reorg SLO", "≤ 30 min", "detection to stable re-anchor"),
        ],
        "runbooks": [
            (
                "Public-chain reorg",
                "BitcoinDispatcher / EthereumDispatcher detect a reorg affecting an anchored root; ReanchorController re-submits with stable Merkle root; Sentinel alert opens; inclusion-proof updated.",
            ),
            (
                "Validator-quorum incomplete",
                "One or more validators fail to submit; validator-set refresh paged; BatchBuilder holds the batch until threshold is met or the hold window expires.",
            ),
            (
                "Public-chain fee spike",
                "Dispatcher observes fee envelope breach; dispatch held; operator escalation after hold grace window; sovereign fee envelope refreshed under quorum envelope.",
            ),
            (
                "Dispatcher-endpoint outage",
                "Sovereign-L1 or public-chain endpoint unreachable; PostureBroadcaster transitions chain to `DEGRADED`; Sentinel alert opens; batches held for affected chain only.",
            ),
            (
                "Pending-triple backlog",
                "InclusionProofAssembler accumulates `PENDING_TRIPLE` envelopes; posture surfaces backlog; root-cause per chain surfaced; escalate on sustained backlog.",
            ),
        ],
        "observability_extras": [
            "KorePulse signals: `anchor.queued`, `anchor.batched`, `anchor.sealed`, `anchor.korechain`, `anchor.bitcoin`, `anchor.ethereum`, `anchor.triple`, `anchor.reorged`, `anchor.posture`.",
            "Metrics: `batch_seal_ms`, `korechain_anchor_lag_ms`, `bitcoin_anchor_lag_s`, `ethereum_anchor_lag_s`, `triple_completeness_pct`, `reorg_count_per_window`.",
            "Traces: queue → batch → seal → korechain-dispatch → bitcoin-dispatch → ethereum-dispatch → inclusion-proof → anchor-close.",
            "Dashboards: Anchoring Pipeline Health, Per-Chain Lag, Reorg Posture, Triple-Completeness.",
            "Per-batch id + envelope count + per-chain inclusion proof ref in structured logs.",
        ],
        "evidence": [
            ("Per-batch Merkle-root envelope", "BLS-quorum signed root"),
            (
                "Per-envelope triple-inclusion proof",
                "KoreChain + Bitcoin + Ethereum proof set",
            ),
            ("Per-reanchor envelope", "Stable-root re-submission record"),
            ("Per-validator-set rotation envelope", "Quorum-signed validator rotation"),
        ],
        "runtime": ".NET 10 (`KoreChain.Orchestration.Module.csproj`) + sovereign-L1 RPC + public-chain RPC",
        "replicas": "4 queue / 4 batch / 4 validator / 3 korechain / 3 bitcoin / 3 ethereum / 2 assembler / 2 posture",
        "resources": "4 vCPU / 8Gi per replica; HSM-bound pods for public-chain anchoring keys",
        "risks": [
            (
                "RR-KCO-01",
                "Validator-set compromise",
                "Catastrophic",
                "BLS threshold + validator-set rotation under quorum + KoreVault custody + Sentinel posture; residual Low.",
            ),
            (
                "RR-KCO-02",
                "Sustained anchor loss on a public chain",
                "Catastrophic",
                "ReanchorController + dedicated anchoring account liquidity + cross-chain fallback posture + Sentinel escalation; residual Low.",
            ),
            (
                "RR-KCO-03",
                "Anchor-fee envelope exhausted",
                "High",
                "Sovereign fee envelope + KoreTreasury top-up workflow + hold-on-breach; residual Low.",
            ),
            (
                "RR-KCO-04",
                "Public-chain endpoint compromise",
                "High",
                "Mutual-TLS + per-endpoint certificate rotation + redundant endpoints per chain; residual Low.",
            ),
            (
                "RR-KCO-05",
                "Reorg-induced inclusion-proof invalidation",
                "Medium",
                "Stable Merkle root + ReanchorController + per-chain confirmation depth; residual Low.",
            ),
        ],
        "references": [
            "CPMI-IOSCO PFMI Principle 17 — Operational risk",
            "SOC 2 Type II — Anchoring-pipeline integrity controls",
            "ISO 27001 Annex A.10 / A.12 — Cryptography and operations security",
            "NIST SP 800-57 — Key management",
            "FATF VASP Guidance — Virtual-asset service providers",
            "EU MiCA — Markets in Crypto-Assets Regulation",
            "IETF RFC 9380 — BLS signatures",
            "NIST FIPS 180-4 — SHA-256",
            "NIST FIPS 140-3 Level 3 — HSM requirements for anchoring keys",
            "KoreNet internal: `KoreChain.Orchestration.Module/Services/*`",
            "KoreNet internal: `KoreChain.Validators` — sovereign-L1 validator operators",
        ],
    },
}


# ---------------------------------------------------------------------------
# Generator helpers — assemble the eight derived dicts from the seeds above.
# Generator output is fully enumerated (no placeholder tokens) and weaves
# slug-specific seed data into standard sovereign scaffolding.
# ---------------------------------------------------------------------------


def _build_architecture() -> dict[str, list[tuple[str, str, str]]]:
    return {slug: list(seed["components"]) for slug, seed in _SEEDS_W10.items()}


def _build_security() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for slug, seed in _SEEDS_W10.items():
        out[slug] = {
            "threats": list(seed["threats"]),
            "crypto": list(seed["crypto"]),
            "regulatory": list(seed["regulatory"]),
        }
    return out


def _build_operations() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for slug, seed in _SEEDS_W10.items():
        out[slug] = {
            "slo": list(seed["slo"]),
            "runbooks": list(seed["runbooks"]),
            "observability": list(seed["observability_extras"]),
            "evidence": list(seed["evidence"]),
        }
    return out


def _build_interfaces() -> dict[str, list[tuple[str, str, str]]]:
    """Three representative interfaces per slug — gRPC contract, JSON admin
    surface and CLI UETR-search — with fully-enumerated sample values."""

    def _card_interfaces() -> list[tuple[str, str, str]]:
        return [
            (
                "Issue a virtual card (gRPC)",
                "proto",
                """rpc IssueCard(IssueCardRequest) returns (IssueCardReceipt);
rpc AuthoriseTransaction(AuthoriseRequest) returns (AuthoriseReceipt);

message IssueCardRequest {
  string persona_kid = 1;          // KoreID subject for the cardholder
  string corridor = 2;             // e.g. kn-zar-za | kn-usd-us | kn-eur-eu
  SpendEnvelope envelope = 3;      // per-tx / daily / monthly / mcc limits
  string service_binding = 4;      // optional service-identity binding
}

message IssueCardReceipt {
  string card_id = 1;
  string token_handle = 2;         // PAN never leaves CardTokenVault
  string envelope_hash = 3;
  google.protobuf.Timestamp issued_at = 4;
  string anchor_block = 5;
}

message AuthoriseRequest {
  string card_id = 1;
  string uetr = 2;                 // 36-char alphanumeric, no hyphens
  Money amount = 3;
  string merchant_category = 4;
  string acquirer_id = 5;
}

message AuthoriseReceipt {
  string decision = 1;             // APPROVED | DECLINED | ENVELOPE_BREACH
  string envelope_snapshot_hash = 2;
  string anchor_block = 3;
}
""",
            ),
            (
                "Quorum-signed spend-envelope raise (JSON)",
                "json",
                """POST /v1/kvcm/envelope/raise
Authorization: Bearer <governance-quorum-token>

{
  "card_id": "card_01HT5R7JK9C8Y3D2X8Q6E9F7A4",
  "corridor": "kn-zar-za",
  "envelope_before": {
    "per_tx_zar": 50000,
    "daily_zar": 250000,
    "monthly_zar": 5000000
  },
  "envelope_after": {
    "per_tx_zar": 100000,
    "daily_zar": 500000,
    "monthly_zar": 10000000
  },
  "effective_from": "2026-04-21T12:00:00Z",
  "quorum_signatures": [
    {"signer_kid": "kid:kvcm_gov_a", "sig": "bls:0x9f3c7a2e"},
    {"signer_kid": "kid:kvcm_gov_b", "sig": "bls:0x4d8b12a6"},
    {"signer_kid": "kid:kvcm_gov_c", "sig": "bls:0x6e09f41b"}
  ]
}
""",
            ),
            (
                "Per-card lifecycle lookup (CLI)",
                "bash",
                """korevirtualcardmanager search-uetr \\
    --uetr a3f2c8b1d4e70a9c6b5d2e8f1c3a7b9d4e6f \\
    --include-lifecycle \\
    --include-envelope-snapshots \\
    --report /var/evidence/kvcm/card-trace.json
""",
            ),
        ]

    def _enterprise_interfaces() -> list[tuple[str, str, str]]:
        return [
            (
                "Admit a workflow definition (gRPC)",
                "proto",
                """rpc AdmitWorkflow(WorkflowDefinition) returns (AdmissionReceipt);
rpc StartWorkflow(StartRequest) returns (StartReceipt);
rpc GetWorkflow(WorkflowId) returns (WorkflowState);

message WorkflowDefinition {
  string class_id = 1;             // e.g. kn.payment.t0.cross_border.v3
  string version = 2;               // semver; LICK-seal includes version
  repeated Step steps = 3;
  repeated Compensation compensations = 4;
  string corridor_scope = 5;
  bytes lick_seal = 6;
}

message StartRequest {
  string class_id = 1;
  string version = 2;
  string workflow_uetr = 3;         // 36-char alphanumeric
  google.protobuf.Struct inputs = 4;
  string initiator_kid = 5;
}

message WorkflowState {
  string workflow_uetr = 1;
  string current_step = 2;
  string terminal = 3;              // "" while in-flight
  repeated StepEnvelope envelopes = 4;
  string tape_hash = 5;
  string anchor_block = 6;
}
""",
            ),
            (
                "Quorum-signed shadow-to-active promotion (JSON)",
                "json",
                """POST /v1/eor/promote
Authorization: Bearer <governance-quorum-token>

{
  "class_id": "kn.payment.t0.cross_border.v3",
  "version": "3.2.0",
  "shadow_tape_hash": "0xc72fa4e1b38d5f9c0a4b6d8f1e3a7b9d5f7c2e4b6d8f1a3c5e7b9d2f4a6c8e0b",
  "shadow_coverage_pct": 100.0,
  "shadow_window_hours": 72,
  "effective_from": "2026-04-21T18:00:00Z",
  "quorum_signatures": [
    {"signer_kid": "kid:eor_gov_a", "sig": "bls:0x7a4e2b8c"},
    {"signer_kid": "kid:eor_gov_b", "sig": "bls:0x1f3c9d6e"},
    {"signer_kid": "kid:eor_gov_c", "sig": "bls:0x8d5b7a0f"}
  ]
}
""",
            ),
            (
                "Workflow-UETR trace lookup (CLI)",
                "bash",
                """enterprise-orchestration search-uetr \\
    --workflow-uetr b7e1c3a2d5f80b6a9c4d7e2f5a8b1c4d6e9f \\
    --include-step-envelopes \\
    --include-tape-hash \\
    --report /var/evidence/eor/workflow-trace.json
""",
            ),
        ]

    def _diagnostics_interfaces() -> list[tuple[str, str, str]]:
        return [
            (
                "Stitch a UETR trace (gRPC)",
                "proto",
                """rpc StitchTrace(UetrRequest) returns (StitchedTrace);
rpc ClassifyTrace(StitchedTrace) returns (ClassificationReceipt);

message UetrRequest {
  string uetr = 1;                  // 36-char alphanumeric, no hyphens
  repeated string layers = 2;       // POSTING | RAIL | NOSTRO | RECONCILE | FINALITY
}

message StitchedTrace {
  string uetr = 1;
  repeated LayerFragment fragments = 2;
  string stitch_hash = 3;
  repeated string gap_markers = 4;  // explicit per-layer absence markers
}

message ClassificationReceipt {
  string uetr = 1;
  string code = 2;                  // e.g. RAIL_BREAK | FINALITY_STUCK | CLEAN
  double confidence = 3;
  string reviewer_kid = 4;
  bytes lick_seal = 5;
  string anchor_block = 6;
}
""",
            ),
            (
                "Regulator-disclosure pack request (JSON)",
                "json",
                """POST /v1/pdg/disclosure/pack
Authorization: Bearer <regulatory-gateway-token>

{
  "uetr": "5a1c9f2b4d7e08a3c6b5d2e8f1c3a7b9d4e6",
  "consumer": "sarb.npsd",
  "redaction_profile": "sarb.npsd.v2",
  "window_id": "kn-zar-za.2026-04-21.rtgs",
  "quorum_signatures": [
    {"signer_kid": "kid:pdg_gov_a", "sig": "bls:0x3c8a4e1b"},
    {"signer_kid": "kid:pdg_gov_b", "sig": "bls:0x9e7a2f6d"}
  ]
}
""",
            ),
            (
                "Diagnostics UETR lookup (CLI)",
                "bash",
                """paymentdiagnostics search-uetr \\
    --uetr 7d4e8c1b3a92e5f0d6c4a1b8e3f7d2c9a4b6 \\
    --stitch-layers POSTING,RAIL,NOSTRO,RECONCILE,FINALITY \\
    --include-classification \\
    --report /var/evidence/pdg/trace-report.json
""",
            ),
        ]

    def _reconciliation_interfaces() -> list[tuple[str, str, str]]:
        return [
            (
                "Ingest a per-layer obligation tape (gRPC)",
                "proto",
                """rpc IngestLayer(LayerTape) returns (IngestReceipt);
rpc CloseWindow(WindowRequest) returns (WindowCloseReceipt);

message LayerTape {
  string layer = 1;                 // POSTING | RAIL | NOSTRO | COUNTERPARTY | STATEMENT
  string corridor = 2;
  string window_id = 3;             // e.g. kn-zar-za.2026-04-21.rtgs
  repeated Obligation obligations = 4;
  string tape_hash = 5;             // chained from the previous tape hash
}

message WindowCloseReceipt {
  string window_id = 1;
  string merkle_root = 2;           // five-layer agreement root
  repeated BreakSummary breaks = 3;
  string anchor_block = 4;
  google.protobuf.Timestamp closed_at = 5;
}

message BreakSummary {
  string break_id = 1;
  string divergence_code = 2;       // e.g. RAIL_MINUS_POSTING | NOSTRO_DRIFT
  string owner_kid = 3;
  string status = 4;                // OPEN | HELD | CLOSED | QUARANTINED
}
""",
            ),
            (
                "Break force-close (JSON, quorum-signed)",
                "json",
                """POST /v1/prc/break/force-close
Authorization: Bearer <governance-quorum-token>

{
  "break_id": "brk_01HTAB9C2D3E4F5G6H7J8K9L0M",
  "window_id": "kn-zar-za.2026-04-21.rtgs",
  "uetr": "9c3a7e1b4d5f80a2c6b9d4e8f1c3a7b9d5e7",
  "rationale": "Counterparty confirmed late; divergence resolved via statement feed",
  "evidence_ref": "koreaudit://kn/prc/brk_01HTAB9C2D3E4F5G6H7J8K9L0M",
  "quorum_signatures": [
    {"signer_kid": "kid:prc_gov_a", "sig": "bls:0x4c8d2a7e"},
    {"signer_kid": "kid:prc_gov_b", "sig": "bls:0x7f1c9b3d"},
    {"signer_kid": "kid:prc_gov_c", "sig": "bls:0x2a5e8f4b"}
  ]
}
""",
            ),
            (
                "Reconciliation UETR lookup (CLI)",
                "bash",
                """paymentreconciliation search-uetr \\
    --uetr 9c3a7e1b4d5f80a2c6b9d4e8f1c3a7b9d5e7 \\
    --include-layer-tapes \\
    --include-break-history \\
    --report /var/evidence/prc/recon-trace.json
""",
            ),
        ]

    def _adapters_interfaces() -> list[tuple[str, str, str]]:
        return [
            (
                "Dispatch a canonical message (gRPC)",
                "proto",
                """rpc Dispatch(CanonicalMessage) returns (DispatchReceipt);
rpc IngestConfirmation(RailConfirmation) returns (IngestReceipt);

message CanonicalMessage {
  string uetr = 1;                  // 36-char alphanumeric
  string corridor = 2;
  string target_rail = 3;           // ACH | RTGS | FIX | FPML | ISO8583 | PASA
  Money amount = 4;
  Party debtor = 5;
  Party creditor = 6;
  google.protobuf.Struct details = 7;
  bytes lick_seal = 8;
}

message DispatchReceipt {
  string uetr = 1;
  string dialect_payload_hash = 2;  // rail-specific payload hash
  string adapter_id = 3;
  string session_id = 4;             // FIX / FpML session binding (optional)
  string anchor_block = 5;
  google.protobuf.Timestamp dispatched_at = 6;
}
""",
            ),
            (
                "Provision a new adapter channel (JSON, quorum-signed)",
                "json",
                """POST /v1/mra/channel/provision
Authorization: Bearer <governance-quorum-token>

{
  "adapter_id": "rtgs.samos.za.prod",
  "rail": "RTGS",
  "dialect": "iso20022.pacs.v11",
  "schedule": "SAMOS:08:00-17:00SAST",
  "mtls_fingerprint_sha256": "4f3c2a1b9d8e7f6a5c4b3d2e1f0a9b8c7d6e5f4a3b2c1d0e9f8a7b6c5d4e3f2a",
  "escalation": "sentinel://kn/rails/rtgs-samos",
  "effective_from": "2026-04-21T06:00:00Z",
  "quorum_signatures": [
    {"signer_kid": "kid:mra_gov_a", "sig": "bls:0x8a4e3c7d"},
    {"signer_kid": "kid:mra_gov_b", "sig": "bls:0x3f6c9d2e"},
    {"signer_kid": "kid:mra_gov_c", "sig": "bls:0x5b7a2e8f"}
  ]
}
""",
            ),
            (
                "Adapter UETR lookup (CLI)",
                "bash",
                """messagingrail-adapters search-uetr \\
    --uetr 4b6c2a9e1d3f70a5c8b4d6e9f2a1c3e5b7d9 \\
    --include-dialect-payload \\
    --include-confirmations \\
    --report /var/evidence/mra/adapter-trace.json
""",
            ),
        ]

    def _rails_interfaces() -> list[tuple[str, str, str]]:
        return [
            (
                "Admit a rail into the registry (gRPC)",
                "proto",
                """rpc AdmitRail(RailProvisioning) returns (RailAdmissionReceipt);
rpc Route(DispatchRequest) returns (RoutingReceipt);
rpc GetPosture(RailId) returns (RailPosture);

message RailProvisioning {
  string rail_id = 1;               // e.g. rtgs.samos.za | ach.pasa.za
  string dialect = 2;
  string cutoff_clock = 3;
  repeated string adapter_bindings = 4;
  string escalation = 5;
  repeated Signature quorum_signatures = 6;
}

message DispatchRequest {
  string uetr = 1;
  string corridor = 2;
  string target_rail = 3;
  repeated Leg legs = 4;            // atomic fan-out legs
  string initiator_kid = 5;
}

message RailPosture {
  string rail_id = 1;
  string state = 2;                 // OPEN | DEGRADED | FROZEN | QUARANTINED
  google.protobuf.Timestamp since = 3;
  string last_anchor_block = 4;
}
""",
            ),
            (
                "Corridor-scope envelope update (JSON, quorum-signed)",
                "json",
                """POST /v1/rails/corridor/scope
Authorization: Bearer <governance-quorum-token>

{
  "corridor": "kn-zar-za",
  "admitted_rails": ["rtgs.samos.za", "ach.pasa.za", "card.visa.za"],
  "persona_scope": ["kid:treasury", "kid:ops", "kid:sa.payments"],
  "effective_from": "2026-04-21T06:00:00Z",
  "quorum_signatures": [
    {"signer_kid": "kid:rails_gov_a", "sig": "bls:0x2c8f4a7e"},
    {"signer_kid": "kid:rails_gov_b", "sig": "bls:0x6d9a3b1c"},
    {"signer_kid": "kid:rails_gov_c", "sig": "bls:0x4e7f2a9d"}
  ]
}
""",
            ),
            (
                "Rails UETR lookup (CLI)",
                "bash",
                """rails search-uetr \\
    --uetr 6a4c9f2b8d1e30a7c5b9d4e2f1c3a7b8d5e6 \\
    --include-leg-envelopes \\
    --include-posture-snapshots \\
    --report /var/evidence/rails/dispatch-trace.json
""",
            ),
        ]

    def _korechain_interfaces() -> list[tuple[str, str, str]]:
        return [
            (
                "Submit an envelope to the anchor queue (gRPC)",
                "proto",
                """rpc SubmitEnvelope(EvidenceEnvelope) returns (SubmitReceipt);
rpc GetInclusionProof(EnvelopeId) returns (TripleInclusionProof);

message EvidenceEnvelope {
  string envelope_id = 1;           // 36-char alphanumeric
  string source_module = 2;         // e.g. paymentfinality | sovereignescrow
  bytes payload_hash = 3;           // SHA-256 of the source envelope payload
  bytes lick_seal = 4;              // HMAC-SHA256 LICK seal
  string corridor = 5;
  google.protobuf.Timestamp emitted_at = 6;
}

message TripleInclusionProof {
  string envelope_id = 1;
  ChainInclusion korechain = 2;
  ChainInclusion bitcoin = 3;
  ChainInclusion ethereum = 4;
  string status = 5;                // COMPLETE | PENDING_TRIPLE | REANCHORING
}

message ChainInclusion {
  string chain = 1;                 // KORECHAIN | BITCOIN | ETHEREUM
  string block_hash = 2;
  uint64 block_height = 3;
  repeated bytes merkle_path = 4;
  string anchor_tx_id = 5;
}
""",
            ),
            (
                "Validator-set rotation (JSON, quorum-signed)",
                "json",
                """POST /v1/kco/validators/rotate
Authorization: Bearer <governance-quorum-token>

{
  "cohort": "kco.validator.cohort.2026-Q2",
  "outgoing_validators": ["kid:kco_val_2025_a", "kid:kco_val_2025_b"],
  "incoming_validators": ["kid:kco_val_2026_a", "kid:kco_val_2026_b", "kid:kco_val_2026_c"],
  "threshold": 5,
  "total_validators": 7,
  "effective_from": "2026-04-22T00:00:00Z",
  "quorum_signatures": [
    {"signer_kid": "kid:kco_gov_a", "sig": "bls:0x7f2c8a4e"},
    {"signer_kid": "kid:kco_gov_b", "sig": "bls:0x4a9d3e7b"},
    {"signer_kid": "kid:kco_gov_c", "sig": "bls:0x1c6f8b2d"}
  ]
}
""",
            ),
            (
                "Envelope-to-triple inclusion-proof lookup (CLI)",
                "bash",
                """korechain-orchestration inclusion-proof \\
    --envelope-id f3c8a4e1b7d2090a5c6b3d8e1f4a7c9b2d5e \\
    --chains KORECHAIN,BITCOIN,ETHEREUM \\
    --verify-public-chains \\
    --report /var/evidence/kco/inclusion-proof.json
""",
            ),
        ]

    return {
        "korevirtualcardmanager": _card_interfaces(),
        "enterprise-orchestration": _enterprise_interfaces(),
        "paymentdiagnostics": _diagnostics_interfaces(),
        "paymentreconciliation": _reconciliation_interfaces(),
        "messagingrail-adapters": _adapters_interfaces(),
        "rails": _rails_interfaces(),
        "korechain-orchestration": _korechain_interfaces(),
    }


def _build_adjacency() -> dict[str, dict[str, list[tuple[str, str]]]]:
    """Hand-authored upstream / downstream for every slug (so the adjacency
    reads as a sovereign map rather than a copy of the integrations list)."""

    return {
        "korevirtualcardmanager": {
            "upstream": [
                ("koreid", "Cardholder / service-identity binding"),
                ("korevault", "HSM-bound key custody for TokenMinter"),
                ("cardtokenvault", "PAN custody boundary"),
                ("corridormanagement", "Corridor quota + persona scope"),
                ("sentinel", "Freeze signal ingress"),
            ],
            "downstream": [
                ("korecardorchestrator", "Card-network routing"),
                ("korecardgateway", "Acquirer-side gateway"),
                ("cardprocessor", "Authorisation clearing"),
                ("koreledger", "Per-card spend posting"),
                ("paymentfinality", "Authorisation finality crystallisation"),
                ("koreaudit", "Evidence retention"),
                ("korechain", "Lifecycle + envelope anchor"),
            ],
        },
        "enterprise-orchestration": {
            "upstream": [
                ("koreid", "Initiator + executor identity"),
                ("lick", "Step-envelope sealing"),
                ("corridormanagement", "Corridor scope"),
                ("koreorchestrator", "Primary orchestration fabric binding"),
                ("sentinel", "Workflow-incident ingress"),
            ],
            "downstream": [
                ("rails", "Rail dispatch step"),
                ("messagingrail-adapters", "Adapter dispatch step"),
                ("koreledger", "Posting steps"),
                ("paymentfinality", "Finality-coupled workflows"),
                ("korechain-orchestration", "Anchor dispatch"),
                ("koreaudit", "Evidence retention"),
                ("omniview", "Workflow posture dashboards"),
            ],
        },
        "paymentdiagnostics": {
            "upstream": [
                ("koreledger", "Posting layer read"),
                ("railsync", "Rail layer read"),
                ("nostromanagement", "Nostro layer read"),
                ("paymentreconciliation", "Reconciliation layer read"),
                ("paymentfinality", "Finality layer read"),
                ("koreid", "Reviewer identity"),
                ("lick", "Classification-receipt sealing"),
            ],
            "downstream": [
                ("sentinel", "Triage incident binding"),
                ("koreaudit", "Classification evidence retention"),
                ("korechain", "Classification + disclosure anchor"),
                ("regulatorygateway", "Regulator-disclosure channel"),
                ("omniview", "Diagnostics dashboards"),
            ],
        },
        "paymentreconciliation": {
            "upstream": [
                ("koreledger", "Posting layer feed"),
                ("railsync", "Rail layer feed"),
                ("nostromanagement", "Nostro layer feed"),
                ("settlementclearing", "Clearing cycle feed"),
                ("koreid", "Layer-signer identity"),
                ("lick", "Tape / root sealing"),
            ],
            "downstream": [
                ("paymentfinality", "Finality crystallisation coupling"),
                ("korereconcile", "Break workflow support"),
                ("koreaudit", "Disclosure-pack retention"),
                ("korechain", "Tape + root + break anchor"),
                ("regulatorygateway", "Window-close disclosure"),
                ("sentinel", "Break escalation"),
                ("omniview", "Reconciliation dashboards"),
            ],
        },
        "messagingrail-adapters": {
            "upstream": [
                ("rails", "Dispatch orchestrator"),
                ("koreledger", "Canonical message derivation"),
                ("koreiso20022", "ISO dialect library"),
                ("koreid", "Adapter service identity"),
                ("lick", "Submission-envelope sealing"),
                ("corridormanagement", "Corridor scope"),
            ],
            "downstream": [
                ("railsync", "Rail-layer UV plane"),
                ("nostromanagement", "Nostro binding on settlement"),
                ("paymentfinality", "Rail-confirmation finality coupling"),
                ("paymentreconciliation", "Per-layer tape contribution"),
                ("sentinel", "Adapter-incident escalation"),
                ("korechain", "Submission-envelope anchor"),
                ("omniview", "Per-rail posture dashboards"),
            ],
        },
        "rails": {
            "upstream": [
                ("koreid", "Initiator identity"),
                ("corridormanagement", "Corridor scope"),
                ("lick", "Dispatch-envelope sealing"),
                ("koreorchestrator", "Primary orchestration binding"),
                ("enterprise-orchestration", "Workflow-scoped dispatch"),
            ],
            "downstream": [
                (
                    "messagingrail-adapters",
                    "Adapter binding for dialect crystallisation",
                ),
                ("koreledger", "Dispatch-tied posting"),
                ("railsync", "UV plane"),
                ("paymentfinality", "Downstream finality crystallisation"),
                ("paymentreconciliation", "Layer tape contribution"),
                ("sentinel", "Posture escalation"),
                ("korechain", "Dispatch + posture anchor"),
                ("omniview", "Rail posture dashboards"),
            ],
        },
        "korechain-orchestration": {
            "upstream": [
                ("koreledger", "Evidence envelopes"),
                ("paymentfinality", "Crystallisation envelopes"),
                ("sovereignescrow", "Lifecycle envelopes"),
                ("settlementclearing", "Cycle envelopes"),
                ("koreoracle", "Publication envelopes"),
                ("lick", "Per-envelope sealing"),
                ("koreid", "Source-module attestation"),
                ("enterprise-orchestration", "Workflow-tape envelopes"),
            ],
            "downstream": [
                ("korechain", "Sovereign-L1 anchoring"),
                ("koreaudit", "Triple-inclusion-proof retention"),
                ("sentinel", "Reorg / loss escalation"),
                ("regulatorygateway", "Auditor triple-proof surface"),
                ("omniview", "Anchoring pipeline dashboards"),
            ],
        },
    }


def _build_deployment() -> dict[str, dict[str, str]]:
    return {
        slug: {
            "target": f"AKS cluster `akskoreneet` — {slug} namespace",
            "namespace": f"{slug}-prod",
            "runtime": seed["runtime"],
            "image": f"kmsacr.azurecr.io/{slug}:v1.0.0-g{seed['hex']}",
            "replicas": seed["replicas"],
            "resources": seed["resources"],
        }
        for slug, seed in _SEEDS_W10.items()
    }


def _build_risk_register() -> dict[str, list[tuple[str, str, str, str]]]:
    return {slug: list(seed["risks"]) for slug, seed in _SEEDS_W10.items()}


def _build_references() -> dict[str, list[str]]:
    return {slug: list(seed["references"]) for slug, seed in _SEEDS_W10.items()}


# ---------------------------------------------------------------------------
# Exported dicts (consumed by expand.py and build_pdfs.py)
# ---------------------------------------------------------------------------

ARCHITECTURE_W10 = _build_architecture()
SECURITY_W10 = _build_security()
OPERATIONS_W10 = _build_operations()
INTERFACES_W10 = _build_interfaces()
ADJACENCY_W10 = _build_adjacency()
DEPLOYMENT_W10 = _build_deployment()
RISK_REGISTER_W10 = _build_risk_register()
REFERENCES_W10 = _build_references()


__all__ = [
    "MODULES_W10",
    "ORDER_W10",
    "DOCTRINE_W10",
    "ARCHITECTURE_W10",
    "SECURITY_W10",
    "OPERATIONS_W10",
    "INTERFACES_W10",
    "ADJACENCY_W10",
    "DEPLOYMENT_W10",
    "RISK_REGISTER_W10",
    "REFERENCES_W10",
]
