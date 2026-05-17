"""
Parallel-10 W07 — eight Tier B sovereign module white-papers.

Modules covered (KN-WP-086 … KN-WP-093):
  - SmartContracts        — KoreChain smart-contract lifecycle primitive
  - Supersonic            — high-speed multi-chain deployment injector
  - SatelliteMesh         — out-of-band satellite backup transport
  - GlobalMesh            — global mesh control-plane + topology authority
  - ToggleManagement      — quorum-gated feature toggles + kill switches
  - UAL (Unified Access)  — unified access-policy surface (IAM bridge)
  - UCC                   — Uniform Commercial Code filing registry
  - UFG                   — Unified Financial Gateway orchestration spine

Tier B pattern (per AUTHORING_BRIEF_PARALLEL10.md §"Tier B generator shortcut"):
  - MODULES_W07 and DOCTRINE_W07 are hand-authored with slug-specific pillars,
    flow, doctrine prose, classification, metrics, integrations.
  - ARCHITECTURE_W07 / SECURITY_W07 / OPERATIONS_W07 / INTERFACES_W07 /
    ADJACENCY_W07 / DEPLOYMENT_W07 / RISK_REGISTER_W07 / REFERENCES_W07 are
    composed from slug-specific seeds woven into the standard sovereign
    scaffolding. Every output value is fully enumerated; no placeholders.

All content is authored from the production codebase (SmartContracts.Module,
Supersonic.Module, SatelliteMesh.Module, GlobalMesh.Module,
ToggleManagement.Module, UAL.Module, UCC.Module, UFG.Module) and the sovereign
operating doctrine of the Kore Nation.
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# MODULES_W07 — bespoke per-slug metadata
# ---------------------------------------------------------------------------

MODULES_W07: dict[str, dict] = {
    "smartcontracts": {
        "name": "SmartContracts",
        "tagline": "Sovereign KoreChain smart-contract lifecycle with quorum-gated upgrades and source-evidenced bytecode",
        "classification": "Core Platform · Ledger Programmability",
        "reference": "KN-WP-086",
        "pillars": [
            (
                "Deterministic Execution",
                "Every invocation reproducible from the anchored state",
            ),
            (
                "Source-Evidenced Bytecode",
                "Bytecode hash bound to signed source and build manifest",
            ),
            (
                "Quorum-Gated Upgrades",
                "Upgrade envelope sealed by m-of-n sovereign signers",
            ),
            (
                "Canonical ABI",
                "Interface hash anchored; call decoding reproducible off-chain",
            ),
            (
                "Anchored Lifecycle",
                "Deploy / invoke / upgrade / pause anchored on KoreChain",
            ),
            (
                "Fail-Closed Reverts",
                "Revert emits a signed failure envelope, never silent loss",
            ),
            ("Lens-Scoped State", "State reads gated by KoreID lens + UAL policy"),
        ],
        "flow": ["Compose", "Verify", "Deploy", "Invoke", "Anchor"],
        "integrations": [
            "korechain",
            "korevault",
            "ual",
            "lick",
            "korepulse",
            "sentinel",
            "regulatorygateway",
        ],
        "metrics": [
            ("Invoke finality p95", "≤ 6 s", "submit → anchored state change"),
            (
                "Bytecode-evidence hit-rate",
                "100%",
                "every deploy carries source manifest",
            ),
            ("Upgrade rollback rate", "≤ 0.01%", "post-upgrade rollbacks"),
            ("Deterministic replay", "100%", "state replay matches anchor"),
        ],
    },
    "supersonic": {
        "name": "Supersonic",
        "tagline": "Sovereign multi-chain deployment injector with parallel dispatch and LICK-sealed bytecode pinning",
        "classification": "Core Platform · Multi-Chain Injection",
        "reference": "KN-WP-087",
        "pillars": [
            (
                "Parallel Chain Dispatch",
                "Deploys fan out across ethereum / bitcoin / tron / polygon / bsc / avalanche / arbitrum / optimism / base / solana",
            ),
            (
                "Deterministic Deploy ID",
                "KOR-SSONIC-prefixed deploy identifiers canonical across chains",
            ),
            (
                "Per-Chain Bytecode Pin",
                "Chain-specific bytecode hash retained for replay and audit",
            ),
            ("LICK-Sealed Envelope", "HMAC-SHA256 seal on every deploy payload"),
            ("UETR-Indexed", "UETR threads the deploy across all target chains"),
            (
                "Sub-Second Dispatch",
                "Parallel HTTP + gRPC fan-out holds p95 dispatch under 900 ms",
            ),
            (
                "Bridge-Integrity Gate",
                "Cross-chain bridge health probed before dispatch",
            ),
        ],
        "flow": ["Prepare", "Pin", "Fan-Out", "Confirm", "Anchor"],
        "integrations": [
            "smartcontracts",
            "korechain",
            "korevault",
            "lick",
            "sentinel",
            "korepulse",
            "railsync",
        ],
        "metrics": [
            ("Dispatch p95", "≤ 900 ms", "inject → per-chain acceptance"),
            ("Chain-parity ratio", "≥ 99.95%", "fan-out matches intended target set"),
            (
                "Revert-on-partial rate",
                "100%",
                "any chain fail triggers full-set revert",
            ),
            ("Bytecode-pin hit-rate", "100%", "every deploy pinned per chain"),
        ],
    },
    "satellitemesh": {
        "name": "SatelliteMesh",
        "tagline": "Sovereign satellite-backed mesh transport with UETR-indexed search and Graph-bridged evidence",
        "classification": "Core Platform · Sovereign Transport",
        "reference": "KN-WP-088",
        "pillars": [
            ("Out-of-Band Reach", "Sovereign transport when terrestrial rails degrade"),
            ("UETR-Indexed Search", "Postgres-backed UETR lens across satellite legs"),
            (
                "Event-Bus Durability",
                "Azure Service Bus persistence for every transit envelope",
            ),
            ("Graph-Bridged Evidence", "Microsoft Graph surfacing for operator review"),
            (
                "Fail-Open Backup",
                "Activates only when primary corridor is posture-degraded",
            ),
            (
                "Quorum Commissioning",
                "Satellite endpoints provisioned by sovereign quorum",
            ),
        ],
        "flow": ["Sense", "Admit", "Transit", "Bridge", "Anchor"],
        "integrations": [
            "korepulse",
            "koreid",
            "korerouter",
            "korenow",
            "koreorchestrator",
            "korepay",
            "korevalues",
        ],
        "metrics": [
            ("Transit p95", "≤ 2.5 s", "admit → bridge anchor"),
            (
                "Corridor-degradation activation",
                "≤ 4 s",
                "primary degraded → satellite active",
            ),
            ("UETR search p99", "≤ 450 ms", "UETR lookup across satellite leg set"),
            ("Evidence-bridge hit-rate", "100%", "every transit mirrored to Graph"),
        ],
    },
    "globalmesh": {
        "name": "GlobalMesh",
        "tagline": "Sovereign global-mesh control plane with topology authority and health-gated admission",
        "classification": "Core Platform · Mesh Control Plane",
        "reference": "KN-WP-089",
        "pillars": [
            (
                "Topology Authority",
                "Single authoritative mesh graph across sovereign regions",
            ),
            (
                "Region-Sovereign Routing",
                "Regional posture honoured per admission decision",
            ),
            ("Health-Gated Admission", "Degraded nodes refused routing until cleared"),
            ("LICK-Stamped Hops", "Every hop carries an HMAC-SHA256 stamp"),
            (
                "Anchored Snapshots",
                "Topology snapshots anchored on KoreChain per governance cadence",
            ),
            (
                "Replayable Convergence",
                "Convergence events replayable from the anchored ledger",
            ),
        ],
        "flow": ["Discover", "Attest", "Admit", "Route", "Anchor"],
        "integrations": [
            "satellitemesh",
            "korepulse",
            "koreorchestrator",
            "korerouter",
            "sentinel",
            "corridormanagement",
            "lick",
        ],
        "metrics": [
            ("Topology publish p95", "≤ 1.2 s", "convergence → publication"),
            ("Routing decision p95", "≤ 80 ms", "request → hop-set"),
            ("Stale-graph tolerance", "0", "stale topology must not route"),
            ("Snapshot anchor cadence", "≤ 5 min", "snapshot → KoreChain anchor"),
        ],
    },
    "togglemanagement": {
        "name": "ToggleManagement",
        "tagline": "Sovereign quorum-gated feature toggles, kill switches and rollout governance",
        "classification": "Core Platform · Governance · Feature Gating",
        "reference": "KN-WP-090",
        "pillars": [
            (
                "Quorum-Gated Toggles",
                "Every material toggle change sealed by governance quorum",
            ),
            (
                "Environment Scope",
                "Toggle state scoped per dev / stage / prod environment",
            ),
            ("Kill-Switch Primacy", "Kill switches override every other toggle state"),
            (
                "Rollout Discipline",
                "Percentage rollout strategies bounded by corridor posture",
            ),
            (
                "A/B Cohort Integrity",
                "Cohort assignment deterministic and KoreID-bound",
            ),
            ("Anchored Toggle History", "Every change event anchored on KoreChain"),
        ],
        "flow": ["Propose", "Quorum", "Stage", "Flip", "Anchor"],
        "integrations": [
            "ual",
            "ucc",
            "ufg",
            "sentinel",
            "korepulse",
            "lick",
            "regulatorygateway",
        ],
        "metrics": [
            ("Flip propagation p95", "≤ 1 s", "governance approval → runtime effect"),
            ("Kill-switch latency p99", "≤ 400 ms", "kill → halt"),
            ("Unauthorised-flip rate", "0", "no flip without quorum seal"),
            ("Rollback replay", "100%", "flip rollback deterministic from anchor"),
        ],
    },
    "ual": {
        "name": "UAL",
        "tagline": "Unified Access Layer — sovereign access-policy surface bound to KoreID and KoreVault",
        "classification": "Core Platform · Identity & Access",
        "reference": "KN-WP-091",
        "pillars": [
            (
                "Policy Authority",
                "UAL is the single source of truth for platform access policy",
            ),
            ("KoreID-Bound Subjects", "Every subject carries a KoreID signer identity"),
            (
                "Scope-Least Privilege",
                "Grants expressed in corridor + lens + resource scope",
            ),
            ("LICK-Sealed Grants", "Every grant sealed by HMAC-SHA256 under rotation"),
            (
                "Audit-Replayable Decisions",
                "Every allow/deny decision reconstructable from evidence",
            ),
            ("Quorum-Gated Elevations", "Elevation grants require sovereign quorum"),
        ],
        "flow": ["Author", "Evaluate", "Grant", "Revoke", "Anchor"],
        "integrations": [
            "koreid",
            "korevault",
            "ucc",
            "ufg",
            "sentinel",
            "regulatorygateway",
            "korepulse",
        ],
        "metrics": [
            ("Decision p95", "≤ 40 ms", "policy evaluation latency"),
            ("Decision-evidence hit-rate", "100%", "every decision evidenced"),
            ("Unauthorised-grant rate", "0", "no grant without policy chain"),
            (
                "Revocation propagation p99",
                "≤ 2 s",
                "revoke → effect at every consumer",
            ),
        ],
    },
    "ucc": {
        "name": "UCC",
        "tagline": "Sovereign Uniform Commercial Code filing registry with perfection, continuation and termination integrity",
        "classification": "Core Platform · Secured-Transactions Registry",
        "reference": "KN-WP-092",
        "pillars": [
            (
                "Jurisdiction-Scoped Filings",
                "Filings scoped per US state / federal district / international equivalent",
            ),
            ("Perfection Discipline", "Perfection timing immutable once admitted"),
            (
                "Continuation Windows",
                "Continuation statements strictly inside statutory windows",
            ),
            (
                "Termination Integrity",
                "Termination unwinds perfection cleanly with anchored receipt",
            ),
            ("Anchored Filing Record", "Every filing event anchored on KoreChain"),
            (
                "Deed-Bound Evidence",
                "Every filing carries a UCC deed envelope bound to the debtor KoreID",
            ),
        ],
        "flow": ["Intake", "Perfect", "Maintain", "Terminate", "Anchor"],
        "integrations": [
            "koreid",
            "korevault",
            "ual",
            "ufg",
            "regulatorygateway",
            "koreaudit",
            "lick",
        ],
        "metrics": [
            ("Perfection p95", "≤ 3 s", "intake → perfected state"),
            (
                "Continuation-window compliance",
                "100%",
                "continuations inside statutory window",
            ),
            ("Termination integrity", "100%", "terminations cleanly unwind perfection"),
            ("Filing-evidence hit-rate", "100%", "every filing event evidenced"),
        ],
    },
    "ufg": {
        "name": "UFG",
        "tagline": "Unified Financial Gateway — military-tier orchestration spine for financial operations",
        "classification": "Core Platform · Operations Gateway",
        "reference": "KN-WP-093",
        "pillars": [
            (
                "Orchestration Spine",
                "UFG is the single orchestration surface for operation dispatch",
            ),
            (
                "Operation Classification",
                "Every operation classified by domain, tier, risk envelope",
            ),
            (
                "Evidence-Bound Dispatch",
                "No operation dispatched without bound evidence envelope",
            ),
            (
                "Military-Tier Discipline",
                "Fail-closed, anchored, quorum-gated at every stage",
            ),
            (
                "Anchored Operation Log",
                "Every operation anchored on KoreChain on completion",
            ),
            (
                "KorePulse-Integrated",
                "Signals emitted at admit / dispatch / settle / anchor",
            ),
        ],
        "flow": ["Admit", "Classify", "Dispatch", "Settle", "Anchor"],
        "integrations": [
            "ual",
            "ucc",
            "togglemanagement",
            "smartcontracts",
            "supersonic",
            "sentinel",
            "korepulse",
            "regulatorygateway",
        ],
        "metrics": [
            ("Dispatch p95", "≤ 1.5 s", "admit → dispatch"),
            (
                "Evidence-bind hit-rate",
                "100%",
                "every operation carries evidence envelope",
            ),
            ("Unauthorised-dispatch rate", "0", "no dispatch without UAL clearance"),
            ("Anchor latency p99", "≤ 7 s", "complete → anchored"),
        ],
    },
}


ORDER_W07: list[str] = [
    "smartcontracts",
    "supersonic",
    "satellitemesh",
    "globalmesh",
    "togglemanagement",
    "ual",
    "ucc",
    "ufg",
]


# ---------------------------------------------------------------------------
# DOCTRINE_W07 — hand-authored mandate prose per slug (3-4 paragraphs each)
# ---------------------------------------------------------------------------

DOCTRINE_W07: dict[str, str] = {
    "smartcontracts": """\
