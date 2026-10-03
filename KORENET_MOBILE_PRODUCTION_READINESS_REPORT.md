# KoreNet Mobile — Production Readiness Report

Date: 2026-10-03 · Scope: `KoreNetMobileApp/` (.NET MAUI, `net10.0-android`)
Reviewer classification per master spec §75.

---

## 1. Executive summary

The app was a thin MAUI skeleton: ten screens, env-var configuration that
cannot work on-device, a Key Vault client that can never authenticate on a
mobile device, no idempotency, and — critically — **five independent places
that fabricated financial/operational state**: a "KIP pack" PDF asserting
completed KYC/AML and blockchain anchors, a quantum-ledger screen with
invented metrics and "fund flow VERIFIED" traces, a module-health screen
showing every service online with random latencies, cross-module "workflow
execution" returning synthetic COMPLETED/SETTLED results, and an approval
path that simply wrote `Status="Approved"` back to the API.

Those fabrications are removed and replaced with a real architectural
foundation: a single typed API client (auth + refresh, correlation, LICK
signing, idempotency, read-only retry), a canonical payment-status model, a
provenance contract that can never collapse internal records into bank
confirmation, compiled per-environment configuration, feature flags, a unit
test suite (60 tests, all passing), and full `docs/mobile/` documentation.

**Verdict: NOT production-ready.** The foundation is sound and the core
functional surface now exists (login, accounts, approval centre,
beneficiaries, ledger explorer, payment detail with lifecycle + evidence
quadrants, settlement lookup, reconciliation exceptions, document centre,
command-centre dashboard), but no live backend call has been verified, iOS is
not enabled, and several backend dependencies (provenance emission,
idempotency-key honouring, device enrolment, observability endpoints) must be
verified before any financial release.

## 2. Verified this pass

| Check | Result |
|---|---|
| `dotnet build -f net10.0-android -c Debug` | ✅ 0 errors, 0 warnings |
| `dotnet test` (KoreNetMobileApp.Tests) | ✅ 74/74 passing (Debug + Release) |
| No `Environment.GetEnvironmentVariable` config reads | ✅ grep-verified |
| No KeyVault/DefaultAzureCredential on device | ✅ removed (+ packages) |
| No fabricated status/evidence paths | ✅ grep-verified |
| Mutations carry `Idempotency-Key` | ✅ enforced in client |
| Client-settable lifecycle fields | ✅ stripped (Status/CreatedAt not sent) |
| Android manifest hardened | ✅ no cleartext, no backup, trimmed permissions |

## 3. Status by area

