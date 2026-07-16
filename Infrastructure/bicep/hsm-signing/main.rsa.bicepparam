// KoreNet - HSM-backed RSA signing key (path 2: aligned to the .NET LICKKeyService RS256 path).
// REVIEW ARTIFACT. Owner-gated apply, what-if FIRST. No secrets (vault name + SP object id only).
using 'main.bicep'

param keyVaultName = 'kv-korenet-cjyr25pvnbxgm'
param keyType = 'RSA-HSM'
param rsaKeySize = 4096
// Distinct name: cannot change kty of the existing EC key 'korenet-lick-sign'.
param signingKeyName = 'korenet-lick-sign-rsa'
param useVaultAccessPolicy = true
// korenet-api workload identity SP (SA korenet-deploy / WI client 806affba) - already sign-granted.
param signingIdentityPrincipalId = '19dc8c12-c0f4-4c8c-ba62-8e8f14e0d0f1'