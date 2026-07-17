// Sentinel Force Clear Azure Infrastructure
// Version: 7.7.7
// Deploys: Service Bus topics/subscriptions, Cosmos DB containers, Blob storage

@description('The location for all resources')
param location string = resourceGroup().location

@description('Environment name (dev, staging, prod)')
param environment string = 'prod'

@description('Service Bus namespace name')
param serviceBusNamespace string = 'korenet'

@description('Cosmos DB account name')
param cosmosAccountName string = 'korenetcosmos'

@description('Storage account name')
param storageAccountName string = 'korenetsastorage'

@description('Key Vault name')
param keyVaultName string = 'koreconfigsa'

// Tags
var tags = {
  environment: environment
  service: 'sentinel-forceclear'
  version: '7.7.7'
  managedBy: 'bicep'
}

// Service Bus Topics and Subscriptions
resource serviceBus 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespace
}

// Topic: bank.funds.events
resource bankFundsEventsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'bank-funds-events'
  properties: {
    maxSizeInMegabytes: 1024
    defaultMessageTimeToLive: 'P14D'
    enablePartitioning: false
    enableBatchedOperations: true
  }
}

resource bankFundsEventsSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: bankFundsEventsTopic
  name: 'sentinel-engine'
  properties: {
    lockDuration: 'PT1M'
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    enableBatchedOperations: true
  }
}

// Topic: bank.ledger.signals
resource bankLedgerSignalsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'bank-ledger-signals'
  properties: {
    maxSizeInMegabytes: 1024
    defaultMessageTimeToLive: 'P14D'
    enablePartitioning: false
    enableBatchedOperations: true
  }
}

resource bankLedgerSignalsSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: bankLedgerSignalsTopic
  name: 'sentinel-engine'
  properties: {
    lockDuration: 'PT1M'
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    enableBatchedOperations: true
  }
}

// Topic: sentinel.decisions
resource sentinelDecisionsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'sentinel-decisions'
  properties: {
    maxSizeInMegabytes: 1024
    defaultMessageTimeToLive: 'P14D'
    enablePartitioning: false
    enableBatchedOperations: true
  }
}

// Topic: sentinel.clearance.commands
resource sentinelClearanceCommandsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'sentinel-clearance-commands'
  properties: {
    maxSizeInMegabytes: 1024
    defaultMessageTimeToLive: 'P14D'
    enablePartitioning: false
    enableBatchedOperations: true
  }
}

// Bank adapter subscriptions with filters
resource fnbAdapterSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: sentinelClearanceCommandsTopic
  name: 'fnb-adapter'
  properties: {
    lockDuration: 'PT1M'
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    enableBatchedOperations: true
  }
}

resource fnbAdapterFilter 'Microsoft.ServiceBus/namespaces/topics/subscriptions/rules@2022-10-01-preview' = {
  parent: fnbAdapterSubscription
  name: 'fnb-filter'
  properties: {
    filterType: 'SqlFilter'
    sqlFilter: {
      sqlExpression: 'bankName = \'fnb\''
    }
  }
}

resource absaAdapterSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: sentinelClearanceCommandsTopic
  name: 'absa-adapter'
  properties: {
    lockDuration: 'PT1M'
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    enableBatchedOperations: true
  }
}

resource absaAdapterFilter 'Microsoft.ServiceBus/namespaces/topics/subscriptions/rules@2022-10-01-preview' = {
  parent: absaAdapterSubscription
  name: 'absa-filter'
  properties: {
    filterType: 'SqlFilter'
    sqlFilter: {
      sqlExpression: 'bankName = \'absa\''
    }
  }
}

resource capitecAdapterSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: sentinelClearanceCommandsTopic
  name: 'capitec-adapter'
  properties: {
    lockDuration: 'PT1M'
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    enableBatchedOperations: true
  }
}

resource capitecAdapterFilter 'Microsoft.ServiceBus/namespaces/topics/subscriptions/rules@2022-10-01-preview' = {
  parent: capitecAdapterSubscription
  name: 'capitec-filter'
  properties: {
    filterType: 'SqlFilter'
    sqlFilter: {
      sqlExpression: 'bankName = \'capitec\''
    }
  }
}

resource nedbankAdapterSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: sentinelClearanceCommandsTopic
  name: 'nedbank-adapter'
  properties: {
    lockDuration: 'PT1M'
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    enableBatchedOperations: true
  }
}

