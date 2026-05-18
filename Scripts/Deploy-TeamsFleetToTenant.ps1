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
    [switch]$UseTeamsModule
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
    Write-Host "Open https://login.microsoft.com/device and enter the code when shown.`n" -ForegroundColor Gray
    Connect-MgGraph -Scopes $requiredScope -UseDeviceAuthentication -NoWelcome -ErrorAction Stop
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
        $app = Invoke-MgGraphRequest -Method POST `
            -Uri 'https://graph.microsoft.com/v1.0/appCatalogs/teamsApps' `
            -InputFilePath $ZipPath `
            -ContentType 'application/zip'
        Write-Host "  [OK] $DisplayLabel - id=$($app.id) externalId=$($app.externalId)" -ForegroundColor Green
        return [pscustomobject]@{
            success    = $true
            status     = 'Published'
            name       = $DisplayLabel
            teamsAppId = $app.id
            externalId = $app.externalId
        }
    } catch {
        $detail = $_.Exception.Message
        if ($_.ErrorDetails.Message) {
            try {
                $err = $_.ErrorDetails.Message | ConvertFrom-Json
                $detail = $err.error.message
            } catch { $detail = $_.ErrorDetails.Message }
        }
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

if (Test-Path $mainZip) {
    $results.Add((Publish-TeamsAppPackage -ZipPath $mainZip -DisplayLabel 'KoreNet Teams Integration (main)'))
} else {
    Write-Host "  [WARN] Main package missing: $mainZip - run build without -SkipBuild" -ForegroundColor Yellow
}

$agentZips = @()
if ($CopilotProduction) {
    if (Test-Path $productionZips) {
        $agentZips = Get-ChildItem $productionZips -Filter '*-copilot-manifest-v*.zip' | Sort-Object Name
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
    Write-Host "  - Fix manifest errors, rebuild, re-run without -SkipBuild"
    Write-Host "  - Or upload manually: Teams admin > Manage apps > Upload"
    exit 1
}

Write-Host "`nFleet apps are in the tenant catalog (organization). Add to Setup / Permission policies for users." -ForegroundColor Green
