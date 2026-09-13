# CRM Branding Build Validation

Assessment date: 2026-09-13. Local validation only; no build or deployment dispatched.

## Source Binding

- Branding implementation: `66be7182d1a52f3d653976184299523996b04e32`.
- Authorized refreshed source: `0240f222d211222d400fe0ae4ca44e73bf14757a`.
- Observed current main: `28337e5cc78484a1adc72f83a4423d8c8b36b2e4`.
- The workflow requires the requested source to equal current main. The latter
  source has not been substituted into the authorized request.

## Validation

The authorized source was exported from Git into an isolated snapshot. The CRM
operational, control-panel and banking contract suites passed: 131 tests.

The additional bundled persistence change adds `iter_audit(limit=None)` with
ascending `recorded_at, id` order. The default remains 1000 records. An isolated
execution of the exact committed function with mocked connections verified:

- Default and explicit limits remain parameterized.
- Full-history mode orders by timestamp and ID.
- Database errors propagate.
- Connections close on success and failure.
- No real database or production request was used for this check.

Full-history mode uses an unbounded fetch; no large-history performance claim is
made. This validation does not certify Passport provenance or financial backing.

## Remaining Gate

The observed difference from the authorized source to current main is confined
to .NET authorization code and its test baseline. The checked CRM build paths
are unchanged: `services/crm-portal`, `services/shared`, `korenet_infrastructure`,
`.github/workflows/deploy-crm-portal.yml`, and `.dockerignore`.

Obtain explicit approval to build the newer source, then recheck current main
and duplicate workflow runs immediately before dispatch. Do not disable the
source-binding guard. Deployment needs its own immutable-image proposal and
confirmation. Sovereign certification and VellumPay activation are not included.