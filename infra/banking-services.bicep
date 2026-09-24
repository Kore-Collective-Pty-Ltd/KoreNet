@description('KoreNet Banking Services deployment for bank.korenet.cloud')
@minLength(1)
@maxLength(64)
param environmentName string

@minLength(1)
@description('Primary location for all resources')
param location string

@secure()
@description('SQL Server administrator password')
param sqlAdminPassword string

// Generate unique resource token
var resourceToken = uniqueString(subscription().id, resourceGroup().id, location, environmentName)

// Resource prefixes (3 characters max, alphanumeric only)
var acrPrefix = 'acr'
var caPrefix = 'ca'
var caePrefix = 'cae'
var kvPrefix = 'kv'
var lawPrefix = 'law'
var aiPrefix = 'ai'
var sqlPrefix = 'sql'
var redPrefix = 'red'
var miPrefix = 'mi'

// Resource names following the pattern az{prefix}{token}
var containerRegistryName = 'az${acrPrefix}${resourceToken}'
var containerAppsEnvironmentName = 'az${caePrefix}${resourceToken}'
var managedIdentityName = 'az${miPrefix}${resourceToken}'
var logAnalyticsName = 'az${lawPrefix}${resourceToken}'
var applicationInsightsName = 'az${aiPrefix}${resourceToken}'
var keyVaultName = 'az${kvPrefix}${resourceToken}'
var sqlServerName = 'az${sqlPrefix}${resourceToken}'
var redisCacheName = 'az${redPrefix}${resourceToken}'

// Service names matching azure.yaml
var bankingApiServiceName = 'banking-api'
var korenowServiceName = 'korenow-performance'

// Tags for azd
var azdServiceTags = {
  'azd-service-name': ''
}

// User-Assigned Managed Identity (MANDATORY)
resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: managedIdentityName
  location: location
}

// Azure Container Registry
resource containerRegistry 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: containerRegistryName
  location: location
  sku: {
    name: 'Basic'
  }
  properties: {
    adminUserEnabled: false
  }
}

// MANDATORY: AcrPull role assignment for managed identity
resource acrPullRoleAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: containerRegistry
  name: guid(containerRegistry.id, managedIdentity.id, '7f951dda-4ed3-4680-a7ca-43fe172d538d')
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d')
    principalId: managedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// Log Analytics Workspace for Container Apps Environment
resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: logAnalyticsName
  location: location
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 30
  }
}

// Application Insights
resource applicationInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: applicationInsightsName
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logAnalytics.id
  }
}

// Key Vault for secure secrets
resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: keyVaultName
  location: location
  properties: {
    tenantId: subscription().tenantId
    sku: {
      family: 'A'
      name: 'standard'
    }
    accessPolicies: [
      {
        tenantId: subscription().tenantId
        objectId: managedIdentity.properties.principalId
        permissions: {
          secrets: [
            'get'
            'list'
          ]
        }
      }
    ]
  }
}

// Azure SQL Server and Database
resource sqlServer 'Microsoft.Sql/servers@2023-08-01-preview' = {
  name: sqlServerName
  location: location
  properties: {
    administratorLogin: 'korenetadmin'
    administratorLoginPassword: sqlAdminPassword
  }
}

resource sqlDatabase 'Microsoft.Sql/servers/databases@2023-08-01-preview' = {
  parent: sqlServer
  name: 'korenet-banking'
  location: location
  sku: {
    name: 'S2'
    tier: 'Standard'
    capacity: 50
  }
}

// Azure Cache for Redis
resource redisCache 'Microsoft.Cache/Redis@2023-08-01' = {
  name: redisCacheName
  location: location
  properties: {
    sku: {
      name: 'Standard'
      family: 'C'
      capacity: 1
    }
    enableNonSslPort: false
  }
}

// Container Apps Environment with Log Analytics connection
resource containerAppsEnvironment 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: containerAppsEnvironmentName
  location: location
  properties: {
    appLogsConfiguration: {
      logAnalyticsConfiguration: {
        customerId: logAnalytics.properties.customerId
        sharedKey: logAnalytics.listKeys().primarySharedKey
      }
    }
  }
}

