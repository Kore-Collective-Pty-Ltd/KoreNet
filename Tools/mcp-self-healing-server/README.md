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

## Candidate Binding Design (Unregistered)

`src/shiBindingPlan.ts` implements an offline proposal validator for the proposed
identifier `RB-SHI-CREDENTIAL-BIND-001`. This identifier is NOT an approved or
registered runbook. The planner is not imported by the MCP server, grants no
tools, makes no network/filesystem calls, and cannot bind, issue or sign anything.
Its structured return value is an in-memory evidence record, not a published
EventBus receipt. No live handler, RBAC or deployment manifest is installed.

Scope is fixed to context `akskoreneet`, namespace `default`, deployment
`mcp-self-healing`, container `mcp`, service account `omega10-shi`. These names
come from the checked-in SHI deployment and must be checked against live
identities before any future execution. A context name alone is not cluster
attestation; a reviewed executor must additionally bind the actual cluster UID.

Inputs contain only reference metadata: expected deployment UID/resourceVersion
and spec hash; a versioned `koreconfigsa` secret URI; existing projected Kubernetes
secret name/key; renewal-owner ID; and credential-verification/projection evidence
hashes. Unknown fields, execution flags and bearer-value fields are rejected.
The caller must never place sensitive values inside metadata strings.

The candidate checks RS256, exact issuer/audience, matching secret-version and
projection references, evidence age no greater than five minutes, and at least
15 minutes of remaining token validity. These are proposed planning thresholds,
not new production policy. The remaining validity must also cover the eventual
reviewed execution timeout and rollback budget before any handler accepts work.

The planner does not read or cryptographically verify attestations, tokens,
public keys or Kubernetes objects. Input assertions can be fabricated; even
successful consistency checks always return `REVIEW_REQUIRED`, `registered:false`,
`executable:false`, and `credentialCryptographicallyVerifiedByPlanner:false`.
The review-packet hash covers the schema-normalized JSON request and observation;
it is NOT the executor's approval-parameters hash and must not be used as one.

### Metadata Precision And Secret Keys

All proposal, observation, review and reviewer timestamps must use UTC `Z`
with zero to three fractional-second digits. Higher precision is rejected, not
rounded, because validity comparisons use JavaScript millisecond timestamps.
Kubernetes Secret keys must use supported characters and cannot be `.` or
start with `..`; both requested and observed references use the same validation.

### Offline Review Signature Verification

`verifyShiBindingReview` first validates the proposal, then verifies an RS256
signature over a fixed-order JSON envelope containing version, purpose,
algorithm, verifier ID, tenant ID, correlation ID, review-packet SHA-256,
issuedAt and expiresAt (in that order). Purpose is `SHI_BINDING_REVIEW`.
The envelope has a maximum five-minute lifetime and must postdate the supplied
observation and credential-verification timestamps. Only RSA SPKI public keys
of at least 2048 bits are accepted, with a matching SHA-256 DER fingerprint.

The caller must obtain the separate trusted-reviewer record from an approved
trust source, not from the party submitting the attestation. No key is fetched
from the envelope, and no private key or production signer is used. Tests
generate ephemeral synthetic keys locally. Reviewer identity, enabled state,
tenant, purpose and key validity are checked against that supplied trust record.

A successful review signature still returns `REVIEW_REQUIRED`, `registered:false`
and `executable:false`. It does not verify the token itself, inspect the live
projection, establish that the reviewer's claims are true, or satisfy the runbook
approval gate. The original evidence digest is a signed reference, not a verified
external document. The helper has no replay store; repeated offline verification
is permitted and must never be used as execution authorization.

### Proposed Executor Acceptance Contract

1. Verify a signed credential attestation from an approved verifier, bound to
   tenant, SHI subject, exact vault version, verification-key fingerprint,
   issuer/audience and validity. Never trust a supplied boolean or an unsigned
   digest. Reconcile evidence against the live upstream trust configuration.
2. Verify the projected secret actually corresponds to that exact vault version
   and that the workload identity already has the required access. A resource
   label is not proof. Missing projection/provisioning remains a separate task;
   this operation must not mint credentials, read values into chat or grant RBAC.
3. Require a fresh parameter-bound operator phrase and RS256 approval through
   the existing executor, nonce protection and passing PNR/kill-switch checks.
   Independently re-read cluster UID, deployment UID, resourceVersion and spec.
4. Preserve all existing configuration, including image, replicas, service
   account, other environment entries, CSI mounts and upstream trust. Reject
   duplicate environment names and ambiguous containers. Propose only the
   required `SHI_API_BEARER` secretKeyRef; no broad envFrom or scope substitution.
5. Perform a server dry-run of a narrowly scoped compare-and-swap patch, repeat
   the gates, then apply only under separately approved live execution. Bind
   the verified projection to execution and reject rotation/drift races.
6. Require observed rollout readiness, expected image/runtime identity and a
   non-persisting authenticated SHI report with valid response schema. Readiness
   configuration presence alone is insufficient. Enforce bounded timeouts and
   emit correlated EventBus/Teams outcome records without credential values.
7. On failure, restore the prior binding only if the live spec still matches
   the candidate; concurrent changes block rollback. Never restore anonymous
   access, disable auth or expand issuer trust. Restoring a broken original
   configuration is not proof of service recovery. Preserve evidence and report
   failure explicitly; any retry requires fresh authorization.

These acceptance requirements describe future reviewed implementation work,
not capabilities of the offline planner. Registration, a trusted verifier,
issuance/renewal evidence, production rollout and credential binding are still
outstanding and separately approved. No signing packet can be issued from the
planner output alone.