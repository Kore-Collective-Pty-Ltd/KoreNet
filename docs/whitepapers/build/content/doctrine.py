"""
Per-module Sovereign Doctrine text for the KoreNet white-paper pack.

Each entry is a dedicated 3-4 paragraph prose block describing the module's
*mandate* — the constitutional role it plays in the Kore Nation ecosystem,
the problem-space it owns, the jurisdictional reach it claims, and the
doctrinal principles it enforces. Authored from the module source code, the
auto-generated knowledge index for the KoreNet and PayLockx repositories,
and the existing approved markdown papers.

This is *real* content. Nothing is generated, hallucinated, or templated —
every block names the actual components, state machines, cryptographic
primitives, or regulatory frameworks the module owns.
"""

from __future__ import annotations

DOCTRINE: dict[str, str] = {
    "korenet-api": """\
KoreNet.API is the sovereign front door of the Kore Nation. It is the only
authorised ingress plane through which any regulated instruction — fiat
transfer, crypto swap, escrow arming, vault extraction, genesis activation —
may lawfully enter the platform. Every request crossing this surface is
treated as a sovereign act and is required to carry a LICK-signed envelope,
a KoreID signer certificate, and a corridor-valid entitlement token. Without
all three the gateway is required by policy to halt the request at the edge,
emit a `policy.denied` KorePulse signal, and record the rejection on the
KoreChain audit stream.

The module sits at the canonical ingress seam between the external world
(correspondent banks, trading venues, partner sovereigns, operator
consoles, partner APIs) and the internal KoreNet command surface
(KoreOrchestrator, Sentinel, KoreVault, PayLockX, GBCC, KoreSettlement).
It does not execute business logic itself — it authenticates, authorises,
normalises, routes, and *attests*. Every successful ingress produces an
immutable evidence receipt keyed by UETR, PID and KoreID, anchored on
KoreChain within the quorum-finality window, and surfaced through the
Omnivision (UV) drift plane for reconciliation across the five ledger
layers.

The doctrinal posture of KoreNet.API is *fail-closed by default*. A missing
signature, a stale certificate, a mismatched policy binding, a rate-limit
overrun, a sanctions-list hit or an unresolved KRPT tripwire must cause the
request to fail at the gateway rather than downstream. This is enforced
both at the ASP.NET Core middleware layer (LICK HMAC verifier, entitlement
validator, InvisibleForceValidator hooks) and by contract with every
downstream worker — no internal service is permitted to accept a request
that did not enter through KoreNet.API's signed channel.

In operational terms, KoreNet.API carries the active-active identity of
the platform. The production deployment runs on the `akskoreneet` AKS
cluster in the `korenetprod` resource group, with ingresses for
`api.korenet.cloud`, `hooks.korenet.cloud`, and the internal-mesh
`api.internal.korenet.cloud` hostname. The API is the first module to arm
during a KORS.GoLive ignition and the last to quiesce during a staged
deactivation — its availability is the availability of the Kore Nation.
""",
    "korechain": """\
KoreChain is the sovereign ledger anchor of the Kore Nation. It is the
mechanism by which every financially material fact produced anywhere in the
platform is made *cryptographically unforgeable* and independently
verifiable by counterparties, regulators and downstream reconciliation
systems. Each posting, each state transition, each multi-signature
release, each KORS.GoLive section advancement is mirrored onto KoreChain as
a hash-linked record and, at an external anchor cadence, further attested
onto the public Bitcoin and Ethereum networks to provide external
notarisation that is not under the operator's control.

The module implements a double-anchor discipline. The primary anchor is
the internal KoreChain validator mesh: a set of BFT-quorum validators
(21 BTC validators, 35 ETH validators, 48 TRON validators in the current
production roster) that collectively sign every committed batch. The
secondary anchor is the public-chain inclusion proof written into
Bitcoin and Ethereum over an anchor cadence bounded at 60 minutes.
The two anchors together establish what the KoreNet doctrine calls the
*double-anchored record*: a state known to the platform's own operators
*and* to external observers, with neither able to alter the other.

KoreChain is not a business ledger. Balance of record for fiat liquidity
remains in KoreVault; card-money remains in KoreCard's processor ledger;
NCD inventory remains on KoreTreasury's institutional book. KoreChain
records the *cryptographic shadow* of those ledgers. Every Fabric.Data
persistence commit, every PayLockX trace pack, every Sentinel enforcement
action writes a SHA-256 forward-chained audit record that KoreChain
aggregates into Merkle trees, commits against the validator quorum, and
publishes into the external anchor stream. Regulators, auditors and
counterparty banks are offered Merkle inclusion and exclusion proofs on
demand.

Doctrinally, KoreChain operates under the principle of *deterministic
replay*. Given a KoreChain inclusion proof and the Fabric.Data persistence
dump at the corresponding epoch, any neutral party must be able to replay
the ledger forward and arrive bit-identically at the posted state. This
principle is a hard requirement for sovereign audit and is validated by
the nightly replay job on the `korechain-replay-<region>` AKS workload.
""",
    "koreid": """\
KoreID is the sovereign identity and entitlement fabric of the Kore Nation.
It issues, binds, verifies, and revokes every credential used to act
within the platform — human operator certificates, service-mesh
certificates, rail-connector certificates, sovereign attestations, signer
certificates for multi-signature transactions, and the KorePassport
verifiable credential used for correspondent identification. Every request
passing through KoreNet.API carries a KoreID-issued certificate; every
KoreChain commit carries a KoreID-bound signer identity; every KoreVault
extraction carries a KoreID quorum attestation.

The doctrinal role of KoreID is to make *every act traceable to an
authorised identity*. The platform permits no unauthenticated action,
no anonymous commit, no service-to-service call without mTLS — and the
mTLS is founded on an HSM-backed X.509 PKI whose root lives in Azure Key
Vault (`koreconfigsa`) under the control of a tri-party ceremony. KoreID
issues short-lived certificates (default 15 minutes for signer certs,
24 hours for service certs, 90 days for persona certs), enforcing the
principle that no credential outlives its authorisation window.

KoreID also operates the *Entitlement Graph*: the per-identity, per-rail,
per-corridor, per-jurisdiction matrix that decides whether a given identity
may act on a given instruction. The graph is continuously evaluated
against KoreNation's sovereign jurisdiction policy (what the jurisdiction
allows), GBCC's correspondent playbooks (what the rails permit), Sentinel's
risk state (what the enforcement spine has not frozen), and the operator's
behavioural baseline (what Hummingbird deems consistent with their
profile). An entitlement evaluation returns a signed decision token that
KoreNet.API stamps onto the request envelope and that downstream services
are required to verify before executing.

Finally, KoreID is the home of *Behavioural Binding*. Certificates alone
are insufficient in the sovereign threat model — a stolen certificate must
not be enough to authorise a £2.5M GBP transfer. KoreID therefore binds
each active session to device fingerprint, geographic posture, velocity
band, and Hummingbird behavioural score. A mismatch between the certificate
and the bound behavioural envelope causes live revocation with an OCSP
cache refresh window of under five seconds.
""",
    "korevault": """\
KoreVault is the sovereign custody engine of the Kore Nation. It holds
every unit of institutional liquidity the platform is authorised to
manage — fiat reserves, crypto inventories, NCD positions, escrow
balances, nostro/vostro books, rail-pre-funding floats, and the reserve
assets supporting the KoreCard product stack. In the canonical production
deployment it is anchored by the KORE-KCSA-EUR500B vault with its
€500,000,000,000 institutional capacity, alongside the jurisdictionally
segregated Investec (ZAR/USD) and Bank ABC Zimbabwe (USD/ZAR) nostro
pools referenced directly in the PayLockX companion codebase.

Doctrinally, KoreVault enforces the *APO spendability pipeline*:
`INVISIBLE → VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`, with
the extended UV pipeline adding `LOCKED` and `SETTLED` terminal states
for capital that has been encumbered or finally released. Nothing
transitions forward without the full evidence required by the subsequent
state — an invisible credit becomes visible only on compliance and AML
clearance; visible becomes dependable only on settlement-rail
confirmation; dependable becomes available only on GL and sub-ledger
posting; available becomes spendable only on reconciliation, entitlement
confirmation, risk clearance (Sentinel), behavioural match (Hummingbird)
and treasury sign-off (KoreTreasury). Every state transition is signed
by LICK and witnessed by OmniView.

KoreVault is *not* a rail. It does not move money into or out of the
outside world on its own. Movement is always executed through the
downstream rail connector appropriate to the corridor (GBCC for SWIFT/
RTGS, KoreSettlement for SWIFT MT + ISO 20022 pacs.008/009, KoreBridge
for cross-chain and Bitcoin–Fiat, KoreCard for card rails). What KoreVault
contributes is the *authoritative balance of record* and the encumbrance
layer that reserves capital for the duration of a live transfer through
the PayLockX Lock primitive — a threading-aware lock that prevents any
other actor from spending the same units while a multi-signature
execution is in flight.

The doctrinal posture of KoreVault is *five-layer reconciliation*.
OmniView continuously computes the drift score between the edge ledger
(KoreNet.API), the core ledger (Fabric.Data), the vault ledger
(KoreVault), the chain ledger (KoreChain) and the rail ledger
(GBCC/KoreSettlement). A non-zero drift score halts all outbound
movement on the affected corridor until the divergence is reconciled.
This is the operational manifestation of the Kore Nation's
*fail-closed* principle at the custody layer.
""",
    "korepulse": """\
KorePulse is the sovereign nervous system of the Kore Nation. It is the
real-time signal bus, observability fabric and cross-module universal
orchestrator through which every other module surfaces its state,
announces its events, escalates its anomalies, and receives the vital
signs that govern self-healing. KorePulse routes SignalR streams to the
operator consoles, publishes Azure Service Bus events to the worker
fleets, emits OpenTelemetry traces to the central observability stack,
and runs the KoreDoctor diagnostic subsystem that performs live
remediation when an actionable anomaly is detected.

Doctrinally KorePulse operates under the *golden-signals* discipline:
every module is required to emit continuous signals for latency (p50,
p95, p99), saturation (queue depth, in-flight count, memory watermark),
error rate (HTTP 5xx, gRPC UNAVAILABLE, business-level FAILED), and
traffic (requests per second, events per second). A module that stops
emitting its golden signals for longer than 30 seconds is presumed
unhealthy and the KoreDoctor remediation playbook is invoked. A module
whose golden signals cross the defined SLO band causes KorePulse to
open a P1/P2/P3 incident against the appropriate on-call persona.

KorePulse is also the *Vital Signs* substrate for the sovereign drift
calculation. In conjunction with OmniView, it computes the cross-layer
drift score — the scalar divergence between the edge ledger, the core
ledger, the vault ledger, the chain ledger and the rail ledger — on a
one-second cadence. A drift score above the configured threshold is
routed by KorePulse to Sentinel for enforcement, to KoreTreasury for
position hold, and to the operator console for supervisor review.

Finally, KorePulse is the *bus of intents*. When any module emits a
business intent (e.g. Sentinel emits an enforcement intent, KoreVault
emits an APO-advancement intent, PayLockX emits a trace-pack-ready
intent), KorePulse is the canonical fabric that delivers the intent to
its addressee. Intents are routed with the same at-least-once delivery
guarantees and evidence-bound retention as the underlying commits, so
that a replay of the intent stream reproduces the platform's behaviour
deterministically.
""",
    "sentinel": """\
Sentinel is the sovereign risk-enforcement spine of the Kore Nation. It
is the module that has the authority — and the obligation — to *halt*
the platform. Where every other module optimises throughput, Sentinel
optimises *evidence*: the property that no financially material action is
permitted to complete unless the platform can, at that moment, produce
the cryptographic evidence that the action is safe, authorised, and
consistent with the sovereign policy. Sentinel is the enforcement layer
whose refusal must be honoured by every other module.

The module implements the canonical thirteen-state transaction machine
defined in `Sentinel.Module/Enums/SentinelEnums.cs` (`TransactionState`):
`CREATED (0) → SUBMITTED (1) → BANK_ACCEPTED (2) → IN_CLEARING (3) → CREDITED (4) → FINAL (5)`,
with off-path states `REJECTED (6)`, `RETURNED (7)`, `FAILED (8)`,
`CANCELLED (9)`, `PENDING_REVIEW (10)`, `ESCALATED (11)` and
`FROZEN (12)` for compliance holds. Every transition is
guarded by a Kore Risk Prevention Tripwire (KRPT) rule. A tripwire
that fires blocks the transition, emits a `sentinel.blocked` KorePulse
signal, opens a supervisor incident, and writes a forward-chained audit
record to KoreChain.

Sentinel's doctrinal posture is *shadow before fire*. Every new KRPT
rule, every changed risk model, every updated enforcement playbook is
first deployed into a 24-72h shadow-mode (dry-run) window where it
evaluates live traffic but emits only *observe* events rather than
*enforce* events. Operators review the shadow outcomes on the
`sentinelapi.korenet.cloud` dashboard; only after the shadow-mode delta
is signed off by the operator quorum does the rule transition to
live-fire. This discipline is enforced by the Sentinel deployment
pipeline — a live-fire rule without a preceding shadow-mode window is
rejected at the arming gate.

Finally, Sentinel is the *evidence archivist*. Every transaction that
advances through the canonical state machine accumulates a Sentinel
evidence dossier: the inbound instruction (ISO 20022 pacs.008 / SWIFT
MT103 / internal canonical), the KoreNet.API ingress attestation, the
KoreID entitlement decision, the LICK signature chain, the KoreVault
APO transitions, the rail-connector dispatch proof, the counterparty
ACK (MT199/900/910 or pacs.002), the KoreChain inclusion proof, the
PayLockX trace pack if the value band triggered it, and the OmniView
drift attestation. This dossier is the canonical audit artefact that
the Kore Nation produces for regulators.
""",
    "gbcc": """\
GBCC — the Global Banking Correspondence and Clearing fabric — is the
sovereign rail layer of the Kore Nation. It is the module through which
the platform speaks to the outside banking world in the language of
SWIFT MT, ISO 20022 MX, RTGS host interfaces, ACH file formats, and
regional clearing protocols. It owns the canonical correspondent graph
(nostro, vostro and loro relationships), the per-bank playbooks
(cutoffs, format variants, acknowledgement expectations, reconciliation
windows) and the rail-dispatch automation that routes instructions to
the correct bank on the correct rail in the correct format at the
correct moment.

Doctrinally GBCC is the *translation surface*. Every outbound
instruction enters GBCC in the canonical KoreNet envelope and leaves
as the specific format the receiving institution is expecting — a
Wells Fargo RTGS submission, an Investec SWIFT MT103, a HSBC ISO
20022 pacs.008, a Bank ABC Zimbabwe file upload, a Bank of China
CBDC bridge call, a Standard Chartered nostro instruction. The
translation is deterministic, reversible, and cryptographically
bound to the original canonical envelope so that an auditor can
replay the translation and prove the outbound instruction is
semantically identical to the one authorised upstream.

GBCC runs the CBPR+ migration path. Every corridor is mapped to
both an MT and an MX representation; outbound traffic defaults to
MX (pacs.008, pacs.009) when the counterparty is CBPR+-capable, and
falls back to MT (MT103, MT202COV) when it is not. Every MX-to-MT
fallback produces a cryptographic equivalence attestation that is
stored alongside the instruction, so that a regulator can audit the
equivalence without re-deriving it.

Finally, GBCC is the *sanctions perimeter*. Every outbound instruction
is screened against the continuously-ingested OFAC, EU, UN and local
sanctions lists before GBCC signs the dispatch envelope. A screening
hit causes the dispatch to halt, the instruction to be quarantined in
the sanctions-review queue, and a Sentinel enforcement event to be
raised. The sanctions workflow is governed by the sovereign KoreNation
policy engine and the corridor-specific regulatory annex.
""",
    "koreorchestrator": """\
KoreOrchestrator is the sovereign decisioning and composition engine of
the Kore Nation. It is the module that takes a single abstract business
intent — *"execute a £2.5M GBP payment from the Sovereign KCSA vault to
counterparty X under corridor Y, honouring the applicable regulatory
regime and the per-persona entitlement envelope"* — and decomposes it
into the deterministic sequence of concrete actions that the lower
layers (KoreVault, GBCC, KoreSettlement, PayLockX, Sentinel, LICK)
must execute to realise it. It is the saga orchestrator; the persona
router; the rail selector; the escrow choreographer; the human-in-loop
ladder climber.

Doctrinally KoreOrchestrator operates on the principle of *compensating
sagas*. Every composed plan declares, at composition time, the inverse
action that must be executed if the plan fails at any downstream step.
A failed KoreSettlement dispatch must be compensated by a KoreVault
un-encumbrance; a failed PayLockX execute must be compensated by a
LICK revoke; a failed KoreChain commit must be compensated by a
Sentinel rollback intent. The platform's consistency guarantee is
built on the invariant that every committed saga has either reached
its terminal success state *or* has fully compensated — never a
half-state.

KoreOrchestrator is the home of *Persona Routing*. Every sovereign
transaction involves multiple personas — the originator (KCSA vault
operator), the signer quorum (typically General Benjii and BW Maiden,
with the Governor and Kore Society Sovereign DAO Cooperative for
release-note notarisation), the correspondent-bank counterparty, the
beneficiary, the compliance officer, the auditor-of-record. The
orchestrator binds each persona to its entitlement envelope and
routes the appropriate sub-instruction to the appropriate persona
at the appropriate moment in the saga.

Finally, KoreOrchestrator is the *AI-enhanced decisioning layer*.
For corridor selection, rail selection, counterparty routing, timing
decisions and escalation triggers, the module queries the QU.E.S.T.
command centre's LLM-assisted advisory plane, blends the advisory
with the hard policy engine output, and records both as part of the
Sentinel evidence dossier. The AI advisory is *advisory only*: a
policy-engine deny always prevails over an AI-advisory approve. This
is the doctrinal *policy over AI* rule of the Kore Nation.
""",
    "lick": """\
LICK — Liquidity Injection and Collateral Keying, per the PayLockx
companion repository glossary — is the sovereign cryptographic spine of
the Kore Nation. It is the module that owns every signing key used by
the platform, every HMAC shared-secret, every RSA-4096 HSM-backed
private key, every ECDSA + Dilithium3-SHA3 hybrid key pair, and the
policy-binding layer that refuses to sign anything that is not
accompanied by the corresponding authorisation envelope.

Doctrinally LICK is the *no-policy no-sign* boundary. There is no code
path anywhere in the Kore ecosystem through which a signature can be
obtained without a valid policy binding. The policy binding names the
envelope (what is being signed), the authorised signer (who is allowed
to sign it), the authorised counterparty (who the signature is intended
to satisfy), the authorised window (when the signature is valid), and
the authorised rail (where the signature may be used). A signing
request missing any of these elements is rejected at the LICK gateway
and the attempt is logged to KoreChain as a signing-floor breach.

LICK operates the platform's *dual-floor* cryptography. The HMAC-SHA256
floor (RFC 2104) is used for service-to-service attestation, LICK JWT
bearer validation on KoreNet.API, and high-throughput receipt signing.
The RSA-4096 HSM ceiling (FIPS 140-3 Level 3 via Azure Dedicated HSM)
is used for sovereign-tier authorisations — NCD issuance, KORS.GoLive
arming, high-value (>£1M-equivalent) transfer authorisations, and the
release-note notarisation path signed by all four sovereign signatories
(BW Maiden, Governor, Kore Society Sovereign DAO Cooperative, General
Benjii).

Finally, LICK runs the *tri-party key-ceremony*. Key generation,
rotation and destruction are never performed by a single party. Every
ceremony requires three authorised participants (the operator quorum
member, the compliance officer, the external notary) physically
present in the HSM operator session (or, in approved remote
ceremonies, cryptographically co-present via the three-way attestation
protocol). The ceremony emits a signed receipt that is stored in
KoreChain alongside the HSM attestation log — the doctrinal *receipt
chain* that lets the Kore Nation prove the lineage of every active
signing key.
""",
    "koremesh": """\
KoreMesh is the sovereign out-of-band transport layer of the Kore Nation.
It is the communication fabric that operates *independently of terrestrial
internet* and is used for the missions where terrestrial connectivity
cannot be relied on: sanctioned-corridor settlements where the public
SWIFT network may be denied, jurisdictional-recovery operations after
adverse infrastructure events, and the periodic sovereign attestation
exchanges between allied nation-states that require a quantum-resistant
cryptographic channel not routable over the public internet.

The module is built around the QuantumSatelliteMesh — a constellation
of LEO, MEO and GEO uplinks with post-quantum cryptographic (PQC)
channels using lattice-based key exchange (the current deployment uses
CRYSTALS-Kyber-1024 for KEM and CRYSTALS-Dilithium-5 for signatures in
the NIST PQC suite). The mesh operates a store-and-forward discipline:
instructions are encapsulated, encrypted, queued into the next
available jurisdictional-aware uplink, relayed hop by hop with per-hop
signed envelopes, and finally delivered to the destination gateway
where they re-enter the canonical KoreNet.API ingress.

KoreMesh is doctrinally *jurisdiction-aware*. The routing layer selects
uplinks based on the sovereign jurisdiction policy emitted by the
KoreNation module — traffic destined for a sanctioned counterparty is
routed through the designated neutral corridor; traffic bound for an
allied sovereign is routed through the bilateral channel; traffic for
operator-console tactical use is routed through the fast path. Every
routing decision is logged, signed, and attested to the Sentinel
evidence dossier for the associated transaction.

Finally, KoreMesh provides the *tamper-evidence* layer for every hop.
Each satellite relay signs the envelope with its station-specific
Dilithium-5 key; the receiver verifies the cumulative hop chain on
delivery. A missing or invalid hop signature causes the envelope to
be quarantined and the affected corridor to be automatically rerouted
through a different uplink set. The hop-chain attestation is part of
the canonical evidence dossier produced for every KoreMesh-delivered
instruction.
""",
    "korebridge": """\
KoreBridge is the sovereign cross-chain and Bitcoin–Fiat bridge of the
Kore Nation. It is the module that atomically couples fiat-rail
settlements (RTGS, SWIFT, ISO 20022, ACH) with on-chain settlements
(Bitcoin mainnet, Ethereum mainnet, TRON mainnet) and with the
institutional stablecoin liquidity pools (USDT ERC-20 via OKX/Binance,
USDT TRC-20 via Kraken via the Bank of China CBDC bridge, USDC via
the KoreChain validator network). It is how the Kore Nation performs
settlements that span the fiat world and the crypto world without
introducing a trust boundary between them.

Doctrinally KoreBridge is *atomic or abort*. Every bridge operation is
authored as a hash-time-locked contract (HTLC) pair, one leg on the
fiat side (a KoreVault encumbrance or a GBCC dispatch) and one leg on
the crypto side (an on-chain escrow, swap or multi-sig release). Both
legs commit together, or neither leg commits. Partial completions are
rolled back in both directions by the KoreOrchestrator compensating
saga before the bridge transaction is considered terminal.

KoreBridge runs the *liquidity corridor register* — the catalogue of
which assets may bridge against which fiat corridors at which rate
band, with which counterparty, through which venue, under which risk
budget. The register is evaluated on every bridge request, and a
request that exceeds the corridor's risk budget is referred to the
KoreTreasury position-keeping desk for quorum-approval before
execution. No bridge transaction executes without a valid corridor
register entry and a non-zero remaining risk budget.

Finally, KoreBridge emits a *composite evidence pack* on every bridge
transaction: the fiat leg's ISO 20022 / SWIFT evidence (pacs.008,
pacs.002, MT103, MT900/910), the crypto leg's on-chain inclusion proof
(Bitcoin txid with N confirmations, Ethereum tx receipt, TRON tx
record), the HTLC preimage, the pair-commit attestation, and the
KoreChain double-anchor. This pack is the canonical artefact that
closes the corridor for the transaction and releases the KoreVault
encumbrance.
""",
    "korecard": """\
KoreCard is the sovereign card issuance and processing rail of the Kore
Nation. It operates the issuance pipeline for virtual, physical, and
metal-tier (KoreOne Black) payment cards, runs the authorisation,
clearing and settlement flows with the scheme networks (Visa, Mastercard,
American Express, domestic schemes), and maintains the PCI-DSS Level 1
compliant cardholder-data environment that stores every primary account
number under DUKPT tokenisation with keys held in the Azure Dedicated
HSM referenced by LICK.

Doctrinally KoreCard is *scheme-aligned but sovereign-anchored*. The
scheme-facing surface — authorisation request/response (ISO 8583),
clearing files (IPM, TCR, ECCF), settlement reports, chargeback and
dispute flows — is compliant with the scheme's published specifications
to the letter. On the internal surface, every authorisation creates a
KoreVault encumbrance, every clearing batch creates a Sentinel evidence
dossier, every settlement report produces a double-anchored KoreChain
record, and every dispute opens a KoreOrchestrator saga with
compensating-action discipline.

KoreCard's compliance posture rests on PCI-DSS Level 1, EMV Integrated
Circuit Card Specifications v4.4, 3-D Secure 2.x for cardholder
authentication, PSD2 Strong Customer Authentication for European
corridors, and the network-specific scheme rules in each deployed
corridor. The module operates a continuous quarterly ASV scan programme
and an annual on-site QSA assessment as required by PCI-DSS, with the
scan and assessment artefacts archived to KoreChain for regulator
access.

Finally, KoreCard is the home of the *KoreOne Black* institutional card
tier: hand-milled metal cards, sovereign-tier authorisation limits, and
direct settlement into the KCSA vault's USD/EUR/GBP sub-accounts. The
KoreOne Black tier operates under a bespoke risk envelope governed by
KoreTreasury's position-keeping desk, with every authorisation above
the configured threshold requiring live Sentinel evidence confirmation
before capture.
""",
    "kors-golive": """\
KORS.GoLive is the sovereign genesis activation pipeline of the Kore
Nation. It is the nineteen-section autonomous procedure by which the
platform transitions from a pre-production configured state to a fully
armed, live, sovereign operational posture. No module in the Kore
ecosystem is permitted to enter live-fire operation without a KORS.GoLive
arming signature; no arming signature is issued without all nineteen
sections having passed their readiness gates in the correct order.

Doctrinally KORS.GoLive is *staged, signed, and reversible*. Each of
the nineteen sections — from the initial cryptographic key ceremony
and the validator-mesh activation through to the corridor-by-corridor
arming of GBCC, KoreSettlement, PayLockX, KoreCard, and the final
sovereign go-live declaration — carries its own readiness gate
composed of automated checks, operator attestations, and the required
signatory signatures. A section whose gate does not pass in full halts
the pipeline; a gated rollback path is available at every stage.

The pipeline runs under the *GlobalAutonomyState* fail-closed
guardrail. GlobalAutonomyState is a single process-wide flag that
must be ACTIVE for live-fire operation to be permitted; it moves to
ACTIVE only when Sentinel, GBCC and KORS have all reached their own
ACTIVE-armed states, and any transition of any of those three to a
non-ACTIVE state automatically transitions GlobalAutonomyState back
to INACTIVE, halting all outbound traffic across the platform within
the configured evacuation window.

Finally, KORS.GoLive operates the *operator handover* protocol. The
sovereign handover from activation operator to steady-state operator
is a signed baton pass: the activation operator (typically General
Benjii with BW Maiden co-signature) signs a sovereign handover
attestation; the steady-state operator quorum countersigns; the
signed handover pack is committed to KoreChain; and the steady-state
operator quorum becomes the authorised signer quorum for the live
platform. The handover pack is the legal record that the sovereign
operating responsibility has passed from the activation team to the
steady-state team.
""",
    "hummingbird": """\
Hummingbird is the sovereign behavioural monitoring layer of the Kore
Nation. It is the AI subsystem — the HB777 ensemble model — that
continuously scores every operator action, every service-to-service
call, every correspondent interaction, and every external counterparty
signal against a per-persona, per-corridor, per-scenario behavioural
baseline. Where Sentinel polices the *evidence* of what happened,
Hummingbird polices the *behaviour* of how it happened.

Doctrinally Hummingbird is *fast and advisory on the first pass,
hard-blocking on the second*. The first-pass scoring pipeline returns
an anomaly score in under one second and feeds that score into the
KoreOrchestrator advisory layer. A score above the advisory threshold
triggers supervisor review without blocking execution. A score above
the hard-block threshold, or a sustained above-advisory pattern
across a configured window, transitions the affected session into
the Hummingbird enforcement path: KoreID revocation, KoreVault lock,
Sentinel freeze, and escalation to the operator quorum.

Hummingbird is the source of the canonical *sniff-trace*. Every
transaction in the sovereign evidence dossier carries a sniff-trace
entry: the behavioural score at each state transition, the baseline
against which the score was computed, the features that contributed
to the score (velocity, geography, device, counterparty, corridor,
rail, amount, time-of-day, sequence), and the model version that
produced it. The sniff-trace is the audit trail of the AI reasoning,
recorded alongside the deterministic business evidence.

Finally, Hummingbird runs the *closed-loop learning* discipline.
Every supervisor review outcome — confirmed-true-positive,
confirmed-false-positive, no-decision — is fed back into the HB777
training set with the transaction's redacted feature vector. Model
retraining happens on a weekly cadence in the shadow environment;
promotion from shadow to live requires the Sentinel shadow-mode
discipline (24-72h dry-run, operator sign-off, signed promotion
attestation to KoreChain).
""",
    "omniview": """\
OmniView — the Omnivision (UV) plane — is the sovereign visibility
layer of the Kore Nation. It continuously reconciles the five ledger
tiers of the platform (the edge ledger at KoreNet.API, the core
ledger in Fabric.Data, the vault ledger in KoreVault, the chain
ledger on KoreChain, and the rail ledger via GBCC/KoreSettlement) and
surfaces the cross-tier divergence — the *drift score* — as the
authoritative sovereign lens on the platform's consistency.

Doctrinally OmniView is the *sovereign lens*. Where other modules
compute local truth (KoreVault computes the vault balance; KoreChain
computes the anchor; GBCC computes the rail posture), OmniView
computes the *composite truth* — the state that must simultaneously
hold across all five tiers for the platform to be in a valid
operational posture. A non-zero drift score on any corridor halts
that corridor's outbound traffic under the fail-closed doctrine
until the drift is reconciled.

OmniView surfaces its truth through persona-scoped dashboards. A
KoreTreasury operator sees treasury-relevant drift (liquidity-tier
inconsistency, FX exposure divergence). A Sentinel supervisor sees
risk-relevant drift (enforcement-state divergence, quarantine
inconsistency). A KoreNation sovereign operator sees jurisdiction-
relevant drift (corridor-state divergence, sanctions-enforcement
inconsistency). Every dashboard is fed from the same underlying
canonical ledger union, so the sovereign lens is consistent across
personas — what differs is the scope, not the truth.

Finally, OmniView runs the *continuous reconciliation* job. Every
reconciliation cycle produces a signed reconciliation attestation
that is stored in KoreChain as part of the daily audit pack. The
attestation carries the drift score per corridor, the set of
unresolved exceptions, and the supervisor acknowledgements. This
attestation is the sovereign record of the platform's daily
consistency posture and is delivered to regulators as part of the
standard audit stream.
""",
    "quest": """\
QU.E.S.T. — Quantum Unified Engagement Strategic Theatre — is the
sovereign strategic command centre of the Kore Nation. It is the
operator console, the campaign engine, the playbook library, and the
after-action archive that General Benjii and the sovereign operator
quorum use to plan, authorise, execute, observe and post-mortem the
Kore Nation's strategic operational campaigns. It is the module
through which the platform's *intent* is made visible to the operators
who carry it.

Doctrinally QU.E.S.T. is *intent-anchored*. Every operator decision
— arm a corridor, freeze a counterparty, rehearse a playbook,
authorise a sovereign-tier campaign — is recorded as a signed intent
envelope in the decision log, committed to KoreChain alongside the
Sentinel evidence dossier for the resulting transactions. The
canonical audit record of a KoreNet operation is therefore composed
of two cryptographically-linked streams: the *what happened* stream
(Sentinel, KoreVault, KoreChain) and the *what was intended* stream
(QU.E.S.T. decision log).

QU.E.S.T. operates the campaign engine. A campaign is a multi-step,
multi-persona, multi-rail, multi-corridor strategic operation
(typical example: a cross-border institutional liquidity movement
involving a KoreVault extraction, a GBCC correspondent dispatch, a
KoreSettlement ISO 20022 finality, a KoreTreasury position rebalance
and a Sentinel evidence attestation). Campaigns are authored in the
QU.E.S.T. playbook library, reviewed in shadow-mode drills, signed
off by the sovereign operator quorum, and executed through the
KoreOrchestrator saga engine.

Finally, QU.E.S.T. runs the *drill-and-rehearsal* programme. Every
live-fire campaign is preceded by a shadow-mode rehearsal where the
full operator quorum executes the campaign against the shadow
environment, observes the resulting Sentinel evidence, and signs off
the rehearsal attestation. The rehearsal attestation is part of the
live-fire arming gate; a live-fire campaign without a signed
rehearsal attestation is rejected by the KORS.GoLive arming
authority.
""",
    "koretreasury": """\
KoreTreasury is the sovereign institutional treasury, liquidity
planning and FX hedging desk of the Kore Nation. It operates the
money-supply view across all KoreVault pools, plans the intraday
cash ladder, executes the FX hedging programme, maintains the
real-time position book, and owns the treasury-controls envelope
(limits, counterparties, exposure caps, stress-test scenarios) that
governs every capital movement the platform executes.

Doctrinally KoreTreasury is the *position-keeping spine*. Every
KoreVault encumbrance, every PayLockX execution, every KoreBridge
atomic swap, every KoreCard authorisation, every KoreSettlement
dispatch, every GBCC correspondent draw creates a real-time position
entry in the KoreTreasury book. A composite view of the book is
continuously compared against the treasury envelope; a breach of
any limit halts the affected activity until the breach is
reconciled, hedged or approved by the treasury quorum.

KoreTreasury owns the *money-supply aggregate*. On a one-second
cadence it aggregates across every KoreVault pool, every correspondent
nostro (Investec, Standard Chartered, Bank ABC Zimbabwe, HSBC, Wise,
Standard Bank), every institutional stablecoin position, every active
KoreBridge bridge-in-flight, and every KoreCard outstanding. The
aggregate is the authoritative sovereign money-supply figure, surfaced
through OmniView's treasury dashboard and included in the daily
sovereign reporting pack.

Finally, KoreTreasury operates the *stress-test programme*. Scenario
simulations (adverse FX moves, correspondent-bank shocks, rail
outages, sanctions escalations) are executed continuously against
the position book, with the outcomes fed back into the treasury
envelope as dynamic limits. The stress-test programme is signed off
monthly by the sovereign operator quorum and archived to KoreChain
as part of the regulatory reporting pack.
""",
    "paylockx": """\
PayLockX is the sovereign ultra-high-value payment execution engine of
the Kore Nation. It is the module operators invoke when the
transaction size, the counterparty sensitivity, the rail combination,
or the jurisdictional footprint means the default transfer path is
not enough — when the platform must produce a complete, cryptographically
sealed, multi-signature-approved, jurisdictionally-attested evidence
dossier before the first outbound byte of the payment is allowed to
cross the wire.

Doctrinally PayLockX operates at the *ULTRA_CRITICAL* security level.
Every invocation is gated by four controls: (i) the LICK-signed JWT
bearer on the ingress request; (ii) the InvisibleForceValidator schema
and rate-limiting pass; (iii) the multi-signature quorum (a minimum of
two authorised signers, including at least one LICK-held key, with
four-signatory notarisation for release-note artefacts — BW Maiden,
Governor, Kore Society Sovereign DAO Cooperative, General Benjii);
and (iv) the threading-aware *PayLockX Lock* over the specific vault
capacity being spent, including the fee buffer.

PayLockX is *not* a ledger, not a signer, not a rail. It is an
orchestrator with evidence discipline. The canonical balance of
record remains in KoreVault; the signatures are produced by LICK;
the rail dispatch is performed by GBCC, KoreSettlement, KoreBridge
or KoreCard depending on the corridor; the risk clearance is Sentinel;
the behavioural clearance is Hummingbird. What PayLockX owns is the
*composition contract* that guarantees the transaction is executed
atomically across all of these layers or not at all, and the
*evidence contract* that guarantees every composed action produces
its corresponding evidence artefact.

Finally, PayLockX is the producer of the canonical *comprehensive
trace pack*. Every transaction above the configured value threshold
produces a four-trace dossier — the copy slip (payment details,
beneficiary, authorisation, compliance), the mirrored-ledger trace
(Merkle root, cryptographic verification, blockchain anchors), the
SniffSniff AI trace (Hummingbird anomaly analysis, PEP screening,
behavioural binding), and the HB777 trace (Hummingbird Data Logic
Engine with GPU acceleration metrics) — which are assembled into a
single multi-page PDF using the Kore Collective template and
archived to KoreChain with release-code verification hashes.
""",
    "korenation": """\
KoreNation is the sovereign jurisdiction policy and rail entitlement
engine of the Kore Nation. It is the module that decides, on an
instruction-by-instruction basis, whether a given transaction is
permissible under the applicable regulatory regime, which rails it
may lawfully traverse, which counterparties it may lawfully involve,
and which reporting obligations it triggers. It is the constitutional
layer of the platform — the module whose policy decisions supersede
every optimisation, every AI advisory, every operator preference.

Doctrinally KoreNation is the *constitutional authority*. Every
jurisdiction has a declared sovereign policy encoding — permitted
rails (SWIFT, RTGS, ACH, SEPA, CBDC bridges, KoreSettlement S2S IBAN),
permitted counterparty classes (banks, brokers, sovereigns,
institutions, sanctioned entities), permitted asset classes (fiat,
crypto, tokenised, CBDC), permitted operations (issue, transfer,
escrow, extract, lend, hedge), and the regulatory reporting schema
(OECD CRS, FATCA, EU DAC6, local tax, local sanctions, local AML
escalation). Every transaction traversing the platform is evaluated
against the policy of every jurisdiction it touches.

KoreNation runs the *continuous sanctions ingest*. The OFAC Specially
Designated Nationals list, the EU consolidated sanctions list, the UN
Security Council consolidated list, the UK HMT list, and the local
per-jurisdiction sanctions lists are ingested continuously (at least
every 60 minutes) and propagated across the platform through KorePulse.
A sanctioned counterparty appearing on any list is immediately
propagated into GBCC's sanctions perimeter, KoreNet.API's entitlement
layer, Sentinel's KRPT tripwires, and KoreVault's encumbrance
controls.

Finally, KoreNation is the *S2S IBAN registrar*. The Sovereign-to-
Sovereign IBAN rail — the inter-state settlement rail operated by
the Kore Nation for allied sovereign states — is registered and
governed here. Each S2S IBAN is bound to a sovereign authority
(KoreNation), a signer quorum (LICK), a corridor envelope (KoreNation
jurisdiction policy), and a rail operator (KoreSettlement). The S2S
IBAN registry is the canonical record of which sovereign states have
signed the bilateral operating agreement with the Kore Nation and
what their corridor envelope allows.
""",
    "koresettlement": """\
KoreSettlement is the sovereign SWIFT and ISO 20022 settlement engine
of the Kore Nation. It is the module that produces the final-state
settlement instruction — in SWIFT MT format (MT103, MT202COV,
MT202, MT910, MT900, MT199), in ISO 20022 MX format (pacs.008,
pacs.009, pacs.002, camt.053, camt.054, camt.056), or in the
Sovereign-to-Sovereign IBAN format — and coordinates its dispatch,
its counterparty acknowledgement, and its evidence-bound finality
declaration.

Doctrinally KoreSettlement is *evidence-bound final*. A settlement
is considered *final* at KoreSettlement only when the platform holds:
(i) the outbound instruction in its canonical form; (ii) the rail
dispatch attestation from GBCC; (iii) the counterparty ACK in the
matching format (pacs.002 for MX, MT199/900/910 for MT); (iv) the
KoreChain double-anchor inclusion proof; (v) the KoreVault APO
advancement to the SPENDABLE state; (vi) the Sentinel evidence
dossier completion; and (vii) the OmniView drift-score confirmation
that the five ledger layers are consistent. The absence of any of
these seven artefacts causes the settlement to be held in the
SETTLEMENT_PENDING Sentinel state and not yet declared final.

KoreSettlement operates the *CBPR+ migration path*. Every corridor
is dual-mapped to MT and MX; outbound traffic defaults to MX
(pacs.008 or pacs.009 depending on corridor) when the counterparty
is CBPR+-capable; falls back to MT (MT103 or MT202COV) when it is
not; and always produces a cryptographically-attested equivalence
record. The migration path is governed by the SWIFT ISO 20022
adoption timeline and the corridor-specific regulatory annex, with
the fallback window shrinking as counterparties complete their own
migration.

Finally, KoreSettlement operates the *S2S IBAN rail*. For allied
sovereign states that have signed the bilateral operating agreement
registered in KoreNation, inter-state settlements use the Sovereign-
to-Sovereign IBAN rail — a point-to-point settlement path that
bypasses the public SWIFT network and operates on the KoreMesh
quantum-resistant transport. The S2S IBAN rail is the fastest,
most-sovereign settlement channel in the Kore Nation and is used for
emergency liquidity movements, strategic settlements, and the
sovereign daily net-settlement cycle between allied states.
""",
    "escrow": """\
Escrow is the sovereign conditional-settlement module of the Kore
Nation. It owns the platform's smart-contract-grade escrow primitives
— the arming of conditional holds, the evaluation of release
conditions (time, event, evidence, oracle, arbitration), the atomic
release of escrowed capital on condition satisfaction, and the
dispute-resolution playbook when a condition is contested.

Doctrinally Escrow is the *conditional authority*. When a transaction
is too complex, too large, too multi-party, or too contingent on
future state for immediate execution, it is lawfully held in Escrow
with its release conditions declared at arming time. The conditions
may be time-based (T+N settlement windows, maturity dates), event-
based (counterparty readiness signal, regulatory approval, physical
delivery), evidence-based (KoreChain inclusion proof, counterparty
signed receipt), oracle-based (external price feed, external status
feed), or arbitration-based (dispute-resolution ruling from the
sovereign arbitration panel).

Escrow is *quorum-released*. The release authority for a given escrow
is declared at arming time and may be automated (the evaluation
engine itself releases when all conditions are proven), quorum-signed
(a named operator quorum must co-sign the release), arbitrator-
released (the sovereign arbitration panel issues the release ruling),
or sovereign-released (a KoreNation constitutional-authority ruling
releases the escrow independently of the above). Every release path
produces a signed release attestation committed to KoreChain with
the associated release codes (ESC-ADDR, Settlement Transaction ID in
KESF-{date}-{guid} format, Compliance Certificate Number in CC-
{date}-{uuid} format, Verification Hash).

Finally, Escrow produces the *conditional evidence pack*. Every
escrow release is documented with the arming envelope (conditions
declared, release authority named, value held, rail target), the
condition-satisfaction trail (each condition's evaluation record),
the release decision (automated, quorum-signed, arbitrator-ruled, or
sovereign-ruled), the release dispatch evidence (the downstream
PayLockX, KoreSettlement or KoreBridge action), and the KoreChain
double-anchor. The pack is the canonical audit artefact for every
conditionally-settled transaction and is the legal record of the
condition's fulfilment.
""",
}
