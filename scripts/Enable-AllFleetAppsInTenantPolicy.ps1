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

function New-PrivateCatalogAppList {
    param([string[]]$AppIds)
    $typeName = 'Microsoft.Teams.Policy.Administration.Cmdlets.Core.PrivateCatalogApp'
    if (-not ($typeName -as [type])) {
        throw "MicrosoftTeams module does not expose $typeName. Update it with: Install-Module MicrosoftTeams -Scope CurrentUser -Force"
    }
    @($AppIds | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | Select-Object -Unique | ForEach-Object {
        New-Object -TypeName $typeName -Property @{ Id = $_ }
    })
}

if (-not (Get-Module -ListAvailable MicrosoftTeams)) {
    throw 'Install MicrosoftTeams: Install-Module MicrosoftTeams -Scope CurrentUser'
}
Import-Module MicrosoftTeams -ErrorAction Stop
Connect-MicrosoftTeams -UseDeviceAuthentication -ErrorAction Stop | Out-Null

$policy = Get-CsTeamsAppPermissionPolicy -Identity Global
$existing = @($policy.PrivateCatalogApps | ForEach-Object { [string]$_.Id })
$merged = @($existing + $ids) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | Select-Object -Unique
$apps = New-PrivateCatalogAppList -AppIds $merged
Set-CsTeamsAppPermissionPolicy -Identity Global -PrivateCatalogAppsType AllowedAppList -PrivateCatalogApps $apps
Write-Host "Global private catalog policy now allows $($merged.Count) apps (fleet production: $($ids.Count))" -ForegroundColor Green
