# KoreNet Mobile — Authentication & Session Security

## Current implementation

- Email/password login → `POST {base}/auth/login`; access + refresh tokens in
  `SecureStorage` (Android Keystore / iOS Keychain) — never `Preferences`,
  never plain files.
- Session check parses the JWT locally for expiry (`IsAuthenticatedAsync`).
- Refresh: `POST {base}/auth/refresh`, single-flight (`SemaphoreSlim`) so
  concurrent 401s share one renewal; `KoreNetApiClient` retries once after a
  successful refresh.
- Logout: best-effort server revocation then local wipe. Local sign-out always
  succeeds even if the server is unreachable.

## Deliberately removed

- Azure `SecretClient`/`DefaultAzureCredential`: a mobile device has no
  workload identity — it was dead code implying runtime secret fetch. Device
  secrets are provisioned at enrolment into secure storage instead.

## Device enrolment & LICK key

`SecureLickKeyProvider` reads the per-device HMAC key from SecureStorage
(`korenet.lick.hmac`). Provisioned by `SecureLickKeyProvider.ProvisionAsync`
during enrolment — that enrolment flow (device registration endpoint +
key issuance) is backend work still outstanding and tracked in the readiness
report. Where `RequireLickSignature` is on (all non-local envs) a signed
endpoint fails closed when the key is absent.

## Outstanding (not implemented)

- Biometric unlock / passkey (WebAuthn) sign-in and step-up auth.
- Device registration, session listing, remote logout/revocation UI.
- Biometric-gated transaction signing.
- Certificate pinning (design in `security.md`; requires backend pin rotation
  plan before shipping — pinning without a rotation runbook locks users out).
- Root/jailbreak detection as risk telemetry.
