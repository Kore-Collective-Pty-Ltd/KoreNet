$env:PATH = "C:\Users\BryanMaiden\.kube;" + $env:PATH
$all = kubectl get pods -A 2>&1
$all | Where-Object { $_ -match "0/\d|Error|Crash|Evict|Unknown|Pending|ImagePull|Creating|Init" } | Select-Object -First 30
Write-Host "--- benjii image ---"
kubectl get pod -l "app.kubernetes.io/name=benjii" -o wide 2>&1 | Select-Object -First 5
Write-Host "--- prometheus ---"
kubectl get pod prometheus-98b9565cb-f2xwx -n kip-monitoring 2>&1
