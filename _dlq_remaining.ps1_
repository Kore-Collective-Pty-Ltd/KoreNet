#requires -Version 7
# Sequential (no parallel) scan of the remaining Service Bus namespaces:
#  - locate any wise/transferwise entity
#  - report any queue/subscription DLQ backlog
# Read-only. Writes results to _dlq_remaining.txt
$ErrorActionPreference = 'Continue'
$log = "C:\Code\korenetnew\_dlq_remaining.txt"
"" | Set-Content $log

$targets = @(
    @{ ns='korenet';                 rg='KoreNet' },
    @{ ns='korenet-prod-sbus';       rg='korenetprod' },
    @{ ns='sb-jpm-module-prod';      rg='korenetprod' },
    @{ ns='korenet-bond-servicebus'; rg='korenetprod' },
    @{ ns='sb-korenet-mcp';          rg='korenetprod' },
    @{ ns='sb-korenet-cjyr25pvnbxgm';rg='korenet-eastus2' },
    @{ ns='sb-korenet-bffkoudglinj2';rg='korenet-southafricanorth' }
)

function Log($m) { $m | Tee-Object -FilePath $log -Append }

foreach ($t in $targets) {
    Log "== $($t.ns) =="
    $queues = az servicebus queue list --resource-group $t.rg --namespace-name $t.ns --query "[].name" -o tsv 2>$null
    foreach ($q in ($queues -split "`n" | Where-Object { $_ -and $_.Trim() })) {
        $q = $q.Trim()
        if ($q -match 'wise') { Log "  *** WISE QUEUE: $q" }
        $c = az servicebus queue show --resource-group $t.rg --namespace-name $t.ns --name $q --query "countDetails.deadLetterMessageCount" -o tsv 2>$null
        if ($c -and [int]$c -gt 0) { Log "  DLQ queue $q = $c" }
    }
    $topics = az servicebus topic list --resource-group $t.rg --namespace-name $t.ns --query "[].name" -o tsv 2>$null
    foreach ($tp in ($topics -split "`n" | Where-Object { $_ -and $_.Trim() })) {
        $tp = $tp.Trim()
        if ($tp -match 'wise') { Log "  *** WISE TOPIC: $tp" }
        $subs = az servicebus topic subscription list --resource-group $t.rg --namespace-name $t.ns --topic-name $tp --query "[].name" -o tsv 2>$null
        foreach ($s in ($subs -split "`n" | Where-Object { $_ -and $_.Trim() })) {
            $s = $s.Trim()
            $c = az servicebus topic subscription show --resource-group $t.rg --namespace-name $t.ns --topic-name $tp --name $s --query "countDetails.deadLetterMessageCount" -o tsv 2>$null
            if ($c -and [int]$c -gt 0) { Log "  DLQ $tp/$s = $c" }
        }
    }
}
Log "=== remaining scan done ==="
