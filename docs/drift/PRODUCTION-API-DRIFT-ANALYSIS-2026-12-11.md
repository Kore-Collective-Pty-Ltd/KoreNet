# Production API Drift — Ground-Truth Analysis 2026-12-11

Owner directive: "fix the drift". This document establishes what the drift
actually IS, with evidence, because the fix turns out to be an implementation
program, not a configuration tweak.

## Finding 1 — the onboarding API surface does not exist anywhere (implementation gap)

The sovereign onboarding orchestrators call endpoint families:

  /api/v1/onboard*, /api/v1/tenant/provision, /api/v1/vault/setup,
  /api/v1/credentials*, /api/v1/unification*

Evidence gathered 2026-12-11:

  * Ingress fanout (api.korenet.cloud, 159 paths, extracted live):
    NO ROUTE exists for /api/v1/onboard, /api/v1/tenant, /api/v1/unification,
    /api/v1/credentials, /api/v1/onboarding.
  * FastAPI app (korenet_infrastructure/api/app.py, 2.75 MB):
    ZERO route decorators for these paths. The ~100 "tenant" and ~17
    "/api/v1/onboard" string occurrences are scaffold-lattice CRUD endpoints
    (/api/tenant_access_review_r50/dashboard style) and string references,
    not the designed onboarding API.
  * .NET API build context (.acr-korenet-api-ctx): ZERO matches for
    OnboardingController / tenant/provision / vault/setup.

Conclusion: the onboarding endpoints are a DESIGN artifact (specs in
config/onboarding/specs and the orchestrator scripts) that was never
implemented in any deployable service. The 401/403/404 pattern across all
banks in the 2026-12-10 orchestration evidence is therefore mostly 404-ish
truth: the endpoints are not there. This is not wiring drift — it is an
implementation gap measured in weeks of engineering, per endpoint family:

  * tenant provisioning  — needs identity fabric + directory integration
  * vault setup          — needs Key Vault CSI orchestration logic
  * credentials issuance — needs signing/custody infrastructure
  * unification          — needs the unification orchestrator server side

## Finding 2 — auth-layer drift on endpoints that DO exist (fixable layer)

Endpoints that exist (e.g. /api/onboard -> korenet-korenet-api) reject the
orchestrator's auth pattern: 401 "Re-authentication required", 403 zero-trust
on admin paths. Root cause family: the production zero-trust middleware
accepts standalone LICK (proven working for the governance dry-run probe
2026-12-10), but individual controllers layer additional policy requirements
(ServiceCaller policy, admin claims) that the orchestrator's token does not
carry. Fixable per-controller by aligning the orchestrator's principal with
the policy contract — requires a decision on WHICH principal class
orchestrators should hold (recommendation: dedicated orchestrator identity
with ServiceCaller + AdminScopes, WI-issued, never static keys).

## Finding 3 — deployment spec drift (previously disclosed, still open)

23 live-only env entries on korenet-azuresql-host (estate mode flags,
VECTOR_ZULU_* secrets) preserved live but absent from the governed manifest.
Owner decision pending whether they belong in the manifest.

korenet-korenet-api runs mutable tag 20261208-ull-full — repush risk;
recommend digest pinning like the azuresql-host remediation.

## What was fixed today

  * Ground truth established (this document).
  * Split-brain check executed — see findings in the session report.

## Recommended program (multi-session)

  1. Decide orchestrator principal class; implement ServiceCaller-aligned
     orchestrator identity (unblocks auth-drifted existing endpoints)
  2. Implement onboarding endpoint families in the FastAPI app or .NET API
     per the spec contracts — the largest workstream
  3. Digest-pin korenet-korenet-api; reconcile the 23 env entries
  4. Then re-run live onboarding — the handoff script is ready
