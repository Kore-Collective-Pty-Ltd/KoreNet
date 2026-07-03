#requires -Version 7
<#
 Read-only dead-letter inventory across all KoreNet Service Bus namespaces.
 Reports only queues/subscriptions with deadLetterMessageCount > 0.
 No messages are received, completed, or modified.
#>
$ErrorActionPreference = 'Continue'
$out = "C:\Code\korenetnew\_dlq_inventory.json"
$findings = [System.Collections.Generic.List[object]]::new()

$namespaces = az servicebus namespace list --query "[].{name:name, rg:resourceGroup}" -o json | ConvertFrom-Json

foreach ($ns in $namespaces) {
    Write-Host "== $($ns.name) ($($ns.rg)) =="

    # Queues
    $queues = az servicebus queue list --resource-group $ns.rg --namespace-name $ns.name --query "[].name" -o json 2>$null | ConvertFrom-Json
    foreach ($q in ($queues | Where-Object { $_ })) {
        $c = az servicebus queue show --resource-group $ns.rg --namespace-name $ns.name --name $q --query "countDetails.deadLetterMessageCount" -o tsv 2>$null
        if ($c -and [int]$c -gt 0) {
            $findings.Add([pscustomobject]@{ namespace=$ns.name; rg=$ns.rg; kind='queue'; entity=$q; sub=$null; deadLetter=[int]$c })
            Write-Host "   DLQ queue $q = $c" -ForegroundColor Yellow
        }
    }

    # Topics + subscriptions
    $topics = az servicebus topic list --resource-group $ns.rg --namespace-name $ns.name --query "[].name" -o json 2>$null | ConvertFrom-Json
    foreach ($t in ($topics | Where-Object { $_ })) {
        $subs = az servicebus topic subscription list --resource-group $ns.rg --namespace-name $ns.name --topic-name $t --query "[].name" -o json 2>$null | ConvertFrom-Json
        foreach ($s in ($subs | Where-Object { $_ })) {
            $c = az servicebus topic subscription show --resource-group $ns.rg --namespace-name $ns.name --topic-name $t --name $s --query "countDetails.deadLetterMessageCount" -o tsv 2>$null
            if ($c -and [int]$c -gt 0) {
                $findings.Add([pscustomobject]@{ namespace=$ns.name; rg=$ns.rg; kind='topic-sub'; entity=$t; sub=$s; deadLetter=[int]$c })
                Write-Host "   DLQ $t/$s = $c" -ForegroundColor Yellow
            }
        }
    }
}

$findings | ConvertTo-Json -Depth 4 | Set-Content $out
Write-Host ""
Write-Host "=== SUMMARY: entities with dead-letter backlog ==="
$findings | Sort-Object deadLetter -Descending | Format-Table namespace, kind, entity, sub, deadLetter -Auto
Write-Host "Total entities with DLQ backlog: $($findings.Count) | written to $out"
