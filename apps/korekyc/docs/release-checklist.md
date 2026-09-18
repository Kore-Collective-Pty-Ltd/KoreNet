# KoreKYC 0.3.0 Release Acceptance

This is a tested engineering candidate, not a production-readiness attestation.
The five workstreams are below. Tests use fictional inputs and isolated identities.

## Internal Deployment Handoff

The source package includes `config/internal-deployment-handoff.json`. It proposes
`https://kyc.korenet.cloud` for internal acceptance through the KoreVaults launcher.
It is a planning record, not an environment file, Kubernetes manifest, approved
runbook parameter set or execution instruction. The runtime does not load it.

All missing identity, storage, privacy, retention, image, target and rollback inputs
remain null. DNS, TLS, ingress ownership and internal-access restrictions have not
been verified. A proposed hostname and CORS allowlist do not restrict access by
themselves. Real customer data, provider processing and optional event fan-out remain
out of scope for this proposal. No identity or permission changes are authorized.

Resolve the listed inputs and review the acceptance requirements before preparing
an executable deployment through the existing approved path. Never populate missing
values from assumptions or treat these proposal tests as runtime readiness evidence.

| Workstream | Implemented candidate | Remaining acceptance |
| --- | --- | --- |
| Backend | Encrypted persistence, atomic audit, owner/tenant checks, revision/idempotency protection, paginated status queries, holds, withdrawal, draft deletion | Production identity roles, approved privacy/retention policy, key custody/rotation, backups and restore drills, shared-store scaling |
| Biometrics | Bound gateway sessions, encrypted poll-only restart recovery, timeout/size/redirect checks, server-only managed identity credentials, trusted result persistence, explicit unavailable state | Approved vendor/gateway, data-residency agreement, separate evidence retrieval authorization, active liveness SDK, vendor report verification, cross-instance recovery acceptance |
| Web | Applicant/reviewer flow, camera preview, accessible camera dialog, status filters, legal holds, delete/withdraw confirmation, session clearing, offline public shell | Real identity-provider acceptance, wider accessibility review, supported-browser acceptance; no durable offline personal-data queue |
| Android | PKCE callback validation, capture cleanup plugin, secure window, backup exclusion, HTTPS origin settings, preview/release builds | Physical-device camera/cancel/process-death tests, OEM camera behavior, native SSO acceptance, owner-controlled release signing and distribution |
| Packaging | Source/runtime/web ZIP separation, entry hashes, secret/fixture exclusions, independent ZIP validation, lockfile SBOM | Signed provenance, deployment/rollback approval, production hosting, live audit/EventBus/Teams delivery verification |

## Local Required Checks

1. `npm test`: domain, persistence, API, provider and package contracts.
2. `npm run test:e2e`: production UI with test OIDC, desktop and mobile scenarios.
3. `./scripts/build-android.ps1`: run Android JVM tests, then compile debug and unsigned release APKs and verify the debug signature. Failed tests prevent copying APKs into the release directory.
4. `npm run package`: source/runtime/web ZIPs with entry inventories and SBOMs.
5. `node scripts/verify-package.mjs release/KoreKYC-0.3.0-module.zip`: independently validate runtime ZIP.
6. `npm run validate:omega`: exactly ten source-bound, isolated backend validation passes with a receipt. No production submission or deployment occurs.
7. `docker build -t korenet-local/korekyc:0.3.0-internal .` followed by
  `node scripts/verify-container.mjs`: build and smoke-test the local container with
  networking disabled, non-root execution and a read-only root filesystem. Receipt:
  `release/container-verification.json`. A local image ID is not a published registry
  digest. The base-image digest is pinned in all stages. Vulnerability review, registry publication,
  configured-storage testing and signed provenance remain separate release requirements.

Do not enter real personal data into the debug APK or isolated test provider.
Do not label provider configuration as verified connectivity. Documentary approval
is not biometric approval, KYC certification, account activation or KoreID issuance.

## Verification Recovery Checks

- Completed success/failure records remain unchanged on repeat polls after adapter
  restart. The original check time is preserved; the read is audited, not re-verified.
- Other applicants, stale revisions and changed evidence/profile bindings cannot
  retrieve a completed result through polling.
- Withdrawal while the gateway response is in flight wins: the response is refused
  and cannot write a verified result over the withdrawn case.
- Incomplete sessions recover from encrypted server checkpoints by polling only.
  Missing/expired checkpoints and gateway-side uncertainty still require reconciliation.
  No gateway/vendor connectivity or multi-instance recovery is claimed by these tests.

## Native Acceptance

- Capture-file JVM tests cover missing first-use directories, preserving pre-existing
  photos and unrelated files, cancellation with no new files, canonical-path escape
  rejection, inspection failure and cleanup retry. These tests use temporary files,
  not camera hardware or real identity evidence.

- Confirm the callback's scheme, host, path, single state and PKCE verifier; reject
  unsolicited, expired or duplicated callbacks. Confirm re-entry after browser cancel.
- Cancel camera before/after capture, revoke permissions, background the app, rotate,
  and terminate the process. Check temporary files and screenshot/backup restrictions.
- The cleanup plugin only removes matching files created within its active capture
  interval. Process termination can leave orphan files; verify platform cleanup and
  define a reviewed startup purge policy before production collection.
- Confirm the system camera does not independently retain images. Application backup
  and screenshot flags do not control another camera application's behavior.

No production signing key, vendor credentials, real biometric sample, hosting target
or device attestation is generated by this repository's local build steps.