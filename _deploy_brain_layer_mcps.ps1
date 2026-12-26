# Deploy Brain Layer MCP Servers to Kubernetes
# Creates deployment YAMLs and applies them

$buildTag = "1.0.0-20260719-brain"
$acr = "korenetsacr"
$namespace = "default"
$timestamp = Get-Date -Format "yyyy-MM-ddTHH:mm:ssZ"

$brainServers = @(
    @{
        name = "mcp-memory-server"
        port = 9116
        tier = "HIGH"
        description = "Knowledge Memory Fabric (episodic/semantic/procedural/economic/collective)"
        replicas = 1
        cpu_req = "100m"
        cpu_lim = "1000m"
        mem_req = "256Mi"
        mem_lim = "1Gi"
    },
    @{
        name = "mcp-genesis-server"
        port = 9117
        tier = "HIGH"
        description = "Genesis Block 07 canonical truth anchoring"
        replicas = 1
        cpu_req = "50m"
        cpu_lim = "500m"
        mem_req = "128Mi"
        mem_lim = "512Mi"
    },
    @{
        name = "mcp-economic-brain-server"
        port = 9118
        tier = "HIGH"
        description = "SHADOW-MODE monetary reasoning"
        replicas = 1
        cpu_req = "100m"
        cpu_lim = "1000m"
        mem_req = "256Mi"
        mem_lim = "1Gi"
    },
    @{
        name = "mcp-dream-server"
        port = 9119
        tier = "MEDIUM"
        description = "Recursive vector-memory evolution"
        replicas = 1
        cpu_req = "50m"
        cpu_lim = "500m"
        mem_req = "128Mi"
        mem_lim = "512Mi"
    },
    @{
        name = "mcp-coordinator-server"
        port = 9120
        tier = "HIGH"
        description = "Fleet cognition and task coordination"
        replicas = 1
        cpu_req = "100m"
        cpu_lim = "1000m"
        mem_req = "256Mi"
        mem_lim = "1Gi"
    },
    @{
        name = "mcp-knowledge-graph-server"
        port = 9121
        tier = "MEDIUM"
        description = "Entity/relation graph with recursive traversal"
        replicas = 1
        cpu_req = "100m"
        cpu_lim = "1000m"
        mem_req = "256Mi"
        mem_lim = "1Gi"
    },
    @{
        name = "mcp-presence-server"
        port = 9122
        tier = "MEDIUM"
        description = "Real-time fleet awareness and heartbeats"
        replicas = 1
        cpu_req = "50m"
        cpu_lim = "500m"
        mem_req = "128Mi"
        mem_lim = "512Mi"
    },
    @{
        name = "mcp-intent-server"
        port = 9123
        tier = "MEDIUM"
        description = "Intent modeling and goal decomposition"
        replicas = 1
        cpu_req = "50m"
        cpu_lim = "500m"
        mem_req = "128Mi"
        mem_lim = "512Mi"
    },
    @{
        name = "mcp-sovereign-signing-server"
        port = 9124
        tier = "CRITICAL"
        description = "Quantum-resistant hybrid signing (LICK + Ed25519)"
        replicas = 2
        cpu_req = "100m"
        cpu_lim = "1000m"
        mem_req = "256Mi"
        mem_lim = "1Gi"
    },
    @{
        name = "mcp-simulation-server"
        port = 9125
        tier = "MEDIUM"
        description = "Deterministic counterfactual scenario engine"
        replicas = 1
        cpu_req = "100m"
        cpu_lim = "1000m"
        mem_req = "256Mi"
        mem_lim = "1Gi"
    }
)

Write-Host "=== Deploying Brain Layer MCP Servers ===" -ForegroundColor Cyan
Write-Host ""

$deployDir = "C:\Code\korenetnew\Infrastructure\k8s\brain-layer"
if (!(Test-Path $deployDir)) {
    New-Item -ItemType Directory -Path $deployDir | Out-Null
    Write-Host "Created directory: $deployDir" -ForegroundColor Green
}

