# Sandbox quickstart — Barclays Bank UK PLC

Everything in `credentials/` is **sandbox bootstrap** material: real crypto,
zero production reach.

## 1. mTLS handshake
```bash
curl --cert credentials/mtls/client/barclays-client.crt \
     --key  credentials/mtls/client/barclays-client.key \
     --cacert credentials/mtls/ca/korenet-sandbox-issuing-ca.crt \
     https://api-sandbox.korenet.cloud/health
```

## 2. User JWT
Token: `credentials/jwt/barclays_sandbox.jwt` (claims in `_claims.json`).
```bash
curl -H "Authorization: Bearer $(cat credentials/jwt/barclays_sandbox.jwt)" \
     https://api-sandbox.korenet.cloud/api/v1/tenants/barclays/status
```

## 3. LICK signing
`credentials/lick/lick_key.json` → HMAC-SHA256 over
`timestamp + nonce + body`, sent as `X-Kore-LICK-Signature` /
`X-Kore-LICK-Timestamp` / `X-Kore-LICK-Nonce` on every call.

## 4. Desk dry-run
Open a sandbox crossing `barclays → mercantile` (vostro at LISAZAJJ), then
match and settle — phrases in `documents/04_RUNBOOKS.md`.

## Boundaries
No production endpoints, no funds, no account opening. Acceptance ⇒ production
material re-issued via Key Vault / Workload Identity and this bundle retires.
