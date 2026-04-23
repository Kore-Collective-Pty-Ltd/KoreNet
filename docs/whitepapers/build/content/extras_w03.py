"""
Parallel-10 worker W03 — four Tier A bespoke sovereign module white papers.

Each dict below mirrors the shape of the equivalent dict in extras.py and
extras_b3.py so expand.py merges base + batch 1/2 + batch 3 + parallel-10
worker dicts at runtime under a single collision-safe pipeline.

Modules covered (KN-WP-058 … KN-WP-061):
  - genesis-pipeline               — composite: PreGenesisReadiness +
                                     GenesisFinalization + PostGenesisVerification,
                                     anchored on the KORS.GoLive 19-section doctrine
  - sovereign-activation-services  — composite: the full SA suite
                                     (Approvals.SA + Bankserv.SA + Cases.SA +
                                     Channel.SA + Clearing.SA + Compliance.SA +
                                     GLControl.SA + Payments.SA + Sentinel.SA +
                                     Treasury.SA + VisibilityEngine.SA)
  - accountsorchestrator           — source: KoreNet.AccountsOrchestrator.Module
  - internationalreceptors         — source: InternationalReceptors.Module

All content is authored from the production codebase and the sovereign
operating doctrine of the Kore Nation. No placeholders, no ellipses, no
invented states.
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# modules.py MODULES entries
# ---------------------------------------------------------------------------

MODULES_W03: dict[str, dict] = {
    "genesis-pipeline": {
        "name": "GenesisPipeline",
        "tagline": "Sovereign three-phase activation pipeline — pre-genesis readiness, genesis finalization and post-genesis verification under the KORS.GoLive 19-section doctrine",
        "classification": "Core Platform · Sovereign Activation",
        "reference": "KN-WP-058",
        "pillars": [
            (
                "Pre-Genesis Readiness",
                "19-section readiness gate before any activation",
            ),
            ("Genesis Finalization", "Single atomic cut-over to the sovereign state"),
            ("Post-Genesis Verification", "Immutable attestation the state took"),
            (
                "Fail-Closed Gating",
                "Any gate red halts the pipeline without silent skip",
            ),
            ("LICK-Sealed Attestation", "Every gate outcome HMAC-SHA256 signed"),
            (
                "Triple-Anchored Handover",
                "KoreChain + BTC + ETH on the finalization record",
            ),
            ("Autonomous Handover", "Sentinel / GBCC / KORS armed before handover"),
        ],
        "flow": [
            "Readiness",
            "Validation",
            "Finalization",
            "Verification",
            "Handover",
        ],
        "integrations": [
            "kors",
            "sentinel",
            "gbcc",
            "koreorchestrator",
            "koreledger",
            "korechain",
            "koreaudit",
            "koreidentity",
            "lick",
            "regulatorygateway",
            "omniview",
            "korepulse",
        ],
        "metrics": [
            (
                "Readiness pass-rate",
                "100%",
                "all 19 sections green before finalization",
            ),
            (
                "Finalization latency p99",
                "≤ 180 s",
                "cut-over dispatch to sovereign state",
            ),
            (
                "Post-genesis verification",
                "100%",
                "every section independently attested",
            ),
            ("Autonomy floor", "ACTIVE/ARMED", "Sentinel + GBCC + KORS on handover"),
        ],
    },
    "sovereign-activation-services": {
        "name": "SovereignActivationServices",
        "tagline": "Sovereign Activation suite — eleven co-ordinated services that carry the Kore Nation from admission to settlement under a single sovereign envelope",
        "classification": "Core Platform · Sovereign Suite",
        "reference": "KN-WP-059",
        "pillars": [
            (
                "Single Sovereign Envelope",
                "One LICK-sealed envelope across all eleven services",
            ),
            (
                "Layered Quorum",
                "Approvals + Compliance + Sentinel dual-review at every step",
            ),
            (
                "End-to-End UETR",
                "One UETR from Channel admission to GLControl finality",
            ),
            ("Sentinel-Armed", "Sentinel.SA is ARMED for the full pipeline window"),
            ("Evidence-Backed", "Cases.SA retains the evidence pack per transaction"),
            (
                "VisibilityEngine Lens",
                "Per-consumer lens across every state transition",
            ),
            (
                "Sovereign Finality",
                "Payments.SA → Clearing.SA → GLControl.SA crystallisation chain",
            ),
        ],
        "flow": [
            "Admit",
            "Approve",
            "Screen",
            "Settle",
            "Post",
            "Visible",
            "Attest",
        ],
        "integrations": [
            "koreid",
            "korevault",
            "koreorchestrator",
            "koreledger",
            "korereconcile",
            "korechain",
            "koreaudit",
            "railsync",
            "paymentfinality",
            "sovereignescrow",
            "regulatorygateway",
            "corridormanagement",
            "lick",
            "omniview",
        ],
        "metrics": [
            (
                "End-to-end envelope latency p99",
                "≤ 2.4 s",
                "Channel admit → GLControl finality",
            ),
            ("Approvals dual-review", "100%", "every action carries m-of-n quorum"),
            (
                "Sentinel concurrence",
                "100%",
                "Sentinel.SA concurs before crystallisation",
            ),
            (
                "Envelope integrity",
                "100%",
                "single LICK envelope across all 11 services",
            ),
        ],
    },
    "accountsorchestrator": {
        "name": "AccountsOrchestrator",
        "tagline": "Sovereign parallel account-orchestration engine — synchronises the Kore Nation chart of accounts across every connected bank under fail-closed delta governance",
        "classification": "Core Platform · Account Orchestration",
        "reference": "KN-WP-060",
        "pillars": [
            (
                "Parallel Worker Pool",
                "Bulkheaded workers per connector, no cross-tenant blocking",
            ),
            ("Delta-Only Posting", "Only reconciled deltas reach the ledger"),
            (
                "Fail-Closed Reconciliation",
                "Unreconciled deltas halt, never drift silently",
            ),
            ("Bank-Side Connectors", "Uniform surface across every registered bank"),
            ("Evidence Retention", "Per-delta evidence envelope retained for audit"),
            (
                "APO Progression",
                "Every account posting progresses VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE",
            ),
            ("KoreChain Anchor", "Every reconciled delta anchored on KoreChain"),
        ],
        "flow": [
            "Poll",
            "Delta",
            "Reconcile",
            "Post",
            "Attest",
        ],
        "integrations": [
            "koreledger",
            "korereconcile",
            "korechain",
            "koreaudit",
            "koreorchestrator",
            "sentinel",
            "lick",
            "corridormanagement",
            "nostromanagement",
            "railsync",
            "paymentfinality",
        ],
        "metrics": [
            (
                "Delta reconciliation p95",
                "≤ 1.2 s",
                "bank statement → reconciled delta",
            ),
            ("Posting accuracy", "100%", "no posted delta without reconciliation"),
            ("Worker-pool saturation", "≤ 70%", "peak parallel worker utilisation"),
            ("Evidence retention", "7 years", "per-delta evidence retention class"),
        ],
    },
    "internationalreceptors": {
        "name": "InternationalReceptors",
        "tagline": "Sovereign inbound and outbound international fund receptors — port-managed admission and compliance-gated delivery across cross-border corridors",
        "classification": "Core Platform · Cross-Border Receptors",
        "reference": "KN-WP-061",
        "pillars": [
            (
                "Port-Managed Admission",
                "Receptor ports quorum-provisioned and posture-aware",
            ),
            (
                "Compliance Gate",
                "Every inbound leg passes the sovereign compliance gate",
            ),
            (
                "Debited Delivery",
                "Outbound leg settles only once the debit is confirmed",
            ),
            (
                "Corridor-Bound",
                "Receptor scope is corridor + counterparty, never global",
            ),
            (
                "Evidence Envelope",
                "Per-leg sanctions / source / destination evidence retained",
            ),
            ("APO Gated Release", "Inbound value released only at APO SPENDABLE"),
            (
                "KoreChain Anchor",
                "Every receptor leg anchored on KoreChain before delivery",
            ),
        ],
        "flow": [
            "Admit",
            "Screen",
            "Credit",
            "Debit",
            "Deliver",
            "Attest",
        ],
        "integrations": [
            "koreid",
            "korevault",
            "sentinel",
            "railsync",
            "koreledger",
            "korechain",
            "koreaudit",
            "regulatorygateway",
            "corridormanagement",
            "paymentfinality",
            "onofframp",
            "fx",
            "lick",
        ],
        "metrics": [
            ("Inbound admission p95", "≤ 1.5 s", "intake → compliance-gate clearance"),
            (
                "Outbound delivery p99",
                "≤ 6 s",
                "debit confirmation → beneficiary delivery",
            ),
            ("Compliance hit-rate", "100%", "every leg gated, no silent admission"),
            ("Reversal rate", "≤ 0.01%", "post-delivery reversals"),
        ],
    },
}


ORDER_W03: list[str] = [
    "genesis-pipeline",
    "sovereign-activation-services",
    "accountsorchestrator",
    "internationalreceptors",
]


# ---------------------------------------------------------------------------
# content/doctrine.py DOCTRINE entries (3-4 paragraph mandate prose)
# ---------------------------------------------------------------------------

DOCTRINE_W03: dict[str, str] = {
    "genesis-pipeline": """\
GenesisPipeline is the sovereign activation primitive of the Kore
Nation. It is the composite module — PreGenesisReadiness,
GenesisFinalization and PostGenesisVerification — that carries the
platform from a non-sovereign posture through the 19-section KORS.GoLive
doctrine into the armed sovereign state. No Kore Nation module reaches
production without traversing this pipeline, and no subsequent
finality operation is admitted unless the pipeline's PostGenesis
verification anchor is present on KoreChain. The pipeline is the
single gate between a platform that is merely running and a platform
that is constitutionally sovereign.

The pipeline's PreGenesisReadiness phase executes the 19 sections of
the KORS.GoLive doctrine — system validation, connector discovery,
messaging-rail deployment, institutional authority sync, global
transaction discovery, global correlation graph, global BIC bank
deployment, global entity merge, global orchestration, genesis rerun,
global ledger merge, ledger remediation, global payment recovery
sweep, bank-artifact automation, parity validation, corridor
re-activation, permanent monitoring, autonomous control handover and
final global report. Each section is gated fail-closed: a section
that does not return green halts the pipeline, the halt is LICK-sealed
and an incident is opened through Sentinel. No section is silently
skipped, no section is silently retried, and no section is allowed to
cross its envelope into the next section without the previous
section's attestation on KoreChain.

GenesisFinalization runs once and only once in the pipeline's life.
It is the atomic cut-over from the pre-sovereign state to the
sovereign state. Finalization dispatches under a quorum-signed
envelope, anchors the sovereign state triple on KoreChain, BTC and
ETH, arms Sentinel, arms GBCC and arms KORS itself, and publishes the
GlobalAutonomyState ACTIVE record. The sovereign operator quorum of
the Kore Society Sovereign DAO Cooperative is the constitutional
authority for this cut-over; the pipeline refuses to finalise
without the quorum-signed envelope present in the submission payload.
Post-genesis, the pipeline's PostGenesisVerification phase independently
re-executes every validation predicate from the readiness phase against
the now-sovereign state and anchors the verification attestation on
KoreChain as the signed evidence that the cut-over took.
""",
    "sovereign-activation-services": """\
