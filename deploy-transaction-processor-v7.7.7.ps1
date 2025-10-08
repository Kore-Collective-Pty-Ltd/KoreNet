#!/usr/bin/env pwsh
<#
.SYNOPSIS
    KoreNet Transaction Processor v7.7.7 Production Deployment Script
    
.DESCRIPTION
    Deploys KoreNet Transaction Processor v7.7.7 to production environment
    Includes health checks, monitoring setup, and rollback capabilities
    
.PARAMETER Environment
    Target environment (production, staging, development)
    
.PARAMETER SkipHealthCheck
    Skip health checks after deployment
    
.PARAMETER DryRun
    Perform a dry run without actual deployment
    
.EXAMPLE
    .\deploy-transaction-processor-v7.7.7.ps1 -Environment production
    
.NOTES
    Version: 7.7.7
    Author: KoreNet DevOps Team
    Date: October 8, 2025
#>

param(
    [Parameter(Mandatory=$false)]
    [ValidateSet("production", "staging", "development")]
    [string]$Environment = "production",
    
    [Parameter(Mandatory=$false)]
    [switch]$SkipHealthCheck,
    
    [Parameter(Mandatory=$false)]
    [switch]$DryRun,
    
    [Parameter(Mandatory=$false)]
    [switch]$Verbose
)

# Script configuration
$VERSION = "v7.7.7"
$SCRIPT_NAME = "KoreNet Transaction Processor Deployment"
$DEPLOYMENT_ID = "DEPLOY_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
$LOG_FILE = "deployment_$DEPLOYMENT_ID.log"

# KoreNet Configuration
$KORENET_NAMESPACE = "korenet-transaction-processor"
$KORENET_SERVICE = "korenet-transaction-processor"
$KORENET_IMAGE = "korenet/transaction-processor:$VERSION"
$KORENET_REPLICAS = 3
$KORENET_PORT = 8080
$KORENET_HEALTH_PORT = 9200

# Production endpoints
$KORENET_API_ENDPOINT = "https://api.korenet.cloud"
$KORENET_VAULT_ENDPOINT = "https://korevault-security.bank.korenet.cloud"
$KORENET_LEDGER_ENDPOINT = "https://korenet-api.bank.korenet.cloud"

# Color functions for output
function Write-ColorOutput {
    param(
        [string]$Message,
        [string]$Color = "White"
    )
    
    $colorMap = @{
        "Red" = [System.ConsoleColor]::Red
        "Green" = [System.ConsoleColor]::Green
        "Yellow" = [System.ConsoleColor]::Yellow
        "Blue" = [System.ConsoleColor]::Blue
        "Cyan" = [System.ConsoleColor]::Cyan
        "Magenta" = [System.ConsoleColor]::Magenta
        "White" = [System.ConsoleColor]::White
    }
    
    Write-Host $Message -ForegroundColor $colorMap[$Color]
}

function Write-Header {
    param([string]$Title)
    
    Write-ColorOutput "" "White"
    Write-ColorOutput "=" * 70 "Cyan"
    Write-ColorOutput "  $Title" "Cyan"
    Write-ColorOutput "=" * 70 "Cyan"
    Write-ColorOutput "" "White"
}

function Write-Step {
    param([string]$Message)
    Write-ColorOutput "🚀 $Message" "Green"
}

function Write-Warning {
    param([string]$Message)
    Write-ColorOutput "⚠️  $Message" "Yellow"
}

function Write-Error {
    param([string]$Message)
    Write-ColorOutput "❌ $Message" "Red"
}

function Write-Success {
    param([string]$Message)
    Write-ColorOutput "✅ $Message" "Green"
}

function Write-Info {
    param([string]$Message)
    Write-ColorOutput "ℹ️  $Message" "Blue"
}

# Logging function
function Write-Log {
    param(
        [string]$Message,
        [string]$Level = "INFO"
    )
    
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $logMessage = "[$timestamp] [$Level] $Message"
    
    Add-Content -Path $LOG_FILE -Value $logMessage
    
    if ($Verbose) {
        Write-Host $logMessage
    }
}

