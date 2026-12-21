# CRM M365 SQL Callback Repair

Status: live remediation observed on 2026-10-21; Microsoft-backed user sign-in
verified on 2026-10-22. Verification did not apply schema changes or perform a
rollout.

## Interactive Sign-In Verification

On 2026-10-22 the browser moved from CRM login through Microsoft sign-in and
returned to the CRM dashboard. At 00:38:07.807 UTC, a same-origin browser request
to `/auth/me` returned 200 with `authenticated: true` and `auth_method: m365`.
An independent anonymous request to that endpoint at 00:38:08.460 UTC returned
401 with `authenticated: false`.

The agent did not enter credentials or record identity, token or cookie values.
This verifies the observed Microsoft-backed CRM session, not every CRM workflow,
replica path or authentication policy. Individual callback/finalize responses
and the MFA method were not separately captured. `/auth/status` is a public
configuration endpoint and is not evidence of an authenticated user.

Evidence: [retry verification receipt](../../Receipts/health/20261022-sgb-crm-verification-retry-ed036b34.json).
The earlier incomplete receipt is preserved as a point-in-time observation.

## 2026-10-21 Deployment Verification

At 2026-10-21 13:45-13:46 UTC, `default/crm-portal` generation 662 had two
Ready replicas. Deployment UID `11f1e6b2-c455-463e-a1ea-e54900aa98fd` owns both
pods through its ReplicaSets; both pod image IDs match:

`korenetsacr.azurecr.io/crm-portal@sha256:a84c3d247a0d8f2ae084e567f0a41ae25190652a56b685b82e925724c20bdfb1`

Observed public checks:

- `/health`: 200.
- `/auth/status`: 200, M365 configured.
- `/auth/login/m365`: 302 to Microsoft with the expected callback URI.
- Invalid-state POST `/auth/callback`: 302 back to the local `/auth/login`, not 500.
- Read-only Entra application metadata includes `https://crm.korenet.cloud/auth/callback`.
- SQL metadata verifies `crm.auth_ephemera` exists in the actual `KoreNetProd`
   database on `korenet-sql-san-prod.database.windows.net`; no session/user rows were read.

Offline inspection of the exact serving image confirmed the SQL store/factory,
GET/POST callback declaration, browser-binding cookie, SQL readiness hook and
framework HTTP exception handling. Runtime file SHA-256 values:

| File | SHA-256 |
| --- | --- |
| app.py | f49cade8561806c3e6fa97ae9be3a7458df5c3cacad36e310bfa39a0a3b28126 |
| korenet_auth.py | ec234bb8d5cf637ef6f00ae01cc0ffee1159b0bce9855a4348cacea52b453f34 |
| oauth_sql_store.py | b656013d8e3dde3c85e7b76860c41554fd812d111ae7103cdefd2c3aa76e00ca |

The 2026-10-21 checks did not include a real user sign-in. That limitation is
superseded by the interactive-session verification above, not by the earlier
mocked tests. The deployment checks do not independently attest who approved or
executed the earlier rollout, or all database permissions.

## Verified Changes

- CRM OAuth flows and first-party login tickets use `crm.auth_ephemera`, not pod-local files.
- Keys are hashed and tenant/client-scoped; expiry uses SQL UTC and consumption is atomic and single-use.
- GET and form-POST callbacks recover across replicas without the original cookie.
- The requested local return path is stored server-side and cannot be replaced at finalize.
- A short-lived Secure/HttpOnly first-party cookie binds finalization to the initiating browser; callbacks do not prematurely create an authenticated session.
- Dedicated client secrets are paired only with matching sign-in client IDs.
- Readiness fails if the SQL table or required SELECT/INSERT/DELETE permissions are missing.
- Storage failures use redacted structured observability; role and domain controls are unchanged.
- The CRM catch-all handler preserves framework HTTP error status/headers, including method rejection, instead of converting them into 500.

## Validation

122 focused auth, schema and mail-contract tests plus one real-app HTTP-error
regression passed. This includes a disposable
SQL Server LocalDB migration, concurrent one-time consumption and expiry test.
Executor typecheck, Python compilation and runbook YAML parsing passed.
The exact CRM candidate image also passed nine callback/store regressions as a
non-root user with a read-only filesystem. No live credentials were used in tests.
The image emitted an existing requests/chardet compatibility warning; no full
real-user Microsoft callback success is claimed from the mocked token exchanges.
Pylance's deferred syntax tool was unavailable; no editor-interpreter claim is made.

