# USETTL Unified Master Control Plane — all members, per-pairing authority

Release: 2026-11-24 | PR: #8459 (draft). Internal release gated; no bank production status established.

## Scope

The unified control plane is intended for ALL USETTL members, not only the
seven institutions with new draft pairings. It uses a current, authenticated
KSSCP Institution/Trust/Mandate Registry export for discovery and per-pairing
policy evaluation. General bank directories, BICs, vaults, and KoreNet-owned
nodes do not prove member acceptance or bank execution authority.

The *only seven pairing IDs* with explicit financial disable flags in this
change are:

- USETTL-PREP-DE-DB-20261124: Deutsche Bank AG
- USETTL-PREP-JP-SMBC-20261124: Sumitomo Mitsui Banking Corporation
- USETTL-PREP-JP-BOJ-20261124: Bank of Japan (observer)
- USETTL-PREP-DE-BUBA-20261124: Deutsche Bundesbank (observer)
- USETTL-PREP-EU-ECB-20261124: ECB (observer)
- USETTL-PREP-SZ-ESWATINIBANK-20261124: EswatiniBank
- USETTL-PREP-SZ-STANDARD-20261124: Standard Bank Eswatini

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
