# Quick API Pod Repair for 502 Errors
# Direct approach using deployment rollout
# Date: 2026-03-24

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "KoreNet API Quick Repair (502 Error)" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

Write-Host "[1] Force restarting korenet-api deployment..." -ForegroundColor Yellow
kubectl rollout restart deployment/korenet-api
Write-Host "" 

Write-Host "[2] Waiting for rollout to complete..." -ForegroundColor Yellow
kubectl rollout status deployment/korenet-api --timeout=60s
Write-Host ""

Write-Host "[3] Checking pod status..." -ForegroundColor Yellow
kubectl get pods | Select-String "korenet-api"
Write-Host ""

Write-Host "[4] Checking service status..." -ForegroundColor Yellow
kubectl get svc korenet-api
Write-Host ""

Write-Host "[5] Checking ingress status..." -ForegroundColor Yellow
kubectl get ingress korenet-api 2>&1
Write-Host ""

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Repair actions completed" -ForegroundColor Cyan  
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Next steps if 502 persists:" -ForegroundColor Yellow
Write-Host "  1. Run: kubectl logs -l app=korenet-api --tail=50" -ForegroundColor Gray
Write-Host "  2. Run: kubectl describe pod -l app=korenet-api" -ForegroundColor Gray
Write-Host "  3. Check: curl -I https://api.korenet.cloud/health" -ForegroundColor Gray
