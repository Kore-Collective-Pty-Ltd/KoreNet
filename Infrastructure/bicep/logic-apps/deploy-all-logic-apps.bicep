@description('Deploy all SA Logic Apps')
param location string = resourceGroup().location
param apiBaseUrl string
param serviceBusConnectionString string = ''
param keyVaultName string = 'koreconfigsa'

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

output allLogicApps array = [
  dailySweep.outputs.logicAppId
  backlogSweep.outputs.logicAppId
  bankservIngest.outputs.logicAppId
  complianceSlaWatch.outputs.logicAppId
  postingEscalation.outputs.logicAppId
  evidencePackAuto.outputs.logicAppId
]
