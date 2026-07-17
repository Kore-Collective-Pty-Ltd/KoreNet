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

- **Identity + integrity signing only. No financial execution.**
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

```sh
npm install && npm run build
LICK_HMAC_KEY=... SIGNING_ED25519_PRIVATE_KEY_PEM="$(cat key.pem)" MCP_HTTP_ENABLED=true node dist/index.js
```

This is enhancement **#9 Quantum-safe identity & signing layer**. It provides the
signature primitives the other Sovereign Intelligence servers use to LICK-sign
their outbound events and to verify inbound provenance.
