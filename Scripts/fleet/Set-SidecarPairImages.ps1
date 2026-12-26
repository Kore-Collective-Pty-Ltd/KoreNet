#Requires -Version 7.0
# Owner-directed 2026-11-30: crm-portal / swift-dashboard pods carry an african-ai sidecar plus the app container.
# A past mass-repoint put korenet-api images on both. Restore each container to its own latest image, by name.
param(
    [Parameter(Mandatory)] [string[]] $Targets,   # "context/namespace/deployment"
    [Parameter(Mandatory)] [string] $OutFile,
    [string[]] $RevertOnFailContexts = @(),       # bank clusters: roll back instead of standby
    [int] $GateSeconds = 240
)
$images = @{
    'african-ai-sidecar' = 'korenetsacr.azurecr.io/korenet/african-ai-engine:77.7.7-lick'
    'crm-portal'         = 'korenetsacr.azurecr.io/crm-portal:20261130-9083ed2716-crypto'
    'swift-dashboard'    = 'korenetsacr.azurecr.io/swift-dashboard:77.7.7-lick'
}
$probe = @{ httpGet = @{ path = '/health'; port = 8080; scheme = 'HTTP' }; initialDelaySeconds = 20; periodSeconds = 15; timeoutSeconds = 5; failureThreshold = 4 }

$results = $Targets | ForEach-Object -ThrottleLimit 6 -Parallel {
    $ctx, $ns, $name = $_ -split '/'; $images = $using:images; $probe = $using:probe; $gate = $using:GateSeconds
    $b = @('--context', $ctx, '-n', $ns); $ref = "deployment/$name"
    $rec = [ordered]@{ target = $_; status = $null; previous = $null; detail = $null }
    try {
        $d = kubectl @b get $ref -o json | ConvertFrom-Json
        $ops = @(); $prev = @()
        for ($i = 0; $i -lt $d.spec.template.spec.containers.Count; $i++) {
            $c = $d.spec.template.spec.containers[$i]; $want = $images[$c.name]
            if (-not $want) { continue }
            $prev += "$($c.name)=$($c.image)"
            if ($c.image -ne $want) { $ops += @{ op = 'replace'; path = "/spec/template/spec/containers/$i/image"; value = $want } }
            if ($c.name -ne 'african-ai-sidecar') {
                # App containers run their image CMD on 8080 (services/<app>/k8s.yaml); the API's /healthz probe does not apply.
                if ($c.command) { $ops += @{ op = 'remove'; path = "/spec/template/spec/containers/$i/command" } }
                if ($c.args) { $ops += @{ op = 'remove'; path = "/spec/template/spec/containers/$i/args" } }
                $ops += @{ op = 'replace'; path = "/spec/template/spec/containers/$i/ports"; value = @(@{ containerPort = 8080; name = 'http'; protocol = 'TCP' }) }
                $ops += @{ op = 'replace'; path = "/spec/template/spec/containers/$i/readinessProbe"; value = $probe }
                $ops += @{ op = 'replace'; path = "/spec/template/spec/containers/$i/livenessProbe"; value = $probe }
                if ($c.startupProbe) { $ops += @{ op = 'remove'; path = "/spec/template/spec/containers/$i/startupProbe" } }
            }
        }
        $rec.previous = $prev -join ' '
        if (-not $ops) { $rec.status = 'ALREADY_LATEST'; return [pscustomobject]$rec }
        kubectl @b annotate $ref --overwrite "kubernetes.io/change-cause=owner-directed 2026-11-30 containers on own latest images; rollback: $($rec.previous)" 2>&1 | Out-Null
        $o = kubectl @b patch $ref --type=json -p (ConvertTo-Json -InputObject $ops -Depth 8 -Compress) 2>&1
        if ($LASTEXITCODE) { throw "patch: $o" }
        if ([int]$d.spec.replicas -eq 0) { $rec.status = 'IMAGE_SET_SCALED0'; return [pscustomobject]$rec }
        $rs = kubectl @b rollout status $ref --timeout="$($gate)s" 2>&1
        if ($LASTEXITCODE -eq 0) { $rec.status = 'UPDATED'; return [pscustomobject]$rec }
        $rec.detail = "$(($rs | Select-Object -Last 1))"
        if ($ctx -in $using:RevertOnFailContexts) {
            kubectl @b rollout undo $ref 2>&1 | Out-Null; $rec.status = 'ROLLED_BACK'
        } else {
            kubectl @b annotate $ref --overwrite "korenet.cloud/standby-restore-replicas=$($d.spec.replicas)" "korenet.cloud/standby-reason=failed-health-gate-on-latest" 2>&1 | Out-Null
            kubectl @b scale $ref --replicas=0 2>&1 | Out-Null; $rec.status = 'STANDBY_FAILED_GATE'
        }
    } catch { $rec.status = 'FAILED'; $rec.detail = "$_" }
    [pscustomobject]$rec
}
[ordered]@{ executedAtUtc = (Get-Date).ToUniversalTime().ToString('o'); images = $images; results = @($results) } | ConvertTo-Json -Depth 6 | Set-Content $OutFile -Encoding utf8
$results | ForEach-Object { "$($_.status) $($_.target) $($_.detail)" }
