#Requires -Version 7.0
# Regional fleet: owner-directed 2026-11-30 — options 2+3: regional clusters become standby on the latest image,
# umbrella services return to their own (latest) images, fully configured workloads roll to latest behind a health gate.
param(
    [Parameter(Mandatory)] [string] $ApiImage,
    [Parameter(Mandatory)] [string] $UmbrellaTag,
    [Parameter(Mandatory)] [string[]] $Contexts,
    [Parameter(Mandatory)] [string] $OutFile,
    [int] $Throttle = 12,
    [int] $GateSeconds = 600,
    [switch] $Execute
)
$ErrorActionPreference = 'Stop'
$registry = 'korenetsacr.azurecr.io'
$umbrella = '^(korenet-)?umbrella-(api|dashboard|evidence-worker|pdf-renderer|snapshotter)$'
$sbKeys = '^(SERVICEBUS_CONNECTION_STRING|AZURE_SERVICEBUS_CONNECTION_STRING|SERVICE_BUS_CONNECTION_STRING|ConnectionStrings__ServiceBus|ServiceBus__ConnectionString|AzureServiceBus__ConnectionString|MessageBus__ServiceBusConnectionString|MessageBus__ConnectionString|Messaging__ServiceBus__ConnectionString|SERVICE_BUS_NAMESPACE_FQDN|AZURE_SERVICEBUS_FQDN|AZURE_SERVICEBUS_NAMESPACE)$'
$redisKeys = '^(ConnectionStrings__Redis|Redis__ConnectionString|REDIS_CONNECTION_STRING)$'

