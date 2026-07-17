#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Deploy KoreNet Transaction Processor v7.7.7 to Production
.DESCRIPTION
    Comprehensive deployment script for KoreNet Transaction Processor v7.7.7
    Includes pre-flight checks, Kubernetes manifest generation, health monitoring, and rollback capabilities
.PARAMETER Environment
    Target environment (default: production)
.PARAMETER DryRun
    Perform a dry run without actually deploying (default: false)
.EXAMPLE
    .\deploy-transaction-processor-v7.7.7.ps1 -Environment production
    .\deploy-transaction-processor-v7.7.7.ps1 -Environment production -DryRun
#>

param(
    [Parameter(Mandatory=$false)]
    [ValidateSet("production", "staging", "development")]
    [string]$Environment = "production",
    
    [Parameter(Mandatory=$false)]
    [switch]$DryRun = $false
)

# Set strict mode for better error handling
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# Script configuration
$VERSION = "7.7.7"
$DEPLOYMENT_ID = "korenet-txp-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
$LOG_FILE = "deployment-$DEPLOYMENT_ID.log"

# Environment-specific configuration
$KORENET_NAMESPACE = "korenet-$Environment"
$KORENET_IMAGE = "korenet/transaction-processor:$VERSION"
$KORENET_REPLICAS = if ($Environment -eq "production") { 3 } else { 1 }
$KORENET_PORT = 8080
$KORENET_HEALTH_PORT = 8081

# Load environment variables from .env file
$envFile = ".env.$Environment"
if (Test-Path $envFile) {
    Get-Content $envFile | ForEach-Object {
        if ($_ -match '^([^#][^=]+)=(.*)$') {
            $key = $matches[1].Trim()
            $value = $matches[2].Trim()
            [Environment]::SetEnvironmentVariable($key, $value, "Process")
        }
    }
}

# Get environment variables
$KORENET_API_ENDPOINT = $env:KORENET_API_ENDPOINT
$KORENET_VAULT_ENDPOINT = $env:KORENET_VAULT_ENDPOINT  
$KORENET_LEDGER_ENDPOINT = $env:KORENET_LEDGER_ENDPOINT

# Utility functions
function Write-ColorOutput {
    param([string]$Message, [string]$Color = "White")
    Write-Host $Message -ForegroundColor $Color
}

function Write-Success { param([string]$Message) Write-ColorOutput "✅ $Message" "Green" }
function Write-Warning { param([string]$Message) Write-ColorOutput "⚠️  $Message" "Yellow" }
function Write-Error { param([string]$Message) Write-ColorOutput "❌ $Message" "Red" }
function Write-Info { param([string]$Message) Write-ColorOutput "ℹ️  $Message" "Cyan" }
function Write-Step { param([string]$Message) Write-ColorOutput "🔄 $Message" "Blue" }
function Write-Header { param([string]$Title) Write-ColorOutput "`n=== $Title ===" "Magenta" }

function Write-Log {
    param([string]$Message)
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $logEntry = "[$timestamp] $Message"
    Add-Content -Path $LOG_FILE -Value $logEntry
    Write-Verbose $logEntry
}