// Banking API Container App
resource bankingApiApp 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'az${caPrefix}${resourceToken}-banking'
  location: location
  tags: union(azdServiceTags, { 'azd-service-name': bankingApiServiceName })
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${managedIdentity.id}': {}
    }
  }
  properties: {
    environmentId: containerAppsEnvironment.id
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 8080
        allowInsecure: false
        corsPolicy: {
          allowedOrigins: ['*']
          allowedMethods: ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS']
          allowedHeaders: ['*']
        }
      }
      registries: [
        {
          server: containerRegistry.properties.loginServer
          identity: managedIdentity.id
        }
      ]
      secrets: [
        {
          name: 'connection-string'
          keyVaultUrl: '${keyVault.properties.vaultUri}secrets/sql-connection-string'
          identity: managedIdentity.id
        }
        {
          name: 'redis-connection'
          keyVaultUrl: '${keyVault.properties.vaultUri}secrets/redis-connection-string'
          identity: managedIdentity.id
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'banking-api'
          image: 'mcr.microsoft.com/azuredocs/containerapps-helloworld:latest'
          resources: {
            cpu: json('1.0')
            memory: '2Gi'
          }
          env: [
            {
              name: 'ASPNETCORE_ENVIRONMENT'
              value: 'Production'
            }
            {
              name: 'ConnectionStrings__DefaultConnection'
              secretRef: 'connection-string'
            }
            {
              name: 'REDIS_CONNECTION_STRING'
              secretRef: 'redis-connection'
            }
            {
              name: 'KORENET_API_URL'
              value: 'https://bank.korenet.cloud'
            }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 10
      }
    }
  }
}

// KoreNow Performance Service Container App
resource korenowApp 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'az${caPrefix}${resourceToken}-korenow'
  location: location
  tags: union(azdServiceTags, { 'azd-service-name': korenowServiceName })
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${managedIdentity.id}': {}
    }
  }
  properties: {
    environmentId: containerAppsEnvironment.id
    configuration: {
      activeRevisionsMode: 'Single'
      ingress: {
        external: true
        targetPort: 3000
        allowInsecure: false
        corsPolicy: {
          allowedOrigins: ['*']
          allowedMethods: ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS']
          allowedHeaders: ['*']
        }
      }
      registries: [
        {
          server: containerRegistry.properties.loginServer
          identity: managedIdentity.id
        }
      ]
      secrets: [
        {
          name: 'redis-connection'
          keyVaultUrl: '${keyVault.properties.vaultUri}secrets/redis-connection-string'
          identity: managedIdentity.id
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'korenow-performance'
          image: 'mcr.microsoft.com/azuredocs/containerapps-helloworld:latest'
          resources: {
            cpu: json('2.0')
            memory: '4Gi'
          }
          env: [
            {
              name: 'NODE_ENV'
              value: 'production'
            }
            {
              name: 'TARGET_TPS'
              value: '10000'
            }
            {
              name: 'REDIS_CONNECTION_STRING'
              secretRef: 'redis-connection'
            }
          ]
        }
      ]
      scale: {
        minReplicas: 2
        maxReplicas: 20
      }
    }
  }
}

// Key Vault Secrets
resource sqlConnectionStringSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'sql-connection-string'
  properties: {
    value: 'Server=${sqlServer.properties.fullyQualifiedDomainName};Database=${sqlDatabase.name};User Id=${sqlServer.properties.administratorLogin};Password=${sqlAdminPassword};'
  }
}

resource redisConnectionStringSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'redis-connection-string'
  properties: {
    value: '${redisCache.name}.redis.cache.windows.net:6380,password=${redisCache.listKeys().primaryKey},ssl=True,abortConnect=False'
  }
}

// MANDATORY Output: Resource Group ID
output RESOURCE_GROUP_ID string = resourceGroup().id

// MANDATORY Output: Container Registry Endpoint
output AZURE_CONTAINER_REGISTRY_ENDPOINT string = containerRegistry.properties.loginServer

// Additional helpful outputs
output BANKING_API_URL string = 'https://${bankingApiApp.properties.configuration.ingress.fqdn}'
output KORENOW_PERFORMANCE_URL string = 'https://${korenowApp.properties.configuration.ingress.fqdn}'
output KEY_VAULT_NAME string = keyVault.name
output SQL_SERVER_NAME string = sqlServer.name
output REDIS_CACHE_NAME string = redisCache.name
