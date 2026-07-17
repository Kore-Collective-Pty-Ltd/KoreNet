$bad = @('benjii-dashboard','command-dashboard','compliance-dashboard','dex-dashboard','exchange-dashboard','gbcc-dashboard','governance-dashboard','auth-dashboard','kore-jpm-callback-unifier','korechain-api','korechain-broadcaster','korechain-listener','korechain-rpc','korechain-validator','korechain-validators','koredex','koreexchange')
foreach ($d in $bad) {
    $pod = kubectl get pods -n default -l "app=$d" --sort-by=.metadata.creationTimestamp -o jsonpath='{.items[-1:].metadata.name}' 2>$null
    if (-not $pod) { Write-Host "$d :: NO-POD-BY-APP-LABEL"; continue }
    $reason = kubectl get pod $pod -n default -o jsonpath='{range .status.containerStatuses[*]}{.name}={.state.waiting.reason}{.state.terminated.reason}|{end}' 2>$null
    $msg = kubectl get pod $pod -n default -o jsonpath='{range .status.containerStatuses[*]}{.lastState.terminated.message}{.state.waiting.message}{end}' 2>$null
    if ($msg) { $msg = ($msg -replace "`r?`n", ' '); if ($msg.Length -gt 120) { $msg = $msg.Substring(0, 120) } }
    Write-Host "$d :: $reason :: $msg"
}