# Pre-flight checks
function Test-Prerequisites {
    Write-Header "Pre-flight Checks"
    
    $checks = @()
    
    # Check kubectl
    try {
        $kubectlVersion = kubectl version --client --short 2>$null
        if ($LASTEXITCODE -eq 0) {
            Write-Success "kubectl is available: $kubectlVersion"
            $checks += $true
        } else {
            Write-Error "kubectl is not available"
            $checks += $false
        }
    } catch {
        Write-Error "kubectl check failed: $_"
        $checks += $false
    }
    
    # Check Docker
    try {
        $dockerVersion = docker version --format '{{.Client.Version}}' 2>$null
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Docker is available: v$dockerVersion"
            $checks += $true
        } else {
            Write-Error "Docker is not available"
            $checks += $false
        }
    } catch {
        Write-Error "Docker check failed: $_"
        $checks += $false
    }
    
    # Check Kubernetes cluster connectivity
    try {
        $clusterInfo = kubectl cluster-info --request-timeout=10s 2>$null
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Kubernetes cluster is accessible"
            $checks += $true
        } else {
            Write-Error "Cannot connect to Kubernetes cluster"
            $checks += $false
        }
    } catch {
        Write-Error "Kubernetes connectivity check failed: $_"
        $checks += $false
    }
    
    # Check environment file
    if (Test-Path $envFile) {
        Write-Success "Environment file found: $envFile"
        $checks += $true
    } else {
        Write-Error "Environment file not found: $envFile"
        $checks += $false
    }
    
    # Check required environment variables
    $requiredVars = @("KORENET_API_ENDPOINT", "KORENET_VAULT_ENDPOINT", "KORENET_LEDGER_ENDPOINT")
    $envChecksPassed = $true
    foreach ($var in $requiredVars) {
        $value = [Environment]::GetEnvironmentVariable($var, "Process")
        if ([string]::IsNullOrEmpty($value)) {
            Write-Error "Required environment variable not set: $var"
            $envChecksPassed = $false
        } else {
            Write-Success "Environment variable set: $var"
        }
    }
    $checks += $envChecksPassed
    
    $allChecksPassed = -not ($checks -contains $false)
    
    if ($allChecksPassed) {
        Write-Success "All pre-flight checks passed"
        Write-Log "Pre-flight checks completed successfully"
    } else {
        Write-Error "Some pre-flight checks failed"
        Write-Log "Pre-flight checks failed"
    }
    
    return $allChecksPassed
}

