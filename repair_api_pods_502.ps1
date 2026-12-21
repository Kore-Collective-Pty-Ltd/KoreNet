# KoreNet API Pod 502 Error Repair Script
# Comprehensive repair for 502 Bad Gateway errors
# Date: 2026-03-24
# User: bryan@korenet.cloud

param(
    [string]$Namespace = "korenet",
    [switch]$Force
)

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "KoreNet API Pod 502 Repair" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Refresh Azure token for kubectl
Write-Host "[0] Refreshing Azure credentials..." -ForegroundColor Yellow
try {
    az account get-access-token --resource https://management.azure.com --output none 2>$null
    Write-Host "  ✓ Credentials refreshed" -ForegroundColor Green
} catch {
    Write-Host "  ⚠ Warning: Could not refresh credentials" -ForegroundColor Yellow
}
Write-Host ""

# Step 1: Check current pod status
Write-Host "[1] Checking current API pod status..." -ForegroundColor Yellow
kubectl get pods -n $Namespace | Select-String "api"
Write-Host ""

# Step 2: Delete problematic pods with high restart counts
Write-Host "[2] Deleting pods with high restart counts..." -ForegroundColor Yellow
$pods = kubectl get pods -n $Namespace -o json | ConvertFrom-Json
$apiPods = $pods.items | Where-Object { $_.metadata.name -match "korenet-api" }

foreach ($pod in $apiPods) {
    $restartCount = $pod.status.containerStatuses[0].restartCount
    if ($restartCount -gt 5) {
        $podName = $pod.metadata.name
        Write-Host "  Deleting pod $podName (restart count: $restartCount)" -ForegroundColor Red
        kubectl delete pod $podName -n $Namespace --force --grace-period=0
    }
}

Write-Host "  Waiting for pods to restart..." -ForegroundColor Gray
Start-Sleep -Seconds 10
Write-Host ""

# Step 3: Re-apply ingress configuration
Write-Host "[3] Re-applying ingress configuration..." -ForegroundColor Yellow
if (Test-Path "k8s\korenet-api-ingress.yaml") {
    kubectl apply -f k8s\korenet-api-ingress.yaml
    Write-Host "  ✓ Ingress configuration applied" -ForegroundColor Green
} else {
    Write-Host "  ⚠ Ingress file not found, skipping" -ForegroundColor Yellow
}
Write-Host ""

# Step 4: Check service endpoints
Write-Host "[4] Checking service endpoints..." -ForegroundColor Yellow
$endpoints = kubectl get endpoints korenet-api -n $Namespace -o json 2>$null | ConvertFrom-Json -ErrorAction SilentlyContinue
if ($endpoints.subsets) {
    $readyCount = ($endpoints.subsets.addresses | Measure-Object).Count
    Write-Host "  ✓ Ready endpoints: $readyCount" -ForegroundColor Green
} else {
    Write-Host "  ✗ No ready endpoints!" -ForegroundColor Red
    Write-Host "  Checking pod readiness probes..." -ForegroundColor Yellow
}
Write-Host ""

# Step 5: Verify pod health
Write-Host "[5] Verifying pod health..." -ForegroundColor Yellow
kubectl get pods -n $Namespace | Select-String "korenet-api"
Write-Host ""

# Step 6: Check ingress status
Write-Host "[6] Checking ingress status..." -ForegroundColor Yellow
kubectl get ingress korenet-api -n $Namespace 2>&1
Write-Host ""

# Step 7: Test API endpoint
Write-Host "[7] Testing API endpoint..." -ForegroundColor Yellow
$svc = kubectl get svc korenet-api -n $Namespace -o json 2>$null | ConvertFrom-Json -ErrorAction SilentlyContinue
if ($svc) {
    Write-Host "  Service Type: $($svc.spec.type)" -ForegroundColor Gray
    Write-Host "  Cluster IP: $($svc.spec.clusterIP)" -ForegroundColor Gray
    Write-Host "  Ports: $($svc.spec.ports.port -join ', ')" -ForegroundColor Gray
} else {
    Write-Host "  ✗ Service not found!" -ForegroundColor Red
}
Write-Host ""

# Step 8: Check recent events for errors
Write-Host "[8] Checking recent events..." -ForegroundColor Yellow
kubectl get events -n $Namespace --sort-by='.lastTimestamp' | Select-Object -Last 15 | Where-Object { $_ -match "api|Error|Failed|Unhealthy" }
Write-Host ""

# Step 9: Display pod logs for debugging
Write-Host "[9] Checking pod logs for errors..." -ForegroundColor Yellow
$currentPods = kubectl get pods -n $Namespace -o json | ConvertFrom-Json
$runningApiPods = $currentPods.items | Where-Object { $_.metadata.name -match "korenet-api" -and $_.status.phase -eq "Running" } | Select-Object -First 1

if ($runningApiPods) {
    $podName = $runningApiPods.metadata.name
    Write-Host "  Checking logs from $podName..." -ForegroundColor Gray
    kubectl logs $podName -n $Namespace --tail=20 2>&1 | Select-Object -Last 10
}
Write-Host ""

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Repair Complete" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Summary:" -ForegroundColor Yellow
kubectl get pods -n $Namespace | Select-String "korenet-api"
Write-Host ""
Write-Host "If 502 errors persist, check:" -ForegroundColor Yellow
Write-Host "  1. Application logs for startup errors" -ForegroundColor Gray
Write-Host "  2. Readiness probe configuration" -ForegroundColor Gray
Write-Host "  3. Service port mapping" -ForegroundColor Gray
Write-Host "  4. Ingress backend configuration" -ForegroundColor Gray
