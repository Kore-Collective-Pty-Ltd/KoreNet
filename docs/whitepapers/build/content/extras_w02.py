"""
Parallel-10 worker W02 — four Tier-A bespoke sovereign module white-papers.

Each dict below mirrors the shape of the equivalent dict in extras.py and
extras_b3.py so `expand.py` and `build_pdfs.py` merge base + extras (batch
1+2) + extras_b3 + extras_w02 at runtime under the same collision-safe
pipeline.

Modules covered (KN-WP-054 ... KN-WP-057):
  - atomicswap            — cross-chain HTLC atomic swap (AtomicSwap.Module)
  - tokenization-pipeline — end-to-end asset tokenisation + token launch
                            (Tokenization.Module + TokenLaunch.Module)
  - korecard-stack        — sovereign card stack (KoreCardOrchestrator +
                            KoreCardGateway + CardTokenVault + CardProcessor)
  - sentinel-extensions   — Sentinel escalation + inbound signal + persona
                            (Sentinel.Escalation.Module + Sentinel.Inbound.Module
                             + Sentinel.Persona.Module)

All content is authored from the production codebase and the sovereign
operating doctrine of the Kore Nation. Every pillar, flow stage,
architectural component, SLO, and regulatory anchor is drawn from the
respective `.Module` projects and is production-deployed on AKS cluster
`akskoreneet`.
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# modules.py MODULES entries
# ---------------------------------------------------------------------------

MODULES_W02: dict[str, dict] = {
    "atomicswap": {
        "name": "AtomicSwap",
        "tagline": (
            "Sovereign cross-chain atomic swap engine — hash time-locked "
            "contracts with KoreChain anchoring and KoreID-bound counterparties"
        ),
        "classification": "Core Platform · Cross-Chain Primitive",
        "reference": "KN-WP-054",
        "pillars": [
            (
                "HTLC Discipline",
                "Every swap anchored by a secret-hash and a timelock envelope",
            ),
            (
                "Cross-Chain Symmetry",
                "Source and target legs constructed under one sovereign binder",
            ),
            (
                "Sovereign Counterparty Bind",
                "Initiator and participant addresses bound to KoreID personas",
            ),
            (
                "Evidence-Backed Redemption",
                "Redemption releases the secret and anchors a redemption envelope",
            ),
            (
                "Deterministic Refund",
                "On timelock expiry, refund is the sole sovereign path",
            ),
            (
                "KoreChain Anchoring",
                "Every HTLC lifecycle event is anchored on KoreChain",
            ),
            (
                "Chain-Agnostic Mandate",
                "Ethereum, Polygon, BSC, Avalanche, Arbitrum, Optimism, Base, "
                "Bitcoin, Tron and Solana operated as first-class legs",
            ),
        ],
        "flow": [
            "Initiate",
            "Participate",
            "Witness",
            "Redeem",
            "Anchor",
            "Refund-or-Finalise",
        ],
        "integrations": [
            "korechain",
            "koreid",
            "korevault",
            "sentinel",
            "koreaudit",
            "koreoracle",
            "paymentfinality",
            "sovereignescrow",
        ],
        "metrics": [
            (
                "Initiation latency p95",
                "\u2264 1.2 s",
                "request to HTLC-created receipt",
            ),
            (
                "Redemption latency p95",
                "\u2264 900 ms",
                "secret reveal to secondary anchor",
            ),
            (
                "Refund correctness",
                "100%",
                "every expired HTLC either redeemed or refunded",
            ),
            (
                "Cross-chain finality",
                "\u2264 2 anchor windows",
                "source leg anchor to target leg anchor",
            ),
            ("Timelock breach rate", "0", "no leg advances past its declared timelock"),
        ],
    },
    "tokenization-pipeline": {
        "name": "Tokenization Pipeline",
        "tagline": (
            "Sovereign asset tokenisation + token-launch pipeline — "
            "fractionalisable, whitelist-gated, multi-chain-deployed digital "
            "representations of real-world obligations"
        ),
        "classification": "Core Platform · Digital-Asset Issuance",
        "reference": "KN-WP-055",
        "pillars": [
            (
                "Evidence-Backed Issuance",
                "Every tokenisation request carries asset-proof, issuer attestation and jurisdictional binding",
            ),
            (
                "Compliance-First Transfer",
                "Whitelist, transfer-restrictions and per-wallet compliance checks on every movement",
            ),
            (
                "Fractional Ownership",
                "Atomic fraction and redeem primitives coupled to total-supply invariants",
            ),
            (
                "Multi-Chain Native",
                "One sovereign issuance projected across Ethereum, Polygon, BSC, Avalanche, Arbitrum, Optimism, Base, Tron and Solana",
            ),
            (
                "LICK-Signed Launch",
                "Every TokenLaunch call carries an HMAC-SHA256 LICK envelope",
            ),
            (
                "Custody-Aware",
                "Every token bound to a custodian record inside KoreVault",
            ),
            (
                "Sovereign Valuation",
                "Per-token valuation, valuation-history and ownership-report surfaces",
            ),
        ],
        "flow": [
            "Register",
            "Tokenise",
            "Launch",
            "Deploy",
            "Transfer",
            "Report",
        ],
        "integrations": [
            "koreid",
            "korevault",
            "korechain",
            "sentinel",
            "koreoracle",
            "stablecoin",
            "koreledger",
            "paymentfinality",
            "regulatorygateway",
        ],
        "metrics": [
            (
                "Issuance latency p95",
                "\u2264 3 s",
                "tokenise request to contract-deployed receipt",
            ),
            (
                "Launch latency p95",
                "\u2264 6 s",
                "launch request to per-chain deployment receipt",
            ),
            (
                "Transfer admission",
                "100%",
                "every transfer gated by whitelist + restrictions",
            ),
            (
                "Supply invariant",
                "0 drift",
                "mint + burn + fractionalise balance to total supply",
            ),
            (
                "Multi-chain parity",
                "100%",
                "deployed addresses match per chain in the MultiChain register",
            ),
        ],
    },
    "korecard-stack": {
        "name": "KoreCard Stack",
        "tagline": (
            "Sovereign card stack — orchestration, network gateway, "
            "PCI-compliant token vault and transaction processor operating "
            "as a single constitutional surface"
        ),
        "classification": "Core Platform · Card Issuance & Acquiring",
        "reference": "KN-WP-056",
        "pillars": [
            (
                "Single Sovereign Surface",
                "Orchestrator, Gateway, TokenVault and Processor operated as one constitutional stack",
            ),
            (
                "PCI-Scope Isolation",
                "Raw PAN never leaves CardTokenVault; every downstream consumer uses tokens only",
            ),
            (
                "Network-Agnostic Gateway",
                "Visa, MasterCard, Amex, Discover and UnionPay operated under one CardGatewayCoordinator",
            ),
            (
                "LICK-Bound Authorisation",
                "Every network call carries a CardNetworkLickAuthentication envelope",
            ),
            (
                "Deterministic Settlement",
                "Capture, settle, refund and reversal discipline published and enforced",
            ),
            (
                "Fraud-Integrated",
                "Per-authorisation fraud check, risk scoring and 3-D Secure enforcement",
            ),
            (
                "Cryptogram + Network Token",
                "EMV cryptograms and network tokens provisioned at the vault",
            ),
        ],
        "flow": [
            "Issue",
            "Activate",
            "Tokenise",
            "Authorise",
            "Capture",
            "Settle",
            "Attest",
        ],
        "integrations": [
            "koreid",
            "korevault",
            "sentinel",
            "koreoracle",
            "koreledger",
            "paymentfinality",
            "korepulse",
            "regulatorygateway",
        ],
        "metrics": [
            (
                "Authorisation latency p95",
                "\u2264 450 ms",
                "request into Processor to network-decision surface",
            ),
            (
                "Tokenisation latency p95",
                "\u2264 180 ms",
                "card-enrol to vault-token receipt",
            ),
            (
                "Settlement completeness",
                "100%",
                "captured transactions settled within cycle",
            ),
            ("PCI-scope leakage", "0", "no raw PAN egress from CardTokenVault"),
            (
                "Fraud-check coverage",
                "100%",
                "every authorisation evaluated against the risk engine",
            ),
        ],
    },
    "sentinel-extensions": {
        "name": "Sentinel Extensions",
        "tagline": (
            "Sovereign Sentinel extension surface — escalation workflow, "
            "inbound signal arming and persona-bound automation operating "
            "beyond the Sentinel base module"
        ),
        "classification": "Core Platform · Monitoring & Risk",
        "reference": "KN-WP-057",
        "pillars": [
            (
                "Escalation Workflow",
                "Case state machine, SLA resolution, evidence document service",
            ),
            (
                "Inbound Arming Rule",
                "settlementConfirmed AND beneficiary identity AND amount match AND no reject-returned",
            ),
            (
                "Persona-Bound Automation",
                "Persona service trains and invokes sovereign Sentinel personas",
            ),
            (
                "Idempotent Case Actions",
                "Every case action is request-id-keyed and replay-safe",
            ),
            (
                "Evidence Pack Discipline",
                "Every arming, transition and closure emits an immutable evidence pack",
            ),
            (
                "Tiered Escalation",
                "Observation, Technical-Nudge, Operations, Compliance, Executive and Regulatory-Readiness tiers",
            ),
            (
                "Fail-Closed SLA",
                "SLA breach escalates; it never silently extends",
            ),
        ],
        "flow": [
            "Observe",
            "Arm",
            "Escalate",
            "Evidence",
            "Remediate",
            "Close",
        ],
        "integrations": [
            "sentinel",
            "koreid",
            "korepulse",
            "koreaudit",
            "koreledger",
            "korechain",
            "paymentfinality",
            "regulatorygateway",
        ],
        "metrics": [
            (
                "Case action latency p95",
                "\u2264 350 ms",
                "submit to state-machine decision",
            ),
            (
                "Arming decision latency p95",
                "\u2264 700 ms",
                "inbound signal to arming verdict",
            ),
            (
                "Evidence-pack completeness",
                "100%",
                "every tier transition produces a full evidence pack",
            ),
            ("SLA miss rate", "\u2264 0.5%", "tier SLA windows honoured"),
            (
                "Idempotency collision",
                "0",
                "duplicate request-id short-circuits to prior response",
            ),
        ],
    },
}


# ---------------------------------------------------------------------------
# modules.py ORDER entries (append order for build_pdfs.py)
# ---------------------------------------------------------------------------

ORDER_W02: list[str] = [
    "atomicswap",
    "tokenization-pipeline",
    "korecard-stack",
    "sentinel-extensions",
]


# ---------------------------------------------------------------------------
# content/doctrine.py DOCTRINE entries (3-4 paragraphs of mandate prose)
# ---------------------------------------------------------------------------

DOCTRINE_W02: dict[str, str] = {
    "atomicswap": """\
AtomicSwap is the sovereign cross-chain primitive of the Kore
Nation. It is the single module inside the platform authorised
to bind value across heterogeneous ledgers under a hash time-
locked contract (HTLC), and it is the only surface through
which a counterparty on one chain may exchange obligations
with a counterparty on another without either side holding a
trust relationship to the other. Every swap admitted to the
module carries a sovereign swap identifier, a secret-hash
envelope, a declared timelock and two KoreID-bound
counterparties; a swap whose envelope is incomplete is held,
never advanced.

The mechanics are strict. On initiation, AtomicSwapModuleService
generates a secret and the corresponding SHA-256 secret-hash,
creates the source-chain HTLC on a KoreChain-anchored binder,
and emits a swap_initiation evidence envelope alongside a
source_chain and target_chain attestation. On participation,
the participant locks the mirror HTLC on the target chain
against the same secret-hash. On redemption, the redeemer
reveals the pre-image of the secret-hash to claim the source
leg, and the initiator observes that revelation to claim the
target leg. On timelock expiry before redemption, refund is
the sole sovereign path; the module will never permit a stalled
swap to become a silent write-down of either counterparty's
position.

