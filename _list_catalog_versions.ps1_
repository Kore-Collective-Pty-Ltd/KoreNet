#requires -Version 7
# Read-only: list ALL appDefinition versions per fleet/org app, flag which are published,
# and highlight versions ABOVE the source manifest version (would block re-publish).
$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'Scripts\Connect-FleetGraphSession.ps1') -Mode Full

# Source manifest version (what we want to publish)
$src = '0.0.0'
$sampleDir = Get-ChildItem 'MSTeamsNotification.Module/TeamsAgentManifests' -Directory |
    Where-Object { Test-Path (Join-Path $_.FullName 'manifest.json') } | Select-Object -First 1
if ($sampleDir) { $src = (Get-Content (Join-Path $sampleDir.FullName 'manifest.json') -Raw | ConvertFrom-Json).version }
try { $srcVer = [version]$src } catch { $srcVer = [version]'0.0.0' }
Write-Output "SOURCE MANIFEST VERSION: $src"

$all = @()
$next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
while ($next) {
    $page = Invoke-MgGraphRequest -Method GET -Uri $next
    $all += @($page.value)
    $next = $page.'@odata.nextLink'
}
Write-Output "ORG CATALOG APPS: $($all.Count)"
Write-Output ''

$higher = @()
foreach ($a in ($all | Sort-Object displayName)) {
    $defs = @($a.appDefinitions)
    $verList = foreach ($d in $defs) {
        [pscustomobject]@{ ver = [string]$d.version; state = [string]$d.publishingState; defId = [string]$d.id }
    }
    $pubVers = @($verList | Where-Object { $_.state -eq 'published' } | ForEach-Object { $_.ver })
    $aboveSrc = @($verList | Where-Object { try { [version]$_.ver -gt $srcVer } catch { $false } })
    $flag = if ($aboveSrc.Count -gt 0) { '  <== HIGHER-THAN-SOURCE' } else { '' }
    Write-Output ("{0,-32} ext={1} pub=[{2}] all=[{3}]{4}" -f `
            $a.displayName, $a.externalId, ($pubVers -join ','), (($verList.ver | Select-Object -Unique) -join ','), $flag)
    foreach ($h in $aboveSrc) {
        $higher += [pscustomobject]@{ Name = $a.displayName; TeamsAppId = $a.id; ExternalId = $a.externalId; Version = $h.ver; State = $h.state; DefId = $h.defId }
    }
}

Write-Output ''
Write-Output "=== VERSIONS HIGHER THAN SOURCE ($src) — would block re-publish ==="
if ($higher.Count -eq 0) { Write-Output '  (none - safe to re-publish at source version)' }
else { $higher | Format-Table Name, Version, State, TeamsAppId, DefId -AutoSize | Out-String -Width 220 | Write-Output }
$higher | ConvertTo-Json -Depth 4 | Set-Content "$PSScriptRoot\_higher_versions.json"
Write-Output "Wrote _higher_versions.json ($($higher.Count) entries)"
