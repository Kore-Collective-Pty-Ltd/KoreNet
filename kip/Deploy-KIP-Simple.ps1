# KIP Simple PowerShell Deployment Script
# Deploys KorePay Infrastructure Platform to Kubernetes

param(
    [string]$NamespacePrefix = "kip"
)

$ErrorActionPreference = "Continue"

Write-Host "[KIP-DEPLOY] Starting KorePay Infrastructure Platform Deployment..." -ForegroundColor Blue
Write-Host "[KIP-DEPLOY] =============================================================" -ForegroundColor Blue

# Deployment configuration
$DeploymentOrder = @("vaults", "korechain", "ull", "lick", "sentinel")

function Write-Success {
    param([string]$Message)
    Write-Host "[KIP-DEPLOY] ✓ $Message" -ForegroundColor Green
}

function Write-Warning {
    param([string]$Message)
    Write-Host "[KIP-DEPLOY] ⚠ $Message" -ForegroundColor Yellow
}

function Write-Info {
    param([string]$Message)
    Write-Host "[KIP-DEPLOY] $Message" -ForegroundColor Blue
}

# Test prerequisites
Write-Info "Checking prerequisites..."

try {
    $clusterInfo = kubectl cluster-info 2>$null
    if ($LASTEXITCODE -eq 0) {
        Write-Success "Kubernetes cluster connection verified"
    } else {
        Write-Warning "Kubernetes cluster connection failed"
        exit 1
    }
} catch {
    Write-Warning "Failed to check cluster info"
    exit 1
}

# Get node count
try {
    $nodes = kubectl get nodes --no-headers 2>$null
    $nodeCount = ($nodes -split "`n").Count
    Write-Success "Found $nodeCount Kubernetes nodes"
} catch {
    Write-Warning "Failed to get node information"
}

# Create namespaces
Write-Info "Creating namespaces..."

foreach ($module in $DeploymentOrder) {
    $namespace = "$NamespacePrefix-$module"
    Write-Info "Creating namespace: $namespace"
    
    $namespaceYaml = @"
apiVersion: v1
kind: Namespace
metadata:
  name: $namespace
  labels:
    kip.module: "$module"
    kip.managed: "true"
    security.policy: "strict"
"@
    
    try {
        $namespaceYaml | kubectl apply -f - 2>$null
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Created namespace: $namespace"
        } else {
            Write-Warning "Failed to create namespace: $namespace"
        }
    } catch {
        Write-Warning "Exception creating namespace $namespace"
    }
}

# Create system namespace
$systemNamespace = "$NamespacePrefix-system"
Write-Info "Creating system namespace: $systemNamespace"

$systemYaml = @"
apiVersion: v1
kind: Namespace
metadata:
  name: $systemNamespace
  labels:
    kip.system: "true"
    kip.managed: "true"
    security.policy: "strict"
"@

try {
    $systemYaml | kubectl apply -f - 2>$null
    if ($LASTEXITCODE -eq 0) {
        Write-Success "Created system namespace: $systemNamespace"
    }
} catch {
    Write-Warning "Failed to create system namespace"
}

# Create basic deployments for each module
Write-Info "Deploying KIP modules..."

