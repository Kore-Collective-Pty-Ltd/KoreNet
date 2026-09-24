// Treasury Transfer Orchestrator Logic App - Bicep Deployment Template
// Version: 7.7.7
// KoreCollective.TreasuryTransfer.Orchestrator

@description('Location for all resources')
param location string = resourceGroup().location

@description('Name of the Logic App')
param logicAppName string = 'korenet-treasury-transfer-orchestrator'

@description('KoreNet API Base URL')
param korenetApiBaseUrl string = 'https://api.korenet.cloud'

@description('Service Bus Connection String')
@secure()
param serviceBusConnectionString string

@description('Service Bus Topic Name')
param serviceBusTopicName string = 'treasury-transfer-results'

@description('Maximum polling attempts')
param maxPollingAttempts int = 60

@description('Polling interval in seconds')
param pollingIntervalSeconds int = 5

@description('Tags for resources')
param tags object = {
  Application: 'KoreNet'
  Component: 'TreasuryTransferOrchestrator'
  Version: '7.7.7'
  Environment: 'Production'
}

// Service Bus API Connection
resource serviceBusConnection 'Microsoft.Web/connections@2016-06-01' = {
  name: 'servicebus-${logicAppName}'
  location: location
  tags: tags
  properties: {
    displayName: 'Service Bus Connection'
    api: {
      id: subscriptionResourceId('Microsoft.Web/locations/managedApis', location, 'servicebus')
    }
    parameterValues: {
      connectionString: serviceBusConnectionString
    }
  }
}