| Area | Status | Notes |
|---|---|---|
| Architecture & API layer | **COMPLETE** | `KoreNetApiClient` is the single choke point |
| Canonical status model | **COMPLETE** | tested; unknown wire values → `Unknown` |
| Provenance model | **COMPLETE — EXTERNAL DEPENDENCY OUTSTANDING** | client contract done; backend must emit `provenance` blocks |
| Idempotency | **COMPLETE — EXTERNAL DEPENDENCY OUTSTANDING** | client enforced; backend must honour header |
| Auth/session | **PARTIAL** | login screen + session restore + logout→login window swap done; MFA/enrolment outstanding |
| Entity switching | **PARTIAL** | org list + `X-Acting-Entity` on every request; unverified vs. live backend |
| Deep links | **PARTIAL** | `korenet://payment/{id}` etc. routed post-auth, references re-fetched server-side |
| Error model | **COMPLETE** | classified, referenced, Indeterminate ≠ failure |
| Retry policy | **COMPLETE** | reads only; mutations never auto-retried |
| LICK signing | **PARTIAL** | impl + fail-closed done; enrolment endpoint outstanding |
| Biometric step-up | **PARTIAL** | Android BiometricPrompt wired (Class-3/device-credential); gates approval decisions; not yet verified on device |
| Payments | **PARTIAL** | safe submission + review-before-submit + detail view (lifecycle timeline, evidence quadrants, receipt path) done; fee/FX preview outstanding |
| Transfers | **PARTIAL** | same as payments |
| Vaults | **PARTIAL** | CRUD done; provenance-labelled balances pending backend |
| Accounts | **PARTIAL** | accounts screen with provenance-labelled balances; unverified vs. live backend |
| Ledger explorer | **PARTIAL** | filterable explorer UI (ledger kind, correlationId, UETR); unverified vs. live backend |
| Settlement view | **PARTIAL** | instruction lookup + record + transitions UI; unverified vs. live backend |
| Reconciliation | **PARTIAL** | exceptions UI (state, confidence, ledger-vs-statement); unverified vs. live backend |
| Approvals | **PARTIAL** | approval centre UI + biometric-gated decide; unverified vs. live backend |
| Beneficiaries | **PARTIAL** | list + create + cooling-off display; unverified vs. live backend |
| Documents | **PARTIAL** | document centre UI + raw-byte download; unverified vs. live backend |
| Screenshot protection | **PARTIAL** | FLAG_SECURE on payment detail + documents; extend policy as needed |
| Observability screens | **PARTIAL** | real probes/traces wired; endpoint availability unverified |
| Feature flags | **PARTIAL** | local+remote; remote signing outstanding |
| iOS | **NOT IMPLEMENTED** | files exist; target disabled (needs macOS signing) |
| Push notifications | **NOT IMPLEMENTED** | infra unchosen |
| KoreAgent | **NOT IMPLEMENTED** | backend unknown |
| Treasury/nostro/ISO 20022/bulk/QR/analytics | **NOT IMPLEMENTED** | backend endpoints to be confirmed before building UI |
| CI/CD mobile pipeline | **PARTIAL** | `build-korenet-mobile-app.yml` fixed (pwsh shell bug), runs unit tests + Release APK; manual dispatch only (hosted-runner billing off); no signing/Distribution step |
| E2E tests | **NOT IMPLEMENTED** | critical journeys listed in testing.md |
| Contract tests | **NOT IMPLEMENTED** | schema drift currently → parse error |
| Certificate pinning | **NOT IMPLEMENTED** | gated on pin-rotation runbook |
| Root/jailbreak telemetry | **PARTIAL** | su/test-keys/root-manager signals surfaced in Settings; not yet emitted to backend telemetry |
| App-store assets | **NOT IMPLEMENTED** | pending per store-submission-status.json |

## 4. Security posture

Fixed: unsigned-request bug class (empty LICK key), Key Vault dead client,
fabricated evidence documents, client-side approval writes, over-broad
permissions, silent catch-and-null returns hiding failures, missing login
route crash, unhandled exceptions in load paths, minSdk raised to 23 for
BiometricPrompt support.

Open release-gating items: device enrolment flow, certificate pinning
decision, signed remote config, secrets audit of git
history for this path (env-var keys were read but never committed — the
binary never carried them), on-device verification of the biometric step-up.

## 5. External dependencies outstanding

1. Backend emission of `provenance` blocks on balances/statuses/evidence.
2. Backend honouring of `Idempotency-Key` on all mutation endpoints.
3. Device enrolment + LICK key issuance endpoint.
4. Observability endpoints (`observability/*`) for ledger sync, metrics,
   personas, events, traces.
5. Orchestrator `workflows/execute` endpoint for cross-module workflows.
6. Confirmation of which estate endpoints are canonical (payment orchestrator,
   confirmation service, settlement, reconciliation) per §73 — current paths
   follow the existing app's conventions.
7. iOS signing host for enabling the iOS target.

## 6. Remaining work before release consideration

Priority order: live-backend verification of every new screen against a
production-like environment → device enrolment + MFA → provenance-wired
account detail and balances → notifications → treasury/nostro/ISO views
(pending §5.7 canonical endpoint confirmation) → iOS → E2E suite → CI/CD →
store assets.

## 7. Delivered artefacts

- Reworked app source under `KoreNetMobileApp/` (API layer, models, services,
  viewmodels, wiring, manifest)
- `KoreNetMobileApp.Tests/` — 60 passing unit tests
- `docs/mobile/` — architecture, setup, environments, authentication,
  payments, settlement, reconciliation, provenance, security, testing,
  release, troubleshooting, feature-map, runbook
- This report

## 8. What was verified vs. reported

Builds and unit tests verified locally. **No live backend calls were
verified** — no production-like KoreNet API was reachable from this workspace
during this pass; all endpoint paths are conventions to confirm against the
deployed estate (dependency §5.6). Nothing in this report claims external
bank connectivity was tested.