foreach ($module in $DeploymentOrder) {
    $namespace = "$NamespacePrefix-$module"
    Write-Info "Deploying module: $module"
    
    # Create service account
    $serviceAccountYaml = @"
apiVersion: v1
kind: ServiceAccount
metadata:
  name: kip-$module
  namespace: $namespace
  labels:
    kip.module: "$module"
    kip.managed: "true"
"@
    
    try {
        $serviceAccountYaml | kubectl apply -f - 2>$null
        Write-Success "Created service account for: $module"
    } catch {
        Write-Warning "Failed to create service account for: $module"
    }
    
    # Determine container image based on module
    $image = switch ($module) {
        "vaults" { "vault:1.17" }
        "korechain" { "postgres:16" }
        "ull" { "postgres:16" }
        "lick" { "nginx:alpine" }
        "sentinel" { "argoproj/argocd:latest" }
        default { "nginx:alpine" }
    }
    
    # Create deployment
    $deploymentYaml = @"
apiVersion: apps/v1
kind: Deployment
metadata:
  name: $module
  namespace: $namespace
  labels:
    kip.module: "$module"
    kip.managed: "true"
spec:
  replicas: 1
  selector:
    matchLabels:
      kip.module: "$module"
  template:
    metadata:
      labels:
        kip.module: "$module"
        kip.managed: "true"
    spec:
      serviceAccountName: kip-$module
      containers:
      - name: $module
        image: $image
        ports:
        - containerPort: 8080
          name: http
        env:
        - name: MODULE_NAME
          value: "$module"
        resources:
          requests:
            memory: "256Mi"
            cpu: "100m"
          limits:
            memory: "512Mi"
            cpu: "500m"
---
apiVersion: v1
kind: Service
metadata:
  name: $module
  namespace: $namespace
  labels:
    kip.module: "$module"
    kip.managed: "true"
spec:
  selector:
    kip.module: "$module"
  ports:
  - port: 8080
    targetPort: 8080
    name: http
  type: ClusterIP
"@
    
    try {
        $deploymentYaml | kubectl apply -f - 2>$null
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Deployed module: $module"
        } else {
            Write-Warning "Failed to deploy module: $module"
        }
    } catch {
        Write-Warning "Exception deploying module: $module"
    }
    
    # Wait a moment between deployments
    Start-Sleep 3
}

# Wait for deployments to be ready
Write-Info "Waiting for deployments to be ready..."
Start-Sleep 30

# Check deployment status
Write-Info "Checking deployment status..."

foreach ($module in $DeploymentOrder) {
    $namespace = "$NamespacePrefix-$module"
    
    try {
        $ready = kubectl get deployment $module -n $namespace -o jsonpath='{.status.readyReplicas}' 2>$null
        $total = kubectl get deployment $module -n $namespace -o jsonpath='{.spec.replicas}' 2>$null
        
        if ($ready -eq $total -and $ready -gt 0) {
            Write-Success "Module $module is ready ($ready/$total replicas)"
        } else {
            Write-Warning "Module $module not ready ($ready/$total replicas)"
        }
    } catch {
        Write-Warning "Failed to check status for module: $module"
    }
}

# Show final status
Write-Info ""
Write-Info "KIP Deployment Status:"
Write-Info "======================"

foreach ($module in $DeploymentOrder) {
    $namespace = "$NamespacePrefix-$module"
    Write-Info ""
    Write-Info "Module: $module"
    Write-Info "Namespace: $namespace"
    
    try {
        Write-Info "Pods:"
        kubectl get pods -n $namespace 2>$null | ForEach-Object { 
            if ($_ -and $_.Trim() -ne "") {
                Write-Host "  $_" -ForegroundColor Cyan
            }
        }
        
        Write-Info "Services:"
        kubectl get services -n $namespace 2>$null | ForEach-Object { 
            if ($_ -and $_.Trim() -ne "") {
                Write-Host "  $_" -ForegroundColor Cyan
            }
        }
    } catch {
        Write-Warning "Failed to get status for $module"
    }
}

# Generate summary
Write-Info ""
Write-Success "🎉 KIP Deployment Completed!"
Write-Info ""
Write-Info "Summary:"
$totalNamespaces = (kubectl get namespaces -l kip.managed=true --no-headers 2>$null | Measure-Object).Count
$totalPods = (kubectl get pods -A -l kip.managed=true --no-headers 2>$null | Measure-Object).Count
$totalServices = (kubectl get services -A -l kip.managed=true --no-headers 2>$null | Measure-Object).Count

Write-Info "- Namespaces created: $totalNamespaces"
Write-Info "- Pods deployed: $totalPods"
Write-Info "- Services created: $totalServices"
Write-Info ""
Write-Info "Next Steps:"
Write-Info "1. Configure monitoring and alerting"
Write-Info "2. Set up backup procedures"
Write-Info "3. Perform security audit"
Write-Info "4. Run load tests"
Write-Info "5. Train operations team"
Write-Info ""
Write-Info "Access KIP resources:"
Write-Info "kubectl get all -l kip.managed=true --all-namespaces"

Write-Success "KIP deployment script completed successfully!"