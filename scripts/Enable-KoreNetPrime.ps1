#Requires -Version 7.0
<#
.SYNOPSIS
  Unblock KoreNet Prime in Teams and M365 Copilot for one or more users.

.EXAMPLE
  Connect-MicrosoftTeams
  pwsh -File Scripts/Enable-KoreNetPrime.ps1
  pwsh -File Scripts/Enable-KoreNetPrime.ps1 -UserPrincipalName bryan@korenet.cloud
#>
[CmdletBinding()]
param(
    [string[]]$UserPrincipalName = @('bryan@korenet.cloud'),
    [switch]$Everyone,
    [switch]$SkipGraphAuth
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
. (Join-Path $PSScriptRoot 'FleetTeamsAppAvailability.ps1')

if (-not $SkipGraphAuth) {
    & (Join-Path $PSScriptRoot 'Connect-FleetGraphSession.ps1') -Mode Enable
}

$manifestPath = Join-Path $root 'MSTeamsNotification.Module/TeamsAgentManifests/copilot-prime/manifest.json'
$manifest = Get-Content $manifestPath -Raw -Encoding utf8 | ConvertFrom-Json
$externalId = [string]$manifest.id
$displayName = [string]$manifest.name.short
$version = [string]$manifest.version

Write-Host "`n=== Enable $displayName (copilot-prime) ===" -ForegroundColor Cyan
Write-Host "Manifest id=$externalId version=$version" -ForegroundColor Gray

$filter = [uri]::EscapeDataString("externalId eq '$externalId'")
$resp = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=$filter&`$expand=appDefinitions"
$catalogApp = @($resp.value | Select-Object -First 1)
if (-not $catalogApp) {
  $next = 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?$filter=distributionMethod eq ''organization''&$expand=appDefinitions'
  while ($next -and -not $catalogApp) {
    $page = Invoke-MgGraphRequest -Method GET -Uri $next
    $catalogApp = @($page.value | Where-Object { $_.displayName -eq $displayName } | Select-Object -First 1)
    $next = $page.'@odata.nextLink'
  }
}
if (-not $catalogApp) {
    throw "KoreNet Prime not in tenant catalog. Publish first: pwsh -File Scripts/Deploy-TeamsFleetToTenant.ps1 -SkipBuild -CopilotProduction -Agent copilot-prime"
}

$teamsAppId = [string]$catalogApp.id
$pub = @($catalogApp.appDefinitions | Where-Object { $_.publishingState -eq 'published' })
$publishedVersion = @($pub | Sort-Object { [version]$_.version } -Descending | Select-Object -First 1 -ExpandProperty version)
if (-not $publishedVersion) { $publishedVersion = $version }

Write-Host "Catalog teamsAppId=$teamsAppId published=$publishedVersion" -ForegroundColor Gray

Connect-FleetTeamsAdmin

if ($Everyone) {
    Add-FleetAppTenantAvailability -TeamsAppId $teamsAppId -AllowEveryone -SkipConnect
} else {
    Add-FleetAppTenantAvailability `
        -TeamsAppId $teamsAppId `
        -ManifestAppId $externalId `
        -UserPrincipalName $UserPrincipalName `
        -InstallVersion $publishedVersion `
        -SkipConnect
}

Write-Host @"

Next steps:
  1. Wait 15-60 minutes for Copilot agent propagation (Microsoft backend delay is common).
  2. Teams: Apps > Built for your org > search '$displayName'
  3. Copilot: https://www.office.com/chat > Agents / GPTs > '$displayName'
  4. If still missing: Teams Admin Center > Manage apps > $displayName
     - Publishing state = Published
     - Users and groups > Availability = your user or Everyone
     - Org-wide app settings > Let users interact with custom apps = On

"@ -ForegroundColor Green
