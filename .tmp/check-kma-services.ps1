$services = @("lick", "sentinel", "sniffsniff", "hummingbird", "treasury", "escrow", "koreledger", "vale", "koredex", "koreguard", "koresettlement", "koreorchestrator", "posting", "clearing-sa")
$allPods = kubectl get pods -n korenet --no-headers 2>&1

foreach ($svc in $services) {
    $pods = $allPods | Where-Object { $_ -match "^${svc}[-0-9]" }
    if ($pods) { 
        $first = ($pods | Select-Object -First 1)
        $parts = $first -split "\s+"
        Write-Host "${svc}: $($parts[3]) / $($parts[4])"
    } else { 
        Write-Host "${svc}: NOT FOUND"
    }
}