SovereignActivationServices is the composite sovereign suite of the
Kore Nation. It is the eleven-service envelope — Approvals.SA,
Bankserv.SA, Cases.SA, Channel.SA, Clearing.SA, Compliance.SA,
GLControl.SA, Payments.SA, Sentinel.SA, Treasury.SA and
VisibilityEngine.SA — that carries a sovereign transaction from
channel admission through approval, screening, settlement, clearing,
posting, treasury coverage, general-ledger control and on-chain
visibility in a single LICK-sealed envelope. Every sovereign
transaction inside the Kore Nation traverses this suite, and no
sovereign transaction settles against the sovereign ledger unless
every one of the eleven services has issued a concurrence on its own
slice of the envelope.

The suite's doctrine is layered quorum. Channel.SA admits the
transaction against a corridor and a counterparty; Approvals.SA
composes the m-of-n approval quorum against the transaction class;
Compliance.SA screens the envelope against the sovereign sanctions,
KYC and regulatory matrix; Sentinel.SA arms the envelope for the
pipeline window and is the single authority that can halt any service
in the suite; Bankserv.SA dispatches to the bank-side rails;
Clearing.SA nets the obligation against the sovereign clearing set;
Payments.SA crystallises the payment-finality record; Treasury.SA
tests nostro coverage and drives corridor liquidity; GLControl.SA
posts the dual-entry record against the sovereign chart of accounts;
VisibilityEngine.SA composes the per-consumer lens; Cases.SA retains
the full evidence pack under the sovereign retention class. The
sovereign operator quorum of the Kore Society Sovereign DAO
Cooperative is accountable for every envelope; Sentinel.SA is armed
for the full pipeline window and logs any concurrence that does not
issue.

The suite is not a replacement for the lower-level Kore Nation
modules; it is the sovereign composition of those modules into one
envelope. Channel.SA consumes KoreID for counterparty binding,
KoreVault for evidence custody and CorridorManagement for corridor
envelopes; Payments.SA consumes PaymentFinality's crystallisation
primitive; Clearing.SA consumes SettlementClearing's netting surface;
GLControl.SA consumes KoreLedger's posting engine. What the suite
adds is the single-envelope discipline — one UETR across all eleven
services, one LICK envelope, one KoreChain anchor on the finality
record, one sovereign posture surfaced to KorePulse — so that a
sovereign transaction of the Kore Nation cannot cross any of the
eleven services without the envelope intact.
""",
    "accountsorchestrator": """\
AccountsOrchestrator is the sovereign parallel account-orchestration
engine of the Kore Nation. It is the single module authorised to
reconcile, post and anchor the ledger deltas that arrive from every
connected bank — domestic, correspondent and cross-border — under the
Kore Nation's sovereign chart of accounts. No bank-side movement
reaches the sovereign ledger without traversing this module, and no
delta is posted that has not first been reconciled against the
bank-side statement, the KoreLedger balance, the KoreChain anchor and
the Sentinel incident surface. The module is the single fail-closed
frontier between the bank-side view of the world and the sovereign
view of the world.

The orchestrator's architecture is built around a bulkheaded parallel
worker pool. Each connected bank is served by a dedicated worker
cohort; a worker cohort that slows, fails or posts unreconciled
deltas does not block the other cohorts, and the pool's saturation
is surfaced continuously to KorePulse. Each worker cohort pulls
deltas through the BankConnectorService, composes a per-delta
reconciliation envelope against the bank-side statement and the
KoreLedger state, stamps the envelope with a LICK HMAC-SHA256 seal,
anchors the envelope on KoreChain and only then releases the posting
to the sovereign ledger. A delta that cannot be reconciled is held;
the hold is opened as a Sentinel incident and escalated through the
sovereign operator quorum — it is not silently retried, it is not
silently skipped, it is not silently papered over.

AccountsOrchestrator is paired with KoreLedger (posting surface),
KoreReconcile (reconciliation envelope), KoreChain (delta anchor),
Sentinel (incident escalation), CorridorManagement (corridor posture)
and NostroManagement (correspondent coverage). It operates under the
Kore Society Sovereign DAO Cooperative's account-orchestration
mandate, with the Sovereign Operator accountable for reconciliation
integrity, posting discipline and KoreChain anchor continuity. Every
posted delta carries its originating bank, its connector, its
reconciliation hash and its worker cohort — the delta is fully
traceable across the sovereign ledger and across the bank-side view.
""",
    "internationalreceptors": """\
InternationalReceptors is the sovereign inbound and outbound fund
receptor of the Kore Nation. It is the module that owns the port-
managed admission of international funds into the Kore Nation and
the debited delivery of international funds out of the Kore Nation
across the sovereign cross-border corridor set. Every inbound leg
and every outbound leg of an international corridor is admitted,
screened, credited, debited and delivered through this module under
the sovereign compliance gate — no international corridor flow
reaches the sovereign ledger without traversing the receptor, and no
outbound delivery issues until the corresponding debit has been
confirmed against the corridor's counterparty account.

Receptor ports are the sovereign-governed admission surface. A port
is provisioned under a quorum-signed envelope against a specific
corridor and a specific counterparty; ports outside the
quorum-provisioned set are refused at pre-flight. The port's posture
is surfaced to KorePulse continuously — admission rate, compliance
hit-rate, delivery latency, reversal rate — and the port's evidence
retention class is dictated by RegulatoryGateway. A port that
crosses its posture envelope is demoted automatically and the
demotion is escalated through Sentinel; a port that is compromised
on the bank side is frozen pending sovereign operator review. The
receptor is the single point at which a cross-border corridor breaks
the sovereign boundary, and the discipline of that boundary is
absolute.

