# KoreNet Mobile — Production Runbook

Owner: Bryan Maiden / Kore Collective · App IDs: `cloud.korenet.mobile` (+`.superadmin`, `.inspector`)

## Release

1. Tag + build Release `-p:AppEnvironment=Production` (CI injects signing keys).
2. Upload to Play internal track; promote closed → staged production.
3. Monitor crash-free rate and API error mix by `X-Correlation-ID` prefix `KR-MOB-`.
4. Rollback: halt staged rollout in Play Console; previous build remains
   installable — no data migration exists client-side to roll back.

## Certificate expiry (planned pinning)

Pinning is not yet enabled. When it is: rotate leaf before expiry; ship app
update with new pin set ≥ 1 release cycle before the old pin dies; keep a
break-glass build with pinning disabled in internal track.

## Identity outage (auth/refresh 5xx)

Symptoms: forced logouts, login failures. Mobile behaviour is correct by
design — cached screens continue read-only where data was loaded; mutations
are not queued invisibly. Communicate status via the support channel; do NOT
ship an "offline mode" bypass.

## API outage / degradation

Reads degrade to empty/error states with correlation references; mutations
show `Indeterminate` where outcome is unknown. Ops: check gateway first, then
the failing module via the app's module-health screen (real probes).

## Payment-status outage

Payment statuses are pulled, not pushed; when the status endpoint is down the
app shows "status unavailable" — never infer. Once the service is back,
status self-heals on next refresh. No client-side reconciliation is permitted.

## Settlement outage

Settlement state renders only from `settlement/instructions` responses. An
outage shows Unknown, never assumed-settled. Escalate via settlement runbook;
mobile requires no action.

## Notification outage

Push is not yet implemented — nothing to degrade. When implemented: in-app
inbox is the fallback channel; notifications must not carry amounts on lock
screens unless the user opted in.

## Compromised device

1. Revoke the device enrolment server-side (kills its LICK key → all signed
   calls fail closed).
2. Revoke refresh tokens server-side for the affected KoreID.
3. `SecureLickKeyProvider.Revoke()` + `SecureStorage` wipe happens on next
   logout; physical wipe is MDM scope (not yet deployed — gap).

## Compromised credential / signing key

Rotate the LICK key server-side; unprovisioned devices fail closed and must
re-enrol. If a user password is compromised: force password reset + token
revocation server-side; mobile has no offline credential to rotate.

## App-store emergency release

Hotfix path: patch → `Release` build → internal track verification → staged
rollout at elevated percentage only after owner approval (per
`store-submission-status.json`, store submission requires Bryan Maiden
approval — this gate is recorded, not a suggestion).
