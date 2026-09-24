@description('AKS namespace to deploy into')
param namespace string = 'korenet-life'

@description('ACR image reference for ACB.Module')
param acrImage string

@description('Container port')
param containerPort int = 8080

@description('Replica count')
param replicaCount int = 2

@description('Environment tag')
param environmentTag string = 'production'

resource acbDeployment 'apps/Deployment@v1' = {
  metadata: {
    name: 'acb-module'
    namespace: namespace
    labels: {
      app: 'acb-module'
      layer: 'L4-settlement'
      environment: environmentTag
    }
  }
  spec: {
    replicas: replicaCount
    selector: { matchLabels: { app: 'acb-module' } }
    template: {
      metadata: { labels: { app: 'acb-module' } }
      spec: {
        securityContext: {
          runAsNonRoot: true
          runAsUser: 1000
        }
        containers: [
          {
            name: 'acb-module'
            image: acrImage
            ports: [ { containerPort: containerPort } ]
            securityContext: {
              readOnlyRootFilesystem: true
              allowPrivilegeEscalation: false
            }
            resources: {
              requests: { cpu: '100m', memory: '128Mi' }
              limits: { cpu: '500m', memory: '512Mi' }
            }
            livenessProbe: {
              httpGet: { path: '/health', port: containerPort }
              initialDelaySeconds: 10
              periodSeconds: 30
            }
            readinessProbe: {
              httpGet: { path: '/health', port: containerPort }
              initialDelaySeconds: 5
              periodSeconds: 10
            }
          }
        ]
      }
    }
  }
}

resource acbService 'core/Service@v1' = {
  metadata: { name: 'acb-module', namespace: namespace }
  spec: {
    selector: { app: 'acb-module' }
    ports: [ { port: 80, targetPort: containerPort } ]
    type: 'ClusterIP'
  }
}
