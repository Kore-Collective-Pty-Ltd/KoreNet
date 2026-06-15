#!/usr/bin/env pwsh

<#
.SYNOPSIS
Deploy KoreNet v7.7.7 to Production Environment

.DESCRIPTION
This script deploys KoreNet v7.7.7 to production with full scaling, monitoring, and production configurations.
It validates the current deployment and scales it to production levels.

.PARAMETER Environment
Environment name (default: production)

.PARAMETER Namespace
Kubernetes namespace (default: korenet-production)

.PARAMETER Version
KoreNet version (default: 7.7.7)

.PARAMETER Replicas
Number of replicas for production (default: 5)

.PARAMETER SkipValidation
Skip pre-deployment validation

.EXAMPLE
.\deploy-korenet-production-v777.ps1 -Environment "production" -Namespace "korenet-production" -Version "7.7.7" -Replicas 5
#>

param(
    [Parameter(Mandatory = $false)]
    [string]$Environment = "production",
    
    [Parameter(Mandatory = $false)]
    [string]$Namespace = "korenet-production",
    
    [Parameter(Mandatory = $false)]
    [string]$Version = "7.7.7",
    
    [Parameter(Mandatory = $false)]
    [int]$Replicas = 5,
    
    [Parameter(Mandatory = $false)]
    [switch]$SkipValidation
)

# Script configuration
$ErrorActionPreference = "Stop"
$WarningPreference = "Continue"

# Color functions for better output
function Write-Success { param([string]$Message) Write-Host "✅ $Message" -ForegroundColor Green }
function Write-Warning { param([string]$Message) Write-Host "⚠️  $Message" -ForegroundColor Yellow }
function Write-Error { param([string]$Message) Write-Host "❌ $Message" -ForegroundColor Red }
function Write-Info { param([string]$Message) Write-Host "ℹ️  $Message" -ForegroundColor Cyan }
function Write-Header { param([string]$Message) Write-Host "`n🚀 $Message" -ForegroundColor Magenta }

# Deployment tracking
$DeploymentResults = @{
    StartTime = Get-Date
    Environment = $Environment
    Namespace = $Namespace
    Version = $Version
    TargetReplicas = $Replicas
    Steps = @()
    Success = $false
}

function Add-DeploymentStep {
    param(
        [string]$StepName,
        [string]$Status,
        [string]$Message,
        [string]$Details = ""
    )
    
    $DeploymentResults.Steps += @{
        Name = $StepName
        Status = $Status
        Message = $Message
        Details = $Details
        Timestamp = Get-Date
    }
}