# Pre-deployment checks
function Test-Prerequisites {
    Write-Header "Pre-Deployment Checks"
    
    Write-Step "Checking prerequisites..."
    
    # Check kubectl
    try {
        $kubectlVersion = kubectl version --client --short 2>$null
        Write-Success "kubectl available: $kubectlVersion"
        Write-Log "kubectl version check passed: $kubectlVersion"
    }
    catch {
        Write-Error "kubectl not found. Please install kubectl."
        Write-Log "kubectl not found" "ERROR"
        return $false
    }
    
    # Check Docker
    try {
        $dockerVersion = docker --version 2>$null
        Write-Success "Docker available: $dockerVersion"
        Write-Log "Docker version check passed: $dockerVersion"
    }
    catch {
        Write-Error "Docker not found. Please install Docker."
        Write-Log "Docker not found" "ERROR"
        return $false
    }
    
    # Check Kubernetes connection
    try {
        $clusterInfo = kubectl cluster-info --request-timeout=10s 2>$null
        Write-Success "Kubernetes cluster accessible"
        Write-Log "Kubernetes cluster accessible"
    }
    catch {
        Write-Error "Cannot connect to Kubernetes cluster"
        Write-Log "Kubernetes cluster connection failed" "ERROR"
        return $false
    }
    
    # Check namespace
    $namespaceExists = kubectl get namespace $KORENET_NAMESPACE 2>$null
    if ($LASTEXITCODE -eq 0) {
        Write-Success "Namespace $KORENET_NAMESPACE exists"
        Write-Log "Namespace $KORENET_NAMESPACE exists"
    } else {
        Write-Warning "Namespace $KORENET_NAMESPACE does not exist. Will create it."
        Write-Log "Namespace $KORENET_NAMESPACE will be created" "WARNING"
    }
    
    # Check environment file
    if (Test-Path ".env.$Environment") {
        Write-Success "Environment file .env.$Environment found"
        Write-Log "Environment file .env.$Environment found"
    } else {
        Write-Error "Environment file .env.$Environment not found"
        Write-Log "Environment file .env.$Environment not found" "ERROR"
        return $false
    }
    
    return $true
}

# Create Kubernetes manifests
function New-KubernetesManifests {
    Write-Header "Creating Kubernetes Manifests"
    
    Write-Step "Generating Kubernetes manifests for $VERSION..."
    
    # Create namespace manifest
    $namespaceManifest = @"
apiVersion: v1
kind: Namespace
metadata:
  name: $KORENET_NAMESPACE
  labels:
    app: korenet-transaction-processor
    version: $VERSION
    environment: $Environment
---
"@

    # Create configmap manifest
    $configMapManifest = @"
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
"@

    # Create secret manifest (will be populated from .env file)
    $secretManifest = @"
apiVersion: v1
kind: Secret
metadata:
  name: korenet-transaction-processor-secrets
  namespace: $KORENET_NAMESPACE
type: Opaque
data:
  # Secrets will be populated from .env.$Environment file
---
"@

    # Create deployment manifest
    $deploymentManifest = @'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: korenet-transaction-processor
  namespace: {0}
  labels:
    app: korenet-transaction-processor
    version: {1}
spec:
  replicas: {2}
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
        version: {1}
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "{3}"
        prometheus.io/path: "/metrics"
    spec:
      containers:
      - name: transaction-processor
        image: {4}
        ports:
        - containerPort: {5}
          name: http
        - containerPort: {3}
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
            port: {3}
          initialDelaySeconds: 30
          periodSeconds: 10
          timeoutSeconds: 5
          failureThreshold: 3
        readinessProbe:
          httpGet:
            path: /ready
            port: {3}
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
'@ -f $KORENET_NAMESPACE, $VERSION, $KORENET_REPLICAS, $KORENET_HEALTH_PORT, $KORENET_IMAGE, $KORENET_PORT

    # Create service manifest
    $serviceManifest = @"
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
"@

    # Create ingress manifest
    $ingressManifest = @"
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
---
"@

    # Combine all manifests
    $fullManifest = $namespaceManifest + $configMapManifest + $secretManifest + $deploymentManifest + $serviceManifest + $ingressManifest
    
    # Save to file
    $manifestFile = "k8s-transaction-processor-$VERSION.yaml"
    $fullManifest | Out-File -FilePath $manifestFile -Encoding UTF8
    
    Write-Success "Kubernetes manifests generated: $manifestFile"
    Write-Log "Kubernetes manifests generated: $manifestFile"
    
    return $manifestFile
}

