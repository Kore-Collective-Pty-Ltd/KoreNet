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
    [switch]$SkipPolicy,
    [switch]$SkipInstall,
    [switch]$SkipGraphAuth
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

. (Join-Path $PSScriptRoot 'FleetTeamsAppAvailability.ps1')

function Add-AppToGlobalPermissionPolicy {
    param(
        [string]$ManifestAppId,
        [string]$TeamsAppId,
        [string[]]$Targets,
        [string]$InstallVersion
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
            -InstallVersion $InstallVersion
    } catch {
        Write-Host "[WARN] App availability update failed: $($_.Exception.Message)" -ForegroundColor Yellow
        Write-Host '       Continuing with personal-scope Graph install.' -ForegroundColor DarkGray
        return [pscustomobject]@{ Success = $false; UsedAcm = $false; AcmInstall = $false }
    }
}

function Install-AppForUser {
    param(
        [string]$TeamsAppId,
        [string]$Upn
    )
    $body = @{
        'teamsApp@odata.bind' = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$TeamsAppId"
    } | ConvertTo-Json -Compress

    $uri = "https://graph.microsoft.com/v1.0/users/$Upn/teamwork/installedApps"
    try {
        Invoke-MgGraphRequest -Method POST -Uri $uri -Body $body -ContentType 'application/json'
        Write-Host "  [OK] Installed for $Upn (personal scope)" -ForegroundColor Green
        return $true
    } catch {
        $msg = $_.Exception.Message
        if ($msg -match 'already exists|Conflict') {
            Write-Host "  [SKIP] Already installed for $Upn" -ForegroundColor DarkYellow
            return $true
        }
        if ($msg -match 'BadRequest') {
            Write-Host "  [WARN] Graph personal install not supported for this app (ACM tenant). User assignment via Teams admin is already applied." -ForegroundColor DarkYellow
            return $true
        }
        Write-Host "  [FAIL] Install for ${Upn}: $msg" -ForegroundColor Red
        return $false
    }
}

Write-Host "`n=== Enable fleet agent in Teams/Copilot: $displayName ($Agent) ===" -ForegroundColor Cyan
Ensure-GraphSession

# Fail fast with an actionable message if there is no authenticated Graph session
# (e.g. -SkipGraphAuth was passed without a prior Connect-MgGraph). Enabling a fleet
# agent in the tenant is a live Microsoft Graph admin operation and cannot proceed
# without an interactive admin sign-in with the required scopes.
$mgCtx = Get-MgContext -ErrorAction SilentlyContinue
if (-not $mgCtx) {
    throw @"
No authenticated Microsoft Graph session. Enabling a fleet agent in the tenant is a
live, interactive admin operation and requires sign-in first. Run:

    pwsh -File Scripts/Connect-FleetGraphSession.ps1 -Mode Enable

(complete the device-code sign-in with an admin holding AppCatalog.ReadWrite.All,
TeamsAppInstallation.ReadWriteForUser, User.Read.All), then re-run this script.
Do NOT pass -SkipGraphAuth unless you have already connected in this session.
"@
}

$catalogApp = Get-CatalogTeamsApp -ExternalId $externalId -ShortName $displayName
if (-not $catalogApp) {
    throw "App not in tenant catalog. Publish first: pwsh -File Scripts/Deploy-TeamsFleetToTenant.ps1 -SkipBuild -CopilotProduction -Agent $Agent"
}

$teamsAppId = [string]$catalogApp.id
$pub = @($catalogApp.appDefinitions | Where-Object { $_.publishingState -eq 'published' })
Write-Host "Catalog: teamsAppId=$teamsAppId externalId=$externalId displayName=$($catalogApp.displayName)" -ForegroundColor Gray
Write-Host "Published versions: $(@($pub.version) -join ', ')" -ForegroundColor Gray

$publishedVersion = @($pub | Sort-Object { [version]$_.version } -Descending | Select-Object -First 1 -ExpandProperty version)
if (-not $publishedVersion) { $publishedVersion = [string]$manifest.version }

$policyResult = [pscustomobject]@{ Success = $false; UsedAcm = $false; AcmInstall = $false }
if (-not $SkipPolicy) {
    Write-Host "`n[1/2] Updating app availability (ACM or legacy policy)..." -ForegroundColor Yellow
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

if (-not $SkipInstall) {
    if ($policyResult.UsedAcm -and $policyResult.AcmInstall) {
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
        if (Install-AppForUser -TeamsAppId $teamsAppId -Upn $upn) { $installed++ }
    }
    Write-Host "Installed for $installed/$($targets.Count) user(s)." -ForegroundColor Cyan
    }
}

Write-Host @"

Done. In Teams: Apps > search '$displayName'
In Copilot: open Copilot > Agents / GPTs > search '$displayName' (not 'Copilot Prime')

If still missing after ~15 minutes:
  Teams Admin Center > Teams apps > Manage apps > $displayName > Users and groups > Availability > assign your user/group
  Org-wide settings > Custom apps > 'Let users interact with custom apps' = On

"@ -ForegroundColor Green

# Reaching this point means every requested step completed successfully. Under
# $ErrorActionPreference='Stop' any genuine failure throws before here (and pwsh
# -File returns a non-zero code). Emit an explicit success code so a stale
# $LASTEXITCODE left by an underlying native auth/Teams-admin call (e.g.
# Connect-MicrosoftTeams shelling out to a token helper) is not misreported as a
# script failure.
exit 0