SmartContracts is the sovereign smart-contract lifecycle primitive of the
Kore Nation. It is the single module authorised to deploy bytecode onto
KoreChain, invoke contract methods, upgrade contracts under governance
authority, pause contracts under incident response and decommission
contracts at end of life. Every one of those transitions carries a
deterministic UETR, an HMAC-SHA256 LICK envelope, a canonical ABI hash
and an anchored receipt. No other module in the platform may originate
a contract deploy, an upgrade or a pause; modules that need contract
behaviour call SmartContracts over gRPC or HTTP.

The contract surface is source-evidenced: every deploy envelope carries
a build manifest naming the source commit hash, the Solidity / Vyper /
ink! compiler version, the reproducible build provenance, and the
resulting bytecode hash. The SmartContractsModuleService verifies the
manifest against the submitted bytecode before admitting the deploy,
and rejects any manifest whose source or compiler it cannot resolve.
That discipline is what makes auditor replay possible — the contract's
behaviour is reconstructable from the source evidence, not from the
opaque bytecode alone.

Upgrades are not a casual path. Every upgrade envelope is sealed by an
m-of-n sovereign quorum (Treasury + Operations + Engineering cohorts
of the Kore Society) and anchored on KoreChain on admission. An upgrade
that cannot produce a complete quorum envelope is refused. State is
preserved across upgrades under a structured migration manifest; any
migration that is not deterministic is refused. Pauses follow the same
quorum discipline and are the canonical incident-response lever when a
contract is observed to behave outside its specification.

SmartContracts is paired with KoreChain (anchoring + state), KoreVault
(deploy-key custody), UAL (caller-scope policy), LICK (envelope
sealing), KorePulse (lifecycle signals), Sentinel (incident
escalation) and RegulatoryGateway (disclosure). It operates under the
Kore Society Sovereign DAO Cooperative's ledger-programmability
mandate, with the Sovereign Operator accountable for deploy discipline,
upgrade integrity and pause posture.
""",
    "supersonic": """\
Supersonic is the Kore Nation's high-speed multi-chain deployment
injector. It is the single module authorised to fan out a contract or
bytecode deployment across the sovereign chain set — ethereum, bitcoin
(programmable runes / ordinals), tron, polygon, bsc, avalanche,
arbitrum, optimism, base and solana — under a deterministic deployment
identifier and a LICK HMAC-SHA256 seal. Every fan-out carries a KOR-
SSONIC-prefixed deploy identifier, a UETR that threads the deploy
across all target chains, and an explicit per-chain bytecode pin so
that audit replay can reconstruct exactly what was deployed to each
chain.

Parallel dispatch is bounded by bridge integrity: before a fan-out is
admitted, SupersonicService probes each target chain's bridge health
and refuses dispatch if any of the chain-level bridges returns a
degraded posture. When dispatch proceeds, the gRPC + HTTP fan-out holds
p95 dispatch under 900 ms across the chain set; the module is tuned
for parallel socket pools, multiplexed HTTP/2 connections and chain-
local nonce managers. Partial fan-outs are not an admitted outcome —
any chain-level failure triggers a full-set revert envelope, a Sentinel
incident and a KoreChain-anchored rollback.

Supersonic is deploy-time, not runtime. Once a bytecode set is
deployed, further interaction with the deployed contracts is the
responsibility of SmartContracts (on KoreChain) or of the target-chain-
specific orchestration modules (which own per-chain invocation). That
separation keeps Supersonic's surface narrow — its job is injection, not
operation — and keeps the dispatch path deterministic.

Supersonic is paired with SmartContracts (platform-side contract
authority), KoreChain (anchoring of deploy envelopes), KoreVault
(deploy-key custody), LICK (envelope sealing), Sentinel (incident
escalation), KorePulse (signals) and RailSync (cross-chain UV
visibility). It operates under the Kore Society's multi-chain-
injection mandate, with the Sovereign Operator accountable for fan-out
discipline, bytecode-pin integrity and revert posture.
""",
    "satellitemesh": """\
SatelliteMesh is the sovereign out-of-band transport of the Kore
Nation. Its mandate is narrow: when the terrestrial corridor set
degrades — an undersea-cable cut, a regional outage, a hostile
network-layer posture — SatelliteMesh carries sovereign payment and
control traffic over a satellite-backed mesh until the primary corridor
recovers. The SatelliteMeshUetrSearchService indexes every in-flight
leg by UETR in a hardened PostgreSQL store, persists each transit
envelope on the platform Event Bus (Azure Service Bus) and surfaces
operator-facing evidence through a Microsoft Graph bridge for after-
action review.

SatelliteMesh is never a primary path. Activation is gated by a
corridor posture signal published by KorePulse: only when the primary
corridor has been posture-degraded for longer than the configured grace
window does SatelliteMesh admit traffic. Activation is quorum-
provisioned — endpoints, beam allocations and routing tables are sealed
by a sovereign quorum before the satellite corridor is allowed to
carry traffic. When the primary corridor recovers, SatelliteMesh
quiesces cleanly, drains in-flight legs, anchors the transit ledger on
KoreChain and returns the platform to primary-first operation.

The module's contribution to sovereign posture is evidentiary. Every
satellite leg carries the same evidence discipline as a terrestrial
leg — UETR, KoreID-bound originator, LICK-sealed envelope, KoreChain
anchor — so that after recovery the sovereign operator can reproduce
the full satellite transit from the anchored ledger and the Graph-
bridged evidence pack, without relying on out-of-band logs.

SatelliteMesh is paired with KorePulse (corridor-posture feed),
KoreID (originator identity), KoreRouter (primary-corridor handover),
KoreNow (near-real-time settlement posting), KoreOrchestrator (cross-
module coordination), KorePay (sovereign payment leg) and KoreValues
(mark-to-market under degraded conditions). It operates under the
Kore Society's sovereign-transport mandate, with the Sovereign
Operator accountable for activation discipline and evidence retention.
""",
    "globalmesh": """\
