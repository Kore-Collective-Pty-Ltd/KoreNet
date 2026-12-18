#Requires -Version 7.0
<#
.SYNOPSIS
  Make EVERY organization-published Teams app in the tenant catalog available and
  installed for everyone in Teams and M365 Copilot — not just the KoreNet fleet
  agents, but ALL line-of-business (custom / uploaded) Teams apps.

.DESCRIPTION
  The fleet-scoped scripts (Enable-AllFleetAgentsInTenant.ps1) only iterate the 52
  agent manifest folders. This script instead enumerates the LIVE tenant catalog
  (distributionMethod eq 'organization') so any Teams app already published to the
  org — fleet agent or otherwise — is surfaced to users.

  For every catalog app it:
    1. (-Everyone, preferred) Asserts App Centric Management availability + install
       for Everyone (Add-FleetAppTenantAvailability -AllowEveryone). Covers current
       AND future users in one call per app. Requires an ACM tenant.
    2. (-AllUsers) Enumerates every enabled member user and installs the app in each
       user's personal scope via Graph POST /users/{upn}/teamwork/installedApps
       (idempotent — 'already installed' is treated as success).

  This is a LIVE, interactive Microsoft Graph + Teams admin operation. Run it in your
  OWN PowerShell so you can complete the device-code sign-in (the agent shell times
  out before sign-in finishes).

.PARAMETER Everyone
  Org-wide install via App Centric Management for each catalog app (current + future
  users). Preferred. Takes precedence over -AllUsers.

.PARAMETER AllUsers
  Install every catalog app in personal scope for every enabled member user.

.PARAMETER UserPrincipalName
  Explicit user(s) to install for when neither -Everyone nor -AllUsers is supplied.
  Defaults to bryan@korenet.cloud.

.PARAMETER ExcludeExternalId
  Optional externalId(s) to skip (e.g. retired apps you do not want re-installed).

.PARAMETER IncludeStoreApps
  Also process globally-published (Teams Store) apps, not just org LOB apps.
  Off by default — you normally only mass-install your own org apps.

.PARAMETER DryRun
  List the catalog apps that WOULD be enabled; change nothing.

.PARAMETER SkipGraphAuth
  Reuse an existing Get-MgContext session instead of signing in again.

.EXAMPLE
  # Preview every org Teams app that would be installed for everyone:
  pwsh -File Scripts/Enable-AllTenantTeamsAppsForEveryone.ps1 -Everyone -DryRun

.EXAMPLE
  # Install every org Teams app for everyone (current + future users):
  pwsh -File Scripts/Enable-AllTenantTeamsAppsForEveryone.ps1 -Everyone

.EXAMPLE
  # Install every org Teams app in personal scope for every member user:
  pwsh -File Scripts/Enable-AllTenantTeamsAppsForEveryone.ps1 -AllUsers
#>
[CmdletBinding()]
param(
    [switch]$Everyone,
    [switch]$AllUsers,
    [string[]]$UserPrincipalName = @('bryan@korenet.cloud'),
    [string[]]$ExcludeExternalId = @(),
    [switch]$IncludeStoreApps,
    [switch]$DryRun,
    [switch]$SkipGraphAuth
)

$ErrorActionPreference = 'Stop'
$connectScript = Join-Path $PSScriptRoot 'Connect-FleetGraphSession.ps1'
$availability = Join-Path $PSScriptRoot 'FleetTeamsAppAvailability.ps1'
if (-not (Test-Path $connectScript)) { throw "Missing $connectScript" }
if (-not (Test-Path $availability)) { throw "Missing $availability" }
. $availability

# --- 1. Graph sign-in (once) ------------------------------------------------
if (-not $SkipGraphAuth) { & $connectScript -Mode Full }
$ctx = Get-MgContext -ErrorAction SilentlyContinue
if (-not $ctx) {
    throw @"
No authenticated Microsoft Graph session. This script performs live tenant admin
operations and must sign in first. Run in your own PowerShell:

    pwsh -File Scripts/Connect-FleetGraphSession.ps1 -Mode Full

(complete the device-code sign-in as an admin with AppCatalog.ReadWrite.All,
TeamsAppInstallation.ReadWriteForUser, User.Read.All), then re-run this script.
"@
}

# --- 2. Enumerate the ENTIRE tenant catalog ---------------------------------
function Get-TenantCatalogApps {
    param([switch]$IncludeStore)
    $apps = [System.Collections.Generic.List[object]]::new()
    $filter = if ($IncludeStore) { '' } else { "?`$filter=distributionMethod eq 'organization'" }
    $next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps$filter"
    while ($next) {
        $page = Invoke-MgGraphRequest -Method GET -Uri $next
        foreach ($app in @($page.value)) {
            $apps.Add([pscustomobject]@{
                    TeamsAppId   = [string]$app.id
                    ExternalId   = [string]$app.externalId
                    DisplayName  = [string]$app.displayName
                    Distribution = [string]$app.distributionMethod
                })
        }
        $next = $page.'@odata.nextLink'
    }
    return $apps
}

