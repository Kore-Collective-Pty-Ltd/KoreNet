# SHI Diagnostic Authentication

This MCP server reads the Self-Healing Infrastructure (SHI) API. A successful
liveness response is not proof that authenticated diagnostic calls work.

## Configuration

- `SHI_API_BASE_URL`: approved upstream SHI address.
- `SHI_API_BEARER`: issuer-provided RS256 bearer, supplied through an approved
  secret projection. Never put its value in source, documentation or chat.
- `SHI_API_SCOPE`: alternative token scope, only when the upstream explicitly
  trusts that workload identity issuer and audience. Do not infer this value
  from the service name. An explicit bearer takes precedence over the scope.

The checked-in upstream deployment expects issuer `https://auth.korenet.cloud`
and audience `korenet-fleet`; the upstream verifier checks RS256 signatures and
requires `exp`, `iat`, `iss` and `aud`. These source settings are not evidence
of live configuration. An arbitrary Entra token is not an equivalent credential.

## Readiness

`/health` and `/healthz` are liveness checks. `/readyz` returns 503 if the base
URL or both authentication configuration options are blank. A 200 response
checks configuration presence only: it does not verify token validity,
expiration, issuer trust, upstream reachability or report completeness.

## Operational Remediation

1. Confirm the deployed upstream issuer, audience and verification-key reference
   using authorized metadata inspection, without retrieving secret values.
2. Have the authorized credential owner establish or renew an appropriately
   scoped credential through the existing approved provisioning process.
3. Bind its approved secret reference to `SHI_API_BEARER`, or use a verified
   trusted scope. Preserve unrelated configuration. Do not disable SHI auth,
   mint a replacement shared-secret token, or expand upstream issuer trust as
   an incidental repair.
4. Apply any deployment change through the approved rollout process. Installing
   this readiness fix alone does not provision credentials or restore access.
5. Verify readiness and a non-persisting `shi_getReport` request. Record the
   correlation ID, response timestamp and actual monitored coverage. Route
   authentication failures to operations; never report missing evidence as healthy.

## Local Validation

Run `npm ci --ignore-scripts`, `npm test`, `npm run build`, and `npm run lint`
from this package. Authentication tests use synthetic credentials and perform
no cloud operations. Validate the HTTP readiness behavior with both auth
options unset before proposing a release.