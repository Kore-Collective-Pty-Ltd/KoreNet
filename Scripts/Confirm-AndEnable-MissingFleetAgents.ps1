#Requires -Version 7.0
<#
.SYNOPSIS
  Confirm fleet catalog + personal install coverage, then enable anything missing.

.DESCRIPTION
  1. Reports tenant catalog and personal-scope install status for all production fleet agents.
  2. Includes KoreNet Teams Integration (main bot app) � KoreOps Dashboard is a static tab on that app.
  3. Optionally publishes catalog entries that are absent (-SkipPublish to skip).
  4. Enables missing apps: Global permission policy + personal install for target user(s).

  Run in your own PowerShell (device code at https://login.microsoft.com/device). Graph auth
  in the Cursor agent shell typically times out before you can complete sign-in.

.PARAMETER UserPrincipalName
  User(s) to install apps for. Defaults to bryan@korenet.cloud.

.PARAMETER SkipPublish
  Do not publish absent catalog entries; only enable apps already in the tenant catalog.

.PARAMETER DryRun
  Report only; do not publish or enable.

.EXAMPLE
  pwsh -File Scripts/Confirm-AndEnable-MissingFleetAgents.ps1 -UserPrincipalName bryan@korenet.cloud

.EXAMPLE
  pwsh -File Scripts/Confirm-AndEnable-MissingFleetAgents.ps1 -SkipPublish -DryRun
#>
[CmdletBinding()]
param(
    [string[]]$UserPrincipalName = @('bryan@korenet.cloud'),
    [switch]$SkipPublish,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$manifestRoot = Join-Path $root 'MSTeamsNotification.Module/TeamsAgentManifests'
$mainManifestPath = Join-Path $root 'MSTeamsNotification.Module/TeamsAppManifest/manifest.json'
$enableScript = Join-Path $PSScriptRoot 'Enable-FleetAgentInTenant.ps1'
$deployScript = Join-Path $PSScriptRoot 'Deploy-TeamsFleetToTenant.ps1'
. (Join-Path $PSScriptRoot 'FleetTeamsAppAvailability.ps1')

$PlatformApps = @(
    [pscustomobject]@{
        slug        = 'teams-integration'
        externalId  = 'ec240c51-f030-4c33-8691-55d7a9dffb0b'
        shortName   = 'KoreNet Teams Integration'
        notes       = 'Includes KoreOps Dashboard, Payments, Treasury, Unified Hub, and Monitoring tabs'
        publishMain = $true
    }
)

function Get-TenantCatalogApps {
    $all = @()
    $next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'&`$expand=appDefinitions"
    while ($next) {
        $page = Invoke-MgGraphRequest -Method GET -Uri $next
        $all += @($page.value)
        $next = $page.'@odata.nextLink'
    }
    return $all
}

function Resolve-CatalogApp {
    param(
        [array]$CatalogApps,
        [string]$ExternalId,
        [string]$ShortName
    )
    $app = @($CatalogApps | Where-Object { $_.externalId -eq $ExternalId })
    if (-not $app) { $app = @($CatalogApps | Where-Object { $_.displayName -eq $ShortName }) }
    return $app | Select-Object -First 1
}

function Get-UserInstalledExternalIds {
    param([string]$Upn)
    $installed = @{}
    $uri = "https://graph.microsoft.com/v1.0/users/$Upn/teamwork/installedApps?`$expand=teamsApp&`$filter=teamsApp/distributionMethod eq 'organization'"
    while ($uri) {
        $page = Invoke-MgGraphRequest -Method GET -Uri $uri
        foreach ($row in @($page.value)) {
            $ext = [string]$row.teamsApp.externalId
            if ($ext) { $installed[$ext] = [string]$row.teamsApp.displayName }
        }
        $uri = $page.'@odata.nextLink'
    }
    return $installed
}

function Enable-PlatformCatalogApp {
    param(
        [string]$ExternalId,
        [string]$ShortName,
        [string[]]$Targets,
        [string]$InstallVersion = '',
        [switch]$SkipGraphAuth
    )
    if (-not $SkipGraphAuth) {
        & (Join-Path $PSScriptRoot 'Connect-FleetGraphSession.ps1') -Mode Enable
    }

    $filter = [uri]::EscapeDataString("externalId eq '$ExternalId'")
    $catalogApp = $null
    try {
        $resp = Invoke-MgGraphRequest -Method GET -Uri "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=$filter&`$expand=appDefinitions"
        if (@($resp.value).Count -gt 0) { $catalogApp = $resp.value[0] }
    } catch { }

    if (-not $catalogApp) {
        $next = 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?$filter=distributionMethod eq ''organization''&$expand=appDefinitions'
        while ($next -and -not $catalogApp) {
            $page = Invoke-MgGraphRequest -Method GET -Uri $next
            foreach ($app in @($page.value)) {
                if ($app.externalId -eq $ExternalId -or $app.displayName -eq $ShortName) {
                    $catalogApp = $app
                    break
                }
            }
            $next = $page.'@odata.nextLink'
        }
    }

    if (-not $catalogApp) {
        throw "App not in tenant catalog. Publish first: pwsh -File Scripts/Deploy-TeamsFleetToTenant.ps1 -SkipBuild"
    }

    $teamsAppId = [string]$catalogApp.id
    Write-Host "  Catalog: teamsAppId=$teamsAppId displayName=$($catalogApp.displayName)" -ForegroundColor Gray

    $pub = @($catalogApp.appDefinitions | Where-Object { $_.publishingState -eq 'published' })
    if (-not $InstallVersion) {
        $InstallVersion = @($pub | Sort-Object { [version]$_.version } -Descending | Select-Object -First 1 -ExpandProperty version)
    }

    try {
        Add-FleetAppTenantAvailability `
            -TeamsAppId $teamsAppId `
            -ManifestAppId $ExternalId `
            -UserPrincipalName $Targets `
            -InstallVersion $InstallVersion | Out-Null
    } catch {
        Write-Host "  [WARN] App availability update failed: $($_.Exception.Message)" -ForegroundColor Yellow
    }

    $body = @{ 'teamsApp@odata.bind' = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$teamsAppId" } | ConvertTo-Json -Compress
    foreach ($upn in $Targets) {
        try {
            Invoke-MgGraphRequest -Method POST -Uri "https://graph.microsoft.com/v1.0/users/$upn/teamwork/installedApps" -Body $body -ContentType 'application/json'
            Write-Host "  [OK] Installed for $upn" -ForegroundColor Green
        } catch {
            if ($_.Exception.Message -match 'already exists|Conflict') {
                Write-Host "  [SKIP] Already installed for $upn" -ForegroundColor DarkYellow
            } else {
                throw
            }
        }
    }
}

Write-Host "`n=== Confirm + enable missing fleet agents, Teams Integration, KoreOps ===" -ForegroundColor Cyan
Write-Host "KoreOps is the KoreOps Dashboard tab on KoreNet Teams Integration (not a separate catalog app)." -ForegroundColor Gray

& (Join-Path $PSScriptRoot 'Connect-FleetGraphSession.ps1') -Mode Full

$currentVersion = '80.0.5'
$sampleManifest = Get-ChildItem $manifestRoot -Directory |
    Where-Object { $_.Name -ne 'production_zips' -and (Test-Path (Join-Path $_.FullName 'manifest.json')) } |
    Select-Object -First 1
if ($sampleManifest) {
    try {
        $currentVersion = (Get-Content (Join-Path $sampleManifest.FullName 'manifest.json') -Raw | ConvertFrom-Json).version
    } catch { }
}

$expected = [ordered]@{}
Get-ChildItem $manifestRoot -Directory |
    Where-Object {
        $_.Name -ne 'production_zips' -and
        (Test-Path (Join-Path $_.FullName 'manifest.json')) -and
        (Test-Path (Join-Path $_.FullName 'declarative-agent-manifest.json'))
    } |
    ForEach-Object {
        $m = Get-Content (Join-Path $_.FullName 'manifest.json') -Raw | ConvertFrom-Json
        if ($m.id) {
            $expected[$m.id] = [pscustomobject]@{
                kind       = 'fleet-agent'
                slug       = $_.Name
                externalId = [string]$m.id
                shortName  = [string]$m.name.short
                teamsAppId = $null
                inCatalog  = $false
                currentVer = $false
            }
        }
    }

foreach ($platform in $PlatformApps) {
    $expected[$platform.externalId] = [pscustomobject]@{
        kind       = 'platform-app'
        slug       = $platform.slug
        externalId = $platform.externalId
        shortName  = $platform.shortName
        notes      = $platform.notes
        teamsAppId = $null
        inCatalog  = $false
        currentVer = $false
    }
}

$catalogApps = Get-TenantCatalogApps
$absent = [System.Collections.Generic.List[string]]::new()
$oldVersion = [System.Collections.Generic.List[object]]::new()
$inCatalog = [System.Collections.Generic.List[string]]::new()

foreach ($id in $expected.Keys) {
    $meta = $expected[$id]
    $app = Resolve-CatalogApp -CatalogApps $catalogApps -ExternalId $id -ShortName $meta.shortName
    if (-not $app) {
        $absent.Add($meta.slug)
        continue
    }
    $meta.inCatalog = $true
    $meta.teamsAppId = [string]$app.id
    $inCatalog.Add($meta.slug)
    $pub = @($app.appDefinitions | Where-Object { $_.publishingState -eq 'published' })
    $versions = @($pub | ForEach-Object { $_.version } | Select-Object -Unique)
    if ($meta.kind -eq 'fleet-agent') {
        $meta.currentVer = ($versions -contains $currentVersion) -or (($versions | Where-Object { $_ -like '80.0.*' }).Count -gt 0)
    } else {
        $mainVer = $null
        if (Test-Path $mainManifestPath) {
            try { $mainVer = (Get-Content $mainManifestPath -Raw | ConvertFrom-Json).version } catch { }
        }
        $meta.currentVer = ($mainVer -and ($versions -contains $mainVer)) -or ($versions.Count -gt 0)
    }
    if (-not $meta.currentVer) {
        $oldVersion.Add([pscustomobject]@{ slug = $meta.slug; versions = ($versions -join ', ') })
    }
}

$enableByUser = @{}
foreach ($upn in $UserPrincipalName) {
    $installed = [System.Collections.Generic.List[string]]::new()
    $missing = [System.Collections.Generic.List[string]]::new()
    $installedIds = Get-UserInstalledExternalIds -Upn $upn
    foreach ($id in $expected.Keys) {
        $meta = $expected[$id]
        if ($installedIds.ContainsKey($id)) {
            $installed.Add($meta.slug)
        } elseif ($meta.inCatalog) {
            $missing.Add($meta.slug)
        }
    }
    $enableByUser[$upn] = [pscustomobject]@{
        installed = @($installed | Sort-Object)
        installedCount = $installed.Count
        missing = @($missing | Sort-Object)
        missingCount = $missing.Count
    }
}

$report = [pscustomobject]@{
    checkedAt              = (Get-Date).ToUniversalTime().ToString('o')
    graphAccount           = (Get-MgContext).Account
    dryRun                 = [bool]$DryRun
    skipPublish            = [bool]$SkipPublish
    expectedTotal          = $expected.Count
    fleetAgentCount        = @($expected.Values | Where-Object { $_.kind -eq 'fleet-agent' }).Count
    platformAppCount       = @($expected.Values | Where-Object { $_.kind -eq 'platform-app' }).Count
    tenantCatalogApps      = $catalogApps.Count
    inCatalog              = $inCatalog.Count
    absentFromCatalog      = @($absent | Sort-Object)
    oldVersionEntries      = @($oldVersion | Sort-Object slug)
    currentManifestVersion = $currentVersion
    enablement             = $enableByUser
}

Write-Host "`n=== STATUS ===" -ForegroundColor Cyan
if ($report.graphAccount) { Write-Host "Account: $($report.graphAccount)" -ForegroundColor Gray }
Write-Host "Expected: $($report.expectedTotal) ($($report.fleetAgentCount) fleet agents + $($report.platformAppCount) platform app)" -ForegroundColor Gray
Write-Host "In catalog: $($report.inCatalog)/$($report.expectedTotal)" -ForegroundColor $(if ($report.absentFromCatalog.Count -eq 0) { 'Green' } else { 'Yellow' })
if ($report.absentFromCatalog.Count -gt 0) {
    Write-Host "Absent from catalog: $($report.absentFromCatalog -join ', ')" -ForegroundColor Red
}
if ($report.oldVersionEntries.Count -gt 0) {
    Write-Host "Old catalog version: $($report.oldVersionEntries.slug -join ', ')" -ForegroundColor Yellow
}
foreach ($upn in $UserPrincipalName) {
    $e = $enableByUser[$upn]
    Write-Host "Personal install ($upn): $($e.installedCount)/$($report.inCatalog)" -ForegroundColor $(if ($e.missingCount -eq 0) { 'Green' } else { 'Yellow' })
    if ($e.missingCount -gt 0) {
        $list = $e.missing -join ', '
        if ($e.missingCount -gt 15) {
            $list = "$($e.missingCount) apps (first 10: $(@($e.missing | Select-Object -First 10) -join ', '))"
        }
        Write-Host "  Not installed: $list" -ForegroundColor DarkYellow
    }
}

if ($DryRun) {
    Write-Host "`n[DryRun] No publish or enable actions taken." -ForegroundColor DarkGray
    $report | ConvertTo-Json -Depth 6
    if ($report.absentFromCatalog.Count -gt 0 -or ($enableByUser.Values | Where-Object { $_.missingCount -gt 0 })) { exit 1 }
    exit 0
}

$publishFailed = @()
$enableFailed = @()

if (-not $SkipPublish -and $report.absentFromCatalog.Count -gt 0) {
    Write-Host "`n=== PUBLISH absent catalog entries ===" -ForegroundColor Cyan
    $fleetAbsent = @($report.absentFromCatalog | Where-Object { $_ -ne 'teams-integration' })
    $mainAbsent = $report.absentFromCatalog -contains 'teams-integration'

    if ($mainAbsent) {
        Write-Host "`n[publish] KoreNet Teams Integration (main)" -ForegroundColor Yellow
        try {
            & $deployScript -SkipBuild
            if ($LASTEXITCODE -ne 0) { $publishFailed += 'teams-integration' }
        } catch {
            $publishFailed += 'teams-integration'
            Write-Host "  [FAIL] teams-integration : $($_.Exception.Message)" -ForegroundColor Red
        }
    }

    foreach ($slug in $fleetAbsent) {
        Write-Host "`n[publish] $slug" -ForegroundColor Yellow
        try {
            & $deployScript -SkipBuild -CopilotProduction -Agent $slug
            if ($LASTEXITCODE -ne 0) { $publishFailed += $slug }
        } catch {
            $publishFailed += $slug
            Write-Host "  [FAIL] $slug : $($_.Exception.Message)" -ForegroundColor Red
        }
        Start-Sleep -Milliseconds 500
    }
} elseif ($SkipPublish -and $report.absentFromCatalog.Count -gt 0) {
    Write-Host "`n[SKIP] Publish skipped (-SkipPublish); $($report.absentFromCatalog.Count) app(s) still absent from catalog." -ForegroundColor Yellow
}

$publishedSlugs = @($report.absentFromCatalog | Where-Object { $publishFailed -notcontains $_ })
if ($publishedSlugs.Count -gt 0 -and -not $SkipPublish) {
    Write-Host "`n[refresh] Re-checking catalog after publish..." -ForegroundColor DarkGray
    $catalogApps = Get-TenantCatalogApps
    foreach ($slug in $publishedSlugs) {
        $meta = @($expected.Values | Where-Object { $_.slug -eq $slug } | Select-Object -First 1)
        if (-not $meta) { continue }
        $app = Resolve-CatalogApp -CatalogApps $catalogApps -ExternalId $meta.externalId -ShortName $meta.shortName
        if ($app) {
            $meta.inCatalog = $true
            $meta.teamsAppId = [string]$app.id
        }
    }
    foreach ($upn in $UserPrincipalName) {
        $installedIds = Get-UserInstalledExternalIds -Upn $upn
        $missing = [System.Collections.Generic.List[string]]::new()
        foreach ($id in $expected.Keys) {
            $meta = $expected[$id]
            if (-not $installedIds.ContainsKey($id) -and $meta.inCatalog) {
                $missing.Add($meta.slug)
            }
        }
        $enableByUser[$upn] = [pscustomobject]@{
            installed      = @($enableByUser[$upn].installed | Sort-Object)
            installedCount = $enableByUser[$upn].installedCount
            missing        = @($missing | Sort-Object)
            missingCount   = $missing.Count
        }
    }
}

$toEnable = @($enableByUser.Values | ForEach-Object { $_.missing } | Select-Object -Unique | Sort-Object)
if ($toEnable.Count -gt 0) {
    Write-Host "`n=== ENABLE $($toEnable.Count) missing app(s) ===" -ForegroundColor Cyan
    Write-Host "Targets: $($UserPrincipalName -join ', ')" -ForegroundColor Gray

    foreach ($slug in $toEnable) {
        Write-Host "`n--- $slug ---" -ForegroundColor Magenta
        $meta = @($expected.Values | Where-Object { $_.slug -eq $slug } | Select-Object -First 1)
        if (-not $meta) { continue }

        try {
            if ($meta.kind -eq 'platform-app') {
                Enable-PlatformCatalogApp -ExternalId $meta.externalId -ShortName $meta.shortName -Targets $UserPrincipalName -SkipGraphAuth
                if ($meta.notes) {
                    Write-Host "  Note: $($meta.notes)" -ForegroundColor DarkGray
                }
            } else {
                & $enableScript -Agent $slug -UserPrincipalName $UserPrincipalName -SkipGraphAuth
            }
        } catch {
            $enableFailed += $slug
            Write-Host "  [FAIL] $slug : $($_.Exception.Message)" -ForegroundColor Red
        }
        Start-Sleep -Milliseconds 750
    }
} else {
    Write-Host "`n[OK] All in-catalog apps are already installed for target user(s)." -ForegroundColor Green
}

Write-Host "`n=== SUMMARY ===" -ForegroundColor White
Write-Host "Publish failures: $($publishFailed.Count)" -ForegroundColor $(if ($publishFailed.Count -eq 0) { 'Green' } else { 'Red' })
if ($publishFailed.Count -gt 0) { Write-Host "  $($publishFailed -join ', ')" -ForegroundColor DarkYellow }
Write-Host "Enable failures: $($enableFailed.Count)" -ForegroundColor $(if ($enableFailed.Count -eq 0) { 'Green' } else { 'Red' })
if ($enableFailed.Count -gt 0) { Write-Host "  $($enableFailed -join ', ')" -ForegroundColor DarkYellow }

Write-Host @"

After enable, allow ~15 minutes then check:
  Teams  : Apps > Built for your org
  KoreOps: Open KoreNet Teams Integration > KoreOps Dashboard tab
  Copilot: Copilot > Agents > search fleet agent names

"@ -ForegroundColor Green

$report | ConvertTo-Json -Depth 6

if ($publishFailed.Count -gt 0 -or $enableFailed.Count -gt 0) { exit 1 }
exit 0
