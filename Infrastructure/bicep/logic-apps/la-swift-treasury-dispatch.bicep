@description('LA-Swift-Treasury-Dispatch: HTTP-triggered Logic App to build and send SWIFT MT103 messages, then callback to KoreNet with dispatch status')
param location string = resourceGroup().location
param swiftApiEndpoint string = 'https://api.swift.com'
@secure()
param swiftApiToken string
param korenetCallbackUrl string = 'https://api.korenet.cloud/api/settlement/callback/logicapps'
@secure()
param korenetCallbackToken string

resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: 'korenet-la-identity'
}

resource logicApp 'Microsoft.Logic/workflows@2019-05-01' = {
  name: 'korenet-swift-treasury-dispatch'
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
        SWIFT_API_ENDPOINT: { type: 'String'; defaultValue: swiftApiEndpoint }
        SWIFT_API_TOKEN: { type: 'SecureString' }
        KORENET_CALLBACK_URL: { type: 'String'; defaultValue: korenetCallbackUrl }
        KORENET_CALLBACK_TOKEN: { type: 'SecureString' }
      }
      triggers: {
        manual: {
          type: 'Request'
          kind: 'Http'
          inputs: {
            schema: {
              type: 'object'
              required: [ 'transferId'; 'koreId'; 'accountNumber'; 'swiftBic'; 'amount'; 'currency' ]
              properties: {
                transferId: { type: 'string' }
                koreId: { type: 'string' }
                fromVaultId: { type: 'string' }
                toRecipientCode: { type: 'string' }
                accountHolder: { type: 'string' }
                accountNumber: { type: 'string' }
                routingNumber: { type: 'string' }
                swiftBic: { type: 'string' }
                bankName: { type: 'string' }
                currency: { type: 'string' }
                amount: { type: 'number' }
                reference: { type: 'string' }
                transferType: { type: 'string' }
                signers: { type: 'array' }
                idempotencyKey: { type: 'string' }
                timestamp: { type: 'string' }
              }
            }
          }
        }
      }
      actions: {
        initialize_uetr: {
          type: 'InitializeVariable'
          inputs: {
            variables: [
              { name: 'UETR'; type: 'string'; value: '@{guid()}' }
            ]
          }
          runAfter: {}
        }
        initialize_trn: {
          type: 'InitializeVariable'
          inputs: {
            variables: [
              { name: 'TRN'; type: 'string'; value: '@{concat(\'PAY-\', formatDateTime(utcNow(), \'yyyyMMdd\'), \'-\', substring(guid(), 0, 8))}' }
            ]
          }
          runAfter: { initialize_uetr: [ 'Succeeded' ] }
        }
        build_mt103_message: {
          type: 'Compose'
          inputs: {
            MessageType: 'MT103'
            UETR: '@variables(\'UETR\')'
            TRN: '@variables(\'TRN\')'
            SenderBIC: 'KORENETVXXX'
            ReceiverBIC: '@triggerBody()?[\'swiftBic\']'
            Amount: '@triggerBody()?[\'amount\']'
            Currency: '@triggerBody()?[\'currency\']'
            ValueDate: '@formatDateTime(utcNow(), \'yyyyMMdd\')'
            OrderingCustomer: '@triggerBody()?[\'fromVaultId\']'
            BeneficiaryCustomer: '@triggerBody()?[\'accountHolder\']'
            BeneficiaryAccountNumber: '@triggerBody()?[\'accountNumber\']'
            BeneficiaryRoutingNumber: '@triggerBody()?[\'routingNumber\']'
            BankName: '@triggerBody()?[\'bankName\']'
            RemittanceInformation: '@triggerBody()?[\'reference\']'
            KoreID: '@triggerBody()?[\'koreId\']'
            Field20: '@variables(\'TRN\')'
            Field23B: 'CRED'
            Field32A: '@{formatDateTime(utcNow(), \'yyMMdd\')}@{triggerBody()?[\'currency\']}@{triggerBody()?[\'amount\']}'
            Field50K: '@{triggerBody()?[\'fromVaultId\']}\nKoreNet Treasury Vault'
            Field52A: 'KORENETVXXX\nKoreNet Financial Services'
            Field57A: '@{triggerBody()?[\'swiftBic\']}\n@{triggerBody()?[\'bankName\']}'
            Field59: '@{triggerBody()?[\'accountHolder\']}\nAccount: @{triggerBody()?[\'accountNumber\']}\nRouting: @{triggerBody()?[\'routingNumber\']}'
            Field70: '@{triggerBody()?[\'reference\']}\nKoreID: @{triggerBody()?[\'koreId\']}'
            Field71A: 'OUR'
            Field72: '/ACK/REQUEST ACKNOWLEDGMENT\n/UETR/@{variables(\'UETR\')}\n/TRN/@{variables(\'TRN\')}'
            Block3: {
              Tag108: '@variables(\'UETR\')'
            }
            Timestamp: '@utcNow()'
            IdempotencyKey: '@triggerBody()?[\'idempotencyKey\']'
          }
          runAfter: { initialize_trn: [ 'Succeeded' ] }
        }
        send_mt103_to_swift: {
          type: 'Http'
          inputs: {
            method: 'POST'
            uri: '@{parameters(\'SWIFT_API_ENDPOINT\')}/v1/messages/mt103'
            headers: {
              Authorization: 'Bearer @{parameters(\'SWIFT_API_TOKEN\')}'
              'Content-Type': 'application/json'
              'X-Idempotency-Key': '@triggerBody()?[\'idempotencyKey\']'
            }
            body: '@outputs(\'build_mt103_message\')'
          }
          runAfter: { build_mt103_message: [ 'Succeeded' ] }
        }
        check_swift_response: {
          type: 'If'
          expression: {
            equals: [ '@outputs(\'send_mt103_to_swift\')?[\'statusCode\']'; 200 ]
          }
          actions: {
            callback_success: {
              type: 'Http'
              inputs: {
                method: 'POST'
                uri: '@parameters(\'KORENET_CALLBACK_URL\')'
                headers: {
                  Authorization: 'Bearer @{parameters(\'KORENET_CALLBACK_TOKEN\')}'
                  'Content-Type': 'application/json'
                }
                body: {
                  transferId: '@triggerBody()?[\'transferId\']'
                  koreId: '@triggerBody()?[\'koreId\']'
                  status: 'swift_dispatched'
                  uetr: '@variables(\'UETR\')'
                  trn: '@variables(\'TRN\')'
                  providerReference: '@body(\'send_mt103_to_swift\')?[\'reference\']'
                  swiftResponse: '@body(\'send_mt103_to_swift\')'
                  timestamp: '@utcNow()'
                }
              }
            }
            respond_success: {
              type: 'Response'
              kind: 'Http'
              inputs: {
                statusCode: 200
                headers: { 'Content-Type': 'application/json' }
                body: {
                  success: true
                  transferId: '@triggerBody()?[\'transferId\']'
                  koreId: '@triggerBody()?[\'koreId\']'
                  uetr: '@variables(\'UETR\')'
                  trn: '@variables(\'TRN\')'
                  status: 'swift_dispatched'
                }
              }
              runAfter: { callback_success: [ 'Succeeded' ] }
            }
          }
          else: {
            actions: {
              callback_failure: {
                type: 'Http'
                inputs: {
                  method: 'POST'
                  uri: '@parameters(\'KORENET_CALLBACK_URL\')'
                  headers: {
                    Authorization: 'Bearer @{parameters(\'KORENET_CALLBACK_TOKEN\')}'
                    'Content-Type': 'application/json'
                  }
                  body: {
                    transferId: '@triggerBody()?[\'transferId\']'
                    koreId: '@triggerBody()?[\'koreId\']'
                    status: 'swift_failed'
                    uetr: '@variables(\'UETR\')'
                    trn: '@variables(\'TRN\')'
                    errorMessage: '@body(\'send_mt103_to_swift\')?[\'error\']'
                    errorCode: '@outputs(\'send_mt103_to_swift\')?[\'statusCode\']'
                    timestamp: '@utcNow()'
                  }
                }
              }
              respond_failure: {
                type: 'Response'
                kind: 'Http'
                inputs: {
                  statusCode: 502
                  headers: { 'Content-Type': 'application/json' }
                  body: {
                    success: false
                    transferId: '@triggerBody()?[\'transferId\']'
                    status: 'swift_failed'
                    errorCode: '@outputs(\'send_mt103_to_swift\')?[\'statusCode\']'
                    errorMessage: '@body(\'send_mt103_to_swift\')?[\'error\']'
                  }
                }
                runAfter: { callback_failure: [ 'Succeeded'; 'Failed' ] }
              }
            }
          }
          runAfter: { send_mt103_to_swift: [ 'Succeeded'; 'Failed' ] }
        }
      }
      outputs: {
        uetr: { type: 'String'; value: '@variables(\'UETR\')' }
        trn: { type: 'String'; value: '@variables(\'TRN\')' }
      }
    }
    parameters: {
      SWIFT_API_TOKEN: { value: swiftApiToken }
      KORENET_CALLBACK_TOKEN: { value: korenetCallbackToken }
    }
  }
}

output logicAppId string = logicApp.id
output logicAppName string = logicApp.name
output triggerUrl string = listCallbackUrl('${logicApp.id}/triggers/manual', '2019-05-01').value
