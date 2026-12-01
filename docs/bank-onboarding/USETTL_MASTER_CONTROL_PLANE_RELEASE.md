# USETTL Unified Master Control Plane — all members, per-pairing authority

Release: 2026-11-24 | PR: #8459 (draft). Internal release gated; no bank production status established.

## Scope

The unified control plane is intended for ALL USETTL members, not only the
ten institutions with new draft pairings. It uses a current, authenticated
KSSCP Institution/Trust/Mandate Registry export for discovery and per-pairing
policy evaluation. General bank directories, BICs, vaults, and KoreNet-owned
nodes do not prove member acceptance or bank execution authority.

The *only ten pairing IDs* with explicit financial disable flags in this
change are:

- USETTL-PREP-DE-DB-20261124: Deutsche Bank AG
- USETTL-PREP-JP-SMBC-20261124: Sumitomo Mitsui Banking Corporation
- USETTL-PREP-JP-BOJ-20261124: Bank of Japan (observer)
- USETTL-PREP-DE-BUBA-20261124: Deutsche Bundesbank (observer)
- USETTL-PREP-EU-ECB-20261124: ECB (observer)
- USETTL-PREP-SZ-ESWATINIBANK-20261124: EswatiniBank
- USETTL-PREP-SZ-STANDARD-20261124: Standard Bank Eswatini
- USETTL-PREP-INT-IMF-20261124: International Monetary Fund (proposed policy engagement)
- USETTL-PREP-INT-WBG-20261124: World Bank Group (proposed project/development engagement; legal contracting entity to be selected)
- USETTL-PREP-INT-BIS-20261124: Bank for International Settlements (proposed central-bank-cooperation and standards consultation)

A separate bank-approved pairing at any of those same institutions retains
its original scope and permissions; this control plane cannot freeze it by
institution name. The new proposed pairings remain disabled until independently
signed, certified and activated by the authorised institution.

## Existing USETTL membership

For the entire estate, use a current KSSCP member-registry export mounted as
a read-only secret (name: usettl-ksscp-member-registry; key: members.json).
Its records must carry canonical institutionId, pairingId, institution name
and an ACTIVE/PENDING/SUSPENDED/REVOKED registry status, and the envelope must
include schemaVersion=1.0.0, source=KSSCP_TRUST_REGISTRY_EXPORT, issuedAt and
expiresAt. This data must originate with the authenticated KSSCP registry;
source strings alone are not independent validation or signed bank proof.

Importing a record never authorises a financial instruction. An ACTIVE
existing pairing returns status DELEGATE_TO_EXISTING_KSSCP with allowed=false
and trusted=false, which means that the existing bank-controlled KSSCP pairing
guard continues to determine authorisation. This new plane neither overrules
nor blocks that guard. Suspended, revoked, mismatched and unknown pairings
are rejected. A separate draft pairing remains blocked even if its parent
institution has a different approved pairing.

When the KSSCP membership snapshot is absent, the service refuses normal
startup rather than falsely claiming complete member coverage. Offline tests
and policy preflight still run.

## Functional architecture

- One institution-wide inventory and control-plane API.
- Bank-by-bank signed terms, distinct permissions, permissible corridors,
  treasury/nostro scopes, proposed collateral, limits, costs, bank-origin
  evidence and finality rules.
- Explicit pairing IDs, no global financial execution disable.
- Authenticated GET /v1/institutions and POST /v1/evaluate.
- This service does NOT dispatch funds, activate bank nodes, create bank
  credentials or assert settlement; live payment adapters remain independently
  authorised under KSSCP, and their routes are unchanged by this change.

## Tests and release

Run from the root of the KoreNet repository:

    python -m unittest discover -s tests -p "test_usettl_master_control_plane.py" -v
    python services/usettl-control-plane/server.py --check
    docker build -f services/usettl-control-plane/Dockerfile -t usettl-control-plane:ci .
    helm lint Infrastructure/helm/korenet-umbrella/charts/usettl-control-plane

