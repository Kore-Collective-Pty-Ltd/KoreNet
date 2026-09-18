# KoreNation Sentinel Branding Restore Evidence

Scope: local SentinelWebApp crest, seal and logo application. This is not an
executor evidence export, production restoration receipt, identity document,
cryptographic attestation, or security certification. No production changes.

## Assets

The applied assets are unchanged copies of assets/branding/korenation_crest.png,
assets/branding/korelation_logo.png and assets/branding/korenation_seal.png.
The requested omega_full filename was not located. No asset has been renamed or
represented as omega_full. The supplied full-brand image is not substituted.

## Validation

- Local .NET build succeeded with zero warnings and errors.
- Served PNG responses were HTTP 200 and SHA-256 matched canonical source files.
- Browser image-load and horizontal-bound checks passed ten times at each of
  1440x900 and 390x844 on the home route. These are repeated assertions, not
  independent end-to-end integration runs or page reloads.
- Desktop and mobile screenshots are included. The mobile screenshot exposes
  broader page overflow/layout limitations; full-page responsiveness is not
  certified by the image checks. Existing status indicators are not live evidence.
- HTTPS requests were blocked during browser validation. The existing external
  APK lookup therefore reported a failure; external integration is unverified.
- Initial linked-file packaging did not decode in-browser; final assets are
  physical PNG files in wwwroot/branding. Fresh image loads passed.

## Contents And Integrity

manifest.json records generation time, exact before/after file hashes and asset
provenance. before/ captures the local pre-task state, including prior branding
work, not necessarily Git HEAD. after/ captures the candidate. The project file
is included for evidence even though temporary link changes were removed.
No sensitive production evidence, credentials or bundles are included.

## Local Restore Procedure (Not Executed Against Workspace)

1. Stop only the local Sentinel preview before restoring and rebuilding.
2. Verify pack files against manifest.json. Preserve any later work separately.
3. Compare each current target against its after/ SHA-256. If any differs, stop
   and reconcile the concurrent edit; never overwrite it automatically.
4. Restore only the files listed under before/ to their corresponding paths.
5. Remove only the three new wwwroot/branding PNG files listed in the manifest,
   and only if their current hashes still match after/. Keep canonical assets.
6. Rebuild SentinelWebApp and restart its local preview. Inspect the restored
   header. Do not use git reset, broad checkout, or a whole-directory restore.

The pack generator rehearses baseline copying into an isolated directory and
compares hashes. This checks recoverability of packaged bytes only; it does not
prove a production restore or application recovery. Live rollout and executor
storage migration remain separate, gated operations.