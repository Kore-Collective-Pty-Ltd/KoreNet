#Requires -Version 7.0
<#
.SYNOPSIS
  Add all 37 production fleet manifest app IDs to Global Teams app permission policy.
#>
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifestRoot = Join-Path $root 'MSTeamsNotification.Module/TeamsAgentManifests'
$fleetApps = @(Get-ChildItem $manifestRoot -Directory |
    Where-Object { $_.Name -ne 'production_zips' -and (Test-Path (Join-Path $_.FullName 'declarative-agent-manifest.json')) } |
    ForEach-Object {
        $manifest = Get-Content (Join-Path $_.FullName 'manifest.json') -Raw -Encoding utf8 | ConvertFrom-Json
        [pscustomobject]@{
            Folder     = $_.Name
            ExternalId = [string]$manifest.id
            ShortName  = [string]$manifest.name.short
        }
    } | Sort-Object ExternalId -Unique)

function Get-TenantCatalogAppId {
    param(
        [string]$ExternalId,
        [string]$ShortName
    )
    $app = Get-TeamsApp -ExternalId $ExternalId -DistributionMethod organization -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $app -and -not [string]::IsNullOrWhiteSpace($ShortName)) {
        $app = Get-TeamsApp -DisplayName $ShortName -DistributionMethod organization -ErrorAction SilentlyContinue |
            Where-Object { $_.ExternalId -eq $ExternalId -or $_.DisplayName -eq $ShortName } |
            Select-Object -First 1
    }
    if (-not $app -or [string]::IsNullOrWhiteSpace([string]$app.Id)) {
        throw "Tenant catalog app not found for $ShortName ($ExternalId). Publish the app before enabling the Global policy."
    }
    return [string]$app.Id
}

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

$ids = @($fleetApps | ForEach-Object {
    $catalogId = Get-TenantCatalogAppId -ExternalId $_.ExternalId -ShortName $_.ShortName
    Write-Host "Resolved $($_.ShortName): teamsAppId=$catalogId externalId=$($_.ExternalId)" -ForegroundColor Gray
    $catalogId
} | Select-Object -Unique)
if ($ids.Count -ne $fleetApps.Count) {
    throw "Resolved $($ids.Count) unique tenant catalog app IDs for $($fleetApps.Count) fleet manifests."
}

$policy = Get-CsTeamsAppPermissionPolicy -Identity Global
$existing = @($policy.PrivateCatalogApps | ForEach-Object { [string]$_.Id })
$merged = @($existing + $ids) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | Select-Object -Unique
$apps = New-PrivateCatalogAppList -AppIds $merged
Set-CsTeamsAppPermissionPolicy -Identity Global -PrivateCatalogAppsType AllowedAppList -PrivateCatalogApps $apps
Write-Host "Global private catalog policy now allows $($merged.Count) apps (fleet production: $($ids.Count))" -ForegroundColor Green
