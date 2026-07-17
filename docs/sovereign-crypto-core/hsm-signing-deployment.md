# HSM-backed LICK Signing Key — Deployment Runbook

Operational runbook for provisioning the HSM-backed signing key used by the
KoreNet LICK signing path (crypto-agility slot `ES256`). The Infrastructure as
Code landed in #5390; this runbook covers the **gated deploy** and its
prerequisites.

## What it provisions

`Infrastructure/bicep/hsm-signing/main.bicep` (+ `main.bicepparam`) creates, in
the **existing** Premium Key Vault `kv-korenet-cjyr25pvnbxgm` (RG
`korenet-eastus2`):

1. An **HSM-backed EC key** `korenet-lick-sign` (`kty: EC-HSM`, curve `P-256`,
   `exportable: false`) — FIPS 140-2 L2, sign/verify only.
2. A least-privilege **Key Vault Crypto User** role assignment for the API
   signing identity (sign/verify — **no export**).

## Pre-deploy verification (what-if — read-only)

```
az deployment group what-if -g korenet-eastus2 \
  -f Infrastructure/bicep/hsm-signing/main.bicep \
  -p Infrastructure/bicep/hsm-signing/main.bicepparam
```

Verified 2026-07-16 — the plan is exactly **2 creates**, nothing else in the RG
touched:

- `Create` `Microsoft.KeyVault/vaults/kv-korenet-cjyr25pvnbxgm/keys/korenet-lick-sign`
- `Create` `Microsoft.Authorization/roleAssignments/...` (Key Vault Crypto User)

## ⚠️ Prerequisite — confirm the signing identity FIRST

`main.bicepparam` currently targets the signing principal
`806affba-91cf-427b-b5bd-2442e24b4961`, whose service principal is the **shared**
"KoreNet Email Service" app registration that `korenet-api` pods federate to.
**Before granting Crypto User, confirm this is the intended signing identity —
ideally segregate to a dedicated signing UAMI** so signing capability is not
shared with an unrelated workload.

## Deploy (owner-gated)

Only after the what-if review + signing-identity confirmation:

```
az deployment group create -g korenet-eastus2 \
  -f Infrastructure/bicep/hsm-signing/main.bicep \
  -p Infrastructure/bicep/hsm-signing/main.bicepparam
```

## Post-deploy wiring

Feed the `signingKeyUri` deployment output to the API as the crypto-agility slot
env var — **via Key Vault + Workload Identity, never inlined into a manifest**:

```
KORENET_HSM_KEY_URL_ES256=<signingKeyUri>
```

The API's `AzureKeyVaultSigningBackend` resolves this at runtime; the private key
never leaves the HSM (sign/verify performed in Key Vault).

## Rollback

The deployment is additive (key + role assignment). To roll back: remove the
role assignment and disable/delete the `korenet-lick-sign` key version, and unset
`KORENET_HSM_KEY_URL_ES256` so the API falls back to its prior signing slot.