InternationalReceptors is paired with KoreID (counterparty
identity), KoreVault (evidence custody), Sentinel (screening and
escalation), RailSync (corridor UV plane), KoreLedger (posting),
CorridorManagement (corridor envelopes), RegulatoryGateway
(disclosure) and PaymentFinality (crystallisation of the corridor
leg). It consumes OnOffRamp only where the counterparty requires a
ramp leg; it consumes FX only where the corridor leg requires a
rate-envelope quote. It operates under the Kore Society Sovereign
DAO Cooperative's cross-border receptor mandate, with the Sovereign
Operator accountable for port integrity, compliance-gate discipline
and debited-delivery continuity.
""",
}


# ---------------------------------------------------------------------------
# content/architecture.py ARCHITECTURE entries
# Each tuple: (component_name, one-line role, 3-4 sentence detail)
# ---------------------------------------------------------------------------

ARCHITECTURE_W03: dict[str, list[tuple[str, str, str]]] = {
    "genesis-pipeline": [
        (
            "PreGenesisReadinessService",
            "Authoritative readiness-gate orchestrator.",
            "Executes the 19-section KORS.GoLive readiness doctrine against the platform's live state, holds each section under a deterministic section identifier and advances the section through its sovereign gate. Lives in `src/modules/KoreNet.PreGenesisReadiness/KoreNet.PreGenesisReadiness.Application` and exposes its surface through the PreGenesis host.",
        ),
        (
            "GoLiveOrchestrator",
            "Master sovereign activation engine.",
            "Drives sections 1..16 plus sub-sections 6.5, 6.6 and 6.7 in strict sequence, fail-closed. Lives in `KORS.GoLive.Module/Services/GoLiveOrchestrator.cs` and surfaces every section transition to the GoLiveCrossValidationService so that section health is observable across Sentinel, GBCC and KorePulse.",
        ),
        (
            "GoLiveCrossValidationService",
            "Cross-surface validation binder.",
            "Binds each section's start and completion events to the Graph API notification channel, the service-bus integration and the UV integration so that each section is visible across every sovereign surface concurrently. A section cannot complete unless every bound surface has acknowledged the completion.",
        ),
        (
            "GenesisFinalizationService",
            "Atomic cut-over engine.",
            "Runs once and only once per platform lifetime. Composes the sovereign cut-over envelope, dispatches it against the quorum-signed sovereign activation record, anchors the cut-over triple on KoreChain, BTC and ETH and publishes the GlobalAutonomyState ACTIVE record. Lives in `src/modules/KoreNet.GenesisFinalization`.",
        ),
        (
            "PostGenesisVerificationService",
            "Independent attestation engine.",
            "Re-executes every validation predicate from PreGenesisReadiness against the now-sovereign state and produces the signed PostGenesis verification attestation. The attestation is anchored on KoreChain and is the evidence that the cut-over took; no subsequent finality operation is admitted without this attestation present.",
        ),
        (
            "InstitutionalAuthorityService",
            "BIC-directory institution synchroniser.",
            "Owns Section 4 — synchronises the full 45,000-institution BIC directory under a sovereign authority model, grouped into batches for progress observability. Lives in `KORS.GoLive.Module/Services/InstitutionalAuthorityService.cs` and is fail-closed on any institution that cannot be synchronised.",
        ),
        (
            "GlobalTransactionDiscoveryService",
            "Cross-ledger discovery engine.",
            "Owns Section 5 — indexes every transaction across every connected ledger since the sovereign genesis timestamp of 2020-01-01. Produces a canonical discovery index keyed by UETR and by ledger handle, surfaced to the correlation graph and to the ledger-merge engine.",
        ),
        (
            "GlobalCorrelationGraphService",
            "UETR correlation-graph composer.",
            "Owns Section 6 — composes the cross-ledger correlation graph keyed by UETR and by counterparty, surfaces connected components to the ledger-merge engine and resolves ambiguous correlations through the sovereign operator quorum. Lives in `KORS.GoLive.Module/Services/GlobalCorrelationGraphService.cs`.",
        ),
        (
            "GlobalBankDeploymentService",
            "Global BIC bank deployment.",
            "Owns Section 6.5 — deploys the full BIC bank envelope across every connected corridor, registers each bank against the sovereign authority model and opens the bank's receptor against InternationalReceptors. Fail-closed on any bank that cannot be deployed under its corridor's envelope.",
        ),
        (
            "CanonicalLedgerMergeService",
            "Global ledger-merge engine.",
            "Owns Section 8 — merges every connected ledger into the sovereign canonical ledger under a reconciliation envelope per connected ledger. Deltas that cannot be reconciled block the merge and are escalated to Sentinel; the merge is anchored on KoreChain when it completes.",
        ),
        (
            "ParityValidationService",
            "Parity-gate enforcement engine.",
            "Owns Section 12 — tests the parity envelope across every connected rail, against every connected ledger and against every sovereign aggregate. A parity break blocks the pipeline's advance to corridor re-activation and is opened as a Sentinel incident.",
        ),
        (
            "AutonomousControlHandoverService",
            "Sentinel / GBCC / KORS arming engine.",
            "Owns Section 15 — arms Sentinel, arms GBCC and arms KORS itself so that every sovereign-autonomy surface is ACTIVE/ARMED on handover. Fail-closed on any surface that refuses to arm; no handover occurs unless the full autonomy set is armed. Lives in `KORS.GoLive.Module/Services/AutonomousControlHandoverService.cs`.",
        ),
    ],
    "sovereign-activation-services": [
        (
            "Channel.SA",
            "Sovereign channel admission.",
            "Admits a sovereign transaction from the bank / corporate / retail channel into the suite envelope. Enforces corridor scope, counterparty binding and admission quota against CorridorManagement. Lives in `src/modules/KoreNet.Channel.SA`.",
        ),
        (
            "Approvals.SA",
            "Sovereign m-of-n approval engine.",
            "Composes the approval quorum against the transaction class and the sovereign approval matrix. Holds the envelope until every required signer has signed; unsigned approvals fail the envelope. Lives in `src/modules/KoreNet.Approvals` with SA integration through the suite host.",
        ),
        (
            "Compliance.SA",
            "Sovereign compliance gate.",
            "Screens the envelope against the sovereign sanctions list, the KYC matrix and the regulatory classification of the corridor. A compliance hit holds the envelope and opens a Cases.SA record; compliance clear advances to settlement. Lives in `src/modules/KoreNet.Compliance.SA`.",
        ),
        (
            "Sentinel.SA",
            "Sovereign suite sentinel.",
            "Armed for the full pipeline window. Concurs every service's advance, dual-reviews any envelope that crosses a posture boundary and is the single authority that can halt any service in the suite. Lives in `src/modules/KoreNet.Sentinel.SA`.",
        ),
        (
            "Bankserv.SA",
            "Sovereign bank-rail dispatcher.",
            "Dispatches the transaction to the bank-side rail under the sovereign envelope — ISO 20022 on the cross-border rails, Bankserv SAMOS on the domestic rail, RTGS on the high-value rail. Lives in `src/modules/KoreNet.Bankserv.SA`.",
        ),
        (
            "Clearing.SA",
            "Sovereign clearing-engine slice.",
            "Nets the obligation against the sovereign clearing set — bilateral and multilateral — and surfaces the participant's running exposure envelope. Couples to SettlementClearing's clearing primitive. Lives in `src/modules/KoreNet.Clearing.SA`.",
        ),
        (
            "Payments.SA",
            "Sovereign payment-finality slice.",
            "Crystallises the payment-finality record under the sovereign envelope. Couples to the PaymentFinality primitive and binds the crystallisation record to the suite's envelope hash. Lives in `src/modules/KoreNet.Payments.SA`.",
        ),
        (
            "Treasury.SA",
            "Sovereign treasury slice.",
            "Tests nostro coverage against the corridor's counterparty account, reserves corridor liquidity and holds the envelope if coverage is insufficient. Couples to NostroManagement's coverage surface. Lives in `src/modules/KoreNet.Treasury.SA`.",
        ),
        (
            "GLControl.SA",
            "Sovereign general-ledger-control slice.",
            "Posts the dual-entry record against the sovereign chart of accounts under the envelope's UETR. Couples to KoreLedger's posting engine; a posting that cannot balance holds the envelope and opens a Cases.SA record. Lives in `src/modules/KoreNet.GLControl.SA`.",
        ),
        (
            "VisibilityEngine.SA",
            "Sovereign per-consumer lens.",
            "Composes the per-consumer lens on the envelope — corridor-scoped for the counterparty, participant-scoped for the peer bank, regulator-scoped for RegulatoryGateway, sovereign-scoped for KoreAudit. Lives in `src/modules/KoreNet.VisibilityEngine.SA`.",
        ),
        (
            "Cases.SA",
            "Sovereign case and evidence archive.",
            "Retains the full evidence pack — channel-admission envelope, approvals quorum, compliance screen, Sentinel concurrence, payment-finality record, GLControl posting, VisibilityEngine lens, Treasury coverage — under the sovereign retention class. Lives in `src/modules/KoreNet.Cases`.",
        ),
    ],
    "accountsorchestrator": [
        (
            "AccountsOrchestrator",
            "Authoritative parallel orchestrator.",
            "Coordinates the parallel worker pool, tracks per-connector cohort health and dispatches deltas through the reconcile-then-post pipeline. Lives in `KoreNet.AccountsOrchestrator.Module/Orchestrator/AccountsOrchestrator.cs`.",
        ),
        (
            "ParallelWorkerPool",
            "Bulkheaded worker cohorts.",
            "Holds a dedicated cohort of workers per connected bank — ingest, reconcile, post, anchor, verify — and bulkheads any cohort that slows, fails or posts unreconciled deltas. Saturation is surfaced to KorePulse continuously. Lives in `KoreNet.AccountsOrchestrator.Module/Orchestrator/ParallelWorkerPool.cs`.",
        ),
        (
            "DeltaProcessor",
            "Per-delta reconciliation composer.",
            "Composes the reconciliation envelope — bank statement slice, KoreLedger balance slice, hash-linked to the prior reconciled delta — and drives the envelope through the sovereign reconciliation gate. Lives in `KoreNet.AccountsOrchestrator.Module/Orchestrator/DeltaProcessor.cs`.",
        ),
        (
            "BankConnectorService",
            "Bank-side connector surface.",
            "Owns the uniform connector surface across every registered bank — MT940 / CAMT / API pulls, push endpoints, file drops. Lives in `KoreNet.AccountsOrchestrator.Module/Connectors/BankConnectorService.cs` and holds per-bank credentials under KoreVault.",
        ),
        (
            "LedgerSyncService",
            "KoreLedger posting binder.",
            "Posts reconciled deltas to KoreLedger under the sovereign chart of accounts, keyed by UETR and by worker cohort. Holds a posting that does not balance and opens a Sentinel incident; the posting is never silently retried.",
        ),
        (
            "KoreChainAnchorService",
            "KoreChain delta anchor.",
            "Anchors every reconciled delta on KoreChain within the sovereign anchor window; the anchor hash is the consumer-facing evidence handle. Couples to KoreChain's anchor surface and refuses the posting if the anchor cannot be written.",
        ),
        (
            "LickSigningService",
            "HMAC-SHA256 envelope sealer.",
            "Applies the LICK HMAC-SHA256 seal to every reconciliation envelope and to every posting record. Seals use the sovereign master LICK key pulled from koreconfigsa and rotated under the sovereign key-rotation doctrine.",
        ),
        (
            "KycGatingService",
            "Counterparty KYC gate.",
            "Holds a delta whose counterparty is not KoreID-bound under the corridor's KYC envelope; unbound deltas are escalated to Sentinel. Couples to KoreID's identity surface.",
        ),
        (
            "LiquidityPoolService",
            "Corridor liquidity-pool surface.",
            "Surfaces per-corridor liquidity pool state to KorePulse continuously and holds a delta that would breach the corridor's liquidity envelope. Couples to CorridorManagement's corridor posture.",
        ),
        (
            "EvidenceIngestionService",
            "Per-delta evidence envelope composer.",
            "Composes the per-delta evidence envelope — statement slice, reconcile envelope, posting hash, anchor hash, LICK seal — and hands it to KoreAudit under the sovereign retention class. Lives in `KoreNet.AccountsOrchestrator.Module/Services/EvidenceIngestionService.cs`.",
        ),
        (
            "FacilityRequestService",
            "Counterparty facility request binder.",
            "Binds a counterparty's facility request against the sovereign facility matrix and holds the request under the corridor's facility envelope; facility requests that cross the envelope are escalated for sovereign operator review.",
        ),
    ],
    "internationalreceptors": [
        (
            "ReceptorPortManagerService",
            "Sovereign receptor-port surface.",
            "Owns the provisioning, posture-tracking and demotion of every receptor port under the quorum-signed port envelope. Lives in `InternationalReceptors.Module/Services/ReceptorPortManagerService.cs` and refuses any port outside the quorum-provisioned set.",
        ),
        (
            "InboundFundReceptorService",
            "Sovereign inbound receptor.",
            "Admits inbound international funds, drives the compliance gate, credits the sovereign counterparty account and composes the inbound evidence envelope. Lives in `InternationalReceptors.Module/Services/InboundFundReceptorService.cs`.",
        ),
        (
            "OutboundFundReceptorService",
            "Sovereign outbound receptor.",
            "Admits outbound international funds, confirms the debit against the corridor counterparty account, drives the cross-border rail leg and delivers the funds under the debited-delivery doctrine. Lives in `InternationalReceptors.Module/Services/OutboundFundReceptorService.cs`.",
        ),
        (
            "ComplianceGateService",
            "Sovereign compliance-gate surface.",
            "Screens every inbound leg against the sovereign sanctions list, the KYC matrix and the corridor's regulatory classification. Holds a leg on a compliance hit and opens a Cases.SA record; compliance clear advances to credit.",
        ),
        (
            "DebitedDeliveryService",
            "Outbound-leg debit governor.",
            "Confirms the debit against the corridor counterparty account before any outbound delivery issues; a debit that cannot be confirmed holds the leg and escalates through Sentinel. The outbound leg is never delivered before debit confirmation.",
        ),
        (
            "CorridorPostureBinder",
            "Corridor-posture enforcement.",
            "Binds every receptor leg against the corridor's live posture, admission quota, compliance-hit envelope and delivery-latency envelope. A leg that crosses any envelope holds and is surfaced to KorePulse continuously.",
        ),
        (
            "ReceptorUetrBinder",
            "UETR-indexed leg lookup.",
            "Exposes the authoritative UETR-indexed lookup surface across every inbound and outbound leg. Is the primary handle for OmniView and RegulatoryGateway when reviewing a historical international receptor leg.",
        ),
        (
            "EvidenceEnvelopeComposer",
            "Per-leg evidence envelope composer.",
            "Composes the per-leg evidence envelope — sanctions screen, source-of-funds proof for inbound, destination-of-funds proof for outbound, debit-confirmation for outbound, KoreChain anchor — under the sovereign retention class dictated by RegulatoryGateway.",
        ),
        (
            "ReceptorAnchorService",
            "KoreChain per-leg anchor.",
            "Anchors every inbound and outbound leg on KoreChain within the sovereign anchor window; the anchor hash is the consumer-facing evidence handle, the finality boundary and the replay key for audit.",
        ),
        (
            "DeliveryRailDispatcher",
            "Cross-border rail binder.",
            "Dispatches the outbound leg to the corridor's cross-border rail — ISO 20022 / SWIFT gpi / correspondent-bank path — and binds the dispatch to the leg's UETR and to the corridor's rail schedule. Couples to RailSync's UV plane for visibility.",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/security.py SECURITY entries
# ---------------------------------------------------------------------------

SECURITY_W03: dict[str, dict] = {
    "genesis-pipeline": {
        "threats": [
            (
                "Tampering",
                "Altered section attestation after completion",
                "Every section attestation is LICK-sealed, canonically hashed and anchored on KoreChain; any alteration produces a different hash and fails the PostGenesis verification replay.",
            ),
            (
                "Spoofing",
                "Forged finalization envelope",
                "The finalization envelope is quorum-signed under the sovereign operator quorum's m-of-n BLS threshold signature; un-signed or partially-signed envelopes fail the GenesisFinalizationService pre-flight.",
            ),
            (
                "Repudiation",
                "Sovereign operator denies a cut-over decision",
                "The cut-over envelope carries every quorum signer's BLS signature and is anchored on the triple (KoreChain + BTC + ETH); repudiation requires breaking the threshold on three chains simultaneously.",
            ),
            (
                "Information Disclosure",
                "Leak of pre-genesis readiness report",
                "The readiness report is lens-scoped to the sovereign operator quorum and to RegulatoryGateway; public consumers see only the published PostGenesis verification anchor, not the readiness envelope itself.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to skip a readiness section",
                "GoLiveOrchestrator refuses to advance past any red section and opens a Sentinel incident on the attempt; the pipeline is fail-closed by design and silent skips are mechanically impossible.",
            ),
            (
                "Denial of Service",
                "Section-validation surface flood",
                "Section validators run under bulkheaded services with rate limits and KEDA-driven scaling; sustained flood escalates through Sentinel and blocks the pipeline until the flood is resolved.",
            ),
        ],
        "crypto": [
            "BLS threshold signatures on the sovereign quorum finalization envelope",
            "HMAC-SHA256 LICK seals on every section attestation",
            "SHA-256 canonical hash on every readiness / finalization / verification record anchored on KoreChain",
            "Triple anchoring: KoreChain primary plus BTC and ETH cross-anchors on the finalization record",
            "TLS 1.3 mutual authentication on every section validator endpoint",
        ],
        "regulatory": [
            (
                "CPMI-IOSCO PFMI Principle 1",
                "Legal basis for the operation of a sovereign financial market infrastructure",
            ),
            (
                "CPMI-IOSCO PFMI Principle 17",
                "Operational risk management and resilience",
            ),
            ("BCBS 239", "Principles for risk-data aggregation and reporting"),
            ("ISO 22301", "Business continuity management system"),
            ("SOC 2 Type II", "Activation-pipeline integrity controls"),
            (
                "ISO 27001 Annex A.12 / A.17",
                "Operations security and information-security continuity",
            ),
            ("NIST SP 800-34", "Contingency planning for federal information systems"),
        ],
    },
    "sovereign-activation-services": {
        "threats": [
            (
                "Tampering",
                "Altered suite envelope between services",
                "The suite envelope is hashed at Channel.SA admission and rehashed at every service transition; any alteration produces a different hash and fails the next service's admission check.",
            ),
            (
                "Spoofing",
                "Forged service concurrence",
                "Each service signs its concurrence with a service-scoped BLS key bound to the sovereign operator quorum; unbound concurrences fail Sentinel.SA's dual-review surface.",
            ),
            (
                "Repudiation",
                "Counterparty denies a settled envelope",
                "Every envelope carries the suite's UETR, each of the eleven service concurrences and the KoreChain anchor; repudiation requires breaking eleven independent BLS signatures and the KoreChain anchor.",
            ),
            (
                "Information Disclosure",
                "Leak of intra-envelope state to wrong lens",
                "VisibilityEngine.SA is the single authority for envelope lens composition; cross-lens reads are denied by KoreVault scope and by Cases.SA retention-class policy.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to crystallise without dual-review",
                "Payments.SA refuses to crystallise unless Sentinel.SA has issued its concurrence, Compliance.SA has cleared the envelope and Approvals.SA's quorum is complete; the crystallisation is mechanically impossible otherwise.",
            ),
            (
                "Denial of Service",
                "Suite-pipeline saturation",
                "Pipeline is bulkheaded per service with KEDA-driven scaling; saturation in one service does not block others and is escalated through Sentinel.SA for operator attention.",
            ),
        ],
        "crypto": [
            "BLS threshold signatures on every service concurrence",
            "HMAC-SHA256 LICK seals on the suite envelope at every service transition",
            "SHA-256 canonical hash on every crystallised envelope anchored on KoreChain",
            "TLS 1.3 mutual authentication on every service endpoint in the suite",
            "KoreID-bound counterparty signatures on Channel.SA admission envelopes",
        ],
        "regulatory": [
            ("CPMI-IOSCO PFMI Principle 8", "Settlement finality"),
            ("CPMI-IOSCO PFMI Principle 9", "Money settlements"),
            ("SWIFT CSP + GPI", "End-to-end payment transparency and security"),
            (
                "FATF Recommendation 16",
                "Wire transfer originator and beneficiary information",
            ),
            (
                "POPIA / GDPR Article 5",
                "Lawfulness, fairness and minimisation of processing",
            ),
            ("SARB Directive NPS 1 / 2", "Domestic and cross-border payment integrity"),
            ("SOC 2 Type II", "Operational controls across the activation suite"),
            (
                "ISO 27001 Annex A.12 / A.13 / A.14",
                "Operations, communications and secure development",
            ),
        ],
    },
    "accountsorchestrator": {
        "threats": [
            (
                "Tampering",
                "Altered bank statement before reconciliation",
                "Bank statements are canonical-hashed at ingest by the BankConnectorService and rehashed by DeltaProcessor; any alteration produces a different hash and fails the reconciliation envelope.",
            ),
            (
                "Spoofing",
                "Forged bank connector response",
                "Every connector uses mutual-TLS with a pinned certificate bound to the registered bank and authenticates with bank-scoped credentials retained in KoreVault; forged responses fail the handshake.",
            ),
            (
                "Repudiation",
                "Bank denies a posted delta",
                "The per-delta evidence envelope retains the bank-side statement slice, the canonical reconciliation hash, the LICK seal and the KoreChain anchor; repudiation requires producing an alternative anchored record.",
            ),
            (
                "Information Disclosure",
                "Leak of bank-side balance state",
                "Bank-side balance state is lens-scoped to the sovereign operator quorum and the bank's own KoreID-bound lens; cross-lens reads are denied by KoreVault and by the sovereign retention-class policy.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to post an unreconciled delta",
                "DeltaProcessor fail-closes on any delta that cannot be reconciled against the bank statement and the KoreLedger balance; posting is mechanically impossible without the reconciliation envelope.",
            ),
            (
                "Denial of Service",
                "Connector flood against a bank worker cohort",
                "Worker cohorts are bulkheaded per bank with KEDA-driven scaling; a flooded cohort does not block other cohorts and is escalated through Sentinel for operator attention.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK seals on every reconciliation envelope",
            "SHA-256 canonical hash on every reconciled delta anchored on KoreChain",
            "TLS 1.3 mutual authentication on every bank connector endpoint",
            "KoreID signatures on every KYC-gated delta under the KycGatingService",
            "Envelope pinning on the bank-side connector certificate",
        ],
        "regulatory": [
            (
                "CPMI-IOSCO PFMI Principle 8",
                "Settlement finality for reconciled deltas",
            ),
            ("BCBS 239", "Risk-data aggregation for consolidated account state"),
            ("SARB Directive NPS 1 / 2", "Domestic and cross-border account integrity"),
            (
                "POPIA / GDPR Article 5",
                "Minimisation of processing on bank-side customer data",
            ),
            (
                "ISO 27001 Annex A.9 / A.13",
                "Access control and communications security",
            ),
            ("SOC 2 Type II", "Account-orchestration controls"),
            (
                "FATF Recommendation 16",
                "Originator / beneficiary wire information on cross-border deltas",
            ),
        ],
    },
    "internationalreceptors": {
        "threats": [
            (
                "Spoofing",
                "Fabricated counterparty on an inbound leg",
                "Every counterparty is bound to a KoreID signer and every inbound leg is validated against the counterparty's corridor-scoped identity; unbound counterparties fail the admission check at the receptor port.",
            ),
            (
                "Tampering",
                "Altered compliance envelope in flight",
                "The compliance envelope is canonical-hashed at admission by the ComplianceGateService and re-hashed by the DebitedDeliveryService on outbound; any alteration produces a different hash and fails the leg.",
            ),
            (
                "Repudiation",
                "Counterparty denies an executed outbound leg",
                "Every outbound leg carries the UETR, the debit-confirmation hash, the KoreChain anchor and the rail-side dispatch receipt; repudiation requires producing an alternative anchored record, which does not exist.",
            ),
            (
                "Information Disclosure",
                "Leak of corridor-specific sanctions evidence",
                "Sanctions evidence is lens-scoped to the sovereign compliance quorum and to RegulatoryGateway; other lenses see only the clearance attestation, not the underlying evidence.",
            ),
            (
                "Elevation of Privilege",
                "Attempt to deliver before debit confirmation",
                "DebitedDeliveryService fail-closes on any outbound leg whose debit has not been confirmed by the corridor counterparty account; delivery is mechanically impossible without the debit confirmation.",
            ),
            (
                "Denial of Service",
                "Port flood on the inbound surface",
                "Receptor ports are bulkheaded per corridor and per counterparty with KEDA-driven scaling; sustained flood escalates through Sentinel and the port is demoted automatically if it crosses its admission envelope.",
            ),
        ],
        "crypto": [
            "HMAC-SHA256 LICK seals on every receptor leg envelope",
            "BLS threshold signatures on quorum-provisioned receptor ports",
            "SHA-256 canonical hash on every inbound and outbound leg anchored on KoreChain",
            "TLS 1.3 mutual authentication on every corridor rail and every bank-side receptor endpoint",
            "KoreID-bound counterparty signatures on every admission envelope",
        ],
        "regulatory": [
            (
                "FATF Recommendations 10, 11, 16",
                "Customer due diligence, record-keeping and wire-transfer transparency",
            ),
            ("CPMI-IOSCO PFMI Principle 10", "Physical settlement integrity"),
            ("SWIFT CSP + GPI", "Cross-border payment transparency and control"),
            ("POPIA / GDPR Article 5 / 6", "Lawfulness and minimisation of processing"),
            ("SARB Regulation 22 / Excon", "Cross-border exchange-control discipline"),
            (
                "ISO 27001 Annex A.9 / A.13 / A.18",
                "Access control, communications and compliance",
            ),
            ("SOC 2 Type II", "Cross-border receptor integrity controls"),
            ("OFAC / EU / UN Sanctions Lists", "Sovereign sanctions-list coverage"),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/operations.py OPERATIONS entries
# ---------------------------------------------------------------------------

OPERATIONS_W03: dict[str, dict] = {
    "genesis-pipeline": {
        "slo": [
            (
                "Readiness pass-rate",
                "100%",
                "all 19 sections green before finalization",
            ),
            (
                "Finalization latency p99",
                "≤ 180 s",
                "cut-over dispatch to sovereign state",
            ),
            (
                "Post-genesis verification coverage",
                "100%",
                "every section independently attested",
            ),
            ("Autonomy arming", "ACTIVE/ARMED", "Sentinel + GBCC + KORS on handover"),
            (
                "Triple-anchor continuity",
                "100%",
                "KoreChain + BTC + ETH anchors on finalization record",
            ),
        ],
        "runbooks": [
            (
                "Section red halt",
                "A GoLive section returns red; GoLiveOrchestrator fail-closes; the halt is LICK-sealed; a Sentinel incident opens; the sovereign operator quorum reviews; remediation runs under a quorum-signed remediation envelope; the section re-executes and must return green for the pipeline to advance.",
            ),
            (
                "Quorum envelope rejection",
                "GenesisFinalizationService rejects a finalization envelope for missing or invalid BLS signatures; the rejection is LICK-sealed; the sovereign operator quorum reconvenes; a new quorum-signed envelope is submitted; finalization re-attempts under the refreshed envelope.",
            ),
            (
                "Post-genesis parity break",
                "PostGenesisVerificationService detects a parity break between the readiness state and the post-genesis state; the verification record is held; a Sentinel incident opens; ParityValidationService drives a sovereign remediation; verification re-runs to signed closure.",
            ),
            (
                "Autonomy surface refuses arming",
                "AutonomousControlHandoverService cannot arm Sentinel, GBCC or KORS; handover is held; the refusing surface's health is validated; the sovereign operator quorum issues a remediation envelope; the surface re-arms under the remediation envelope or the pipeline stays held.",
            ),
            (
                "Institutional sync lag",
                "InstitutionalAuthorityService cannot synchronise the full 45,000-bank BIC envelope within the readiness window; the lag is surfaced to KorePulse; the sync is scaled horizontally; a Sentinel incident opens if the lag exceeds its envelope.",
            ),
        ],
        "observability": [
            "KorePulse signals: `genesis.section.started`, `genesis.section.completed`, `genesis.section.halted`, `genesis.finalization.dispatched`, `genesis.verification.attested`, `genesis.autonomy.armed`.",
            "Metrics: `section_latency_ms`, `section_pass_rate`, `finalization_latency_ms`, `verification_coverage_pct`, `autonomy_arming_state`, `anchor_continuity_pct`.",
            "Traces: readiness → validation → finalization → verification → autonomy-arming → handover.",
            "Dashboards: Genesis 19-Section Board, Finalization Timeline, Post-Genesis Verification Coverage, Autonomy Arming Status.",
            "Per-section identifier in structured logs across readiness, finalization and verification.",
        ],
        "evidence": [
            (
                "Per-section readiness attestation",
                "LICK-sealed readiness envelope anchored on KoreChain",
            ),
            (
                "Finalization envelope",
                "Quorum-signed cut-over envelope anchored on KoreChain + BTC + ETH",
            ),
            (
                "Post-genesis verification attestation",
                "Independent verification record anchored on KoreChain",
            ),
            (
                "Autonomy arming record",
                "Sentinel + GBCC + KORS arming attestation anchored on KoreChain",
            ),
        ],
    },
    "sovereign-activation-services": {
        "slo": [
            (
                "End-to-end envelope latency p99",
                "≤ 2.4 s",
                "Channel admit → GLControl finality",
            ),
            ("Approvals dual-review", "100%", "every action carries m-of-n quorum"),
            (
                "Sentinel concurrence",
                "100%",
                "Sentinel.SA concurs before crystallisation",
            ),
            (
                "Envelope integrity",
                "100%",
                "single LICK envelope across all 11 services",
            ),
            (
                "Cases retention integrity",
                "100%",
                "every envelope retained in Cases.SA",
            ),
        ],
        "runbooks": [
            (
                "Compliance hit on the envelope",
                "Compliance.SA screen returns a sanctions / KYC / regulatory match; the envelope is held at Compliance.SA; Cases.SA opens a case record; the sovereign compliance quorum reviews; RegulatoryGateway composes a regulator disclosure if the match is confirmed; the envelope is resumed or cancelled by the compliance decision.",
            ),
            (
                "Approvals quorum lapse",
                "Approvals.SA cannot complete the m-of-n quorum within the envelope's quorum window; the envelope is held; Cases.SA opens a case; the sovereign operator quorum reconvenes; the quorum refreshes or the envelope is cancelled under a cancellation attestation.",
            ),
            (
                "Sentinel concurrence refused",
                "Sentinel.SA refuses concurrence at any point in the pipeline; the envelope is halted by Sentinel.SA's authority; the refusal is LICK-sealed and a Cases.SA record opens; remediation runs under a quorum-signed remediation envelope; Sentinel.SA re-evaluates and either concurs or the envelope remains halted.",
            ),
            (
                "Treasury coverage shortfall",
                "Treasury.SA detects nostro-coverage shortfall against the corridor counterparty account; the envelope is held; NostroManagement composes a coverage top-up; the envelope is resumed once coverage is restored under the sovereign coverage envelope.",
            ),
            (
                "GLControl posting imbalance",
                "GLControl.SA detects a dual-entry posting that does not balance; the envelope is held; Cases.SA opens a case; KoreLedger's balance is re-walked; the imbalance is remediated under a signed remediation envelope; the posting re-executes to signed balance.",
            ),
        ],
        "observability": [
            "KorePulse signals: `sa.channel.admitted`, `sa.approvals.composed`, `sa.compliance.cleared`, `sa.sentinel.concurred`, `sa.bankserv.dispatched`, `sa.clearing.netted`, `sa.payments.crystallised`, `sa.treasury.covered`, `sa.glcontrol.posted`, `sa.visibility.lensed`, `sa.cases.retained`.",
            "Metrics: `envelope_latency_ms`, `approvals_quorum_completion_pct`, `compliance_clear_rate`, `sentinel_concurrence_rate`, `glcontrol_posting_balance_pct`, `cases_retention_rate`.",
            "Traces: channel → approvals → compliance → sentinel → bankserv → clearing → payments → treasury → glcontrol → visibility → cases.",
            "Dashboards: SA Envelope Funnel, Sentinel Concurrence Board, Cases Retention Coverage, Approvals Quorum Health, Envelope Integrity Status.",
            "Per-envelope UETR in structured logs across every one of the eleven services.",
        ],
        "evidence": [
            ("Channel admission envelope", "Corridor-bound admission record"),
            ("Approvals quorum envelope", "m-of-n BLS-signed approval record"),
            ("Compliance clearance", "Sanctions / KYC / regulatory screen record"),
            ("Sentinel concurrence", "Sentinel.SA BLS concurrence on envelope"),
            ("Payments crystallisation", "Payment-finality crystallised record"),
            ("GLControl posting hash", "Dual-entry posting anchored on KoreChain"),
            ("Cases evidence pack", "Full evidence retention per envelope"),
        ],
    },
    "accountsorchestrator": {
        "slo": [
            (
                "Delta reconciliation p95",
                "≤ 1.2 s",
                "bank statement → reconciled delta",
            ),
            ("Posting accuracy", "100%", "no posted delta without reconciliation"),
            ("Worker-pool saturation", "≤ 70%", "peak parallel worker utilisation"),
            ("Anchor continuity", "100%", "every reconciled delta anchored"),
            ("Evidence retention", "7 years", "per-delta evidence retention class"),
        ],
        "runbooks": [
            (
                "Reconciliation break",
                "DeltaProcessor cannot reconcile a delta against the bank statement and the KoreLedger balance; the delta is held; a Sentinel incident opens; KoreReconcile runs a break-MTTR workflow; the sovereign operator quorum reviews; the delta is reconciled or unwound under a signed remediation envelope.",
            ),
            (
                "Connector failure",
                "BankConnectorService cannot reach a registered bank endpoint; the bank's worker cohort is quiesced; the failure is escalated through Sentinel; the cohort resumes once the connector is restored. Other cohorts are unaffected under the bulkhead.",
            ),
            (
                "Unknown counterparty on a delta",
                "KycGatingService cannot bind a delta's counterparty to a KoreID identity; the delta is held; Cases.SA opens a case; the counterparty is onboarded under the corridor's KYC envelope or the delta is unwound under a signed unwind envelope.",
            ),
            (
                "Worker-pool saturation",
                "ParallelWorkerPool crosses its saturation envelope; KEDA scales up additional workers; saturation is surfaced to KorePulse continuously; a persistent saturation opens a Sentinel incident for operator review.",
            ),
            (
                "Liquidity-pool breach",
                "LiquidityPoolService detects a corridor liquidity breach; incoming deltas against the corridor are held; CorridorManagement issues a liquidity replenishment under a quorum-signed envelope; deltas resume under the refreshed liquidity envelope.",
            ),
        ],
        "observability": [
            "KorePulse signals: `accounts.delta.ingested`, `accounts.delta.reconciled`, `accounts.delta.posted`, `accounts.delta.anchored`, `accounts.delta.held`, `accounts.cohort.saturated`.",
            "Metrics: `reconciliation_latency_ms`, `posting_accuracy_pct`, `worker_saturation_pct`, `anchor_continuity_pct`, `held_delta_count`.",
            "Traces: poll → delta → reconcile → post → anchor → attest.",
            "Dashboards: Bank Cohort Health, Reconciliation Funnel, Worker-Pool Saturation, Held-Delta Queue, Anchor Continuity.",
            "Per-delta UETR and bank-cohort identifier in structured logs across ingest, reconcile, post and anchor.",
        ],
        "evidence": [
            ("Per-delta reconciliation envelope", "LICK-sealed reconciliation record"),
            ("Bank statement slice", "Bank-side statement retained for audit"),
            ("Posting hash", "KoreChain-anchored posting record"),
            ("KoreChain anchor", "Per-delta anchor record"),
        ],
    },
    "internationalreceptors": {
        "slo": [
            ("Inbound admission p95", "≤ 1.5 s", "intake → compliance-gate clearance"),
            (
                "Outbound delivery p99",
                "≤ 6 s",
                "debit confirmation → beneficiary delivery",
            ),
            ("Compliance hit-rate", "100%", "every leg gated, no silent admission"),
            ("Reversal rate", "≤ 0.01%", "post-delivery reversals"),
            ("Anchor continuity", "100%", "every leg anchored on KoreChain"),
        ],
        "runbooks": [
            (
                "Compliance hit on inbound leg",
                "ComplianceGateService returns a match; the inbound leg is held; Cases.SA opens a case; the sovereign compliance quorum reviews; RegulatoryGateway composes a regulator disclosure on confirmed matches; the leg is credited or cancelled under the compliance decision.",
            ),
            (
                "Debit confirmation lag on outbound leg",
                "DebitedDeliveryService cannot confirm the debit within the outbound window; the outbound leg is held; the corridor counterparty account is re-polled; the sovereign operator quorum reviews if the lag persists; the outbound leg is never delivered without debit confirmation.",
            ),
            (
                "Receptor port posture breach",
                "ReceptorPortManagerService detects a port crossing its admission or compliance-hit envelope; the port is demoted automatically; Sentinel opens an incident; the sovereign operator quorum reviews and re-provisions the port under a fresh quorum-signed envelope or retires the port.",
            ),
            (
                "Corridor rail failure on dispatch",
                "DeliveryRailDispatcher cannot dispatch the outbound leg to the corridor rail; the leg is held; RailSync surfaces the rail posture; an alternate rail is selected under the corridor's rail-failover envelope or the leg is unwound under a signed unwind envelope.",
            ),
            (
                "Sanctions-list refresh",
                "KoreOracle publishes a refreshed sanctions list; every held inbound leg is re-screened against the refreshed list; additional hits open Cases.SA records; clear legs resume admission under the refreshed envelope.",
            ),
        ],
        "observability": [
            "KorePulse signals: `receptor.inbound.admitted`, `receptor.inbound.screened`, `receptor.inbound.credited`, `receptor.outbound.debited`, `receptor.outbound.delivered`, `receptor.leg.held`, `receptor.port.demoted`.",
            "Metrics: `inbound_admission_latency_ms`, `outbound_delivery_latency_ms`, `compliance_hit_rate`, `reversal_rate`, `port_demotion_count`, `anchor_continuity_pct`.",
            "Traces: admit → screen → credit → debit → deliver → attest.",
            "Dashboards: Receptor Port Health, Compliance Funnel, Outbound Delivery Timeline, Reversal Rate Board, Cross-Border Corridor Posture.",
            "Per-leg UETR and corridor identifier in structured logs across admission, screening, credit, debit and delivery.",
        ],
        "evidence": [
            ("Per-leg sanctions screen", "Compliance-gate evidence record"),
            (
                "Source-of-funds proof on inbound leg",
                "KoreVault-retained evidence envelope",
            ),
            (
                "Debit-confirmation record on outbound leg",
                "Corridor counterparty account evidence",
            ),
            ("KoreChain anchor per leg", "Finality attestation on every receptor leg"),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/interfaces.py INTERFACES entries
# ---------------------------------------------------------------------------

INTERFACES_W03: dict[str, list[tuple[str, str, str]]] = {
    "genesis-pipeline": [
        (
            "Execute the KORS.GoLive pipeline (gRPC)",
            "proto",
            """rpc ExecuteGoLive(GoLiveRequest) returns (GoLiveReport);
