#requires -Version 7
<#
  Resilient UPDATE-ONLY fleet re-publish.
  - Publishes the fresh v90000.0.0 (auth None) production zips to the org catalog.
  - Matches each app by externalId (manifest.json id) -> existing teamsAppId, then
    POSTs a new appDefinition (UPDATE). NEVER creates/deletes (avoids the async-RAI
    identity burn documented in /memories/repo/teams-agent-rai-publishing.md).
  - Skips agents already live at the target version.
  - Retries the RAI "Jailbreak"/400 flaky classifier a few times, and CONTINUES past
    any per-agent failure instead of aborting the whole run.
#>
param(
    [string]$TargetVersion = '90000.0.0',
    [int]$MaxRetries = 4,
    [int]$RetryDelaySec = 20
)
$ErrorActionPreference = 'Stop'
$pz = Join-Path $PSScriptRoot 'MSTeamsNotification.Module\TeamsAgentManifests\production_zips'
& (Join-Path $PSScriptRoot 'Scripts\Connect-FleetGraphSession.ps1') -Mode Full

function Get-ExternalIdFromZip {
    param([string]$ZipPath)
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ([IO.Path]::GetRandomFileName())
    Expand-Archive -Path $ZipPath -DestinationPath $tmp -Force
    try { (Get-Content (Join-Path $tmp 'manifest.json') -Raw | ConvertFrom-Json).id } finally { Remove-Item $tmp -Recurse -Force -EA SilentlyContinue }
}

# --- 1. Snapshot org catalog: externalId -> {id, publishedVersions} ---
Write-Output 'Reading org catalog...'
$catalog = @{}
$next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
while ($next) {
    $page = Invoke-MgGraphRequest -Method GET -Uri $next
    foreach ($a in @($page.value)) {
        if ($a.externalId) {
            $pub = @($a.appDefinitions | Where-Object { $_.publishingState -eq 'published' } | ForEach-Object { $_.version })
            $catalog[[string]$a.externalId] = [pscustomobject]@{ Id = [string]$a.id; Name = [string]$a.displayName; Published = $pub }
        }
    }
    $next = $page.'@odata.nextLink'
}
Write-Output "Org catalog apps: $($catalog.Count)"

# --- 2. Publish (update) each fresh target-version zip ---
$zips = Get-ChildItem $pz -Filter "*-copilot-manifest-v$TargetVersion.zip" | Sort-Object Name
Write-Output "Target zips (v$TargetVersion): $($zips.Count)`n"

$done = @(); $skipDone = @(); $noEntry = @(); $failed = @()
foreach ($z in $zips) {
    $slug = ($z.Name -replace '-copilot-manifest-v.*$', '')
    $ext = Get-ExternalIdFromZip -ZipPath $z.FullName
    $app = $catalog[[string]$ext]
    if (-not $app) { Write-Output "  [SKIP-NOENTRY] $slug ext=$ext (not in catalog; would require CREATE - skipped to avoid RAI burn)"; $noEntry += $slug; continue }
    if ($app.Published -contains $TargetVersion) { Write-Output "  [ALREADY] $slug -> $($app.Name) already at v$TargetVersion"; $skipDone += $slug; continue }

    $uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$($app.Id)/appDefinitions"
    $ok = $false
    for ($attempt = 1; $attempt -le $MaxRetries -and -not $ok; $attempt++) {
        try {
            Invoke-MgGraphRequest -Method POST -Uri $uri -InputFilePath $z.FullName -ContentType 'application/zip' | Out-Null
            Write-Output "  [OK] $slug -> $($app.Name) updated to v$TargetVersion (attempt $attempt)"
            $done += $slug; $ok = $true
        } catch {
            $msg = $_.Exception.Message
            $rai = $msg -match '(?i)jailbreak|responsible ai|content|policy|RAI'
            if ($attempt -lt $MaxRetries -and $rai) {
                Write-Output "  [RETRY $attempt/$MaxRetries] $slug RAI/flaky: $($msg -replace '\s+',' ' | ForEach-Object { $_.Substring(0,[Math]::Min(90,$_.Length)) })"
                Start-Sleep -Seconds $RetryDelaySec
            } else {
                Write-Output "  [FAIL] $slug ($($msg -replace '\s+',' ' | ForEach-Object { $_.Substring(0,[Math]::Min(120,$_.Length)) }))"
                $failed += $slug
                break
            }
        }
    }
}

Write-Output "`n=== SUMMARY ==="
Write-Output "Updated now : $($done.Count) -> $($done -join ', ')"
Write-Output "Already live: $($skipDone.Count)"
Write-Output "No catalog entry (skipped): $($noEntry.Count) -> $($noEntry -join ', ')"
Write-Output "Failed      : $($failed.Count) -> $($failed -join ', ')"
