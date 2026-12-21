@description('LA-Regulator-Pack: Generate and store regulator evidence packs triggered by Service Bus, with Teams notification on completion')
param location string = resourceGroup().location
param forensicPackEndpoint string = 'https://forensic.korenet.cloud/api/generate'
param teamsWebhookUrl string
param blobContainerName string = 'korenetprod'
param serviceBusConnectionId string
param serviceBusApiId string

resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: 'korenet-la-identity'
}

resource logicApp 'Microsoft.Logic/workflows@2019-05-01' = {
  name: 'korenet-regulator-pack'
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${managedIdentity.id}': {}
    }
  }
  properties: {
    state: 'Enabled'
    definition: {
      '$schema': 'https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#'
      contentVersion: '1.0.0.0'
      parameters: {
        forensicPackEndpoint: { type: 'String'; defaultValue: forensicPackEndpoint }
        teamsWebhookUrl: { type: 'String'; defaultValue: teamsWebhookUrl }
        blobContainerName: { type: 'String'; defaultValue: blobContainerName }
        '$connections': { type: 'Object'; defaultValue: {} }
      }
      triggers: {
        when_regulator_pack_requested: {
          type: 'ApiConnection'
          inputs: {
            host: {
              connection: { name: '@parameters("$connections")["servicebus"]["connectionId"]' }
            }
            method: 'get'
            path: '/subscriptions/{subscriptionName}/messages/head'
            queries: {
              queueType: 'Main'
              subscriptionName: 'pack-generator'
              topicName: 'regulator-pack-requests'
            }
          }
          recurrence: { frequency: 'Minute'; interval: 5 }
        }
      }
      actions: {
        parse_pack_request: {
          type: 'ParseJson'
          inputs: {
            content: '@triggerBody()?[\'ContentData\']'
            schema: {
              type: 'object'
              properties: {
                koreId: { type: 'string' }
                correlationId: { type: 'string' }
                packType: { type: 'string' }
                targetRegulator: { type: 'string' }
                sourceBank: { type: 'string' }
                amount: { type: 'number' }
                currency: { type: 'string' }
                incidentSummary: { type: 'string' }
                requestedBy: { type: 'string' }
                timestamp: { type: 'string' }
              }
            }
          }
          runAfter: {}
        }
        generate_regulator_pack: {
          type: 'Http'
          inputs: {
            method: 'POST'
            uri: '@parameters(\'forensicPackEndpoint\')'
            headers: { 'Content-Type': 'application/json'; 'x-lick-variant': 'sovereign' }
            body: {
              koreId: '@body(\'parse_pack_request\')?[\'koreId\']'
              correlationId: '@body(\'parse_pack_request\')?[\'correlationId\']'
              packType: '@body(\'parse_pack_request\')?[\'packType\']'
              targetRegulator: '@body(\'parse_pack_request\')?[\'targetRegulator\']'
              sourceBank: '@body(\'parse_pack_request\')?[\'sourceBank\']'
              amount: '@body(\'parse_pack_request\')?[\'amount\']'
              currency: '@body(\'parse_pack_request\')?[\'currency\']'
              incidentSummary: '@body(\'parse_pack_request\')?[\'incidentSummary\']'
              sections: {
                executiveSummary: true
                transactionTimeline: true
                suppressionEvidence: true
                bankObligations: true
                legalAnnex: true
              }
              digitalNotarization: {
                enabled: true
                signatories: [
                  'BW Maiden Governor'
                  'Kore Society Sovereign DAO Cooperative'
                  'General Benjii'
                  'Notary Public'
                ]
              }
              blockchainAnchoring: {
                enabled: true
                network: 'KoreChain'
                hashAlgorithm: 'SHA256'
              }
              outputFormat: 'PDF'
              letterhead: {
                template: 'korecollective'
                registrationNumber: '2020/118214/07'
              }
              timestamp: '@utcNow()'
            }
            authentication: { type: 'ManagedServiceIdentity'; identity: managedIdentity.id }
          }
          runAfter: { parse_pack_request: [ 'Succeeded' ] }
        }
        store_pack_to_blob: {
          type: 'ApiConnection'
          inputs: {
            host: {
              connection: { name: '@parameters("$connections")["azureblob"]["connectionId"]' }
            }
            method: 'post'
            path: '/v2/datasets/@{encodeURIComponent(\'@{parameters(\'\'blobContainerName\'\')}\'')}/files'
            queries: {
              folderPath: '/regulator-packs/@{body(\'parse_pack_request\')?[\'targetRegulator\']}/@{formatDateTime(utcNow(), \'yyyy-MM\')}'
              name: '@{body(\'parse_pack_request\')?[\'koreId\']}_@{body(\'parse_pack_request\')?[\'packType\']}.pdf'
              queryParametersSingleEncoded: true
            }
            body: '@body(\'generate_regulator_pack\')?[\'pdfContent\']'
          }
          runAfter: { generate_regulator_pack: [ 'Succeeded' ] }
        }
        notify_pack_generated: {
          type: 'Http'
          inputs: {
            method: 'POST'
            uri: '@parameters(\'teamsWebhookUrl\')'
            headers: { 'Content-Type': 'application/json' }
            body: {
              type: 'message'
              attachments: [
                {
                  contentType: 'application/vnd.microsoft.card.adaptive'
                  content: {
                    type: 'AdaptiveCard'
                    version: '1.4'
                    body: [
                      { type: 'TextBlock'; text: 'Regulator Pack Generated'; weight: 'bolder'; size: 'medium' }
                      {
                        type: 'FactSet'
                        facts: [
                          { title: 'KoreID'; value: '@{body(\'parse_pack_request\')?[\'koreId\']}' }
                          { title: 'Regulator'; value: '@{body(\'parse_pack_request\')?[\'targetRegulator\']}' }
                          { title: 'Bank'; value: '@{body(\'parse_pack_request\')?[\'sourceBank\']}' }
                          { title: 'Pack Type'; value: '@{body(\'parse_pack_request\')?[\'packType\']}' }
                          { title: 'Amount'; value: '@{body(\'parse_pack_request\')?[\'currency\']} @{body(\'parse_pack_request\')?[\'amount\']}' }
                          { title: 'Requested By'; value: '@{body(\'parse_pack_request\')?[\'requestedBy\']}' }
                        ]
                      }
                    ]
                  }
                }
              ]
            }
          }
          runAfter: { store_pack_to_blob: [ 'Succeeded' ] }
        }
        log_pack_generation: {
          type: 'Compose'
          inputs: {
            status: 'generated'
            koreId: '@body(\'parse_pack_request\')?[\'koreId\']'
            correlationId: '@body(\'parse_pack_request\')?[\'correlationId\']'
            targetRegulator: '@body(\'parse_pack_request\')?[\'targetRegulator\']'
            packType: '@body(\'parse_pack_request\')?[\'packType\']'
            generatedAt: '@utcNow()'
            storagePath: '/regulator-packs/@{body(\'parse_pack_request\')?[\'targetRegulator\']}/@{formatDateTime(utcNow(), \'yyyy-MM\')}/@{body(\'parse_pack_request\')?[\'koreId\']}_@{body(\'parse_pack_request\')?[\'packType\']}.pdf'
          }
          runAfter: { notify_pack_generated: [ 'Succeeded' ] }
        }
        complete_message: {
          type: 'ApiConnection'
          inputs: {
            host: {
              connection: { name: '@parameters("$connections")["servicebus"]["connectionId"]' }
            }
            method: 'delete'
            path: '/subscriptions/{subscriptionName}/messages/complete'
            queries: {
              lockToken: '@triggerBody()?[\'LockToken\']'
              subscriptionName: 'pack-generator'
              topicName: 'regulator-pack-requests'
            }
          }
          runAfter: { log_pack_generation: [ 'Succeeded'; 'Failed' ] }
        }
      }
    }
    parameters: {
      '$connections': {
        value: {
          servicebus: {
            connectionId: serviceBusConnectionId
            connectionName: 'korenet-servicebus-connection'
            id: serviceBusApiId
          }
        }
      }
    }
  }
}

output logicAppId string = logicApp.id
output logicAppName string = logicApp.name