rpc FinalizeGenesis(FinalizationEnvelope) returns (FinalizationReceipt);
rpc VerifyPostGenesis(VerificationRequest) returns (VerificationAttestation);

message GoLiveRequest {
  string execution_id = 1;
  google.protobuf.Timestamp submitted_at = 2;
  string sovereign_operator_quorum_envelope = 3;   // BLS quorum seal
}

message GoLiveReport {
  string execution_id = 1;
  repeated SectionOutcome sections = 2;            // 19 section outcomes
  string final_report_hash = 3;
  string anchor_block = 4;
  google.protobuf.Timestamp completed_at = 5;
}

message FinalizationEnvelope {
  string execution_id = 1;
  bytes cutover_payload = 2;                       // canonical JSON
  repeated QuorumSignature signatures = 3;         // m-of-n BLS
  string lick_seal = 4;
}

message FinalizationReceipt {
  string execution_id = 1;
  string sovereign_state_hash = 2;
  string korechain_anchor = 3;
  string btc_anchor = 4;
  string eth_anchor = 5;
  google.protobuf.Timestamp sovereign_at = 6;
}
""",
        ),
        (
            "Post-genesis verification request (JSON)",
            "json",
            """POST /v1/genesis/verify
Authorization: Bearer <sovereign-operator-quorum-token>

