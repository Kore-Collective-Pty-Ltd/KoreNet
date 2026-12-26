#Requires -Version 7.0
# Read-only estate image-currency report (owner policy 2026-11-30: every module, API, service and node runs the
# latest image of its own repository). Compares every workload container across all reachable clusters with the
# most recently pushed manifest of the same ACR repository. Changes nothing.
param(
    [Parameter(Mandatory)] [string] $OutFile,
    [string[]] $Registries = @('korenetsacr', 'korenetsaacr'),
    [int] $Throttle = 10
)
$ErrorActionPreference = 'Stop'

$cfg = kubectl config view -o json | ConvertFrom-Json
$cc = @{}; foreach ($c in $cfg.contexts) { $cc[$c.name] = $c.context.cluster }
$cs = @{}; foreach ($c in $cfg.clusters) { $cs[$c.name] = $c.cluster.server }
# One reachable context per API server (non-admin preferred).
$contexts = @($cfg.contexts.name | Group-Object { $cs[$cc[$_]] } | ForEach-Object -ThrottleLimit $Throttle -Parallel {
    foreach ($c in @($_.Group | Sort-Object { $_ -like '*-admin' }, { $_.Length })) {
        kubectl --context $c get ns default --request-timeout=20s *> $null
        if ($LASTEXITCODE -eq 0) { return $c }
    }
})

$rows = @($contexts | ForEach-Object -ThrottleLimit $Throttle -Parallel {
    $c = $_
    $raw = kubectl --context $c get deploy,sts,ds,cronjob -A -o json --request-timeout=120s 2>$null
    try { $o = ($raw | Out-String) | ConvertFrom-Json -AsHashtable -ErrorAction Stop } catch { Write-Warning "inventory failed for $c"; return }
    foreach ($d in $o['items']) {
        $s = if ($d['kind'] -eq 'CronJob') { $d['spec']['jobTemplate']['spec']['template']['spec'] } else { $d['spec']['template']['spec'] }
        foreach ($ct in @($s['containers']) + @($s['initContainers'])) {
            if (-not $ct) { continue }
            $img = $ct['image']
            $m = [regex]::Match($img, '^(?<reg>[^/]+\.azurecr\.io)/(?<repo>[^:@]+)(?::(?<tag>[^@]+))?(?:@(?<dig>sha256:[0-9a-f]+))?$')
            [pscustomobject]@{
                context = $c; namespace = $d['metadata']['namespace']; resource = "$($d['kind'])/$($d['metadata']['name'])"
                container = $ct['name']; image = $img; replicas = $d['spec']['replicas']; ready = $d['status']['readyReplicas']
                registry = if ($m.Success) { $m.Groups['reg'].Value -replace '\.azurecr\.io$' } else { $null }
                repo = if ($m.Success) { $m.Groups['repo'].Value } else { $null }
                tag = if ($m.Success) { $m.Groups['tag'].Value } else { $null }
                digest = if ($m.Success) { $m.Groups['dig'].Value } else { $null }
            }
        }
    }
})

# All manifests per (registry, repo) referenced by the estate: newest push + tag->digest map.
$repos = @($rows | Where-Object { $_.registry -in $Registries } | Select-Object registry, repo -Unique)
$meta = $repos | ForEach-Object -ThrottleLimit 4 -Parallel {
    $r = $_
    $all = $null
    for ($i = 1; $i -le 3 -and -not $all; $i++) {
        $raw = az acr manifest list-metadata -r $r.registry -n $r.repo -o json 2>$null
        try { $all = ($raw | Out-String) | ConvertFrom-Json -ErrorAction Stop } catch { $all = $null }
        if ($all -is [string]) { $all = $null }
        if (-not $all) { Start-Sleep -Seconds (3 * $i) }
    }
    [pscustomobject]@{ key = "$($r.registry)/$($r.repo)"; manifests = @($all) }
}
$latest = @{}; $tagDigest = @{}
foreach ($m in $meta) {
    # Newest *tagged* manifest (or manifest list). Untagged single-platform children of a multi-arch list must never
    # be treated as "latest" - they can be the wrong CPU architecture (e.g. i386/arm64 children).
    $sorted = @($m.manifests | Sort-Object { [datetime]$_.lastUpdateTime } -Descending)
    $top = @($sorted | Where-Object { $_.tags -and @($_.tags).Count })[0]
    if (-not $top) { $top = @($sorted | Where-Object { -not $_.architecture })[0] }
    $latest[$m.key] = if ($top) { [pscustomobject]@{ digest = $top.digest; tags = @($top.tags); pushedUtc = $top.lastUpdateTime } }
    foreach ($x in $m.manifests) { foreach ($t in @($x.tags)) { if ($t) { $tagDigest["$($m.key):$t"] = $x.digest } } }
}

foreach ($row in $rows) {
    $key = "$($row.registry)/$($row.repo)"
    $l = $latest[$key]
    $state =
        if (-not $row.registry) { 'EXTERNAL' }
        elseif ($row.registry -notin $Registries) { 'OTHER_REGISTRY' }
        elseif (-not $l) { 'REPO_NOT_FOUND' }
        else {
            $d = if ($row.digest) { $row.digest } else { $tagDigest["$key`:$($row.tag)"] }
            if (-not $d) { 'TAG_NOT_FOUND' } elseif ($d -eq $l.digest) { 'LATEST' } else { 'BEHIND' }
        }
    $row | Add-Member -NotePropertyName state -NotePropertyValue $state
    $row | Add-Member -NotePropertyName latestTags -NotePropertyValue $(if ($l) { $l.tags -join ',' })
    $row | Add-Member -NotePropertyName latestDigest -NotePropertyValue $(if ($l) { $l.digest })
}

$report = [ordered]@{
    generatedUtc = (Get-Date).ToUniversalTime().ToString('o')
    policy = 'Every module, API, service and node runs the most recently pushed image of its own repository (owner, 2026-11-30).'
    clusters = $contexts.Count
    containers = $rows.Count
    summary = @($rows | Group-Object state | ForEach-Object { [ordered]@{ state = $_.Name; count = $_.Count } })
    behindByRepo = @($rows | Where-Object state -eq 'BEHIND' | Group-Object { "$($_.registry)/$($_.repo)" } | Sort-Object Count -Descending |
        ForEach-Object { [ordered]@{ repo = $_.Name; behind = $_.Count; latest = ($latest[$_.Name].tags -join ','); pushedUtc = $latest[$_.Name].pushedUtc } })
    rows = $rows
}
$report | ConvertTo-Json -Depth 6 | Set-Content $OutFile -Encoding utf8
"clusters=$($contexts.Count) containers=$($rows.Count) repos=$($repos.Count)"
$rows | Group-Object state | Sort-Object Count -Descending | ForEach-Object { "  $($_.Name): $($_.Count)" }
