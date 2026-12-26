#Requires -Version 7.0
# Read-only survey: per korenet-api workload on regional clusters, which ConfigMaps/Secrets it references
# that are missing, and whether it has a Service Bus connection source. Never prints secret values.
param([Parameter(Mandatory)][string]$OutFile, [int]$Throttle = 8)

$cfg = kubectl config view -o json | ConvertFrom-Json
$ctxCluster = @{}; foreach ($c in $cfg.contexts) { $ctxCluster[$c.name] = $c.context.cluster }
$clServer = @{}; foreach ($c in $cfg.clusters) { $clServer[$c.name] = $c.cluster.server }
# One reachable context per API server (non-admin preferred, admin as fallback).
$contexts = $cfg.contexts.name | Group-Object { $clServer[$ctxCluster[$_]] } | ForEach-Object -ThrottleLimit $Throttle -Parallel {
    $cands = @($_.Group | Sort-Object { $_ -like '*-admin' }, { $_.Length })
    if ($cands | Where-Object { $_ -eq 'akskoreneet' -or $_ -like 'aks-korenet-banks-*' }) { return }
    foreach ($c in $cands) { kubectl --context $c get ns default --request-timeout=20s *> $null; if ($LASTEXITCODE -eq 0) { return $c } }
    "UNREACHABLE:$($cands[0])"
}
$contexts | Where-Object { $_ -like 'UNREACHABLE:*' } | ForEach-Object { Write-Warning $_ }
$contexts = @($contexts | Where-Object { $_ -notlike 'UNREACHABLE:*' })

$sbKeys = '^(SERVICEBUS_CONNECTION_STRING|AZURE_SERVICEBUS_CONNECTION_STRING|SERVICE_BUS_CONNECTION_STRING|ConnectionStrings__ServiceBus|ServiceBus__ConnectionString|AzureServiceBus__ConnectionString|MessageBus__ServiceBusConnectionString|MessageBus__ConnectionString|Messaging__ServiceBus__ConnectionString|SERVICE_BUS_NAMESPACE_FQDN|AZURE_SERVICEBUS_FQDN|AZURE_SERVICEBUS_NAMESPACE|ServiceBus__NamespaceFqdn|Messaging__ServiceBus__NamespaceFqdn)$'

$rows = $contexts | ForEach-Object -ThrottleLimit $Throttle -Parallel {
    $c = $_; $sbKeys = $using:sbKeys
    $dep = kubectl --context $c get deploy -A -o json --request-timeout=60s 2>$null | ConvertFrom-Json
    if (-not $dep) { return [pscustomobject]@{ context = $c; error = 'unreachable' } }
    $cms = kubectl --context $c get cm -A -o json 2>$null | ConvertFrom-Json
    # Secret data keys can differ only by case, so parse as case-sensitive hashtables.
    $secs = kubectl --context $c get secret -A -o json 2>$null | ConvertFrom-Json -AsHashtable
    $cmSet = @{}; foreach ($i in $cms.items) { $cmSet["$($i.metadata.namespace)/$($i.metadata.name)"] = $true }
    $secKeys = @{}
    foreach ($i in $secs['items']) {
        $data = $i['data']
        $nonEmpty = if ($data) { @($data.Keys | Where-Object { $data[$_] }) } else { @() }
        $secKeys["$($i['metadata']['namespace'])/$($i['metadata']['name'])"] = $nonEmpty
    }
    foreach ($d in $dep.items) {
        $s = $d.spec.template.spec
        if (-not (@($s.containers) | Where-Object { $_.image -match '/korenet-api[:@]' })) { continue }
        $ns = $d.metadata.namespace
        $missCm = @(); $missSec = @()
        foreach ($v in @($s.volumes)) {
            if ($v.configMap -and -not $v.configMap.optional -and -not $cmSet["$ns/$($v.configMap.name)"]) { $missCm += $v.configMap.name }
            if ($v.secret -and -not $v.secret.optional -and -not $secKeys.ContainsKey("$ns/$($v.secret.secretName)")) { $missSec += $v.secret.secretName }
            foreach ($src in @($v.projected.sources)) {
                if ($src.configMap -and -not $src.configMap.optional -and -not $cmSet["$ns/$($src.configMap.name)"]) { $missCm += $src.configMap.name }
            }
        }
        $sb = $false
        foreach ($ct in @($s.containers) | Where-Object { $_.image -match '/korenet-api[:@]' }) {
            foreach ($e in @($ct.env)) {
                if ($e.name -notmatch $sbKeys) { continue }
                if ($e.value -and $e.value -notmatch '^(\$\{|#\{|placeholder$)') { $sb = $true }
                if ($e.valueFrom.secretKeyRef) {
                    $k = $secKeys["$ns/$($e.valueFrom.secretKeyRef.name)"]
                    if ($k -and $e.valueFrom.secretKeyRef.key -in $k) { $sb = $true }
                }
            }
            foreach ($ef in @($ct.envFrom)) {
                if ($ef.secretRef) {
                    $k = $secKeys["$ns/$($ef.secretRef.name)"]
                    if ($k) { if (@($k | Where-Object { $_ -match $sbKeys })) { $sb = $true } }
                    elseif (-not $ef.secretRef.optional) { $missSec += $ef.secretRef.name }
                }
            }
        }
        $ready = [int]$d.status.readyReplicas
        [pscustomobject]@{
            context = $c; namespace = $ns; name = $d.metadata.name; replicas = [int]$d.spec.replicas; ready = $ready
            image = (@($s.containers) | Where-Object { $_.image -match '/korenet-api' } | Select-Object -First 1).image -replace '.*korenet-api[:@]'
            hasServiceBus = $sb; missingConfigMaps = @($missCm | Sort-Object -Unique); missingSecrets = @($missSec | Sort-Object -Unique)
        }
    }
}
$rows | ConvertTo-Json -Depth 4 | Set-Content $OutFile -Encoding utf8
"contexts surveyed: $(@($contexts).Count); workloads: $(@($rows | Where-Object name).Count)"
