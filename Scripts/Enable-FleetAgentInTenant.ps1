#Requires -Version 7.0
<#
.SYNOPSIS
  Make a published KoreNet fleet agent available in Teams and M365 Copilot for users.

.DESCRIPTION
  Catalog publish (Deploy-TeamsFleetToTenant.ps1) alone does not surface LOB apps to users.
  This script:
    1. Resolves the tenant catalog teamsAppId from manifest externalId (botId)
    2. Adds the app to the Global Teams app permission policy allow-list (MicrosoftTeams admin)
    3. Installs the app in personal scope for specified user(s) via Microsoft Graph

.PARAMETER Agent
  Fleet folder slug, e.g. copilot-prime

.PARAMETER UserPrincipalName
  User(s) to install for. Defaults to signed-in Graph user.

.PARAMETER SkipPolicy
  Skip Teams admin permission-policy update (install only).

.PARAMETER SkipInstall
  Skip personal-scope installation (policy only).

.EXAMPLE
  pwsh -File Scripts/Enable-FleetAgentInTenant.ps1 -Agent copilot-prime
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string]$Agent,
    [string[]]$UserPrincipalName = @(),
    [switch]$Everyone,
    [switch]$SkipPolicy,
    [switch]$SkipInstall,
    [switch]$SkipGraphAuth,
    [switch]$ValidateOnly
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifestPath = Join-Path $root "MSTeamsNotification.Module/TeamsAgentManifests/$Agent/manifest.json"
if (-not (Test-Path $manifestPath)) { throw "Manifest not found: $manifestPath" }

$manifest = Get-Content $manifestPath -Raw -Encoding utf8 | ConvertFrom-Json
$externalId = [string]$manifest.id
$displayName = [string]$manifest.name.short

function Ensure-GraphSession {
    if ($SkipGraphAuth) { return }
    $connectScript = Join-Path $PSScriptRoot 'Connect-FleetGraphSession.ps1'
    if (-not (Test-Path $connectScript)) { throw "Missing $connectScript" }
    & $connectScript -Mode Enable
}

function Get-CatalogTeamsApp {
    param([string]$ExternalId, [string]$ShortName)
    $filter = [uri]::EscapeDataString("externalId eq '$ExternalId'")
    try {
        $resp = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=$filter&`$expand=appDefinitions"
        if (@($resp.value).Count -gt 0) { return $resp.value[0] }
    } catch { }

    $next = 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?$filter=distributionMethod eq ''organization''&$expand=appDefinitions'
    while ($next) {
        $page = Invoke-MgGraphRequest -Method GET -Uri $next
        foreach ($app in @($page.value)) {
            if ($app.externalId -eq $ExternalId -or $app.displayName -eq $ShortName) { return $app }
        }
        $next = $page.'@odata.nextLink'
    }
    return $null
}

function Add-AppToGlobalPermissionPolicy {
    param(
        [string]$ManifestAppId,
        [string]$TeamsAppId,
        [string[]]$Targets,
        [string]$InstallVersion,
        [switch]$AllowEveryone
    )
    if (-not (Get-Module -ListAvailable MicrosoftTeams)) {
        Write-Host '[WARN] MicrosoftTeams module not installed; skipping permission policy update.' -ForegroundColor Yellow
        Write-Host '       Install-Module MicrosoftTeams -Scope CurrentUser' -ForegroundColor DarkGray
        Write-Host '       Or in Teams Admin Center: Manage apps > assign Users and groups' -ForegroundColor DarkGray
        return $false
    }
    try {
        return Add-FleetAppTenantAvailability `
            -TeamsAppId $TeamsAppId `
            -ManifestAppId $ManifestAppId `
            -UserPrincipalName $Targets `
            -InstallVersion $InstallVersion `
            -AllowEveryone:$AllowEveryone
    } catch {
        Write-Host "[WARN] App availability update failed: $($_.Exception.Message)" -ForegroundColor Yellow
        Write-Host '       Continuing with personal-scope Graph install.' -ForegroundColor DarkGray
        return [pscustomobject]@{ Success = $false; UsedAcm = $false; AcmInstall = $false }
    }
}

function Install-AppForUser {
    param(
        [string]$TeamsAppId,
        [string]$Upn,
        [string]$ExpectedVersion
    )
    $body = @{
        'teamsApp@odata.bind' = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$TeamsAppId"
    } | ConvertTo-Json -Compress

    $encodedUser = [uri]::EscapeDataString($Upn)
    $uri = "https://graph.microsoft.com/v1.0/users/$encodedUser/teamwork/installedApps"
    try {
        $null = Invoke-MgGraphRequest -Method POST -Uri $uri -Body $body -ContentType 'application/json'
    } catch {
        $msg = $_.Exception.Message
        if ($msg -notmatch 'already exists|Conflict') {
            Write-Host '  [FAIL] Personal installation request was rejected; installation is not verified.' -ForegroundColor Red
            return $false
        }
    }
    try {
        $next = "$uri`?`$expand=teamsApp,teamsAppDefinition"
        while ($next) {
            $page = Invoke-MgGraphRequest -Method GET -Uri $next
            if ($null -eq $page.value) { throw 'Incomplete installation response' }
            foreach ($installation in @($page.value)) {
                if ($installation.teamsApp.id -eq $TeamsAppId -and
                    $installation.teamsAppDefinition.version -eq $ExpectedVersion) {
                    Write-Host '  [OK] Personal app identity and version verified.' -ForegroundColor Green
                    return $true
                }
            }
            $next = $page.'@odata.nextLink'
            if ($next -and -not $next.StartsWith("https://graph.microsoft.com/v1.0/users/$encodedUser/teamwork/installedApps", [StringComparison]::Ordinal)) {
                throw 'Installation pagination escaped the target user'
            }
        }
        Write-Host '  [FAIL] Expected personal app identity/version was not observed.' -ForegroundColor Red
        return $false
    } catch {
        Write-Host '  [FAIL] Personal installation read-back failed; installation is not verified.' -ForegroundColor Red
        return $false
    }
}

