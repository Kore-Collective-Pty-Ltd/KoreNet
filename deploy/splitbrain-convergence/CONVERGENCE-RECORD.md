# Split-Brain Traffic Convergence — 2026-12-13

## Root cause
`api.korenet.cloud` plus ~38 bank-tenant hosts were served by two divergent API
generations simultaneously:

- the edge fanout (default ns) → `korenet-korenet-api` (current build)
- `korenet-akskoreneet-korenet-api-sovereign-external` + tenant ingresses
  (korenet ns) → `korenet-akskoreneet-korenet-api` (Dec-5 build `20261205-de60d1b42d-full`)

The sovereign-external ingress (created 2026-12-05) claimed 35 high-value
financial paths — treasury, ACH, payment-mirror, oracle sanctions, vault
balances, SWIFT pacs008/pacs002, ULL — routing them to the stale brain.

## Repair
- All backends repointed to the converged `korenet-api` service (same namespace,
  image `korenet-api@sha256:c1fbfbf7df0baee...` = `20261213-ackintake`, 2/2 Ready).
- 83 paths total: 35 sovereign-financial + 48 bank-tenant across 3 ingresses.
- Post-repair: zero ingress paths reference the stale brain; tenant hosts verified
  live (fnb.korenet.cloud /api/health 200, ecb/regulatory/health 200);
  treasury/vault/payment-mirror/SWIFT/oracle verified 401-auth-gated on the
  unified brain.

## Rollback
The `.pre-repoint.json` files here are the original ingress specs.
`kubectl replace -f <file>` restores any of them.

## Residual
`korenet-akskoreneet-korenet-api` deployment still runs the Dec-5 image but
serves no traffic. Owner should update the helm values pin or scale it to 0.
