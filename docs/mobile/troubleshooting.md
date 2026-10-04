# KoreNet Mobile — Troubleshooting

## "The instruction was sent but its final status could not be confirmed"

This is the `Indeterminate` state — the mutation reached (or may have reached)
the backend but the outcome is unknown. **Do not resubmit.** Refresh the
payment status or check the ledger by the correlation reference shown in the
error. The idempotency key means resubmitting the *same* draft is safe if the
user explicitly chooses to retry — but status check comes first.

## Signed requests failing / "device is not enrolled"

`RequireLickSignature` envs refuse to send signed endpoints without a
provisioned key. Re-run device enrolment (`SecureLickKeyProvider.ProvisionAsync`
is the storage entry point; the enrolment endpoint is a backend dependency —
see readiness report).

## Every module shows "Unknown" on the health screen

The module registry holds candidate hostnames; Unknown means probes couldn't
reach them — check device connectivity and whether the estate's hostnames are
actually published for the environment the build targets.

## Build error XA5207 (android.jar for API 36)

Android SDK platform 36 missing from the configured SDK dir. Point
`-p:AndroidSdkDirectory` at an SDK with platform 36 (e.g.
`%LOCALAPPDATA%\Android\Sdk`).

## Token refresh loops / instant logouts

Refresh is single-flight; repeated 401→refresh→401 means the refresh token is
dead — re-login. Check device clock skew if JWTs validate oddly.
