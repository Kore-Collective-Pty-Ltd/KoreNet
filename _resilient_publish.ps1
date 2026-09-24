#requires -Version 7
<#
  Resilient UPDATE-only fleet publisher.
  - Publishes the fresh v90000.0.0 production zips to the tenant catalog.
  - Matches each zip to an EXISTING catalog app (externalId first, then displayName).
  - UPDATE path only (POST .../appDefinitions). NEVER creates a new app -> no RAI identity burn.
  - Retries each UPDATE up to 4x (RAI-intermittent), verifies persistence after publish.
  - Skips agents already persisted at target version. Continues past any per-agent failure.
#>
param(
    [string]$Target = '90000.0.0',
    [int]$MaxAttempts = 4
)
$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'Scripts\Connect-FleetGraphSession.ps1') -Mode Full

function Get-CatalogApps {
    $all = @()
    $next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
    while ($next) { $p = Invoke-MgGraphRequest -Method GET -Uri $next; $all += @($p.value); $next = $p.'@odata.nextLink' }
    return $all
}
function Max-Ver([object[]]$defs) {
    $pub = @($defs | Where-Object { $_.publishingState -eq 'published' } | ForEach-Object { $_.version })
    if (-not $pub) { $pub = @($defs | ForEach-Object { $_.version }) }
    ($pub | ForEach-Object { try { [version]$_ } catch { [version]'0.0.0' } } | Sort-Object -Descending | Select-Object -First 1)
}
function Read-ZipManifest([string]$Zip) {
    $tmp = Join-Path $env:TEMP ("rpz_" + [guid]::NewGuid().ToString('N'))
    Expand-Archive -Path $Zip -DestinationPath $tmp -Force
    $m = Get-Content (Join-Path $tmp 'manifest.json') -Raw | ConvertFrom-Json
    Remove-Item $tmp -Recurse -Force -EA SilentlyContinue
    [pscustomobject]@{ Id = [string]$m.id; Name = [string]$m.name.short; Version = [string]$m.version }
}

$pz = Join-Path $PSScriptRoot 'MSTeamsNotification.Module\TeamsAgentManifests\production_zips'
$zips = Get-ChildItem $pz -Filter '*-copilot-manifest-v90000.0.0.zip'
Write-Output "Fresh v$Target zips: $($zips.Count)"
$catalog = Get-CatalogApps
Write-Output "Catalog org apps: $($catalog.Count)`n"

$targetVer = [version]$Target
$done = @(); $stuck = @(); $noexist = @(); $skipped = @()

foreach ($z in ($zips | Sort-Object Name)) {
    $man = Read-ZipManifest $z.FullName
    $label = $man.Name
    # match: externalId == source id, else displayName == source short name
    $byExt = @($catalog | Where-Object { $_.externalId -eq $man.Id })
    $byName = @($catalog | Where-Object { $_.displayName -eq $man.Name })
    $candidates = if ($byExt.Count) { $byExt } elseif ($byName.Count) { $byName } else { @() }
    if (-not $candidates.Count) {
        Write-Output ("[NO-EXISTING] {0} (id={1}) - not in catalog; SKIP create to avoid RAI burn" -f $label, $man.Id)
        $noexist += $label; continue
    }
    # prefer highest-version candidate (the primary entry)
    $app = $candidates | Sort-Object { Max-Ver $_.appDefinitions } -Descending | Select-Object -First 1
    $cur = Max-Ver $app.appDefinitions
    if ($cur -ge $targetVer) {
        Write-Output ("[DONE]     {0} already at {1} (teamsAppId={2})" -f $label, $cur, $app.id)
        $skipped += $label; continue
    }
    $uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($app.id)/appDefinitions"
    $ok = $false; $lastErr = ''
    for ($i = 1; $i -le $MaxAttempts -and -not $ok; $i++) {
        try {
            Invoke-MgGraphRequest -Method POST -Uri $uri -InputFilePath $z.FullName -ContentType 'application/zip' | Out-Null
            Start-Sleep -Seconds 20
            # verify persistence
            $chk = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($app.id)?`$expand=appDefinitions"
            $now = Max-Ver $chk.appDefinitions
            if ($now -ge $targetVer) { $ok = $true; Write-Output ("[OK]       {0} -> {1} (attempt {2}, teamsAppId={3})" -f $label, $now, $i, $app.id) }
            else { $lastErr = "post-publish version still $now (RAI async-reject)"; Write-Output ("  ..{0} attempt {1}: {2}" -f $label, $i, $lastErr); Start-Sleep -Seconds 5 }
        } catch {
            $lastErr = ($_.ErrorDetails.Message); if (-not $lastErr) { $lastErr = $_.Exception.Message }
            $lastErr = ($lastErr -replace '\s+', ' ')
            if ($lastErr.Length -gt 140) { $lastErr = $lastErr.Substring(0, 140) }
            Write-Output ("  ..{0} attempt {1} FAIL: {2}" -f $label, $i, $lastErr); Start-Sleep -Seconds 5
        }
    }
    if ($ok) { $done += $label } else { $stuck += "$label ($lastErr)" }
}

Write-Output "`n=== SUMMARY ==="
Write-Output ("Newly published : {0}" -f $done.Count); $done | ForEach-Object { "   + $_" }
Write-Output ("Already at target: {0}" -f $skipped.Count)
Write-Output ("No catalog entry : {0}" -f $noexist.Count); $noexist | ForEach-Object { "   ? $_" }
Write-Output ("Still stuck (RAI/err): {0}" -f $stuck.Count); $stuck | ForEach-Object { "   ! $_" }