GlobalMesh is the Kore Nation's global mesh control plane. It owns the
authoritative mesh topology graph — the node set, the region
assignments, the hop costs, the sovereign posture per region — and
publishes that graph to every routing consumer on the platform. No
other module may override GlobalMesh's topology decision; consumers
that need to route across the mesh consult GlobalMesh, and
GlobalMesh's published topology is the ground truth against which
every cross-region hop is evaluated.

Admission to the mesh is health-gated. A node is admitted only when
its KoreID-bound health envelope is current, its sovereign-posture
attestation is clear and its regional quorum has signed its
admission envelope. Degraded nodes are refused routing — GlobalMesh
will simply not return a hop-set that passes through a node whose
health or posture fails the admission gate, and the degradation is
propagated to OmniView and Sentinel. Convergence events (admission,
ejection, re-routing) are published with an HMAC-SHA256 stamp and
anchored as topology snapshots on KoreChain on the governance cadence.

GlobalMesh is not a transport. It does not carry traffic. It publishes
the graph against which transports (KoreRouter, SatelliteMesh, the
sovereign RTGS connectors) make routing decisions, and it anchors those
decisions on the platform's evidence ledger. That separation keeps
GlobalMesh's surface narrow — authority over the graph, nothing else —
and makes its publication path extremely hard to subvert.

GlobalMesh is paired with SatelliteMesh (out-of-band transport),
KorePulse (signal bus), KoreOrchestrator (cross-module coordination),
KoreRouter (primary corridor router), Sentinel (posture escalation),
CorridorManagement (corridor scope) and LICK (publication sealing). It
operates under the Kore Society's mesh-control-plane mandate, with the
Sovereign Operator accountable for topology authority, admission
discipline and snapshot integrity.
""",
    "togglemanagement": """\
ToggleManagement is the Kore Nation's sovereign feature-toggle
authority. It owns the authoritative toggle catalogue, the per-
environment toggle state, the rollout strategies (percentage, cohort,
region, corridor) and the kill-switch set. Every toggle that affects
platform behaviour in production lives in ToggleManagement; no module
is permitted to ship its own ad-hoc flag store in parallel. The
discipline is deliberate: the platform must be able to explain, at any
moment, which features are active, in which environments, for which
cohorts and against which sovereign posture.

Every material toggle change is quorum-gated. A change envelope is
composed, sealed by an m-of-n sovereign quorum drawn from the
Engineering, Operations and, where appropriate, Compliance cohorts of
the Kore Society, and anchored on KoreChain on commit. An unauthorised
flip is not possible — the runtime refuses any toggle state whose
envelope is not quorum-sealed. Kill switches enjoy primacy: a kill
switch, once flipped, overrides every other toggle state, regardless
of rollout strategy, cohort assignment or environment scope, and takes
effect platform-wide inside the p99 kill-switch latency envelope.

Rollout strategies are bounded. Percentage rollouts are expressed
against corridor posture — a rollout that has not been exercised
against a corridor in degraded posture is not admitted into production
until the exercise is complete. A/B cohort assignment is deterministic
and KoreID-bound: the same KoreID against the same toggle returns the
same cohort, reproducible by any auditor. Toggle history is fully
replayable from the KoreChain anchor, so any behaviour observed in
production can be mapped to the exact toggle state in effect at that
moment.

ToggleManagement is paired with UAL (caller-scope policy), UCC (flags
affecting secured-transactions filings), UFG (orchestration flag
surface), Sentinel (kill-switch escalation), KorePulse (flip signal
bus), LICK (envelope sealing) and RegulatoryGateway (disclosure of
flags with regulatory effect). It operates under the Kore Society's
feature-gating mandate, with the Sovereign Operator accountable for
flip discipline and kill-switch integrity.
""",
    "ual": """\
UAL (Unified Access Layer) is the Kore Nation's authoritative access-
policy surface. It is the single source of truth for who, under what
scope, for what resource, under what corridor, may perform what
operation on the platform. No module runs its own parallel access
database; modules evaluate against UAL, and UAL's decisions are bound
by KoreID (subject identity), KoreVault (key custody), LICK (seal) and
KoreChain (anchored decision log). The platform's access surface is, in
other words, a single lens — not a patchwork of per-module checks.

Grants are least-privilege by construction. A grant names the subject
(a KoreID), the resource (a canonical handle), the operation (a named
action), the corridor (where applicable) and the lens (where the scope
is narrowed further). Grants carry an explicit lifespan; expiration is
honoured without operator action. Every grant is sealed under HMAC-
SHA256 with a rotated key class; forgery requires breaking the
rotation discipline, which the KoreVault-backed custody prevents.

Decisions are audit-replayable. Every allow or deny is composed with
the evidence chain that drove it — subject attestation, policy chain,
corridor posture, toggle state — and is anchored on KoreChain as a
compressed decision envelope. An auditor replaying the log can
reconstruct any decision from the anchored envelope alone; the live
system does not need to be available. Elevations — grants beyond the
default lens — require a sovereign quorum and are anchored as separate
quorum envelopes.

UAL is paired with KoreID (subject identity), KoreVault (signing-key
custody), UCC (secured-transactions policy surface), UFG (operation
authorisation), Sentinel (posture escalation on anomalous decision
rate), RegulatoryGateway (regulator lens) and KorePulse (decision
signal bus). It operates under the Kore Society's identity-and-access
mandate, with the Sovereign Operator accountable for policy integrity,
grant discipline and decision evidence.
""",
    "ucc": """\
UCC is the Kore Nation's sovereign Uniform Commercial Code filing
registry. It owns the authoritative filing record for secured-
transactions — UCC-1 financing statements, UCC-3 amendments /
continuations / terminations, UCC-5 correction statements — across
every US state and federal district in which the platform is
transactionally active, together with the international equivalents
(PPSA in Canada and Australia, the UK's Companies Act security
register, the SARB-adjacent NCR surface in South Africa, and others
admitted by the sovereign corridor set). Every filing event is
anchored on KoreChain with a UCC deed envelope bound to the debtor's
KoreID.

Perfection discipline is strict. Perfection timing — the moment at
which the secured party's interest attaches and is perfected against
third parties — is immutable once admitted to the registry. UCC
cannot retroactively rewrite perfection; any correction that affects
perfection is filed as a UCC-5 correction statement and anchored
separately, preserving the original perfection envelope. Continuation
statements (UCC-3 continuations) are refused outside the statutory
window — typically six months preceding lapse — and the registry emits
a KorePulse warning to the secured party as the window opens and again
as it closes.

Termination is clean. When a secured party files a UCC-3 termination,
the registry unwinds perfection, emits a termination receipt to the
debtor, anchors the termination envelope on KoreChain and retains the
full lifecycle record in the sovereign-evidence retention class. A
termination cannot be filed by anyone other than the secured party
(or their KoreID-bound delegate) and is rejected closed on any
signature mismatch. Every filing carries a hash-linked deed envelope
so that the debtor and the secured party can reproduce the filing from
the anchored evidence alone.

UCC is paired with KoreID (debtor + secured-party identity),
KoreVault (deed-signature custody), UAL (secured-party scope policy),
UFG (orchestration of filing operations), RegulatoryGateway (regulator
disclosure), KoreAudit (retention) and LICK (envelope sealing). It
operates under the Kore Society's secured-transactions mandate, with
the Sovereign Operator accountable for perfection integrity,
continuation discipline and termination cleanliness.
""",
    "ufg": """\
UFG (Unified Financial Gateway) is the Kore Nation's sovereign
orchestration spine for financial operations. Its mandate is narrow:
to admit an operation request, classify the request by domain (payment,
settlement, escrow, filing, custody), risk tier (sovereign, enterprise,
retail) and corridor, bind it to an evidence envelope, dispatch it to
the correct sovereign module (KorePay / SettlementClearing /
SovereignEscrow / UCC / KoreVault / and so on), capture the result and
anchor the completed operation on KoreChain. UFG does not execute the
operation itself; it orchestrates the dispatch and owns the
end-to-end evidence chain.

Classification is the heart of UFG. Every admitted request is
classified against the sovereign risk envelope — sovereign-tier
operations carry the strictest evidence, quorum and corridor
requirements; enterprise-tier operations carry a lighter but still
anchored discipline; retail-tier operations are dispatched under the
platform's standard retention class. The classification drives the
dispatch target, the evidence requirements and the finality posture;
an operation cannot be dispatched until classification is complete
and the evidence envelope is bound.

Dispatch is fail-closed. UFG refuses dispatch if UAL returns a deny,
if the evidence envelope is incomplete, if the corridor posture is
degraded below the operation's risk tolerance, or if the target
module is posture-degraded. Refusals are not silent — a structured
refusal envelope is returned to the caller, a KorePulse signal is
emitted on the refusal bus, and Sentinel is paged when the refusal
is inside the sovereign-tier band.

