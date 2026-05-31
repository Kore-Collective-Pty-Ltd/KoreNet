$env:PATH = "C:\Users\BryanMaiden\.kube;" + $env:PATH
Write-Host "=== kore-verification-portal ==="
kubectl logs kore-verification-portal-74dc958bd4-2fzmk -n kore-system --previous --tail=30 2>&1