# Generate Kubernetes manifests
function New-KubernetesManifests {
    Write-Header "Creating Kubernetes Manifests"
    
    Write-Step "Generating Kubernetes manifests for $VERSION..."
    
    # Create the combined manifest file by building it with string concatenation
    $manifestContent = "# KoreNet Transaction Processor v$VERSION Deployment Manifests`n"
    $manifestContent += "# Generated: $(Get-Date -Format "yyyy-MM-dd HH:mm:ss")`n"
    $manifestContent += "# Environment: $Environment`n"
    $manifestContent += "# Deployment ID: $DEPLOYMENT_ID`n`n"
    
    $manifestContent += @"
---
apiVersion: v1
kind: Namespace
metadata:
  name: $KORENET_NAMESPACE
  labels:
    app: korenet-transaction-processor
    version: $VERSION
    environment: $Environment

---
apiVersion: v1
kind: ConfigMap
metadata:
  name: korenet-transaction-processor-config
  namespace: $KORENET_NAMESPACE
data:
  KORENET_VERSION: "$VERSION"
  KORENET_ENVIRONMENT: "$Environment"
  KORENET_API_ENDPOINT: "$KORENET_API_ENDPOINT"
  KORENET_VAULT_ENDPOINT: "$KORENET_VAULT_ENDPOINT"
  KORENET_LEDGER_ENDPOINT: "$KORENET_LEDGER_ENDPOINT"
  KORENET_PORT: "$KORENET_PORT"
  KORENET_HEALTH_PORT: "$KORENET_HEALTH_PORT"
  KORENET_LOG_LEVEL: "INFO"
  KORENET_METRICS_ENABLED: "true"
  KORENET_TRACING_ENABLED: "true"

---
apiVersion: v1
kind: Secret
metadata:
  name: korenet-transaction-processor-secrets
  namespace: $KORENET_NAMESPACE
type: Opaque
data:
  # Secrets will be populated separately

---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: korenet-transaction-processor
  namespace: $KORENET_NAMESPACE
  labels:
    app: korenet-transaction-processor
    version: $VERSION
spec:
  replicas: $KORENET_REPLICAS
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
  selector:
    matchLabels:
      app: korenet-transaction-processor
  template:
    metadata:
      labels:
        app: korenet-transaction-processor
        version: $VERSION
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "$KORENET_HEALTH_PORT"
        prometheus.io/path: "/metrics"
    spec:
      containers:
      - name: transaction-processor
        image: $KORENET_IMAGE
        ports:
        - containerPort: $KORENET_PORT
          name: http
        - containerPort: $KORENET_HEALTH_PORT
          name: health
        env:
        - name: KORENET_VERSION
          valueFrom:
            configMapKeyRef:
              name: korenet-transaction-processor-config
              key: KORENET_VERSION
        - name: KORENET_ENVIRONMENT
          valueFrom:
            configMapKeyRef:
              name: korenet-transaction-processor-config
              key: KORENET_ENVIRONMENT
        - name: KORENET_API_ENDPOINT
          valueFrom:
            configMapKeyRef:
              name: korenet-transaction-processor-config
              key: KORENET_API_ENDPOINT
        - name: KORENET_VAULT_ENDPOINT
          valueFrom:
            configMapKeyRef:
              name: korenet-transaction-processor-config
              key: KORENET_VAULT_ENDPOINT
        - name: KORENET_LEDGER_ENDPOINT
          valueFrom:
            configMapKeyRef:
              name: korenet-transaction-processor-config
              key: KORENET_LEDGER_ENDPOINT
        envFrom:
        - secretRef:
            name: korenet-transaction-processor-secrets
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "2Gi"
            cpu: "1000m"
        livenessProbe:
          httpGet:
            path: /health
            port: $KORENET_HEALTH_PORT
          initialDelaySeconds: 30
          periodSeconds: 10
          timeoutSeconds: 5
          failureThreshold: 3
        readinessProbe:
          httpGet:
            path: /ready
            port: $KORENET_HEALTH_PORT
          initialDelaySeconds: 5
          periodSeconds: 5
          timeoutSeconds: 3
          failureThreshold: 3
        securityContext:
          allowPrivilegeEscalation: false
          runAsNonRoot: true
          runAsUser: 1000
          capabilities:
            drop:
            - ALL

---
apiVersion: v1
kind: Service
metadata:
  name: korenet-transaction-processor-service
  namespace: $KORENET_NAMESPACE
  labels:
    app: korenet-transaction-processor
spec:
  selector:
    app: korenet-transaction-processor
  ports:
  - name: http
    port: 80
    targetPort: $KORENET_PORT
    protocol: TCP
  - name: health
    port: $KORENET_HEALTH_PORT
    targetPort: $KORENET_HEALTH_PORT
    protocol: TCP
  type: ClusterIP

---
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: korenet-transaction-processor-ingress
  namespace: $KORENET_NAMESPACE
  annotations:
    kubernetes.io/ingress.class: "nginx"
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
    nginx.ingress.kubernetes.io/use-regex: "true"
    cert-manager.io/cluster-issuer: "letsencrypt-prod"
spec:
  tls:
  - hosts:
    - bank.korenet.cloud
    secretName: korenet-transaction-processor-tls
  rules:
  - host: bank.korenet.cloud
    http:
      paths:
      - path: /transaction-processor
        pathType: Prefix
        backend:
          service:
            name: korenet-transaction-processor-service
            port:
              number: 80
"@
    
    # Save to file
    $manifestFile = "k8s-transaction-processor-$VERSION.yaml"
    $manifestContent | Out-File -FilePath $manifestFile -Encoding UTF8
    
    Write-Success "Kubernetes manifests generated: $manifestFile"
    Write-Log "Kubernetes manifests generated successfully"
    
    return $manifestFile
}

