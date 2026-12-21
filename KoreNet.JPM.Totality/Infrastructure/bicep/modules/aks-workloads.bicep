// JPM Totality AKS Workloads Module
// Version: 7.7.7
// Kore Collective Pty Ltd (2020/118214/07)

targetScope = 'resourceGroup'

// Parameters
@description('AKS cluster name')
param aksClusterName string

@description('Container registry name')
param acrName string

@description('Namespace for JPM Totality services')
param namespace string = 'korenet'

@description('Image tag for all services')
param imageTag string = '7.7.7'

@description('Environment')
@allowed(['development', 'staging', 'production'])
param environment string = 'production'

@description('Tags')
param tags object = {}

// Variables
var services = [
  {
    name: 'kore-jpm-gateway-v2'
    replicas: 3
    cpu: '2000m'
    memory: '2Gi'
    port: 8080
    grpcPort: 50051
  }
  {
    name: 'kore-jpm-ledger-oracle'
    replicas: 3
    cpu: '2000m'
    memory: '2Gi'
    port: 8080
    grpcPort: 50051
  }
  {
    name: 'kore-jpm-visibility-godmode'
    replicas: 3
    cpu: '2000m'
    memory: '4Gi'
    port: 8080
    grpcPort: 50051
  }
  {
    name: 'kore-jpm-liquidity-turbine'
    replicas: 3
    cpu: '2000m'
    memory: '2Gi'
    port: 8080
    grpcPort: 50051
  }
  {
    name: 'kore-jpm-simulator-multiverse'
    replicas: 2
    cpu: '4000m'
    memory: '4Gi'
    port: 8080
    grpcPort: 50051
  }
  {
    name: 'kore-jpm-regulator-hologram'
    replicas: 3
    cpu: '2000m'
    memory: '2Gi'
    port: 8080
    grpcPort: 50051
  }
  {
    name: 'kore-jpm-callback-unifier'
    replicas: 3
    cpu: '1000m'
    memory: '1Gi'
    port: 8080
    grpcPort: 50051
  }
]

// Existing Resources
resource aksCluster 'Microsoft.ContainerService/managedClusters@2024-01-01' existing = {
  name: aksClusterName
}

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: acrName
}

// Outputs
output services array = [for service in services: {
  name: service.name
  image: '${acr.properties.loginServer}/korenet/${service.name}:${imageTag}'
  replicas: service.replicas
  resources: {
    cpu: service.cpu
    memory: service.memory
  }
  ports: {
    http: service.port
    grpc: service.grpcPort
  }
}]

output namespace string = namespace
output imageTag string = imageTag
output environment string = environment
