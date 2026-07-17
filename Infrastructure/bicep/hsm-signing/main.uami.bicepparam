// KoreNet - HSM-backed RSA signing key + DEDICATED signing UAMI (identity segregation, path 3).
// REVIEW ARTIFACT. Owner-gated apply, what-if FIRST. No secrets (vault name + SP object id only).
//
// Provisions the RSA-HSM key AND a dedicated user-assigned managed identity that RECEIVES the
// sign access policy, replacing the shared "KoreNet Email Service" SP (19dc8c12) as the signer.
// The UAMI create + grant is safe/additive. The RUNTIME cutover (add a federated credential on
// the workload service account + point the .NET LICKKeyService at the new AZURE_CLIENT_ID) is a
// SEPARATE owner-gated step - this param file does NOT perform it.
using 'main.bicep'

param keyVaultName = 'kv-korenet-cjyr25pvnbxgm'
param keyType = 'RSA-HSM'
param rsaKeySize = 4096
// Distinct name: cannot change kty of the existing EC key 'korenet-lick-sign'.
param signingKeyName = 'korenet-lick-sign-rsa'
param useVaultAccessPolicy = true
// Create + grant the dedicated signing identity. signingIdentityPrincipalId is IGNORED when true.
param createDedicatedSigningIdentity = true
param dedicatedSigningIdentityName = 'id-korenet-lick-signer'
// Required by main.bicep; IGNORED when createDedicatedSigningIdentity = true (kept for the false path).
param signingIdentityPrincipalId = '19dc8c12-c0f4-4c8c-ba62-8e8f14e0d0f1'