$targets = $Contexts | ForEach-Object -ThrottleLimit $Throttle -Parallel {
    $c = $_; $sbKeys = $using:sbKeys; $redisKeys = $using:redisKeys; $umbrella = $using:umbrella
    $dep = kubectl --context $c get deploy -A -o json --request-timeout=90s 2>$null | ConvertFrom-Json -AsHashtable
    if (-not $dep) { return [pscustomobject]@{ context = $c; action = 'UNREACHABLE' } }
    $cms = kubectl --context $c get cm -A -o json 2>$null | ConvertFrom-Json -AsHashtable
    $secs = kubectl --context $c get secret -A -o json 2>$null | ConvertFrom-Json -AsHashtable
    $keda = kubectl --context $c get scaledobjects.keda.sh -A -o json 2>$null | ConvertFrom-Json -AsHashtable
    $cmSet = @{}; if ($cms) { foreach ($i in $cms['items']) { $cmSet["$($i['metadata']['namespace'])/$($i['metadata']['name'])"] = $true } }
    $secKeys = @{}
    if ($secs) { foreach ($i in $secs['items']) { $d = $i['data']; $secKeys["$($i['metadata']['namespace'])/$($i['metadata']['name'])"] = if ($d) { @($d.Keys | Where-Object { $d[$_] }) } else { @() } } }
    $kedaSet = @{}; if ($keda) { foreach ($i in $keda['items']) { $kedaSet["$($i['metadata']['namespace'])/$($i['spec']['scaleTargetRef']['name'])"] = $true } }

    foreach ($d in $dep['items']) {
        $s = $d['spec']['template']['spec']; $ns = $d['metadata']['namespace']; $name = $d['metadata']['name']
        $apiCts = @($s['containers']) + @($s['initContainers']) | Where-Object { $_ -and $_['image'] -match '/korenet-api[:@]' }
        $isUmbrella = $name -match $umbrella
        if (-not $apiCts -and -not $isUmbrella) { continue }
        $has = { param($pattern)
            foreach ($ct in @($s['containers'])) {
                foreach ($e in @($ct['env'])) {
                    if (-not $e -or $e['name'] -notmatch $pattern) { continue }
                    if ($e['value'] -and $e['value'] -notmatch '^(\$\{|#\{|placeholder$)') { return $true }
                    $r = if ($e['valueFrom']) { $e['valueFrom']['secretKeyRef'] }
                    if ($r -and $r['key'] -in $secKeys["$ns/$($r['name'])"]) { return $true }
                }
                foreach ($ef in @($ct['envFrom'])) {
                    if ($ef -and $ef['secretRef'] -and (@($secKeys["$ns/$($ef['secretRef']['name'])"]) -match $pattern)) { return $true }
                }
            }
            $false
        }
        $missing = @()
        foreach ($v in @($s['volumes'])) {
            if (-not $v) { continue }
            if ($v['configMap'] -and -not $v['configMap']['optional'] -and -not $cmSet["$ns/$($v['configMap']['name'])"]) { $missing += "cm:$($v['configMap']['name'])" }
            if ($v['secret'] -and -not $v['secret']['optional'] -and -not $secKeys.ContainsKey("$ns/$($v['secret']['secretName'])")) { $missing += "secret:$($v['secret']['secretName'])" }
        }
        $cmd = (@($apiCts) | ForEach-Object { @($_['command']) + @($_['args']) }) -join ' '
        $rep = [int]$d['spec']['replicas']
        $cts = if ($isUmbrella) { @($s['containers'])[0] } else { $apiCts }
        $want = if ($isUmbrella) { "$($using:registry)/umbrella-$($name -replace '^(korenet-)?umbrella-','')`:$($using:UmbrellaTag)" } else { $using:ApiImage }
        $pending = @($cts | Where-Object { $_['image'] -ne $want })
        $runnable = $isUmbrella -or ((& $has $sbKeys) -and (& $has $redisKeys) -and -not $missing)
        $ready = [int]$d['status']['readyReplicas']
        $action =
            if ($cmd -match 'gunicorn|uvicorn|python|node |npm ') { 'SKIP_NOT_API' }
            elseif (-not $pending) { if ($rep -gt 0 -and $ready -eq 0 -and -not $runnable) { 'STANDBY' } else { 'ALREADY_LATEST' } }
            elseif ($rep -eq 0) { 'IMAGE_ONLY' }
            elseif ($name -match 'umbrella-snapshotter$') { 'STANDBY' }
            elseif ($runnable) { 'ROLL_GATED' }
            else { 'STANDBY' }
        [pscustomobject]@{
            context = $c; namespace = $ns; name = $name; replicas = $rep; ready = $ready; umbrella = $isUmbrella
            container0 = @($s['containers'])[0]['name']
            want = $want; keda = [bool]$kedaSet["$ns/$name"]; missing = $missing; action = $action
            containers = @($pending | ForEach-Object { [pscustomobject]@{ name = $_['name']; previous = $_['image'] } })
        }
    }
}
$targets = @($targets)
"inventory: $($targets.Count)"; $targets | Group-Object action | Sort-Object Name | ForEach-Object { "  $($_.Name): $($_.Count)" }
if (-not $Execute) { $targets | ConvertTo-Json -Depth 5 | Set-Content $OutFile -Encoding utf8; return }

