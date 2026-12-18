# KoreNet Mobile — Security

## Implemented

- Tokens + device keys in `SecureStorage` only (Keystore/Keychain).
- `usesCleartextTraffic=false`, `allowBackup=false` (tokens can't leave via
  adb backup).
- Manifest trimmed: INTERNET + NETWORK_STATE + optional CAMERA for QR.
  Location and external-storage permissions removed.
- No `Environment.GetEnvironmentVariable` config paths (dead + dangerous).
- No Key Vault client on device.
- LICK signing fails closed where required — no signing with empty keys.
- Mutations always carry idempotency keys; client lifecycle fields stripped.
- Local PDFs watermarked non-authoritative; no fabricated evidence content.
- Error telemetry carries correlation ids, never credentials/accounts/PII.
- Unused Azure.Identity / KeyVault packages removed from the project.

## MASVS-aligned gaps (open items, release-gating where marked)

| Item | State |
|---|---|
| Certificate pinning | Not enabled — needs pin rotation runbook first (gating) |
| Biometric/passkey | Not implemented (gating for transaction signing) |
| Root/jailbreak signal | Not implemented — required only as telemetry |
| Screen-shot protection | Not implemented — add `FLAG_SECURE` on vault/receipt screens |
| Remote config signing | Remote flag overrides accepted unsigned — must be signed or removed before production |
| Device enrolment flow | Key provisioning endpoint outstanding (gating) |
| Deep-link validation | No deep links currently registered — validate server-side when added |
| Telemetry/crash reporting | Not wired — must be PII-scrubbed when added |

## Logging rules

- Never log tokens, account numbers, addresses, amounts tied to a person.
- Correlation ids are the trace key — log those, not payloads.
