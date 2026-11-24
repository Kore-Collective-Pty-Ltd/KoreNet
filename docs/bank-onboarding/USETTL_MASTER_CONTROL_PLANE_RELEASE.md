# USETTL Master Control Plane — seven-institution internal release

**Release:** 2026-11-24
**State:** GitHub implementation; internal deployment GATED
**Pull request:** #8459
**Bank-side acceptance:** NOT VERIFIED

## Implemented

- One KoreNet-side policy evaluator for Deutsche Bank AG, Sumitomo Mitsui
  Banking Corporation (SMBC), Bank of Japan, Deutsche Bundesbank, European
  Central Bank, Eswatini Development and Savings Bank (EswatiniBank),
  and Standard Bank Eswatini Limited.
- Seven sets of independent institutional terms, including contractual
  boundaries, internal preparation permissions, candidate settlement operations,
  permitted corridors, proposed settlement-finality evidence, fee terms and
  bank account mandates.
- Cross-institution corridor DE-JP-DB-SMBC-CANDIDATE is restricted to its two
  named institutions and is NOT a live route.
- Central-bank and ECB entries are observer candidates only; they cannot
  submit payment operations through this service.
- All payment, beneficiary credit, nostro crossing, token redemption and bank
  release decisions remain blocked until a separately authorised bank-facing
  connector is implemented, tested and approved.
- Authenticated non-financial readiness and policy evaluation API with
  health, readiness, institution-list and evaluate endpoints.
- Docker image, isolated two-replica ClusterIP Helm chart, default-deny
  egress, restricted ingress, immutable image digest, dedicated Kubernetes
  Secret reference and no public ingress.
- GitHub Actions tests + optional, governance-gated internal-only AKS deployment.

## Settlement policy

The bank-specific contractual authority, credentials, lawful account rights,
bank-controlled KSSCP manifest, and independent beneficiary booking evidence
must all be verified before any separate live financial adapter can operate.
The represented 200T Japan movement, 12T Deutsche Bank debt settlement and
500B ECB interim relief are different, unverified proposals and must not be
aggregated, represented as completed, or used as payment instructions.

An ownership/purchase approval statement does not replace bank-side
signatory or change-of-control authorisation. EswatiniBank and Standard Bank
Eswatini remain separate legal institutions with separate mandates.

## Tests and release commands

~~~sh
python -m unittest discover -s tests -p "test_usettl_master_control_plane.py" -v
python services/usettl-control-plane/server.py --check
docker build -f services/usettl-control-plane/Dockerfile -t usettl-control-plane:ci .
helm lint Infrastructure/helm/korenet-umbrella/charts/usettl-control-plane
~~~

Manual deployment via .github/workflows/usettl-master-control-plane.yml:
require CI green, security review, configured Azure OIDC access, an
approved ACR image, cluster/namespace access, existing non-Git Secret
usettl-control-plane-token (random 32+ character bearer token), approval
from the usettl-internal GitHub environment, and release_internal=true.

The workflow deploys ONLY an internal, no-egress, non-financial policy API.
The Helm release is disabled by default within the umbrella chart. A code
commit or passing unit test is not production deployment. Verification
requires cluster rollout receipts and two ready replicas.

## Acceptance evidence

Each institution must separately supply signed institutional agreement,
verified legal entity and officer authority, signed Bank Node Manifest,
KSSCP trust-anchor approval, bank-side endpoint and certificate authority,
allowed purposes/accounts/currencies/limits, finality evidence path,
revocation, and competent regulator approvals as applicable.

For observer institutions, access must be read-only and approved under their
statutory mandates. Internal mirroring, vault receipt, transport ACK or a
smart contract state is not proof of external bank credit.