AtomicSwap is paired with KoreChain (anchoring), KoreID
(counterparty persona bind), KoreVault (secret custody for
initiator-side pre-images), Sentinel (timelock-breach
escalation), KoreAudit (lifecycle retention), PaymentFinality
(settlement coupling on the fiat-adjacent leg where the swap
terminates into a ramp) and SovereignEscrow (where the swap is
composed with an escrow primitive). It operates under the Kore
Society Sovereign DAO Cooperative's cross-chain mandate, with
the Sovereign Operator accountable for secret-hash integrity,
timelock discipline and dual-anchor completeness.

AtomicSwap is chain-agnostic by constitutional mandate. The
production whitelist names Ethereum, Polygon, BSC, Avalanche,
Arbitrum, Optimism, Base, Bitcoin, Tron and Solana as first-
class legs, and the module refuses admission to any chain
outside the quorum-signed support set. This is not a
convenience; it is a sovereign guarantee to counterparties that
a swap admitted against a declared pair will be anchored on
both legs within the Kore Nation's sovereign cadence.
""",
    "tokenization-pipeline": """\
Tokenization Pipeline is the sovereign digital-asset issuance
surface of the Kore Nation. It is the single pipeline inside
the platform authorised to translate an off-ledger obligation
into a signed, compliance-gated, fractionalisable, multi-chain-
deployed token, and it is the only module allowed to emit the
corresponding token-launch envelope onto a supported chain. The
pipeline is constructed from two coordinated services:
TokenizationService (asset tokenisation, transfer, compliance,
valuation, custody and reporting) and TokenLaunchService
(token launch, coin launch, minting, burning and multi-chain
deployment).

A tokenisation request is admitted only when the asset
carries an issuer-bound KoreID persona, a jurisdictional
binding, and a KoreVault-retained evidence pack describing the
underlying obligation. The pipeline validates the intended
compliance standard, the transferability and burnability
policies, and the fractionalisation envelope before any contract
is deployed. On launch, every TokenLaunchRequest or
CoinLaunchRequest is accompanied by an HMAC-SHA256 LICK
signature and a DeployerAddress whose sovereign entitlement is
verified against the declared chain. Multi-chain deployments
use MultiChainDeployRequest which projects a single sovereign
issuance across every chain in the request under one
attestation set.

Transfer discipline is non-negotiable. Every TransferRequest is
gated by the token's whitelist, its transfer-restrictions envelope
and a per-wallet compliance check; a transfer that fails any of
these gates is rejected, not silently queued. Fractionalisation
and redemption preserve the total-supply invariant: the sum of
all fractions redeemed cannot exceed the fraction envelope, and
burn events are retained as compliance artefacts rather than
deleted. The pipeline is paired with KoreID (issuer and owner
identity), KoreVault (evidence custody and key material),
KoreChain (contract-deployment anchoring), Sentinel (compliance
escalation), KoreOracle (valuation feeds), Stablecoin (peg-
adjacent issuance), KoreLedger (posting) and PaymentFinality
(crystallisation of transfer obligations against fiat legs).

Tokenization Pipeline operates under the Kore Society Sovereign
DAO Cooperative's digital-asset issuance mandate, with the
Sovereign Operator accountable for issuer-identity integrity,
compliance gating, supply invariants and multi-chain parity. The
module refuses to degrade any of those guarantees for the sake
of throughput; a compliance uncertainty is a held issuance, not
a provisional one.
""",
    "korecard-stack": """\
KoreCard Stack is the sovereign card surface of the Kore
Nation. It is the constitutional composition of four production
modules — KoreCardOrchestrator, KoreCardGateway, CardTokenVault
and CardProcessor — operated together as a single sovereign
stack. The Orchestrator issues, activates, limits, replaces and
tops-up cards. The Gateway coordinates traffic to Visa,
MasterCard, Amex, Discover and UnionPay under a single
CardGatewayCoordinator. The TokenVault tokenises primary
account numbers (PAN), provisions network tokens, generates EMV
cryptograms and retains access logs. The Processor authorises
transactions, captures and settles them, performs refunds and
reversals, validates CVV and AVS, executes 3-D Secure
authentication and runs the fraud-check surface.

PCI-scope discipline is the stack's most strictly-held
commitment. No raw PAN ever leaves CardTokenVault. Every
downstream consumer — Orchestrator, Gateway, Processor, any
portal — reads only tokens and receives unmasked PAN only under
an access-key-bound, purpose-bound retrieval call that is
logged through LogTokenAccessAsync and retained in the
TokenAccessLog. Network-token provisioning goes to Visa's and
MasterCard's network-token services through
ProvisionNetworkTokenAsync; cryptograms go through
GenerateCryptogramAsync. Encryption-key rotation is a standing
operation driven by RotateEncryptionKeyAsync, not a remediation
event.

The authorisation path is evidenced end-to-end. The
CardProcessor admits a transaction, validates the card token
with the vault, performs a fraud-check and a risk-score lookup,
applies 3-D Secure where the scheme requires it, and — on
approval — returns an authorisation receipt. The Gateway then
hands the outbound authorisation to the network through
CardNetworkLickAuthenticationService, which attaches a LICK
envelope to every network-bound call so the scheme can verify
that the request originated from a sovereign counterparty.
Capture, partial capture, settlement, refund, partial refund,
reversal and 3-D Secure flows each produce their own evidence
artefact, retained by KoreAudit and anchored on KoreChain.

KoreCard Stack is paired with KoreID (cardholder persona),
KoreVault (HSM-backed key custody), Sentinel (fraud and chargeback
escalation), KoreOracle (scheme-side configuration feeds),
KoreLedger (posting of authorisation, capture and settlement),
PaymentFinality (crystallisation of card-settlement obligations),
KorePulse (transaction-grain observability) and
RegulatoryGateway (PCI and scheme disclosure). It operates under
the Kore Society Sovereign DAO Cooperative's card mandate, with
the Sovereign Operator accountable for PCI-scope integrity,
authorisation evidence, fraud-check coverage and settlement
completeness. The stack's constitutional commitment is simple:
every card in the Kore Nation is a signed persona extension,
and every transaction on it is a sovereign act.
""",
    "sentinel-extensions": """\
Sentinel Extensions is the sovereign extension surface of the
Sentinel module. It carries three named production modules —
Sentinel.Escalation.Module, Sentinel.Inbound.Module and
Sentinel.Persona.Module — that together implement case
management, inbound-signal arming and persona-bound automation
beyond what the Sentinel base service provides. Where the base
Sentinel module publishes the enforcement posture, Sentinel
Extensions publishes the operational surface on which that
posture is run: the case state machine that transitions an
incident from observation through to regulatory-readiness, the
inbound signal processor that decides whether a settlement
message has met the sovereign arming rule, and the persona
engine that binds automated Sentinel actions to a named
sovereign persona.

The escalation workflow is strict. Every case action is
idempotent: request-id keyed, LICK-signed where the actor is a
service identity, and replay-safe against the SentinelDbContext.
SentinelWorkflowService validates the request against
SentinelCaseActionRequestDto, runs the SentinelStateMachine,
resolves the applicable SLA through SlaResolutionService, and
composes the outbound evidence pack through
SentinelDocumentService (with AzureBlobStorageService as the
retention target). The state machine carries six tiers:
Observation, Technical-Nudge, Operations, Compliance,
Executive and Regulatory-Readiness; the first five are
automatic on SLA breach, the sixth is human-gated and requires
an explicit sovereign actor acknowledgement. SentinelTimerService
drives the SLA clocks and emits per-tier deadline events into
KorePulse.

The inbound surface is equally strict. InboundSignalProcessor
admits a settlement signal only when four arming conditions hold
together: settlementConfirmed is true, beneficiary.account or
beneficiary.iban is present, the amount matches the correlated
KoreID envelope, and rejectReturned is false. A signal that
satisfies the rule arms the case; a signal that does not is
held and evidenced as a non-arming event. EvidencePackGenerator
composes an immutable evidence bundle on every arming
transition, SlaEngine stamps the per-tier deadlines,
NarrativeChangeDetector flags semantic drift in the case
narrative, ViolationDetector gates downstream actions, and
BankEscalationRouter handles the outbound escalation path to
the upstream bank or correspondent.

