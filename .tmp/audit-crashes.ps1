# Get all CrashLoopBackOff + 0/1 Running pods and collect logs
$pods = kubectl get pods -n korenet 2>&1
$crashingPods = @()

foreach ($line in $pods) {
    if ($line -match "CrashLoopBackOff|OOMKilled") {
        $parts = $line.ToString().Trim() -split '\s+'
        if ($parts.Count -ge 1) {
            $crashingPods += $parts[0]
        }
    }
}

Write-Host "=== CRASHING PODS ($($crashingPods.Count) total) ===" 
foreach ($pod in $crashingPods) {
    Write-Host ""
    Write-Host "--- $pod ---"
    $log = kubectl logs $pod -n korenet --previous --tail=10 2>&1
    foreach ($l in $log) { Write-Host $l }
}
