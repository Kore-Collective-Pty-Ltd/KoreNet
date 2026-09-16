# KoreKYC

Standalone identity-evidence onboarding, delivered as an installable web app and
Android application. Version 0.2.0 is a **preview/candidate**, not a production
identity-verification service or compliance certification.

## Included

- Applicant details, versioned privacy consent and separate selfie consent.
- Passport or identity-card images, proof-of-address images and selfie capture.
- Browser camera and native Android camera; JPEG, PNG and WebP uploads up to 8 MiB.
- Saved drafts, submission, requested changes, resubmission and documentary review.
- Cursor-based status filtering, draft deletion, consent withdrawal for active cases,
  and independently reviewed legal holds. Holds prevent editing/deletion and expiry
  purging, but do not prevent withdrawal or extend access to expired evidence.
- Session expiry aborts pending requests and clears displayed personal data. Delayed
  responses from a previous login cannot populate a new session.
- Separate applicant/reviewer roles; a maker cannot review their own application.
- OIDC authorization code + PKCE. Tokens stay in memory; only transient PKCE state
  is stored in session storage. Android uses the system browser and a custom callback.
- AES-256-GCM encrypted case profiles and images in SQLite, with authenticated
  context binding, atomic mutations, idempotency, revisions and a durable audit outbox.
- One configured identity tenant per service instance. Reads and writes enforce
  tenant and owner boundaries; reviewers can read their tenant's cases.
- Explicit retention expiry removes case profiles and images. Audit events retain
  pseudonymous references; their retention must be governed separately.
- PWA offline shell. Case APIs and images are never service-worker cached. Unsent
  photos and retry keys are memory-only, not a durable offline queue.
- Android screenshot protection, disabled backup/data transfer, HTTPS-only service
  connection, and temporary camera-file cleanup after successful capture return.

## Deliberately Unavailable

Selfie capture is **not** liveness verification or face matching. The optional
[verification gateway](docs/verification-contract.md) is wired to submitted cases,
but no live gateway/vendor has been configured or validated. Without configuration,
`/api/cases/{id}/verify` returns 503. Human approval is recorded as
`documentary_review_only`, does not change biometric status, and never issues a KoreID.

No fingerprint enrollment, OCR, sanctions screening, automatic KYC certification,
KoreID issuance, production hosting, tenant registration or production signing is
included in this candidate. These are not silently simulated.

Native camera, custom-scheme sign-in and filesystem cleanup require physical-device
acceptance testing. The browser tests use an isolated local OIDC provider and fake
camera frames, not real identity evidence or production Entra credentials.

## Downloads

Run the build and package commands below. Generated files are in `release/`:

- `KoreKYC-0.2.0-preview.apk`: installable **debug-signed** Android preview.
- `KoreKYC-0.2.0-release-unsigned.apk`: release candidate requiring owner-controlled signing.
- `KoreKYC-0.2.0-web.zip`: built static PWA assets; requires the matching API.
- `KoreKYC-0.2.0-module.zip`: built PWA, API source, dependency lock and this guide.
- `KoreKYC-0.2.0-source.zip`: buildable source, tests, native project and lockfile.
- `checksums.json`: SHA-256 hashes and artifact sizes, not a signing attestation.

ZIPs carry entry-level inventories and CycloneDX lockfile SBOMs, and are independently
validated during packaging. The checksum manifest covers ZIPs; APK signing and
verification are performed by the Android build script.

Do not use the debug APK with real personal information. Use a trusted production
signing identity and complete security/provider acceptance before real onboarding.
The APK connection screen accepts the HTTPS **origin** of a hosted KoreKYC API;
it cannot host the backend itself. Only that non-secret origin is persisted locally.

## Local Development

Requires Node 22.14+; `node:sqlite` is experimental in Node 22.14. Pin and validate
the chosen Node runtime before deployment.

```powershell
Set-Location apps/korekyc
npm ci
node scripts/assets.mjs
npm test
npm run build
npm run server
```

Open `http://127.0.0.1:5187`. With no configuration, the app opens in setup-required
state and refuses personal-data submissions. This is not a mock authenticated mode.
For frontend hot reload, run `npm run dev` in a second terminal and open port 5186.

## Service Configuration

Supply settings using the deployment environment or Node's `--env-file` option.
`.env.example` contains names only, with no credentials. It is not loaded automatically.
Never place the encryption key, tokens or personal information in Vite variables.

