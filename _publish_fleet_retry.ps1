#requires -Modules Microsoft.Graph.Authentication
<#
    Round-robin, crash-proof retry of org-catalog UPDATE for fleet agents that
    failed the initial publish with the intermittent RAI/BadRequest classifier.

    - Reads ERROR agents from _publish_fleet_results.json.
    - Pre-resolves each agent's catalog id (externalId match) + zip path ONCE.
    - Round-robin: each round makes ONE attempt per still-failing agent, so fresh
      dice rolls are spread over time (matches observed "landed round 4/7").
    - Per-attempt try/catch: one failure never aborts the batch.
    - UPDATE path only (safe: a failed update leaves prior published version live;
      only CREATE burns identities).
    - Always writes _publish_retry_results.json, even on partial completion.
#>
[CmdletBinding()]
param(
    [string]$ZipDir       = 'MSTeamsNotification.Module/TeamsAgentManifests/production_zips',
    [string]$Version      = '111.1.1',
    [string]$Tenant       = 'c44685be-fd01-4433-a3b6-c46d3e11b82c',
    [string]$ResultsFile  = '_publish_fleet_results.json',
    [int]$MaxRounds       = 12,
    [int]$DelaySeconds    = 5
)

Import-Module Microsoft.Graph.Authentication
Add-Type -AssemblyName System.IO.Compression.FileSystem

function Get-ManifestIdFromZip {
    param([string]$ZipPath)
    try {
        $archive = [System.IO.Compression.ZipFile]::OpenRead($ZipPath)
        try {
            $entry = $archive.Entries | Where-Object { $_.FullName -eq 'manifest.json' }
            if (-not $entry) { return $null }
            $reader = New-Object System.IO.StreamReader($entry.Open())
            try { $json = $reader.ReadToEnd() } finally { $reader.Close() }
        } finally { $archive.Dispose() }
        return (($json | ConvertFrom-Json).id.ToString().ToLower())
    } catch { return $null }
}

Connect-MgGraph -TenantId $Tenant -Scopes @('AppCatalog.ReadWrite.All') -NoWelcome | Out-Null
$ctx = Get-MgContext
Write-Host "Connected: $($ctx.Account)"

# catalog index by externalId
$catalog = @(); $uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$select=id,displayName,externalId"
do { $resp = Invoke-MgGraphRequest -Method GET -Uri $uri -OutputType PSObject; $catalog += $resp.value; $uri = $resp.'@odata.nextLink' } while ($uri)
$byExt = @{}
foreach ($app in $catalog) { $k = ("$($app.externalId)").ToLower(); if ($k -and -not $byExt.ContainsKey($k)) { $byExt[$k] = $app } }

# zip index by manifest id
$zipById = @{}
foreach ($z in (Get-ChildItem (Join-Path $PSScriptRoot $ZipDir) -Filter "*v$Version.zip")) {
    $id = Get-ManifestIdFromZip $z.FullName
    if ($id) { $zipById[$id] = $z.FullName }
}

$prior  = Get-Content (Join-Path $PSScriptRoot $ResultsFile) -Raw | ConvertFrom-Json
$failed = @($prior | Where-Object { $_.status -eq 'ERROR' })
Write-Host "Failed agents to retry: $($failed.Count)  (max $MaxRounds rounds)"

# build work items
$work = New-Object System.Collections.Generic.List[object]
foreach ($f in $failed) {
    $extId = ("$($f.externalId)").ToLower()
    $app   = $byExt[$extId]
    $zip   = $zipById[$extId]
    if (-not $app -or -not $zip) {
        Write-Host ("  {0,-32} SKIP (app={1} zip={2})" -f $f.agent, [bool]$app, [bool]$zip)
        continue
    }
    $work.Add([pscustomobject]@{
        agent=$f.agent; externalId=$f.externalId
        uri="https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($app.id)/appDefinitions?`$requiresReview=false"
        zip=$zip; done=$false; attempts=0; status='pending'; lastErr=$null
    })
}

for ($round = 1; $round -le $MaxRounds; $round++) {
    $remaining = @($work | Where-Object { -not $_.done })
    if ($remaining.Count -eq 0) { break }
    Write-Host "--- round $round : $($remaining.Count) remaining ---"
    foreach ($w in $remaining) {
        $w.attempts++
        try {
            $sc = 0
            $null = Invoke-MgGraphRequest -Method POST -Uri $w.uri -InputFilePath $w.zip -ContentType 'application/zip' -OutputType Json -SkipHttpErrorCheck -StatusCodeVariable sc
            if ($sc -ge 200 -and $sc -lt 300) {
                $w.done = $true; $w.status = 'updated'; $w.lastErr = $null
                Write-Host ("    [OK]   {0,-30} round {1}" -f $w.agent, $round)
            } else {
                $w.status = 'RAI/BadRequest'; $w.lastErr = "HTTP $sc"
            }
        } catch {
            $w.status = 'exception'; $w.lastErr = ($_.Exception.Message -replace '\s+',' ').Trim()
        }
    }
    # persist progress each round
    $work | Select-Object agent,externalId,status,attempts,lastErr,done | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $PSScriptRoot '_publish_retry_results.json') -Encoding utf8
    if (@($work | Where-Object { -not $_.done }).Count -gt 0 -and $round -lt $MaxRounds) { Start-Sleep -Seconds $DelaySeconds }
}

$rec   = @($work | Where-Object done)
$stuck = @($work | Where-Object { -not $_.done })
Write-Host ""
Write-Host "==== RETRY SUMMARY ===="
Write-Host "  recovered: $($rec.Count) / $($work.Count)   still-failing: $($stuck.Count)"
$rec   | ForEach-Object { Write-Host ("    [OK]     {0,-30} attempts={1}" -f $_.agent, $_.attempts) }
$stuck | ForEach-Object { Write-Host ("    [STUCK]  {0,-30} {1} (attempts={2})" -f $_.agent, $_.lastErr, $_.attempts) }
$work | Select-Object agent,externalId,status,attempts,lastErr,done | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $PSScriptRoot '_publish_retry_results.json') -Encoding utf8
Write-Host "  results -> _publish_retry_results.json"