{
  "execution_id": "kors_golive_20260419_a1b2c3d4",
  "section_scope": [
    "1-SystemValidation",
    "2-ConnectorDiscovery",
    "3-MessagingRail",
    "4-InstitutionalAuthority",
    "5-TransactionDiscovery",
    "6-CorrelationGraph",
    "6.5-BankDeployment",
    "6.6-EntityMerge",
    "6.7-GlobalOrchestration",
    "7-GenesisRerun",
    "8-LedgerMerge",
    "9-LedgerRemediation",
    "10-PaymentRecoverySweep",
    "11-BankArtifactAutomation",
    "12-ParityValidation",
    "13-CorridorReactivation",
    "14-PermanentMonitoring",
    "15-AutonomousControlHandover",
    "16-FinalGlobalReport"
  ],
  "anchor_target": "korechain+btc+eth",
  "evidence_retention": "SOVEREIGN_PERMANENT"
}
""",
        ),
        (
            "Pipeline execution (CLI)",
            "bash",
            """kors-golive execute \\
    --execution-id kors_golive_20260419_a1b2c3d4 \\
    --quorum-envelope /var/envelopes/sovereign_quorum_20260419.bin \\
    --lick-seal-file /var/envelopes/sovereign_quorum_20260419.lick \\
    --anchor-triple korechain,btc,eth \\
    --report /var/evidence/kors/golive_20260419.json \\
    --fail-closed
