# KoreNet Mobile — Release

## Build

```powershell
dotnet build KoreNetMobileApp -f net10.0-android -c Release `
  -p:AppEnvironment=Production -p:AndroidSdkDirectory=<sdk>
```

APK/AAB signing is performed by CI with keys injected from the signing store —
no keystore or passwords in source. `ApplicationId` per variant:
`cloud.korenet.mobile` | `.superadmin` | `.inspector`.

Signing identity: the shared KoreNet release key (`CN=KoreNet Chat`, alias
`korenet-chat`, PKCS12) — the same key that signs the `chat.korenet.cloud`
native app (`cloud.korenet.chat`). Assets live at
`koreconfigsa` (storage) `benjii` container blobs
`KORENET-CHAT-ANDROID-KEYSTORE-B64` / `KORENET-CHAT-ANDROID-KEYSTORE-PROPERTIES`,
mirrored into `koreconfigsa` Key Vault under the same secret names. The
properties secret is the complete set (`storeFile`, `storePassword`,
`keyAlias`, `keyPassword`); feed them to `dotnet publish` as the
`AndroidSigningKeyStore` / `AndroidSigningStorePass` / `AndroidSigningKeyAlias`
/ `AndroidSigningKeyPass` MSBuild properties plus `AndroidKeyStore=true`.

Owner/CI release build (reads both secrets under the caller's own `az login`,
passes passwords via `env:` indirection, verifies with `apksigner`, deletes the
temporary keystore):

```powershell
pwsh -File Scripts/mobile/Build-SignedKoreNetMobileApk.ps1   # -AppVariant SuperAdmin|InspectorGadget
```

### Private ARM64 APK from GitHub Actions

On `main`, run **Build KoreNet Mobile App** with `release_sign` enabled.
The build tests the mobile contracts, publishes the standard production package
and rehearses signing with a disposable key. The rehearsal APK is deleted.
The separate `production` job uses Azure federation and the documented Key Vault
alias. It verifies the APK signature, signer digest, package, ABI and alignment.
Download the **KoreNetMobile-Production-ARM64** artifact and check
`sha256sum -c SHA256SUMS`. The commit and signing certificate digest are in
`signing.json`. The one-day signing input is intermediate build output only.
Re-run all jobs on a retry so the input matches the current attempt.
The signing job does not publish to a store, distribute through Teams or grant
application permissions.

## Sign-in

Two paths, both ending in the standard KoreNet session JWT:

- **KoreID** — email/password against `{IdentityBaseUrl}/auth/login`.
- **Microsoft 365** — Entra authorization code + PKCE in the system browser
  (public client `e7fa1d72-1ab8-4cee-91ba-1e8bbbe16cda`, tenant `korenet.cloud`,
  redirect `msauth.cloud.korenet.mobile://auth`). The ID token is exchanged at
  `POST /api/ssoauth/validate-token`, which validates signature, issuer, audience
  (`AzureAd:SsoAllowedAudiences`) and tenant before minting a session. Silent
  renewal uses the Entra refresh token.

Prerequisite: `msauth.cloud.korenet.mobile://auth` must be registered as a
public-client (mobile) redirect URI on that app registration.

## Version

`ApplicationDisplayVersion`/`ApplicationVersion` in the csproj (currently
`999.999.999`/`999999999` — maximum internal version, build train codename in
`Configuration/BuildIdentity.cs`). Promote deliberately; do not auto-bump.

## Release gates — ALL must pass before store submission

- [ ] Real authentication verified against production-like backend
- [ ] Idempotent payment submission verified (double-tap/retry collapse)
- [ ] No client-settable lifecycle/status fields accepted by backend
- [ ] Device enrolment + LICK key provisioning live
- [ ] Certificate pinning decision made and implemented
- [ ] Biometric step-up on material approvals
- [ ] No secrets in source, config or git history (audit git log)
- [ ] Remote feature-config signed or removed
- [ ] Crash-free rate on internal track meets bar
- [ ] Provenance labels reviewed on every balance/status screen
- [ ] Store listing, privacy declarations, support links prepared
- [ ] Owner release approval (per `store-submission-status.json`)

## Channels

Google Play internal → closed → production staged. Apple: TestFlight once iOS
target is enabled (macOS signing host required). Public release requires
explicit owner approval — the stored `store-submission-status.json` records
that approval is pending.
