#Requires -Version 7.0
# Estate latest-image aligner. Owner-directed 2026-11-30: every module, API, service and node runs the latest image
# of its own repository; anything that cannot run it is killed (parked at replicas=0 on latest, restore annotation),
# except live workloads on bank clusters, which roll back so bank connectivity is never cut.
param(
    [Parameter(Mandatory)] [string] $ReportFile,          # estate-image-currency report (Get-EstateImageCurrency.ps1)
    [Parameter(Mandatory)] [string] $OutFile,
    [ValidateSet('Canary', 'Wave')] [string] $Mode = 'Canary',
    [string[]] $ExcludeRepos = @('korenet-api'),
    [string[]] $OnlyRepos,
    [string[]] $SkipKeys = @(),                           # "context/namespace/Kind/name" already handled
    [int] $Throttle = 20,
    [int] $GateSeconds = 300,
    [switch] $Execute
)
$ErrorActionPreference = 'Stop'
$report = Get-Content $ReportFile -Raw | ConvertFrom-Json
$rows = $report.rows | Where-Object { $_.state -in 'BEHIND', 'TAG_NOT_FOUND' -and $_.repo -notin $ExcludeRepos }
if ($OnlyRepos) { $rows = $rows | Where-Object repo -in $OnlyRepos }

$targets = $rows | Group-Object { "$($_.context)/$($_.namespace)/$($_.resource)" } | Where-Object { $_.Name -notin $SkipKeys } | ForEach-Object {
    $f = $_.Group[0]
    [pscustomobject]@{
        key = $_.Name; context = $f.context; namespace = $f.namespace; resource = $f.resource
        replicas = [int]$f.replicas; ready = [int]$f.ready; bank = $f.context -like 'aks-korenet-banks-*'
        repos = @($_.Group.repo | Sort-Object -Unique)
        containers = @($_.Group | ForEach-Object {
            $tag = @($_.latestTags -split ',' | Where-Object { $_ })[0]
            $want = if ($tag) { "$($_.registry).azurecr.io/$($_.repo):$tag" } else { "$($_.registry).azurecr.io/$($_.repo)@$($_.latestDigest)" }
            [pscustomobject]@{ name = $_.container; previous = $_.image; want = $want; latestDigest = $_.latestDigest }
        })
    }
}
if ($Mode -eq 'Canary') {
    # One workload per repository: prefer a healthy, non-bank workload so the canary tests the image, not the cluster.
    $targets = $targets | Group-Object { $_.repos[0] } | ForEach-Object {
        $_.Group | Sort-Object { $_.bank }, { -not ($_.replicas -gt 0 -and $_.ready -gt 0) }, { $_.replicas -eq 0 } | Select-Object -First 1
    }
}
$targets = @($targets)
"mode=$Mode targets=$($targets.Count) containers=$(($targets | ForEach-Object { $_.containers.Count } | Measure-Object -Sum).Sum)"
if (-not $Execute) { $targets | ConvertTo-Json -Depth 6 | Set-Content $OutFile -Encoding utf8; return }

# Spread concurrent rollouts across clusters.
$targets = $targets | Group-Object context | ForEach-Object { $i = 0; foreach ($t in $_.Group) { $t | Add-Member -NotePropertyName ord -NotePropertyValue ($i++) -PassThru -Force } } | Sort-Object ord, context