""",
        ),
    ],
    "sovereign-activation-services": [
        (
            "Admit a sovereign transaction through the suite (gRPC)",
            "proto",
            """rpc AdmitToSuite(SuiteAdmission) returns (SuiteReceipt);
rpc GetSuiteEnvelope(UetrRequest) returns (SuiteEnvelope);

message SuiteAdmission {
  string uetr = 1;                                 // 36-char alphanumeric, no hyphens
  string channel = 2;                              // CHANNEL_CORP | CHANNEL_RETAIL | CHANNEL_BANK
  string corridor = 3;                             // kn-zar-za | kn-usd-us | kn-eur-eu | kn-gbp-uk
  string counterparty_kid = 4;                    // KoreID of the counterparty
  Money amount = 5;
  string approval_class = 6;                       // SA_CLASS_A | SA_CLASS_B | SA_CLASS_C
  string corridor_envelope_ref = 7;                // CorridorManagement envelope handle
}

message SuiteReceipt {
  string uetr = 1;
  SuiteState state = 2;                            // ADMITTED | APPROVING | SCREENING | SETTLING | POSTING | CRYSTALLISED
  string envelope_hash = 3;
  string anchor_block = 4;
  google.protobuf.Timestamp crystallised_at = 5;
}

message SuiteEnvelope {
  string uetr = 1;
  string channel_record_hash = 2;
  string approvals_quorum_hash = 3;
  string compliance_screen_hash = 4;
  string sentinel_concurrence_hash = 5;
  string bankserv_dispatch_hash = 6;
  string clearing_netting_hash = 7;
  string payments_crystallisation_hash = 8;
  string treasury_coverage_hash = 9;
  string glcontrol_posting_hash = 10;
  string visibility_lens_hash = 11;
  string cases_retention_hash = 12;
  string korechain_anchor = 13;
}
""",
        ),
        (
            "Compose an approval quorum envelope (JSON)",
            "json",
            """POST /v1/sa/approvals/quorum
Authorization: Bearer <approvals-sa-token>

{
  "uetr": "7b0e2c5a8f3d1b4e6a9c0f2d5b7e1a3c4d6f",
  "approval_class": "SA_CLASS_A",
  "required_signers": 3,
  "total_signers": 5,
  "signers": [
    {"signer_kid": "kid:sa_ops_a", "sig": "bls:0x2a7c5f9b1d3e0a4c6b8d2f5a7c9e1b3d5f7a8c0e2b4d6f0a2c4e6b8d0f3a5c7e"},
    {"signer_kid": "kid:sa_ops_b", "sig": "bls:0x9e0a2c4b6d8f1e3c5a7b9d0f2c4e6a8b0c2d4f6e8a0c2b4d6f8a0c2e4b6d8f0a"},
    {"signer_kid": "kid:sa_treasury_a", "sig": "bls:0x4b8c1e3a5f7b9d0c2e4a6b8d0f2e4a6c8b0d2f4a6c8e0b2d4f6a8c0e2b4d6f8a"}
  ],
  "lick_seal": "hmacsha256:0xb9a40c2d4f6e8a1c3b5d7f9a0c2e4b6d8a0c2e4b6d8f0a2c4e6b8d0f3a5c7e9b"
}
""",
        ),
        (
            "SA envelope lookup by UETR (CLI)",
            "bash",
            """sa-suite search-uetr \\
    --uetr 7b0e2c5a8f3d1b4e6a9c0f2d5b7e1a3c4d6f \\
    --include-approvals \\
    --include-sentinel \\
    --include-cases \\
    --include-anchor \\
    --report /var/evidence/sa/envelope_lookup.json
""",
        ),
    ],
    "accountsorchestrator": [
        (
            "Reconcile and post a bank delta (gRPC)",
            "proto",
            """rpc IngestDelta(DeltaRequest) returns (DeltaReceipt);
rpc ReconcileDelta(ReconcileRequest) returns (ReconcileReceipt);
rpc PostDelta(PostRequest) returns (PostReceipt);

message DeltaRequest {
  string bank_kid = 1;                             // KoreID of the registered bank
  string connector_id = 2;                         // BankConnectorService registered connector
  string statement_slice_hash = 3;                 // SHA-256 of the statement slice
  bytes statement_payload = 4;                     // MT940 / CAMT / API delta envelope
}

message DeltaReceipt {
  string delta_id = 1;                             // UUIDv4 delta identifier
  string bank_kid = 2;
  string connector_id = 3;
  string ingest_hash = 4;
  google.protobuf.Timestamp ingested_at = 5;
}

message ReconcileRequest {
  string delta_id = 1;
  string ledger_balance_hash = 2;                 // KoreLedger balance slice
  string prior_anchor = 3;                        // hash-chain link to prior reconciled delta
}

message ReconcileReceipt {
  string delta_id = 1;
  string reconciliation_hash = 2;
  string lick_seal = 3;
  ReconcileOutcome outcome = 4;                    // RECONCILED | HELD | UNRECONCILED
  google.protobuf.Timestamp reconciled_at = 5;
}

message PostReceipt {
  string delta_id = 1;
  string posting_hash = 2;
  string anchor_block = 3;
  google.protobuf.Timestamp posted_at = 4;
}
""",
        ),
        (
            "Per-bank connector provisioning (JSON)",
            "json",
            """POST /v1/accounts/connector
Authorization: Bearer <sovereign-operator-quorum-token>

{
  "bank_kid": "kid:bank_za_standardbank_sbzaza",
  "connector_id": "conn_za_sb_mt940_prod",
  "connector_type": "MT940_FTPS",
  "endpoint": "ftps://sb.standardbank.co.za/kore/mt940",
  "certificate_fingerprint": "sha256:4b1c8e2a7f5d9b3c6e0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e",
  "vault_credential_handle": "kv://korevault/za/sb/mt940_creds",
  "poll_interval_seconds": 60,
  "kyc_envelope_ref": "corridor://kn-zar-za/kyc/sb_retail",
  "quorum_signatures": [
    {"signer_kid": "kid:sa_ops_a", "sig": "bls:0x2a7c5f9b1d3e0a4c6b8d2f5a7c9e1b3d5f7a8c0e2b4d6f0a2c4e6b8d0f3a5c7e"},
    {"signer_kid": "kid:sa_ops_b", "sig": "bls:0x9e0a2c4b6d8f1e3c5a7b9d0f2c4e6a8b0c2d4f6e8a0c2b4d6f8a0c2e4b6d8f0a"}
  ]
}
""",
        ),
        (
            "Delta lookup by bank and UETR (CLI)",
            "bash",
            """accounts-orchestrator search-delta \\
    --bank kid:bank_za_standardbank_sbzaza \\
    --uetr 3c5f7a0b2d4e6a8c0b2d4f6e8a0c2b4d6f8a \\
    --include-reconciliation \\
    --include-anchor \\
    --report /var/evidence/accounts/delta_lookup.json