Sentinel Extensions is paired with Sentinel base (enforcement
posture), KoreID (actor identity), KorePulse (signal bus),
KoreAudit (evidence retention), KoreLedger (finality
correlation), KoreChain (immutable anchor of tier transitions),
PaymentFinality (crystallisation feedback) and RegulatoryGateway
(regulator disclosure at Tier-5). The Persona service
(Sentinel.Persona.Module) trains and invokes named personas
under ProcessAsync and TrainPersonaAsync, so automated Sentinel
actions are always bound to a sovereign persona and never
issued from an anonymous automation context. Sentinel Extensions
operates under the Kore Society Sovereign DAO Cooperative's
monitoring mandate, with the Sovereign Operator accountable for
arming-rule correctness, tier discipline, SLA adherence and
evidence-pack completeness.
""",
}


# ---------------------------------------------------------------------------
# content/architecture.py ARCHITECTURE entries (per-module component lists)
# Each tuple: (component_name, one_line_role, 3-4 sentence detail)
# ---------------------------------------------------------------------------

ARCHITECTURE_W02: dict[str, list[tuple[str, str, str]]] = {
    "atomicswap": [
        (
            "AtomicSwapModuleService",
            "Authoritative swap orchestrator.",
            "Lives in `AtomicSwap.Module/Services/AtomicSwapModuleService.cs` "
            "and owns every state transition of a cross-chain swap — "
            "initiate, participate, redeem, refund, status, history, "
            "active-swaps, cross-chain create, cross-chain complete. Each "
            "action composes a KoreChain AnchorRequest with typed "
            "artefacts (swap_initiation, swap_participation, secret_hash, "
            "source_chain, target_chain) and only returns a success "
            "envelope after the anchor receipt is verified.",
        ),
        (
            "AtomicSwapGrpcService",
            "gRPC surface for service-identity callers.",
            "Exposes the `AtomicSwap` gRPC contract in "
            "`AtomicSwap.Module/Services/AtomicSwapGrpcService.cs`. Every "
            "RPC is LICK-entitlement-gated through KoreID, schema-validated "
            "on the wire, and idempotent on a deterministic swap_id "
            "derived from the initiator/participant/timelock tuple.",
        ),
        (
            "SecretHashGenerator",
            "Pre-image + SHA-256 secret-hash pair generator.",
            "Constructs a cryptographically random 32-byte pre-image, "
            "computes the SHA-256 secret-hash (RFC 6234), and escrows the "
            "pre-image inside KoreVault under the initiator's persona "
            "scope. Only the initiator can retrieve the pre-image to "
            "redeem the target leg on reveal.",
        ),
        (
            "HTLCBuilder",
            "Per-chain HTLC payload constructor.",
            "Builds chain-specific hash time-locked contract payloads for "
            "each whitelisted chain (Ethereum, Polygon, BSC, Avalanche, "
            "Arbitrum, Optimism, Base, Bitcoin, Tron, Solana). Parameterises "
            "secret-hash, timelock_expiry, participant_address and "
            "amount / currency per chain semantics; refuses to build "
            "against a chain outside the quorum-provisioned support set.",
        ),
        (
            "TimelockEnforcer",
            "Sovereign timelock discipline.",
            "Holds every swap's timelock_expiry and watches the wall-clock "
            "against it. On expiry before redemption, the enforcer routes "
            "the swap to the refund path; on redemption before expiry, the "
            "enforcer releases the secret to the counterparty leg. A swap "
            "never advances silently past its timelock.",
        ),
        (
            "RedemptionRouter",
            "Secret-reveal redemption surface.",
            "Accepts a secret against a swap_id, verifies the secret-hash, "
            "composes the RedemptionReceipt, and emits a redemption "
            "evidence pack. The reveal is observed cross-chain: the "
            "participant's leg is claimed against the same secret, and "
            "both redemption envelopes are anchored.",
        ),
        (
            "RefundRouter",
            "Expired-swap refund surface.",
            "On a swap whose timelock has expired without redemption, "
            "constructs a refund envelope against the refund_address, "
            "settles the source-chain HTLC back to the initiator, and the "
            "target-chain HTLC back to the participant. Produces a "
            "RefundReceipt and a refund evidence pack.",
        ),
        (
            "CrossChainBinder",
            "Composite source-target envelope.",
            "Implements CreateCrossChainSwapAsync and "
            "CompleteCrossChainSwapAsync. Binds the source leg and the "
            "target leg under one sovereign binder so the pair can be "
            "anchored, observed and attested as one object; a successful "
            "completion emits an atomic cross-chain attestation to "
            "KoreChain.",
        ),
        (
            "KoreChainAnchorClient",
            "Anchoring surface for HTLC lifecycle events.",
            "Uses `IKoreChainClient` to post every lifecycle event "
            "(initiate, participate, redeem, refund, cross-chain "
            "complete) as an AnchorTamperLockAsync envelope. The anchor "
            "receipt is verified against the sovereign anchor-finality "
            "window before the module returns success to the caller.",
        ),
        (
            "AuditTrailEmitter",
            "Sovereign audit retention.",
            "Writes every HTLC lifecycle event into `IAuditTrail` with "
            "structured fields — swapId, initiator, participant, chains, "
            "amounts, secret-hash, timelock_expiry and the KoreChain tx_id. "
            "Audit envelopes are retained for the sovereign cross-chain "
            "retention class and are exportable under entitlement.",
        ),
    ],
    "tokenization-pipeline": [
        (
            "TokenizationService",
            "Asset tokenisation orchestrator.",
            "Implements `ITokenizationService` in "
            "`Tokenization.Module/Services/TokenizationService.cs`. Owns "
            "tokenise, get, list, metadata-update and burn primitives, plus "
            "transfer, fractionalise, redeem, compliance, whitelist, "
            "valuation, custody, deploy-contract and reporting surfaces.",
        ),
        (
            "TokenizationGrpcService",
            "gRPC surface for issuer and custodian callers.",
            "Exposes the Tokenization gRPC contract over TLS 1.3 with "
            "mutual authentication, schema-validates every request and "
            "binds the caller to a KoreID persona before admission.",
        ),
        (
            "TokenLaunchService",
            "Token + coin launcher with LICK.",
            "Implements `ITokenLaunchService` in "
            "`TokenLaunch.Module/Services/TokenLaunchService.cs`. Owns "
            "LaunchTokenAsync (TokenLaunchRequest), LaunchCoinAsync "
            "(CoinLaunchRequest), MintTokensAsync, BurnTokensAsync, "
            "GetTokenInfoAsync, GetAllTokensAsync and "
            "DeployTokenAcrossChainsAsync. Every call carries an HMAC-"
            "SHA256 LICK signature for sovereign authorisation.",
        ),
        (
            "WhitelistGate",
            "Compliance-first transfer gate.",
            "Every TransferRequest, TransferBatch and FractionalizeRequest "
            "is gated by AddToWhitelistAsync / RemoveFromWhitelistAsync / "
            "GetWhitelistAsync on the token, combined with "
            "SetTransferRestrictionsAsync. A transfer to a non-whitelisted "
            "wallet fails-closed; the request is evidenced but not routed.",
        ),
        (
            "FractionEngine",
            "Fractional ownership primitive.",
            "Implements FractionalizeTokenAsync, GetFractionInfoAsync and "
            "RedeemFractionsAsync. Maintains the total-supply invariant: "
            "the sum of fractions outstanding + fractions redeemed "
            "reconciles to the declared fraction envelope at every tick.",
        ),
        (
            "ValuationService",
            "Per-token valuation and history.",
            "Implements GetValuationAsync, UpdateValuationAsync and "
            "GetValuationHistoryAsync. Every valuation update is "
            "quorum-signed, anchored on KoreChain and logged into a "
            "per-token history stream consumed by KoreOracle.",
        ),
        (
            "CustodyService",
            "Custodian assignment and transfer.",
            "Implements AssignCustodianAsync, GetCustodyInfoAsync and "
            "TransferCustodyAsync. Every custody change is KoreVault-"
            "bound, KoreID-persona-signed and retained as an evidence "
            "artefact for regulator review.",
        ),
        (
            "ComplianceChecker",
            "Per-wallet compliance surface.",
            "Implements CheckComplianceAsync on every transfer. Composes "
            "Sentinel sanctions screen, jurisdictional rule-set and the "
            "token's compliance standard (Regulation D, Reg S, UCITS or "
            "the declared sovereign alternative) into one gate.",
        ),
        (
            "MultiChainDeployer",
            "Cross-chain deployment router.",
            "Implements DeployTokenAcrossChainsAsync and "
            "DeployTokenContractAsync. Projects one sovereign issuance "
            "across the supported chains (Ethereum, Polygon, BSC, "
            "Avalanche, Arbitrum, Optimism, Base, Tron, Solana) with "
            "ChainAddresses retained in the TokenResult envelope.",
        ),
        (
            "TokenReportComposer",
            "Issuance + ownership reporting.",
            "Implements GenerateTokenReportAsync and "
            "GenerateOwnershipReportAsync. Composes per-token reports for "
            "regulators, issuers and custodians under KoreAudit retention, "
            "with optional scope (ReportOptions) to redact PII from "
            "regulator-bound exports.",
        ),
    ],
    "korecard-stack": [
        (
            "CardOrchestrationService",
            "Lifecycle orchestrator for issuance, activation and limits.",
            "Lives in "
            "`KoreCardOrchestrator.Module/Services/CardOrchestrationService.cs` "
            "and owns IssueCardAsync, ActivateCardAsync, DeactivateCardAsync, "
            "GetCardDetailsAsync, GetUserCardsAsync, SetCardLimitsAsync, "
            "GetCardLimitsAsync, BlockCardAsync, UnblockCardAsync, "
            "RequestReplacementAsync, ChangePinAsync, "
            "GetTransactionHistoryAsync, GetCardBalanceAsync and "
            "TopUpCardAsync.",
        ),
        (
            "UniversalCardOrchestrator",
            "Multi-scheme universal orchestration surface.",
            "Lives in "
            "`KoreCardOrchestrator.Module/Services/UniversalCardOrchestrator.cs` "
            "and fans out a single issuance request across Visa, "
            "MasterCard, Amex, Discover and UnionPay with per-scheme "
            "credential provisioning and PairedCardProductionOrchestrator "
            "for dual-network debit-credit pairs.",
        ),
        (
            "CardGatewayCoordinator",
            "Scheme-neutral network gateway.",
            "Lives in "
            "`KoreCardGateway.Module/Services/CardGatewayCoordinator.cs` "
            "and unifies VisaNetworkService, MasterCardNetworkService, "
            "AmexNetworkService, DiscoverNetworkService and "
            "UnionPayNetworkService behind a single ICardNetworkService "
            "contract. Dispatches authorisation, capture, refund and "
            "reversal calls to the correct scheme adapter.",
        ),
        (
            "CardNetworkLickAuthenticationService",
            "LICK envelope for scheme-bound calls.",
            "Lives in "
            "`KoreCardGateway.Module/Services/CardNetworkLickAuthenticationService.cs`. "
            "Attaches an HMAC-SHA256 LICK envelope to every outbound "
            "scheme call so the network can verify that the request "
            "originated from a sovereign counterparty before processing.",
        ),
        (
            "AiEnhancedCardGateway",
            "AI-assisted routing and scheme selection.",
            "Lives in "
            "`KoreCardGateway.Module/Services/AiEnhancedCardGateway.cs` "
            "and evaluates per-scheme success-rate, latency and "
            "interchange cost to route each transaction to the optimal "
            "ICardNetworkService adapter under sovereign policy constraints.",
        ),
        (
            "CardTokenVaultService",
            "PCI-scope isolated PAN vault.",
            "Lives in "
            "`CardTokenVault.Module/Services/CardTokenVaultService.cs` "
            "and owns TokenizeCardAsync, GetTokenInfoAsync, DeleteTokenAsync, "
            "GetTokensForCustomerAsync, ValidateTokenAsync, "
            "GetCardDetailsAsync, GetCardPANAsync (access-key + purpose "
            "gated), GetCardMetadataAsync, and the token lifecycle "
            "(Activate / Suspend / Reactivate / Expire).",
        ),
        (
            "NetworkTokenProvisioner",
            "Scheme-native network-token surface.",
            "Implements ProvisionNetworkTokenAsync, GetNetworkTokenAsync, "
            "UpdateNetworkTokenAsync and DeleteNetworkTokenAsync inside "
            "CardTokenVaultService. Provisions scheme-native network tokens "
            "against Visa Token Service and MasterCard MDES, retaining "
            "the network-token record alongside the vault token.",
        ),
        (
            "CryptogramEngine",
            "EMV cryptogram generation + validation.",
            "Implements GenerateCryptogramAsync and ValidateCryptogramAsync "
            "inside CardTokenVaultService. Computes per-transaction ARQC / "
            "ARPC cryptograms under HSM-backed issuer keys and validates "
            "inbound cryptograms from the scheme adapters.",
        ),
        (
            "CardProcessorService",
            "Authorisation + capture + settlement engine.",
            "Lives in "
            "`CardProcessor.Module/Services/CardProcessorService.cs` and "
            "owns AuthorizeTransactionAsync, PreAuthorizeAsync, "
            "IncrementalAuthAsync, ReverseAuthorizationAsync, "
            "CaptureTransactionAsync, PartialCaptureAsync, "
            "SettleTransactionAsync, SettleBatchAsync, RefundTransactionAsync, "
            "PartialRefundAsync, ReverseTransactionAsync plus CVV / AVS / "
            "3-D Secure / fraud-check surfaces.",
        ),
        (
            "RecurringPaymentScheduler",
            "Sovereign recurring-payment discipline.",
            "Implements SetupRecurringPaymentAsync, "
            "GetRecurringPaymentAsync, CancelRecurringPaymentAsync and "
            "ProcessRecurringPaymentAsync inside CardProcessorService. "
            "Every recurring run is evidenced, LICK-signed and reconciled "
            "against the cardholder's top-up ledger before capture.",
        ),
    ],
    "sentinel-extensions": [
        (
            "SentinelWorkflowService",
            "Core case-action workflow.",
            "Lives in "
            "`Sentinel.Escalation.Module/Services/SentinelWorkflowService.cs`. "
            "Owns ProcessActionAsync which validates "
            "SentinelCaseActionRequestDto against the fluent validator, "
            "runs SentinelStateMachine, resolves the SLA through "
            "SlaResolutionService, composes the outbound event list and "
            "persists the case transition to SentinelDbContext.",
        ),
        (
            "SentinelStateMachine",
            "Six-tier case state engine.",
            "Lives in "
            "`Sentinel.Escalation.Module/StateMachine/SentinelStateMachine.cs`. "
            "Implements the Observation, Technical-Nudge, Operations, "
            "Compliance, Executive and Regulatory-Readiness tiers, gating "
            "every transition against the current tier's exit criteria. "
            "Regulatory-Readiness is human-gated and requires an explicit "
            "sovereign actor ack.",
        ),
        (
            "SlaResolutionService",
            "Tier-aware SLA resolver.",
            "Lives in "
            "`Sentinel.Escalation.Module/Services/SlaResolutionService.cs`. "
            "Resolves the per-tier SLA window (24h / 48h / 72h / 120h / "
            "168h) against the case's current tier and emits deadline "
            "events to KorePulse. SLA miss triggers the next tier; there "
            "is no silent extension.",
        ),
        (
            "SentinelDocumentService",
            "Evidence-pack composer.",
            "Lives in "
            "`Sentinel.Escalation.Module/Services/SentinelDocumentService.cs` "
            "and composes the per-tier evidence pack (technical inquiry, "
            "ops evidence, compliance notice, executive brief, regulatory "
            "pack). Every document is immutable, SHA-256 hashed and "
            "retained via AzureBlobStorageService.",
        ),
        (
            "SentinelTimerService",
            "SLA-clock driver.",
            "Lives in "
            "`Sentinel.Escalation.Module/Services/SentinelTimerService.cs`. "
            "Drives the per-case SLA clocks, emits deadline-approaching "
            "and deadline-breached events to KorePulse, and writes breach "
            "transitions back into the state machine.",
        ),
        (
            "InboundSignalProcessor",
            "Arming-rule decider.",
            "Lives in "
            "`Sentinel.Inbound.Module/Services/InboundSignalProcessor.cs` "
            "and implements ProcessSignalAsync + EvaluateArmingCondition. "
            "Admits a case only when settlementConfirmed is true, "
            "beneficiary.account or beneficiary.iban is present, amount "
            "matches the KoreID correlation and rejectReturned is false.",
        ),
        (
            "EvidencePackGenerator",
            "Immutable evidence composer.",
            "Lives in "
            "`Sentinel.Inbound.Module/Services/EvidencePackGenerator.cs`. "
            "Emits an evidence pack on every arming transition — "
            "correlation ids, ledger-hash, posting-timestamp, absence-of-"
            "ack proof and the inbound signal envelope — retained in "
            "KoreAudit under the sovereign evidence retention class.",
        ),
        (
            "SlaEngine",
            "Per-tier deadline enforcer.",
            "Lives in `Sentinel.Inbound.Module/Services/SlaEngine.cs` and "
            "stamps every arming transition with the next-tier deadline. "
            "Couples with NarrativeChangeDetector to short-circuit tier "
            "progression when the inbound narrative is materially refreshed.",
        ),
        (
            "BankEscalationRouter",
            "Outbound escalation dispatcher.",
            "Lives in "
            "`Sentinel.Inbound.Module/Services/BankEscalationRouter.cs` and "
            "dispatches per-tier escalations to the upstream bank / "
            "correspondent. Tier content is composed by "
            "RegulatorBriefingGenerator for Tier-4+; Tier-5 requires "
            "the human gate before egress.",
        ),
        (
            "SentinelPersonaService",
            "Persona-bound automation.",
            "Lives in "
            "`Sentinel.Persona.Module/Services/SentinelPersonaService.cs`. "
            "Implements ProcessAsync and TrainPersonaAsync so every "
            "automated Sentinel action is bound to a sovereign persona. "
            "Exposes a gRPC contract through Sentinel.PersonaGrpcService "
            "for service-identity callers.",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/security.py SECURITY entries (threats, crypto, regulatory)
# ---------------------------------------------------------------------------

SECURITY_W02: dict[str, dict] = {
    "atomicswap": {
        "threats": [
            (
                "Tampering",
                "Adversary substitutes a different HTLC payload between "
                "initiation and anchoring.",
                "Every swap artefact is SHA-256 hashed at construction and "
                "the hash is re-verified against the KoreChain anchor "
                "receipt before the module returns success.",
            ),
            (
                "Information Disclosure",
                "Pre-image of the secret leaks to an adversary who then "
                "races the redemption.",
                "Pre-images are escrowed inside KoreVault under the "
                "initiator's persona scope; retrieval is LICK-gated, "
                "access-logged and bound to the swap_id.",
            ),
            (
                "Denial of Service",
                "Adversary floods the module with swap initiations to "
                "consume anchor bandwidth.",
                "Per-persona and per-corridor admission quotas enforced "
                "at the gRPC surface; SentinelPersona-bound rate limits.",
            ),
            (
                "Repudiation",
                "Counterparty denies that a participation occurred.",
                "Every ParticipateSwapAsync call produces a signed "
                "participation envelope retained by IAuditTrail and "
                "anchored on KoreChain.",
            ),
            (
                "Elevation of Privilege",
                "Caller attempts to redeem a swap they did not originate.",
                "Redemption requires the pre-image; the pre-image is "
                "KoreVault-escrowed and scoped to the initiator persona.",
            ),
            (
                "Spoofing",
                "Adversary claims a chain in the whitelist they do not "
                "control the HTLC on.",
                "Chain identity is verified through KoreChain binders; "
                "an unverified chain produces no anchor receipt and the "
                "swap is not admitted.",
            ),
        ],
        "crypto": [
            "SHA-256 secret-hash (RFC 6234) for HTLC pre-image commitment.",
            "HMAC-SHA256 (LICK) on every inbound gRPC call.",
            "ECDSA-secp256k1 signatures on Ethereum-family HTLC payloads.",
            "Ed25519 signatures on Solana HTLC payloads.",
            "ECDSA-secp256k1 on Bitcoin HTLC payloads with P2SH scripts.",
            "AES-256-GCM on KoreVault-escrowed pre-images at rest.",
            "TLS 1.3 with mutual authentication on every service-mesh hop.",
        ],
        "regulatory": [
            (
                "FATF Recommendation 15",
                "Virtual-asset service provider discipline on cross-chain " "activity.",
            ),
            (
                "FATF Recommendation 16 (Travel Rule)",
                "Originator and beneficiary data on cross-chain value transfers.",
            ),
            (
                "CPMI-IOSCO PFMI Principle 8",
                "Settlement finality discipline on cross-chain obligations.",
            ),
            (
                "Basel BCBS 239",
                "Risk-data aggregation and reporting for cross-chain exposures.",
            ),
            (
                "POPIA / GDPR Article 5",
                "Lawfulness and minimisation of persona data carried with the "
                "swap envelope.",
            ),
        ],
    },
    "tokenization-pipeline": {
        "threats": [
            (
                "Tampering",
                "Adversary modifies the deployed contract bytecode between "
                "launch and on-chain deployment.",
                "Every DeployTokenContractAsync and "
                "DeployTokenAcrossChainsAsync call anchors the bytecode "
                "hash on KoreChain before returning success; post-deploy "
                "VerifyContractAsync re-verifies the on-chain bytecode "
                "against the anchored hash.",
            ),
            (
                "Spoofing",
                "Caller forges a LickSignature on a TokenLaunchRequest.",
                "LICK signatures are HMAC-SHA256 under keys held in "
                "KoreVault; forgery requires key compromise, which is "
                "SentinelPersona-monitored.",
            ),
            (
                "Information Disclosure",
                "Ownership report leaks investor PII to an unauthorised " "consumer.",
                "GenerateOwnershipReportAsync redacts PII under the "
                "declared ReportOptions scope; regulator-bound exports "
                "carry a separate entitlement from issuer-bound exports.",
            ),
            (
                "Denial of Service",
                "Adversary floods the fractionalise surface to exhaust "
                "supply invariants.",
                "Per-token fraction envelopes cap the supply; "
                "FractionEngine short-circuits requests that would breach "
                "the envelope.",
            ),
            (
                "Elevation of Privilege",
                "Non-whitelisted wallet attempts a TransferRequest.",
                "WhitelistGate gates every transfer; a non-whitelisted "
                "wallet fails-closed with a compliance evidence artefact.",
            ),
            (
                "Repudiation",
                "Issuer denies a burn event after the fact.",
                "BurnRequest carries an AuthorizationCode and is "
                "retained in the burn-audit stream; BurnResult is KoreChain-"
                "anchored and exportable.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK signatures on every TokenLaunchRequest, "
            "CoinLaunchRequest, MintTokens and BurnTokens call.",
            "SHA-256 contract-bytecode anchoring on KoreChain.",
            "ECDSA-secp256k1 on Ethereum-family token deployments.",
            "Ed25519 on Solana-native token deployments.",
            "AES-256-GCM on KoreVault-retained issuer evidence packs.",
            "TLS 1.3 with mutual authentication on every gRPC hop.",
        ],
        "regulatory": [
            (
                "Regulation D / Regulation S (SEC)",
                "Applicability to securities-classified tokens in US-"
                "facing issuances.",
            ),
            (
                "MiCA (EU) Title III + Title IV",
                "Applicability to asset-referenced and e-money tokens in "
                "EU-facing issuances.",
            ),
            (
                "FATF Recommendation 16 (Travel Rule)",
                "Originator and beneficiary data on transfers of virtual " "assets.",
            ),
            (
                "CPMI-IOSCO PFMI Principle 11",
                "Central-securities-depository discipline on digital " "asset custody.",
            ),
            (
                "POPIA / GDPR Article 5",
                "Lawful, minimised processing of investor and custodian "
                "persona data.",
            ),
        ],
    },
    "korecard-stack": {
        "threats": [
            (
                "Information Disclosure",
                "Raw PAN egress from CardTokenVault into a downstream " "consumer.",
                "GetCardPANAsync is access-key + purpose gated and "
                "logged to TokenAccessLog; other consumers read tokens "
                "only. PCI-scope boundary is enforced at the vault.",
            ),
            (
                "Spoofing",
                "Caller forges a LICK envelope on a scheme-bound "
                "authorisation call.",
                "CardNetworkLickAuthenticationService validates every "
                "LICK envelope against KoreVault-held issuer keys before "
                "the call is egressed to the scheme adapter.",
            ),
            (
                "Tampering",
                "Adversary modifies a cryptogram between the vault and " "the network.",
                "ARQC / ARPC cryptograms are HSM-generated, carry a "
                "sequence counter and are validated by "
                "ValidateCryptogramAsync at the vault boundary before "
                "network submission.",
            ),
            (
                "Denial of Service",
                "Adversary floods the authorisation surface to exhaust "
                "network-adapter bandwidth.",
                "Per-merchant and per-scheme admission quotas at the "
                "CardGatewayCoordinator; AiEnhancedCardGateway routes to "
                "the optimal adapter under load.",
            ),
            (
                "Repudiation",
                "Merchant denies a capture after the fact.",
                "CaptureTransactionAsync produces a CaptureResult "
                "retained in KoreAudit and anchored on KoreChain; "
                "PartialCaptureAsync is similarly evidenced.",
            ),
            (
                "Elevation of Privilege",
                "Cardholder attempts to escalate card limits.",
                "SetCardLimitsAsync is LICK-gated against the sovereign "
                "operator persona; limit changes produce a KoreAudit "
                "event.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK envelopes on every scheme-bound call.",
            "HSM-backed ARQC / ARPC cryptograms (EMV 4.x, ISO/IEC 9564).",
            "3-D Secure 2.x authentication on cardholder flows that " "require it.",
            "TLS 1.3 with mutual authentication on every scheme-adapter " "hop.",
            "AES-256-GCM on vaulted PAN and cryptogram material at rest.",
            "Key rotation through RotateEncryptionKeyAsync under the "
            "sovereign key custodian's schedule.",
        ],
        "regulatory": [
            (
                "PCI DSS v4.0 Requirements 3 + 4",
                "Cardholder data at rest and in transit.",
            ),
            (
                "PCI 3DS (3-D Secure)",
                "Cardholder authentication on liability-shifted flows.",
            ),
            (
                "EMV 4.x + EMVCo Payment Tokenisation Framework",
                "Cryptogram and network-token discipline.",
            ),
            (
                "Visa Core Rules + MasterCard Rules + Amex OperRegs",
                "Scheme-specific operational discipline on the Gateway.",
            ),
            (
                "FATF Recommendation 16 (Travel Rule)",
                "Applicability to card-linked cross-border transfers.",
            ),
        ],
    },
    "sentinel-extensions": {
        "threats": [
            (
                "Tampering",
                "Adversary modifies an evidence pack between generation "
                "and regulator disclosure.",
                "EvidencePackGenerator emits SHA-256 hashed evidence "
                "retained immutably in AzureBlobStorageService; the "
                "hash is anchored on KoreChain.",
            ),
            (
                "Repudiation",
                "Counterparty denies receipt of a tier escalation.",
                "BankEscalationRouter retains per-tier egress envelopes "
                "and the NarrativeChangeDetector event stream; every "
                "egress is KoreAudit-retained.",
            ),
            (
                "Denial of Service",
                "Adversary floods the inbound signal surface to force "
                "false armings.",
                "InboundSignalProcessor admits signals only on the "
                "ARMING rule (four-part conjunction). Per-source quotas "
                "at the ingress; Sentinel base-module posture escalates "
                "a ingress breach.",
            ),
            (
                "Information Disclosure",
                "Regulator-bound evidence pack leaks internal "
                "counterparty identities.",
                "RegulatorBriefingGenerator composes tier-5 material "
                "under a redaction envelope scoped to the jurisdiction; "
                "regulator-bound exports are entitlement-gated.",
            ),
            (
                "Elevation of Privilege",
                "Caller attempts to advance a case to Tier-5 without the "
                "human gate.",
                "SentinelStateMachine refuses Tier-5 transitions without "
                "an explicit sovereign actor ack; the human gate is "
                "mode=SINGLE_STEP, required_actor-bound and non-delegable.",
            ),
            (
                "Spoofing",
                "Caller forges a SentinelCaseActionRequestDto under a "
                "service identity they do not hold.",
                "Workflow validator rejects unsigned requests; service-"
                "identity callers carry a LICK envelope bound to the "
                "persona.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK on every service-identity case-action.",
            "SHA-256 on every evidence artefact; hash anchored on " "KoreChain.",
            "AES-256-GCM on AzureBlobStorageService-retained evidence.",
            "TLS 1.3 with mutual authentication on every gRPC hop.",
            "Deterministic event ordering under KorePulse sequence.",
        ],
        "regulatory": [
            (
                "FATF Recommendation 20 (Suspicious Transaction Reports)",
                "Sentinel escalation feeds regulator-bound STR composition.",
            ),
            (
                "Basel BCBS 239",
                "Risk-data aggregation and escalation discipline.",
            ),
            (
                "CPMI-IOSCO PFMI Principles 15 + 17",
                "General business risk and operational risk on monitoring.",
            ),
            (
                "POPIA / GDPR Article 5 + 32",
                "Minimisation and security of persona data in evidence packs.",
            ),
            (
                "ISO/IEC 27001:2022 Annex A.16",
                "Information-security incident management.",
            ),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/operations.py OPERATIONS entries (SLOs, runbooks, observability, evidence)
# ---------------------------------------------------------------------------

OPERATIONS_W02: dict[str, dict] = {
    "atomicswap": {
        "slo": [
            (
                "Initiation latency p95",
                "\u2264 1.2 s",
                "gRPC request to HTLC-created receipt",
            ),
            (
                "Redemption latency p95",
                "\u2264 900 ms",
                "secret reveal to secondary anchor",
            ),
            (
                "Cross-chain finality",
                "\u2264 2 anchor windows",
                "source leg anchor to target leg anchor",
            ),
            (
                "Refund correctness",
                "100%",
                "every expired HTLC either redeemed or refunded",
            ),
            ("Anchor finality", "\u2264 8 s p95", "KoreChain anchor receipt verified"),
            (
                "Chain support parity",
                "10 chains",
                "Ethereum / Polygon / BSC / Avalanche / Arbitrum / Optimism / Base / Bitcoin / Tron / Solana",
            ),
        ],
        "runbooks": [
            (
                "Timelock approaching expiry without redemption",
                "SentinelTimerService emits a timelock-approaching event to KorePulse; the operator is paged to verify counterparty-side readiness before the refund path triggers.",
            ),
            (
                "Anchor receipt missing after HTLC creation",
                "AtomicSwapModuleService fails closed; the swap is held, the event is escalated via Sentinel, and the module does not return success until KoreChain confirms the anchor.",
            ),
            (
                "Secret-hash mismatch on redemption",
                "RedemptionRouter refuses the redemption, emits a mismatch event, and escalates via Sentinel; the swap remains in Participated state until the pre-image is presented correctly or the timelock expires.",
            ),
            (
                "Chain outside the quorum-provisioned support set",
                "HTLCBuilder refuses admission, the swap is rejected at initiation, and the operator is notified to request a governance-quorum expansion of the support set.",
            ),
            (
                "KoreVault pre-image retrieval failure at redemption time",
                "Redemption is held, the case is escalated via Sentinel, and the initiator persona is notified to present the pre-image via a sovereign re-entry path.",
            ),
        ],
        "observability": [
            "Prometheus: atomicswap_initiation_latency_seconds histogram per chain pair.",
            "Prometheus: atomicswap_redemption_latency_seconds histogram per chain pair.",
            "Prometheus: atomicswap_timelock_approaching_total counter per chain pair.",
            "Grafana: AtomicSwap Sovereign Overview dashboard (corridor, chain pair, state).",
            "KorePulse: atomicswap.initiated / participated / redeemed / refunded / cross-chain-complete events.",
            "KoreAudit: per-swap lifecycle trail retained for the sovereign cross-chain retention class.",
        ],
        "evidence": [
            (
                "Swap initiation envelope",
                "KoreChain anchor with swap_initiation + secret_hash + source_chain + target_chain artefacts",
            ),
            (
                "Participation envelope",
                "KoreChain anchor with swap_participation + participant address hash",
            ),
            (
                "Redemption envelope",
                "KoreChain anchor with redemption receipt + revealed secret",
            ),
            (
                "Refund envelope",
                "KoreChain anchor with refund receipt + refund_address",
            ),
            (
                "Cross-chain completion attestation",
                "KoreChain anchor with dual-leg completion binder",
            ),
        ],
    },
    "tokenization-pipeline": {
        "slo": [
            (
                "Issuance latency p95",
                "\u2264 3 s",
                "tokenise request to contract-deployed receipt",
            ),
            (
                "Launch latency p95",
                "\u2264 6 s",
                "launch request to per-chain deployment receipt",
            ),
            (
                "Transfer admission",
                "100%",
                "every transfer gated by whitelist + restrictions",
            ),
            (
                "Supply invariant",
                "0 drift",
                "mint + burn + fractionalise balance to total supply",
            ),
            (
                "Multi-chain parity",
                "100%",
                "deployed addresses match per chain in the MultiChain register",
            ),
            (
                "Valuation freshness",
                "\u2264 60 s",
                "latest KoreOracle valuation retained",
            ),
        ],
        "runbooks": [
            (
                "Contract deployment verification failure",
                "VerifyContractAsync refuses the post-deploy attestation; the token is marked non-operable, and the issuer persona is paged to re-deploy under a new launch envelope.",
            ),
            (
                "Whitelist gate miss on a transfer",
                "TransferRequest is rejected; an ops evidence pack is composed and handed to Sentinel for compliance review; the whitelisted set is re-verified against the compliance authority.",
            ),
            (
                "Supply-invariant drift detected",
                "FractionEngine short-circuits further fractionalise / redeem calls; SentinelTimerService begins the Tier-1 window; the operator reconciles mint + burn + fractionalise against the total supply register.",
            ),
            (
                "Multi-chain address parity miss",
                "DeployTokenAcrossChainsAsync halts the further legs; the operator triggers a re-deploy on the missing chains under the same launch envelope, preserving the LICK signature.",
            ),
            (
                "Custody-transfer without KoreVault acknowledgement",
                "TransferCustodyAsync is held; the outbound custodian envelope is composed but not released until KoreVault returns a signed acknowledgement.",
            ),
        ],
        "observability": [
            "Prometheus: tokenization_issuance_latency_seconds histogram per asset type.",
            "Prometheus: tokenization_transfer_admission_total counter (admitted / rejected).",
            "Prometheus: tokenization_supply_invariant_drift_gauge per token.",
            "Grafana: Tokenization Sovereign Overview dashboard (asset type, chain, custodian).",
            "KorePulse: tokenization.launched / transferred / burned / fractionalised / redeemed events.",
            "KoreAudit: per-token lifecycle retained for the sovereign digital-asset retention class.",
        ],
        "evidence": [
            (
                "Token launch envelope",
                "KoreChain anchor with LICK-signed TokenLaunchRequest + deployment hash",
            ),
            (
                "Multi-chain deploy attestation",
                "KoreChain anchor with per-chain address set",
            ),
            (
                "Transfer evidence pack",
                "KoreAudit record with TransferRequest + whitelist verdict",
            ),
            (
                "Burn attestation",
                "KoreChain anchor with BurnRequest + AuthorizationCode + BurnResult",
            ),
            (
                "Valuation history envelope",
                "KoreOracle-signed ValuationHistory tranche",
            ),
        ],
    },
    "korecard-stack": {
        "slo": [
            (
                "Authorisation latency p95",
                "\u2264 450 ms",
                "request into Processor to network-decision surface",
            ),
            (
                "Tokenisation latency p95",
                "\u2264 180 ms",
                "card-enrol to vault-token receipt",
            ),
            (
                "Settlement completeness",
                "100%",
                "captured transactions settled within cycle",
            ),
            ("PCI-scope leakage", "0", "no raw PAN egress from CardTokenVault"),
            (
                "Fraud-check coverage",
                "100%",
                "every authorisation evaluated against the risk engine",
            ),
            (
                "3-D Secure coverage",
                "100%",
                "liability-shifted flows authenticated through 3DS 2.x",
            ),
        ],
        "runbooks": [
            (
                "Scheme adapter returning 5xx beyond the declared error budget",
                "AiEnhancedCardGateway re-routes candidate volume to a peer scheme where the issuer supports it; the failing adapter is drained and its health is escalated via Sentinel.",
            ),
            (
                "Cryptogram validation miss",
                "ValidateCryptogramAsync returns false; the authorisation is declined with a DeclineReason of cryptogram-mismatch and the event is retained in TokenAccessLog for forensic review.",
            ),
            (
                "Token-vault access-log spike on GetCardPANAsync",
                "SentinelPersonaService opens an investigation; the access-key is suspended pending operator ack; per-purpose quotas are reviewed.",
            ),
            (
                "Recurring payment batch stall",
                "ProcessRecurringPaymentAsync is run manually under an operator LICK; the stall cause is traced through the Processor queue and the scheduler is re-armed only after the batch is reconciled.",
            ),
            (
                "Settlement-file mismatch against the scheme",
                "SettleBatchAsync is held; the GetSettlementReportAsync is reconciled against the scheme-side file; the mismatch is evidenced for chargeback purposes.",
            ),
        ],
        "observability": [
            "Prometheus: korecard_authorisation_latency_seconds histogram per scheme.",
            "Prometheus: korecard_tokenisation_latency_seconds histogram per scheme.",
            "Prometheus: korecard_fraud_check_coverage_ratio gauge.",
            "Prometheus: korecard_pan_access_total counter per purpose.",
            "Grafana: KoreCard Sovereign Overview dashboard (scheme, corridor, merchant class).",
            "KorePulse: korecard.issued / activated / authorised / captured / refunded / reversed events.",
            "KoreAudit: per-card and per-transaction retention under the sovereign card retention class.",
        ],
        "evidence": [
            (
                "Card issuance envelope",
                "KoreChain anchor with CardIssuanceResult + scheme + token reference",
            ),
            (
                "Authorisation envelope",
                "KoreAudit record with AuthorizationRequest + AuthorizationResult + network response",
            ),
            (
                "Capture + settlement envelope",
                "KoreChain anchor with CaptureResult + SettlementResult",
            ),
            (
                "Refund envelope",
                "KoreAudit record with RefundRequest + RefundResult + reason",
            ),
            (
                "Cryptogram validation log",
                "TokenAccessLog entry per cryptogram with ARQC / ARPC outcome",
            ),
        ],
    },
    "sentinel-extensions": {
        "slo": [
            (
                "Case action latency p95",
                "\u2264 350 ms",
                "submit to state-machine decision",
            ),
            (
                "Arming decision latency p95",
                "\u2264 700 ms",
                "inbound signal to arming verdict",
            ),
            (
                "Evidence-pack completeness",
                "100%",
                "every tier transition produces a full evidence pack",
            ),
            ("SLA miss rate", "\u2264 0.5%", "tier SLA windows honoured"),
            (
                "Idempotency collision",
                "0",
                "duplicate request-id short-circuits to prior response",
            ),
            ("Human gate latency", "\u2264 15 min", "Tier-5 readiness to human ack"),
        ],
        "runbooks": [
            (
                "SLA deadline approaching without operator action",
                "SentinelTimerService emits a deadline-approaching event to KorePulse; the operator on duty is paged; if the SLA breaches, the state machine advances to the next tier automatically.",
            ),
            (
                "Arming-rule conjunction short by one predicate",
                "InboundSignalProcessor emits a non-arming evidence event; the signal is not admitted; the upstream bank is asked to re-present the missing predicate before arming.",
            ),
            (
                "Evidence-pack hash mismatch",
                "SentinelDocumentService refuses retention; the case is held pending recomposition; any outbound tier material is withheld until the evidence pack is re-signed and re-anchored.",
            ),
            (
                "Tier-5 human gate not acknowledged within the declared window",
                "BankEscalationRouter withholds the regulator-bound egress; the human gate is re-notified through the operator backup channel; the case remains in Tier-5 readiness.",
            ),
            (
                "SentinelPersona drift",
                "SentinelPersonaService TrainPersonaAsync is withheld; the existing persona is frozen; any automated action under the drifting persona is suspended until retraining is signed off.",
            ),
        ],
        "observability": [
            "Prometheus: sentinel_extensions_case_action_latency_seconds histogram per tier.",
            "Prometheus: sentinel_extensions_arming_decision_latency_seconds histogram per source.",
            "Prometheus: sentinel_extensions_sla_breach_total counter per tier.",
            "Prometheus: sentinel_extensions_tier_transition_total counter (from \u2192 to).",
            "Grafana: Sentinel Extensions Sovereign Overview dashboard (tier, persona, corridor).",
            "KorePulse: sentinel.armed / escalated / tier-advanced / evidenced / closed events.",
            "KoreAudit: per-case immutable trail retained for the sovereign monitoring retention class.",
        ],
        "evidence": [
            (
                "Arming evidence pack",
                "InboundSignalProcessor-emitted bundle with settlementConfirmed + beneficiary + amount + rejectReturned predicates",
            ),
            (
                "Tier transition envelope",
                "SentinelStateMachine-emitted envelope with from-tier, to-tier and reason",
            ),
            (
                "Per-tier outbound material",
                "RegulatorBriefingGenerator / SentinelDocumentService composed document",
            ),
            (
                "Evidence-pack hash anchor",
                "KoreChain anchor with SHA-256 evidence-pack hash",
            ),
            (
                "Human-gate ack envelope",
                "Sovereign actor LICK-signed ack retained in KoreAudit",
            ),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/interfaces.py INTERFACES entries
# Each tuple: (title, lang, code_block)
# ---------------------------------------------------------------------------

INTERFACES_W02: dict[str, list[tuple[str, str, str]]] = {
    "atomicswap": [
        (
            "5.1 gRPC — InitiateSwap",
            "proto",
            """\
