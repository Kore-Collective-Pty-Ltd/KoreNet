#requires -Version 7
<#
    Normalizes every agent Teams manifest to schema 1.24 (the ceiling BELOW 1.25, at which
    Teams begins REQUIRING the 'supportsChannelFeatures' property for team-scoped apps).
    - Sets manifestVersion = 1.24 and the matching $schema URL.
    - Removes 'supportsChannelFeatures' (a 1.25+ property that is not viable in this tenant).
    - Defensively strips the invalid 'Files.Read.Group' / 'File.Read.Group' RSC perm.
    Idempotent; safe to re-run. Reversible (git).
#>
[CmdletBinding()]
param(
    [string]$ManifestRoot   = "$PSScriptRoot\..\MSTeamsNotification.Module\TeamsAgentManifests",
    [string]$TargetVersion  = '1.24',
    [string]$TargetSchema   = 'https://developer.microsoft.com/json-schemas/teams/v1.24/MicrosoftTeams.schema.json'
)

$ErrorActionPreference = 'Stop'
$correlationId = [guid]::NewGuid().ToString()

$dirs         = Get-ChildItem $ManifestRoot -Directory
$verChanged   = 0
$scfRemoved   = 0
$permStripped = 0
$changed      = @()

foreach ($d in $dirs) {
    $f = Join-Path $d.FullName 'manifest.json'
    if (-not (Test-Path $f)) { continue }

    $json      = Get-Content $f -Raw | ConvertFrom-Json
    $fileDirty = $false

    # 1. manifestVersion + $schema
    if ($json.manifestVersion -ne $TargetVersion) {
        $json.manifestVersion = $TargetVersion
        if ($json.PSObject.Properties.Name -contains '$schema') {
            $json.PSObject.Properties['$schema'].Value = $TargetSchema
        }
        $fileDirty = $true; $verChanged++
    }

    # 2. Remove supportsChannelFeatures (top-level and any bot-level copy)
    if ($json.PSObject.Properties.Name -contains 'supportsChannelFeatures') {
        $json.PSObject.Properties.Remove('supportsChannelFeatures')
        $fileDirty = $true; $scfRemoved++
    }
    if ($json.bots) {
        foreach ($bot in @($json.bots)) {
            if ($bot.PSObject.Properties.Name -contains 'supportsChannelFeatures') {
                $bot.PSObject.Properties.Remove('supportsChannelFeatures'); $fileDirty = $true
            }
        }
    }

    # 3. Strip invalid file-read RSC perm (defensive)
    if ($json.authorization.permissions.resourceSpecific) {
        $before = @($json.authorization.permissions.resourceSpecific)
        $after  = @($before | Where-Object { $_.name -ne 'Files.Read.Group' -and $_.name -ne 'File.Read.Group' })
        if ($after.Count -ne $before.Count) {
            $json.authorization.permissions.resourceSpecific = $after
            $fileDirty = $true; $permStripped++
        }
    }

    if ($fileDirty) {
        ($json | ConvertTo-Json -Depth 40) | Set-Content -Path $f -Encoding UTF8
        $changed += $d.Name
    }
}

$summary = [ordered]@{
    timestamp     = (Get-Date).ToUniversalTime().ToString('o')
    severity      = 'INFO'
    source        = 'Fix-ManifestSchemaVersion'
    correlationId = $correlationId
    message       = 'Manifest schema normalization complete'
    context       = [ordered]@{
        total        = $dirs.Count
        versionSet   = $verChanged
        scfRemoved   = $scfRemoved
        permStripped = $permStripped
        changed      = ($changed -join ',')
    }
}
($summary | ConvertTo-Json -Depth 6 -Compress)
Write-Host ""
Write-Host "manifestVersion set to $TargetVersion : $verChanged"
Write-Host "supportsChannelFeatures removed       : $scfRemoved"
Write-Host "invalid RSC perm stripped             : $permStripped"
Write-Host "changed files                         : $($changed.Count)"