""",
        ),
    ],
    "internationalreceptors": [
        (
            "Admit inbound and dispatch outbound (gRPC)",
            "proto",
            """rpc AdmitInboundLeg(InboundRequest) returns (InboundReceipt);
rpc DispatchOutboundLeg(OutboundRequest) returns (OutboundReceipt);
rpc GetReceptorLeg(UetrRequest) returns (ReceptorLeg);

message InboundRequest {
  string uetr = 1;                                 // 36-char alphanumeric
  string receptor_port = 2;                        // provisioned port identifier
  string counterparty_kid = 3;
  string originator_bic = 4;                       // 8-char SWIFT BIC
  Money amount = 5;
  string source_of_funds_ref = 6;                  // KoreVault evidence handle
  string corridor = 7;                             // kn-usd-us | kn-eur-eu | kn-gbp-uk
}

message InboundReceipt {
  string uetr = 1;
  InboundState state = 2;                          // ADMITTED | SCREENING | CREDITED | HELD
  string compliance_screen_hash = 3;
  string anchor_block = 4;
  google.protobuf.Timestamp credited_at = 5;
}

message OutboundRequest {
  string uetr = 1;
  string receptor_port = 2;
  string counterparty_kid = 3;
  string beneficiary_bic = 4;
  Money amount = 5;
  string destination_of_funds_ref = 6;
  string corridor = 7;
  string debit_account = 8;
}

message OutboundReceipt {
  string uetr = 1;
  OutboundState state = 2;                         // ADMITTED | SCREENING | DEBITED | DELIVERED | HELD
  string debit_confirmation_hash = 3;
  string rail_dispatch_hash = 4;
  string anchor_block = 5;
  google.protobuf.Timestamp delivered_at = 6;
}
""",
        ),
        (
            "Receptor port provisioning (JSON)",
            "json",
            """POST /v1/receptors/port
Authorization: Bearer <sovereign-operator-quorum-token>

{
  "receptor_port": "port_us_cb_swift_gpi_prod",
  "corridor": "kn-usd-us",
  "counterparty_kid": "kid:bank_us_citi_citius33",
  "rail_type": "SWIFT_GPI",
  "endpoint": "https://gpi.citi.com/kore/receptor",
  "certificate_fingerprint": "sha256:7a0b2d4f6e8a1c3b5d7f9a0c2e4b6d8a0c2e4b6d8f0a2c4e6b8d0f3a5c7e9b1c",
  "admission_envelope": {
    "daily_count_ceiling": 5000,
    "daily_amount_ceiling_usd": 2500000000,
    "compliance_hit_ceiling_pct": 1
  },
  "evidence_retention_class": "REGULATORY_7Y",
  "quorum_signatures": [
    {"signer_kid": "kid:receptor_ops_a", "sig": "bls:0x4b1c8e2a7f5d9b3c6e0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e"},
    {"signer_kid": "kid:receptor_ops_b", "sig": "bls:0xd4a27e94c49b1c8e2a7f5d9b3c6e0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f"}
  ]
}
""",
        ),
        (
            "Receptor leg lookup by UETR (CLI)",
            "bash",
            """receptors search-uetr \\
    --uetr 5d7f9a0c2e4b6d8a0c2e4b6d8f0a2c4e6b8d \\
    --direction inbound \\
    --include-evidence \\
    --include-anchor \\
    --report /var/evidence/receptors/leg_lookup.json