$results = $targets | ForEach-Object -ThrottleLimit $Throttle -Parallel {
    $t = $_; $gate = $using:GateSeconds
    $kind, $name = $t.resource -split '/', 2
    $b = @('--context', $t.context, '-n', $t.namespace); $ref = "$($kind.ToLower())/$name"
    $rec = [ordered]@{ key = $t.key; repos = $t.repos; bank = $t.bank; replicas = $t.replicas; readyBefore = $t.ready; status = $null; detail = $null; logs = $null; previous = $null }
    $authErr = 'Unable to connect|kubelogin|getting credentials|i/o timeout|TLS handshake|MSAL'
    try {
        $live = kubectl @b get $ref -o json 2>&1 | Out-String | ConvertFrom-Json -AsHashtable
        $podSpec = if ($kind -eq 'CronJob') { $live['spec']['jobTemplate']['spec']['template']['spec'] } else { $live['spec']['template']['spec'] }
        $all = @($podSpec['containers']) + @($podSpec['initContainers']) | Where-Object { $_ }
        $pairs = @(); $prev = @()
        foreach ($c in $t.containers) {
            $cur = $all | Where-Object { $_['name'] -eq $c.name } | Select-Object -First 1
            if (-not $cur) { continue }
            if ($cur['image'] -eq $c.want -or $cur['image'] -like "*@$($c.latestDigest)") { continue }   # already latest (possibly moved by someone else)
            $pairs += "$($c.name)=$($c.want)"; $prev += "$($c.name)=$($cur['image'])"
        }
        $rec.previous = $prev -join ' '
        if (-not $pairs) { $rec.status = 'ALREADY_LATEST'; return [pscustomobject]$rec }
        $rep = if ($kind -eq 'DaemonSet') { 1 } elseif ($kind -eq 'CronJob') { 0 } else { [int]$live['spec']['replicas'] }
        kubectl @b annotate $ref --overwrite "kubernetes.io/change-cause=owner-directed 2026-11-30 estate latest-image policy; rollback: $($rec.previous)" 2>&1 | Out-Null
        if ($rep -eq 0) {
            $o = kubectl @b set image $ref @pairs 2>&1; if ($LASTEXITCODE) { throw "set image: $o" }
            $rec.status = 'IMAGE_SET_SCALED0'; return [pscustomobject]$rec
        }
        # Single-writer volumes cannot attach to a surge pod; such Deployments must replace pods in place.
        $hasPvc = @($live['spec']['template']['spec']['volumes'] | Where-Object { $_ -and $_['persistentVolumeClaim'] }).Count -gt 0
        if ($kind -eq 'Deployment' -and $hasPvc -and $live['spec']['strategy']['type'] -ne 'Recreate') {
            kubectl @b patch $ref --type=json -p '[{"op":"replace","path":"/spec/strategy","value":{"type":"Recreate"}}]' 2>&1 | Out-Null
            $rec.detail = 'strategy->Recreate (PVC); '
        }
        $o = kubectl @b set image $ref @pairs 2>&1; if ($LASTEXITCODE) { throw "set image: $o" }
        $g = if ($t.ready -eq 0) { [Math]::Min(150, $gate) } else { $gate }
        for ($i = 1; $i -le 4; $i++) {
            $rs = kubectl @b rollout status $ref --timeout="$($g)s" 2>&1; $code = $LASTEXITCODE
            if ($code -eq 0 -or ($rs -join ' ') -notmatch $authErr) { break }
            Start-Sleep -Seconds (10 * $i)
        }
        if ($code -eq 0) { $rec.status = 'UPDATED'; return [pscustomobject]$rec }
        if (($rs -join ' ') -match $authErr) { $rec.status = 'UNVERIFIED'; $rec.detail = "$(($rs | Select-Object -Last 1))"; return [pscustomobject]$rec }
        $rec.detail = "$($rec.detail)$(($rs | Select-Object -Last 1))"
        # Capture why the new pods fail, so missing variables can be supplied.
        $sel = ($live['spec']['selector']['matchLabels'].GetEnumerator() | ForEach-Object { "$($_.Key)=$($_.Value)" }) -join ','
        $pod = kubectl @b get pods -l $sel --sort-by=.metadata.creationTimestamp -o name 2>$null | Select-Object -Last 1
        if ($pod) {
            $lg = kubectl @b logs $pod --all-containers --tail=25 --previous 2>$null
            if (-not $lg) { $lg = kubectl @b logs $pod --all-containers --tail=25 2>$null }
            $ev = kubectl @b get events --field-selector "involvedObject.name=$($pod -replace '^pod/','')" -o jsonpath='{range .items[*]}{.reason}: {.message}{"\n"}{end}' 2>$null | Select-Object -Last 4
            $rec.logs = (@($lg | Select-String -Pattern 'Exception|error|fail|required|missing|not configured|FATAL|denied|Unhandled' | Select-Object -Last 6 | ForEach-Object { "$_".Trim() }) + @($ev)) -join ' || '
        }
        if (($t.bank -or $t.context -eq 'akskoreneet') -and $t.ready -gt 0) {
            kubectl @b rollout undo $ref 2>&1 | Out-Null; $rec.status = if ($t.bank) { 'ROLLED_BACK_BANK' } else { 'ROLLED_BACK_PRIMARY' }
        } else {
            kubectl @b annotate $ref --overwrite "korenet.cloud/standby-restore-replicas=$rep" "korenet.cloud/standby-restore-image=$($rec.previous)" "korenet.cloud/standby-reason=failed-health-gate-on-latest" 2>&1 | Out-Null
            if ($kind -ne 'DaemonSet') { kubectl @b scale $ref --replicas=0 2>&1 | Out-Null; $rec.status = 'KILLED_PARKED' }
            else { kubectl @b rollout undo $ref 2>&1 | Out-Null; $rec.status = 'ROLLED_BACK_DAEMONSET' }
        }
    } catch { $rec.status = 'FAILED'; $rec.detail = "$_" }
    [pscustomobject]$rec
}
[ordered]@{ mode = $Mode; executedAtUtc = (Get-Date).ToUniversalTime().ToString('o'); results = @($results) } | ConvertTo-Json -Depth 6 | Set-Content $OutFile -Encoding utf8
@($results) | Group-Object status | Sort-Object Name | ForEach-Object { "$($_.Name): $($_.Count)" }
