// ─────────────────────────────────────────────────────────────────────────────
// L.I.F.E Sovereign Module — Shared Kubernetes Deployment + Service Template
// Used by all 13 L.I.F.E modules via parameter files.
// ─────────────────────────────────────────────────────────────────────────────

@description('Name of the module (used as resource name, e.g. acb-module)')
param moduleName string

@description('AKS namespace')
param namespace string = 'korenet-life'

@description('Full ACR image reference including tag')
param acrImage string

@description('Container port exposed by the module')
param containerPort int = 8080

@description('Number of replicas')
param replicaCount int = 2

@description('Layer label for the workload (L3-connectivity | L4-settlement)')
param layer string = 'L4-settlement'

@description('Environment label')
param environment string = 'production'

@description('CPU request (millicores)')
param cpuRequest string = '100m'

@description('CPU limit (millicores)')
param cpuLimit string = '500m'

@description('Memory request')
param memoryRequest string = '128Mi'

@description('Memory limit')
param memoryLimit string = '512Mi'

// ─── Kubernetes Deployment ────────────────────────────────────────────────────
resource deployment 'apps/Deployment@v1' = {
  metadata: {
    name: moduleName
    namespace: namespace
    labels: {
      app: moduleName
      layer: layer
      environment: environment
      'managed-by': 'korenet-bicep'
    }
  }
  spec: {
    replicas: replicaCount
    selector: { matchLabels: { app: moduleName } }
    strategy: {
      type: 'RollingUpdate'
      rollingUpdate: { maxSurge: 1, maxUnavailable: 0 }
    }
    template: {
      metadata: {
        labels: {
          app: moduleName
          layer: layer
          environment: environment
        }
      }
      spec: {
        securityContext: {
          runAsNonRoot: true
          runAsUser: 1000
          runAsGroup: 1000
          fsGroup: 1000
        }
        automountServiceAccountToken: false
        containers: [
          {
            name: moduleName
            image: acrImage
            imagePullPolicy: 'Always'
            ports: [ { containerPort: containerPort, protocol: 'TCP' } ]
            securityContext: {
              readOnlyRootFilesystem: true
              allowPrivilegeEscalation: false
              capabilities: { drop: [ 'ALL' ] }
            }
            resources: {
              requests: { cpu: cpuRequest, memory: memoryRequest }
              limits: { cpu: cpuLimit, memory: memoryLimit }
            }
            livenessProbe: {
              httpGet: { path: '/health', port: containerPort }
              initialDelaySeconds: 15
              periodSeconds: 30
              timeoutSeconds: 5
              failureThreshold: 3
            }
            readinessProbe: {
              httpGet: { path: '/health', port: containerPort }
              initialDelaySeconds: 5
              periodSeconds: 10
              timeoutSeconds: 3
              failureThreshold: 3
            }
            env: [
              {
                name: 'ASPNETCORE_ENVIRONMENT'
                value: environment == 'production' ? 'Production' : 'Development'
              }
              {
                name: 'ASPNETCORE_URLS'
                value: 'http://+:${containerPort}'
              }
            ]
            volumeMounts: [
              { name: 'tmp', mountPath: '/tmp' }
              { name: 'logs', mountPath: '/app/logs' }
            ]
          }
        ]
        volumes: [
          { name: 'tmp', emptyDir: {} }
          { name: 'logs', emptyDir: {} }
        ]
      }
    }
  }
}

// ─── Kubernetes Service ───────────────────────────────────────────────────────
resource svc 'core/Service@v1' = {
  metadata: {
    name: moduleName
    namespace: namespace
    labels: {
      app: moduleName
      layer: layer
      environment: environment
    }
  }
  spec: {
    selector: { app: moduleName }
    ports: [
      {
        name: 'http'
        port: 80
        targetPort: containerPort
        protocol: 'TCP'
      }
    ]
    type: 'ClusterIP'
  }
}

// ─── Outputs ─────────────────────────────────────────────────────────────────
output deploymentName string = deployment.metadata.name
output serviceName string = svc.metadata.name
output serviceEndpoint string = 'http://${moduleName}.${namespace}.svc.cluster.local'
