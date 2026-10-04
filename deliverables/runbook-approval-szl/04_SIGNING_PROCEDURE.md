# Signing procedure — RS256 approval envelope

Reference implementation: `Tools/runbook-executor/src/approvalEnvelope.ts`

## 1. Canonical JSON (exact, byte-for-byte)

The executor canonicalizes values as follows (`canonicalize()`):

- `null`, strings, booleans → `JSON.stringify(value)`
- numbers → `JSON.stringify(value)` (non-finite rejected)
- arrays → `[` + canonical elements joined by `,` + `]` — order preserved
- objects → `{` + `"key":canonical(value)` pairs joined by `,` + `}` — **keys sorted lexicographically**, `undefined` values dropped
- No whitespace anywhere

Node reference:

```js
function canonicalize(value) {
  if (value === null || typeof value === 'string' || typeof value === 'boolean')
    return JSON.stringify(value);
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) throw new Error('non-finite');
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) return `[${value.map(canonicalize).join(',')}]`;
  const entries = Object.keys(value).sort()
    .filter(k => value[k] !== undefined)
    .map(k => `${JSON.stringify(k)}:${canonicalize(value[k])}`);
  return `{${entries.join(',')}}`;
}
```

## 2. parametersSha256

```
parametersSha256 = sha256_hex( canonicalize(parameters) )
```

`parameters` = the final object from `02_PARAMETERS.json` **without** the `_comment` key, hashed exactly as it will be passed to `runbooks_execute`. Any later change to parameters invalidates the envelope (`APPROVAL_PARAMETERS_MISMATCH`).

## 3. Signing payload

Build the envelope object with all fields **except `signature`**, canonicalize it the same way, and sign:

```
signature = base64( RSA_sign_PKCS1v15_SHA256( privateKey, canonicalize(envelopeMinusSignature) ) )
```

The verifier uses `crypto.verify('sha256', payload, { key: publicKeyPem, padding: RSA_PKCS1_PADDING }, signature)` — i.e. RS256 with the pre-hashed-canonical-payload signed by the RSA key (the algorithm computes SHA-256 internally over the payload bytes; sign the raw canonical UTF-8 bytes, do NOT pre-hash).

### Option A — local private key (openssl)

```bash
# payload.txt = canonical JSON bytes of envelope minus signature
openssl dgst -sha256 -sign authority-private.pem -out sig.bin payload.txt
base64 -w0 sig.bin
```

### Option B — Azure Key Vault (key never leaves the HSM)

```bash
# Key Vault signs a DIGEST — so hash the canonical payload first:
sha256sum payload.txt | cut -d' ' -f1 > digest.hex
az keyvault key sign --vault-name <vault> --name <authority-key> \
  --algorithm RS256 --digest "$(xxd -r -p digest.hex | base64 -w0)"
# result.value is already base64 — paste into "signature"
```

## 4. Hard rules (fail-closed checks)

| Rule | Failure |
|---|---|
| `version` must be `1`, `algorithm` must be `"RS256"` | `APPROVAL_VERSION_UNSUPPORTED` |
| `runbookId` + `correlationId` must match the execute call | `APPROVAL_CONTEXT_MISMATCH` |
| `parametersSha256` must equal sha256 of canonical params | `APPROVAL_PARAMETERS_MISMATCH` |
| `nonce`: 16–128 chars `[A-Za-z0-9_-]`, single-use (burned even on failure) | `APPROVAL_NONCE_INVALID` / `APPROVAL_REPLAYED` |
| `expiresAt - issuedAt` ≤ 5 min; `issuedAt` ≤ now + 30 s skew; not expired | `APPROVAL_EXPIRED_OR_NOT_YET_VALID` / `APPROVAL_LIFETIME_INVALID` |
| `authorityId` enabled; `authorityRole` ∈ roles; `sourceChannel` ∈ sourceChannels; `sourceChannel ≠ pandora` | `APPROVAL_AUTHORITY_UNTRUSTED` |
| Signature verifies against the authority's `publicKeyPem` | `APPROVAL_SIGNATURE_INVALID` |

## 5. Timing

**Sign immediately before handing the envelope back.** The 5-minute
lifetime means an envelope signed earlier will be expired by the
time it reaches the executor. A failed call still consumes the
nonce — a retry needs a fresh nonce AND a fresh signature.

## 6. What to return

1. The exact phrase: `CONFIRM RUNBOOK EXECUTION: RB-SWIFT-CONFIRMATION-ESCALATION-TX-001`
2. The completed envelope JSON (all 12 fields, no extras —
   `additionalProperties: false`)
