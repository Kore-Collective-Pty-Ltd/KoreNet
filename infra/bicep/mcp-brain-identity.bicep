// ============================================================
// KoreNet Sovereign Intelligence Brain Layer — Workload Identity
//
// Creates the single user-assigned managed identity used by all nine
// Brain-layer MCP servers (memory, genesis, economic-brain, dream,
// coordinator, knowledge-graph, presence, intent, sovereign-signing),
// federates it to the AKS ServiceAccount korenet-copilot:mcp-brain-sa
// (referenced by deploy/k8s/mcp-brain-layer.yaml), and grants the minimum
// Azure RBAC the servers need:
//   - Azure Service Bus Data Sender  (error routing + event fan-out)
//   - Key Vault Secrets User        (Key Vault-backed signing material)
//
// PostgreSQL access is NOT granted here — Azure Database for PostgreSQL AAD
// login is a data-plane grant, not ARM RBAC. After deploying this identity,
// run (once) as a Postgres AAD admin:
//     az postgres flexible-server ad-admin create ...   (or)
//     -- inside psql, as an AAD admin:
//     SELECT * FROM pgaadauth_create_principal('mcp_brain', false, false);
//     GRANT USAGE ON SCHEMA memory_fabric, genesis_block, economic_brain,
//       dream_fabric, coord_mesh, knowledge_graph, presence_mesh, intent_mesh TO mcp_brain;
//     GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA ... TO mcp_brain;  -- no DELETE
// (The servers never DELETE — memory/graph are soft-delete only.)
//
// The sovereign-signing key is synchronized from Key Vault by the
// SecretProviderClass in deploy/k8s/mcp-brain-layer.yaml.
//
// Deploy:
//   az deployment group create \
//     -g korenetprod \
//     -f infra/bicep/mcp-brain-identity.bicep \
//     -p aksOidcIssuerUrl="$(az aks show -n akskoreneet -g korenetprod --query 'oidcIssuerProfile.issuerUrl' -o tsv)" \
//        serviceBusNamespaceName='korenet-servicebus-premium'
//
// Then set the output brainClientId into the ServiceAccount annotation in
// deploy/k8s/mcp-brain-layer.yaml (azure.workload.identity/client-id).
// ============================================================

@description('AKS OIDC issuer URL — from: az aks show -n akskoreneet -g korenetprod --query "oidcIssuerProfile.issuerUrl" -o tsv')
param aksOidcIssuerUrl string

@description('Azure region')
param location string = 'southafricanorth'

@description('User-assigned managed identity name for the Brain layer')
param identityName string = 'uami-mcp-brain-korenet-prod'

@description('Kubernetes namespace hosting the Brain-layer workloads')
param k8sNamespace string = 'korenet-copilot'

@description('ServiceAccount name federated to this identity (matches deploy/k8s/mcp-brain-layer.yaml)')
param serviceAccountName string = 'mcp-brain-sa'

@description('Name of the existing fleet Service Bus namespace used for error routing + events')
param serviceBusNamespaceName string

@description('Name of the existing Key Vault holding Brain-layer secrets')
param keyVaultName string = 'koreconfigsa'

// Built-in role: Azure Service Bus Data Sender
var serviceBusDataSenderRoleId = '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39'
// Built-in role: Key Vault Secrets User
var keyVaultSecretsUserRoleId = '4633458b-17de-408a-b874-0445c86b69e6'

resource uamiBrain 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: identityName
  location: location
}

// Federated credential: AKS Workload Identity binds this UAMI to the
// mcp-brain-sa ServiceAccount used by all nine Brain-layer deployments.
resource brainFederatedCredential 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  name: 'aks-${k8sNamespace}-${serviceAccountName}'
  parent: uamiBrain
  properties: {
    issuer: aksOidcIssuerUrl
    subject: 'system:serviceaccount:${k8sNamespace}:${serviceAccountName}'
    audiences: ['api://AzureADTokenExchange']
  }
}

// Existing fleet Service Bus namespace (created elsewhere).
resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespaceName
}

// Least-privilege: the Brain layer only SENDS (error routing + event fan-out).
// It never receives/manages — no Data Receiver or Owner role is granted.
resource brainServiceBusSender 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(serviceBusNamespace.id, uamiBrain.id, serviceBusDataSenderRoleId)
  scope: serviceBusNamespace
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', serviceBusDataSenderRoleId)
    principalId: uamiBrain.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource brainKeyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

resource brainKeyVaultSecretsUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(brainKeyVault.id, uamiBrain.id, keyVaultSecretsUserRoleId)
  scope: brainKeyVault
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', keyVaultSecretsUserRoleId)
    principalId: uamiBrain.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

@description('Client id to place in deploy/k8s/mcp-brain-layer.yaml ServiceAccount annotation azure.workload.identity/client-id')
output brainClientId string = uamiBrain.properties.clientId

@description('Principal id of the Brain-layer managed identity (for Postgres AAD principal creation)')
output brainPrincipalId string = uamiBrain.properties.principalId

@description('The managed identity resource name')
output brainIdentityName string = uamiBrain.name
