# KoreNet MCP Sovereign Signing Server

The **quantum-resistant hybrid identity + signing layer** (#9, #51, #52). Produces
and verifies **hybrid signature envelopes** over canonicalized payloads:

- **LICK** — HMAC-SHA256, the fleet-standard LICK signature (with timestamp + nonce)
- **Ed25519** — strong classical asymmetric EdDSA

The envelope carries an explicit `algorithms` list and a `pqcReady` flag with a
reserved `pqcAlgorithmSlot` (`ML-DSA-65`), so a post-quantum scheme can be added as
a **third** signature without changing the wire contract. **Hybrid verification
requires ALL listed algorithms to validate** — defence in depth against any single
scheme break.

## Governance posture (MACHINE LAW)

- **Identity, integrity and authenticated runbook-approval signing. No execution.**
- **Keys are always Key Vault-backed** (CSI driver / Workload Identity inject them
  into the environment) and **never inlined**. A missing required key **fails
  closed** — `/readyz` returns 503 if no key is configured.
- **Anti-replay**: timestamp skew window (`SIGNING_MAX_SKEW_SECONDS`, default 300s)
  plus an in-process nonce cache. Signature comparison is constant-time.
- Signing/verification failures route to `korenet-vault-errors`.

## Tools

| Tool | Mode | Purpose |
|---|---|---|
| `sign_getIdentity` | READ | Algorithms, key configuration, Ed25519 public key + keyId, PQC readiness |
| `sign_lick` | sign | LICK HMAC-SHA256 header trio over a payload |
| `verify_lick` | verify | Verify a LICK signature (+ skew + nonce replay) |
| `sign_hybrid` | sign | HMAC-SHA256 **and** Ed25519 hybrid envelope |
| `verify_hybrid` | verify | Verify every algorithm in an envelope (all must pass) |
| `sign_runbookApproval` | sign | RS256 approval bound to a verified delegated caller, permitted runbook, current authority and exact parameter hash; never executes |

## RS256 runbook approval

The new capability is **disabled by default**. It does not create authorities,
assign roles, change executor gates or impersonate the owner. An operator must
configure an existing, reviewed authority binding and the same current public-key
registry consumed by the executor. No authority ID, role, source channel, key URL,
nonce or timestamp can be selected through tool input.

`sign_runbookApproval` accepts `runbookId`, `correlationId`, the exact `parameters`,
their `parametersSha256`, and `lifetimeSeconds` (1–300; default 240). It returns a
complete `runbooks_execute` request including a genuine, independently verified
RS256 envelope. Returning its confirmation phrase is not operator confirmation.
It never calls the executor, writes output files, or submits a runbook.

Every HTTP call must carry a delegated Entra bearer token in its Authorization
header. The service verifies RS256 JWT signature, tenant, issuer, audience,
expiry, required delegated scope, object ID and client application ID. Application
tokens and missing credentials are rejected. Authorization is request-local,
not inherited from a previously authenticated MCP session. Stdio cannot issue
runbook approvals because it has no authenticated HTTP caller.

The server binds the token's tenant/object/client to exactly one configured
authority and its server-configured source channel. The runbook must be explicitly
allowlisted. That authority must still be enabled and permit RS256, the configured
role and the source channel in the executor registry. Files are re-read before
signing and before release; a changed registry or binding invalidates the result.
Do not mount a stale copy of the executor's registry.

Only a **versioned Azure Key Vault key** is accepted. Public-key metadata is read
with Workload Identity; the private key never leaves Key Vault. The public key
must match the authority registry exactly, be RSA with at least 2048 bits, and the
key must be enabled and within its validity window. The resulting signature is
verified locally before returning. A token or key cannot authorize an approval
that outlives its validity.

Parameter and envelope canonicalization matches the executor, including numeric
object keys and Unicode. This is separate from the legacy LICK/Ed25519 signing
base; RS256 approval is not a hybrid-envelope conversion.

Successful signing requires confirmed Service Bus audit publication. Events
contain hashes and request correlation metadata, not raw parameters, tokens,
private material or signatures. Errors are logged and routed to
`korenet-vault-errors` and the configured Teams webhook. Delivery failures are
reported, never treated as successful approval issuance.

### Required approval configuration

| Setting | Purpose |
|---|---|
| `SIGNING_APPROVAL_ENABLED` | Literal `true` enables the capability; absent means disabled |
| `SIGNING_APPROVAL_TENANT_ID` | Exact allowed Entra tenant UUID |
| `SIGNING_APPROVAL_AUDIENCE` | Exact token audience of this signing service |
| `SIGNING_APPROVAL_REQUIRED_SCOPE` | Existing delegated signing scope; no permission is granted by configuration |
| `SIGNING_APPROVAL_SOURCE_CHANNEL` | Approved channel represented by this authenticated service |
| `SIGNING_APPROVAL_AUTHORITY_REGISTRY_FILE` | Read-only, rotating projection of the executor's current registry JSON array |
| `KORENET_AUTHORITY_REGISTRY_SHA256` | Required approved byte revision, shared with the executor through `mcp-approval-convergence` |
| `KORENET_APPROVAL_BINDINGS_SHA256` | Required approved binding-file byte revision from the same convergence ConfigMap |
| `SIGNING_APPROVAL_BINDINGS_FILE` | Read-only, reviewed caller-to-authority/key bindings JSON array |
| `SIGN_EVENT_TOPIC` | Required approval audit topic |
| `SERVICE_BUS_NAMESPACE_FQDN` | Required Service Bus namespace, authenticated by Workload Identity |
| `SIGNING_APPROVAL_TEAMS_WEBHOOK_URL` | Required HTTPS error-alert webhook, supplied through approved secret configuration |

Each binding contains `tenantId`, `objectId`, `clientId`, `authorityId`,
`authorityRole`, `sourceChannel`, a versioned `keyId`, and explicit `runbookIds`.
Duplicate caller/channel bindings or duplicate authority IDs are rejected.
These are reviewed configuration, not request-supplied claims. Configure the
caller and key only after verifying existing authorization; this change does not
grant Key Vault access, expand an agent tool grant, or provision an identity.

`sign_getIdentity` advertises RS256 only when its local configuration validates.
It explicitly distinguishes configuration from caller/key verification.
`GET /approval/readyz` is a configuration-only probe (503 if disabled or invalid);
actual caller authorization, key matching and remote signing are checked per
request. Enabling invalid approval configuration also makes `/readyz` return 503.
With the capability disabled, existing LICK/Ed25519 behavior is preserved.

The signer and file-backed executor must use the same `registry-json` Secret
projection and the same approved byte hash. The signer also pins its exact caller
binding bytes from the shared release configuration. A different projection revision fails
closed; the signer never falls back to a startup environment snapshot. Registry
rotation must update the approved revision and converge every replica through
the existing governed release. These guards do not claim a live cluster has
converged until its deployments and all replica readiness have been verified.

Sign just before the intended use. The service does not extend approval lifetimes,
backdate signatures or generate a batch of approvals that could expire while
earlier rollouts run. Prepare the second approval separately when its execution
window is known.

Deployment, enabling the new configuration and granting any existing identity
access must follow the approved rollout/governance path. Source implementation
does not deploy the capability or authorize signing production requests.

## Configuration (all Key Vault-backed; never hardcode)

| Env | Default | Purpose |
|---|---|---|
| `LICK_HMAC_KEY` / `KORE_LICK_KEY` | — | LICK HMAC key material (≥16 bytes) |
| `LICK_HMAC_KEY_ENCODING` | `utf8` | Encoding of the HMAC key (`utf8`/`hex`/`base64`) |
| `SIGNING_ED25519_PRIVATE_KEY_PEM` | — | Ed25519 private key PEM |
| `SIGNING_KEY_ID` | derived | Override key id (else `ed25519:<sha256 prefix>`) |
| `SIGNING_MAX_SKEW_SECONDS` | `300` | Anti-replay timestamp window |
| `SIGNING_NONCE_CACHE_MAX` | `100000` | In-process nonce cache bound |
| `SERVICE_BUS_NAMESPACE_FQDN` | — | Error routing + event fan-out |
| `SIGN_EVENT_TOPIC` | — | Optional topic for signing events |
| `MCP_HTTP_ENABLED` | — | `true` for HTTP `/mcp`, else stdio |

## Post-quantum roadmap

The hybrid contract is PQC-pluggable. When the runtime exposes ML-DSA (FIPS 204 /
Dilithium) — e.g. a future Node release or a vetted native binding — add an
`ML-DSA-65` signature to `signatures` and to `algorithms`; existing verifiers keep
working (unknown algorithms are rejected, known ones must all pass). No wire change.

> Distributed (cross-instance) nonce replay protection should be fronted with Redis;
> the in-process cache here never fails open.

## Build & run

Validation from this service directory:

```powershell
npm run typecheck
npm test
npm run test:executor-compatibility
npm run lint
npm run build
```

The compatibility check uses generated test keys and the actual executor
verification code. It verifies acceptance, parameter integrity and nonce replay
rejection without contacting production or executing a runbook. The repository's
existing executor dependencies must be available for this cross-service check.

```sh
npm install && npm run build
LICK_HMAC_KEY=... SIGNING_ED25519_PRIVATE_KEY_PEM="$(cat key.pem)" MCP_HTTP_ENABLED=true node dist/index.js
```

This is enhancement **#9 Quantum-safe identity & signing layer**. It provides the
signature primitives the other Sovereign Intelligence servers use to LICK-sign
their outbound events and to verify inbound provenance.
