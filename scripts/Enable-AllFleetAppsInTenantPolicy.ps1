#Requires -Version 7.0
<#
.SYNOPSIS
  Add all 37 production fleet manifest app IDs to Global Teams app permission policy.
#>
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifestRoot = Join-Path $root 'MSTeamsNotification.Module/TeamsAgentManifests'
$ids = Get-ChildItem $manifestRoot -Directory |
    Where-Object { $_.Name -ne 'production_zips' -and (Test-Path (Join-Path $_.FullName 'declarative-agent-manifest.json')) } |
    ForEach-Object {
        (Get-Content (Join-Path $_.FullName 'manifest.json') -Raw -Encoding utf8 | ConvertFrom-Json).id
    } | Select-Object -Unique

if (-not (Get-Module -ListAvailable MicrosoftTeams)) {
    throw 'Install MicrosoftTeams: Install-Module MicrosoftTeams -Scope CurrentUser'
}
Import-Module MicrosoftTeams -ErrorAction Stop
Connect-MicrosoftTeams -ErrorAction Stop | Out-Null

$policy = Get-CsTeamsAppPermissionPolicy -Identity Global
$merged = @($policy.AllowedApps + $ids) | Select-Object -Unique
Set-CsTeamsAppPermissionPolicy -Identity Global -AllowedApps $merged
Write-Host "Global policy now allows $($merged.Count) apps (fleet production: $($ids.Count))" -ForegroundColor Green
