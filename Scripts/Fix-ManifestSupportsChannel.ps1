#requires -Version 7
<#
    Ensures every team-scoped agent manifest at manifestVersion >= 1.25 declares the
    'supportsChannelFeatures' property (Teams rejects team-scope apps without it).
    Also defensively strips the invalid 'Files.Read.Group' / 'File.Read.Group' RSC perm.
    Idempotent; safe to re-run. Reversible (git).
#>
[CmdletBinding()]
param(
    [string]$ManifestRoot = "$PSScriptRoot\..\MSTeamsNotification.Module\TeamsAgentManifests",
    [string]$Tier = 'tier1'
)

$ErrorActionPreference = 'Stop'
$correlationId = [guid]::NewGuid().ToString()

function Test-TeamScope {
    param($manifest)
    $scopes = @()
    if ($manifest.bots)       { $scopes += ($manifest.bots       | ForEach-Object { $_.scopes }) }
    if ($manifest.staticTabs) { $scopes += ($manifest.staticTabs | ForEach-Object { $_.scopes }) }
    if ($manifest.configurableTabs) { return $true }  # config tabs are team-scoped by definition
    return ($scopes -contains 'team')
}

$dirs      = Get-ChildItem $ManifestRoot -Directory
$addedScf  = 0
$stripped  = 0
$skipped   = @()
$changed   = @()

foreach ($d in $dirs) {
    $f = Join-Path $d.FullName 'manifest.json'
    if (-not (Test-Path $f)) { continue }

    $json      = Get-Content $f -Raw | ConvertFrom-Json
    $fileDirty = $false

    # 1. Strip invalid file-read RSC perm (defensive)
    if ($json.authorization.permissions.resourceSpecific) {
        $before = @($json.authorization.permissions.resourceSpecific)
        $after  = @($before | Where-Object { $_.name -ne 'Files.Read.Group' -and $_.name -ne 'File.Read.Group' })
        if ($after.Count -ne $before.Count) {
            $json.authorization.permissions.resourceSpecific = $after
            $fileDirty = $true
            $stripped++
        }
    }

    # 2. Add supportsChannelFeatures for team-scoped apps that lack it
    $hasScf = $json.PSObject.Properties.Name -contains 'supportsChannelFeatures'
    if (-not $hasScf) {
        if (Test-TeamScope $json) {
            $json | Add-Member -NotePropertyName 'supportsChannelFeatures' -NotePropertyValue $Tier -Force
            $fileDirty = $true
            $addedScf++
        } else {
            $skipped += $d.Name
        }
    }

    if ($fileDirty) {
        ($json | ConvertTo-Json -Depth 40) | Set-Content -Path $f -Encoding UTF8
        $changed += $d.Name
    }
}

$summary = [pscustomobject]@{
    timestamp     = (Get-Date).ToUniversalTime().ToString('o')
    severity      = 'INFO'
    source        = 'Fix-ManifestSupportsChannel'
    correlationId = $correlationId
    message       = 'Manifest normalization complete'
    context       = @{
        total          = $dirs.Count
        supportsAdded  = $addedScf
        permStripped   = $stripped
        skippedNoTeam  = ($skipped -join ',')
        changed        = ($changed -join ',')
    }
}
$summary | ConvertTo-Json -Depth 6 -Compress
Write-Host ""
Write-Host "supportsChannelFeatures added : $addedScf"
Write-Host "invalid RSC perm stripped     : $stripped"
Write-Host "skipped (not team-scoped)     : $($skipped -join ', ')"
Write-Host "changed files                 : $($changed -join ', ')"
