#!/usr/bin/env pwsh
# Health sweep across all deployed KoreNet clusters: pod phase counts in korenet ns.
$primaries = @('akskoreneet')
$saNorth   = @('akskoreneet-san-2')
$banks     = @('aks-korenet-banks-southafricanorth','aks-korenet-banks-ukwest','aks-korenet-banks-westeurope','aks-korenet-edge-ug')
$edges = (kubectl config get-contexts -o name 2>$null) |
    Where-Object { $_ -match '^akskoreneet-' -and $_ -notmatch '-admin$' -and $_ -ne 'akskoreneet-san-2' -and $_ -ne 'akskoreneet-eastus' }

$all = $primaries + $saNorth + $banks + $edges
$rows = @()
foreach ($ctx in $all) {
    $pods = kubectl --context $ctx get pods -n korenet --no-headers 2>&1
    if ($pods -match 'no such host|Unable to connect|NotFound|error') {
        $rows += [pscustomobject]@{ Cluster=$ctx; Running=0; Total=0; Note='unreachable/empty' }
        continue
    }
    $arr = @($pods | Where-Object { $_ -and $_ -notmatch '^error' })
    $total = $arr.Count
    $running = @($arr | Where-Object { ($_ -split '\s+')[2] -eq 'Running' -or ($_ -split '\s+')[2] -eq 'Completed' }).Count
    $bad = @($arr | Where-Object { ($_ -split '\s+')[2] -match 'ImagePull|ErrImage|CrashLoop|ConfigError|Error' }).Count
    $rows += [pscustomobject]@{ Cluster=$ctx; Running=$running; Total=$total; Bad=$bad }
}
$rows | Format-Table -AutoSize
$tc = ($rows | Measure-Object -Property Total -Sum).Sum
$rc = ($rows | Measure-Object -Property Running -Sum).Sum
$healthy = @($rows | Where-Object { $_.Total -gt 0 -and $_.Running -ge ($_.Total*0.5) }).Count
Write-Host "`nClusters with pods: $(@($rows | Where-Object {$_.Total -gt 0}).Count) | >=50% healthy: $healthy | total pods=$tc running=$rc"
