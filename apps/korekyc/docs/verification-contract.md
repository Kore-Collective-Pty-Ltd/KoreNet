# Biometric Verification Gateway Contract

This is a provider-neutral session orchestration boundary, NOT a vendor integration,
biometric engine, certification, or claim of real verification. A separately
implemented and validated trusted gateway is REQUIRED before production use.
Positive outcomes in the tests are explicitly test fixtures only. Nothing in the
adapter synthesizes a production pass or changes the application's case state.

## Exported API

`server/verification.mjs` exports exactly:

- `VerificationError extends Error`: `code`, HTTP `status`, `outcome: 'unavailable'`,
  and optional `sessionId`. Messages contain only stable codes, never provider bodies
  or credentials. The outcome means unusable verification, not a biometric failure.
- `VerificationProvider`: constructor `{ config, fetch, credentialSupplier, audit, sessionStore,
  now = Date.now }`; async `createSession(binding, { correlationId })` and
  `pollSession(sessionId, currentBinding, { correlationId })`.

Missing/null config leaves the provider disabled. Both methods reject with
`verification_not_configured` (503), including with the no-argument constructor.
Configured mode requires all three injected callbacks. `now` returns epoch
milliseconds and exists for deterministic tests; production must use a trusted clock.

Config: `{ endpoint, provider, timeoutMs = 5000, maxResponseBytes = 65536,
sessionTtlMs = 300000, maxSessions = 1000 }`. Unknown fields are rejected.
Hard bounds: timeout 10..30000 ms, response 256..1048576 bytes, TTL 1000..900000 ms,
capacity 1..10000 sessions. The one admin-configured HTTPS endpoint is normalized
and pinned for every request. No caller or response URL is used. URL credentials,
query, fragment, literal IP and localhost endpoints are rejected. Redirects are
refused; normal TLS certificate/hostname validation remains required. This is
endpoint pinning, NOT certificate/public-key pinning or DNS-rebinding protection.
Deployment must independently constrain DNS and egress to the approved gateway.

## Trusted Binding

The parent supplies a server-derived, authorized snapshot:

```js
{
  tenantId, caseId, revision, revisionHash,
  evidence: [
    { kind: 'identity_front', reference, sha256 },
    { kind: 'selfie', reference, sha256 }
  ],
  consent: { reference, sha256, version, acceptedAt }
}
```

Hashes are lowercase SHA-256 hex. Revision is a positive safe integer. References,
tenant/case IDs, provider names and consent versions are opaque identifiers matching
`^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$`. Dates are UTC ISO strings. References must be
distinct; evidence has exactly one of each kind. Future consent is rejected.
No photos, bytes, URLs, browser outcome, profile, or arbitrary extra fields are accepted.
The parent defines and documents canonical revision hashing and consent-proof format;
the adapter validates structure, not the authenticity of consent or evidence hashes.
Biometric-specific consent must be obtained and verified, never inferred from a
general privacy acceptance. A still selfie alone cannot establish active liveness.

The adapter adds a cryptographically random UUID `sessionId` and `expiresAt`, retains
the binding privately, and compares all binding fields on every poll and response.
Cross-tenant/case sessions appear not found. Changed revision, consent or evidence
is refused. Terminal verified/failed results are cached until expiry; unavailable
and pending results may be polled. Returned objects cannot mutate retained state.
Expired sessions are reclaimed on creation; capacity is bounded and rejects overflow.
The runtime supplies `sessionStore.save(checkpoint, { signal })` and
`sessionStore.load(sessionId, { signal })` backed by encrypted SQLite. A checkpoint
holds the provider, pinned endpoint, original session binding and provider reference,
never credentials. It is saved before gateway dispatch and after accepting a response.
The adapter restores only after checking current binding, provider, endpoint, session ID
and original expiry; it then issues `poll_session` only. Without sessionStore callbacks,
the adapter remains process-local. Never restore checkpoints from browser JSON.
The current SQLite runtime is single-instance; multi-instance storage and leases still
require a shared-store implementation and validation.

## Gateway Wire Protocol

Both operations POST JSON to the exact configured endpoint:

```js
{
  protocol: 'korekyc.verification.v1',
  operation: 'create_session', // or 'poll_session'
  provider,
  binding: { ...trustedBinding, sessionId, expiresAt },
  providerReference: null // or the previously accepted gateway reference
}
```

Headers: bearer Authorization, JSON Content-Type/Accept, X-Correlation-ID,
Idempotency-Key (`<operation>:<sessionId>`). Credentials are supplied by
`await credentialSupplier({ provider, endpoint, signal })`, returning a bearer token
from an approved secret/identity integration. No secrets are stored in config or logs.
Injected fetch must honor standard TLS, redirect and AbortSignal behavior. Polls
are read-only lookups: gateways must NOT cache a pending response forever against
the poll idempotency key. Creation must be idempotent by tenant/session ID and reject
rebinding; no automatic creation retry occurs. On uncertain dispatch, the error's
sessionId permits lookup with providerReference null. The gateway must resolve that
ID without creating work during a poll. The parent must not blindly create a new
session after an ambiguous failure.

The gateway independently verifies tenant, case revision, exact hashes, expiry and
consent, and pulls authorized evidence through a separately implemented,
authenticated, least-privilege evidence service. Setup sends references ONLY.
It must not dereference caller URLs or forward raw photos to arbitrary third parties.
Any vendor processing requires an approved privacy/data-residency agreement and
validated vendor-specific adapter, liveness capture flow and evidence provenance.