resource nedbankAdapterFilter 'Microsoft.ServiceBus/namespaces/topics/subscriptions/rules@2022-10-01-preview' = {
  parent: nedbankAdapterSubscription
  name: 'nedbank-filter'
  properties: {
    filterType: 'SqlFilter'
    sqlFilter: {
      sqlExpression: 'bankName = \'nedbank\''
    }
  }
}

resource investecAdapterSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: sentinelClearanceCommandsTopic
  name: 'investec-adapter'
  properties: {
    lockDuration: 'PT1M'
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    enableBatchedOperations: true
  }
}

resource investecAdapterFilter 'Microsoft.ServiceBus/namespaces/topics/subscriptions/rules@2022-10-01-preview' = {
  parent: investecAdapterSubscription
  name: 'investec-filter'
  properties: {
    filterType: 'SqlFilter'
    sqlFilter: {
      sqlExpression: 'bankName = \'investec\''
    }
  }
}

// Topic: sentinel.evidence.events
resource sentinelEvidenceEventsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'sentinel-evidence-events'
  properties: {
    maxSizeInMegabytes: 1024
    defaultMessageTimeToLive: 'P14D'
    enablePartitioning: false
    enableBatchedOperations: true
  }
}

// Cosmos DB Containers
resource cosmosAccount 'Microsoft.DocumentDB/databaseAccounts@2023-11-15' existing = {
  name: cosmosAccountName
}

resource cosmosDatabase 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases@2023-11-15' existing = {
  parent: cosmosAccount
  name: 'korenetcosmos'
}

resource decisionsContainer 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2023-11-15' = {
  parent: cosmosDatabase
  name: 'Decisions'
  properties: {
    resource: {
      id: 'Decisions'
      partitionKey: {
        paths: ['/bankName']
        kind: 'Hash'
      }
      indexingPolicy: {
        indexingMode: 'consistent'
        automatic: true
        includedPaths: [
          { path: '/*' }
        ]
        excludedPaths: [
          { path: '/"_etag"/?' }
        ]
      }
      defaultTtl: -1
    }
  }
  tags: tags
}

resource evidenceContainer 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2023-11-15' = {
  parent: cosmosDatabase
  name: 'Evidence'
  properties: {
    resource: {
      id: 'Evidence'
      partitionKey: {
        paths: ['/decisionId']
        kind: 'Hash'
      }
      indexingPolicy: {
        indexingMode: 'consistent'
        automatic: true
        includedPaths: [
          { path: '/*' }
        ]
        excludedPaths: [
          { path: '/"_etag"/?' }
        ]
      }
      defaultTtl: -1
    }
  }
  tags: tags
}

resource merkleRootsContainer 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2023-11-15' = {
  parent: cosmosDatabase
  name: 'EvidenceMerkleRoots'
  properties: {
    resource: {
      id: 'EvidenceMerkleRoots'
      partitionKey: {
        paths: ['/partitionKey']
        kind: 'Hash'
      }
      indexingPolicy: {
        indexingMode: 'consistent'
        automatic: true
        includedPaths: [
          { path: '/*' }
        ]
        excludedPaths: [
          { path: '/"_etag"/?' }
        ]
      }
      defaultTtl: -1
    }
  }
  tags: tags
}

// Blob Storage Container
resource storageAccount 'Microsoft.Storage/storageAccounts@2023-01-01' existing = {
  name: storageAccountName
}

resource blobService 'Microsoft.Storage/storageAccounts/blobServices@2023-01-01' existing = {
  parent: storageAccount
  name: 'default'
}

resource evidenceBlobContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  parent: blobService
  name: 'sentinel-evidence'
  properties: {
    publicAccess: 'None'
    metadata: {
      service: 'sentinel-forceclear'
      version: '7.7.7'
    }
  }
}

// Outputs
output serviceBusNamespace string = serviceBus.name
output bankFundsEventsTopicName string = bankFundsEventsTopic.name
output bankLedgerSignalsTopicName string = bankLedgerSignalsTopic.name
output sentinelDecisionsTopicName string = sentinelDecisionsTopic.name
output sentinelClearanceCommandsTopicName string = sentinelClearanceCommandsTopic.name
output sentinelEvidenceEventsTopicName string = sentinelEvidenceEventsTopic.name
output decisionsContainerName string = decisionsContainer.name
output evidenceContainerName string = evidenceContainer.name
output merkleRootsContainerName string = merkleRootsContainer.name
output evidenceBlobContainerName string = evidenceBlobContainer.name