$work = $targets | Where-Object action -in 'IMAGE_ONLY', 'ROLL_GATED', 'STANDBY'
# Spread concurrent rollouts across clusters.
$work = $work | Group-Object context | ForEach-Object { $i = 0; foreach ($t in $_.Group) { $t | Add-Member -NotePropertyName ord -NotePropertyValue ($i++) -PassThru } } | Sort-Object ord, context
$results = $work | ForEach-Object -ThrottleLimit $Throttle -Parallel {
    $t = $_; $gate = $using:GateSeconds
    $b = @('--context', $t.context, '-n', $t.namespace); $ref = "deployment/$($t.name)"
    $prev = (@($t.containers) | ForEach-Object { "$($_.name)=$($_.previous)" }) -join ' '
    if (-not $prev) { $prev = "$($t.container0)=$($t.want)" }
    $pairs = @(@($t.containers) | ForEach-Object { "$($_.name)=$($t.want)" })
    $rec = [ordered]@{ context = $t.context; namespace = $t.namespace; resource = $ref; planned = $t.action; previous = $prev; previousReplicas = $t.replicas; image = $t.want; status = $null; detail = $null }
    $setImage = {
        if ($t.umbrella) {
            # Umbrella apps serve /health/live (the snapshotter serves no HTTP health); /healthz was an API-image probe.
            $probe = if ($t.name -match 'snapshotter') { 'null' } else { '{"httpGet":{"path":"/health/live","port":8080,"scheme":"HTTP"},"initialDelaySeconds":15,"periodSeconds":15,"timeoutSeconds":3,"failureThreshold":4}' }
            $patch = '{"spec":{"template":{"spec":{"containers":[{"name":"' + $t.container0 + '","livenessProbe":' + $probe + ',"readinessProbe":' + $probe + ',"startupProbe":null}]}}}}'
            $o = kubectl @b patch $ref --type=strategic -p $patch 2>&1; if ($LASTEXITCODE) { throw "probe patch: $o" }
        }
        if ($pairs) { $o = kubectl @b set image $ref @pairs 2>&1; if ($LASTEXITCODE) { throw "set image: $o" } }
    }
    $standby = {
        param($why)
        kubectl @b annotate $ref --overwrite "korenet.cloud/standby-restore-replicas=$($t.replicas)" "korenet.cloud/standby-restore-image=$prev" "korenet.cloud/standby-reason=$why" "kubernetes.io/change-cause=owner-directed 2026-11-30 regional standby on latest image ($why)" 2>&1 | Out-Null
        $o = kubectl @b scale $ref --replicas=0 2>&1; if ($LASTEXITCODE) { throw "scale: $o" }
        & $setImage
    }
    try {
        switch ($t.action) {
            'IMAGE_ONLY' {
                kubectl @b annotate $ref --overwrite "kubernetes.io/change-cause=owner-directed 2026-11-30 latest image (replicas=0); previous: $prev" 2>&1 | Out-Null
                & $setImage
                $rec.status = 'IMAGE_SET_SCALED0'
            }
            'STANDBY' { & $standby 'not-configured-for-current-image'; $rec.status = 'STANDBY'; $rec.detail = ($t.missing -join ',') }
            'ROLL_GATED' {
                kubectl @b annotate $ref --overwrite "kubernetes.io/change-cause=owner-directed 2026-11-30 latest image; rollback: $prev" 2>&1 | Out-Null
                & $setImage
                # Already serving nothing: a short gate suffices. Auth/connectivity errors are retried, never treated as failure.
                $g = if ($t.ready -eq 0) { [Math]::Min(150, $gate) } else { $gate }
                $authErr = 'Unable to connect|kubelogin|getting credentials|i/o timeout|TLS handshake|MSAL'
                for ($i = 1; $i -le 4; $i++) {
                    $rs = kubectl @b rollout status $ref --timeout="$($g)s" 2>&1; $code = $LASTEXITCODE
                    if ($code -eq 0 -or ($rs -join ' ') -notmatch $authErr) { break }
                    Start-Sleep -Seconds (10 * $i)
                }
                if ($code -eq 0) { $rec.status = 'UPDATED' }
                elseif (($rs -join ' ') -match $authErr) { $rec.status = 'UNVERIFIED'; $rec.detail = "$(($rs | Select-Object -Last 1))" }
                else {
                    # Latest-only policy: a workload that cannot run the latest image is parked at 0 on it, not reverted.
                    & $standby 'failed-health-gate-on-latest'
                    $rec.status = 'STANDBY_FAILED_GATE'; $rec.detail = "$(($rs | Select-Object -Last 1))"
                }
            }
        }
    } catch { $rec.status = 'FAILED'; $rec.detail = "$_" }
    [pscustomobject]$rec
}
$report = [ordered]@{ apiImage = $ApiImage; umbrellaTag = $UmbrellaTag; executedAtUtc = (Get-Date).ToUniversalTime().ToString('o'); skipped = @($targets | Where-Object action -in 'SKIP_NOT_API', 'UNREACHABLE'); results = @($results) }
$report | ConvertTo-Json -Depth 6 | Set-Content $OutFile -Encoding utf8
@($results) | Group-Object status | ForEach-Object { "$($_.Name): $($_.Count)" }
@($results) | Where-Object status -eq 'FAILED' | Select-Object -First 15 | ForEach-Object { "  FAILED $($_.context)/$($_.namespace)/$($_.resource): $($_.detail)" }