// Logic App
resource logicApp 'Microsoft.Logic/workflows@2019-05-01' = {
  name: logicAppName
  location: location
  tags: tags
  properties: {
    state: 'Enabled'
    definition: {
      '$schema': 'https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#'
      contentVersion: '1.0.0.0'
      parameters: {
        korenetApiBaseUrl: {
          type: 'string'
          defaultValue: korenetApiBaseUrl
        }
        maxPollingAttempts: {
          type: 'int'
          defaultValue: maxPollingAttempts
        }
        pollingIntervalSeconds: {
          type: 'int'
          defaultValue: pollingIntervalSeconds
        }
        '$connections': {
          type: 'object'
          defaultValue: {}
        }
      }
      triggers: {
        manual: {
          type: 'Request'
          kind: 'Http'
          inputs: {
            schema: {
              type: 'object'
              required: [
                'issuingBankName'
                'issuingBankCountry'
                'issuingBankTreasuryAccountRef'
                'amount'
                'currency'
                'beneficiary'
                'referenceLine'
                'complianceTags'
              ]
              properties: {
                issuingBankName: { type: 'string' }
                issuingBankCountry: { type: 'string' }
                issuingBankTreasuryAccountRef: { type: 'string' }
                railPreference: { type: 'string' }
                amount: { type: 'number' }
                currency: { type: 'string' }
                valueDate: { type: 'string' }
                beneficiary: { type: 'object' }
                referenceLine: { type: 'string' }
                suspensiveConditions: { type: 'object' }
                approvals: { type: 'object' }
                complianceTags: { type: 'object' }
                executionProfile: { type: 'string' }
                correlationId: { type: 'string' }
                requestedBy: { type: 'string' }
              }
            }
          }
        }
      }
      actions: {
        Initialize_Variables: {
          type: 'InitializeVariable'
          inputs: {
            variables: [
              { name: 'transferId', type: 'string', value: '' }
              { name: 'pollingCount', type: 'integer', value: 0 }
              { name: 'isCompleted', type: 'boolean', value: false }
              { name: 'finalStatus', type: 'string', value: '' }
            ]
          }
          runAfter: {}
        }
        Validate_Transfer: {
          type: 'Http'
          inputs: {
            method: 'POST'
            uri: '@{parameters(\'korenetApiBaseUrl\')}/api/treasury/transfer/validate'
            headers: { 'Content-Type': 'application/json' }
            body: '@triggerBody()'
          }
          runAfter: { Initialize_Variables: ['Succeeded'] }
        }
        Check_Validation_Result: {
          type: 'If'
          expression: {
            and: [
              { equals: ['@body(\'Validate_Transfer\')?[\'isValid\']', true] }
            ]
          }
          actions: {
            Execute_Transfer: {
              type: 'Http'
              inputs: {
                method: 'POST'
                uri: '@{parameters(\'korenetApiBaseUrl\')}/api/treasury/transfer/execute'
                headers: { 'Content-Type': 'application/json' }
                body: '@triggerBody()'
              }
              runAfter: {}
            }
            Set_TransferId: {
              type: 'SetVariable'
              inputs: {
                name: 'transferId'
                value: '@body(\'Execute_Transfer\')?[\'transferId\']'
              }
              runAfter: { Execute_Transfer: ['Succeeded'] }
            }
            Poll_Status_Loop: {
              type: 'Until'
              expression: '@or(equals(variables(\'isCompleted\'), true), greater(variables(\'pollingCount\'), parameters(\'maxPollingAttempts\')))'
              limit: { count: 120, timeout: 'PT30M' }
              actions: {
                Get_Transfer_Status: {
                  type: 'Http'
                  inputs: {
                    method: 'GET'
                    uri: '@{parameters(\'korenetApiBaseUrl\')}/api/treasury/transfer/@{variables(\'transferId\')}/status'
                  }
                  runAfter: {}
                }
                Check_Status: {
                  type: 'Switch'
                  expression: '@body(\'Get_Transfer_Status\')?[\'status\']'
                  cases: {
                    COMPLETED: {
                      case: 'COMPLETED'
                      actions: {
                        Set_Completed_True: {
                          type: 'SetVariable'
                          inputs: { name: 'isCompleted', value: true }
                        }
                        Set_Final_Status_Completed: {
                          type: 'SetVariable'
                          inputs: { name: 'finalStatus', value: 'COMPLETED' }
                          runAfter: { Set_Completed_True: ['Succeeded'] }
                        }
                      }
                    }
                    FAILED: {
                      case: 'FAILED'
                      actions: {
                        Set_Completed_Failed: {
                          type: 'SetVariable'
                          inputs: { name: 'isCompleted', value: true }
                        }
                        Set_Final_Status_Failed: {
                          type: 'SetVariable'
                          inputs: { name: 'finalStatus', value: 'FAILED' }
                          runAfter: { Set_Completed_Failed: ['Succeeded'] }
                        }
                      }
                    }
                    MANUAL_INTERVENTION_REQUIRED: {
                      case: 'MANUAL_INTERVENTION_REQUIRED'
                      actions: {
                        Set_Completed_Manual: {
                          type: 'SetVariable'
                          inputs: { name: 'isCompleted', value: true }
                        }
                        Set_Final_Status_Manual: {
                          type: 'SetVariable'
                          inputs: { name: 'finalStatus', value: 'MANUAL_INTERVENTION_REQUIRED' }
                          runAfter: { Set_Completed_Manual: ['Succeeded'] }
                        }
                      }
                    }
                  }
                  default: {
                    actions: {
                      Increment_Polling_Count: {
                        type: 'IncrementVariable'
                        inputs: { name: 'pollingCount', value: 1 }
                      }
                      Delay_Before_Next_Poll: {
                        type: 'Wait'
                        inputs: {
                          interval: {
                            count: '@parameters(\'pollingIntervalSeconds\')'
                            unit: 'Second'
                          }
                        }
                        runAfter: { Increment_Polling_Count: ['Succeeded'] }
                      }
                    }
                  }
                  runAfter: { Get_Transfer_Status: ['Succeeded'] }
                }
              }
              runAfter: { Set_TransferId: ['Succeeded'] }
            }
            Build_Summary: {
              type: 'Compose'
              inputs: {
                transferId: '@variables(\'transferId\')'
                status: '@variables(\'finalStatus\')'
                issuingBank: '@triggerBody()?[\'issuingBankName\']'
                beneficiaryBank: '@triggerBody()?[\'beneficiary\']?[\'bankName\']'
                amount: '@triggerBody()?[\'amount\']'
                currency: '@triggerBody()?[\'currency\']'
                executionProfile: '@triggerBody()?[\'executionProfile\']'
                completedAt: '@utcNow()'
                pollingAttempts: '@variables(\'pollingCount\')'
                workflowRunId: '@workflow().run.name'
              }
              runAfter: { Poll_Status_Loop: ['Succeeded'] }
            }
            Send_To_Service_Bus: {
              type: 'ApiConnection'
              inputs: {
                host: {
                  connection: {
                    name: '@parameters(\'$connections\')[\'servicebus\'][\'connectionId\']'
                  }
                }
                method: 'post'
                path: '/@{encodeURIComponent(encodeURIComponent(\'${serviceBusTopicName}\'))}/messages'
                body: {
                  ContentData: '@{base64(outputs(\'Build_Summary\'))}'
                  ContentType: 'application/json'
                  Label: 'TreasuryTransferResult'
                  UserProperties: {
                    transferId: '@variables(\'transferId\')'
                    status: '@variables(\'finalStatus\')'
                  }
                }
              }
              runAfter: { Build_Summary: ['Succeeded'] }
            }
          }
          else: {
            actions: {
              Validation_Failed_Response: {
                type: 'Response'
                kind: 'Http'
                inputs: {
                  statusCode: 400
                  headers: { 'Content-Type': 'application/json' }
                  body: {
                    success: false
                    error: 'Validation failed'
                    validationResult: '@body(\'Validate_Transfer\')'
                  }
                }
              }
            }
          }
          runAfter: { Validate_Transfer: ['Succeeded'] }
        }
        Success_Response: {
          type: 'Response'
          kind: 'Http'
          inputs: {
            statusCode: 200
            headers: { 'Content-Type': 'application/json' }
            body: {
              success: true
              transferId: '@variables(\'transferId\')'
              status: '@variables(\'finalStatus\')'
              summary: '@outputs(\'Build_Summary\')'
            }
          }
          runAfter: { Check_Validation_Result: ['Succeeded'] }
        }
      }
      outputs: {}
    }
    parameters: {
      '$connections': {
        value: {
          servicebus: {
            connectionId: serviceBusConnection.id
            connectionName: serviceBusConnection.name
            id: subscriptionResourceId('Microsoft.Web/locations/managedApis', location, 'servicebus')
          }
        }
      }
    }
  }
}

// Outputs
output logicAppId string = logicApp.id
output logicAppName string = logicApp.name
output logicAppCallbackUrl string = listCallbackUrl('${logicApp.id}/triggers/manual', '2019-05-01').value
output serviceBusConnectionId string = serviceBusConnection.id
