$ErrorActionPreference = 'SilentlyContinue'
$ns = 'korenet-servicebus-premium'
$rg = 'korenetprod'
$topics = Get-Content "$env:TEMP\_topics.txt"
$orphans = @()
$withSubs = @()
foreach ($t in $topics) {
    $t = $t.Trim()
    if (-not $t) { continue }
    $subs = az servicebus topic subscription list --namespace-name $ns -g $rg --topic-name $t --query "[].name" -o tsv 2>$null
    $n = ($subs | Where-Object { $_ } | Measure-Object).Count
    if ($n -eq 0) { $orphans += $t } else { $withSubs += "$t|$n" }
}
$lines = @("WITH_CONSUMERS=$($withSubs.Count)", "ZERO_CONSUMERS=$($orphans.Count)", '--- ORPHANS ---')
$lines += $orphans
$lines | Set-Content -Path "$env:TEMP\_bus_orphans.txt" -Encoding UTF8
Write-Output "scan complete: $($withSubs.Count) wired, $($orphans.Count) orphaned"