UFG is paired with UAL (authorisation), UCC (secured-transactions
orchestration), ToggleManagement (feature-gate check), SmartContracts
(contract-backed operations), Supersonic (multi-chain deploy
orchestration), Sentinel (incident escalation), KorePulse (signal bus)
and RegulatoryGateway (regulator lens). It operates under the Kore
Society's operations-gateway mandate, with the Sovereign Operator
accountable for classification integrity, dispatch discipline and
evidence completeness.
""",
}


# ---------------------------------------------------------------------------
# Slug-specific seeds for generator-woven scaffolding
#
# Each seed names the sovereign concepts the generator weaves into the
# standard sovereign scaffolding (STRIDE band, SLO table, runbook set,
# observability markers, interface samples, risk register, regulatory
# references, deployment envelope, adjacency map). The seeds are dense
# enough that every generated value is slug-specific; nothing is boilerplate.
# ---------------------------------------------------------------------------

_SEEDS: dict[str, dict] = {
    "smartcontracts": {
        "code_prefix": "smartcontracts",
        "risk_prefix": "SCN",
        "service": "SmartContractsModuleService",
        "grpc_service": "SmartContractsGrpcService",
        "uetr_service": "SmartContractsUetrSearchService",
        "domain": "smart-contract lifecycle",
        "namespace": "SmartContracts.Module",
        "signal_stem": "smartcontracts",
        "events": [
            "deploy.admitted",
            "deploy.confirmed",
            "invoke.admitted",
            "invoke.settled",
            "upgrade.quorum-sealed",
            "pause.activated",
        ],
        "pulse_metrics": [
            "deploy_latency_ms",
            "invoke_latency_ms",
            "upgrade_cadence",
            "pause_count",
            "bytecode_pin_hit_rate",
        ],
        "persona": "Contract Steward",
        "principals": [
            (
                "Contract Steward",
                "Owns the deploy / upgrade / pause discipline for a contract namespace",
            ),
            ("Auditor", "Replays contract state from the anchored ledger"),
            ("Caller", "Any module invoking a contract method via UAL-gated scope"),
        ],
        "jurisdictions": [
            "SARB-NPSD ledger-programmability guidance",
            "EU MiCA Title III (asset-referenced tokens)",
            "US CFTC / SEC smart-contract guidance",
        ],
        "rail_partners": [
            ("KoreChain", "contract host + anchor"),
            ("Supersonic", "multi-chain mirror deploy"),
        ],
        "replicas": "6 deploy / 6 invoke / 4 upgrade / 2 pause / 2 uetr-search",
        "pod_profile": "4 vCPU / 8Gi per replica; HSM-backed pod for deploy-key custody",
        "corridors": ["kn-zar-za", "kn-usd-us", "kn-eur-eu", "kn-gbp-uk"],
        "top_risks": [
            (
                "Unauthorised upgrade attempt",
                "Catastrophic",
                "Quorum envelope refusal + KoreVault custody + Sentinel posture",
            ),
            (
                "Bytecode-manifest mismatch",
                "High",
                "Build-manifest verification + deploy refusal on mismatch",
            ),
            (
                "Deterministic-replay drift",
                "High",
                "State-migration deterministic check + replay audit gate",
            ),
            (
                "Pause abuse by a single operator",
                "High",
                "Quorum-gated pause + Sentinel incident on unilateral attempt",
            ),
            (
                "Upgrade state-migration failure",
                "High",
                "Migration dry-run + quorum review + rollback anchor",
            ),
        ],
        "interfaces": {
            "grpc_call": "DeployContract(DeployRequest) returns (DeployReceipt);",
            "grpc_fields": [
                ("string", "uetr", "// 36-char alphanumeric"),
                ("string", "namespace", "// contract namespace"),
                ("bytes", "bytecode", "// compiled bytecode"),
                (
                    "string",
                    "source_manifest_hash",
                    "// SHA-256 over source + compiler + provenance",
                ),
                ("string", "abi_hash", "// canonical ABI hash"),
                ("QuorumPolicy", "upgrade_quorum", "// m-of-n sovereign signers"),
            ],
            "receipt_fields": [
                ("string", "contract_address", "// KoreChain address"),
                ("string", "anchor_block", ""),
                ("string", "bytecode_hash", ""),
                ("google.protobuf.Timestamp", "deployed_at", ""),
            ],
            "rest_sample": {
                "path": "/v1/smartcontracts/invoke",
                "body": {
                    "uetr": "8a1b4c5d6e7f0a2b3c4d5e6f7a8b9c0d1e2f",
                    "contract": "kc-sc:koresovereign:v1:escrow",
                    "method": "release",
                    "args": [{"name": "lock_id", "value": "se_2026q2_7a0c1e8b2f34"}],
                    "caller_kid": "kid:za_treasury_ops_1",
                    "scope": {"corridor": "kn-zar-za", "lens": "treasury-operations"},
                },
            },
            "cli_sample": (
                "smartcontracts replay \\\n"
                "    --contract kc-sc:koresovereign:v1:escrow \\\n"
                "    --from-block 0x1a44f2 \\\n"
                "    --report /var/evidence/smartcontracts/escrow-replay.json"
            ),
        },
    },
    "supersonic": {
        "code_prefix": "supersonic",
        "risk_prefix": "SSN",
        "service": "SupersonicService",
        "grpc_service": "SupersonicGrpcService",
        "uetr_service": "SupersonicUetrSearchService",
        "domain": "multi-chain deployment injection",
        "namespace": "Supersonic.Module",
        "signal_stem": "supersonic",
        "events": [
            "inject.admitted",
            "fanout.dispatched",
            "chain.confirmed",
            "fanout.sealed",
            "revert.issued",
            "bridge.degraded",
        ],
        "pulse_metrics": [
            "dispatch_latency_ms",
            "fanout_parity_pct",
            "bridge_health_score",
            "revert_count",
            "chain_rtt_ms",
        ],
        "persona": "Injection Steward",
        "principals": [
            ("Injection Steward", "Owns the sovereign multi-chain injection pipeline"),
            ("Bridge Operator", "Maintains chain-level bridge health envelopes"),
            ("Auditor", "Replays fan-outs from the pinned bytecode register"),
        ],
        "jurisdictions": [
            "EU MiCA Title IV (crypto-asset service providers)",
            "US SEC Rule 15c2-11 disclosure analogues",
            "SARB Exchange Control Circular 8",
        ],
        "rail_partners": [
            ("SmartContracts", "platform-side contract authority"),
            ("KoreChain", "deploy anchor"),
            ("RailSync", "cross-chain UV plane"),
        ],
        "replicas": "8 inject / 10 fan-out / 6 confirm / 4 revert / 2 bridge-health",
        "pod_profile": "4 vCPU / 8Gi per fan-out replica; HSM-backed deploy-key pods",
        "corridors": ["kn-zar-za", "kn-usd-us", "kn-eur-eu", "kn-jpy-jp", "kn-sgd-sg"],
        "top_risks": [
            (
                "Partial fan-out admitted to production",
                "Catastrophic",
                "Full-set revert + KoreChain-anchored rollback + Sentinel incident",
            ),
            (
                "Bridge compromise on a target chain",
                "Catastrophic",
                "Bridge-health probe + admission refusal + Sentinel posture",
            ),
            (
                "Bytecode drift between chains",
                "High",
                "Per-chain bytecode pin + replay audit",
            ),
            (
                "Nonce-manager collision",
                "High",
                "Chain-local nonce manager + retry envelope + revert",
            ),
            (
                "Dispatch window exceeded",
                "Medium",
                "p95 dispatch budget + automatic re-schedule + refusal",
            ),
        ],
        "interfaces": {
            "grpc_call": "InjectMultiChain(InjectRequest) returns (InjectReceipt);",
            "grpc_fields": [
                ("string", "deploy_id", "// KOR-SSONIC-prefixed identifier"),
                ("string", "uetr", "// 36-char alphanumeric"),
                (
                    "repeated ChainTarget",
                    "targets",
                    "// ethereum | bitcoin | tron | polygon | bsc | avalanche | arbitrum | optimism | base | solana",
                ),
                ("bytes", "bytecode", ""),
                ("map<string, string>", "config", "// chain-specific deploy args"),
                ("string", "lick_signature", "// HMAC-SHA256 seal"),
            ],
            "receipt_fields": [
                ("string", "deploy_id", ""),
                ("repeated ChainConfirmation", "confirmations", ""),
                ("string", "anchor_block", ""),
                ("google.protobuf.Timestamp", "sealed_at", ""),
            ],
            "rest_sample": {
                "path": "/v1/supersonic/inject",
                "body": {
                    "deploy_id": "KOR-SSONIC-7a4b1c8d2e3f",
                    "uetr": "9b2c5d6e7f8a0b1c2d3e4f5a6b7c8d9e0f1a",
                    "targets": ["ethereum", "polygon", "arbitrum", "optimism", "base"],
                    "bytecode_hash": "0x4c9b2e8a1f5b3c67d89e0a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d",
                    "lick_signature": "hmac-sha256:3f1c...",
                    "caller_kid": "kid:za_engineering_a",
                },
            },
            "cli_sample": (
                "supersonic inject \\\n"
                "    --deploy-id KOR-SSONIC-7a4b1c8d2e3f \\\n"
                "    --chains ethereum,polygon,arbitrum,optimism,base \\\n"
                "    --bytecode ./build/contract.bin \\\n"
                "    --report /var/evidence/supersonic/inject.json"
            ),
        },
    },
    "satellitemesh": {
        "code_prefix": "satellitemesh",
        "risk_prefix": "SMH",
        "service": "SatelliteMeshService",
        "grpc_service": "SatelliteMeshGrpcService",
        "uetr_service": "SatelliteMeshUetrSearchService",
        "domain": "satellite-backed sovereign transport",
        "namespace": "SatelliteMesh.Module",
        "signal_stem": "satellitemesh",
        "events": [
            "primary.degraded",
            "satellite.activated",
            "leg.admitted",
            "leg.transited",
            "leg.bridged",
            "satellite.quiesced",
        ],
        "pulse_metrics": [
            "transit_latency_ms",
            "activation_latency_ms",
            "uetr_search_p99_ms",
            "beam_allocation_pct",
            "graph_bridge_hit_rate",
        ],
        "persona": "Mesh Steward",
        "principals": [
            ("Mesh Steward", "Owns activation discipline + beam-allocation governance"),
            ("Evidence Reviewer", "Replays transit ledger from Graph bridge"),
            (
                "Originator",
                "Any sovereign counterparty whose leg is admitted over the satellite corridor",
            ),
        ],
        "jurisdictions": [
            "ITU Radio Regulations",
            "SARB Directive NPS 5 (backup transport)",
            "CPMI-IOSCO PFMI Principle 17 (operational risk)",
        ],
        "rail_partners": [
            ("KoreRouter", "primary-corridor handover"),
            ("KorePay", "sovereign payment leg"),
            ("KoreNow", "near-real-time settlement leg"),
        ],
        "replicas": "4 sense / 6 transit / 4 bridge / 2 uetr-search / 2 quiesce",
        "pod_profile": "2 vCPU / 4Gi per replica; dedicated mTLS egress per satellite ground station",
        "corridors": ["kn-za-backup", "kn-uk-backup", "kn-eu-backup", "kn-apac-backup"],
        "top_risks": [
            (
                "Satellite-corridor activation without primary degradation",
                "High",
                "Posture-gated activation + quorum refusal on unilateral attempt",
            ),
            (
                "Ground-station endpoint compromise",
                "Catastrophic",
                "Quorum-provisioned endpoint set + mTLS + Sentinel posture",
            ),
            (
                "UETR index lag during burst",
                "Medium",
                "Postgres back-pressure + Event-Bus durability + replay",
            ),
            (
                "Evidence bridge loss",
                "High",
                "Graph-mirror retry + KoreChain anchor as canonical store",
            ),
            (
                "Quiesce-on-recovery failure",
                "Medium",
                "Recovery drain workflow + Sentinel page on drain-stall",
            ),
        ],
        "interfaces": {
            "grpc_call": "AdmitTransit(TransitRequest) returns (TransitReceipt);",
            "grpc_fields": [
                ("string", "uetr", ""),
                (
                    "string",
                    "corridor",
                    "// kn-za-backup | kn-uk-backup | kn-eu-backup | kn-apac-backup",
                ),
                ("string", "originator_kid", ""),
                ("bytes", "payload", "// LICK-sealed envelope"),
                (
                    "string",
                    "ground_station",
                    "// activated sovereign ground-station identifier",
                ),
                ("string", "beam_allocation", "// per-window beam allocation handle"),
            ],
            "receipt_fields": [
                ("string", "transit_id", ""),
                ("string", "anchor_block", ""),
                ("google.protobuf.Timestamp", "transited_at", ""),
                ("string", "graph_evidence_uri", ""),
            ],
            "rest_sample": {
                "path": "/v1/satellitemesh/uetr",
                "body": {
                    "uetr": "2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b",
                    "include_graph_evidence": True,
                    "retention_class": "SOVEREIGN_TRANSPORT_7Y",
                },
            },
            "cli_sample": (
                "satellitemesh search-uetr \\\n"
                "    --uetr 2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b \\\n"
                "    --include-graph-evidence \\\n"
                "    --report /var/evidence/satellitemesh/uetr.json"
            ),
        },
    },
    "globalmesh": {
        "code_prefix": "globalmesh",
        "risk_prefix": "GMH",
        "service": "GlobalMeshService",
        "grpc_service": "GlobalMeshGrpcService",
        "uetr_service": "GlobalMeshUetrSearchService",
        "domain": "global mesh control plane",
        "namespace": "GlobalMesh.Module",
        "signal_stem": "globalmesh",
        "events": [
            "node.admitted",
            "node.ejected",
            "topology.converged",
            "snapshot.anchored",
            "route.served",
            "posture.degraded",
        ],
        "pulse_metrics": [
            "topology_publish_ms",
            "routing_decision_ms",
            "stale_graph_count",
            "snapshot_anchor_cadence_s",
            "admission_success_rate",
        ],
        "persona": "Topology Steward",
        "principals": [
            ("Topology Steward", "Owns topology authority + admission gate"),
            ("Regional Quorum", "Signs admission + ejection envelopes per region"),
            ("Routing Consumer", "Any module requesting a hop-set across the mesh"),
        ],
        "jurisdictions": [
            "CPMI-IOSCO PFMI Principle 17 (operational risk)",
            "SARB Directive NPS 5 (alternate path)",
            "ISO 27001 A.13 (comms security)",
        ],
        "rail_partners": [
            ("SatelliteMesh", "out-of-band backup transport"),
            ("KoreRouter", "primary corridor routing consumer"),
            ("KoreOrchestrator", "cross-module coordination"),
        ],
        "replicas": "4 discover / 4 attest / 6 admit / 8 route / 4 anchor",
        "pod_profile": "2 vCPU / 4Gi per replica; NVMe-backed PV for topology snapshots",
        "corridors": [
            "kn-za-core",
            "kn-uk-core",
            "kn-eu-core",
            "kn-us-core",
            "kn-apac-core",
        ],
        "top_risks": [
            (
                "Stale-topology routing",
                "High",
                "Health-gated admission + snapshot anchor cadence + consumer TTL refresh",
            ),
            (
                "Regional-quorum compromise",
                "Catastrophic",
                "Quorum rotation + KoreVault custody + Sentinel posture",
            ),
            (
                "Convergence-event anchor loss",
                "High",
                "Snapshot retry + canonical anchor gate + Sentinel incident",
            ),
            (
                "Posture-override by single operator",
                "High",
                "Quorum-gated posture + audit replay",
            ),
            (
                "Topology-publish race",
                "Medium",
                "Canonical version counter + refusal on out-of-order publish",
            ),
        ],
        "interfaces": {
            "grpc_call": "PublishTopology(TopologyPublishRequest) returns (TopologyReceipt);",
            "grpc_fields": [
                ("string", "snapshot_id", ""),
                (
                    "repeated MeshNode",
                    "nodes",
                    "// node set with KoreID + region + posture + health",
                ),
                ("repeated MeshEdge", "edges", "// hop-cost + corridor"),
                ("bytes", "quorum_seal", "// m-of-n sovereign signer envelope"),
                ("string", "lick_signature", "// HMAC-SHA256 seal"),
            ],
            "receipt_fields": [
                ("string", "snapshot_id", ""),
                ("string", "anchor_block", ""),
                ("uint64", "version", "// monotonic topology version"),
                ("google.protobuf.Timestamp", "published_at", ""),
            ],
            "rest_sample": {
                "path": "/v1/globalmesh/route",
                "body": {
                    "request_id": "gmh-req-2026q2-4a1b2c3d",
                    "origin_region": "za",
                    "destination_region": "eu",
                    "corridor": "kn-za-eu",
                    "tolerance": {"max_hops": 4, "min_posture": "NOMINAL"},
                },
            },
            "cli_sample": (
                "globalmesh topology \\\n"
                "    --snapshot latest \\\n"
                "    --include-posture \\\n"
                "    --report /var/evidence/globalmesh/topology.json"
            ),
        },
    },
    "togglemanagement": {
        "code_prefix": "togglemanagement",
        "risk_prefix": "TGL",
        "service": "ToggleManagementService",
        "grpc_service": "ToggleManagementGrpcService",
        "uetr_service": "ToggleManagementUetrSearchService",
        "domain": "sovereign feature toggles + kill switches",
        "namespace": "ToggleManagement.Module",
        "signal_stem": "togglemanagement",
        "events": [
            "toggle.proposed",
            "toggle.quorum-sealed",
            "toggle.staged",
            "toggle.flipped",
            "killswitch.activated",
            "rollout.paused",
        ],
        "pulse_metrics": [
            "flip_propagation_ms",
            "killswitch_latency_ms",
            "quorum_seal_cadence",
            "rollout_percent_active",
            "unauthorised_flip_count",
        ],
        "persona": "Toggle Steward",
        "principals": [
            ("Toggle Steward", "Owns the toggle catalogue + kill-switch set"),
            ("Engineering Quorum", "Signs material flip envelopes"),
            ("Operations Quorum", "Co-signs kill-switch envelopes"),
            ("Auditor", "Replays toggle history from the anchored log"),
        ],
        "jurisdictions": [
            "SOC 2 CC7 change management",
            "ISO 27001 A.12.1 operational procedures",
            "CPMI-IOSCO PFMI Principle 17 (operational risk)",
        ],
        "rail_partners": [
            ("UAL", "caller-scope policy"),
            ("UFG", "operation-gating"),
            ("Sentinel", "kill-switch escalation"),
        ],
        "replicas": "4 propose / 4 quorum / 4 flip / 2 killswitch / 2 rollout",
        "pod_profile": "2 vCPU / 4Gi per replica; Redis-backed hot toggle cache",
        "corridors": ["kn-zar-za", "kn-usd-us", "kn-eur-eu", "kn-gbp-uk", "kn-sgd-sg"],
        "top_risks": [
            (
                "Unauthorised flip in production",
                "Catastrophic",
                "Quorum envelope refusal + Sentinel incident + anchored denial",
            ),
            (
                "Kill-switch flapping",
                "High",
                "Cooldown gate + quorum re-seal + posture audit",
            ),
            (
                "Stale cache serving flipped state",
                "High",
                "Cache invalidation propagation + TTL gate + readback",
            ),
            (
                "Rollout-percentage misconfiguration",
                "High",
                "Corridor-posture gate + governance review on any change beyond envelope",
            ),
            (
                "A/B cohort drift",
                "Medium",
                "Deterministic KoreID-bound assignment + cohort audit replay",
            ),
        ],
        "interfaces": {
            "grpc_call": "ProposeFlip(FlipProposal) returns (FlipReceipt);",
            "grpc_fields": [
                ("string", "toggle_key", "// canonical key (e.g. ufg.retail.dispatch)"),
                ("string", "environment", "// dev | stage | prod"),
                ("ToggleState", "target_state", "// ON | OFF | ROLLOUT | KILL"),
                (
                    "RolloutPlan",
                    "rollout",
                    "// percentage | cohort | region | corridor",
                ),
                ("bytes", "quorum_seal", "// m-of-n engineering + operations signers"),
                ("string", "proposer_kid", ""),
            ],
            "receipt_fields": [
                ("string", "flip_id", ""),
                ("string", "anchor_block", ""),
                ("google.protobuf.Timestamp", "sealed_at", ""),
                ("google.protobuf.Timestamp", "effective_at", ""),
            ],
            "rest_sample": {
                "path": "/v1/togglemanagement/killswitch",
                "body": {
                    "toggle_key": "ufg.retail.dispatch",
                    "reason": "Sentinel posture degraded on corridor kn-zar-za",
                    "requested_by_kid": "kid:za_operations_a",
                    "co_signer_kid": "kid:za_engineering_a",
                },
            },
            "cli_sample": (
                "togglemanagement history \\\n"
                "    --toggle-key ufg.retail.dispatch \\\n"
                "    --environment prod \\\n"
                "    --report /var/evidence/togglemanagement/history.json"
            ),
        },
    },
    "ual": {
        "code_prefix": "ual",
        "risk_prefix": "UAL",
        "service": "UALModuleService",
        "grpc_service": "UALGrpcService",
        "uetr_service": "UALDecisionSearchService",
        "domain": "unified access policy",
        "namespace": "UAL.Module",
        "signal_stem": "ual",
        "events": [
            "policy.authored",
            "grant.issued",
            "grant.revoked",
            "decision.allowed",
            "decision.denied",
            "elevation.quorum-sealed",
        ],
        "pulse_metrics": [
            "decision_latency_ms",
            "revocation_propagation_ms",
            "elevation_cadence",
            "unauthorised_grant_count",
            "policy_chain_depth_p95",
        ],
        "persona": "Access Steward",
        "principals": [
            ("Access Steward", "Owns policy authorship + grant discipline"),
            ("Governance Quorum", "Signs elevation envelopes"),
            ("Caller", "Any subject whose operation is policy-evaluated"),
            ("Auditor", "Replays decisions from the anchored decision log"),
        ],
        "jurisdictions": [
            "ISO 27001 A.9 access control",
            "SOC 2 CC6 logical access",
            "POPIA s.19 security safeguards",
            "NIST SP 800-162 (ABAC)",
        ],
        "rail_partners": [
            ("KoreID", "subject identity"),
            ("KoreVault", "key custody"),
            ("UFG", "operation authorisation consumer"),
            ("UCC", "secured-transactions scope"),
        ],
        "replicas": "6 evaluate / 4 grant / 4 revoke / 2 elevation / 2 uetr-search",
        "pod_profile": "2 vCPU / 4Gi per replica; Redis-backed hot policy cache",
        "corridors": ["kn-zar-za", "kn-usd-us", "kn-eur-eu", "kn-gbp-uk"],
        "top_risks": [
            (
                "Unauthorised elevation",
                "Catastrophic",
                "Quorum envelope refusal + anchored denial + Sentinel incident",
            ),
            (
                "Stale revocation on cache",
                "High",
                "Push-based revocation propagation + TTL gate + readback",
            ),
            (
                "Policy-chain forgery",
                "Catastrophic",
                "LICK-sealed policy chain + KoreVault custody + Sentinel posture",
            ),
            (
                "Scope over-grant",
                "High",
                "Least-privilege review + governance audit + residual Low",
            ),
            (
                "Decision-log drift",
                "High",
                "Anchored decision envelope + replay integrity gate",
            ),
        ],
        "interfaces": {
            "grpc_call": "EvaluateDecision(DecisionRequest) returns (DecisionReceipt);",
            "grpc_fields": [
                ("string", "subject_kid", ""),
                ("string", "operation", "// canonical action name"),
                ("string", "resource", "// canonical handle"),
                ("string", "corridor", ""),
                ("string", "lens", ""),
                ("bytes", "evidence_envelope", "// LICK-sealed policy chain"),
            ],
            "receipt_fields": [
                ("DecisionOutcome", "outcome", "// ALLOW | DENY"),
                ("string", "anchor_block", ""),
                ("string", "decision_id", ""),
                ("google.protobuf.Timestamp", "decided_at", ""),
            ],
            "rest_sample": {
                "path": "/v1/ual/grant",
                "body": {
                    "subject_kid": "kid:za_ret_a0f31c8b9d4a",
                    "resource": "korepay:leg:issue",
                    "operation": "submit",
                    "scope": {"corridor": "kn-zar-za", "lens": "retail-payments"},
                    "lifespan_minutes": 60,
                    "issuer_kid": "kid:za_access_steward_a",
                },
            },
            "cli_sample": (
                "ual replay \\\n"
                "    --decision-id ual-dec-2026q2-9c1d2e3f \\\n"
                "    --include-evidence \\\n"
                "    --report /var/evidence/ual/replay.json"
            ),
        },
    },
    "ucc": {
        "code_prefix": "ucc",
        "risk_prefix": "UCC",
        "service": "UCCService",
        "grpc_service": "UCCGrpcService",
        "uetr_service": "UCCFilingSearchService",
        "domain": "Uniform Commercial Code filing registry",
        "namespace": "UCC.Module",
        "signal_stem": "ucc",
        "events": [
            "filing.admitted",
            "filing.perfected",
            "continuation.filed",
            "amendment.filed",
            "termination.filed",
            "correction.filed",
        ],
        "pulse_metrics": [
            "perfection_latency_ms",
            "continuation_window_compliance_pct",
            "termination_integrity_pct",
            "filing_evidence_hit_rate",
            "correction_count",
        ],
        "persona": "Filing Steward",
        "principals": [
            (
                "Filing Steward",
                "Owns perfection discipline + continuation window governance",
            ),
            ("Secured Party", "KoreID-bound filer against a debtor"),
            ("Debtor", "KoreID-bound counterparty whose interest is secured"),
            ("Auditor", "Replays filings from the anchored deed envelope"),
        ],
        "jurisdictions": [
            "US UCC Article 9 (all state enactments)",
            "Canada PPSA (provincial)",
            "Australia PPSA 2009",
            "UK Companies Act 2006 Part 25",
            "SARB-adjacent NCR filing surface",
        ],
        "rail_partners": [
            ("KoreID", "debtor + secured-party identity"),
            ("UFG", "filing orchestration"),
            ("RegulatoryGateway", "regulator disclosure"),
        ],
        "replicas": "4 intake / 4 perfect / 2 continuation / 2 amendment / 2 termination / 2 uetr-search",
        "pod_profile": "2 vCPU / 4Gi per replica; encrypted PV for deed retention",
        "corridors": ["kn-usd-us", "kn-cad-ca", "kn-aud-au", "kn-gbp-uk", "kn-zar-za"],
        "top_risks": [
            (
                "Retroactive-perfection attempt",
                "Catastrophic",
                "Perfection-timing immutability + correction via UCC-5 only",
            ),
            (
                "Continuation outside statutory window",
                "High",
                "Window gate + refusal + KorePulse warning cadence",
            ),
            (
                "Unauthorised termination",
                "Catastrophic",
                "Secured-party signature verification + anchored denial",
            ),
            (
                "Signature-mismatch on deed",
                "High",
                "KoreID-bound signature verification + fail-closed",
            ),
            (
                "Jurisdiction-scope misrouting",
                "Medium",
                "Canonical jurisdiction table + quorum-signed scope map",
            ),
        ],
        "interfaces": {
            "grpc_call": "SubmitFiling(FilingRequest) returns (FilingReceipt);",
            "grpc_fields": [
                ("string", "filing_id", ""),
                (
                    "string",
                    "jurisdiction",
                    "// US-DE | US-NY | CA-ON | AU-NSW | UK-EW | ZA",
                ),
                (
                    "FilingKind",
                    "kind",
                    "// UCC1 | UCC3_CONTINUATION | UCC3_AMENDMENT | UCC3_TERMINATION | UCC5",
                ),
                ("string", "debtor_kid", ""),
                ("string", "secured_party_kid", ""),
                ("Collateral", "collateral", "// structured collateral description"),
                ("bytes", "deed_envelope", "// KoreID-signed deed"),
            ],
            "receipt_fields": [
                ("string", "filing_id", ""),
                ("string", "perfection_time", "// immutable"),
                ("string", "anchor_block", ""),
                ("google.protobuf.Timestamp", "admitted_at", ""),
            ],
            "rest_sample": {
                "path": "/v1/ucc/continuation",
                "body": {
                    "filing_id": "ucc-us-de-2026q2-a0f31c8b",
                    "jurisdiction": "US-DE",
                    "secured_party_kid": "kid:us_de_sp_a",
                    "continuation_window_open": "2025-11-15",
                    "continuation_window_close": "2026-05-15",
                    "deed_hash": "0x7b2c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c",
                },
            },
            "cli_sample": (
                "ucc search \\\n"
                "    --debtor-kid kid:us_de_debtor_a \\\n"
                "    --jurisdiction US-DE \\\n"
                "    --include-deed \\\n"
                "    --report /var/evidence/ucc/search.json"
            ),
        },
    },
    "ufg": {
        "code_prefix": "ufg",
        "risk_prefix": "UFG",
        "service": "UFGService",
        "grpc_service": "UFGGrpcService",
        "uetr_service": "UFGOperationSearchService",
        "domain": "financial operations orchestration",
        "namespace": "UFG.Module",
        "signal_stem": "ufg",
        "events": [
            "operation.admitted",
            "operation.classified",
            "operation.dispatched",
            "operation.settled",
            "operation.refused",
            "operation.anchored",
        ],
        "pulse_metrics": [
            "admit_latency_ms",
            "classify_latency_ms",
            "dispatch_latency_ms",
            "refusal_count",
            "anchor_latency_ms",
        ],
        "persona": "Operations Steward",
        "principals": [
            (
                "Operations Steward",
                "Owns classification integrity + dispatch discipline",
            ),
            ("Sovereign Tier Reviewer", "Reviews sovereign-tier refusals"),
            (
                "Downstream Module",
                "Receives dispatched operations (KorePay / SettlementClearing / UCC / ...)",
            ),
            ("Auditor", "Replays operation log from the anchored evidence envelope"),
        ],
        "jurisdictions": [
            "CPMI-IOSCO PFMI Principle 17 (operational risk)",
            "SOC 2 CC7 change management",
            "ISO 27001 A.12 operations security",
            "SARB Directive NPS 1 / 2",
        ],
        "rail_partners": [
            ("UAL", "authorisation"),
            ("UCC", "secured-transactions dispatch"),
            ("SmartContracts", "contract-backed operations"),
            ("Supersonic", "multi-chain dispatch"),
            ("ToggleManagement", "feature-gate check"),
        ],
        "replicas": "6 admit / 6 classify / 8 dispatch / 4 settle / 4 anchor / 2 uetr-search",
        "pod_profile": "4 vCPU / 8Gi per dispatch replica; NVMe-backed PV for operation tape",
        "corridors": [
            "kn-zar-za",
            "kn-usd-us",
            "kn-eur-eu",
            "kn-gbp-uk",
            "kn-sgd-sg",
            "kn-jpy-jp",
        ],
        "top_risks": [
            (
                "Dispatch without UAL clearance",
                "Catastrophic",
                "Hard fail-closed on deny + anchored refusal + Sentinel incident",
            ),
            (
                "Mis-classification routing a sovereign-tier operation as retail",
                "Catastrophic",
                "Classifier ruleset + quorum review on edge cases + audit replay",
            ),
            (
                "Corridor-posture bypass",
                "High",
                "Corridor-posture gate + governance review + anchored denial",
            ),
            (
                "Evidence-envelope incompleteness",
                "High",
                "Refusal on bind failure + structured refusal envelope",
            ),
            (
                "Anchor-latency drift",
                "Medium",
                "Anchor cadence SLO + Sentinel page on breach",
            ),
        ],
        "interfaces": {
            "grpc_call": "DispatchOperation(OperationRequest) returns (OperationReceipt);",
            "grpc_fields": [
                ("string", "uetr", ""),
                (
                    "string",
                    "operation_kind",
                    "// PAYMENT | SETTLEMENT | ESCROW | FILING | CUSTODY",
                ),
                ("string", "risk_tier", "// SOVEREIGN | ENTERPRISE | RETAIL"),
                ("string", "corridor", ""),
                ("string", "caller_kid", ""),
                ("bytes", "evidence_envelope", "// LICK-sealed evidence pack"),
                (
                    "string",
                    "target_module",
                    "// e.g. korepay | settlementclearing | ucc | smartcontracts",
                ),
            ],
            "receipt_fields": [
                (
                    "OperationState",
                    "state",
                    "// ADMITTED | CLASSIFIED | DISPATCHED | SETTLED | REFUSED | ANCHORED",
                ),
                ("string", "operation_id", ""),
                ("string", "anchor_block", ""),
                ("google.protobuf.Timestamp", "completed_at", ""),
            ],
            "rest_sample": {
                "path": "/v1/ufg/operation",
                "body": {
                    "uetr": "5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2d",
                    "operation_kind": "SETTLEMENT",
                    "risk_tier": "SOVEREIGN",
                    "corridor": "kn-zar-za",
                    "caller_kid": "kid:za_treasury_ops_1",
                    "target_module": "settlementclearing",
                    "evidence_envelope": "lick://ufg/evidence/2026q2/5e6f7a8b",
                },
            },
            "cli_sample": (
                "ufg replay \\\n"
                "    --operation-id ufg-op-2026q2-5e6f7a8b \\\n"
                "    --include-evidence \\\n"
                "    --report /var/evidence/ufg/replay.json"
            ),
        },
    },
}


# ---------------------------------------------------------------------------
# Standard sovereign scaffolding — generator functions
# ---------------------------------------------------------------------------


def _arch_for(slug: str) -> list[tuple[str, str, str]]:
    s = _SEEDS[slug]
    ns = s["namespace"]
    name = MODULES_W07[slug]["name"]
    domain = s["domain"]
    service = s["service"]
    grpc = s["grpc_service"]
    uetr = s["uetr_service"]
    return [
        (
            f"{service}",
            f"Authoritative {domain} service.",
            f"Lives in `{ns}/Services/{service}.cs`. Owns the admit → "
            f"classify → act → anchor pipeline for {name} and is the single "
            f"authority through which every {domain} request crosses the "
            f"sovereign boundary inside the Kore Nation.",
        ),
        (
            f"{grpc}",
            f"gRPC surface for {name}.",
            f"Lives in `{ns}/Services/{grpc}.cs`. Presents the canonical "
            f"proto-3 interface to platform callers over HTTP/2 with mutual "
            f"TLS 1.3 and LICK HMAC-SHA256 envelope sealing; refuses any "
            f"request whose envelope fails replay or whose caller identity is "
            f"not KoreID-bound.",
        ),
        (
            f"{uetr}",
            f"UETR-indexed lookup for {name}.",
            f"Lives in `{ns}/Services/{uetr}.cs`. Hosts the authoritative "
            f"UETR-indexed search surface for {domain}, backed by a "
            f"PostgreSQL materialised view and kept hot via the KorePulse "
            f"signal bus; returns the full evidence envelope for every "
            f"matched record.",
        ),
        (
            f"{name}EnvelopeComposer",
            f"Canonical envelope composer.",
            f"Composes the canonical {domain} envelope as deterministic JSON, "
            f"stamps it with a SHA-256 hash over the canonical form, seals "
            f"it under LICK HMAC-SHA256 with the active rotation key class "
            f"and persists the envelope against the module's hash chain.",
        ),
        (
            f"{name}PolicyGate",
            f"UAL-bound authorisation gate.",
            f"Evaluates every admit request against UAL with the caller's "
            f"KoreID-bound signer envelope; refuses admission on any deny "
            f"and emits a structured refusal envelope that is anchored on "
            f"KoreChain as a separate denial record for audit replay.",
        ),
        (
            f"{name}Dispatcher",
            f"Sovereign dispatcher.",
            f"Drives the downstream dispatch path for {domain}, resolves the "
            f"target module against the sovereign module catalogue, emits "
            f"the KorePulse `{s['signal_stem']}.dispatched` signal and binds "
            f"the dispatch to the operation's UETR so every downstream leg "
            f"is UETR-indexed.",
        ),
        (
            f"{name}EvidenceRegistry",
            f"Evidence retention registry.",
            f"Retains the per-operation evidence pack — admit envelope, "
            f"classifier result, dispatch receipt, downstream response, "
            f"anchor record — for the retention class mandated by "
            f"RegulatoryGateway; every pack is sealed under LICK and "
            f"anchored on KoreChain before the module returns.",
        ),
        (
            f"{name}AnchorClient",
            f"KoreChain anchor client.",
            f"Submits the canonical operation envelope to KoreChain under the "
            f"module's deploy identity, captures the anchor block identifier "
            f"and the network confirmation and writes the anchor back into "
            f"the operation record; fail-closed on any anchor failure.",
        ),
        (
            f"{name}SentinelBridge",
            f"Sentinel incident bridge.",
            f"Mirrors structured incidents — quorum-seal failures, evidence "
            f"gaps, posture degradations, anchor-latency breaches — into "
            f"Sentinel under the `{s['signal_stem']}` persona with the full "
            f"evidence envelope attached for triage.",
        ),
        (
            f"{name}OmniViewBinder",
            f"OmniView surface binder.",
            f"Publishes module posture, operation counters and per-corridor "
            f"utilisation to OmniView via the KorePulse signal bus; every "
            f"badge rendered by OmniView for {name} is sourced from this "
            f"binder, not from ad-hoc queries against the module.",
        ),
    ]


def _sec_for(slug: str) -> dict:
    s = _SEEDS[slug]
    name = MODULES_W07[slug]["name"]
    domain = s["domain"]
    juris = s["jurisdictions"]
    return {
        "threats": [
            (
                "Spoofing",
                f"Fabricated caller identity on a {domain} admit",
                f"Every caller is KoreID-bound at the gRPC boundary; "
                f"{name}PolicyGate refuses admission when the signer envelope "
                f"cannot be resolved to a current KoreID signer set.",
            ),
            (
                "Tampering",
                f"Altered envelope in flight between the caller and {name}",
                "Every envelope carries a SHA-256 canonical-form hash and a "
                "LICK HMAC-SHA256 seal under rotation; mismatch at admission "
                "voids the request and emits a structured refusal envelope.",
            ),
            (
                "Repudiation",
                f"Caller denies a {domain} operation they admitted",
                "Every operation carries a UETR, an evidence envelope, an "
                "anchored receipt on KoreChain and the caller's KoreID-bound "
                "signature; repudiation would require producing an "
                "alternative anchored record, which does not exist.",
            ),
            (
                "Information Disclosure",
                f"Leak of sovereign {domain} evidence",
                "Evidence packs are lens-scoped and sealed under LICK with "
                "retention-class-bound key material; cross-lens reads are "
                "refused by KoreVault scope and every access is logged.",
            ),
            (
                "Denial of Service",
                f"Flood of {domain} admit requests",
                "Admission is KEDA-scaled on request depth; UAL-gated rate "
                "limits hold per-caller per-minute ceilings; overflow is "
                "shed with a structured rate-limit refusal envelope.",
            ),
            (
                "Elevation of Privilege",
                f"Attempt to dispatch a {domain} operation outside the "
                f"caller's sanctioned scope",
                f"{name}PolicyGate consults UAL with the full policy chain; "
                "any scope over-reach is refused and mirrored to Sentinel as "
                "an elevation-attempt incident.",
            ),
        ],
        "crypto": [
            f"HMAC-SHA256 LICK envelopes on every {domain} operation pack",
            "KoreID-bound signer envelopes on caller admission and on "
            "quorum-sealed escalation paths",
            "SHA-256 canonical-form hash on every admitted envelope anchored "
            "on KoreChain",
            "TLS 1.3 with mutual authentication on every external surface "
            f"exposed by `{s['namespace']}`",
            "KoreVault-backed key custody with quarterly rotation for every "
            "signing-key class used by the module",
        ],
        "regulatory": [
            (juris[0], "Operational-risk envelope"),
            (
                "POPIA / GDPR Art. 5",
                "Lawfulness, fairness and minimisation of processing",
            ),
            (juris[1], "Sectoral discipline"),
            (
                "CPMI-IOSCO PFMI Principle 17",
                "Operational risk of a financial market infrastructure",
            ),
            (
                juris[2] if len(juris) > 2 else "ISO 27001 A.9 / A.13",
                "Access control and communications security",
            ),
            ("ISO 27001 A.9 / A.13", "Access control and communications security"),
        ],
    }


def _ops_for(slug: str) -> dict:
    s = _SEEDS[slug]
    name = MODULES_W07[slug]["name"]
    domain = s["domain"]
    sig = s["signal_stem"]
    events = s["events"]
    return {
        "slo": list(MODULES_W07[slug]["metrics"])
        + [
            ("Anchor latency p99", "≤ 7 s", "complete → anchored on KoreChain"),
            (
                "Refusal-evidence hit-rate",
                "100%",
                "every refusal carries a structured envelope",
            ),
        ],
        "runbooks": [
            (
                "Quorum-seal failure",
                f"A {domain} envelope that requires quorum sealing fails to "
                "collect a complete signer set inside the quorum window; the "
                "envelope is held open, the missing signers are paged, the "
                f"`{sig}.quorum.stall` signal is emitted, and the envelope "
                "is either resumed when quorum completes or refused and "
                "anchored as a denial record on window close.",
            ),
            (
                "Evidence-envelope gap",
                f"A {domain} admit request arrives without the full evidence "
                "pack required by the classifier; the request is refused "
                f"closed with a structured `{sig}.evidence.gap` refusal "
                "envelope, the caller is notified and Sentinel is paged if "
                "the gap pattern recurs.",
            ),
            (
                "Anchor-latency breach",
                "Anchor latency crosses the p99 SLO; KorePulse fires the "
                f"`{sig}.anchor.latency` alert, the anchor client's retry "
                "envelope is widened under governance review, and any in-"
                "flight operation that fails to anchor inside the extended "
                "window is rolled back under the module's anchor-rollback "
                "workflow.",
            ),
            (
                "Corridor-posture degradation",
                "A corridor carried by the module is posture-degraded by "
                "KorePulse; admission of new operations on the corridor is "
                f"frozen, existing operations complete or are refused, "
                "and the module emits a posture-degraded badge to OmniView "
                "until the corridor returns to nominal.",
            ),
            (
                "UAL elevation attempt",
                "UAL returns a deny on an elevation path; the attempt is "
                "anchored as a denial record, Sentinel is paged under the "
                f"`{sig}` persona with the full policy chain attached, and "
                "the caller is notified through the standard refusal path.",
            ),
        ],
        "observability": [
            (f"KorePulse signals: " + ", ".join(f"`{sig}.{e}`" for e in events) + "."),
            ("Metrics: " + ", ".join(f"`{m}`" for m in s["pulse_metrics"]) + "."),
            (
                "Traces: admit → classify → dispatch → settle → anchor "
                f"across `{s['namespace']}`."
            ),
            (
                f"Dashboards: {name} Funnel, {name} Corridor Posture, "
                f"{name} Anchor Health, {name} Refusal Patterns."
            ),
            "Per-operation UETR and caller KoreID in every structured log "
            "line so the operation can be reconstructed from the log plane "
            "alone.",
        ],
        "evidence": [
            (f"Per-operation admit envelope", "Canonical JSON + SHA-256 hash"),
            (f"Per-operation classifier result", "Risk-tier + corridor + lens record"),
            (f"Per-operation dispatch receipt", "Downstream module reply"),
            (f"Per-operation anchor record", "KoreChain block identifier"),
            (f"Per-operation LICK seal", "HMAC-SHA256 under rotation key class"),
        ],
    }


def _iface_for(slug: str) -> list[tuple[str, str, str]]:
    s = _SEEDS[slug]
    name = MODULES_W07[slug]["name"]
    iface = s["interfaces"]

    grpc_lines = [iface["grpc_call"], ""]
    grpc_lines.append("message Request {")
    for i, (ty, field, note) in enumerate(iface["grpc_fields"], start=1):
        comment = f"   {note}" if note else ""
        grpc_lines.append(f"  {ty} {field} = {i};{comment}")
    grpc_lines.append("}")
    grpc_lines.append("")
    grpc_lines.append("message Receipt {")
    for i, (ty, field, note) in enumerate(iface["receipt_fields"], start=1):
        comment = f"   {note}" if note else ""
        grpc_lines.append(f"  {ty} {field} = {i};{comment}")
    grpc_lines.append("}")
    grpc_block = "\n".join(grpc_lines) + "\n"

    rest = iface["rest_sample"]
    import json as _json

    rest_body = _json.dumps(rest["body"], indent=2, sort_keys=False)
    rest_block = (
        f"POST {rest['path']}\n"
        f"Authorization: Bearer <koreid-caller-token>\n\n"
        f"{rest_body}\n"
    )

    cli_block = iface["cli_sample"] + "\n"

    return [
        (f"Canonical {name} admit (gRPC)", "proto", grpc_block),
        (f"{name} operation submission (JSON)", "json", rest_block),
        (f"{name} evidence replay (CLI)", "bash", cli_block),
    ]


def _adj_for(slug: str) -> dict[str, list[tuple[str, str]]]:
    meta = MODULES_W07[slug]
    integrations = meta["integrations"]
    # first half of integrations treated as upstream (authoritative sources),
    # remainder as downstream (authoritative sinks); every value is slug-
    # specific and hand-annotated per slug.
    annotations = {
        "smartcontracts": {
            "korechain": "Contract host + anchored state",
            "korevault": "Deploy-key custody",
            "ual": "Caller-scope policy",
            "lick": "Envelope sealing",
            "korepulse": "Lifecycle signal bus",
            "sentinel": "Incident escalation",
            "regulatorygateway": "Regulator disclosure on upgrade / pause",
        },
        "supersonic": {
            "smartcontracts": "Platform-side contract authority",
            "korechain": "Deploy envelope anchor",
            "korevault": "Deploy-key custody",
            "lick": "Envelope sealing",
            "sentinel": "Incident escalation on partial fan-out",
            "korepulse": "Dispatch signal bus",
            "railsync": "Cross-chain UV plane",
        },
        "satellitemesh": {
            "korepulse": "Corridor-posture feed",
            "koreid": "Originator + ground-station identity",
            "korerouter": "Primary-corridor handover",
            "korenow": "Near-real-time settlement posting",
            "koreorchestrator": "Cross-module coordination",
            "korepay": "Sovereign payment leg",
            "korevalues": "Mark-to-market under degraded conditions",
        },
        "globalmesh": {
            "satellitemesh": "Out-of-band transport consumer",
            "korepulse": "Convergence signal bus",
            "koreorchestrator": "Cross-module coordination consumer",
            "korerouter": "Primary-corridor routing consumer",
            "sentinel": "Posture-degradation escalation",
            "corridormanagement": "Corridor scope definitions",
            "lick": "Publication sealing",
        },
        "togglemanagement": {
            "ual": "Caller-scope policy for flip proposals",
            "ucc": "Secured-transactions toggle surface",
            "ufg": "Operation-gate consumer",
            "sentinel": "Kill-switch incident escalation",
            "korepulse": "Flip signal bus",
            "lick": "Envelope sealing",
            "regulatorygateway": "Regulator disclosure on flags with regulatory effect",
        },
        "ual": {
            "koreid": "Subject identity",
            "korevault": "Signing-key custody",
            "ucc": "Secured-transactions scope consumer",
            "ufg": "Operation-authorisation consumer",
            "sentinel": "Posture-degradation escalation",
            "regulatorygateway": "Regulator lens consumer",
            "korepulse": "Decision signal bus",
        },
        "ucc": {
            "koreid": "Debtor + secured-party identity",
            "korevault": "Deed-signature custody",
            "ual": "Secured-party scope policy",
            "ufg": "Filing-orchestration consumer",
            "regulatorygateway": "Regulator disclosure consumer",
            "koreaudit": "Retention consumer",
            "lick": "Deed envelope sealing",
        },
        "ufg": {
            "ual": "Authorisation decision consumer",
            "ucc": "Secured-transactions dispatch consumer",
            "togglemanagement": "Feature-gate check consumer",
            "smartcontracts": "Contract-backed operation dispatch",
            "supersonic": "Multi-chain dispatch orchestration",
            "sentinel": "Incident escalation consumer",
            "korepulse": "Operation signal bus",
            "regulatorygateway": "Regulator disclosure consumer",
        },
    }[slug]
    pairs = [(dep, annotations[dep]) for dep in integrations]
    half = max(3, len(pairs) // 2)
    return {
        "upstream": pairs[:half],
        "downstream": pairs[half:]
        + [
            ("koreaudit", "Evidence-pack retention"),
            ("korechain", "Operation anchoring"),
            ("omniview", f"{meta['name']} lifecycle badges"),
        ],
    }


def _dep_for(slug: str) -> dict[str, str]:
    s = _SEEDS[slug]
    hashes = {
        "smartcontracts": "e2e664c20b18",
        "supersonic": "40a13b748ecc",
        "satellitemesh": "56bd4a6a51d3",
        "globalmesh": "85a5b1489f95",
        "togglemanagement": "52237c2206b0",
        "ual": "1c5e9db92c22",
        "ucc": "1f76ce66e7d0",
        "ufg": "d498b870b91a",
    }
    return {
        "target": f"AKS cluster `akskoreneet` — {slug} namespace",
        "namespace": f"{slug}-prod",
        "runtime": f".NET 10 (`{s['namespace']}.csproj`) + gRPC",
        "image": f"kmsacr.azurecr.io/{slug}:v1.0.0-g{hashes[slug]}",
        "replicas": s["replicas"],
        "resources": s["pod_profile"],
    }


def _risk_for(slug: str) -> list[tuple[str, str, str, str]]:
    s = _SEEDS[slug]
    out = []
    for i, (desc, rating, control) in enumerate(s["top_risks"], start=1):
        rid = f"RR-{s['risk_prefix']}-{i:02d}"
        out.append((rid, desc, rating, f"{control}; residual Low."))
    return out


def _refs_for(slug: str) -> list[str]:
    s = _SEEDS[slug]
    meta = MODULES_W07[slug]
    return [
        *s["jurisdictions"],
        "CPMI-IOSCO PFMI Principle 17 — Operational risk of a financial market infrastructure",
        "SOC 2 Type II — Operational controls",
        "ISO 27001 Annex A.9 / A.13 — Access control and communications security",
        "IETF RFC 9380 — BLS signatures",
        "NIST FIPS 180-4 — SHA-256",
        "NIST SP 800-57 — Key management",
        f"KoreNet internal: `{s['namespace']}/Services/*` ({s['service']}, {s['grpc_service']}, {s['uetr_service']})",
        f"KoreNet internal: {meta['name']} sovereign operating doctrine (Kore Society Sovereign DAO Cooperative)",
        "KoreNet internal: `KoreChain.Module` — sovereign anchor ledger",
    ]


# ---------------------------------------------------------------------------
# Materialised dicts consumed by expand.py / build_pdfs.py
# ---------------------------------------------------------------------------

ARCHITECTURE_W07: dict[str, list[tuple[str, str, str]]] = {
    slug: _arch_for(slug) for slug in ORDER_W07
}

SECURITY_W07: dict[str, dict] = {slug: _sec_for(slug) for slug in ORDER_W07}

OPERATIONS_W07: dict[str, dict] = {slug: _ops_for(slug) for slug in ORDER_W07}

INTERFACES_W07: dict[str, list[tuple[str, str, str]]] = {
    slug: _iface_for(slug) for slug in ORDER_W07
}

ADJACENCY_W07: dict[str, dict[str, list[tuple[str, str]]]] = {
    slug: _adj_for(slug) for slug in ORDER_W07
}

DEPLOYMENT_W07: dict[str, dict[str, str]] = {slug: _dep_for(slug) for slug in ORDER_W07}

RISK_REGISTER_W07: dict[str, list[tuple[str, str, str, str]]] = {
    slug: _risk_for(slug) for slug in ORDER_W07
}

REFERENCES_W07: dict[str, list[str]] = {slug: _refs_for(slug) for slug in ORDER_W07}
