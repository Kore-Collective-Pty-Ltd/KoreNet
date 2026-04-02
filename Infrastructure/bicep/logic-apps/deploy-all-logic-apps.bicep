@description('Deploy all KoreNet Logic Apps — SA remediation, sentinel triggers, regulator pack, and SWIFT dispatch')
param location string = resourceGroup().location
param apiBaseUrl string
param serviceBusConnectionString string = ''
param keyVaultName string = 'koreconfigsa'

// Sentinel / enforcement endpoints
param sentinelEnforceEndpoint string = 'https://sentinel-enforce.korenet.cloud/api/escalate'
param forensicPackEndpoint string = 'https://forensic.korenet.cloud/api/generate'
param treasuryAssertEndpoint string = 'https://treasury-assert.korenet.cloud/api/assert'
param teamsWebhookUrl string = ''
param humanGateEmail string = 'bryan@korenet.cloud'

// SWIFT dispatch secrets (passed from Key Vault references at deploy time)
@secure()
param swiftApiToken string = ''
@secure()
param korenetCallbackToken string = ''
param swiftApiEndpoint string = 'https://api.swift.com'
param korenetCallbackUrl string = 'https://api.korenet.cloud/api/settlement/callback/logicapps'

// ── SA Remediation Logic Apps ─────────────────────────────────────────────────

module dailySweep 'la-sa-daily-sweep.bicep' = {
  name: 'deploy-la-sa-daily-sweep'
  params: { location: location; apiBaseUrl: apiBaseUrl }
}

module backlogSweep 'la-sa-backlog-sweep.bicep' = {
  name: 'deploy-la-sa-backlog-sweep'
  params: { location: location; apiBaseUrl: apiBaseUrl }
}

module bankservIngest 'la-sa-bankserv-event-ingest.bicep' = {
  name: 'deploy-la-sa-bankserv-event-ingest'
  params: { location: location; apiBaseUrl: apiBaseUrl; serviceBusConnectionString: serviceBusConnectionString }
}

module complianceSlaWatch 'la-sa-compliance-sla-watch.bicep' = {
  name: 'deploy-la-sa-compliance-sla-watch'
  params: { location: location; apiBaseUrl: apiBaseUrl }
}

module postingEscalation 'la-sa-posting-escalation.bicep' = {
  name: 'deploy-la-sa-posting-escalation'
  params: { location: location; apiBaseUrl: apiBaseUrl }
}

module evidencePackAuto 'la-sa-evidencepack-auto.bicep' = {
  name: 'deploy-la-sa-evidencepack-auto'
  params: { location: location; apiBaseUrl: apiBaseUrl }
}

// ── Sentinel / Event Logic Apps ───────────────────────────────────────────────

module sentinelEscalation 'la-sentinel-escalation.bicep' = {
  name: 'deploy-la-sentinel-escalation'
  params: {
    location: location
    sentinelEnforceEndpoint: sentinelEnforceEndpoint
    forensicPackEndpoint: forensicPackEndpoint
    teamsWebhookUrl: teamsWebhookUrl
    humanGateEmail: humanGateEmail
  }
}

module ledgerEventTrigger 'la-ledger-event-trigger.bicep' = {
  name: 'deploy-la-ledger-event-trigger'
  params: {
    location: location
    sentinelEnforceEndpoint: sentinelEnforceEndpoint
    forensicPackEndpoint: forensicPackEndpoint
    treasuryAssertEndpoint: treasuryAssertEndpoint
  }
}

module regulatorPack 'la-regulator-pack.bicep' = {
  name: 'deploy-la-regulator-pack'
  params: {
    location: location
    forensicPackEndpoint: forensicPackEndpoint
    teamsWebhookUrl: teamsWebhookUrl
  }
}

module swiftTreasuryDispatch 'la-swift-treasury-dispatch.bicep' = {
  name: 'deploy-la-swift-treasury-dispatch'
  params: {
    location: location
    swiftApiEndpoint: swiftApiEndpoint
    swiftApiToken: swiftApiToken
    korenetCallbackUrl: korenetCallbackUrl
    korenetCallbackToken: korenetCallbackToken
  }
}

// ── Outputs ───────────────────────────────────────────────────────────────────

output allLogicApps array = [
  dailySweep.outputs.logicAppId
  backlogSweep.outputs.logicAppId
  bankservIngest.outputs.logicAppId
  complianceSlaWatch.outputs.logicAppId
  postingEscalation.outputs.logicAppId
  evidencePackAuto.outputs.logicAppId
  sentinelEscalation.outputs.logicAppId
  ledgerEventTrigger.outputs.logicAppId
  regulatorPack.outputs.logicAppId
  swiftTreasuryDispatch.outputs.logicAppId
]

output swiftDispatchTriggerUrl string = swiftTreasuryDispatch.outputs.triggerUrl
