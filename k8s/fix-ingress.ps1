#!/usr/bin/env pwsh
# Quick fix script for api.korenet.cloud ingress

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host "  KoreNet API Ingress Fix - Quick Deploy" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host ""

# Check kubectl connection
Write-Host "[1/7] Checking kubectl connection..." -ForegroundColor Yellow
try {
    kubectl cluster-info | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "kubectl not connected" }
    Write-Host "✓ Connected to cluster" -ForegroundColor Green
} catch {
    Write-Host "✗ Not connected. Getting AKS credentials..." -ForegroundColor Red
    az aks get-credentials --resource-group korenet-production --name akskoreneet --overwrite-existing
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Failed to get AKS credentials. Please run: az login" -ForegroundColor Red
        exit 1
    }
}

# Check cert-manager
Write-Host "`n[2/7] Checking cert-manager..." -ForegroundColor Yellow
$certManagerPods = kubectl get pods -n cert-manager -o json 2>&1 | ConvertFrom-Json
if ($certManagerPods.items.Count -eq 0) {
    Write-Host "✗ cert-manager not found. Installing..." -ForegroundColor Red
    kubectl apply -f https://github.com/cert-manager/cert-manager/releases/download/v1.18.2/cert-manager.yaml
    Write-Host "Waiting for cert-manager to be ready (60s)..." -ForegroundColor Yellow
    Start-Sleep -Seconds 60
    Write-Host "✓ cert-manager installed" -ForegroundColor Green
} else {
    Write-Host "✓ cert-manager running" -ForegroundColor Green
}

# Apply ClusterIssuer
Write-Host "`n[3/7] Creating Let's Encrypt ClusterIssuer..." -ForegroundColor Yellow
kubectl apply -f k8s/cert-manager-clusterissuer.yaml
if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ ClusterIssuer created" -ForegroundColor Green
} else {
    Write-Host "✗ Failed to create ClusterIssuer" -ForegroundColor Red
}

# Delete old ingress
Write-Host "`n[4/7] Removing old ingress resources..." -ForegroundColor Yellow
kubectl delete ingress korenet-api -n korenet --ignore-not-found=true 2>&1 | Out-Null
kubectl delete ingress korenet-korenet-api -n korenet --ignore-not-found=true 2>&1 | Out-Null
Write-Host "✓ Old ingress removed" -ForegroundColor Green

# Delete old certificates (optional)
Write-Host "`n[5/7] Removing old/revoked certificates..." -ForegroundColor Yellow
kubectl delete secret korenet-api-tls -n korenet --ignore-not-found=true 2>&1 | Out-Null
kubectl delete secret wildcardcloudcert-nfw7x -n korenet --ignore-not-found=true 2>&1 | Out-Null
Write-Host "✓ Old certificates removed" -ForegroundColor Green

# Apply new configuration
Write-Host "`n[6/7] Applying fixed ingress configuration..." -ForegroundColor Yellow
kubectl apply -f k8s/korenet-api-fixed-ingress.yaml
if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ New ingress deployed" -ForegroundColor Green
} else {
    Write-Host "✗ Failed to deploy ingress" -ForegroundColor Red
    exit 1
}

# Wait and verify
Write-Host "`n[7/7] Waiting for certificate generation (90s)..." -ForegroundColor Yellow
Write-Host "     (Let's Encrypt may take 1-2 minutes to issue certificate)" -ForegroundColor Gray
Start-Sleep -Seconds 90

Write-Host "`n==================================================" -ForegroundColor Cyan
Write-Host "  Verification" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan

# Check certificate
Write-Host "`nCertificate Status:" -ForegroundColor Yellow
kubectl get certificate -n korenet

# Check ingress
Write-Host "`nIngress Status:" -ForegroundColor Yellow
kubectl get ingress korenet-api -n korenet

# Test endpoint
Write-Host "`nTesting Endpoint:" -ForegroundColor Yellow
try {
    $response = Invoke-WebRequest -Uri "https://api.korenet.cloud/health/ready" -UseBasicParsing -TimeoutSec 10
    if ($response.StatusCode -eq 200) {
        Write-Host "✓ API is responding! (HTTP $($response.StatusCode))" -ForegroundColor Green
    } else {
        Write-Host "✗ Unexpected status: $($response.StatusCode)" -ForegroundColor Red
    }
} catch {
    Write-Host "✗ API not yet accessible: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "   This may be normal if certificate generation is still in progress." -ForegroundColor Gray
    Write-Host "   Wait a few more minutes and test manually:" -ForegroundColor Gray
    Write-Host "   curl https://api.korenet.cloud/health/ready" -ForegroundColor Gray
}

Write-Host "`n==================================================" -ForegroundColor Cyan
Write-Host "Deployment Complete!" -ForegroundColor Green
Write-Host "==================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Next Steps:" -ForegroundColor Yellow
Write-Host "1. Monitor certificate: kubectl get certificate -n korenet -w" -ForegroundColor White
Write-Host "2. Check cert details: kubectl describe certificate api-korenet-cloud-tls -n korenet" -ForegroundColor White
Write-Host "3. Test endpoint: curl -v https://api.korenet.cloud/health/ready" -ForegroundColor White
Write-Host "4. View API docs: https://api.korenet.cloud/docs" -ForegroundColor White
Write-Host ""
Write-Host "If issues persist, check:" -ForegroundColor Yellow
Write-Host "- kubectl logs -n cert-manager deployment/cert-manager" -ForegroundColor White
Write-Host "- kubectl logs -n ingress-nginx deployment/ingress-nginx-controller" -ForegroundColor White
Write-Host "- See k8s/INGRESS_FIX_README.md for detailed troubleshooting" -ForegroundColor White
Write-Host ""
