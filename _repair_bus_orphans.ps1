$ErrorActionPreference = 'SilentlyContinue'
$ns = 'korenet-servicebus-premium'
$rg = 'korenetprod'

# Orphan topics had zero subscribers: events were discarded at the broker.
$orphans = Get-Content "$env:TEMP\_bus_orphans.txt" | Select-Object -Skip 3 | Where-Object { $_.Trim() }

# Bounded TTL so an undrained subscription cannot fill the namespace.
$ttl = 'P14D'
$subs = @('mcp-eventbus', 'two-way-hub')

$created = 0
$failed = @()
foreach ($t in $orphans) {
    $t = $t.Trim()
    foreach ($s in $subs) {
        $r = az servicebus topic subscription create `
            --namespace-name $ns -g $rg --topic-name $t --name $s `
            --default-message-time-to-live $ttl `
            --max-delivery-count 10 `
            --lock-duration PT1M `
            --query name -o tsv 2>&1
        if ($r -eq $s) { $created++ } else { $failed += "$t/$s" }
    }
}
$lines = @("CREATED=$created", "FAILED=$($failed.Count)")
$lines += $failed
$lines | Set-Content "$env:TEMP\_bus_repair.txt" -Encoding UTF8
Write-Output "repair complete: created=$created failed=$($failed.Count)"