// AtomicSwap.Module/Protos/atomicswap.proto
service AtomicSwap {
  rpc InitiateSwap (SwapInitiationRequest) returns (SwapInitiationResult);
  rpc ParticipateSwap (SwapParticipationRequest) returns (SwapParticipationResult);
  rpc RedeemSwap (SwapRedemptionRequest) returns (SwapRedemptionResult);
  rpc RefundSwap (SwapRefundRequest) returns (SwapRefundResult);
  rpc CreateCrossChainSwap (CrossChainSwapRequest) returns (CrossChainSwapResult);
  rpc CompleteCrossChainSwap (CrossChainCompletionRequest) returns (CrossChainCompletionResult);
}

message SwapInitiationRequest {
  string initiator_address = 1;
  string participant_address = 2;
  string source_chain = 3;        // ethereum | polygon | bsc | avalanche | arbitrum | optimism | base | bitcoin | tron | solana
  string target_chain = 4;
  string source_amount = 5;       // decimal as string for wire precision
  string source_currency = 6;
  string target_amount = 7;
  string target_currency = 8;
  int64  timelock_seconds = 9;    // default 86400
  string lick_signature = 10;     // HMAC-SHA256 LICK envelope
}""",
        ),
        (
            "5.2 REST — Redeem a swap with the revealed pre-image",
            "bash",
            """\
