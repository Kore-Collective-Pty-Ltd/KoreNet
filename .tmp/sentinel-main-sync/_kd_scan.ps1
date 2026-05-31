$kubectl = "C:\Users\BryanMaiden\.kube\kubectl.exe"

# Get crashing pods in default namespace
Write-Host "=== CRASHING PODS ==="
& $kubectl get pods -n default 2>&1 | Where-Object { $_ -match "CrashLoop|Error|BackOff|0/[1-9]" }

# Get logs from a sample crashing pod
Write-Host "`n=== BONDS POD LOGS ==="
& $kubectl logs -n default -l app=korenet-bonds --previous --tail=25 2>&1

Write-Host "`n=== BLOCKCHAIN MONITOR LOGS ==="
& $kubectl logs -n default blockchain-monitor-grpc-684f54fd5-2vw4j --previous --tail=25 2>&1

Write-Host "`n=== KORENET-API (korenet) POD LOGS ==="
& $kubectl logs -n default -l app=korenet --previous --tail=25 2>&1
