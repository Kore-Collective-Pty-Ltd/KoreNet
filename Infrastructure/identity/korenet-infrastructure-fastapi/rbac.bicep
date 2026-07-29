<<<<<<< HEAD
targetScope = 'resourceGroup'

@description('Object ID of the dedicated FastAPI managed identity service principal.')
param principalId string

@description('Name of the Azure AI Services account hosting the chat deployment.')
param aiServicesAccountName string

var cognitiveServicesOpenAIUserRoleDefinitionId = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions',
  '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
)

resource aiServicesAccount 'Microsoft.CognitiveServices/accounts@2023-05-01' existing = {
  name: aiServicesAccountName
}

resource openAIUserRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(aiServicesAccount.id, principalId, cognitiveServicesOpenAIUserRoleDefinitionId)
  scope: aiServicesAccount
  properties: {
    principalId: principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: cognitiveServicesOpenAIUserRoleDefinitionId
  }
}
=======
targetScope = 'resourceGroup'

@description('Object ID of the dedicated FastAPI managed identity service principal.')
param principalId string

@description('Name of the Azure AI Services account hosting the chat deployment.')
param aiServicesAccountName string

var cognitiveServicesOpenAIUserRoleDefinitionId = subscriptionResourceId(
  'Microsoft.Authorization/roleDefinitions',
  '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
)

resource aiServicesAccount 'Microsoft.CognitiveServices/accounts@2023-05-01' existing = {
  name: aiServicesAccountName
}

resource openAIUserRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(aiServicesAccount.id, principalId, cognitiveServicesOpenAIUserRoleDefinitionId)
  scope: aiServicesAccount
  properties: {
    principalId: principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: cognitiveServicesOpenAIUserRoleDefinitionId
  }
}
>>>>>>> origin/main