# Create secrets from environment file
function New-KubernetesSecrets {
    param([string]$EnvFile)
    
    Write-Step "Creating Kubernetes secrets from $EnvFile..."
    
    if (-not(Test-Path $EnvFile)) {
        Write-Error "Environment file $EnvFile not found"
        Write-Log "Environment file $EnvFile not found" "ERROR"
        return $false
    }
    
    # Read environment file and create secret
    $envContent = Get-Content $EnvFile
    $secretData = @{}
    
    foreach ($line in $envContent) {
        if ($line -match '^([^=]+)=(.*)$') {
            $key = $matches[1].Trim()
            $value = $matches[2].Trim()
            
            # Skip comments and empty lines
            if ($key -notmatch '^#' -and $key -ne '') {
                # Base64 encode the value
                $encodedValue = [System.Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($value))
                $secretData[$key] = $encodedValue
            }
        }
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
            Write-Log "Failed to create secrets" "ERROR"
            return $false
        }
        
        # Clean up secret file for security
        Remove-Item $secretFile -Force
    } else {
        Write-Info "DRY RUN: Would create secrets from $secretFile"
        Write-Log "DRY RUN: Would create secrets from $secretFile"
    }
    
    return $true
}

# Deploy to Kubernetes
function Invoke-KubernetesDeployment {
    param([string]$ManifestFile)
    
    Write-Header "Deploying to Kubernetes"
    
    Write-Step "Deploying KoreNet Transaction Processor $VERSION..."
    
    if ($DryRun) {
        Write-Info "DRY RUN: Would deploy using manifest: $ManifestFile"
        Write-Log "DRY RUN: Would deploy using manifest: $ManifestFile"
        return $true
    }
    
    # Apply manifests
    kubectl apply -f $ManifestFile
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to deploy manifests"
        Write-Log "Failed to deploy manifests" "ERROR"
        return $false
    }
    
    Write-Success "Manifests applied successfully"
    Write-Log "Manifests applied successfully"
    
    # Wait for deployment rollout
    Write-Step "Waiting for deployment rollout..."
    kubectl rollout status deployment/korenet-transaction-processor -n $KORENET_NAMESPACE --timeout=300s
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Deployment rollout failed or timed out"
        Write-Log "Deployment rollout failed or timed out" "ERROR"
        return $false
    }
    
    Write-Success "Deployment rollout completed successfully"
    Write-Log "Deployment rollout completed successfully"
    
    return $true
}

