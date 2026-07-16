// KoreNet ΓÇö HSM-backed signing key + RBAC for the crypto-agility signing surface.
//
// Provisions an HSM-backed EC (or RSA) key in an EXISTING Premium Key Vault
// (Premium SKU already gives FIPS 140-2 L2 HSM-backed keys ΓÇö NO SKU upgrade
// required; two Premium vaults already exist in the subscription) and grants
// the API workload identity the least-privilege "Key Vault Crypto User" role so
// it can sign/verify WITHOUT ever exporting the private key.
//
// Nothing here inlines a secret. Deploy with `what-if` first:
//   az deployment group what-if -g <rg> -f main.bicep \
//     -p keyVaultName=<premiumVault> signingIdentityPrincipalId=<uamiObjectId>
//
// The key is created HSM-backed (`kty: EC-HSM`); the corresponding crypto-agility
// slot is "ES256" (P-256/SHA-256). For EdDSA (Ed25519) or PQC, use Managed HSM /
// the classical Ed25519 provider ΓÇö see the module docstring in hsm_backend.py.

targetScope = 'resourceGroup'

@description('Name of the EXISTING Premium (HSM-capable) Key Vault to hold the signing key.')
param keyVaultName string

@description('Logical name of the HSM-backed signing key.')
param signingKeyName string = 'korenet-lick-sign'

@description('Elliptic curve for the EC-HSM key. P-256 => ES256, P-384 => ES384, P-521 => ES512.')
@allowed([
  'P-256'
  'P-384'
  'P-521'
])
param curveName string = 'P-256'

@description('Key type: EC-HSM (ES256/384/512) or RSA-HSM (RS256, matches the .NET LICKKeyService CryptographyClient path). RSA-HSM ignores curveName and uses rsaKeySize.')
@allowed([
  'EC-HSM'
  'RSA-HSM'
])
param keyType string = 'EC-HSM'

@description('RSA key size in bits (RSA-HSM only). 4096 matches LICK_KEY_SIZE / CreateRsaKeyAsync default.')
@allowed([
  2048
  3072
  4096
])
param rsaKeySize int = 4096

@description('Object (principal) ID of the API workload user-assigned managed identity that will sign.')
param signingIdentityPrincipalId string

@description('Grant sign access via a Key Vault ACCESS POLICY (true) instead of an RBAC `Key Vault Crypto User` role assignment (false). The default target vault (kv-korenet-cjyr25pvnbxgm) is access-policy mode (enableRbacAuthorization=false), where RBAC role assignments are NOT honored for data-plane crypto ops - so an RBAC grant would leave the signing identity unable to sign. Set false only for RBAC-mode vaults.')
param useVaultAccessPolicy bool = true

@description('Create a DEDICATED user-assigned managed identity for signing (true) instead of granting the shared signingIdentityPrincipalId (false, default). When true the new UAMI receives the sign grant and its principalId/clientId are emitted for federated-credential wiring; signingIdentityPrincipalId is then ignored. NOTE: creating the UAMI + grant is safe/additive, but the runtime cutover (add a federated credential for the workload SA + point the signer at the new clientId) is a SEPARATE owner-gated step.')
param createDedicatedSigningIdentity bool = false

@description('Name of the dedicated signing UAMI created when createDedicatedSigningIdentity is true.')
param dedicatedSigningIdentityName string = 'id-korenet-lick-signer'

@description('Location for the dedicated signing UAMI (defaults to the resource group location).')
param location string = resourceGroup().location

@description('Key rotation: days before expiry to auto-rotate (0 disables auto-rotation policy).')
@minValue(0)
param rotateBeforeExpiryDays int = 30

@description('Key expiry in days from creation used for the rotation lifetime policy.')
@minValue(30)
param keyExpiryDays int = 365

// Built-in role: "Key Vault Crypto User" ΓÇö sign/verify/wrap/unwrap, NO export.
var cryptoUserRoleId = '12338af0-0e69-4776-bea7-57ae8d297424'

// Dedicated signing identity (optional). When enabled, the sign grant targets THIS UAMI
// instead of the shared signingIdentityPrincipalId (the "KoreNet Email Service" SP).
resource dedicatedSigningIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = if (createDedicatedSigningIdentity) {
  name: dedicatedSigningIdentityName
  location: location
}

#disable-next-line BCP318
var effectiveSigningPrincipalId = createDedicatedSigningIdentity ? dedicatedSigningIdentity.properties.principalId : signingIdentityPrincipalId

resource kv 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

resource signingKey 'Microsoft.KeyVault/vaults/keys@2023-07-01' = {
  parent: kv
  name: signingKeyName
  properties: {
    kty: keyType
    curveName: keyType == 'EC-HSM' ? curveName : null
    keySize: keyType == 'RSA-HSM' ? rsaKeySize : null
    keyOps: [
      'sign'
      'verify'
    ]
    attributes: {
      enabled: true
      exportable: false
    }
    rotationPolicy: {
      attributes: {
        expiryTime: 'P${keyExpiryDays}D'
      }
      lifetimeActions: rotateBeforeExpiryDays > 0 ? [
        {
          trigger: {
            timeBeforeExpiry: 'P${rotateBeforeExpiryDays}D'
          }
          action: {
            type: 'Rotate'
          }
        }
      ] : []
    }
  }
}

// Access-policy grant (access-policy-mode vaults) - least-privilege keys: get/sign/verify.
// Additive 'add' operation; does NOT replace existing access policies on the vault.
resource signingAccessPolicy 'Microsoft.KeyVault/vaults/accessPolicies@2023-07-01' = if (useVaultAccessPolicy) {
  parent: kv
  name: 'add'
  properties: {
    accessPolicies: [
      {
        tenantId: kv.properties.tenantId
        objectId: effectiveSigningPrincipalId
        permissions: {
          keys: [
            'get'
            'sign'
            'verify'
          ]
        }
      }
    ]
  }
}

// RBAC grant (RBAC-mode vaults only) - 'Key Vault Crypto User': sign/verify/wrap/unwrap, NO export.
resource cryptoUserAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!useVaultAccessPolicy) {
  name: guid(kv.id, cryptoUserRoleId, createDedicatedSigningIdentity ? dedicatedSigningIdentity.id : signingIdentityPrincipalId)
  scope: kv
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', cryptoUserRoleId)
    principalId: effectiveSigningPrincipalId
    principalType: 'ServicePrincipal'
  }
}

@description('Full key identifier URL for KORENET_HSM_KEY_URL_<KEYID> (fed to AzureKeyVaultSigningBackend).')
output signingKeyUri string = signingKey.properties.keyUri

@description('Versionless key identifier (rotation-stable).')
output signingKeyUriUnversioned string = signingKey.properties.keyUriWithVersion

@description('Principal (object) ID of the dedicated signing UAMI, when created (empty otherwise).')
#disable-next-line BCP318
output dedicatedSigningIdentityPrincipalId string = createDedicatedSigningIdentity ? dedicatedSigningIdentity.properties.principalId : ''

@description('Client ID of the dedicated signing UAMI for federated-credential / AZURE_CLIENT_ID wiring, when created (empty otherwise).')
#disable-next-line BCP318
output dedicatedSigningIdentityClientId string = createDedicatedSigningIdentity ? dedicatedSigningIdentity.properties.clientId : ''

@description('Resource ID of the dedicated signing UAMI, when created (empty otherwise).')
output dedicatedSigningIdentityResourceId string = createDedicatedSigningIdentity ? dedicatedSigningIdentity.id : ''
