# KoreKYC 0.3.0 Release Acceptance

This is a tested engineering candidate, not a production-readiness attestation.
The five workstreams are below. Tests use fictional inputs and isolated identities.

## Internal Deployment Handoff

The source package includes `config/internal-deployment-handoff.json`. It proposes
`https://onboarding.korenet.cloud` for internal acceptance through the KoreVaults launcher.
It is a planning record, not an environment file, Kubernetes manifest, approved
runbook parameter set or execution instruction. The runtime does not load it.

The recommended origin is explicitly unapproved (`originApproved: false`) and
unprovisioned for KoreKYC. Its launcher, callback and CORS values are examples
for review only; do not apply them as live settings. The earlier proposal was
discarded because read-only inspection of `akskoreneet`
on 2026-09-18 found `kyc.korenet.cloud/` assigned to the existing
`default/omega30-kyc-intelligence` ingress and service. Do not create a competing
ingress at that host or replace its backend.
The existing ingress declares client-certificate authentication; discovery is not
permission to remove or weaken it. The source evidence is recorded in the
repository's `services/vault-dashboard/KYC.md`. No live route was changed.

All missing identity, storage, privacy, retention, image, target and rollback inputs
remain null. Prior onboarding-host probes observed DNS resolution and valid TLS,
but HTTP HEAD returned 405 and did not establish application identity. A wildcard
ingress exists. DNS ownership, route ownership and internal-access restrictions
remain unresolved; all destination acceptance flags stay false until reviewed.
A proposed hostname and CORS allowlist do not restrict access by
themselves. Real customer data, provider processing and optional event fan-out remain
out of scope for this proposal. No identity or permission changes are authorized.

Resolve the listed inputs and review the acceptance requirements before preparing
an executable deployment through the existing approved path. Never populate missing
values from assumptions or treat these proposal tests as runtime readiness evidence.

### Single-writer Rollout Proposal

The handoff's `runtimeConstraints` is a source-only design contract, not a manifest
or runtime lock. Its enforcement state is NOT_DEPLOYED. It proposes one replica,
no autoscaling, Recreate updates and stopping the previous writer before starting
its replacement. It binds UID/GID 65532:65532, a read-only root, writable /data and
port 5187 to the tested image. Startup/liveness use /health/live, traffic readiness
uses /health/traffic, and /readyz remains operator acceptance evidence.

Do not claim that one replica or Recreate proves single-writer exclusion: manual
pod replacement, stale nodes, other workloads and shared mounts must be addressed
by the approved storage/operating design. Verify the selected driver's SQLite WAL
and locking compatibility, volume permissions and exclusive-writer behavior.
Storage acceptance flags remain false. No storage class, PVC or access mode is
selected by this proposal. Update downtime must be explicitly accepted.

Before rollout, record the previous immutable image, database/schema compatibility,
key-mount continuity and reviewed backup/restore procedure. Image rollback is not
database rollback. Stop competing writers and preserve data; do not automatically
restore an older database over newer accepted records. The tests validate the
proposal's shape and reject unsafe edits, not live Kubernetes enforcement.

| Workstream | Implemented candidate | Remaining acceptance |
| --- | --- | --- |
| Backend | Encrypted persistence, atomic audit, owner/tenant checks, revision/idempotency protection, paginated status queries, holds, withdrawal, draft deletion | Production identity roles, approved privacy/retention policy, key custody/rotation, backups and restore drills, shared-store scaling |
| Biometrics | Bound gateway sessions, encrypted poll-only restart recovery, timeout/size/redirect checks, server-only managed identity credentials, trusted result persistence, explicit unavailable state | Approved vendor/gateway, data-residency agreement, separate evidence retrieval authorization, active liveness SDK, vendor report verification, cross-instance recovery acceptance |
| Web | Applicant/reviewer flow, camera preview, accessible camera dialog, status filters, legal holds, delete/withdraw confirmation, session clearing, offline public shell | Real identity-provider acceptance, wider accessibility review, supported-browser acceptance; no durable offline personal-data queue |
| Android | PKCE callback validation, capture cleanup plugin, secure window, backup exclusion, HTTPS origin settings, preview/release builds | Physical-device camera/cancel/process-death tests, OEM camera behavior, native SSO acceptance, owner-controlled release signing and distribution |
| Packaging | Source/runtime/web ZIP separation, entry hashes, secret/fixture exclusions, independent ZIP validation, lockfile SBOM | Signed provenance, deployment/rollback approval, production hosting, live audit/EventBus/Teams delivery verification |