# Create secrets from environment file
function New-KubernetesSecrets {
    Write-Header "Creating Kubernetes Secrets"
    
    if (-not (Test-Path $envFile)) {
        Write-Error "Environment file not found: $envFile"
        return $false
    }
    
    Write-Step "Processing secrets from $envFile..."
    
    # Read secrets from .env file
    $secretData = @{}
    Get-Content $envFile | ForEach-Object {
        if ($_ -match '^([^#][^=]+)=(.*)$') {
            $key = $matches[1].Trim()
            $value = $matches[2].Trim()
            
            # Only include sensitive variables as secrets
            if ($key -match "(API_KEY|SECRET|PASSWORD|TOKEN|PRIVATE|KEY|CREDENTIAL)") {
                $encodedValue = [System.Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($value))
                $secretData[$key] = $encodedValue
            }
        }
    }
    
    if ($secretData.Count -eq 0) {
        Write-Warning "No secrets found in environment file"
        return $true
    }
    
    # Create secret YAML
    $secretYaml = @"
apiVersion: v1
kind: Secret
metadata:
  name: korenet-transaction-processor-secrets
  namespace: $KORENET_NAMESPACE
type: Opaque
data:
"@
    
    foreach ($key in $secretData.Keys) {
        $secretYaml += "`n  $key`: `"$($secretData[$key])`""
    }
    
    # Save secret to temporary file
    $secretFile = "k8s-secrets-$VERSION.yaml"
    $secretYaml | Out-File -FilePath $secretFile -Encoding UTF8
    
    if (-not $DryRun) {
        # Apply secret
        kubectl apply -f $secretFile
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Secrets created successfully"
            Write-Log "Secrets created successfully"
        } else {
            Write-Error "Failed to create secrets"
            Write-Log "Failed to create secrets"
            return $false
        }
        
        # Clean up secret file
        Remove-Item $secretFile -Force
    } else {
        Write-Info "Dry run: Secret file created but not applied: $secretFile"
    }
    
    return $true
}

# Deploy to Kubernetes
function Invoke-KubernetesDeploy {
    param([string]$ManifestFile)
    
    Write-Header "Kubernetes Deployment"
    
    if (-not (Test-Path $ManifestFile)) {
        Write-Error "Manifest file not found: $ManifestFile"
        return $false
    }
    
    if ($DryRun) {
        Write-Info "Dry run: Validating manifest file..."
        kubectl apply -f $ManifestFile --dry-run=client --validate=true
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Manifest validation passed"
            Write-Info "Dry run completed successfully"
            return $true
        } else {
            Write-Error "Manifest validation failed"
            return $false
        }
    }
    
    Write-Step "Applying Kubernetes manifests..."
    kubectl apply -f $ManifestFile
    
    if ($LASTEXITCODE -eq 0) {
        Write-Success "Kubernetes manifests applied successfully"
        Write-Log "Kubernetes deployment completed"
        return $true
    } else {
        Write-Error "Failed to apply Kubernetes manifests"
        Write-Log "Kubernetes deployment failed"
        return $false
    }
}

# Monitor deployment health
function Wait-ForDeploymentReady {
    Write-Header "Deployment Health Check"
    
    if ($DryRun) {
        Write-Info "Dry run: Skipping health checks"
        return $true
    }
    
    Write-Step "Waiting for deployment to be ready..."
    
    $timeout = 300  # 5 minutes
    $startTime = Get-Date
    
    do {
        $deploymentStatus = kubectl get deployment korenet-transaction-processor -n $KORENET_NAMESPACE -o jsonpath='{.status.readyReplicas}' 2>$null
        
        if ($LASTEXITCODE -eq 0 -and [int]$deploymentStatus -eq $KORENET_REPLICAS) {
            Write-Success "Deployment is ready ($deploymentStatus/$KORENET_REPLICAS replicas)"
            Write-Log "Deployment health check passed"
            return $true
        }
        
        $elapsed = ((Get-Date) - $startTime).TotalSeconds
        if ($elapsed -gt $timeout) {
            Write-Error "Deployment health check timed out after $timeout seconds"
            Write-Log "Deployment health check timed out"
            return $false
        }
        
        Write-Info "Waiting for deployment... ($deploymentStatus/$KORENET_REPLICAS replicas ready)"
        Start-Sleep -Seconds 10
        
    } while ($true)
}

# Perform post-deployment verification
function Test-DeploymentHealth {
    Write-Header "Post-Deployment Verification"
    
    if ($DryRun) {
        Write-Info "Dry run: Skipping post-deployment tests"
        return $true
    }
    
    Write-Step "Running post-deployment health checks..."
    
    # Check pod status
    $pods = kubectl get pods -n $KORENET_NAMESPACE -l app=korenet-transaction-processor -o json | ConvertFrom-Json
    
    $healthyPods = 0
    foreach ($pod in $pods.items) {
        $podName = $pod.metadata.name
        $podStatus = $pod.status.phase
        
        if ($podStatus -eq "Running") {
            Write-Success "Pod $podName is running"
            $healthyPods++
        } else {
            Write-Warning "Pod $podName status: $podStatus"
        }
    }
    
    if ($healthyPods -eq $KORENET_REPLICAS) {
        Write-Success "All pods are healthy ($healthyPods/$KORENET_REPLICAS)"
        Write-Log "Post-deployment verification passed"
        return $true
    } else {
        Write-Error "Not all pods are healthy ($healthyPods/$KORENET_REPLICAS)"
        Write-Log "Post-deployment verification failed"
        return $false
    }
}

# Rollback deployment
function Invoke-DeploymentRollback {
    Write-Header "Deployment Rollback"
    
    if ($DryRun) {
        Write-Info "Dry run: Rollback would be executed here"
        return $true
    }
    
    Write-Step "Rolling back deployment..."
    
    kubectl rollout undo deployment/korenet-transaction-processor -n $KORENET_NAMESPACE
    
    if ($LASTEXITCODE -eq 0) {
        Write-Success "Rollback initiated successfully"
        Write-Log "Deployment rollback completed"
        
        # Wait for rollback to complete
        kubectl rollout status deployment/korenet-transaction-processor -n $KORENET_NAMESPACE --timeout=300s
        
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Rollback completed successfully"
            return $true
        } else {
            Write-Error "Rollback failed to complete"
            return $false
        }
    } else {
        Write-Error "Failed to initiate rollback"
        Write-Log "Deployment rollback failed"
        return $false
    }
}

# Main deployment orchestration
function Invoke-Deployment {
    Write-Log "Starting deployment of KoreNet Transaction Processor v$VERSION"
    Write-Log "Environment: $Environment, DryRun: $DryRun, DeploymentID: $DEPLOYMENT_ID"
    
    try {
        # Step 1: Pre-flight checks
        if (-not (Test-Prerequisites)) {
            Write-Error "Pre-flight checks failed. Aborting deployment."
            return $false
        }
        
        # Step 2: Generate Kubernetes manifests
        $manifestFile = New-KubernetesManifests
        if (-not $manifestFile) {
            Write-Error "Failed to generate Kubernetes manifests. Aborting deployment."
            return $false
        }
        
        # Step 3: Create secrets
        if (-not (New-KubernetesSecrets)) {
            Write-Error "Failed to create Kubernetes secrets. Aborting deployment."
            return $false
        }
        
        # Step 4: Deploy to Kubernetes
        if (-not (Invoke-KubernetesDeploy -ManifestFile $manifestFile)) {
            Write-Error "Kubernetes deployment failed. Aborting."
            return $false
        }
        
        # Step 5: Wait for deployment to be ready
        if (-not (Wait-ForDeploymentReady)) {
            Write-Error "Deployment health check failed. Initiating rollback."
            Invoke-DeploymentRollback
            return $false
        }
        
        # Step 6: Post-deployment verification
        if (-not (Test-DeploymentHealth)) {
            Write-Error "Post-deployment verification failed. Initiating rollback."
            Invoke-DeploymentRollback
            return $false
        }
        
        Write-Success "Deployment completed successfully!"
        Write-Log "Deployment completed successfully"
        
        # Display deployment information
        Write-Header "Deployment Summary"
        Write-Info "Version: $VERSION"
        Write-Info "Environment: $Environment"
        Write-Info "Namespace: $KORENET_NAMESPACE"
        Write-Info "Replicas: $KORENET_REPLICAS"
        Write-Info "Image: $KORENET_IMAGE"
        Write-Info "Deployment ID: $DEPLOYMENT_ID"
        Write-Info "Log file: $LOG_FILE"
        
        if (-not $DryRun) {
            Write-Info "Access URL: https://bank.korenet.cloud/transaction-processor"
            Write-Info "Health check: kubectl get pods -n $KORENET_NAMESPACE"
            Write-Info "View logs: kubectl logs -f deployment/korenet-transaction-processor -n $KORENET_NAMESPACE"
        }
        
        return $true
    }
    catch {
        Write-Error "Deployment failed with exception: $_"
        Write-Log "Deployment failed with exception: $_"
        return $false
    }
}

# Script entry point
Write-Host @"
🚀 KoreNet Transaction Processor v7.7.7 Deployment
===============================================
Environment: $Environment
Dry Run: $DryRun
Deployment ID: $DEPLOYMENT_ID

"@ -ForegroundColor Cyan

# Execute deployment
$deploymentSuccess = Invoke-Deployment

if ($deploymentSuccess) {
    Write-ColorOutput "`n✅ Deployment completed successfully!" "Green"
    exit 0
} else {
    Write-ColorOutput "`n❌ Deployment failed!" "Red"
    Write-ColorOutput "Check log file: $LOG_FILE" "Yellow"
    exit 1
}