Earlier tested candidate (not the current serving image): `korenetsacr.azurecr.io/crm-portal@sha256:dd05b96219b49ca8f47fdc50f1c28d37c2500b8ed98667dc27c3947e7d37dfeb`

Source binding: sealed workspace snapshot, not reviewed `origin/main`.
Snapshot SHA-256: `4dcd03c88798b2ba13af324a4b0f8f3a7705623c2e687288d91ef7905e504db9`.

## Historical 2026-10-17 Baseline

At the 2026-10-17 inspection, `default/crm-portal` had two Ready replicas with
runtime digest `korenetsacr.azurecr.io/crm-portal@sha256:3a262839dbea131ea23151602cfec4532ca85424ea722d1148c10e0aa55fa9ad`.
The Deployment spec still used `crm-portal:sql-latest`; the existing rollout guard
does not accept that tag as an attested immutable baseline. Revalidate at execution.

Public `/health` and `/auth/status` returned 200. M365 initiation redirected to
Microsoft with `https://crm.korenet.cloud/auth/callback`. A synthetic POST callback
with no real code returned 500 on the then-current image. The source catch-all handler
was shown locally to convert expected HTTP exceptions into 500 and is repaired,
but this does not independently establish every cause of the live callback failure.
Completing a real Microsoft user callback remains
untested and must be verified after rollout without exposing codes or tokens.

SQL metadata identified `korenet-sql-san-prod.database.windows.net/KoreNetProd`;
`crm.auth_ephemera` was absent at that inspection; it is present in the current
observation above. Observer permissions do not prove CRM workload rights.

## Historical Governed Release Plan

This plan records the earlier release prerequisites. It is not an instruction to
rerun an already observed rollout or reapply schema changes. Any future change
still uses the applicable confirmation, signature, PNR and rollback controls.

1. Review and publish the scoped source changes. The production build workflow
   requires a commit on `origin/main`. The owner authorized a scoped CRM/executor
   PR; the unrelated broader branch is not the release source. Do not label the
   earlier workspace candidate as a reviewed-source build.
2. Ship the updated executor schema handler/catalog and packaged migration 005
   through its existing approved rollout path. Both repository catalogs advertise
   `migration005Sha256`; verify the deployed catalogs after executor rollout.
3. Use `RB-CRM-SQL-SCHEMA-ALIGN-001` with a fresh signed request, first dry-run then
   separately approved execution. Set `executionIntentObject.includeOauthEphemera`
   to `true`, retain `movesMoney: false`, and bind all three migration hashes below.
   Existing requests without the opt-in still apply only 002 and 004.
4. Verify the real CRM principal can SELECT, INSERT and DELETE only as required
   for OAuth ephemera. Do not infer or grant permissions from the observer account.
5. Resolve the mutable deployment-spec baseline through the approved rollout
   path; do not bypass the unexpected-current-image guard or change its allowlist
   silently. Revalidate both Ready pod digests and the Deployment UID.
6. Use `RB-CRM-PORTAL-ROLLOUT-001` with the reviewed-source image, exact rollback
   digest, source commit, automatic rollback and fresh signed parameters. Perform
   its dry-run first. Preserve all existing auth settings.
7. Verify health/SQL readiness, Microsoft redirect, invalid-state rejection and
   a real authorized user completing callback/finalize across replicas.

For any future invocation, confirmations remain separate from the earlier history-copy confirmation:

```text
CONFIRM RUNBOOK EXECUTION: RB-CRM-SQL-SCHEMA-ALIGN-001
CONFIRM RUNBOOK EXECUTION: RB-CRM-PORTAL-ROLLOUT-001
```

Migration hashes (exact file bytes; recalculate after any source edit):

| Parameter | SHA-256 |
| --- | --- |
| migration002Sha256 | 8b0550a409924baf6d78bad6b54da8dfcfd67f8eee1d4c130c3adaf1318a4041 |
| migration004Sha256 | 92c0cecdcb1b36c556692058ce72a7c79335b857452181021aeca4c63acd12d6 |
| migration005Sha256 | 7fc90e0cb5e5600f3694ccdee4f48056988856a6628e56608319bd1d35362d54 |

No credentials, approval envelopes, writer-freeze attestations or claim that this
session performed the production deployment are supplied by this document. Image
rollback must not delete OAuth records or drop a populated auth table.