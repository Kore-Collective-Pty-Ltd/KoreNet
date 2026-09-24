#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Deploy KoreNet Transaction Processor v7.7.7 to Production
.DESCRIPTION
    Simplified deployment script using kubectl commands directly
.PARAMETER Environment
    Target environment (default: production)
.PARAMETER DryRun
    Perform a dry run without actually deploying (default: false)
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

# Configuration
$VERSION = "7.7.7"
$DEPLOYMENT_ID = "korenet-txp-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
$LOG_FILE = "deployment-$DEPLOYMENT_ID.log"
$KORENET_NAMESPACE = "korenet-$Environment"
$KORENET_IMAGE = "korenet/transaction-processor:$VERSION"
$KORENET_REPLICAS = if ($Environment -eq "production") { 3 } else { 1 }

# Utility functions
function Write-ColorOutput {
    param([string]$Message, [string]$Color = "White")
    Write-Host $Message -ForegroundColor $Color
}

function Write-Success { param([string]$Message) Write-ColorOutput "[SUCCESS] $Message" "Green" }
function Write-Warning { param([string]$Message) Write-ColorOutput "[WARNING] $Message" "Yellow" }
function Write-Error { param([string]$Message) Write-ColorOutput "[ERROR] $Message" "Red" }
function Write-Info { param([string]$Message) Write-ColorOutput "[INFO] $Message" "Cyan" }
function Write-Step { param([string]$Message) Write-ColorOutput "[STEP] $Message" "Blue" }
function Write-Header { param([string]$Title) Write-ColorOutput "`n=== $Title ===" "Magenta" }

function Write-Log {
    param([string]$Message)
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $logEntry = "[$timestamp] $Message"
    Add-Content -Path $LOG_FILE -Value $logEntry
}

# Main deployment function
function Invoke-Deployment {
    Write-Header "KoreNet Transaction Processor v$VERSION Deployment"
    Write-Info "Environment: $Environment"
    Write-Info "Namespace: $KORENET_NAMESPACE"
    Write-Info "Deployment ID: $DEPLOYMENT_ID"
    Write-Info "Dry Run: $DryRun"
    Write-Log "Starting deployment"
    
    try {
        # Step 1: Check kubectl availability
        Write-Step "Checking kubectl availability..."
        kubectl version --client --short | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Error "kubectl not available"
            return $false
        }
        Write-Success "kubectl is available"
        
        # Step 2: Create/verify namespace
        Write-Step "Creating namespace: $KORENET_NAMESPACE"
        if ($DryRun) {
            kubectl create namespace $KORENET_NAMESPACE --dry-run=client
        } else {
            kubectl create namespace $KORENET_NAMESPACE --dry-run=client -o yaml | kubectl apply -f -
        }
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Namespace created/verified"
        }
        
        # Step 3: Create ConfigMap
        Write-Step "Creating ConfigMap..."
        $configMapCommand = @(
            "kubectl", "create", "configmap", "korenet-transaction-processor-config",
            "--namespace=$KORENET_NAMESPACE",
            "--from-literal=KORENET_VERSION=$VERSION",
            "--from-literal=KORENET_ENVIRONMENT=$Environment",
            "--from-literal=KORENET_PORT=8080",
            "--from-literal=KORENET_HEALTH_PORT=8081",
            "--from-literal=KORENET_LOG_LEVEL=INFO"
        )
        
        if ($DryRun) {
            $configMapCommand += "--dry-run=client"
            & $configMapCommand[0] $configMapCommand[1..($configMapCommand.Length-1)]
        } else {
            $configMapCommand += "--dry-run=client", "-o", "yaml"
            & $configMapCommand[0] $configMapCommand[1..($configMapCommand.Length-1)] | kubectl apply -f -
        }
        
        if ($LASTEXITCODE -eq 0) {
            Write-Success "ConfigMap created"
        }
        
        # Step 4: Create Deployment using kubectl create
        Write-Step "Creating Deployment..."
        if ($DryRun) {
            kubectl create deployment korenet-transaction-processor --image=$KORENET_IMAGE --namespace=$KORENET_NAMESPACE --dry-run=client
        } else {
            kubectl create deployment korenet-transaction-processor --image=$KORENET_IMAGE --namespace=$KORENET_NAMESPACE --dry-run=client -o yaml | kubectl apply -f -
            
            # Scale to desired replicas
            kubectl scale deployment korenet-transaction-processor --replicas=$KORENET_REPLICAS --namespace=$KORENET_NAMESPACE
        }
        
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Deployment created"
        }
        
        # Step 5: Expose service
        Write-Step "Creating Service..."
        if ($DryRun) {
            kubectl expose deployment korenet-transaction-processor --port=80 --target-port=8080 --namespace=$KORENET_NAMESPACE --dry-run=client
        } else {
            kubectl expose deployment korenet-transaction-processor --port=80 --target-port=8080 --namespace=$KORENET_NAMESPACE --dry-run=client -o yaml | kubectl apply -f -
        }
        
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Service created"
        }
        
        if (-not $DryRun) {
            # Step 6: Wait for deployment
            Write-Step "Waiting for deployment to be ready..."
            kubectl rollout status deployment/korenet-transaction-processor --namespace=$KORENET_NAMESPACE --timeout=300s
            
            if ($LASTEXITCODE -eq 0) {
                Write-Success "Deployment is ready"
                
                # Display pod status
                Write-Header "Pod Status"
                kubectl get pods -n $KORENET_NAMESPACE -l app=korenet-transaction-processor
                
                Write-Header "Service Status"  
                kubectl get service -n $KORENET_NAMESPACE
                
                Write-Success "Deployment completed successfully!"
                Write-Info "Access URL: https://bank.korenet.cloud/transaction-processor"
                Write-Info "Monitor: kubectl get pods -n $KORENET_NAMESPACE"
                Write-Info "Logs: kubectl logs -f deployment/korenet-transaction-processor -n $KORENET_NAMESPACE"
                
            } else {
                Write-Error "Deployment failed to become ready"
                return $false
            }
        } else {
            Write-Info "Dry run completed successfully"
        }
        
        Write-Log "Deployment completed successfully"
        return $true
        
    } catch {
        Write-Error "Deployment failed: $_"
        Write-Log "Deployment failed: $_"
        return $false
    }
}

# Script entry point
Write-Host "KoreNet Transaction Processor v7.7.7 Deployment" -ForegroundColor Cyan
Write-Host "===============================================" -ForegroundColor Cyan

$success = Invoke-Deployment

if ($success) {
    Write-ColorOutput "`n[SUCCESS] Deployment completed successfully!" "Green"
    exit 0
} else {
    Write-ColorOutput "`n[ERROR] Deployment failed!" "Red"
    Write-ColorOutput "Check log file: $LOG_FILE" "Yellow"
    exit 1
}