Write-Host 'Reading tenant Teams app catalog...' -ForegroundColor Gray
$catalog = Get-TenantCatalogApps -IncludeStore:$IncludeStoreApps
if ($ExcludeExternalId.Count) {
    $catalog = $catalog | Where-Object { $ExcludeExternalId -notcontains $_.ExternalId }
}
$catalog = @($catalog | Sort-Object DisplayName)
Write-Host "Catalog Teams apps discovered: $($catalog.Count)" -ForegroundColor Cyan
if ($catalog.Count -eq 0) { throw 'No Teams apps returned by the tenant catalog; aborting.' }

Write-Host "`n=== Tenant Teams app catalog ===" -ForegroundColor Cyan
$catalog | Format-Table DisplayName, Distribution, TeamsAppId -AutoSize | Out-String | Write-Host

if ($DryRun) {
    Write-Host "-DryRun: no changes made. $($catalog.Count) app(s) would be enabled." -ForegroundColor Yellow
    return
}

# --- 3. Resolve target users when not using -Everyone -----------------------
function Get-AllTenantMemberUpns {
    $upns = [System.Collections.Generic.List[string]]::new()
    $next = "https://graph.microsoft.com/v1.0/users?`$select=userPrincipalName,accountEnabled,userType&`$top=999"
    while ($next) {
        $page = Invoke-MgGraphRequest -Method GET -Uri $next
        foreach ($u in @($page.value)) {
            if ($u.accountEnabled -eq $true -and [string]$u.userType -eq 'Member' -and $u.userPrincipalName) {
                $upns.Add([string]$u.userPrincipalName)
            }
        }
        $next = $page.'@odata.nextLink'
    }
    return $upns.ToArray()
}

if (-not $Everyone) {
    if ($AllUsers) {
        Write-Host 'Enumerating every enabled member user in the tenant...' -ForegroundColor Gray
        $UserPrincipalName = Get-AllTenantMemberUpns
        Write-Host "Target users (-AllUsers): $($UserPrincipalName.Count)" -ForegroundColor Cyan
        if ($UserPrincipalName.Count -eq 0) { throw 'No enabled member users returned by Graph; aborting.' }
    }
}

function Install-AppForUser {
    param([string]$TeamsAppId, [string]$Upn)
    $body = @{ 'teamsApp@odata.bind' = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$TeamsAppId" } | ConvertTo-Json -Compress
    $uri = "https://graph.microsoft.com/v1.0/users/$Upn/teamwork/installedApps"
    try {
        Invoke-MgGraphRequest -Method POST -Uri $uri -Body $body -ContentType 'application/json'
        return $true
    } catch {
        if ($_.Exception.Message -match 'already exists|Conflict|installed') { return $true }
        throw
    }
}

# --- 4. Enable every catalog app --------------------------------------------
$results = @{ Enabled = @(); Failed = @() }
foreach ($app in $catalog) {
    $label = if ($app.DisplayName) { $app.DisplayName } else { $app.TeamsAppId }
    Write-Host "`n--- $label ($($app.Distribution)) ---" -ForegroundColor Cyan
    try {
        if ($Everyone) {
            $r = Add-FleetAppTenantAvailability -TeamsAppId $app.TeamsAppId -ManifestAppId $app.ExternalId -AllowEveryone
            if ($r -and -not $r.Success) { throw 'ACM availability update reported failure' }
        } else {
            $ok = 0
            foreach ($upn in $UserPrincipalName) {
                if (Install-AppForUser -TeamsAppId $app.TeamsAppId -Upn $upn) {
                    $ok++
                    Write-Host "  [OK] Installed for $upn" -ForegroundColor Green
                }
            }
            if ($ok -eq 0) { throw 'No users installed' }
        }
        $results.Enabled += $label
    } catch {
        Write-Host "  [FAIL] ${label}: $($_.Exception.Message)" -ForegroundColor Red
        $results.Failed += "$label ($($_.Exception.Message))"
    }
}

Write-Host "`n=== Done ===" -ForegroundColor Cyan
Write-Host ("Enabled:        {0}/{1}" -f $results.Enabled.Count, $catalog.Count) -ForegroundColor Green
if ($results.Failed.Count) {
    Write-Host ("Failed/skipped: {0}" -f $results.Failed.Count) -ForegroundColor Red
    $results.Failed | ForEach-Object { Write-Host "  - $_" -ForegroundColor Red }
    exit 1
}
Write-Host 'All tenant Teams apps enabled. Allow ~15 minutes for Teams/Copilot propagation.' -ForegroundColor Green
