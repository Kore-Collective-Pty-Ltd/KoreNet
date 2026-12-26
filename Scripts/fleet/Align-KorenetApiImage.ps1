#Requires -Version 7.0
# Fleet-wide korenet-api image alignment. Owner-instructed 2026-11-30: "there should only be the latest api image".
param(
    [Parameter(Mandatory)] [string] $Image,
    [Parameter(Mandatory)] [string] $OutFile,
    [int] $Throttle = 8,
    [string[]] $Contexts,
    [switch] $Execute
)
$ErrorActionPreference = 'Stop'
if (-not $Contexts) {
    $Contexts = @('akskoreneet') + @(kubectl config get-contexts -o name | Where-Object { $_ -like 'aks-korenet-banks-*' -and $_ -notlike '*-admin' })
}

$targets = foreach ($c in $Contexts) {
    $raw = kubectl --context $c get deploy,statefulset,daemonset,cronjob -A -o json --request-timeout=60s 2>$null
    if ($LASTEXITCODE -ne 0) { Write-Warning "inventory failed for $c - skipped"; continue }
    foreach ($d in (($raw | Out-String) | ConvertFrom-Json).items) {
        $spec = if ($d.kind -eq 'CronJob') { $d.spec.jobTemplate.spec.template.spec } else { $d.spec.template.spec }
        $hits = @()
        foreach ($k in 'containers', 'initContainers') {
            foreach ($ct in @($spec.$k)) {
                if ($ct.image -match '/korenet-api[:@]' -and $ct.image -ne $Image) {
                    $hits += [pscustomobject]@{ name = $ct.name; previous = $ct.image; init = ($k -eq 'initContainers') }
                }
            }
        }
        if ($hits) {
            $ready = if ($d.kind -eq 'DaemonSet') { $d.status.numberReady } else { $d.status.readyReplicas }
            [pscustomobject]@{ context = $c; kind = $d.kind.ToLower(); namespace = $d.metadata.namespace; name = $d.metadata.name; replicas = $d.spec.replicas; readyBefore = [int]$ready; containers = $hits }
        }
    }
}
# Round-robin across clusters so concurrent surges are spread out rather than stacked on one cluster.
$targets = @($targets) | Group-Object context | ForEach-Object { $i = 0; foreach ($t in $_.Group) { $t | Add-Member -NotePropertyName ord -NotePropertyValue ($i++) -PassThru } } | Sort-Object ord, context
"targets: $(@($targets).Count) resources / $((@($targets) | ForEach-Object { $_.containers.Count } | Measure-Object -Sum).Sum) containers"
if (-not $Execute) { @($targets) | Group-Object context | ForEach-Object { "  $($_.Name): $($_.Count)" }; return }

$results = @($targets) | ForEach-Object -ThrottleLimit $Throttle -Parallel {
    $t = $_; $img = $using:Image
    $b = @('--context', $t.context, '-n', $t.namespace)
    $ref = "$($t.kind)/$($t.name)"
    $authErr = 'Unable to connect|kubelogin|getting credentials|i/o timeout|TLS handshake'
    $rec = [ordered]@{ context = $t.context; namespace = $t.namespace; resource = $ref; containers = $t.containers; status = $null; detail = $null }
    try {
        $prev = (@($t.containers) | ForEach-Object { "$($_.name)=$($_.previous)" }) -join ' '
        kubectl @b annotate $ref --overwrite "kubernetes.io/change-cause=owner-instructed 2026-11-30 fleet image alignment -> $img; rollback: $prev" 2>&1 | Out-Null
        $pairs = @(@($t.containers) | ForEach-Object { "$($_.name)=$img" })
        $out = kubectl @b set image $ref @pairs 2>&1
        if ($LASTEXITCODE -ne 0) { throw "set image: $out" }
        $workload = $t.kind -in 'deployment', 'statefulset', 'daemonset' -and $t.replicas -ne 0
        if ($workload -and $t.readyBefore -eq 0) {
            # Already serving nothing on the old image: rolling back would only restore a broken state, so no undo gate.
            $rs = kubectl @b rollout status $ref --timeout=180s 2>&1
            $rec.status = if ($LASTEXITCODE -eq 0) { 'UPDATED' } else { 'UPDATED_WAS_UNHEALTHY' }
            $rec.detail = "readyBefore=0; $(($rs | Select-Object -Last 1))"
            return [pscustomobject]$rec
        }
        if ($workload) {
            # Auth/connectivity errors (concurrent kubelogin refresh) are not rollout failures: retry, never undo on them.
            $code = 1; $rs = @()
            for ($i = 1; $i -le 4; $i++) {
                $rs = kubectl @b rollout status $ref --timeout=600s 2>&1
                $code = $LASTEXITCODE
                if ($code -eq 0 -or ($rs -join ' ') -notmatch $authErr) { break }
                Start-Sleep -Seconds (10 * $i)
            }
            if ($code -ne 0 -and ($rs -join ' ') -match $authErr) {
                $rec.status = 'UNVERIFIED'; $rec.detail = "image set; rollout status unreachable: $(($rs | Select-Object -Last 1))"
                return [pscustomobject]$rec
            }
            if ($code -ne 0) {
                $undo = kubectl @b rollout undo $ref 2>&1
                $rec.status = 'ROLLED_BACK'; $rec.detail = "rollout failed: $(($rs | Select-Object -Last 1)) | undo: $(($undo | Select-Object -Last 1))"
                return [pscustomobject]$rec
            }
        }
        $rec.status = 'UPDATED'
    } catch { $rec.status = 'FAILED'; $rec.detail = "$_" }
    [pscustomobject]$rec
}
$report = [ordered]@{ image = $Image; executedAtUtc = (Get-Date).ToUniversalTime().ToString('o'); results = $results }
$report | ConvertTo-Json -Depth 6 | Set-Content $OutFile -Encoding utf8
@($results) | Group-Object status | ForEach-Object { "$($_.Name): $($_.Count)" }
@($results) | Where-Object status -ne 'UPDATED' | ForEach-Object { "  $($_.status) $($_.context)/$($_.namespace)/$($_.resource): $($_.detail)" }
