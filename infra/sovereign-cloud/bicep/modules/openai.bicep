// KoreNet Sovereign Cloud — Azure OpenAI (chat + embeddings for the Agent OS).
@description('Region for the account (must support the requested models).')
param location string
@description('Account name (globally unique).')
param accountName string
@description('Environment tag.')
param environment string
@description('Embedding model deployment name used by the Memory Fabric / Knowledge Graph.')
param embeddingDeploymentName string = 'text-embedding-3-large'
@description('Embedding model name.')
param embeddingModel string = 'text-embedding-3-large'
@description('Chat model deployment name.')
param chatDeploymentName string = 'gpt-4o'
@description('Chat model name.')
param chatModel string = 'gpt-4o'

resource account 'Microsoft.CognitiveServices/accounts@2023-05-01' = {
  name: accountName
  location: location
  kind: 'OpenAI'
  sku: { name: 'S0' }
  tags: { environment: environment, platform: 'korenet-sovereign' }
  properties: {
    customSubDomainName: accountName
    publicNetworkAccess: 'Enabled'
    disableLocalAuth: true // Entra/Workload Identity only — no API keys
  }
}

resource embedding 'Microsoft.CognitiveServices/accounts/deployments@2023-05-01' = {
  parent: account
  name: embeddingDeploymentName
  sku: { name: 'Standard', capacity: 50 }
  properties: {
    model: { format: 'OpenAI', name: embeddingModel, version: '1' }
  }
}

resource chat 'Microsoft.CognitiveServices/accounts/deployments@2023-05-01' = {
  parent: account
  name: chatDeploymentName
  sku: { name: 'Standard', capacity: 50 }
  dependsOn: [embedding] // serialize deployments (account allows one at a time)
  properties: {
    model: { format: 'OpenAI', name: chatModel, version: '2024-08-06' }
  }
}

output accountId string = account.id
output endpoint string = account.properties.endpoint
output embeddingDeployment string = embedding.name
