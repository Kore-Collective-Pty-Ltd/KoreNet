// KoreNet — HSM-backed signing key deployment parameters (REVIEW ARTIFACT).
//
// Supplies the concrete inputs for main.bicep, which provisions:
//   1. an HSM-backed EC key (kty: EC-HSM, exportable:false) in an EXISTING
//      Premium Key Vault, and
//   2. a least-privilege "Key Vault Crypto User" role assignment for the API
//      workload identity (sign/verify only — NO export).
// NOTHING in this file is a secret. It contains only a vault name and a
// service-principal object id (both non-sensitive Azure resource identifiers).
//
// ---------------------------------------------------------------------------
// DEPLOY — owner-gated, what-if FIRST. Do NOT auto-apply.
// ---------------------------------------------------------------------------
//   # 1) Preview (no changes made):
//   az deployment group what-if -g korenet-eastus2 \
//     -f Infrastructure/bicep/hsm-signing/main.bicep \
//     -p Infrastructure/bicep/hsm-signing/main.bicepparam
//
//   # 2) Apply — ONLY after review + runbook confirmation:
//   az deployment group create -g korenet-eastus2 \
//     -f Infrastructure/bicep/hsm-signing/main.bicep \
//     -p Infrastructure/bicep/hsm-signing/main.bicepparam
//
// After a successful apply, feed the `signingKeyUri` deployment output to the
// API as the crypto-agility slot env var (via Key Vault + Workload Identity —
// NEVER inline the value into a manifest):
//   KORENET_HSM_KEY_URL_ES256=<signingKeyUri>
// ---------------------------------------------------------------------------

using 'main.bicep'

// Target: kv-korenet-cjyr25pvnbxgm (resource group korenet-eastus2).
// CONFIRMED Premium SKU (FIPS 140-2 L2 HSM-backed keys — no SKU upgrade needed)
// and is the exact vault named in the hsm_backend.py production-wiring docstring.
param keyVaultName = 'kv-korenet-cjyr25pvnbxgm'

// EC-HSM P-256 => crypto-agility slot "ES256", matching the
// AzureKeyVaultSigningBackend default. These match main.bicep defaults and are
// listed here explicitly for reviewer visibility.
param signingKeyName = 'korenet-lick-sign'
param curveName = 'P-256'

// VERIFY BEFORE DEPLOY — signing identity object (principal) id.
// Resolved from the korenet-api ServiceAccount workload-identity annotation
// (azure.workload.identity/client-id = 806affba-91cf-427b-b5bd-2442e24b4961),
// whose App Registration service-principal object id is below. The SP is
// currently named "KoreNet Email Service" — a shared app registration the
// korenet-api pods federate to. Confirm this is the intended signing identity
// (and, ideally, rename/segregate it to a dedicated signing UAMI) before
// granting Key Vault Crypto User.
param signingIdentityPrincipalId = '19dc8c12-c0f4-4c8c-ba62-8e8f14e0d0f1'

// Target vault kv-korenet-cjyr25pvnbxgm is ACCESS-POLICY mode (enableRbacAuthorization=false), so grant
// sign access via an access policy (least-privilege keys: get/sign/verify) rather than a 'Key Vault
// Crypto User' RBAC role (inert there). Set false only for RBAC-mode vaults.
param useVaultAccessPolicy = true
