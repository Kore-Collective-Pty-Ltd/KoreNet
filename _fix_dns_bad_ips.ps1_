# Fix DNS A records: remove 20.36.34.132 and 52.226.139.55, ensure 172.191.98.135
# Target: korenet.cloud zone in RG korenetprod

$zone = "korenet.cloud"
$rg = "korenetprod"
$badIps = @("20.36.34.132", "52.226.139.55")
$goodIp = "172.191.98.135"

Write-Host "Loading all A records from zone $zone..."
$records = az network dns record-set a list --zone-name $zone --resource-group $rg -o json | ConvertFrom-Json

$toFix = $records | Where-Object {
    $hasGoodIp = $_.ARecords.ipv4Address -contains $goodIp
    $hasBadIp = ($_.ARecords.ipv4Address -contains "20.36.34.132") -or ($_.ARecords.ipv4Address -contains "52.226.139.55")
    $hasBadIp
}

Write-Host "Found $($toFix.Count) record sets with bad IPs."
Write-Host ""

foreach ($rec in $toFix) {
    $n = $rec.name
    $currentIps = $rec.ARecords.ipv4Address
    Write-Host "Processing: $n  [current IPs: $($currentIps -join ', ')]"

    # Remove each bad IP
    foreach ($bad in $badIps) {
        if ($currentIps -contains $bad) {
            Write-Host "  Removing $bad from $n"
            az network dns record-set a remove-record --zone-name $zone --resource-group $rg --record-set-name $n --ipv4-address $bad --keep-empty-record-set 2>&1 | Out-Null
        }
    }

    # Add good IP if not already present
    if (-not ($currentIps -contains $goodIp)) {
        Write-Host "  Adding $goodIp to $n"
        az network dns record-set a add-record --zone-name $zone --resource-group $rg --record-set-name $n --ipv4-address $goodIp 2>&1 | Out-Null
    }

    Write-Host "  Done: $n"
}

Write-Host ""
Write-Host "=== Verification: records that still contain bad IPs ==="
$verify = az network dns record-set a list --zone-name $zone --resource-group $rg -o json | ConvertFrom-Json
$stillBad = $verify | Where-Object {
    ($_.ARecords.ipv4Address -contains "20.36.34.132") -or ($_.ARecords.ipv4Address -contains "52.226.139.55")
}
if ($stillBad.Count -eq 0) {
    Write-Host "ALL CLEAN - no bad IPs remaining!"
} else {
    Write-Host "WARNING - $($stillBad.Count) records still have bad IPs:"
    $stillBad | ForEach-Object { Write-Host "  $($_.name): $($_.ARecords.ipv4Address -join ', ')" }
}

Write-Host "=DONE="