# Health checks
function Test-DeploymentHealth {
    Write-Header "Health Checks"
    
    if ($SkipHealthCheck) {
        Write-Warning "Skipping health checks as requested"
        Write-Log "Skipping health checks as requested" "WARNING"
        return $true
    }
    
    Write-Step "Performing health checks..."
    
    # Check pod status
    Write-Info "Checking pod status..."
    $pods = kubectl get pods -n $KORENET_NAMESPACE -l app=korenet-transaction-processor -o json | ConvertFrom-Json
    
    $healthyPods = 0
    foreach ($pod in $pods.items) {
        $podName = $pod.metadata.name
        $podStatus = $pod.status.phase
        
        if ($podStatus -eq "Running") {
            Write-Success "Pod $podName is running"
            Write-Log "Pod $podName is running"
            $healthyPods++
        } else {
            Write-Warning "Pod $podName status: $podStatus"
            Write-Log "Pod $podName status: $podStatus" "WARNING"
        }
    }
    
    if ($healthyPods -lt $KORENET_REPLICAS) {
        Write-Error "Not all pods are healthy ($healthyPods/$KORENET_REPLICAS)"
        Write-Log "Not all pods are healthy ($healthyPods/$KORENET_REPLICAS)" "ERROR"
        return $false
    }
    
    # Check service endpoints
    Write-Info "Checking service endpoints..."
    $endpoints = kubectl get endpoints korenet-transaction-processor-service -n $KORENET_NAMESPACE -o json | ConvertFrom-Json
    
    if ($endpoints.subsets -and $endpoints.subsets[0].addresses) {
        $endpointCount = $endpoints.subsets[0].addresses.Count
        Write-Success "Service has $endpointCount healthy endpoints"
        Write-Log "Service has $endpointCount healthy endpoints"
    } else {
        Write-Error "Service has no healthy endpoints"
        Write-Log "Service has no healthy endpoints" "ERROR"
        return $false
    }
    
    # Health endpoint check
    Write-Info "Testing health endpoints..."
    foreach ($pod in $pods.items) {
        $podName = $pod.metadata.name
        if ($pod.status.phase -eq "Running") {
            try {
                $healthCheck = kubectl exec -n $KORENET_NAMESPACE $podName -- curl -s http://localhost:$KORENET_HEALTH_PORT/health
                if ($LASTEXITCODE -eq 0) {
                    Write-Success "Health check passed for pod $podName"
                    Write-Log "Health check passed for pod $podName"
                } else {
                    Write-Warning "Health check failed for pod $podName"
                    Write-Log "Health check failed for pod $podName" "WARNING"
                }
            }
            catch {
                Write-Warning "Could not perform health check for pod $podName"
                Write-Log "Could not perform health check for pod $podName" "WARNING"
            }
        }
    }
    
    Write-Success "Health checks completed"
    Write-Log "Health checks completed"
    return $true
}

# Display deployment status
function Show-DeploymentStatus {
    Write-Header "Deployment Status"
    
    Write-Info "Deployment Summary:"
    Write-Host "  Version: " -NoNewline -ForegroundColor White
    Write-Host $VERSION -ForegroundColor Green
    Write-Host "  Environment: " -NoNewline -ForegroundColor White
    Write-Host $Environment -ForegroundColor Green
    Write-Host "  Namespace: " -NoNewline -ForegroundColor White
    Write-Host $KORENET_NAMESPACE -ForegroundColor Green
    Write-Host "  Replicas: " -NoNewline -ForegroundColor White
    Write-Host $KORENET_REPLICAS -ForegroundColor Green
    Write-Host "  Deployment ID: " -NoNewline -ForegroundColor White
    Write-Host $DEPLOYMENT_ID -ForegroundColor Green
    
    if (-not $DryRun) {
        Write-Info "Getting current deployment status..."
        
        # Show deployment status
        Write-Host "`nDeployment Status:" -ForegroundColor Yellow
        kubectl get deployment korenet-transaction-processor -n $KORENET_NAMESPACE
        
        # Show pod status
        Write-Host "`nPod Status:" -ForegroundColor Yellow
        kubectl get pods -n $KORENET_NAMESPACE -l app=korenet-transaction-processor
        
        # Show service status
        Write-Host "`nService Status:" -ForegroundColor Yellow
        kubectl get service korenet-transaction-processor-service -n $KORENET_NAMESPACE
        
        # Show ingress status
        Write-Host "`nIngress Status:" -ForegroundColor Yellow
        kubectl get ingress korenet-transaction-processor-ingress -n $KORENET_NAMESPACE
    }
    
    Write-Log "Deployment status displayed"
}