Accepted response: HTTP 200/201/202 with application/json and exactly:

```js
{
  protocol: 'korekyc.verification.v1', provider,
  binding: { ...trustedBinding, sessionId, expiresAt },
  providerReference,
  status: 'pending', // verified | failed | unavailable
  liveness: null, faceMatch: null,
  evidenceReferences: [] // [{ kind: 'liveness' | 'face_match', reference, sha256 }]
}
```

Every response must echo the entire binding and provider identity exactly. Once
accepted, providerReference cannot change. `verified` requires explicit true for
BOTH booleans AND distinct hashed report references of BOTH kinds. Missing values,
strings, unknown statuses and inconsistent success fail closed. `failed` requires
at least one explicit false; the other may be null if not evaluated. Every non-null
biometric boolean requires its corresponding hashed report reference. `pending` and
`unavailable` require both null, never guessed booleans. Report references are opaque
IDs, not URLs. Their authenticity, retention and association with evaluated evidence
must be enforced by the validated gateway; this module does not validate report contents.

Credential acquisition, fetch and streaming body read share one request deadline.
Body size is enforced on actual decoded stream bytes, not only Content-Length.
Non-JSON/invalid UTF-8, oversized responses, redirects, HTTP/network errors and
schema/binding failures reject with typed errors; none imply a failed biometric check.
Dependencies receive abort signals. The adapter bounds waiting even if they ignore
them, but cannot stop external side effects or synchronous blocking in injected code.

## Parent Wiring And Audit

1. Instantiate once in server composition with trusted config and callbacks; no
   environment lookup or network fallback is performed by the module.
2. Authenticate and authorize each create/poll using existing human RBAC and case
   ownership. Derive binding from stored records, not request body. Recheck consent
   validity/revocation and evidence access on each call. Only correlationId and a
   session handle may originate from the request, with normal validation.
3. `audit(event, { signal })` must acknowledge durable structured audit/outbox capture
   before resolving. Requests are audited BEFORE dispatch; validated status is
   audited BEFORE returning. Events include correlationId, causationId, timestampUtc,
   eventType, source, severity, sessionId and a bindingHash (SHA-256 of the adapter's
   serialized binding). They omit case/tenant/evidence identifiers and credentials.
   Preserve the authorized session-to-case association in protected parent storage.
4. Route error events to the included `korenet-compliance-errors` topic and Teams
   through the parent's existing outbox. Audit failure/timeout is itself surfaced as
   `verification_audit_failed`; the parent must log/route it through its independent
   operational error path. No unaudited provider result is returned. Constructor
   errors and the default unconfigured instance without an audit sink must likewise
   be logged/routed by the parent. Audit callbacks each have their own timeout;
   a successful operation has at most three bounded callback/request stages.
5. Pass the current stored binding to pollSession, enforce expiry and server-side
   idempotency/rate limits at the HTTP boundary, and recover uncertain creation only
   with its existing session ID. Serialize case changes and use compare-and-swap on
   revision/hash when persisting results, closing the race after the adapter's check.
6. Store provider outcomes separately from documentary review. Do not automatically
   approve KYC, issue KoreID, or map missing/unavailable/error to verified. There is
   no webhook/browser-success ingestion API. Error status is suitable for HTTP
   mapping, but log only its safe fields, not arbitrary upstream exceptions.

Local validation: `node --test apps/korekyc/server/verification.test.mjs` from the
repository root. Fixtures use injected fetch only; no vendor/cloud calls or live
biometric processing are performed. The parent is now wired through
`server/verification-cases.mjs` and the owner-authorized POST endpoints
`/api/cases/{id}/verify` and `/api/cases/{id}/verify/poll`. Production provider
validation remains outstanding.

The coordinator hashes the stored profile, evidence array and consent object using
SHA-256 over their JSON serialization. It freezes that snapshot into the session
binding, records request intent before external dispatch, and persists only a result
whose case revision is unchanged on return. A repeated creation key returns the stored
state without contacting the gateway again. A new key cannot replace an existing
session. Polling always reconstructs access from the current case; browser bindings
and outcome flags are not accepted. Concurrent case mutation withholds the result.

Request intent, checkpoints and outcomes survive runtime restart when using the
configured encrypted SQLite store.
Completed `verified` and `failed` outcomes are historical records: repeat polls return
the stored outcome and original `checkedAt` without reaching the provider or incrementing
the case revision. Ownership, current revision, submitted state, hold and consent checks,
and the evidence/profile/consent hash comparison still run first. Each such read records
`kyc.verification.stored_result_read`; this does not claim a new provider check or extend
the validity of the original result. Re-verification requires a separately reviewed flow.

For incomplete sessions, the case coordinator locates a missing session ID from the
checkpoint using the case ID and exact binding hash. Polling rechecks case ownership,
submitted status, consent and legal holds before recovery. It never repeats creation.
The checkpoint is deleted with case deletion or non-held retention expiry. Withdrawn
or changed cases cannot load it. Checkpoint expiry is never extended by restart.

A crash before the checkpoint exists, an expired checkpoint, or a gateway that cannot
resolve an uncertain session still requires operator reconciliation. Gateway acceptance
of poll-only lookup is a production prerequisite, not proven by local tests. A
returned-for-changes case can replace its evidence, invalidating the prior binding,
then resubmit for a new verification.