## Local Required Checks

### Probe Mapping

- `/health/live`: process liveness; suitable for startup/liveness checks only.
- `/health/traffic`: traffic readiness; requires configured authentication with a
  verifier, a working store and audit delivery observed within 120 seconds. It
  does not require a recent user login, avoiding first-login and idle-period
  routing deadlocks. It does not prove identity-provider connectivity or grant
  access to protected APIs, which retain delegated-token and role checks.
- `/readyz` and `/health/ready`: stricter acceptance evidence, additionally
  requiring recent observed authentication. Do not use these as Kubernetes
  traffic-readiness probes: traffic is needed to produce that observation.

These paths are implemented in the candidate only. No live probe configuration
has changed. Use direct workload probing for operator acceptance when traffic
readiness is closed; never expose a bypass or weaken authentication to pass it.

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

The verified local runtime is distroless Debian 13, with Node v22.23.2 built
against shared zlib 1.3.2 plus upstream patch
df84af25dc1942490e1d1c899a07619152a46148. Only Linux/amd64 has been exercised.
The final image index is
sha256:84188ba4dd098c91eda76f457a5a0a50d0b8321f44862527ce0f6937d397b293.
Its 2026-09-18 container receipt verifies the patched library, native regression,
compression round trips, malformed-input rejection and storage/recovery checks.
Earlier receipts do not attest this change. Its final layer retains
Node's bundled license notices in /usr/share/korekyc/node-LICENSE.
All three source downloads are SHA-256 pinned. The native build checks that the
unpatched stalled-write regression fails, the patched regression passes and the
upstream zlib tests pass before compiling Node. The runtime verifier then checks
the installed library and executable hashes, shared-library mapping and security
regression against /usr/share/korekyc/zlib-provenance.json.
Debian package metadata is retained unchanged: raw scanners may still identify
the base zlib package. Preserve those findings and explain the actual binary
replacement using provenance, rather than suppressing or falsifying metadata.
The refreshed-database scan reports 0 critical, 0 high, 13 medium and 7 low
occurrences, including the retained-package zlib alerts. It is not a clean scan.
The independent image hash-chain check binds that scan to the verified image;
raw reports and database metadata remain in release/scan-hardened.
Sharp's separate bundled zlib-ng is not replaced by this build and remains an
unresolved assessment item. These checks do not establish complete native-library
vulnerability clearance or a reproducible compiler toolchain.
Perl, shells and package managers are not runtime dependencies and are not
shipped. The smoke check asserts their absence and checks native image decoding,
synthetic encrypted SQLite close/reopen, CA bundle parsing and identity-library
import. These are local compatibility checks, not live authentication or TLS proof.
The receipt also records Node's shared zlib, bundled OpenSSL and sharp's native-library
versions. Package-scanner results alone do not cover every embedded library;
these recorded versions are inventory evidence, not a vulnerability clearance.
The runtime uses UID/GID 65532:65532; provision writable persistent data volumes for
that identity. Debug through logs or a separate approved diagnostic environment,
not an interactive shell inside this image. Rebuild images for updates.

The container verifier creates uniquely named local Docker volumes and runs
separate containers to write synthetic encrypted evidence/audit, recover,
reject a wrong key, and recover again with the correct key. It then uses the
Node SQLite backup API while the source database is open, hashes the backup,
and restores only that file into a fresh volume. Integrity checks, wrong-key
rejection and correct-key recovery run on the restored database. The final
recovery container has no source volume mounted. It verifies runtime UID 65532
ownership and removes both test volumes before issuing a passing receipt.
Ephemeral test keys are supplied over stdin, never command arguments or files.
The final phase also terminates a bounded child writer with SIGKILL, bypassing
SQLite close and application cleanup. It observes remaining WAL frames, recovers
a committed encrypted record, confirms an unfinished transaction is absent, and
checks database integrity. This tests process termination, not host power loss,
disk failure, Docker daemon failure or a killed container's restart orchestration.
Production volume drivers, network-filesystem locking, offsite retention,
production restore procedures, key rotation and concurrent writers remain untested.
No real customer data is used. It is validation tooling,
not an application backup endpoint or scheduled production backup service.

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