Manual internal deployment via .github/workflows/usettl-master-control-plane.yml
requires CI green, security approval, a digest-pinned ACR image, Azure OIDC
and AKS access, the Kubernetes token Secret, a current KSSCP member-registry
Secret, and approval of the usettl-internal environment.

The optional service's Helm chart is disabled by default until approved.
This is NOT a global USETTL disable and does not change existing bank rails.

## Not verified

Current live KSSCP member roster/count, signed bank authorisations, bank-node
deployments and settlement, or successful AKS rollout have not been proven
by this implementation. Proposed 12T Deutsche Bank debt settlement, 200T
Japan movement and ECB 500B interim relief remain separate and unverified.


## Scope correction — ALL USETTL members, not an institution-wide kill switch

The master control plane is **institution-wide**. It ingests all institution
pairings from a current canonical **KSSCP trust registry export** and presents
them in one unified membership/readiness view. The seven prepared entries are
only the initial **pairing-specific pending-approval holds**; they are not the
membership ceiling.

- Existing approved KSSCP pairings are **delegated back to the existing bank
  authority guard**. The new control plane does not replace bank-approved
  financial permissions or switch off working USETTL rails.
- A bank can have both an existing approved pairing and a distinct draft one;
  an exact `pairingId` is mandatory for any financial policy evaluation.
  A request without it is denied by this new API without modifying legacy
  bank-routing permissions.
- For the ten pending `USETTL-PREP-...` pairing IDs, payment/treasury
  actions remain blocked until separately signed bank mandates and technical
  controls are verified. Internal registration and review are permitted.
- No global `financialExecutionEnabled=false` switch exists in the terms.
  The current service deliberately has **no bank-financial connector**; this
  is a service capability limitation, not a disablement of existing members.
- Unknown or non-member institutions receive no new privileges. A generic
  `infra/institution-registry` bank profile does not prove USETTL membership.
- Canonical registry import must be authenticated, current (short TTL), and
  supplied via `USETTL_MEMBER_REGISTRY_PATH` from the Kubernetes Secret
  `usettl-ksscp-member-registry`. The service refuses to start an
  institution-wide listener without the export. A revoked or suspended
  pairing cannot be treated as active.
- The connected repository does not contain a verified live export of **all**
  USETTL members; the full membership count and their external acceptance
  remain to be established. The code supports the scope, but does not
  fabricate an institution roster, signed approvals or bank connectivity.

Operational classification:
`EXISTING_PAIRING_UNCHANGED_NO_NEW_AUTHORIZATION` (delegated) versus
`MANAGED_PREPARED_PAIRING` (draft hold). This is **not** a settlement engine
or a means to bypass bank-originated evidence.

## IMF, World Bank Group and BIS onboarding boundaries

The three new entries are **UNVERIFIED PROPOSALS**, not proof of membership,
partnership, funding, payment-rail access or endorsement. Each is held at the
specific USETTL-PREP-INT-* pairing ID. Independent existing authorised routes
remain unchanged.

| Institution | Proposed USETTL activity | Explicit exclusions |
| --- | --- | --- |
| IMF | Policy coordination, programme due diligence, optional consented read-only evidence review | No IMF lending/grant commitment, SDR creation, banking credentials or monetary authority |
| World Bank Group | Development programme scoping and grant proposal review | World Bank Group is not one interchangeable contracting legal entity; select IBRD, IDA, IFC, MIGA or ICSID, as appropriate, before agreements; no disbursement or guarantee is claimed |
| BIS | Central-bank cooperation, cross-border settlement standards and optional read-only research | No BIS account, existing membership in a BIS network, central-bank authority, payment instruction or BIS endorsement |

All three have zero financial candidate operations, no signed agreement,
no active node, no credential, and no permitted bank transfer. Engagement
requires each organisation's authorised counterparties and applicable
jurisdictional mandate. The August institution grant packs are historical,
conditional proposals only; they do not prove acceptance.