# Rollback function
function Invoke-Rollback {
    param([string]$Reason = "Manual rollback requested")
    
    Write-Header "Rollback Procedure"
    Write-Warning "Initiating rollback: $Reason"
    Write-Log "Initiating rollback: $Reason" "WARNING"
    
    if ($DryRun) {
        Write-Info "DRY RUN: Would perform rollback"
        return
    }
    
    # Get previous revision
    $rolloutHistory = kubectl rollout history deployment/korenet-transaction-processor -n $KORENET_NAMESPACE
    
    # Rollback to previous version
    kubectl rollout undo deployment/korenet-transaction-processor -n $KORENET_NAMESPACE
    if ($LASTEXITCODE -eq 0) {
        Write-Success "Rollback initiated"
        Write-Log "Rollback initiated"
        
        # Wait for rollback to complete
        kubectl rollout status deployment/korenet-transaction-processor -n $KORENET_NAMESPACE --timeout=300s
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Rollback completed successfully"
            Write-Log "Rollback completed successfully"
        } else {
            Write-Error "Rollback failed or timed out"
            Write-Log "Rollback failed or timed out" "ERROR"
        }
    } else {
        Write-Error "Failed to initiate rollback"
        Write-Log "Failed to initiate rollback" "ERROR"
    }
}

# Main deployment function
function Invoke-Deployment {
    try {
        Write-Header "$SCRIPT_NAME $VERSION"
        Write-Info "Starting deployment to $Environment environment..."
        Write-Info "Deployment ID: $DEPLOYMENT_ID"
        Write-Info "Log file: $LOG_FILE"
        
        if ($DryRun) {
            Write-Warning "DRY RUN MODE - No actual deployment will be performed"
        }
        
        Write-Log "Deployment started - Version: $VERSION, Environment: $Environment, DryRun: $DryRun"
        
        # Pre-deployment checks
        if (-not (Test-Prerequisites)) {
            Write-Error "Pre-deployment checks failed"
            Write-Log "Pre-deployment checks failed" "ERROR"
            return $false
        }
        
        # Create Kubernetes manifests
        $manifestFile = New-KubernetesManifests
        if (-not $manifestFile) {
            Write-Error "Failed to create Kubernetes manifests"
            Write-Log "Failed to create Kubernetes manifests" "ERROR"
            return $false
        }
        
        # Create secrets
        if (-not (New-KubernetesSecrets -EnvFile ".env.$Environment")) {
            Write-Error "Failed to create secrets"
            Write-Log "Failed to create secrets" "ERROR"
            return $false
        }
        
        # Deploy to Kubernetes
        if (-not (Invoke-KubernetesDeployment -ManifestFile $manifestFile)) {
            Write-Error "Kubernetes deployment failed"
            Write-Log "Kubernetes deployment failed" "ERROR"
            
            # Ask for rollback
            if (-not $DryRun) {
                $rollback = Read-Host "Deployment failed. Perform rollback? (y/N)"
                if ($rollback -eq 'y' -or $rollback -eq 'Y') {
                    Invoke-Rollback -Reason "Deployment failure"
                }
            }
            return $false
        }
        
        # Health checks
        if (-not (Test-DeploymentHealth)) {
            Write-Error "Health checks failed"
            Write-Log "Health checks failed" "ERROR"
            
            # Ask for rollback
            if (-not $DryRun -and -not $SkipHealthCheck) {
                $rollback = Read-Host "Health checks failed. Perform rollback? (y/N)"
                if ($rollback -eq 'y' -or $rollback -eq 'Y') {
                    Invoke-Rollback -Reason "Health check failure"
                }
            }
            return $false
        }
        
        # Show deployment status
        Show-DeploymentStatus
        
        Write-Success "🎉 Deployment completed successfully!"
        Write-Success "KoreNet Transaction Processor $VERSION is now running in $Environment"
        Write-Log "Deployment completed successfully"
        
        # Clean up manifest file
        if (Test-Path $manifestFile) {
            Remove-Item $manifestFile -Force
            Write-Log "Cleaned up manifest file: $manifestFile"
        }
        
        return $true
        
    } catch {
        Write-Error "Deployment failed with exception: $($_.Exception.Message)"
        Write-Log "Deployment failed with exception: $($_.Exception.Message)" "ERROR"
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