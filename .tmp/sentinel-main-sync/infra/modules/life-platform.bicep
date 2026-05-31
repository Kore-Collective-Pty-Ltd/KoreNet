// ─────────────────────────────────────────────────────────────────────────────
// L.I.F.E Platform — Main Bicep Orchestrator
// Deploys all 13 sovereign modules to AKS via the shared life-module template.
// ─────────────────────────────────────────────────────────────────────────────

@description('ACR login server (e.g. korenetprodacr.azurecr.io)')
param acrServer string

@description('Image tag to deploy across all L.I.F.E modules')
param imageTag string = 'latest'

@description('AKS namespace for L.I.F.E workloads')
param namespace string = 'korenet-life'

@description('Default replica count')
param replicaCount int = 2

@description('Environment label')
param environment string = 'production'

// ─── Module image references ─────────────────────────────────────────────────
var images = {
  acb:              '${acrServer}/acb-module:${imageTag}'
  afra:             '${acrServer}/afra-module:${imageTag}'
  gru:              '${acrServer}/gru-module:${imageTag}'
  block07:          '${acrServer}/block07-module:${imageTag}'
  bryan:            '${acrServer}/bryan-module:${imageTag}'
  laura:            '${acrServer}/laura-module:${imageTag}'
  ubi:              '${acrServer}/ubi-module:${imageTag}'
  healthcare:       '${acrServer}/healthcare-module:${imageTag}'
  education:        '${acrServer}/education-module:${imageTag}'
  treaty:           '${acrServer}/treaty-module:${imageTag}'
  sovereignglobal:  '${acrServer}/sovereignglobal-module:${imageTag}'
  lifeorchestrator: '${acrServer}/life-orchestrator:${imageTag}'
}

// ─── ACB — African Clearing Bank ─────────────────────────────────────────────
module acb 'life-module.bicep' = {
  name: 'acb-deploy'
  params: {
    moduleName: 'acb-module'
    namespace: namespace
    acrImage: images.acb
    replicaCount: replicaCount
    environment: environment
    layer: 'L4-settlement'
  }
}

// ─── AFRA — African Resource Authority ───────────────────────────────────────
module afra 'life-module.bicep' = {
  name: 'afra-deploy'
  params: {
    moduleName: 'afra-module'
    namespace: namespace
    acrImage: images.afra
    replicaCount: replicaCount
    environment: environment
    layer: 'L4-settlement'
  }
}

// ─── GRU — Global Reserve Unit ───────────────────────────────────────────────
module gru 'life-module.bicep' = {
  name: 'gru-deploy'
  params: {
    moduleName: 'gru-module'
    namespace: namespace
    acrImage: images.gru
    replicaCount: replicaCount
    environment: environment
    layer: 'L4-settlement'
  }
}

// ─── Block07 — Final Extinguishment Ledger ────────────────────────────────────
module block07 'life-module.bicep' = {
  name: 'block07-deploy'
  params: {
    moduleName: 'block07-module'
    namespace: namespace
    acrImage: images.block07
    replicaCount: replicaCount
    environment: environment
    layer: 'L4-settlement'
  }
}

// ─── BRYAN — Decision + Risk AI ──────────────────────────────────────────────
module bryan 'life-module.bicep' = {
  name: 'bryan-deploy'
  params: {
    moduleName: 'bryan-module'
    namespace: namespace
    acrImage: images.bryan
    replicaCount: replicaCount
    environment: environment
    layer: 'L4-settlement'
    cpuRequest: '200m'
    cpuLimit: '1000m'
    memoryRequest: '256Mi'
    memoryLimit: '1Gi'
  }
}

// ─── LAURA — Automation + Workflow Engine ────────────────────────────────────
module laura 'life-module.bicep' = {
  name: 'laura-deploy'
  params: {
    moduleName: 'laura-module'
    namespace: namespace
    acrImage: images.laura
    replicaCount: replicaCount
    environment: environment
    layer: 'L3-connectivity'
  }
}

// ─── UBI — Universal Basic Income Engine ─────────────────────────────────────
module ubi 'life-module.bicep' = {
  name: 'ubi-deploy'
  params: {
    moduleName: 'ubi-module'
    namespace: namespace
    acrImage: images.ubi
    replicaCount: replicaCount
    environment: environment
    layer: 'L4-settlement'
  }
}

// ─── Healthcare — Sovereign Health Financing ─────────────────────────────────
module healthcare 'life-module.bicep' = {
  name: 'healthcare-deploy'
  params: {
    moduleName: 'healthcare-module'
    namespace: namespace
    acrImage: images.healthcare
    replicaCount: replicaCount
    environment: environment
    layer: 'L4-settlement'
  }
}

// ─── Education — Sovereign Credential Engine ─────────────────────────────────
module education 'life-module.bicep' = {
  name: 'education-deploy'
  params: {
    moduleName: 'education-module'
    namespace: namespace
    acrImage: images.education
    replicaCount: replicaCount
    environment: environment
    layer: 'L4-settlement'
  }
}

// ─── Treaty — Sovereign Treaty Registry ──────────────────────────────────────
module treaty 'life-module.bicep' = {
  name: 'treaty-deploy'
  params: {
    moduleName: 'treaty-module'
    namespace: namespace
    acrImage: images.treaty
    replicaCount: replicaCount
    environment: environment
    layer: 'L4-settlement'
  }
}

// ─── SovereignGlobal — UN/IMF/BIS/WorldBank/CentralBank ──────────────────────
module sovereignglobal 'life-module.bicep' = {
  name: 'sovereignglobal-deploy'
  params: {
    moduleName: 'sovereignglobal-module'
    namespace: namespace
    acrImage: images.sovereignglobal
    replicaCount: replicaCount
    environment: environment
    layer: 'L4-settlement'
  }
}

// ─── LIFE.Orchestrator — Master Lane Router ───────────────────────────────────
module lifeOrchestrator 'life-module.bicep' = {
  name: 'life-orchestrator-deploy'
  params: {
    moduleName: 'life-orchestrator'
    namespace: namespace
    acrImage: images.lifeorchestrator
    replicaCount: replicaCount
    environment: environment
    layer: 'L4-settlement'
    cpuRequest: '200m'
    cpuLimit: '1000m'
    memoryRequest: '256Mi'
    memoryLimit: '1Gi'
  }
}

// ─── Outputs ─────────────────────────────────────────────────────────────────
output acbEndpoint string = acb.outputs.serviceEndpoint
output afraEndpoint string = afra.outputs.serviceEndpoint
output gruEndpoint string = gru.outputs.serviceEndpoint
output block07Endpoint string = block07.outputs.serviceEndpoint
output bryanEndpoint string = bryan.outputs.serviceEndpoint
output lauraEndpoint string = laura.outputs.serviceEndpoint
output ubiEndpoint string = ubi.outputs.serviceEndpoint
output healthcareEndpoint string = healthcare.outputs.serviceEndpoint
output educationEndpoint string = education.outputs.serviceEndpoint
output treatyEndpoint string = treaty.outputs.serviceEndpoint
output sovereignglobalEndpoint string = sovereignglobal.outputs.serviceEndpoint
output lifeOrchestratorEndpoint string = lifeOrchestrator.outputs.serviceEndpoint