curl -sS -X POST "https://korenet.api/atomicswap/swaps/KORE20260421SW4PRED33M12/redeem" \\
  -H "Authorization: Bearer $KOREID_TOKEN" \\
  -H "X-LICK-Signature: $(kore-lick sign --key prod/atomicswap/2026 --body '{}')" \\
  -H "Content-Type: application/json" \\
  -d '{
        "swap_id": "KORE20260421SW4PRED33M12",
        "secret":  "5f4dcc3b5aa765d61d8327deb882cf99b2c1a7e3",
        "redeemer_address": "0xA1b2C3d4E5f6A7b8C9d0E1f2A3b4C5d6E7f8A9b0",
        "uetr":    "9c4b1a2d3e5f6071829384a5b6c7d8e9f012"
      }'""",
        ),
        (
            "5.3 Redemption receipt — signed envelope",
            "json",
            """\
{
  "swap_id": "KORE20260421SW4PRED33M12",
  "redemption_receipt": {
    "redeemer_address": "0xA1b2C3d4E5f6A7b8C9d0E1f2A3b4C5d6E7f8A9b0",
    "secret_hash": "d1f4a5e6b7c8091a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f708192",
    "source_chain": "ethereum",
    "target_chain": "polygon",
    "amount": "1.250000000000000000",
    "currency": "ETH",
    "transaction_hash": "0x9e3c1d2a4b5c6d7e8f901a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f",
    "redeemed_at": "2026-04-21T20:14:07Z"
  },
  "kore_chain_anchor": {
    "generated_id": "KORE-20260421-RED33M12X7A9",
    "pid": "PID-REDEEM-20260421201407-RED33M12",
    "tx_id": "kore-chain://anchor/0x7c2b1a9d3e5f4c6b8a0d2e4f6080a2c4e6f8091a2b3c4d5e6f708192a3b4c5d6"
  },
  "uetr": "9c4b1a2d3e5f6071829384a5b6c7d8e9f012",
  "lick_envelope": {
    "key_id": "lick://prod/atomicswap/2026",
    "algorithm": "HMAC-SHA256",
    "signature_hex": "4e7a1c2b3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4c"
  }
}""",
        ),
    ],
    "tokenization-pipeline": [
        (
            "5.1 gRPC — TokenizeAsset",
            "proto",
            """\
// Tokenization.Module/Protos/tokenization.proto
service Tokenization {
  rpc TokenizeAsset (TokenizeAssetRequest) returns (TokenizeResult);
  rpc TransferToken (TransferRequest) returns (TransferResult);
  rpc FractionalizeToken (FractionalizeRequest) returns (FractionResult);
  rpc RedeemFractions (RedeemRequest) returns (RedeemResult);
  rpc DeployTokenContract (DeployContractRequest) returns (DeployResult);
}

message TokenizeAssetRequest {
  string asset_type = 1;            // real_estate | bond | equity | commodity | invoice
  string asset_id = 2;
  string name = 3;
  string symbol = 4;
  string total_supply = 5;          // decimal as string
  string owner_wallet = 6;
  TokenMetadata metadata = 7;
  TokenizationOptions options = 8;
}

message TokenizationOptions {
  bool fractionalizable = 1;
  bool transferable = 2;
  bool burnable = 3;
  string compliance_standard = 4;   // reg-d | reg-s | mica-art | ucits
  string chain = 5;                 // ethereum | polygon | bsc | avalanche | arbitrum | optimism | base | tron | solana
}""",
        ),
        (
            "5.2 REST — Launch a token under a LICK signature",
            "bash",
            """\
curl -sS -X POST "https://korenet.api/tokenlaunch/launch" \\
  -H "Authorization: Bearer $KOREID_TOKEN" \\
  -H "Content-Type: application/json" \\
  -d '{
        "name":            "Sovereign Treasury Receipt",
        "symbol":          "KSTR",
        "total_supply":    "10000000.000000000000000000",
        "decimals":        18,
        "chain":           "polygon",
        "deployer_address":"0xD3f4A5b6C7d8E9f01a2B3c4D5e6F7a8B9c0D1e2F",
        "token_type":      "ERC20",
        "properties": {
          "compliance_standard": "reg-d",
          "fractionalizable":   true,
          "transferable":       true,
          "burnable":           true
        },
        "lick_signature": "a1b2c3d4e5f6708192a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4c5d6e7f809"
      }'""",
        ),
        (
            "5.3 Tokenisation + launch receipt",
            "json",
            """\
{
  "token_id": "KSTR-polygon-20260421-TKZ8D2A9F1",
  "contract_address": "0x4F6e7A8b9C0d1E2f3A4b5C6d7E8f9012a3b4c5d6",
  "chain": "polygon",
  "deployed_at": "2026-04-21T20:17:33Z",
  "total_supply": "10000000.000000000000000000",
  "compliance_standard": "reg-d",
  "custodian_id": "custodian:prod/korevault-ssa-2026",
  "kore_chain_anchor": {
    "generated_id": "KORE-20260421-LNCH8D2A9F1X",
    "tx_id": "kore-chain://anchor/0xa3b4c5d6e7f8091a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f708192"
  },
  "uetr": "1c2d3e4f506172a3b4c5d6e7f8091a2b3c4d",
  "multi_chain_addresses": {
    "polygon":  "0x4F6e7A8b9C0d1E2f3A4b5C6d7E8f9012a3b4c5d6",
    "arbitrum": "0xB1c2D3e4F506172a3B4c5D6e7F8091a2B3c4D5e6",
    "base":     "0x91a2B3c4D5e6F7a8B9c0D1e2F3a4B5c6D7e8F901"
  }
}""",
        ),
    ],
    "korecard-stack": [
        (
            "5.1 gRPC — Authorise a card transaction",
            "proto",
            """\
// CardProcessor.Module/Protos/cardprocessor.proto
service CardProcessor {
  rpc AuthorizeTransaction (AuthorizationRequest) returns (AuthorizationResult);
  rpc CaptureTransaction   (CaptureRequest)       returns (CaptureResult);
  rpc RefundTransaction    (RefundRequest)        returns (RefundResult);
  rpc ReverseTransaction   (ReversalRequest)      returns (ReversalResult);
  rpc Perform3DSAuthentication (ThreeDSRequest)   returns (ThreeDSResult);
}

message AuthorizationRequest {
  string card_token    = 1;   // CardTokenVault reference, never the raw PAN
  string amount        = 2;   // decimal as string
  string currency      = 3;
  string merchant_id   = 4;
  string order_id      = 5;
  map<string, string> metadata = 6;
  string lick_signature = 7;  // HMAC-SHA256 LICK envelope from the calling PSP
}""",
        ),
        (
            "5.2 REST — Tokenise a PAN into the CardTokenVault",
            "bash",
            """\
curl -sS -X POST "https://korenet.api/cardtokenvault/tokens" \\
  -H "Authorization: Bearer $KOREID_TOKEN" \\
  -H "X-LICK-Signature: $(kore-lick sign --key prod/cardtokenvault/2026 --body @enrol.json)" \\
  -H "Content-Type: application/json" \\
  -d @- << 'JSONEOF'
{
  "card_number":    "4111111111111111",
  "expiry_month":   "12",
  "expiry_year":    "2029",
  "cvv":            "123",
  "cardholder_name":"A Sovereign Cardholder",
  "customer_id":    "cus_KORE_7b3c2a1d4e5f6071",
  "metadata": {
    "issuance_corridor": "ZA",
    "sovereign_class":   "sovereign-operator"
  }
}
JSONEOF""",
        ),
        (
            "5.3 Authorisation + network token response",
            "json",
            """\
{
  "authorization_id": "auth_KORE_4e7a1c2b3d4e5f6a",
  "authorization_code": "APR7D2",
  "status": "APPROVED",
  "authorized_amount": "149.75",
  "currency": "USD",
  "expires_at": "2026-04-28T20:19:04Z",
  "scheme": "visa",
  "network_token_id": "ntok_visa_8F2A3B4C5D6E7F8091A2B3C4D5E6F708",
  "cryptogram": {
    "algorithm": "EMV-ARQC",
    "value_hex": "9F26080A1B2C3D4E5F607182",
    "sequence_counter": 17
  },
  "fraud_check": {
    "risk_score": 14,
    "decision": "ALLOW",
    "policy_ref": "koreorchestrator://card/risk/v7"
  },
  "kore_chain_anchor": {
    "generated_id": "KORE-20260421-AUTH4E7A1C2B",
    "tx_id": "kore-chain://anchor/0xb4c5d6e7f8091a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f708192a3"
  },
  "uetr": "2d3e4f506172a3b4c5d6e7f8091a2b3c4d5e"
}""",
        ),
    ],
    "sentinel-extensions": [
        (
            "5.1 Contract — SentinelCaseActionRequestDto",
            "json",
            """\
{
  "request_id": "req_KORE_1a2b3c4d5e6f708192a3b4c5d6e7f809",
  "case_id": "case_KORE_7f8091a2b3c4d5e6",
  "tier_from": "OPERATIONS_ESCALATION",
  "tier_to":   "COMPLIANCE_NOTICE",
  "actor": {
    "kore_id":       "koreid://prod/sovereign-operator/2026",
    "persona":       "sentinel.operator.sovereign",
    "entitlement":   "sentinel.escalation.tier.advance",
    "lick_signature":"cd3e4f506172a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c"
  },
  "reason": "UNEXPLAINED_NON_RESPONSE",
  "evidence_refs": [
    "evidence://pack/sentinel/case_KORE_7f8091a2b3c4d5e6/technical-inquiry",
    "evidence://pack/sentinel/case_KORE_7f8091a2b3c4d5e6/ops-evidence"
  ],
  "sla_ref": "sla://prod/sentinel/tier-3/120h",
  "uetr": "3e4f506172a3b4c5d6e7f8091a2b3c4d5e6f"
}""",
        ),
        (
            "5.2 REST — Evaluate an inbound signal against the arming rule",
            "bash",
            """\
curl -sS -X POST "https://korenet.api/sentinel/inbound/evaluate" \\
  -H "Authorization: Bearer $KOREID_TOKEN" \\
  -H "Content-Type: application/json" \\
  -d '{
        "signal_id": "sig_KORE_9a8b7c6d5e4f3021",
        "settlement_confirmed": true,
        "beneficiary": {
          "kore_id": "koreid://prod/institutional-beneficiary/2026",
          "account": "ZA-ZAR-5020-1437-6691",
          "iban":    "GB82WEST12345698765432"
        },
        "amount":    "2500000.00",
        "currency":  "USD",
        "kore_id":   "koreid://prod/institutional-originator/2026",
        "reject_returned": false,
        "uetr": "4f506172a3b4c5d6e7f8091a2b3c4d5e6f70"
      }'""",
        ),
        (
            "5.3 Arming verdict envelope",
            "json",
            """\
{
  "signal_id": "sig_KORE_9a8b7c6d5e4f3021",
  "armed": true,
  "arming_predicates": {
    "settlement_confirmed": true,
    "beneficiary_identified": true,
    "amount_correlated": true,
    "reject_returned": false
  },
  "case_id": "case_KORE_b3c4d5e6f708192a",
  "tier_initial": "OBSERVATION",
  "sla_deadline": "2026-04-22T20:21:18Z",
  "evidence_pack_ref": "evidence://pack/sentinel/case_KORE_b3c4d5e6f708192a/arming",
  "kore_chain_anchor": {
    "generated_id": "KORE-20260421-ARMB3C4D5E6",
    "tx_id": "kore-chain://anchor/0xc5d6e7f8091a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4"
  },
  "uetr": "4f506172a3b4c5d6e7f8091a2b3c4d5e6f70"
}""",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/adjacency.py ADJACENCY entries (upstream / downstream tuples)
# Each tuple: (module_slug, interaction_description)
# ---------------------------------------------------------------------------

ADJACENCY_W02: dict[str, dict[str, list[tuple[str, str]]]] = {
    "atomicswap": {
        "upstream": [
            (
                "koreid",
                "Counterparty persona binding for initiator and participant; entitlement tokens on every inbound call.",
            ),
            (
                "korevault",
                "HSM-backed escrow of initiator pre-images; signed retrieval on redemption.",
            ),
            (
                "koreoracle",
                "Per-chain price feeds consumed to validate source/target amount symmetry.",
            ),
            ("korenet-api", "Sovereign admission surface for external counterparties."),
            ("lick", "HMAC-SHA256 LICK envelopes on every service-mesh hop."),
        ],
        "downstream": [
            ("korechain", "AnchorTamperLockAsync on every HTLC lifecycle event."),
            (
                "koreaudit",
                "Per-swap lifecycle trail retained under the cross-chain retention class.",
            ),
            (
                "sentinel",
                "Timelock-breach, secret-hash-mismatch and chain-outside-support escalations.",
            ),
            (
                "sovereignescrow",
                "Composition with escrow primitives on swap-into-escrow flows.",
            ),
            (
                "paymentfinality",
                "Coupling on ramp-terminated swaps where the final leg crystallises a fiat obligation.",
            ),
            (
                "korepulse",
                "Event bus for initiated / participated / redeemed / refunded / cross-chain-complete signals.",
            ),
        ],
    },
    "tokenization-pipeline": {
        "upstream": [
            (
                "koreid",
                "Issuer and custodian persona binding; per-wallet KoreID resolution on transfers.",
            ),
            (
                "korevault",
                "HSM-backed issuer and custodian key custody; evidence-pack retention on issuance.",
            ),
            ("koreoracle", "Per-token valuation feeds and multi-chain fee oracles."),
            (
                "lick",
                "HMAC-SHA256 LICK envelopes on every TokenLaunchRequest / MintTokens / BurnTokens call.",
            ),
            (
                "regulatorygateway",
                "Jurisdictional compliance-standard resolution and regulator entitlement.",
            ),
        ],
        "downstream": [
            (
                "korechain",
                "Contract-deployment anchoring and per-lifecycle attestation.",
            ),
            ("sentinel", "Compliance-gate and supply-invariant escalations."),
            (
                "koreledger",
                "Posting of mint / burn / transfer events into the sovereign ledger.",
            ),
            ("stablecoin", "Peg-adjacent issuance coordination for ART / EMT tokens."),
            (
                "paymentfinality",
                "Crystallisation of transfer obligations against fiat legs.",
            ),
            (
                "koreaudit",
                "Per-token lifecycle retention under the digital-asset retention class.",
            ),
        ],
    },
    "korecard-stack": {
        "upstream": [
            (
                "koreid",
                "Cardholder persona binding; issuance and activation gated by KoreID entitlement.",
            ),
            (
                "korevault",
                "HSM-backed issuer key custody for cryptograms and network-token provisioning.",
            ),
            (
                "koreoracle",
                "Scheme-side configuration and interchange feeds consumed by AiEnhancedCardGateway.",
            ),
            (
                "lick",
                "HMAC-SHA256 LICK envelopes on every scheme-bound call via CardNetworkLickAuthenticationService.",
            ),
            (
                "regulatorygateway",
                "PCI DSS v4.0 scope boundaries and scheme-rule attestation.",
            ),
        ],
        "downstream": [
            (
                "koreledger",
                "Posting of authorisation, capture, settlement, refund and reversal events.",
            ),
            (
                "paymentfinality",
                "Crystallisation of card-settlement obligations against the merchant's acquiring leg.",
            ),
            ("sentinel", "Fraud, chargeback and PCI-scope-leak escalations."),
            (
                "koreaudit",
                "Per-card and per-transaction retention under the card retention class.",
            ),
            (
                "korechain",
                "Anchoring of issuance, authorisation, capture, settlement and reversal envelopes.",
            ),
            (
                "korepulse",
                "Transaction-grain observability and fraud-decision signals.",
            ),
        ],
    },
    "sentinel-extensions": {
        "upstream": [
            (
                "sentinel",
                "Enforcement posture and base-module signal bus consumed by the extensions surface.",
            ),
            (
                "koreid",
                "Sovereign actor identity on every case action; persona binding on human-gate ack.",
            ),
            (
                "korenet-api",
                "Inbound signal admission surface from upstream banks and correspondents.",
            ),
            ("lick", "HMAC-SHA256 LICK envelopes on service-identity case actions."),
            (
                "korevault",
                "Key custody for evidence-pack signing and regulator-bound egress.",
            ),
        ],
        "downstream": [
            (
                "korepulse",
                "Tiered event bus for armed / escalated / tier-advanced / evidenced / closed signals.",
            ),
            (
                "koreaudit",
                "Immutable per-case trail retained under the monitoring retention class.",
            ),
            (
                "koreledger",
                "Finality correlation on Tier-0 / Tier-1 cases that touch posted transactions.",
            ),
            ("korechain", "Anchoring of every tier transition and evidence-pack hash."),
            (
                "regulatorygateway",
                "Regulator-bound egress at Tier-5 readiness under human gate.",
            ),
            (
                "paymentfinality",
                "Crystallisation feedback on cases whose evidence touches finality discipline.",
            ),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/deployment.py DEPLOYMENT entries
# ---------------------------------------------------------------------------

DEPLOYMENT_W02: dict[str, dict[str, str]] = {
    "atomicswap": {
        "target": "AKS cluster `akskoreneet` \u2014 atomicswap namespace",
        "namespace": "atomicswap-prod",
        "runtime": ".NET 10 (`AtomicSwap.Module.csproj`) + gRPC",
        "image": "kmsacr.azurecr.io/atomicswap:v1.0.0-g94f6caf91e45",
        "replicas": "6 initiate / 6 participate / 4 redeem / 4 refund / 4 cross-chain-binder / 2 uetr-search",
        "resources": "2 vCPU / 4Gi per replica; HSM-backed pod for pre-image escrow retrieval",
    },
    "tokenization-pipeline": {
        "target": "AKS cluster `akskoreneet` \u2014 tokenization-pipeline namespace",
        "namespace": "tokenization-pipeline-prod",
        "runtime": ".NET 10 (`Tokenization.Module.csproj` + `TokenLaunch.Module.csproj`) + gRPC",
        "image": "kmsacr.azurecr.io/tokenization-pipeline:v1.0.0-g7a3ac22d1dab",
        "replicas": "6 tokenize / 4 launch / 8 transfer / 4 fractionalize / 4 valuation / 4 custody / 4 multi-chain-deploy / 2 report",
        "resources": "4 vCPU / 8Gi per multi-chain-deploy replica; NVMe-backed persistent volume for bytecode + ABI cache",
    },
    "korecard-stack": {
        "target": "AKS cluster `akskoreneet` \u2014 korecard-stack namespace (sub-namespaces per module)",
        "namespace": "korecard-orchestrator-prod / korecard-gateway-prod / cardtokenvault-prod / cardprocessor-prod",
        "runtime": ".NET 10 (`KoreCardOrchestrator.Module.csproj` + `KoreCardGateway.Module.csproj` + `CardTokenVault.Module.csproj` + `CardProcessor.Module.csproj`)",
        "image": "kmsacr.azurecr.io/korecard-stack:v1.0.0-g9f324579f74f (per-module tags cut from the stack manifest)",
        "replicas": "orchestrator 6 issue / 4 activate / 4 limits \u00b7 gateway 8 per scheme (visa / mc / amex / discover / unionpay) \u00b7 vault 6 tokenize / 4 cryptogram / 4 network-token \u00b7 processor 12 authorise / 8 capture / 6 settle / 4 refund / 4 recurring",
        "resources": "4 vCPU / 8Gi per processor replica; HSM-backed pod for vault cryptogram generation; dedicated mutual-TLS egress per scheme adapter",
    },
    "sentinel-extensions": {
        "target": "AKS cluster `akskoreneet` \u2014 sentinel-extensions namespace (sub-namespaces per module)",
        "namespace": "sentinel-escalation-prod / sentinel-inbound-prod / sentinel-persona-prod",
        "runtime": ".NET 10 (`Sentinel.Escalation.Module.csproj` + `Sentinel.Inbound.Module.csproj` + `Sentinel.Persona.Module.csproj`) + Azure Logic Apps + Azure Service Bus",
        "image": "kmsacr.azurecr.io/sentinel-extensions:v1.0.0-g04c07820fdbd (per-module tags cut from the stack manifest)",
        "replicas": "escalation 6 workflow / 4 state-machine / 4 sla / 4 document / 2 timer \u00b7 inbound 8 signal-processor / 4 evidence-pack / 4 sla-engine / 4 bank-router / 2 narrative-detector \u00b7 persona 4 process / 2 train",
        "resources": "2 vCPU / 4Gi per replica; NVMe-backed persistent volume for SentinelDbContext and evidence retention; dedicated Service Bus namespace for tier events",
    },
}


# ---------------------------------------------------------------------------
# content/appendices.py RISK_REGISTER entries
# Each tuple: (risk_id, description, inherent_rating, residual_control)
# ---------------------------------------------------------------------------

RISK_REGISTER_W02: dict[str, list[tuple[str, str, str, str]]] = {
    "atomicswap": [
        (
            "ASW-R-01",
            "Pre-image of a secret-hash leaks from initiator-side custody before redemption.",
            "High",
            "Pre-images escrowed inside KoreVault under HSM-backed AES-256-GCM; retrieval LICK-gated and access-logged; SentinelPersona monitors access patterns and short-circuits on anomaly.",
        ),
        (
            "ASW-R-02",
            "Timelock expires without redemption on one leg while the other leg has been redeemed.",
            "Medium",
            "TimelockEnforcer watches wall-clock against expiry; on expiry the refund path is the sole sovereign route; cross-chain binder requires both legs to reconcile.",
        ),
        (
            "ASW-R-03",
            "Chain outside the quorum-provisioned support set is requested for a leg.",
            "Low",
            "HTLCBuilder enforces the SupportedChains whitelist (Ethereum, Polygon, BSC, Avalanche, Arbitrum, Optimism, Base, Bitcoin, Tron, Solana); a request outside the set is rejected at initiation.",
        ),
        (
            "ASW-R-04",
            "KoreChain anchor receipt is missing after HTLC creation.",
            "Medium",
            "AtomicSwapModuleService fails closed; the swap is held and escalated via Sentinel; the module does not return success until the anchor is verified.",
        ),
        (
            "ASW-R-05",
            "Replay of a redemption call with the same swap_id.",
            "Low",
            "Swap_id is idempotency-keyed in the RedemptionRouter; duplicate submissions short-circuit to the prior attestation.",
        ),
    ],
    "tokenization-pipeline": [
        (
            "TKP-R-01",
            "Whitelist drift allows a non-whitelisted wallet to receive tokens.",
            "High",
            "WhitelistGate is evaluated on every TransferRequest under an authoritative read from GetWhitelistAsync; a drift detection triggers a Sentinel Tier-1 case.",
        ),
        (
            "TKP-R-02",
            "Supply invariant breaches during a fractionalise / redeem race.",
            "High",
            "FractionEngine enforces the total-supply invariant under a serialisable transaction; competing requests are short-circuited and the invariant drift gauge is monitored in real time.",
        ),
        (
            "TKP-R-03",
            "LICK signature forgery on a TokenLaunchRequest.",
            "High",
            "LICK signatures are HMAC-SHA256 under KoreVault-held issuer keys; forgery requires key compromise; SentinelPersonaService monitors signature patterns for anomalies.",
        ),
        (
            "TKP-R-04",
            "Multi-chain deploy partial failure leaves parity gaps across chains.",
            "Medium",
            "DeployTokenAcrossChainsAsync halts further legs on partial failure; the operator re-deploys the missing chains under the same launch envelope, preserving the LICK signature.",
        ),
        (
            "TKP-R-05",
            "Ownership report leaks investor PII beyond the regulator scope.",
            "Medium",
            "GenerateOwnershipReportAsync applies ReportOptions-scoped redaction; regulator-bound exports carry a separate entitlement from issuer-bound exports; access is KoreAudit-retained.",
        ),
    ],
    "korecard-stack": [
        (
            "KCS-R-01",
            "Raw PAN egress from CardTokenVault into a downstream consumer.",
            "High",
            "GetCardPANAsync is access-key + purpose gated, logged to TokenAccessLog, and rate-limited per persona; all other consumers read tokens only; PCI DSS scope is enforced at the vault boundary.",
        ),
        (
            "KCS-R-02",
            "Cryptogram replay or sequence-counter drift.",
            "Medium",
            "CryptogramEngine enforces per-transaction sequence counters under HSM-backed issuer keys; ValidateCryptogramAsync refuses replayed or drifted cryptograms; the decline is retained in TokenAccessLog.",
        ),
        (
            "KCS-R-03",
            "Scheme adapter outage beyond the declared error budget.",
            "Medium",
            "AiEnhancedCardGateway re-routes candidate volume to a peer scheme where the issuer supports it; the failing adapter is drained; Sentinel opens an ops case on prolonged outage.",
        ),
        (
            "KCS-R-04",
            "Recurring-payment batch processes duplicate charges on stall recovery.",
            "Medium",
            "ProcessRecurringPaymentAsync is idempotency-keyed on the RecurringId + period; a stall recovery re-runs only uncharged periods; the batch is reconciled against the authorisation ledger before commit.",
        ),
        (
            "KCS-R-05",
            "3-D Secure liability-shift evaded through adapter misconfiguration.",
            "High",
            "Perform3DSAuthenticationAsync is mandatory on liability-shifted flows; adapter configuration is KoreVault-retained and KoreChain-anchored; a bypass attempt is rejected and retained as an evidence event.",
        ),
    ],
    "sentinel-extensions": [
        (
            "SNE-R-01",
            "Inbound signal admitted without the full four-part arming conjunction.",
            "High",
            "InboundSignalProcessor.EvaluateArmingCondition enforces settlementConfirmed + beneficiary (account OR iban) + amount correlation + rejectReturned=false; a missing predicate produces a non-arming evidence event.",
        ),
        (
            "SNE-R-02",
            "Tier transition executed without a valid SLA breach or operator action.",
            "High",
            "SentinelStateMachine gates every transition against the SlaResolutionService verdict and the case's current tier; unauthorised transitions fail-closed and are evidenced.",
        ),
        (
            "SNE-R-03",
            "Evidence-pack hash mismatch between generation and regulator disclosure.",
            "High",
            "SentinelDocumentService SHA-256 hashes every evidence artefact, anchors the hash on KoreChain, and refuses retention on hash mismatch; regulator-bound egress verifies the hash against the anchor.",
        ),
        (
            "SNE-R-04",
            "Tier-5 escalation egressed without the human gate.",
            "High",
            "Tier-5 is human-gated in SentinelStateMachine; BankEscalationRouter withholds regulator-bound egress until the sovereign actor acknowledgement is retained; delegation is not permitted.",
        ),
        (
            "SNE-R-05",
            "Persona drift causes automated action under a misaligned identity.",
            "Medium",
            "SentinelPersonaService freezes the drifting persona, withholds TrainPersonaAsync until retraining is signed off, and suspends any automated action under the persona until reinstatement.",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/appendices.py REFERENCES entries
# ---------------------------------------------------------------------------

REFERENCES_W02: dict[str, list[str]] = {
    "atomicswap": [
        "FATF, *International Standards on Combating Money Laundering and the Financing of Terrorism & Proliferation*, Recommendations 15 and 16 (Travel Rule).",
        "CPMI-IOSCO, *Principles for Financial Market Infrastructures*, Principle 8 (Settlement Finality).",
        "Basel Committee on Banking Supervision, BCBS 239, *Principles for Effective Risk Data Aggregation and Risk Reporting*.",
        "RFC 6234, *US Secure Hash Algorithms (SHA and SHA-based HMAC and HKDF)*.",
        "RFC 8446, *The Transport Layer Security (TLS) Protocol Version 1.3*.",
        "RFC 9562, *Universally Unique IDentifiers (UUIDs)* \u2014 UETR derivation.",
        "BIP-199 / Hash Time-Locked Contracts (Bitcoin HTLC reference).",
        "ERC-20 / ERC-721 / ERC-1155 Ethereum Token Standards.",
        "`AtomicSwap.Module/Services/IAtomicSwapModuleService.cs` \u2014 internal contract.",
        "`AtomicSwap.Module/Services/AtomicSwapModuleService.cs` \u2014 internal implementation.",
        "KoreChain Anchoring Reference, `Common.Fabric/KoreChain/IKoreChainClient.cs`.",
        "KoreNet Whitepaper KN-WP-007, *KoreChain \u2014 Sovereign Double-Anchored Ledger*.",
        "KoreNet Whitepaper KN-WP-015, *KoreVault \u2014 Sovereign Key Custody*.",
    ],
    "tokenization-pipeline": [
        "SEC Regulation D / Regulation S \u2014 private placement and offshore offering rules.",
        "EU Regulation (EU) 2023/1114, *Markets in Crypto-Assets Regulation (MiCA)*, Titles III and IV.",
        "CPMI-IOSCO, *Principles for Financial Market Infrastructures*, Principle 11 (Central Securities Depositories).",
        "FATF Recommendation 16 (Travel Rule) on virtual-asset transfers.",
        "Protection of Personal Information Act (South Africa) / GDPR (EU) Article 5.",
        "ERC-20, ERC-721 and ERC-1400 Token Standards.",
        "EIP-3525 (Semi-Fungible Token) \u2014 applicability to fractionalisable tokens.",
        "`Tokenization.Module/Services/ITokenizationService.cs` \u2014 internal contract.",
        "`Tokenization.Module/Services/TokenizationService.cs` \u2014 internal implementation.",
        "`TokenLaunch.Module/Services/ITokenLaunchService.cs` \u2014 internal contract.",
        "`TokenLaunch.Module/Services/TokenLaunchService.cs` \u2014 internal implementation.",
        "KoreNet Whitepaper KN-WP-021, *Stablecoin \u2014 Sovereign Peg-Adjacent Issuance*.",
        "KoreNet Whitepaper KN-WP-015, *KoreVault \u2014 Sovereign Key Custody*.",
    ],
    "korecard-stack": [
        "PCI Security Standards Council, *PCI DSS v4.0*, Requirements 3 and 4.",
        "PCI 3DS (3-D Secure) Core Security Requirements.",
        "EMVCo, *EMV Integrated Circuit Card Specifications for Payment Systems v4.x*.",
        "EMVCo, *Payment Tokenisation Framework*.",
        "Visa Core Rules and Visa Product and Service Rules.",
        "MasterCard Rules.",
        "American Express Merchant Operating Guide (OperRegs).",
        "Discover Operating Regulations.",
        "UnionPay International Operating Regulations.",
        "ISO/IEC 7812 (PAN structure) and ISO/IEC 9564 (PIN management).",
        "`KoreCardOrchestrator.Module/Services/ICardOrchestrationService.cs` \u2014 internal contract.",
        "`KoreCardGateway.Module/Services/CardGatewayCoordinator.cs` \u2014 internal implementation.",
        "`CardTokenVault.Module/Services/ICardTokenVaultService.cs` \u2014 internal contract.",
        "`CardProcessor.Module/Services/ICardProcessorService.cs` \u2014 internal contract.",
        "KoreNet Whitepaper KN-WP-019, *KoreCard \u2014 Sovereign Card Persona Extension*.",
    ],
    "sentinel-extensions": [
        "FATF Recommendation 20, *Reporting of Suspicious Transactions*.",
        "Basel Committee on Banking Supervision, BCBS 239, *Principles for Effective Risk Data Aggregation and Risk Reporting*.",
        "CPMI-IOSCO, *Principles for Financial Market Infrastructures*, Principles 15 and 17 (General Business Risk, Operational Risk).",
        "Protection of Personal Information Act (South Africa) / GDPR (EU) Articles 5 and 32.",
        "ISO/IEC 27001:2022 Annex A.16 \u2014 Information-security incident management.",
        "ISO 20022 pacs.002 (Financial Institution to Financial Institution Payment Status Report) \u2014 inbound settlement confirmation reference.",
        "`Sentinel.Escalation.Module/Services/SentinelWorkflowService.cs` \u2014 internal implementation.",
        "`Sentinel.Escalation.Module/StateMachine/SentinelStateMachine.cs` \u2014 internal state engine.",
        "`Sentinel.Inbound.Module/Services/InboundSignalProcessor.cs` \u2014 internal arming rule.",
        "`Sentinel.Inbound.Module/Services/EvidencePackGenerator.cs` \u2014 internal evidence composer.",
        "`Sentinel.Persona.Module/Services/SentinelPersonaService.cs` \u2014 internal persona surface.",
        "KoreNet Whitepaper KN-WP-008, *Sentinel \u2014 Sovereign Monitoring and Enforcement*.",
        "KoreNet Whitepaper KN-WP-020, *KorePulse \u2014 Sovereign Signal Bus*.",
    ],
}
