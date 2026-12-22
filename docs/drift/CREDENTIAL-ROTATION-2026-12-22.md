# Credential Rotation — 2026-12-22 (session-transcript exposure remediation)

Owner instruction: **remediate** — rotation of credentials exposed in the
K-ALEF campaign session transcript.

## Exposures

1. **Universal LICK HMAC key** (`KORE-LICK-HMAC-KEY` / `UNIVERSAL-LICK-HMAC-KEY`,
   Key Vault `koreconfigsa`). A 60-of-64-character prefix was printed to the
   session transcript while fetching it for verification. With offline-verifiable
   signature pairs present in the same transcript, the key is treated as
   compromised. Old key fingerprint (sha256[:12]): `f7970e94d7dd`.
2. **Fleet governance probe key** (`Fleet:GovernanceProbeKey`). Printed in full
   in the transcript during probe debugging.

## Rotation actions

### Universal LICK key
- New 64-char key generated (CSPRNG; deliberately non-base64 charset so all
  consumers take the UTF-8-bytes path consistently).
- Rotated in Key Vault `koreconfigsa`: `KORE-LICK-HMAC-KEY` and
  `UNIVERSAL-LICK-HMAC-KEY` (new version `023ae2ed…`, created 2026-12-22T18:31:40Z).
- Patched across **44 namespaces** in-cluster (all `korenet-secrets` copies
  cluster-wide) — 0 failures.
- New key fingerprint: `5fb0a837e3e1` (never the value, in any artifact).

### Dual-key verification window
- `Common.Fabric/Security/LickSigner.cs` patched: `Verify` accepts
  `LICK:HmacKeyPrevious` as fallback when primary verification fails. Signing
  always uses the primary. Window closes by removing the env var — no rebuild
  required (commit `e5b3043eb0f`).
- Previous key value recovered cleanly from Key Vault version history
  (version `d4680ce4…`, 2026-11-27) — fingerprint matches the exposed-key
  inventory exactly — and stored as `UNIVERSAL_LICK_HMAC_KEY_PREVIOUS` /
  `KORE_LICK_HMAC_KEY_PREVIOUS` in `default/korenet-secrets`.
- API image `korenet-api:20261222-lick-dualkey` built with the patch and
  rolled out digest-pinned to `default/korenet-api` and
  `default/korenet-korenet-api` with `LICK__HmacKeyPrevious` wired via
  secretKeyRef.

### Governance probe key
- New 48-char probe key generated (CSPRNG).
- Rotated in the carrier secret; all plain-env carriers migrated to
  `secretKeyRef` so future rotations are secret-only:
  `default/korenet-api`, `default/korenet-korenet-api`,
  `korenet/korenet-akskoreneet-korenet-api`, `korenet/korenet-api`,
  `korenet/korenet-api-abnamro`, `korenet/korenet-workers`,
  `default/korenet-spot-commodity-exchange` (env → secretKeyRef);
  `korenet/korenet-infrastructure-fastapi` (already secretKeyRef — restarted).
- End-to-end verification with rotated credentials: governance dry-run
  HTTP 200, `success=true`; signed fleet heartbeat read HTTP 200;
  56/56 agents self-reporting throughout.

## Findings during rotation (not rotation-caused)

- HTTP-path heartbeat posts signed by signer `bryan-maiden` fail per-agent
  signature validation — **pre-existing** (`http=0/N` in emitter stats before
  rotation); the bus path is the operative channel and was green throughout.
  Tracked as follow-up.
- `omegaprime` heartbeats arrive on the bus for an agentId not in the registry
  (`unknown agentId=omegaprime`) — registry coverage follow-up.

## Follow-ups

- Close the dual-key window (remove `LICK__HmacKeyPrevious`) after a
  burn-in period once all consumers demonstrably validate on the new key.
- Purge or disable the old Key Vault secret versions when the window closes.
- Investigate the HTTP-path per-agent signature mismatch (pre-existing).
