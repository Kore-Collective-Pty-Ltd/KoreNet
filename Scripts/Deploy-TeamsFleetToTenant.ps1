<<<<<<< HEAD
#Requires -Version 7.0
<#
.SYNOPSIS
  Build and publish KoreNet Teams fleet app packages to the tenant catalog (organization LOB apps).

.DESCRIPTION
  1. Builds production agent ZIPs (Build-AgentManifests.ps1 - manifest 1.19)
  2. Builds main KoreNet Teams Integration bot ZIP (Build-TeamsAppPackages.ps1)
  3. Publishes each ZIP via Microsoft Graph (delegated admin token required)

.PARAMETER SkipBuild
  Skip rebuild; publish existing ZIPs only.

.PARAMETER DryRun
  List packages that would be published without calling Graph.

.PARAMETER CopilotProduction
  Publish Copilot-inclusive production_zips (v80.0.0). Default: bot-only TeamsAppPackages/*.zip.

.PARAMETER UseTeamsModule
  Publish via New-TeamsApp (MicrosoftTeams module) instead of Graph REST.

.NOTES
  Requires: Global Admin / Teams Administrator. Auth via Connect-MgGraph (AppCatalog.ReadWrite.All).
  Do NOT use: az login --scope AppCatalog.ReadWrite.All (Azure CLI returns AADSTS65002).
  Graph app-only (client credentials) returns 403 for catalog publish - use delegated sign-in.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [switch]$SkipBuild,
    [switch]$DryRun,
    [switch]$CopilotProduction,
    [switch]$UseTeamsModule,
    [string]$Agent = '',   # Publish single agent folder slug, e.g. bunny
    [switch]$EnableInTenant  # After publish: allow in Global policy + install for signed-in user
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$moduleDir = Join-Path $root 'MSTeamsNotification.Module'
$productionZips = Join-Path $moduleDir 'TeamsAgentManifests\production_zips'
$teamsAppPackages = Join-Path $moduleDir 'TeamsAppPackages'
$mainZip = Join-Path $teamsAppPackages 'KoreNetTeamsIntegration.zip'

function Ensure-MgGraphAppCatalogSession {
    $requiredScope = 'AppCatalog.ReadWrite.All'
    if (-not (Get-Module -ListAvailable Microsoft.Graph.Authentication)) {
        Write-Host 'Installing Microsoft.Graph.Authentication (one-time)...' -ForegroundColor Gray
        Install-Module Microsoft.Graph.Authentication -Scope CurrentUser -Force -AllowClobber
    }
    Import-Module Microsoft.Graph.Authentication -ErrorAction Stop

    $ctx = Get-MgContext -ErrorAction SilentlyContinue
    $hasScope = $ctx -and (
        ($ctx.Scopes -contains $requiredScope) -or
        ($ctx.Scopes -contains "https://graph.microsoft.com/$requiredScope")
    )
    if ($hasScope) { return }

    Write-Host "`nTeams catalog requires AppCatalog.ReadWrite.All (delegated)." -ForegroundColor Yellow
    Write-Host "Using Microsoft Graph PowerShell (not az login --scope AppCatalog..., which returns AADSTS65002)." -ForegroundColor Yellow
    Write-Host "Open https://login.microsoft.com/device and enter the code when shown (up to 10 minutes).`n" -ForegroundColor Gray
    $prevDeviceTimeout = $env:AZURE_DEVICE_CODE_TIMEOUT
    $env:AZURE_DEVICE_CODE_TIMEOUT = '600'
    try {
        Connect-MgGraph -Scopes $requiredScope -UseDeviceAuthentication -NoWelcome -ErrorAction Stop
    }
    finally {
        if ($null -ne $prevDeviceTimeout) { $env:AZURE_DEVICE_CODE_TIMEOUT = $prevDeviceTimeout }
        else { Remove-Item Env:AZURE_DEVICE_CODE_TIMEOUT -ErrorAction SilentlyContinue }
    }
}

function Get-GraphErrorDetail {
    param($ErrorRecord)
    $detail = $ErrorRecord.Exception.Message
    if ($ErrorRecord.ErrorDetails.Message) {
        $raw = $ErrorRecord.ErrorDetails.Message
        try {
            $parsed = $raw | ConvertFrom-Json
            if ($parsed.error.message) { return $parsed.error.message }
            if ($parsed.Message) { return $parsed.Message }
        } catch { return $raw }
        return $raw
    }
    return $detail
}

function Get-ManifestIdFromZip {
    param([string]$ZipPath)
    $temp = Join-Path ([System.IO.Path]::GetTempPath()) ([System.IO.Path]::GetRandomFileName())
    Expand-Archive -Path $ZipPath -DestinationPath $temp -Force
    try {
        $manifestPath = Join-Path $temp 'manifest.json'
        if (-not (Test-Path $manifestPath)) { throw "manifest.json missing in $ZipPath" }
        return (Get-Content -Raw -Path $manifestPath | ConvertFrom-Json).id
    } finally {
        Remove-Item -Path $temp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Get-ExistingTeamsAppId {
    param([string]$ExternalId)
    # Primary: OData filter on externalId (manifest package id).
    try {
        $filter = [uri]::EscapeDataString("externalId eq '$ExternalId'")
        $uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=$filter"
        $resp = Invoke-MgGraphRequest -Method GET -Uri $uri
        $items = @($resp.value)
        if ($items.Count -gt 0) { return $items[0].id }
    } catch {
        Write-Host "  [WARN] externalId filter lookup failed; scanning organization catalog..." -ForegroundColor DarkYellow
    }

    # Fallback: organization catalog scan (Graph disallows $top on this endpoint).
    $next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'"
    while ($next) {
        $page = Invoke-MgGraphRequest -Method GET -Uri $next
        foreach ($app in @($page.value)) {
            if ($app.externalId -eq $ExternalId) { return $app.id }
        }
        $next = $page.'@odata.nextLink'
    }
    return $null
}

function Publish-OrUpdate-TeamsAppZip {
    param(
        [string]$ZipPath,
        [string]$ExternalId,
        [string]$DisplayLabel
    )
    $existingId = Get-ExistingTeamsAppId -ExternalId $ExternalId
    if ($existingId) {
        $uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$existingId/appDefinitions"
        $null = Invoke-MgGraphRequest -Method POST -Uri $uri -InputFilePath $ZipPath -ContentType 'application/zip'
        Write-Host "  [OK] $DisplayLabel - updated definition teamsAppId=$existingId externalId=$ExternalId" -ForegroundColor Green
        return [pscustomobject]@{
            success    = $true
            status     = 'Updated'
            name       = $DisplayLabel
            teamsAppId = $existingId
            externalId = $ExternalId
        }
    }

    $app = Invoke-MgGraphRequest -Method POST `
        -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' `
        -InputFilePath $ZipPath `
        -ContentType 'application/zip'
    Write-Host "  [OK] $DisplayLabel - published id=$($app.id) externalId=$($app.externalId)" -ForegroundColor Green
    return [pscustomobject]@{
        success    = $true
        status     = 'Published'
        name       = $DisplayLabel
        teamsAppId = $app.id
        externalId = $app.externalId
    }
}

function Publish-TeamsAppPackage {
    param(
        [string]$ZipPath,
        [string]$DisplayLabel
    )

    if (-not (Test-Path $ZipPath)) {
        throw "ZIP not found: $ZipPath"
    }

    $sizeKb = [math]::Round((Get-Item $ZipPath).Length / 1KB, 1)
    if ($DryRun) {
        Write-Host "  [DryRun] Would publish $DisplayLabel ($sizeKb KB)" -ForegroundColor DarkGray
        return [pscustomobject]@{ success = $true; status = 'DryRun'; name = $DisplayLabel }
    }

    if (-not $PSCmdlet.ShouldProcess($DisplayLabel, 'Publish Teams app package to tenant catalog')) {
        return [pscustomobject]@{ success = $true; status = 'Skipped'; name = $DisplayLabel }
    }

    try {
        if ($UseTeamsModule) {
            if (-not (Get-Module MicrosoftTeams -ListAvailable)) {
                throw 'MicrosoftTeams module not installed. Run: Install-Module MicrosoftTeams -Scope CurrentUser'
            }
            if (-not (Get-Module MicrosoftTeams)) { Import-Module MicrosoftTeams -ErrorAction Stop }
            if (-not (Get-PSSession | Where-Object { $_.ConfigurationName -eq 'Microsoft.Exchange' -or $_.Name -match 'Teams' })) {
                $null = Ensure-MgGraphAppCatalogSession
                Connect-MicrosoftTeams -ErrorAction Stop | Out-Null
            }
            $app = New-TeamsApp -DistributionMethod organization -Path $ZipPath -ErrorAction Stop
            Write-Host "  [OK] $DisplayLabel (Teams module) id=$($app.Id)" -ForegroundColor Green
            return [pscustomobject]@{
                success    = $true
                status     = 'Published'
                name       = $DisplayLabel
                teamsAppId = $app.Id
            }
        }

        Ensure-MgGraphAppCatalogSession
        $externalId = Get-ManifestIdFromZip -ZipPath $ZipPath
        try {
            return Publish-OrUpdate-TeamsAppZip -ZipPath $ZipPath -ExternalId $externalId -DisplayLabel $DisplayLabel
        } catch {
            $detail = Get-GraphErrorDetail -ErrorRecord $_
            $isConflict = $detail -match '(?i)conflict|already exists|duplicate|same manifest'
            if ($isConflict) {
                Write-Host "  [WARN] $DisplayLabel - publish conflict; retrying as catalog update..." -ForegroundColor Yellow
                $existingId = Get-ExistingTeamsAppId -ExternalId $externalId
                if ($existingId) {
                    return Publish-OrUpdate-TeamsAppZip -ZipPath $ZipPath -ExternalId $externalId -DisplayLabel $DisplayLabel
                }
            }
            throw
        }
    } catch {
        $detail = Get-GraphErrorDetail -ErrorRecord $_
        $isVersionExists = $detail -match '(?i)ManifestVersionAlreadyExists|manifest version exists'
        if ($isVersionExists) {
            Write-Host "  [SKIP] $DisplayLabel - catalog already has this manifest version" -ForegroundColor DarkYellow
            return [pscustomobject]@{ success = $true; status = 'Skipped'; name = $DisplayLabel; error = $detail }
        }
        if (-not $detail) { $detail = 'Unknown Graph error (empty response body)' }
        Write-Host "  [FAIL] $DisplayLabel - $detail" -ForegroundColor Red
        return [pscustomobject]@{ success = $false; status = 'Failed'; name = $DisplayLabel; error = $detail }
    }
}

Write-Host "`n=== Deploy KoreNet Teams Fleet to Tenant ===" -ForegroundColor Cyan

if (-not $SkipBuild) {
    if ($CopilotProduction) {
        Write-Host "`n[1/3] Building production agent packages (manifest 1.19, Copilot)..." -ForegroundColor Yellow
        Push-Location $moduleDir
        try {
            & (Join-Path $moduleDir 'Build-AgentManifests.ps1')
            if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { throw "Build-AgentManifests.ps1 exited $LASTEXITCODE" }
        } finally { Pop-Location }
    }

    Write-Host "`n[2/3] Building bot-only Teams app packages (manifest 1.16)..." -ForegroundColor Yellow
    Push-Location $moduleDir
    try {
        & (Join-Path $moduleDir 'Build-TeamsAppPackages.ps1')
        if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { throw "Build-TeamsAppPackages.ps1 exited $LASTEXITCODE" }
    } finally { Pop-Location }
} else {
    Write-Host "`n[1-2/3] Skipping build (-SkipBuild)" -ForegroundColor DarkGray
}

Write-Host "`n[3/3] Publishing to tenant app catalog..." -ForegroundColor Yellow
if (-not $DryRun) { Ensure-MgGraphAppCatalogSession }
$results = [System.Collections.Generic.List[object]]::new()

if (-not $Agent -and (Test-Path $mainZip)) {
    $results.Add((Publish-TeamsAppPackage -ZipPath $mainZip -DisplayLabel 'KoreNet Teams Integration (main)'))
} elseif ($Agent) {
    Write-Host "  [SKIP] Main KoreNet Teams Integration package (single-agent publish)" -ForegroundColor DarkGray
} else {
    Write-Host "  [WARN] Main package missing: $mainZip - run build without -SkipBuild" -ForegroundColor Yellow
}

$agentZips = @()
if ($CopilotProduction) {
    if (Test-Path $productionZips) {
        $agentZips = Get-ChildItem $productionZips -Filter '*-copilot-manifest-v*.zip' | Sort-Object Name
        $agentZips = @(
            $agentZips | Group-Object {
                if ($_.Name -match '^(.+)-copilot-manifest-v') { $Matches[1] } else { $_.BaseName }
            } | ForEach-Object {
                $slug = $_.Name
                $manifestPath = Join-Path $moduleDir "TeamsAgentManifests\$slug\manifest.json"
                $preferredVersion = $null
                if (Test-Path $manifestPath) {
                    try {
                        $preferredVersion = (Get-Content -Raw -Path $manifestPath | ConvertFrom-Json).version
                    } catch { }
                }
                if ($preferredVersion) {
                    $preferred = @($_.Group | Where-Object { $_.Name -like "$slug-copilot-manifest-v$preferredVersion.zip" })
                    if ($preferred) { return $preferred[0] }
                }
                $_.Group | Sort-Object Name -Descending | Select-Object -First 1
            } | Sort-Object Name
        )
        if ($Agent) {
            $agentZips = @($agentZips | Where-Object { $_.Name -like "$Agent-copilot-manifest-*" })
            if (-not $agentZips) { throw "No production ZIP found for agent slug '$Agent'" }
        }
    }
} elseif (Test-Path $teamsAppPackages) {
    $agentZips = Get-ChildItem $teamsAppPackages -Filter '*.zip' |
        Where-Object { $_.Name -ne 'KoreNetTeamsIntegration.zip' } |
        Sort-Object Name
}
foreach ($zip in $agentZips) {
    $results.Add((Publish-TeamsAppPackage -ZipPath $zip.FullName -DisplayLabel $zip.Name))
    Start-Sleep -Milliseconds 500
}

$ok = @($results | Where-Object { $_.success }).Count
$fail = @($results | Where-Object { -not $_.success }).Count
Write-Host "`n=== SUMMARY ===" -ForegroundColor White
Write-Host "Published: $ok  Failed: $fail  Total: $($results.Count)"
if ($fail -gt 0) {
    Write-Host "`nNext steps for failures:" -ForegroundColor Yellow
    Write-Host "  - Sign in: Connect-MgGraph -Scopes AppCatalog.ReadWrite.All -UseDeviceAuthentication"
    Write-Host "  - Do not use az login --scope AppCatalog... (Azure CLI AADSTS65002)"
    Write-Host "  - Patch RAI wording: python Scripts/patch_fleet_zip_rai_wording.py"
    Write-Host "  - Test one app: pwsh -File Scripts/Deploy-TeamsFleetToTenant.ps1 -SkipBuild -CopilotProduction -Agent bunny"
    Write-Host "  - Or upload manually: Teams admin > Manage apps > Upload"
    $failedItems = @($results | Where-Object { -not $_.success })
    if ($failedItems[0].error) {
        Write-Host "`nFirst error detail: $($failedItems[0].error)" -ForegroundColor DarkYellow
    }
    exit 1
}

Write-Host "`nFleet apps are in the tenant catalog (organization). Users still need policy + install to see them." -ForegroundColor Green
Write-Host "  pwsh -File Scripts/Enable-FleetAgentInTenant.ps1 -Agent <slug>   # one agent" -ForegroundColor Gray
Write-Host "  pwsh -File Scripts/Enable-AllFleetAppsInTenantPolicy.ps1       # all 37 in Global policy" -ForegroundColor Gray

if ($EnableInTenant -and $Agent -and $ok -gt 0) {
    $enableScript = Join-Path $PSScriptRoot 'Enable-FleetAgentInTenant.ps1'
    if (Test-Path $enableScript) {
        Write-Host "`n[Enable] Making $Agent available in Teams/Copilot..." -ForegroundColor Yellow
        & $enableScript -Agent $Agent
    }
}
=======
#Requires -Version 7.0
<#
.SYNOPSIS
  Build and publish KoreNet Teams fleet app packages to the tenant catalog (organization LOB apps).

.DESCRIPTION
  1. Builds production agent ZIPs (Build-AgentManifests.ps1 - manifest 1.19)
  2. Builds main KoreNet Teams Integration bot ZIP (Build-TeamsAppPackages.ps1)
  3. Publishes each ZIP via Microsoft Graph (delegated admin token required)

.PARAMETER SkipBuild
  Skip rebuild; publish existing ZIPs only.

.PARAMETER DryRun
  List packages that would be published without calling Graph.

.PARAMETER CopilotProduction
  Publish Copilot-inclusive production_zips (v80.0.0). Default: bot-only TeamsAppPackages/*.zip.

.PARAMETER UseTeamsModule
  Publish via New-TeamsApp (MicrosoftTeams module) instead of Graph REST.

.NOTES
  Requires: Global Admin / Teams Administrator. Auth via Connect-MgGraph (AppCatalog.ReadWrite.All).
  Do NOT use: az login --scope AppCatalog.ReadWrite.All (Azure CLI returns AADSTS65002).
  Graph app-only (client credentials) returns 403 for catalog publish - use delegated sign-in.
#>
[CmdletBinding(SupportsShouldProcess)]
param(
    [switch]$SkipBuild,
    [switch]$DryRun,
    [switch]$CopilotProduction,
    [switch]$UseTeamsModule,
    [string]$Agent = '',   # Publish single agent folder slug, e.g. bunny
    [switch]$EnableInTenant  # After publish: allow in Global policy + install for signed-in user
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$moduleDir = Join-Path $root 'MSTeamsNotification.Module'
$productionZips = Join-Path $moduleDir 'TeamsAgentManifests/production_zips'
$teamsAppPackages = Join-Path $moduleDir 'TeamsAppPackages'
$mainZip = Join-Path $teamsAppPackages 'KoreNetTeamsIntegration.zip'

function Ensure-MgGraphAppCatalogSession {
    $requiredScope = 'AppCatalog.ReadWrite.All'
    if (-not (Get-Module -ListAvailable Microsoft.Graph.Authentication)) {
        Write-Host 'Installing Microsoft.Graph.Authentication (one-time)...' -ForegroundColor Gray
        Install-Module Microsoft.Graph.Authentication -Scope CurrentUser -Force -AllowClobber
    }
    Import-Module Microsoft.Graph.Authentication -ErrorAction Stop

    $ctx = Get-MgContext -ErrorAction SilentlyContinue
    $hasScope = $ctx -and (
        ($ctx.Scopes -contains $requiredScope) -or
        ($ctx.Scopes -contains "https://graph.microsoft.com/$requiredScope")
    )
    if ($hasScope) { return }

    Write-Host "`nTeams catalog requires AppCatalog.ReadWrite.All (delegated)." -ForegroundColor Yellow
    Write-Host "Using Microsoft Graph PowerShell (not az login --scope AppCatalog..., which returns AADSTS65002)." -ForegroundColor Yellow
    Write-Host "Open https://login.microsoft.com/device and enter the code when shown (up to 10 minutes).`n" -ForegroundColor Gray
    $prevDeviceTimeout = $env:AZURE_DEVICE_CODE_TIMEOUT
    $env:AZURE_DEVICE_CODE_TIMEOUT = '600'
    try {
        Connect-MgGraph -Scopes $requiredScope -UseDeviceAuthentication -NoWelcome -ErrorAction Stop
    }
    finally {
        if ($null -ne $prevDeviceTimeout) { $env:AZURE_DEVICE_CODE_TIMEOUT = $prevDeviceTimeout }
        else { Remove-Item Env:AZURE_DEVICE_CODE_TIMEOUT -ErrorAction SilentlyContinue }
    }
}

function Get-GraphErrorDetail {
    param($ErrorRecord)
    $detail = $ErrorRecord.Exception.Message
    if ($ErrorRecord.ErrorDetails.Message) {
        $raw = $ErrorRecord.ErrorDetails.Message
        try {
            $parsed = $raw | ConvertFrom-Json
            if ($parsed.error.message) { return $parsed.error.message }
            if ($parsed.Message) { return $parsed.Message }
        } catch { return $raw }
        return $raw
    }
    return $detail
}

function Get-ManifestIdFromZip {
    param([string]$ZipPath)
    $temp = Join-Path ([System.IO.Path]::GetTempPath()) ([System.IO.Path]::GetRandomFileName())
    Expand-Archive -Path $ZipPath -DestinationPath $temp -Force
    try {
        $manifestPath = Join-Path $temp 'manifest.json'
        if (-not (Test-Path $manifestPath)) { throw "manifest.json missing in $ZipPath" }
        return (Get-Content -Raw -Path $manifestPath | ConvertFrom-Json).id
    } finally {
        Remove-Item -Path $temp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function Get-ExistingTeamsAppId {
    param([string]$ExternalId)
    # Primary: OData filter on externalId (manifest package id).
    try {
        $filter = [uri]::EscapeDataString("externalId eq '$ExternalId'")
        $uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=$filter"
        $resp = Invoke-MgGraphRequest -Method GET -Uri $uri
        $items = @($resp.value)
        if ($items.Count -gt 0) { return $items[0].id }
    } catch {
        Write-Host "  [WARN] externalId filter lookup failed; scanning organization catalog..." -ForegroundColor DarkYellow
    }

    # Fallback: organization catalog scan (Graph disallows $top on this endpoint).
    $next = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps?`$filter=distributionMethod eq 'organization'"
    while ($next) {
        $page = Invoke-MgGraphRequest -Method GET -Uri $next
        foreach ($app in @($page.value)) {
            if ($app.externalId -eq $ExternalId) { return $app.id }
        }
        $next = $page.'@odata.nextLink'
    }
    return $null
}

function Publish-OrUpdate-TeamsAppZip {
    param(
        [string]$ZipPath,
        [string]$ExternalId,
        [string]$DisplayLabel
    )
    $existingId = Get-ExistingTeamsAppId -ExternalId $ExternalId
    if ($existingId) {
        $uri = "https://graph.microsoft.com/v1.0/appCatalogs/teamsApps/$existingId/appDefinitions"
        $null = Invoke-MgGraphRequest -Method POST -Uri $uri -InputFilePath $ZipPath -ContentType 'application/zip'
        Write-Host "  [OK] $DisplayLabel - updated definition teamsAppId=$existingId externalId=$ExternalId" -ForegroundColor Green
        return [pscustomobject]@{
            success    = $true
            status     = 'Updated'
            name       = $DisplayLabel
            teamsAppId = $existingId
            externalId = $ExternalId
        }
    }

    $app = Invoke-MgGraphRequest -Method POST `
        -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' `
        -InputFilePath $ZipPath `
        -ContentType 'application/zip'
    Write-Host "  [OK] $DisplayLabel - published id=$($app.id) externalId=$($app.externalId)" -ForegroundColor Green
    return [pscustomobject]@{
        success    = $true
        status     = 'Published'
        name       = $DisplayLabel
        teamsAppId = $app.id
        externalId = $app.externalId
    }
}

function Publish-TeamsAppPackage {
    param(
        [string]$ZipPath,
        [string]$DisplayLabel
    )

    if (-not (Test-Path $ZipPath)) {
        throw "ZIP not found: $ZipPath"
    }

    $sizeKb = [math]::Round((Get-Item $ZipPath).Length / 1KB, 1)
    if ($DryRun) {
        Write-Host "  [DryRun] Would publish $DisplayLabel ($sizeKb KB)" -ForegroundColor DarkGray
        return [pscustomobject]@{ success = $true; status = 'DryRun'; name = $DisplayLabel }
    }

    if (-not $PSCmdlet.ShouldProcess($DisplayLabel, 'Publish Teams app package to tenant catalog')) {
        return [pscustomobject]@{ success = $true; status = 'Skipped'; name = $DisplayLabel }
    }

    try {
        if ($UseTeamsModule) {
            if (-not (Get-Module MicrosoftTeams -ListAvailable)) {
                throw 'MicrosoftTeams module not installed. Run: Install-Module MicrosoftTeams -Scope CurrentUser'
            }
            if (-not (Get-Module MicrosoftTeams)) { Import-Module MicrosoftTeams -ErrorAction Stop }
            if (-not (Get-PSSession | Where-Object { $_.ConfigurationName -eq 'Microsoft.Exchange' -or $_.Name -match 'Teams' })) {
                $null = Ensure-MgGraphAppCatalogSession
                Connect-MicrosoftTeams -ErrorAction Stop | Out-Null
            }
            $app = New-TeamsApp -DistributionMethod organization -Path $ZipPath -ErrorAction Stop
            Write-Host "  [OK] $DisplayLabel (Teams module) id=$($app.Id)" -ForegroundColor Green
            return [pscustomobject]@{
                success    = $true
                status     = 'Published'
                name       = $DisplayLabel
                teamsAppId = $app.Id
            }
        }

        Ensure-MgGraphAppCatalogSession
        $externalId = Get-ManifestIdFromZip -ZipPath $ZipPath
        try {
            return Publish-OrUpdate-TeamsAppZip -ZipPath $ZipPath -ExternalId $externalId -DisplayLabel $DisplayLabel
        } catch {
            $detail = Get-GraphErrorDetail -ErrorRecord $_
            $isConflict = $detail -match '(?i)conflict|already exists|duplicate|same manifest'
            if ($isConflict) {
                Write-Host "  [WARN] $DisplayLabel - publish conflict; retrying as catalog update..." -ForegroundColor Yellow
                $existingId = Get-ExistingTeamsAppId -ExternalId $externalId
                if ($existingId) {
                    return Publish-OrUpdate-TeamsAppZip -ZipPath $ZipPath -ExternalId $externalId -DisplayLabel $DisplayLabel
                }
            }
            throw
        }
    } catch {
        $detail = Get-GraphErrorDetail -ErrorRecord $_
        $isVersionExists = $detail -match '(?i)ManifestVersionAlreadyExists|manifest version exists'
        if ($isVersionExists) {
            Write-Host "  [SKIP] $DisplayLabel - catalog already has this manifest version" -ForegroundColor DarkYellow
            return [pscustomobject]@{ success = $true; status = 'Skipped'; name = $DisplayLabel; error = $detail }
        }
        if (-not $detail) { $detail = 'Unknown Graph error (empty response body)' }
        Write-Host "  [FAIL] $DisplayLabel - $detail" -ForegroundColor Red
        return [pscustomobject]@{ success = $false; status = 'Failed'; name = $DisplayLabel; error = $detail }
    }
}

Write-Host "`n=== Deploy KoreNet Teams Fleet to Tenant ===" -ForegroundColor Cyan

if (-not $SkipBuild) {
    if ($CopilotProduction) {
        Write-Host "`n[1/3] Building production agent packages (manifest 1.19, Copilot)..." -ForegroundColor Yellow
        Push-Location $moduleDir
        try {
            & (Join-Path $moduleDir 'Build-AgentManifests.ps1')
            if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { throw "Build-AgentManifests.ps1 exited $LASTEXITCODE" }
        } finally { Pop-Location }
    }

    Write-Host "`n[2/3] Building bot-only Teams app packages (manifest 1.16)..." -ForegroundColor Yellow
    Push-Location $moduleDir
    try {
        & (Join-Path $moduleDir 'Build-TeamsAppPackages.ps1')
        if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { throw "Build-TeamsAppPackages.ps1 exited $LASTEXITCODE" }
    } finally { Pop-Location }
} else {
    Write-Host "`n[1-2/3] Skipping build (-SkipBuild)" -ForegroundColor DarkGray
}

Write-Host "`n[3/3] Publishing to tenant app catalog..." -ForegroundColor Yellow
if (-not $DryRun) { Ensure-MgGraphAppCatalogSession }
$results = [System.Collections.Generic.List[object]]::new()

if (-not $Agent -and (Test-Path $mainZip)) {
    $results.Add((Publish-TeamsAppPackage -ZipPath $mainZip -DisplayLabel 'KoreNet Teams Integration (main)'))
} elseif ($Agent) {
    Write-Host "  [SKIP] Main KoreNet Teams Integration package (single-agent publish)" -ForegroundColor DarkGray
} else {
    Write-Host "  [WARN] Main package missing: $mainZip - run build without -SkipBuild" -ForegroundColor Yellow
}

$agentZips = @()
if ($CopilotProduction) {
    if (Test-Path $productionZips) {
        $agentZips = Get-ChildItem $productionZips -Filter '*-copilot-manifest-v*.zip' | Sort-Object Name
        $agentZips = @(
            $agentZips | Group-Object {
                if ($_.Name -match '^(.+)-copilot-manifest-v') { $Matches[1] } else { $_.BaseName }
            } | ForEach-Object {
                $slug = $_.Name
                $manifestPath = Join-Path $moduleDir "TeamsAgentManifests/$slug/manifest.json"
                $preferredVersion = $null
                if (Test-Path $manifestPath) {
                    try {
                        $preferredVersion = (Get-Content -Raw -Path $manifestPath | ConvertFrom-Json).version
                    } catch { }
                }
                if ($preferredVersion) {
                    $preferred = @($_.Group | Where-Object { $_.Name -like "$slug-copilot-manifest-v$preferredVersion.zip" })
                    if ($preferred) { return $preferred[0] }
                }
                $_.Group | Sort-Object Name -Descending | Select-Object -First 1
            } | Sort-Object Name
        )
        if ($Agent) {
            $agentZips = @($agentZips | Where-Object { $_.Name -like "$Agent-copilot-manifest-*" })
            if (-not $agentZips) { throw "No production ZIP found for agent slug '$Agent'" }
        }
    }
} elseif (Test-Path $teamsAppPackages) {
    $agentZips = Get-ChildItem $teamsAppPackages -Filter '*.zip' |
        Where-Object { $_.Name -ne 'KoreNetTeamsIntegration.zip' } |
        Sort-Object Name
}
foreach ($zip in $agentZips) {
    $results.Add((Publish-TeamsAppPackage -ZipPath $zip.FullName -DisplayLabel $zip.Name))
    Start-Sleep -Milliseconds 500
}

$ok = @($results | Where-Object { $_.success }).Count
$fail = @($results | Where-Object { -not $_.success }).Count
Write-Host "`n=== SUMMARY ===" -ForegroundColor White
Write-Host "Published: $ok  Failed: $fail  Total: $($results.Count)"
if ($fail -gt 0) {
    Write-Host "`nNext steps for failures:" -ForegroundColor Yellow
    Write-Host "  - Sign in: Connect-MgGraph -Scopes AppCatalog.ReadWrite.All -UseDeviceAuthentication"
    Write-Host "  - Do not use az login --scope AppCatalog... (Azure CLI AADSTS65002)"
    Write-Host "  - Patch RAI wording: python Scripts/patch_fleet_zip_rai_wording.py"
    Write-Host "  - Test one app: pwsh -File Scripts/Deploy-TeamsFleetToTenant.ps1 -SkipBuild -CopilotProduction -Agent bunny"
    Write-Host "  - Or upload manually: Teams admin > Manage apps > Upload"
    $failedItems = @($results | Where-Object { -not $_.success })
    if ($failedItems[0].error) {
        Write-Host "`nFirst error detail: $($failedItems[0].error)" -ForegroundColor DarkYellow
    }
    exit 1
}

Write-Host "`nFleet apps are in the tenant catalog (organization). Users still need policy + install to see them." -ForegroundColor Green
Write-Host "  pwsh -File scripts/Enable-FleetAgentInTenant.ps1 -Agent <slug>   # one agent" -ForegroundColor Gray
Write-Host "  pwsh -File scripts/Enable-AllFleetAppsInTenantPolicy.ps1       # all 37 in Global policy" -ForegroundColor Gray

if ($EnableInTenant -and $Agent -and $ok -gt 0) {
    $enableScript = Join-Path $PSScriptRoot 'Enable-FleetAgentInTenant.ps1'
    if (Test-Path $enableScript) {
        Write-Host "`n[Enable] Making $Agent available in Teams/Copilot..." -ForegroundColor Yellow
        & $enableScript -Agent $Agent
    }
}
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
