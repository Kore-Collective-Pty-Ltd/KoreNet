@description('LA-Sentinel-Escalation: Route sentinel escalation events to enforcement, forensic pack generation, and Teams notifications')
param location string = resourceGroup().location
param sentinelEnforceEndpoint string = 'https://sentinel-enforce.korenet.cloud/api/escalate'
param forensicPackEndpoint string = 'https://forensic.korenet.cloud/api/generate'
param teamsWebhookUrl string
param humanGateEmail string = 'bryan@korenet.cloud'
param serviceBusConnectionId string
param serviceBusApiId string

resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: 'korenet-la-identity'
}

resource logicApp 'Microsoft.Logic/workflows@2019-05-01' = {
  name: 'korenet-sentinel-escalation'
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
        sentinelEnforceEndpoint: { type: 'String'; defaultValue: sentinelEnforceEndpoint }
        forensicPackEndpoint: { type: 'String'; defaultValue: forensicPackEndpoint }
        teamsWebhookUrl: { type: 'String'; defaultValue: teamsWebhookUrl }
        humanGateEmail: { type: 'String'; defaultValue: humanGateEmail }
        '$connections': { type: 'Object'; defaultValue: {} }
      }
      triggers: {
        when_escalation_event_received: {
          type: 'ApiConnection'
          inputs: {
            host: {
              connection: { name: '@parameters("$connections")["servicebus"]["connectionId"]' }
            }
            method: 'get'
            path: '/subscriptions/{subscriptionName}/messages/head'
            queries: {
              queueType: 'Main'
              subscriptionName: 'escalation-handler'
              topicName: 'sentinel-escalation'
            }
          }
          recurrence: { frequency: 'Minute'; interval: 1 }
        }
      }
      actions: {
        parse_escalation_event: {
          type: 'ParseJson'
          inputs: {
            content: '@triggerBody()?[\'ContentData\']'
            schema: {
              type: 'object'
              properties: {
                koreId: { type: 'string' }
                correlationId: { type: 'string' }
                currentTier: { type: 'string' }
                previousTier: { type: 'string' }
                escalationReason: { type: 'string' }
                sourceBank: { type: 'string' }
                amount: { type: 'number' }
                currency: { type: 'string' }
                slaDurationHours: { type: 'number' }
                requiresHumanGate: { type: 'boolean' }
                timestamp: { type: 'string' }
              }
            }
          }
          runAfter: {}
        }
        switch_on_tier: {
          type: 'Switch'
          expression: '@body(\'parse_escalation_event\')?[\'currentTier\']'
          cases: {
            OBSERVATION: {
              case: 'OBSERVATION'
              actions: {
                start_ack_timer: {
                  type: 'Http'
                  inputs: {
                    method: 'POST'
                    uri: '@parameters(\'sentinelEnforceEndpoint\')'
                    headers: { 'Content-Type': 'application/json'; 'x-lick-variant': 'sovereign' }
                    body: {
                      action: 'START_ACK_TIMER'
                      koreId: '@body(\'parse_escalation_event\')?[\'koreId\']'
                      correlationId: '@body(\'parse_escalation_event\')?[\'correlationId\']'
                      tier: 'OBSERVATION'
                      slaHours: 24
                    }
                    authentication: { type: 'ManagedServiceIdentity'; identity: managedIdentity.id }
                  }
                }
              }
            }
            TECHNICAL_NUDGE: {
              case: 'TECHNICAL_NUDGE'
              actions: {
                generate_technical_inquiry_pack: {
                  type: 'Http'
                  inputs: {
                    method: 'POST'
                    uri: '@parameters(\'forensicPackEndpoint\')'
                    headers: { 'Content-Type': 'application/json'; 'x-lick-variant': 'sovereign' }
                    body: {
                      packType: 'TECHNICAL_INQUIRY'
                      koreId: '@body(\'parse_escalation_event\')?[\'koreId\']'
                      correlationId: '@body(\'parse_escalation_event\')?[\'correlationId\']'
                      sourceBank: '@body(\'parse_escalation_event\')?[\'sourceBank\']'
                      tone: 'neutral_technical'
                      slaHours: 48
                    }
                    authentication: { type: 'ManagedServiceIdentity'; identity: managedIdentity.id }
                  }
                }
                notify_ops_light: {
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
                              { type: 'TextBlock'; text: 'Sentinel Escalation - TECHNICAL_NUDGE'; weight: 'bolder'; size: 'medium' }
                              {
                                type: 'FactSet'
                                facts: [
                                  { title: 'KoreID'; value: '@{body(\'parse_escalation_event\')?[\'koreId\']}' }
                                  { title: 'Bank'; value: '@{body(\'parse_escalation_event\')?[\'sourceBank\']}' }
                                  { title: 'Amount'; value: '@{body(\'parse_escalation_event\')?[\'currency\']} @{body(\'parse_escalation_event\')?[\'amount\']}' }
                                ]
                              }
                            ]
                          }
                        }
                      ]
                    }
                  }
                  runAfter: { generate_technical_inquiry_pack: [ 'Succeeded' ] }
                }
              }
            }
            OPERATIONS_ESCALATION: {
              case: 'OPERATIONS_ESCALATION'
              actions: {
                compile_ops_evidence_pack: {
                  type: 'Http'
                  inputs: {
                    method: 'POST'
                    uri: '@parameters(\'forensicPackEndpoint\')'
                    headers: { 'Content-Type': 'application/json'; 'x-lick-variant': 'sovereign' }
                    body: {
                      packType: 'OPS_EVIDENCE'
                      koreId: '@body(\'parse_escalation_event\')?[\'koreId\']'
                      correlationId: '@body(\'parse_escalation_event\')?[\'correlationId\']'
                      sourceBank: '@body(\'parse_escalation_event\')?[\'sourceBank\']'
                      requestBlockClassification: true
                      slaHours: 72
                    }
                    authentication: { type: 'ManagedServiceIdentity'; identity: managedIdentity.id }
                  }
                }
                notify_ops_escalation: {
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
                              { type: 'TextBlock'; text: 'Sentinel Escalation - OPERATIONS_ESCALATION'; weight: 'bolder'; size: 'medium'; color: 'warning' }
                              {
                                type: 'FactSet'
                                facts: [
                                  { title: 'KoreID'; value: '@{body(\'parse_escalation_event\')?[\'koreId\']}' }
                                  { title: 'Bank'; value: '@{body(\'parse_escalation_event\')?[\'sourceBank\']}' }
                                  { title: 'Amount'; value: '@{body(\'parse_escalation_event\')?[\'currency\']} @{body(\'parse_escalation_event\')?[\'amount\']}' }
                                  { title: 'SLA Duration'; value: '@{body(\'parse_escalation_event\')?[\'slaDurationHours\']} hours' }
                                ]
                              }
                            ]
                          }
                        }
                      ]
                    }
                  }
                  runAfter: { compile_ops_evidence_pack: [ 'Succeeded' ] }
                }
              }
            }
            COMPLIANCE_NOTICE: {
              case: 'COMPLIANCE_NOTICE'
              actions: {
                generate_compliance_notice: {
                  type: 'Http'
                  inputs: {
                    method: 'POST'
                    uri: '@parameters(\'forensicPackEndpoint\')'
                    headers: { 'Content-Type': 'application/json'; 'x-lick-variant': 'sovereign' }
                    body: {
                      packType: 'COMPLIANCE_NOTICE'
                      koreId: '@body(\'parse_escalation_event\')?[\'koreId\']'
                      correlationId: '@body(\'parse_escalation_event\')?[\'correlationId\']'
                      sourceBank: '@body(\'parse_escalation_event\')?[\'sourceBank\']'
                      tone: 'formal_record'
                      logForAudit: true
                      slaHours: 120
                    }
                    authentication: { type: 'ManagedServiceIdentity'; identity: managedIdentity.id }
                  }
                }
                notify_compliance_channel: {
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
                              { type: 'TextBlock'; text: 'Sentinel Escalation - COMPLIANCE_NOTICE'; weight: 'bolder'; size: 'medium'; color: 'warning' }
                              {
                                type: 'FactSet'
                                facts: [
                                  { title: 'KoreID'; value: '@{body(\'parse_escalation_event\')?[\'koreId\']}' }
                                  { title: 'Bank'; value: '@{body(\'parse_escalation_event\')?[\'sourceBank\']}' }
                                  { title: 'Amount'; value: '@{body(\'parse_escalation_event\')?[\'currency\']} @{body(\'parse_escalation_event\')?[\'amount\']}' }
                                ]
                              }
                            ]
                          }
                        }
                      ]
                    }
                  }
                  runAfter: { generate_compliance_notice: [ 'Succeeded' ] }
                }
              }
            }
            EXECUTIVE_NOTICE: {
              case: 'EXECUTIVE_NOTICE'
              actions: {
                generate_executive_brief: {
                  type: 'Http'
                  inputs: {
                    method: 'POST'
                    uri: '@parameters(\'forensicPackEndpoint\')'
                    headers: { 'Content-Type': 'application/json'; 'x-lick-variant': 'sovereign' }
                    body: {
                      packType: 'EXECUTIVE_BRIEF'
                      koreId: '@body(\'parse_escalation_event\')?[\'koreId\']'
                      correlationId: '@body(\'parse_escalation_event\')?[\'correlationId\']'
                      sourceBank: '@body(\'parse_escalation_event\')?[\'sourceBank\']'
                      tone: 'executive_factual'
                      slaHours: 168
                    }
                    authentication: { type: 'ManagedServiceIdentity'; identity: managedIdentity.id }
                  }
                }
                notify_executive_channel: {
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
                              { type: 'TextBlock'; text: 'URGENT: Sentinel Escalation - EXECUTIVE_NOTICE'; weight: 'bolder'; size: 'medium'; color: 'attention' }
                              {
                                type: 'FactSet'
                                facts: [
                                  { title: 'KoreID'; value: '@{body(\'parse_escalation_event\')?[\'koreId\']}' }
                                  { title: 'Bank'; value: '@{body(\'parse_escalation_event\')?[\'sourceBank\']}' }
                                  { title: 'Amount'; value: '@{body(\'parse_escalation_event\')?[\'currency\']} @{body(\'parse_escalation_event\')?[\'amount\']}' }
                                  { title: 'SLA Duration'; value: '@{body(\'parse_escalation_event\')?[\'slaDurationHours\']} hours' }
                                  { title: 'Escalation Reason'; value: '@{body(\'parse_escalation_event\')?[\'escalationReason\']}' }
                                ]
                              }
                            ]
                          }
                        }
                      ]
                    }
                  }
                  runAfter: { generate_executive_brief: [ 'Succeeded' ] }
                }
              }
            }
            REGULATORY_READINESS: {
              case: 'REGULATORY_READINESS'
              actions: {
                check_human_gate: {
                  type: 'If'
                  expression: {
                    equals: [ '@body(\'parse_escalation_event\')?[\'requiresHumanGate\']'; true ]
                  }
                  actions: {
                    send_human_gate_approval_request: {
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
                                  { type: 'TextBlock'; text: 'CRITICAL: HUMAN GATE REQUIRED'; weight: 'bolder'; size: 'medium'; color: 'attention' }
                                  {
                                    type: 'FactSet'
                                    facts: [
                                      { title: 'Tier'; value: 'REGULATORY_READINESS' }
                                      { title: 'KoreID'; value: '@{body(\'parse_escalation_event\')?[\'koreId\']}' }
                                      { title: 'Bank'; value: '@{body(\'parse_escalation_event\')?[\'sourceBank\']}' }
                                      { title: 'Amount'; value: '@{body(\'parse_escalation_event\')?[\'currency\']} @{body(\'parse_escalation_event\')?[\'amount\']}' }
                                      { title: 'Required Actor'; value: humanGateEmail }
                                      { title: 'Action'; value: 'Approve regulatory pack submission' }
                                    ]
                                  }
                                ]
                              }
                            }
                          ]
                        }
                      }
                    }
                    assemble_regulatory_pack: {
                      type: 'Http'
                      inputs: {
                        method: 'POST'
                        uri: '@parameters(\'forensicPackEndpoint\')'
                        headers: { 'Content-Type': 'application/json'; 'x-lick-variant': 'sovereign' }
                        body: {
                          packType: 'REGULATORY_SUBMISSION'
                          koreId: '@body(\'parse_escalation_event\')?[\'koreId\']'
                          correlationId: '@body(\'parse_escalation_event\')?[\'correlationId\']'
                          sourceBank: '@body(\'parse_escalation_event\')?[\'sourceBank\']'
                          freezeReplayActions: true
                          awaitingHumanAck: true
                          supportedRegulators: [ 'SARB'; 'FED'; 'ECB'; 'FCA'; 'BIS' ]
                        }
                        authentication: { type: 'ManagedServiceIdentity'; identity: managedIdentity.id }
                      }
                      runAfter: { send_human_gate_approval_request: [ 'Succeeded' ] }
                    }
                  }
                  else: {
                    actions: {
                      log_missing_human_gate: {
                        type: 'Compose'
                        inputs: {
                          error: 'REGULATORY_READINESS tier requires human gate approval'
                          koreId: '@body(\'parse_escalation_event\')?[\'koreId\']'
                        }
                      }
                    }
                  }
                }
              }
            }
          }
          default: {
            actions: {
              log_unknown_tier: {
                type: 'Compose'
                inputs: {
                  warning: 'Unknown escalation tier received'
                  tier: '@body(\'parse_escalation_event\')?[\'currentTier\']'
                  koreId: '@body(\'parse_escalation_event\')?[\'koreId\']'
                }
              }
            }
          }
          runAfter: { parse_escalation_event: [ 'Succeeded' ] }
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
              subscriptionName: 'escalation-handler'
              topicName: 'sentinel-escalation'
            }
          }
          runAfter: { switch_on_tier: [ 'Succeeded'; 'Failed'; 'Skipped' ] }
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