foreach ($server in $brainServers) {
    $name = $server.name
    $displayName = $name.Replace("mcp-", "").Replace("-server", "")

    Write-Host "[DEPLOY] $name" -ForegroundColor Green
    Write-Host "  Port: $($server.port) | Tier: $($server.tier) | Replicas: $($server.replicas)" -ForegroundColor Gray

    $fullImage = "$acr.azurecr.io/$name`:$buildTag"

    $yaml = @"
apiVersion: v1
kind: Service
metadata:
  name: $name
  namespace: $namespace
  labels:
    app: $name
    tier: brain-layer
    korenet.cloud/tier: $($server.tier)
  annotations:
    korenet.cloud/description: "$($server.description)"
    korenet.cloud/port: "$($server.port)"
    korenet.cloud/category: "brain-layer-mcp"
spec:
  selector:
    app: $name
  ports:
    - name: http
      port: 8080
      targetPort: 8080
      protocol: TCP
    - name: mcp
      port: $($server.port)
      targetPort: 8080
      protocol: TCP
  type: ClusterIP
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: $name
  namespace: $namespace
  labels:
    app: $name
    tier: brain-layer
    korenet.cloud/tier: $($server.tier)
  annotations:
    korenet.cloud/description: "$($server.description)"
    korenet.cloud/port: "$($server.port)"
    korenet.cloud/category: "brain-layer-mcp"
    autoheal.korenet.cloud/enabled: "true"
    autoheal.korenet.cloud/enabledAt: "$timestamp"
    autoheal.korenet.cloud/enabledBy: "copilot-prime"
spec:
  replicas: $($server.replicas)
  selector:
    matchLabels:
      app: $name
  template:
    metadata:
      labels:
        app: $name
        tier: brain-layer
        korenet.cloud/tier: $($server.tier)
    spec:
      serviceAccountName: korenet-workload-identity
      containers:
      - name: $displayName
        image: $fullImage
        imagePullPolicy: Always
        ports:
        - containerPort: 8080
          name: http
          protocol: TCP
        env:
        - name: NODE_ENV
          value: "production"
        - name: PORT
          value: "8080"
        - name: SERVICE_NAME
          value: "$name"
        - name: KORENET_PG_CONNECTION_STRING
          valueFrom:
            secretKeyRef:
              name: korenet-secrets
              key: KORENET_PG_CONNECTION_STRING
        - name: SERVICE_BUS_NAMESPACE_FQDN
          value: "korenet-servicebus.servicebus.windows.net"
        - name: AZURE_CLIENT_ID
          valueFrom:
            secretKeyRef:
              name: korenet-secrets
              key: AZURE_CLIENT_ID
        - name: AZURE_TENANT_ID
          valueFrom:
            secretKeyRef:
              name: korenet-secrets
              key: AZURE_TENANT_ID
        resources:
          requests:
            cpu: $($server.cpu_req)
            memory: $($server.mem_req)
          limits:
            cpu: $($server.cpu_lim)
            memory: $($server.mem_lim)
        livenessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 15
          periodSeconds: 20
          timeoutSeconds: 5
          failureThreshold: 3
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
          initialDelaySeconds: 10
          periodSeconds: 10
          timeoutSeconds: 5
          failureThreshold: 3
        securityContext:
          allowPrivilegeEscalation: false
          runAsNonRoot: true
          runAsUser: 1000
          capabilities:
            drop:
            - ALL
      securityContext:
        fsGroup: 1000
      restartPolicy: Always
"@

    $yamlPath = "$deployDir\$name-deployment.yaml"
    $yaml | Set-Content $yamlPath -Encoding UTF8
    Write-Host "  ✓ Generated: $yamlPath" -ForegroundColor Green
}

Write-Host ""
Write-Host "=== Applying Deployments ===" -ForegroundColor Cyan
Write-Host ""

$env:PATH = "C:\Users\BryanMaiden\.azure-kubectl;C:\Users\BryanMaiden\.azure-kubelogin;$env:PATH"

$deployCount = 0
foreach ($server in $brainServers) {
    $name = $server.name
    $yamlPath = "$deployDir\$name-deployment.yaml"

    Write-Host "[APPLY] $name" -ForegroundColor Yellow
    kubectl apply -f $yamlPath 2>&1 | Out-Host

    if ($LASTEXITCODE -eq 0) {
        Write-Host "  ✓ Applied successfully" -ForegroundColor Green
        $deployCount++
    } else {
        Write-Host "  ✗ Apply failed" -ForegroundColor Red
    }
    Write-Host ""
}

Write-Host "=== Deployment Summary ===" -ForegroundColor Cyan
Write-Host "Successfully deployed: $deployCount / $($brainServers.Count)" -ForegroundColor Green
Write-Host ""
Write-Host "Waiting 30s for pods to start..." -ForegroundColor Yellow
Start-Sleep -Seconds 30

Write-Host ""
Write-Host "=== Brain Layer Pod Status ===" -ForegroundColor Cyan
kubectl get pods -n $namespace | Select-String "mcp-memory|mcp-genesis|mcp-economic|mcp-dream|mcp-coordinator|mcp-knowledge|mcp-presence|mcp-intent|mcp-sovereign-signing|mcp-simulation"

Write-Host ""
Write-Host "=== Brain Layer Deployment Status ===" -ForegroundColor Cyan
kubectl get deployments -n $namespace | Select-String "mcp-memory|mcp-genesis|mcp-economic|mcp-dream|mcp-coordinator|mcp-knowledge|mcp-presence|mcp-intent|mcp-sovereign-signing|mcp-simulation"

Write-Host ""
Write-Host "Deployment YAMLs saved to: $deployDir" -ForegroundColor Cyan