""",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/appendices.py ADJACENCY entries
# ---------------------------------------------------------------------------

ADJACENCY_W03: dict[str, dict[str, list[tuple[str, str]]]] = {
    "genesis-pipeline": {
        "upstream": [
            ("koreid", "Sovereign operator quorum identity binding"),
            ("korevault", "Quorum key custody and envelope retention"),
            ("lick", "HMAC-SHA256 master key sealing"),
            ("koreorchestrator", "Connector discovery and health"),
            ("koreoracle", "Sanctions and reference data for readiness"),
            ("sentinel", "Incident escalation on section halts"),
        ],
        "downstream": [
            ("korechain", "Triple anchor on finalization record"),
            ("koreaudit", "Permanent retention of the sovereign cut-over evidence"),
            ("gbcc", "Autonomy arming receiver"),
            ("kors", "Autonomy arming receiver"),
            ("regulatorygateway", "Sovereign activation disclosure"),
            ("omniview", "Sovereign activation visibility"),
            ("korepulse", "Section-transition signal surface"),
        ],
    },
    "sovereign-activation-services": {
        "upstream": [
            ("koreid", "Counterparty + signer identity"),
            ("korevault", "Evidence and key custody"),
            ("corridormanagement", "Corridor envelope at Channel.SA admission"),
            ("koreoracle", "Sanctions and reference data for Compliance.SA"),
            ("koreorchestrator", "Bank connector discovery at Bankserv.SA"),
            ("lick", "Envelope sealing across all 11 services"),
            ("paymentfinality", "Crystallisation primitive for Payments.SA"),
            ("sovereignescrow", "Contingent-release coupling for Payments.SA"),
        ],
        "downstream": [
            ("koreledger", "GLControl.SA posting"),
            ("korereconcile", "Clearing.SA reconciliation input"),
            ("korechain", "Envelope anchor at crystallisation"),
            ("koreaudit", "Cases.SA long-term retention"),
            ("railsync", "Bankserv.SA rail UV plane"),
            ("regulatorygateway", "VisibilityEngine.SA regulator lens"),
            ("omniview", "Envelope visibility surface"),
            ("sentinel", "Sentinel.SA couples to parent Sentinel surface"),
        ],
    },
    "accountsorchestrator": {
        "upstream": [
            ("koreid", "KYC gating for counterparty on each delta"),
            ("korevault", "Bank-connector credential custody and evidence retention"),
            ("koreorchestrator", "Connector registration surface"),
            ("koreoracle", "Reference rates for cross-currency deltas"),
            ("lick", "Reconciliation envelope sealing"),
            ("corridormanagement", "Corridor posture + liquidity envelope"),
        ],
        "downstream": [
            ("koreledger", "Posted delta sink"),
            ("korereconcile", "Reconciliation envelope retention"),
            ("korechain", "Per-delta anchor"),
            ("koreaudit", "Per-delta evidence retention"),
            ("sentinel", "Reconciliation-break incident"),
            ("nostromanagement", "Correspondent-coverage surface"),
            ("paymentfinality", "Crystallisation on reconciled deltas"),
            ("omniview", "Bank-cohort posture lens"),
        ],
    },
    "internationalreceptors": {
        "upstream": [
            ("koreid", "Counterparty identity on inbound and outbound legs"),
            ("korevault", "Source-of-funds / destination-of-funds evidence custody"),
            ("sentinel", "Sanctions / KYC screening surface"),
            ("koreoracle", "Refreshed sanctions list + FX mid feed"),
            ("corridormanagement", "Corridor posture + admission quota"),
            ("fx", "Rate quotation on corridor legs"),
            ("onofframp", "Counterparty ramp leg coupling"),
            ("lick", "Leg envelope sealing"),
        ],
        "downstream": [
            ("koreledger", "Inbound credit + outbound debit posting"),
            ("railsync", "Corridor rail UV plane"),
            ("korechain", "Per-leg anchor"),
            ("koreaudit", "Per-leg evidence retention"),
            ("regulatorygateway", "Sanctions-confirmed regulator disclosure"),
            ("paymentfinality", "Crystallisation on corridor legs"),
            ("omniview", "Corridor leg visibility surface"),
            ("sentinel", "Port demotion + leg escalation sink"),
        ],
    },
}


# ---------------------------------------------------------------------------
# content/appendices.py DEPLOYMENT entries
# ---------------------------------------------------------------------------

DEPLOYMENT_W03: dict[str, dict[str, str]] = {
    "genesis-pipeline": {
        "target": "AKS cluster `akskoreneet` — genesis-pipeline namespace",
        "namespace": "genesis-pipeline-prod",
        "runtime": ".NET 10 (`KoreNet.PreGenesisReadiness.Host`, `KORS.GoLive.Module`, `KoreNet.GenesisFinalization.Host`, `KoreNet.PostGenesisVerification.Host`)",
        "image": "kmsacr.azurecr.io/genesis-pipeline:v1.0.0-g00df1bb3c43c",
        "replicas": "2 pre-genesis / 1 go-live orchestrator (singleton) / 1 genesis-finalization (singleton) / 2 post-genesis-verification",
        "resources": "4 vCPU / 16Gi per orchestrator pod; HSM-backed pod for the sovereign quorum cut-over signing",
    },
    "sovereign-activation-services": {
        "target": "AKS cluster `akskoreneet` — sa-suite namespace",
        "namespace": "sa-suite-prod",
        "runtime": ".NET 10 (`KoreNet.Channel.SA.Host`, `KoreNet.Approvals.Host`, `KoreNet.Compliance.SA.Host`, `KoreNet.Sentinel.SA.Host`, `KoreNet.Bankserv.SA.Host`, `KoreNet.Clearing.SA.Host`, `KoreNet.Payments.SA.Host`, `KoreNet.Treasury.SA.Host`, `KoreNet.GLControl.SA.Host`, `KoreNet.VisibilityEngine.SA.Host`, `KoreNet.Cases.Host`)",
        "image": "kmsacr.azurecr.io/sa-suite:v1.0.0-gd41a27e94c49",
        "replicas": "6 channel / 4 approvals / 6 compliance / 4 sentinel / 6 bankserv / 4 clearing / 8 payments / 4 treasury / 6 glcontrol / 4 visibility / 4 cases",
        "resources": "4 vCPU / 8Gi per SA service; HSM-backed pod for Sentinel.SA and Approvals.SA quorum signing",
    },
    "accountsorchestrator": {
        "target": "AKS cluster `akskoreneet` — accountsorchestrator namespace",
        "namespace": "accountsorchestrator-prod",
        "runtime": ".NET 10 (`KoreNet.AccountsOrchestrator.Module.csproj`)",
        "image": "kmsacr.azurecr.io/accountsorchestrator:v1.0.0-g96db4457dc6c",
        "replicas": "1 orchestrator (singleton) / 8 per-bank-ingest / 8 delta-processor / 6 ledger-sync / 4 korechain-anchor / 2 evidence-ingestion",
        "resources": "4 vCPU / 8Gi per worker cohort; NVMe-backed PV for the per-bank delta tape",
    },
    "internationalreceptors": {
        "target": "AKS cluster `akskoreneet` — internationalreceptors namespace",
        "namespace": "internationalreceptors-prod",
        "runtime": ".NET 10 (`InternationalReceptors.Module.csproj`)",
        "image": "kmsacr.azurecr.io/internationalreceptors:v1.0.0-g95bd46a78e6a",
        "replicas": "6 port-manager / 8 inbound-receptor / 8 outbound-receptor / 6 compliance-gate / 4 debited-delivery / 4 rail-dispatcher / 2 uetr-binder",
        "resources": "2 vCPU / 4Gi per replica; dedicated mutual-TLS egress per corridor rail endpoint",
    },
}


# ---------------------------------------------------------------------------
# content/appendices.py RISK_REGISTER entries
# Each tuple: (risk_id, description, inherent_rating, residual_control)
# ---------------------------------------------------------------------------

RISK_REGISTER_W03: dict[str, list[tuple[str, str, str, str]]] = {
    "genesis-pipeline": [
        (
            "RR-GP-01",
            "Section-red halt goes unnoticed",
            "Catastrophic",
            "GoLiveCrossValidationService surfaces every section transition to Sentinel, GBCC, KorePulse and Graph API concurrently; halts are never silent; residual Low.",
        ),
        (
            "RR-GP-02",
            "Finalization envelope missing a quorum signature",
            "Catastrophic",
            "GenesisFinalizationService fail-closes on any incomplete BLS quorum; cut-over is mechanically impossible without the m-of-n threshold; residual Low.",
        ),
        (
            "RR-GP-03",
            "Autonomy surface fails to arm at handover",
            "Catastrophic",
            "AutonomousControlHandoverService fail-closes on any surface refusing to arm; handover is held until Sentinel + GBCC + KORS are ACTIVE/ARMED; residual Low.",
        ),
        (
            "RR-GP-04",
            "Post-genesis verification drifts from readiness state",
            "High",
            "ParityValidationService drives independent re-validation and raises Sentinel incidents on drift; residual Medium.",
        ),
        (
            "RR-GP-05",
            "BIC-directory sync incomplete at Section 4",
            "High",
            "InstitutionalAuthorityService iterates the full 45,000-bank BicDirectoryRegistry under a fail-closed loop; incomplete sync halts the pipeline; residual Low.",
        ),
    ],
    "sovereign-activation-services": [
        (
            "RR-SA-01",
            "Envelope crosses a service boundary with altered payload",
            "Catastrophic",
            "Envelope is canonical-hashed at every service transition; mismatch fails the next service's admission; residual Low.",
        ),
        (
            "RR-SA-02",
            "Sentinel.SA concurrence forgery",
            "Catastrophic",
            "Sentinel.SA signs with a service-scoped BLS key under the sovereign quorum-rotation policy; unbound concurrences fail dual-review; residual Low.",
        ),
        (
            "RR-SA-03",
            "Approvals.SA quorum starvation",
            "High",
            "Approvals quorum window + sovereign quorum-refresh policy + Cases.SA case record; residual Medium.",
        ),
        (
            "RR-SA-04",
            "Compliance.SA screen bypass attempt",
            "Catastrophic",
            "Payments.SA refuses to crystallise without a signed compliance clearance hash; residual Low.",
        ),
        (
            "RR-SA-05",
            "Cases.SA retention gap",
            "High",
            "Cases.SA retention is anchored on KoreChain and surfaced to KoreAudit; retention gaps open a Sentinel incident and are repaired under a signed remediation envelope; residual Low.",
        ),
    ],
    "accountsorchestrator": [
        (
            "RR-AO-01",
            "Unreconciled delta posted to KoreLedger",
            "Catastrophic",
            "DeltaProcessor fail-closes on any unreconciled delta; LedgerSyncService refuses posting without the reconciliation hash; residual Low.",
        ),
        (
            "RR-AO-02",
            "Bank-side connector compromise",
            "High",
            "Mutual-TLS + pinned-certificate + credentials held in KoreVault; compromise surfaces as a handshake failure and is escalated through Sentinel; residual Low.",
        ),
        (
            "RR-AO-03",
            "Worker-cohort flood across tenants",
            "Medium",
            "ParallelWorkerPool bulkheads cohorts per bank; KEDA-driven scaling; cross-tenant blocking is mechanically impossible; residual Low.",
        ),
        (
            "RR-AO-04",
            "KYC-gate bypass on a new counterparty",
            "High",
            "KycGatingService holds deltas whose counterparty is not KoreID-bound; bypass is mechanically impossible; residual Low.",
        ),
        (
            "RR-AO-05",
            "Liquidity-pool envelope breach",
            "Medium",
            "LiquidityPoolService surfaces per-corridor pool state continuously; breach holds further deltas and escalates through Sentinel; residual Low.",
        ),
    ],
    "internationalreceptors": [
        (
            "RR-IR-01",
            "Outbound delivery before debit confirmation",
            "Catastrophic",
            "DebitedDeliveryService refuses delivery without a signed debit-confirmation hash; delivery is mechanically impossible without it; residual Low.",
        ),
        (
            "RR-IR-02",
            "Sanctions-list refresh lag admits a hit",
            "High",
            "KoreOracle pushes refreshed sanctions lists and ComplianceGateService re-screens every held leg; clear legs resume admission, hits open Cases.SA records; residual Low.",
        ),
        (
            "RR-IR-03",
            "Port admission-envelope breach",
            "Medium",
            "ReceptorPortManagerService demotes the port on envelope breach; demotion is surfaced to Sentinel and to KorePulse; residual Low.",
        ),
        (
            "RR-IR-04",
            "Counterparty impersonation on inbound leg",
            "High",
            "KoreID-bound admission + channel-scoped keying + mutual-TLS on the bank rail; unbound admissions are refused; residual Low.",
        ),
        (
            "RR-IR-05",
            "Corridor rail failure during outbound dispatch",
            "Medium",
            "DeliveryRailDispatcher couples to RailSync's rail posture; rail-failover envelope covers alternate rails; residual Low.",
        ),
    ],
}


# ---------------------------------------------------------------------------
# content/appendices.py REFERENCES entries
# ---------------------------------------------------------------------------

REFERENCES_W03: dict[str, list[str]] = {
    "genesis-pipeline": [
        "CPMI-IOSCO PFMI Principle 1 — Legal basis for the operation of a sovereign FMI",
        "CPMI-IOSCO PFMI Principle 17 — Operational risk management and resilience",
        "BCBS 239 — Principles for effective risk-data aggregation and risk reporting",
        "ISO 22301 — Business continuity management system",
        "ISO 27001 Annex A.12 / A.17 — Operations security and continuity",
        "NIST SP 800-34 — Contingency planning",
        "SOC 2 Type II — Activation-pipeline integrity",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `KORS.GoLive.Module/Services/GoLiveOrchestrator.cs`",
        "KoreNet internal: `KORS.GoLive.Module/Services/AutonomousControlHandoverService.cs`",
        "KoreNet internal: `src/modules/KoreNet.PreGenesisReadiness`",
        "KoreNet internal: `src/modules/KoreNet.GenesisFinalization`",
        "KoreNet internal: `src/modules/KoreNet.PostGenesisVerification`",
        "KoreNet internal: `KORS.GoLive.Module/Services/BicDirectoryRegistry.cs`",
    ],
    "sovereign-activation-services": [
        "CPMI-IOSCO PFMI Principle 8 — Settlement finality",
        "CPMI-IOSCO PFMI Principle 9 — Money settlements",
        "SWIFT CSP + GPI — End-to-end payment transparency and security",
        "FATF Recommendation 16 — Wire transfer originator and beneficiary information",
        "POPIA / GDPR Article 5 — Minimisation and lawfulness of processing",
        "SARB Directive NPS 1 / 2 — Domestic and cross-border payment integrity",
        "ISO 27001 Annex A.12 / A.13 / A.14 — Operations, communications and secure development",
        "SOC 2 Type II — Operational controls across the SA suite",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `src/modules/KoreNet.Channel.SA`",
        "KoreNet internal: `src/modules/KoreNet.Approvals`",
        "KoreNet internal: `src/modules/KoreNet.Compliance.SA`",
        "KoreNet internal: `src/modules/KoreNet.Sentinel.SA`",
        "KoreNet internal: `src/modules/KoreNet.Bankserv.SA`",
        "KoreNet internal: `src/modules/KoreNet.Clearing.SA`",
        "KoreNet internal: `src/modules/KoreNet.Payments.SA`",
        "KoreNet internal: `src/modules/KoreNet.Treasury.SA`",
        "KoreNet internal: `src/modules/KoreNet.GLControl.SA`",
        "KoreNet internal: `src/modules/KoreNet.VisibilityEngine.SA`",
        "KoreNet internal: `src/modules/KoreNet.Cases`",
    ],
    "accountsorchestrator": [
        "CPMI-IOSCO PFMI Principle 8 — Settlement finality for reconciled deltas",
        "BCBS 239 — Risk-data aggregation for consolidated account state",
        "SARB Directive NPS 1 / 2 — Domestic account integrity",
        "POPIA / GDPR Article 5 — Minimisation of processing on bank-side customer data",
        "ISO 27001 Annex A.9 / A.13 — Access control and communications security",
        "SOC 2 Type II — Account-orchestration controls",
        "FATF Recommendation 16 — Originator and beneficiary wire information",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Orchestrator/AccountsOrchestrator.cs`",
        "KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Orchestrator/ParallelWorkerPool.cs`",
        "KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Orchestrator/DeltaProcessor.cs`",
        "KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Connectors/BankConnectorService.cs`",
        "KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Services/LedgerSyncService.cs`",
        "KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Services/KoreChainAnchorService.cs`",
        "KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Services/LickSigningService.cs`",
        "KoreNet internal: `KoreNet.AccountsOrchestrator.Module/Services/KycGatingService.cs`",
    ],
    "internationalreceptors": [
        "FATF Recommendations 10, 11, 16 — Customer due diligence, record-keeping and wire-transfer transparency",
        "CPMI-IOSCO PFMI Principle 10 — Physical settlement integrity",
        "SWIFT CSP + GPI — Cross-border payment transparency",
        "POPIA / GDPR Article 5 / 6 — Lawfulness and minimisation of processing",
        "SARB Regulation 22 / Excon — Cross-border exchange-control discipline",
        "ISO 27001 Annex A.9 / A.13 / A.18 — Access control, communications and compliance",
        "SOC 2 Type II — Cross-border receptor integrity controls",
        "OFAC / EU / UN Sanctions Lists — Sovereign sanctions-list coverage",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "KoreNet internal: `InternationalReceptors.Module/Services/ReceptorPortManagerService.cs`",
        "KoreNet internal: `InternationalReceptors.Module/Services/InboundFundReceptorService.cs`",
        "KoreNet internal: `InternationalReceptors.Module/Services/OutboundFundReceptorService.cs`",
        "KoreNet internal: `InternationalReceptors.Module/Services/ComplianceGateService.cs`",
        "KoreNet internal: `InternationalReceptors.Module/Services/DebitedDeliveryService.cs`",
        "KoreNet internal: `InternationalReceptors.Module/Models/InternationalReceptorModels.cs`",
    ],
}