if ($ValidateOnly) { return }

# Availability is a separate policy operation. Validation and explicit
# install-only requests do not require retired tenant-wide administration tooling.
if (-not $SkipPolicy) {
    $availabilityHelper = Join-Path $PSScriptRoot 'FleetTeamsAppAvailability.ps1'
    if (-not (Test-Path -LiteralPath $availabilityHelper -PathType Leaf)) {
        throw 'Tenant availability helper is missing; no policy or personal installation was attempted. Restore reviewed tooling or explicitly select -SkipPolicy for install-only.'
    }
    . $availabilityHelper
}

Write-Host "`n=== Enable fleet agent in Teams/Copilot: $displayName ($Agent) ===" -ForegroundColor Cyan
Ensure-GraphSession

$catalogApp = Get-CatalogTeamsApp -ExternalId $externalId -ShortName $displayName
if (-not $catalogApp) {
    throw "App not in tenant catalog. Publish first: pwsh -File Scripts/Deploy-TeamsFleetToTenant.ps1 -SkipBuild -CopilotProduction -Agent $Agent"
}

$teamsAppId = [string]$catalogApp.id
$pub = @($catalogApp.appDefinitions | Where-Object { $_.publishingState -eq 'published' })
Write-Host "Catalog: teamsAppId=$teamsAppId externalId=$externalId displayName=$($catalogApp.displayName)" -ForegroundColor Gray
Write-Host "Published versions: $(@($pub.version) -join ', ')" -ForegroundColor Gray

$publishedVersion = @($pub | Sort-Object { [version]$_.version } -Descending | Select-Object -First 1)
if (-not $publishedVersion) { $publishedVersion = [string]$manifest.version }
else { $publishedVersion = [string]$publishedVersion.version }

$policyResult = [pscustomobject]@{ Success = $false; UsedAcm = $false; AcmInstall = $false }
if (-not $SkipPolicy) {
    Write-Host "`n[1/2] Updating app availability (ACM or legacy policy)..." -ForegroundColor Yellow
    if ($Everyone) {
        $policyResult = Add-AppToGlobalPermissionPolicy `
            -ManifestAppId $externalId `
            -TeamsAppId $teamsAppId `
            -InstallVersion $publishedVersion `
            -AllowEveryone
    } else {
        $policyTargets = @($UserPrincipalName)
        if ($policyTargets.Count -eq 0) {
            $me = Invoke-MgGraphRequest -Method GET -Uri 'https://graph.microsoft.com/v1.0/me'
            $policyTargets = @([string]$me.userPrincipalName)
        }
        $policyResult = Add-AppToGlobalPermissionPolicy `
            -ManifestAppId $externalId `
            -TeamsAppId $teamsAppId `
            -Targets $policyTargets `
            -InstallVersion $publishedVersion
    }
}

if (-not $SkipInstall) {
    if ($Everyone) {
        if ($policyResult.UsedAcm -and $policyResult.AcmInstall) {
            Write-Host "`n[2/2] Org-wide install applied (ACM AppInstallType=Everyone). No per-user calls needed." -ForegroundColor DarkGray
            Write-Host "       Covers current AND future users. Allow ~15 minutes for propagation." -ForegroundColor DarkGray
        } else {
            Write-Host "`n[2/2] [WARN] Org-wide (-Everyone) install requires App Centric Management." -ForegroundColor Yellow
            Write-Host "       This tenant returned a legacy/no-ACM result; add the app to the Global" -ForegroundColor DarkGray
            Write-Host "       Teams app setup policy manually, or run without -Everyone to install per-user." -ForegroundColor DarkGray
            throw 'Org-wide installation was not established; cannot report Everyone installed.'
        }
    } elseif ($policyResult.UsedAcm -and $policyResult.AcmInstall) {
        Write-Host "`n[2/2] Skipping Graph personal install (ACM assignment + install pin already applied)." -ForegroundColor DarkGray
        Write-Host "       Allow ~15 minutes, then check Copilot > Agents or Teams > Built for your org." -ForegroundColor DarkGray
    } else {
    Write-Host "`n[2/2] Installing in personal scope..." -ForegroundColor Yellow
    $targets = @($UserPrincipalName)
    if ($targets.Count -eq 0) {
        $me = Invoke-MgGraphRequest -Method GET -Uri 'https://graph.microsoft.com/v1.0/me'
        $targets = @([string]$me.userPrincipalName)
    }
    $installed = 0
    foreach ($upn in $targets) {
        if (Install-AppForUser -TeamsAppId $teamsAppId -Upn $upn -ExpectedVersion $publishedVersion) { $installed++ }
    }
    Write-Host "Installed for $installed/$($targets.Count) user(s)." -ForegroundColor Cyan
    if ($installed -ne $targets.Count) { throw 'One or more personal installations failed verification.' }
    }
}

Write-Host @"

Done. In Teams: Apps > search '$displayName'
In Copilot: open Copilot > Agents / GPTs > search '$displayName' (not 'KoreNet Prime')

If still missing after ~15 minutes:
  Teams Admin Center > Teams apps > Manage apps > $displayName > Users and groups > Availability > assign your user/group
  Org-wide settings > Custom apps > 'Let users interact with custom apps' = On

"@ -ForegroundColor Green