| Setting | Requirement |
| --- | --- |
| `KYC_OIDC_ISSUER` | Exact HTTPS issuer expected in access tokens |
| `KYC_OIDC_JWKS_URI` | Trusted HTTPS signing-key endpoint |
| `KYC_API_AUDIENCE` | Dedicated KYC API audience |
| `KYC_TENANT_ID` | Permitted token `tid` |
| `KYC_API_SCOPE` | Delegated scope name; default `Kyc.Access` |
| `KYC_PUBLIC_CLIENT_ID` | Public OIDC client ID; never a client secret |
| `KYC_OIDC_SCOPE` | `openid` plus the provider's fully qualified delegated KYC scope |
| `KYC_WEB_REDIRECT_URI` | Exact registered web callback, ending `/auth/callback` |
| `KYC_ALLOWED_ORIGINS` | Comma-separated approved web origins plus `https://localhost` for Android |
| `KYC_DATA_KEY_FILE` | Read-only mounted file containing a base64-encoded 32-byte key |
| `KYC_DATA_DIRECTORY` | Private durable local directory; never the static web directory |
| `KYC_PRIVACY_NOTICE_FILE` | Approved UTF-8 privacy notice identifying controller, purpose and rights |
| `KYC_PRIVACY_NOTICE_VERSION` | Approved version; changed notices reject stale submissions |
| `KYC_RETENTION_DAYS` | Explicit policy, integer 1 through 3650; no silent default |
| `KYC_SERVICEBUS_NAMESPACE` | Fully qualified namespace; authenticated via `DefaultAzureCredential` |
| `KYC_VERIFICATION_ENDPOINT` | Optional exact HTTPS gateway endpoint, never a browser URL |
| `KYC_VERIFICATION_PROVIDER` | Approved gateway/provider identifier |
| `KYC_VERIFICATION_SCOPE` | Gateway `api://.../.default` or `https://.../.default` token scope |

Set all three verification settings or leave all unset. Partial configuration refuses
startup. Gateway credentials use `DefaultAzureCredential` and never reach the client.
Configuration alone is not provider acceptance or connectivity verification. The gateway
must implement the documented protocol, independently retrieve authorized evidence,
run an approved liveness workflow and return bound, hashed reports. This module does
not include the vendor SDK or a gateway evidence-download authorization grant.

Provision key material in Key Vault and mount it through the approved secret delivery
mechanism. Do not generate or reuse a key in source, publish it in a ZIP, or print it.
The service reads the supplied mount; no direct Key Vault retrieval tool is provided.
Changing the key requires an explicit data migration; replacing it blindly loses access
to existing records. Restrict directory ACLs and run as a dedicated non-root/service user.

Register `Kyc.Applicant` and `Kyc.Reviewer` as delegated human role assignments in the
chosen identity application. Register both the web callback and Android callback
`cloud.korenet.korekyc://callback`. Native/public token exchange must support PKCE and
the Android WebView origin. Registration and RBAC changes are not performed by this module.
Application-only tokens and tokens without the dedicated delegated scope are rejected.

Host the API and PWA on the same HTTPS origin where possible. Configure the TLS reverse
proxy and exact origin allowlist. A separately hosted PWA can set `VITE_KYC_API_URL` to
the HTTPS API origin at build time. API origin settings are not credentials.

The SQLite adapter is intended for one service instance on a durable local volume,
not multi-replica shared-network storage. Scaling requires a transactional shared-store
adapter. Backups, encrypted WAL handling, restore drills, per-tenant retention policies,
legal-hold authority, data-subject deletion policy and key rotation require operator acceptance before
production. Expiry deletes active data; it does not assert erasure from external backups.

## Audit and Readiness

Each case mutation and its audit event commit atomically. EventBus delivery retries
from the encrypted outbox using managed/workload identity. Topics are
`korenet-kyc-events`, `korenet-infrastructure-errors` and `korenet-vault-errors`.
Downstream Teams routing uses the platform's existing topic subscriptions; no Teams
channel or subscription is provisioned here, and end-to-end alert delivery is unverified.
An unavailable bus leaves audit events pending instead of discarding them.
Consumers must deduplicate by event `id` because send/ack is at least once.

`/health` reports only process liveness. `/readyz` reports configuration availability,
not a verified live identity/provider/bus probe, and explicitly marks dependency
connectivity unverified. The biometric provider remains not configured.

The UI uses `/api/cases/page` with encrypted, expiring, scope-bound cursors and status
filters. Each page contains at most 100 cases (the UI requests 25). The legacy
`/api/cases` endpoint remains capped at 100. Text search and bulk export are not included.

## Android Build

Requires JDK 21, Android SDK, accepted SDK licenses and a supported build-tools installation.
The build may download the required Android 35 platform through Gradle.

```powershell
./scripts/build-android.ps1
```

Override `-JavaHome` and `-AndroidHome` for other installations. This script generates
icons, builds the web bundle, synchronizes Capacitor, builds debug and unsigned release
APKs, and verifies the debug APK's signature with `apksigner`. It does not sign a
production release, publish an app or change infrastructure.

## Verification and Packaging

```powershell
npm test
npx playwright install chromium
npm run test:e2e
npm run package
```

Browser tests build the production UI, start an ephemeral loopback-only fixture with
fresh test signing keys and an in-memory database, and exercise applicant/reviewer
sign-in, consent, image upload, camera capture, submission, review, audit display and
offline cache exclusion at desktop and mobile sizes. Fixtures are excluded from the
deployable module ZIP. No production authentication bypass is compiled into the app.

API/storage tests cover signed token rejection, tenant isolation, maker-checker rules,
consent validation, encrypted-at-rest records, tamper detection, durable reopening,
retention, idempotency and optimistic concurrency.

See [release acceptance checklist](docs/release-checklist.md) for remaining gates.

## Integration References

- OIDC/PKCE: https://authts.github.io/oidc-client-ts/
- Native camera: https://capacitorjs.com/docs/apis/camera
- Native application lifecycle: https://capacitorjs.com/docs/apis/app
- Azure identity: https://learn.microsoft.com/javascript/api/overview/azure/identity-readme
- Service Bus: https://learn.microsoft.com/javascript/api/overview/azure/service-bus-readme