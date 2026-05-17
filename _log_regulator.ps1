$env:PATH = "C:\Users\BryanMaiden\.kube;" + $env:PATH
Write-Host "=== kore-regulator-packs ==="
kubectl logs kore-regulator-packs-5869b8496f-brbhp -n kore-system --previous --tail=30 2>&1
