$env:PATH = "C:\Users\BryanMaiden\.kube;" + $env:PATH
$all = kubectl get pods -A 2>&1
$all | Where-Object { $_ -match "0/\d" -and $_ -notmatch "Completed" }
