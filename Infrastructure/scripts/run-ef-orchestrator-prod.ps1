# Execute EF Orchestrator (Migration Runner) on Production
# This triggers Entity Framework Core migrations for Fabric.Data

param(
    [string]$Namespace = "korenet-prod",
    [string]$CronJobName = "migration-runner"
)

$ErrorActionPreference = "Stop"

$Timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$JobName = "migration-runner-manual-$Timestamp"

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "EF Orchestrator Manual Execution" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "Namespace: $Namespace"
Write-Host "CronJob: $CronJobName"
Write-Host "Job Name: $JobName"
Write-Host "Timestamp: $Timestamp"
Write-Host ""

# Check if kubectl is available
try {
    $null = kubectl version --client 2>&1
} catch {
    Write-Host "ERROR: kubectl not found in PATH" -ForegroundColor Red
    exit 1
}

# Check if CronJob exists
Write-Host "Checking if CronJob exists..."
try {
    $null = kubectl get cronjob $CronJobName -n $Namespace 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERROR: CronJob $CronJobName not found in namespace $Namespace" -ForegroundColor Red
        exit 1
    }
} catch {
    Write-Host "ERROR: Unable to check CronJob existence" -ForegroundColor Red
    exit 1
}

Write-Host "✓ CronJob found" -ForegroundColor Green
Write-Host ""

# Create manual job from CronJob
Write-Host "Creating manual job from CronJob..."
kubectl create job $JobName --from="cronjob/$CronJobName" -n $Namespace

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Failed to create job" -ForegroundColor Red
    exit 1
}

Write-Host "✓ Job created successfully" -ForegroundColor Green
Write-Host ""

# Wait for pod to be created
Write-Host "Waiting for pod to be created..."
Start-Sleep -Seconds 5

# Get pod name
$PodName = kubectl get pods -n $Namespace `
    -l "job-name=$JobName" `
    -o jsonpath='{.items[0].metadata.name}' 2>$null

if ([string]::IsNullOrEmpty($PodName)) {
    Write-Host "WARNING: Pod not yet created. Waiting longer..." -ForegroundColor Yellow
    Start-Sleep -Seconds 10
    $PodName = kubectl get pods -n $Namespace `
        -l "job-name=$JobName" `
        -o jsonpath='{.items[0].metadata.name}' 2>$null
}

if ([string]::IsNullOrEmpty($PodName)) {
    Write-Host "ERROR: Pod not found for job $JobName" -ForegroundColor Red
    Write-Host "Check job status with: kubectl describe job $JobName -n $Namespace"
    exit 1
}

Write-Host "✓ Pod created: $PodName" -ForegroundColor Green
Write-Host ""

# Show pod status
Write-Host "Current pod status:"
kubectl get pod $PodName -n $Namespace
Write-Host ""

# Follow logs
Write-Host "Following EF orchestrator logs..." -ForegroundColor Cyan
Write-Host "Press Ctrl+C to stop following logs (job will continue running)" -ForegroundColor Yellow
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host ""

try {
    kubectl logs -f $PodName -n $Namespace
} catch {
    # User pressed Ctrl+C or logs ended
}

# Check final status
Write-Host ""
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "Checking final job status..."
kubectl get job $JobName -n $Namespace
Write-Host ""

# Show pod final status
Write-Host "Pod final status:"
kubectl get pod $PodName -n $Namespace
Write-Host ""

# Check if successful
$JobStatus = kubectl get job $JobName -n $Namespace -o jsonpath='{.status.succeeded}' 2>$null

if ($JobStatus -eq "1") {
    Write-Host "✓ EF Orchestrator completed successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "EF Core migrations have been applied to production." -ForegroundColor Green
    exit 0
} else {
    Write-Host "⚠ Job may have failed or is still running" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Check logs with:"
    Write-Host "  kubectl logs $PodName -n $Namespace"
    Write-Host ""
    Write-Host "Check job status with:"
    Write-Host "  kubectl describe job $JobName -n $Namespace"
    Write-Host ""
    Write-Host "Delete job (if needed) with:"
    Write-Host "  kubectl delete job $JobName -n $Namespace"
    exit 1
}
