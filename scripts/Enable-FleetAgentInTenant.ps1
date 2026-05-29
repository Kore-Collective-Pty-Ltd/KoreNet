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
    [switch]$SkipInstall
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifestPath = Join-Path $root "MSTeamsNotification.Module/TeamsAgentManifests/$Agent/manifest.json"
if (-not (Test-Path $manifestPath)) { throw "Manifest not found: $manifestPath" }

$manifest = Get-Content $manifestPath -Raw -Encoding utf8 | ConvertFrom-Json
$externalId = [string]$manifest.id
$displayName = [string]$manifest.name.short

function Ensure-GraphSession {
    $scopes = @(
        'AppCatalog.Read.All',
        'TeamsAppInstallation.ReadWriteForUser',
        'User.Read.All'
    )
    Import-Module Microsoft.Graph.Authentication -ErrorAction Stop
    $ctx = Get-MgContext -ErrorAction SilentlyContinue
    $ok = $ctx -and ($scopes | ForEach-Object { $ctx.Scopes -contains $_ -or $ctx.Scopes -contains "https://graph.microsoft.com/$_" } | Where-Object { -not $_ }).Count -eq 0
    if (-not $ok) {
        Write-Host "Graph sign-in required (device code)." -ForegroundColor Yellow
        Connect-MgGraph -Scopes ($scopes -join ',') -UseDeviceAuthentication -NoWelcome
    }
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

function Add-AppToGlobalPermissionPolicy {
    param([string]$ManifestAppId)
    if (-not (Get-Module -ListAvailable MicrosoftTeams)) {
        Write-Host '[WARN] MicrosoftTeams module not installed; skipping permission policy update.' -ForegroundColor Yellow
        Write-Host '       Install-Module MicrosoftTeams -Scope CurrentUser' -ForegroundColor DarkGray
        Write-Host '       Or in Teams Admin Center: Manage apps > KoreNet Prime > Availability > assign users/groups' -ForegroundColor DarkGray
        return $false
    }
    Import-Module MicrosoftTeams -ErrorAction Stop
    try {
        $session = Get-PSSession | Where-Object { $_.ConfigurationName -eq 'Microsoft.Exchange' -or $_.Name -match 'Teams' } | Select-Object -First 1
        if (-not $session) {
            Write-Host 'Connecting Microsoft Teams admin (same tenant as Graph)...' -ForegroundColor Gray
            Connect-MicrosoftTeams -UseDeviceAuthentication -ErrorAction Stop | Out-Null
        }
    } catch {
        Write-Host "[WARN] Connect-MicrosoftTeams failed: $($_.Exception.Message)" -ForegroundColor Yellow
        return $false
    }

    $policy = Get-CsTeamsAppPermissionPolicy -Identity Global
    $allowed = @($policy.PrivateCatalogApps | ForEach-Object { [string]$_.Id })
    if ($allowed -contains $ManifestAppId) {
        Write-Host "  [OK] Global private catalog policy already allows $ManifestAppId" -ForegroundColor Green
        return $true
    }

    $newAllowed = @($allowed + $ManifestAppId) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | Select-Object -Unique
    $apps = New-PrivateCatalogAppList -AppIds $newAllowed
    Set-CsTeamsAppPermissionPolicy -Identity Global -PrivateCatalogAppsType AllowedAppList -PrivateCatalogApps $apps -ErrorAction Stop
    Write-Host "  [OK] Added $ManifestAppId to Global private catalog app permission policy ($($newAllowed.Count) allowed apps)" -ForegroundColor Green
    return $true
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
        Write-Host "  [FAIL] Install for ${Upn}: $msg" -ForegroundColor Red
        return $false
    }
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

if (-not $SkipPolicy) {
    Write-Host "`n[1/2] Updating Global app permission policy..." -ForegroundColor Yellow
    $null = Add-AppToGlobalPermissionPolicy -ManifestAppId $externalId
}

if (-not $SkipInstall) {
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

Write-Host @"

Done. In Teams: Apps > search '$displayName'
In Copilot: open Copilot > Agents / GPTs > search '$displayName' (not 'Copilot Prime')

If still missing after ~15 minutes:
  Teams Admin Center > Teams apps > Manage apps > $displayName > Users and groups > Availability > assign your user/group
  Org-wide settings > Custom apps > 'Let users interact with custom apps' = On

"@ -ForegroundColor Green