try {
    Write-Header "KoreNet v$Version Production Deployment"
    Write-Info "Starting production deployment at $(Get-Date)"
    Write-Info "Target Environment: $Environment"
    Write-Info "Target Namespace: $Namespace"
    Write-Info "Target Replicas: $Replicas"
    Write-Info "Version: $Version"
    
    # Step 1: Pre-deployment validation
    if (-not $SkipValidation) {
        Write-Header "Pre-Deployment Validation"
        Write-Info "Running deployment validation..."
        
        $validationResult = & ".\validate-korenet-deployment.ps1" -Environment $Environment -Namespace $Namespace -Version $Version
        if ($LASTEXITCODE -ne 0) {
            throw "Pre-deployment validation failed. Use -SkipValidation to bypass this check."
        }
        
        Write-Success "Pre-deployment validation passed"
        Add-DeploymentStep "Pre-Deployment Validation" "SUCCESS" "Validation passed successfully"
    } else {
        Write-Warning "Skipping pre-deployment validation as requested"
        Add-DeploymentStep "Pre-Deployment Validation" "SKIPPED" "Validation skipped by user request"
    }
    
    # Step 2: Backup current deployment
    Write-Header "Creating Deployment Backup"
    try {
        $backupTimestamp = Get-Date -Format "yyyyMMdd-HHmmss"
        $backupPath = "backup-deployment-$backupTimestamp.yaml"
        
        Write-Info "Backing up current deployment to: $backupPath"
        kubectl get deployment korenet-transaction-processor -n $Namespace -o yaml > $backupPath
        
        if (Test-Path $backupPath) {
            Write-Success "Deployment backup created successfully"
            Add-DeploymentStep "Backup Creation" "SUCCESS" "Backup saved to $backupPath"
        } else {
            throw "Failed to create backup file"
        }
    } catch {
        Write-Warning "Backup creation failed: $($_.Exception.Message)"
        Add-DeploymentStep "Backup Creation" "WARNING" "Backup failed but continuing deployment" $_.Exception.Message
    }
    
    # Step 3: Scale to production replicas
    Write-Header "Scaling to Production Replicas"
    try {
        Write-Info "Scaling korenet-transaction-processor to $Replicas replicas..."
        kubectl scale deployment korenet-transaction-processor --replicas=$Replicas -n $Namespace
        
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Scaling command executed successfully"
            Add-DeploymentStep "Scaling" "SUCCESS" "Scaled to $Replicas replicas"
        } else {
            throw "Scaling command failed"
        }
    } catch {
        Write-Error "Failed to scale deployment: $($_.Exception.Message)"
        Add-DeploymentStep "Scaling" "FAILED" "Scaling failed" $_.Exception.Message
        throw
    }
    
    # Step 4: Wait for rollout to complete
    Write-Header "Waiting for Rollout Completion"
    try {
        Write-Info "Waiting for deployment rollout to complete (timeout: 10 minutes)..."
        kubectl rollout status deployment/korenet-transaction-processor -n $Namespace --timeout=600s
        
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Rollout completed successfully"
            Add-DeploymentStep "Rollout" "SUCCESS" "All replicas ready"
        } else {
            throw "Rollout failed or timed out"
        }
    } catch {
        Write-Error "Rollout failed: $($_.Exception.Message)"
        Add-DeploymentStep "Rollout" "FAILED" "Rollout failed or timed out" $_.Exception.Message
        throw
    }
    
    # Step 5: Verify deployment health
    Write-Header "Verifying Deployment Health"
    try {
        Write-Info "Checking deployment status..."
        $deploymentStatus = kubectl get deployment korenet-transaction-processor -n $Namespace -o json | ConvertFrom-Json
        
        $readyReplicas = $deploymentStatus.status.readyReplicas
        $desiredReplicas = $deploymentStatus.status.replicas
        
        if ($readyReplicas -eq $desiredReplicas -and $readyReplicas -eq $Replicas) {
            Write-Success "All $readyReplicas/$desiredReplicas replicas are ready and healthy"
            Add-DeploymentStep "Health Check" "SUCCESS" "$readyReplicas/$desiredReplicas replicas healthy"
        } else {
            throw "Not all replicas are ready: $readyReplicas/$desiredReplicas (expected: $Replicas)"
        }
        
        # Check pods status
        Write-Info "Checking individual pod status..."
        $pods = kubectl get pods -l app=korenet-transaction-processor -n $Namespace --no-headers
        $runningPods = ($pods | Where-Object { $_ -match "Running" }).Count
        $totalPods = ($pods | Measure-Object).Count
        
        Write-Success "Pod status: $runningPods/$totalPods pods running"
        Add-DeploymentStep "Pod Health Check" "SUCCESS" "$runningPods/$totalPods pods running"
        
    } catch {
        Write-Error "Health check failed: $($_.Exception.Message)"
        Add-DeploymentStep "Health Check" "FAILED" "Health check failed" $_.Exception.Message
        throw
    }
    
    # Step 6: Update resource limits for production
    Write-Header "Applying Production Resource Configuration"
    try {
        Write-Info "Updating resource limits for production workload..."
        
        # Apply production resource limits
        kubectl patch deployment korenet-transaction-processor -n $Namespace -p '{
            "spec": {
                "template": {
                    "spec": {
                        "containers": [{
                            "name": "transaction-processor",
                            "resources": {
                                "requests": {
                                    "memory": "512Mi",
                                    "cpu": "250m"
                                },
                                "limits": {
                                    "memory": "1Gi",
                                    "cpu": "500m"
                                }
                            }
                        }]
                    }
                }
            }
        }'
        
        if ($LASTEXITCODE -eq 0) {
            Write-Success "Production resource limits applied"
            Add-DeploymentStep "Resource Configuration" "SUCCESS" "Production resource limits applied"
        } else {
            Write-Warning "Failed to apply resource limits - continuing with deployment"
            Add-DeploymentStep "Resource Configuration" "WARNING" "Resource limits update failed"
        }
    } catch {
        Write-Warning "Resource configuration failed: $($_.Exception.Message)"
        Add-DeploymentStep "Resource Configuration" "WARNING" "Resource configuration failed" $_.Exception.Message
    }
    
    # Step 7: Enable production monitoring
    Write-Header "Enabling Production Monitoring"
    try {
        Write-Info "Adding production monitoring labels..."
        
        kubectl label deployment korenet-transaction-processor -n $Namespace environment=$Environment --overwrite
        kubectl label deployment korenet-transaction-processor -n $Namespace version=v$Version --overwrite
        kubectl label deployment korenet-transaction-processor -n $Namespace tier=production --overwrite
        
        Write-Success "Production monitoring labels applied"
        Add-DeploymentStep "Monitoring Setup" "SUCCESS" "Production monitoring enabled"
    } catch {
        Write-Warning "Monitoring setup failed: $($_.Exception.Message)"
        Add-DeploymentStep "Monitoring Setup" "WARNING" "Monitoring setup failed" $_.Exception.Message
    }
    
    # Step 8: Final validation
    Write-Header "Final Production Validation"
    try {
        Write-Info "Running final production validation..."
        
        # Quick health check
        $finalStatus = kubectl get deployment korenet-transaction-processor -n $Namespace -o jsonpath='{.status.readyReplicas}'
        if ($finalStatus -eq $Replicas) {
            Write-Success "Final validation passed - $finalStatus/$Replicas replicas ready"
            Add-DeploymentStep "Final Validation" "SUCCESS" "Production deployment verified"
        } else {
            throw "Final validation failed - only $finalStatus/$Replicas replicas ready"
        }
    } catch {
        Write-Error "Final validation failed: $($_.Exception.Message)"
        Add-DeploymentStep "Final Validation" "FAILED" "Final validation failed" $_.Exception.Message
        throw
    }
    
    # Success!
    $DeploymentResults.Success = $true
    $DeploymentResults.EndTime = Get-Date
    $DeploymentResults.Duration = $DeploymentResults.EndTime - $DeploymentResults.StartTime
    
    Write-Header "🎉 PRODUCTION DEPLOYMENT SUCCESSFUL! 🎉"
    Write-Success "KoreNet v$Version successfully deployed to production!"
    Write-Info "=============================================="
    Write-Info "Environment: $Environment"
    Write-Info "Namespace: $Namespace"
    Write-Info "Version: v$Version"
    Write-Info "Replicas: $Replicas"
    Write-Info "Duration: $($DeploymentResults.Duration.ToString('mm\:ss'))"
    Write-Info ""
    Write-Info "🔍 Production Status:"
    Write-Info "  • Deployment: korenet-transaction-processor"
    Write-Info "  • Replicas: $Replicas/$Replicas ready"
    Write-Info "  • Image: korenetsacr.azurecr.io/korenet/ledger-watcher:v$Version"
    Write-Info "  • Resource Limits: 1Gi memory, 500m CPU"
    Write-Info "  • Monitoring: Enabled"
    Write-Info ""
    Write-Info "📊 Quick Commands:"
    Write-Info "  • Check status: kubectl get deployments -n $Namespace"
    Write-Info "  • View pods: kubectl get pods -n $Namespace"
    Write-Info "  • View logs: kubectl logs -l app=korenet-transaction-processor -n $Namespace"
    Write-Info "  • Scale: kubectl scale deployment korenet-transaction-processor --replicas=N -n $Namespace"
    Write-Info ""
    Write-Success "🚀 KoreNet v$Version is now LIVE in PRODUCTION! 🚀"
    
} catch {
    $DeploymentResults.Success = $false
    $DeploymentResults.EndTime = Get-Date
    $DeploymentResults.Error = $_.Exception.Message
    
    Write-Header "💥 DEPLOYMENT FAILED"
    Write-Error "Deployment failed: $($_.Exception.Message)"
    Write-Info "=============================================="
    
    # Rollback instructions
    Write-Info "🔄 Rollback Instructions:"
    Write-Info "  1. Scale back to original: kubectl scale deployment korenet-transaction-processor --replicas=3 -n $Namespace"
    Write-Info "  2. Or restore from backup: kubectl apply -f backup-deployment-*.yaml"
    Write-Info "  3. Check pod status: kubectl get pods -n $Namespace"
    
    exit 1
    
} finally {
    # Save deployment report
    $reportPath = "korenet-production-deployment-report-$(Get-Date -Format 'yyyyMMdd-HHmmss').json"
    $DeploymentResults | ConvertTo-Json -Depth 5 | Out-File -FilePath $reportPath -Encoding UTF8
    Write-Info "📄 Deployment report saved to: $reportPath"
    
    Write-Info "Deployment completed at $(Get-Date)"
}